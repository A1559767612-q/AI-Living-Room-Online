"""Interactive dedicated server. Administrative operations exist only on stdin."""
import argparse
import threading
import webbrowser
from lobby.hub import LIMIT, TTL
from lobby.protocol import text
from lobby.server import make_server, configure_models
from security import require


def control(hub,cmd):
    with hub.lock:
        if cmd=='list':
            rows=[f'{hub.name} · {hub.room} · {len(hub.rooms)} 间房 · 上限 {hub.capacity} 人']
            for uid,p in hub.people.items():
                status='在线' if hub.clock()-p['seen']<TTL else '离线'
                rows.append(f"{uid}  {p['name']}  {p['kind']}  {status}")
            return '\n'.join(rows)
        if cmd in ('lock','unlock'):
            hub.open=cmd=='unlock'
            return '开放加入宇宙' if hub.open else '暂停玩家加入宇宙，现有会话不受影响'
        if cmd=='invite':
            require(hub.open,'请先 unlock')
            return '玩家入场码（10 分钟有效，替换前一个） '+hub.issue('guest')
        if cmd=='host':
            require(not any(p['kind']=='host' for p in hub.people.values()),'服主已经加入宇宙')
            return '服主入场码（仅本人使用） '+hub.issue('host')
        if cmd.startswith('kick '):
            uid=cmd[5:].strip()
            require(uid in hub.people and hub.people[uid]['kind']!='host','请选择玩家或搭档编号')
            hub.remove(uid)
            return '已移出'
        raise ValueError('未知操作')


def main():
    cli=argparse.ArgumentParser(description='客厅宇宙 · 开服控制台')
    cli.add_argument('--port',type=int,default=8780)
    cli.add_argument('--name',default='客厅宇宙')
    cli.add_argument('--capacity',type=int,default=LIMIT)
    cli.add_argument('--ai-model',action='append',default=[])
    args=cli.parse_args()
    if not 1<=args.port<=65535 or not 2<=args.capacity<=LIMIT:
        cli.error('端口范围 1–65535，人数范围 2–32')
    try:
        name=text(args.name,32)
        require('\n' not in name,'名称不能换行')
        server=make_server(args.port)
    except ValueError as e:
        cli.error(str(e))
    except OSError:
        cli.error('无法开服，请检查端口是否被占用')
    with server:
        hub=server.hub
        configure_models(hub,args.ai_model)
        hub.name,hub.capacity=name,args.capacity
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            print(control(hub,'list'),flush=True)
            url='http://'+server.host+'/'
            print(url,'· 仅回环，远程玩家需要独立的受限隧道')
            print('invite 邀请玩家  host 服主码  open 打开网页  list 成员\nlock 暂停加入宇宙  unlock 恢复  kick 编号 移出  stop 关服')
            while True:
                cmd=input('开服 › ').strip()
                if cmd=='stop':
                    break
                if cmd=='open':
                    webbrowser.open(url)
                    continue
                try:
                    print(control(hub,cmd))
                except ValueError as exc:
                    print(exc)
        except (EOFError,KeyboardInterrupt):
            pass
        finally:
            server.shutdown()
            thread.join()
            print('已关服，本次宇宙会话已结束')


if __name__=='__main__':
    main()
