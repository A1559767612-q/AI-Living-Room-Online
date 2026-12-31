"""Serve trusted local UI. Forward only the city protocol to one loopback tunnel."""
import argparse
import http.client
from http.server import ThreadingHTTPServer
import json
import webbrowser
from lobby.http_ui import Handler
from lobby.protocol import text
from security import require


class Connection:
    def __init__(self,port):
        require(1<=port<=65535,'无效端口')
        self.port=port
        self.remote=f'127.0.0.1:{port}'
        self.metadata=self.exchange('GET','/city-info')
        require(self.metadata.get('protocol')=='alr-city/1','不兼容的宇宙协议')
        self.room=self.metadata.get('city')
        require(isinstance(self.room,str) and len(self.room)==6 and
                all(c in '0123456789ABCDEF' for c in self.room),'无效宇宙编号')
        text(self.metadata.get('name'),32)

    def exchange(self,method,path,token='',body=None):
        conn=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        try:
            headers={'Origin':'http://'+self.remote,'Content-Type':'application/json'}
            if body is not None:
                headers['X-City-ID']=self.room
                headers['Authorization']='Bearer '+token
            conn.request(method,path,body,headers)
            response=conn.getresponse()
            raw=response.read(2_000_001)
            require(len(raw)<=2_000_000,'响应过大')
            result=json.loads(raw)
            require(isinstance(result,dict),'无效响应')
            if response.status!=200:
                raise ValueError(text(result.get('error','连接失败'),160))
            return result
        except (OSError,http.client.HTTPException,UnicodeError,json.JSONDecodeError,RecursionError):
            raise ValueError('无法连接，请检查开服状态与隧道') from None
        finally:
            conn.close()

    def info(self):
        return self.metadata

    def call(self,token,data):
        require(isinstance(data,dict),'无效请求')
        return self.exchange('POST','/room',token,json.dumps(data,ensure_ascii=False).encode())


def make_client(port,remote):
    require(port!=remote,'客户端与服务器端口不能相同')
    hub=Connection(remote)
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.host=f'127.0.0.1:{server.server_port}'
    server.hub=hub
    return server


def main():
    cli=argparse.ArgumentParser(description='客厅宇宙 · 玩家客户端')
    cli.add_argument('--server-port',type=int,default=8780)
    cli.add_argument('--port',type=int,default=8781)
    cli.add_argument('--no-browser',action='store_true')
    args=cli.parse_args()
    try:
        require(1<=args.port<=65535,'本地端口无效')
        server=make_client(args.port,args.server_port)
    except (ValueError,OSError) as exc:
        cli.error(str(exc))
    with server:
        url='http://'+server.host+'/'
        print('已连接宇宙',server.hub.room,url,'· Ctrl+C 关闭客户端',flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    main()
