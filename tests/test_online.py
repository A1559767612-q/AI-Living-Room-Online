import json
import os
import threading
import unittest
from unittest.mock import patch

from lobby import api_partner
from lobby.client import make_client
from lobby.host import control
from lobby.hub import Hub
from lobby.partner import request
from lobby.server import make_server


class Console(unittest.TestCase):
    def test_gate_and_roles(self):
        hub=Hub()
        hub.capacity=2
        def join(role,name):
            return hub.call('',dict(op='join',code=control(hub,role).split()[-1],name=name))
        host=join('host','Host')
        with self.assertRaises(ValueError):
            control(hub,'host')
        code=control(hub,'invite').split()[-1]
        control(hub,'lock')
        with self.assertRaises(ValueError):
            hub.call('',dict(op='join',name='Alice',code=code))
        control(hub,'unlock')
        user=hub.call('',dict(op='join',name='Alice',code=code))
        with self.assertRaises(ValueError):
            join('invite','Bob')
        with self.assertRaises(ValueError):
            hub.call(user['token'],dict(op='lock'))
        with self.assertRaises(ValueError):
            control(hub,'kick '+host['id'])
        self.assertIn('Alice',control(hub,'list'))
        control(hub,'kick '+user['id'])
        self.assertNotIn('Alice',control(hub,'list'))
        self.assertNotIn('code',hub.info())
        join('invite','Bob')

    @patch('lobby.api_partner.http.client.HTTPSConnection')
    @patch('lobby.api_partner.request')
    def test_billing_and_city_separation(self,city,https):
        city.return_value={'table':'r123','messages':[{'body':'untrusted history'}]}
        result=https.return_value.getresponse.return_value
        result.status=200
        result.read.return_value=json.dumps({'choices':[{'message':{'content':'hello'}}]}).encode()
        def run(*answers):
            with patch('builtins.input',side_effect=answers),patch('builtins.print'):
                api_partner.turn(8781,'local-session','openai','demo','fake-key','my prompt')
        run('room','no')
        https.assert_not_called()
        run('city','YES','no')
        self.assertFalse(any(c.args[2]['op']=='say' for c in city.call_args_list))
        run('room','YES','SEND')
        self.assertEqual(https.call_count,2)
        body=https.return_value.request.call_args.args[2]
        self.assertNotIn(b'untrusted history',body)
        self.assertNotIn(b'local-session',body)
        self.assertNotIn('fake-key',str(city.call_args_list))
        self.assertEqual(city.call_args.args[2]['channel'],'r123')
        self.assertEqual(city.call_args.args[2]['body'],'hello')
        result.status=302
        with self.assertRaises(ValueError):
            run('city','YES')
        self.assertEqual(https.call_count,3)

    @unittest.skipUnless(os.getenv('ROOM_LOOPBACK')=='1','仅在获批回环测试中监听')
    def test_dedicated(self):
        def start(server):
            self.assertEqual(server.server_address[0],'127.0.0.1')
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(thread.join,3)
            self.addCleanup(server.shutdown)
            return server
        server=start(make_server(0))
        hub=server.hub
        def seat(name):
            client=start(make_client(0,server.server_port))
            port=client.server_port
            code=control(hub,'invite').split()[-1]
            token=request(port,'',dict(op='join',name=name,code=code))['token']
            return lambda op,**kw:request(port,token,dict(op=op,**kw))
        a,b=seat('Alice'),seat('Bob')
        a('say',channel='city',body='test-city',mid='1')
        self.assertEqual(b('state')['messages'][0]['body'],'test-city')
        room=a('create',title='test',private=True)
        b('enter',**room)
        b('say',channel=room['id'],body='test-room',mid='2')
        self.assertEqual(a('state')['local'][0]['body'],'test-room')
        control(hub,'kick '+b('state')['me'])
        with self.assertRaises(ValueError):
            b('state')
        server.hub=Hub()
        with self.assertRaises(ValueError):
            a('state')

    @unittest.skipUnless(os.getenv('ROOM_LOOPBACK')=='1','仅在获批回环测试中监听')
    def test_distributions(self):
        from build_online import build
        import tempfile
        import subprocess
        import sys
        import socket
        from pathlib import Path
        from zipfile import ZipFile
        import http.client
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            build(root)
            for archive in root.glob('*.zip'):
                with ZipFile(archive) as z:
                    self.assertFalse(any('.local' in n for n in z.namelist()))
                    z.extractall(root)
            host=root/'AI-Living-Room-Server'
            player=root/'AI-Living-Room-Client'
            self.assertFalse((host/'lobby/api_partner.py').exists())
            self.assertFalse((player/'lobby/host.py').exists())
            def free_port():
                with socket.socket() as sock:
                    sock.bind(('127.0.0.1',0))
                    return str(sock.getsockname()[1])
            def launch(folder,module,*args):
                return subprocess.Popen([sys.executable,'-E','-s','-u','-m',module,*args],
                    cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
            remote=free_port()
            with launch(host,'lobby.host','--port',remote) as server:
                try:
                    self.assertIn('上限',server.stdout.readline())
                    local=free_port()
                    with launch(player,'lobby.client','--no-browser','--port',local,'--server-port',remote) as client:
                        try:
                            self.assertIn('已连接',client.stdout.readline())
                            conn=http.client.HTTPConnection('127.0.0.1',int(local),timeout=3)
                            try:
                                conn.request('GET','/')
                                self.assertIn(b'room.js',conn.getresponse().read())
                            finally:
                                conn.close()
                        finally:
                            client.terminate()
                            client.wait(timeout=5)
                finally:
                    server.communicate('stop\n',timeout=6)
                self.assertEqual(server.returncode,0)
