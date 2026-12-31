import argparse
from http.server import ThreadingHTTPServer
import webbrowser

from lobby.http_ui import Handler
from lobby.hub import Hub


class CityServer(ThreadingHTTPServer):
    def service_actions(self):
        super().service_actions()
        self.hub.tick()

    def server_close(self):
        super().server_close()
        if hasattr(self,'hub'):
            with self.hub.lock:
                for room in self.hub.rooms.values():
                    room.pop('pilots',None)


def make_server(port):
    server = CityServer(('127.0.0.1',port),Handler)
    server.host = '127.0.0.1:'+str(server.server_port)
    server.hub = Hub()
    return server


def configure_models(hub,names):
    if not names:
        return
    import getpass
    import json
    import re
    import sys
    from lobby.provider import PROVIDERS,generate
    if not sys.stdin.isatty():
        raise ValueError('需在本机交互终端授权')
    for name in names:
        vendor,_,model=name.partition(':')
        if vendor not in PROVIDERS or not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}',model):
            raise ValueError('模型格式为 openai:模型名 或 deepseek:模型名')
        if input(name+' 仅允许服主的观战房使用，每席每件拍品最多请求四次（出价、购买、装备、追价），可能计费。输入 YES 启用 > ')!='YES':
            continue
        secret=getpass.getpass('本机临时 API Key > ')
        if not re.fullmatch(r'[!-~]{1,512}',secret):
            raise ValueError('无效密钥')
        def infer(prompt,state,provider=vendor,identifier=model,key=secret):
            # No partner messages, session data, free-text names or private opponent fields.
            compact={k:v for k,v in state.items() if k not in ('config','history')}
            for field in ('items','inventory','active','queued'):
                compact[field]=[{k:v for k,v in i.items() if k not in
                    ('handler','params','fx','enabled','copy','phase')} for i in state[field]]
            payload=prompt+json.dumps(compact,ensure_ascii=False,separators=(',',':'))
            return json.loads(generate(provider,identifier,key,payload,timeout=5,max_chars=64000))
        hub.models[name]=infer


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--port',default=8780,type=int)
    cli.add_argument('--no-browser',action='store_true')
    cli.add_argument('--ai-model',action='append',default=[])
    args = cli.parse_args()
    if not 1 <= args.port <= 65535:
        cli.error('端口范围为 1–65535')
    try:
        server = make_server(args.port)
    except OSError:
        cli.error('回环端口不可用，请改用 --port 指定空闲端口')
    with server:
        configure_models(server.hub,args.ai_model)
        url = 'http://'+server.host+'/'
        print('联机客厅',url,' · Ctrl+C 关闭房间',flush=True)
        if args.no_browser or not webbrowser.open(url+'#'+server.hub.host_code):
            print('房主一次性入场码（仅限本人）',server.hub.host_code,flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
