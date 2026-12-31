import json
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from lobby.hub import Hub
from lobby.__main__ import make_server
from lobby.partner import Partner, request


class CityTest(unittest.TestCase):
    def setUp(self):
        self.now=5000.
        self.hub=Hub(lambda:self.now)
        self.host=self.join('H',self.hub.host_code)
        self.guest=self.join('G',self.call(self.host,'invite')['code'])

    def call(self, key, op, **data):
        return self.hub.call(key,dict(data,op=op))

    def join(self, name, code):
        return self.call('','join',name=name,code=code)['token']

    def test_private_room_boundary_and_close(self):
        table=self.call(self.host,'create',title='月桂',private=True)
        self.call(self.host,'say',channel=table['id'],mid='1',body='private_marker')
        outside=self.call(self.guest,'state')
        for hidden in ('private_marker',table['pin'],self.host):
            self.assertNotIn(hidden,json.dumps(outside))
        with self.assertRaises(ValueError):
            self.call(self.guest,'say',channel=table['id'],mid='2',body='test')
        with self.assertRaises(ValueError):
            self.call(self.guest,'enter',id=table['id'],pin='bad')
        self.call(self.guest,'enter',**table)
        self.assertEqual(len(self.call(self.guest,'state')['local']),1)
        self.call(self.guest,'ready',id=table['id'],ready=True)
        self.call(self.host,'exit',id=table['id'])
        state=self.call(self.guest,'state')
        self.assertEqual((state['local'],state['table'],state['tables']),([],None,[]))
        self.assertFalse(any(p['ready'] for p in state['people']))

    def test_partner_scope_and_revocation(self):
        code=self.call(self.guest,'link')['code']
        with self.assertRaises(ValueError):
            self.join('Bad',code)
        bot=self.call('','pair',name='AI',code=code)['token']
        for op in ('invite','kick','ready','link','create','leave','unlink','exit','enter'):
            with self.assertRaises(ValueError):
                self.call(bot,op,id='1',ready=True)
        rid=self.call(self.guest,'create',title='测试',private=False)['id']
        self.assertEqual(self.call(bot,'state')['table'],rid)
        self.call(self.guest,'unlink')
        with self.assertRaises(ValueError):
            self.call(bot,'state')
        self.call(self.host,'kick',id='2')
        self.assertEqual(self.call(self.host,'state')['tables'],[])
        with self.assertRaises(ValueError):
            self.call(self.guest,'state')

    def test_invite_once_under_contention(self):
        with self.assertRaises(ValueError):
            self.call(self.guest,'invite')
        code=self.call(self.host,'invite')['code']
        def attempt(k):
            try:
                self.join(str(k),code)
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(attempt,range(6))),1)
        expired=self.call(self.host,'invite')['code']
        self.now+=601
        with self.assertRaises(ValueError):
            self.join('X',expired)
        self.assertFalse(self.call(self.host,'state')['people'][1]['online'])

    def test_no_forgery_duplicate_or_private_data(self):
        data=dict(body='<script>',channel='city',mid='same',sender='1',kind='host')
        first=self.call(self.guest,'say',**data)
        self.assertEqual(first,self.call(self.guest,'say',**data))
        with self.assertRaises(ValueError):
            self.call(self.guest,'say',**dict(data,body='changed'))
        posts=self.call(self.host,'state')['messages']
        self.assertEqual(len(posts),1)
        self.assertEqual((posts[0]['sender'],posts[0]['kind']),('2','guest'))
        with self.assertRaises(ValueError):
            self.call('wrong','state')

    @unittest.skipUnless(os.getenv('ROOM_LOOPBACK')=='1','仅在获批回环测试中监听')
    def test_two_clients_and_stdio(self):
        import http.client
        import subprocess
        import sys
        with make_server(0) as server:
            t=threading.Thread(target=server.serve_forever)
            t.start()
            try:
                port=server.server_port
                def api(token,op,**kw):
                    return request(port,token,dict(kw,op=op))
                host=api('','join',name='first',code=server.hub.host_code)['token']
                guest=api('','join',name='second',code=api(host,'invite')['code'])['token']
                api(host,'say',mid='hi',channel='city',body='hello')
                self.assertEqual(api(guest,'state')['messages'][0]['body'],'hello')
                table=api(guest,'create',title='friends',private=True)
                api(host,'enter',**table)
                api(guest,'ready',id=table['id'],ready=True)
                self.assertTrue(api(host,'state')['people'][1]['ready'])
                for k,player in enumerate((host,guest)):
                    key=api('','pair',name='bot'+str(k),code=api(player,'link')['code'])['token']
                    batch=[dict(id=1,method='initialize'),dict(method='notifications/initialized'),
                           dict(id=2,method='tools/list'),
                           dict(id=3,method='tools/call',params=dict(name='city_say',arguments=dict(
                                mid='m',channel=table['id'],body='hello from partner'))),
                           dict(id=4,method='tools/call',params=dict(name='city_read',arguments={}))]
                    with tempfile.TemporaryDirectory() as tmp:
                        path=Path(tmp)/'partner.json'
                        path.write_text(json.dumps(dict(port=port,token=key)))
                        proc=subprocess.run([sys.executable,'-c',
                            'from lobby import partner as p;import sys;p.FILE=p.Path(sys.argv.pop());p.main()',str(path)],
                            input=''.join(json.dumps(msg)+'\n' for msg in batch),text=True,
                            capture_output=True,check=True,timeout=10)
                        replies=[json.loads(x)['result'] for x in proc.stdout.splitlines()]
                        self.assertEqual(len(replies[1]['tools']),3)
                        self.assertIn('hello from partner',replies[3]['content'][0]['text'])
                        self.assertNotIn(key,proc.stdout)
                self.assertEqual([m['owner'] for m in api(host,'state')['local']],['1','2'])
                conn=http.client.HTTPConnection('127.0.0.1',port,timeout=3)
                for url in ('/','/room.js','/room.css','/../.local/room.db'):
                    conn.request('GET',url)
                    r=conn.getresponse()
                    self.assertEqual(r.status,404 if '..' in url else 200)
                    r.read()
                conn.request('POST','/room','{}',{'Origin':'https://example.org','Content-Type':'application/json'})
                self.assertEqual(conn.getresponse().status,403)
                conn.close()
            finally:
                server.shutdown()
                t.join(3)
