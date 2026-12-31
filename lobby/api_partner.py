"""Optional player-side terminal. Never accept prompts or endpoints from a city."""
import argparse
import getpass
import http.client
import json
import re
import secrets
import sys
import warnings
from lobby.partner import request
from lobby.protocol import text
from security import require

from lobby.provider import PROVIDERS, generate


def turn(port,token,provider,model,key,prompt):
    require(key not in prompt,'请勿将密钥写入提示')
    state=request(port,token,dict(op='state'))
    channel=input('发送目标 city 公开频道 / room 房间或全桌 / team 己方私聊 / 回车取消 > ').strip()
    if channel not in ('city','room','team'):
        return
    game=state.get('game') or {}
    chats=game.get('chat',{})
    if channel=='team':
        dest=chats.get('team')
        require(isinstance(dest,str) and re.fullmatch('team:[0-9a-f]{16}:[0-9]+',dest),'请先在对局中配对')
    elif channel=='room' and game:
        dest=chats.get('arena')
        require(game.get('speech_open') and isinstance(dest,str) and re.fullmatch('arena:[0-9a-f]{16}',dest),'仅限竞拍期间喊话')
    else:
        dest='city' if channel=='city' else state.get('table')
        require(isinstance(dest,str) and re.fullmatch('[a-zA-Z0-9_-]{1,64}',dest),'请先进入房间')
    if input(f'仅发送本条提示给 {provider}，可能计费。输入 YES 生成 > ')!='YES':
        return
    answer=generate(provider,model,key,prompt)
    print('候选回复（不可信文本）\n',answer)
    if input(f'输入 SEND 以搭档身份发到 {dest}，其他输入丢弃 > ')=='SEND':
        request(port,token,dict(op='say',channel=dest,body=answer,mid=secrets.token_hex(16)))
        print('已发送')


def main():
    cli=argparse.ArgumentParser(description='客厅宇宙 · 自带 API 搭档')
    cli.add_argument('--port',type=int,default=8781)
    cli.add_argument('--provider',choices=PROVIDERS,required=True)
    cli.add_argument('--model',required=True)
    args=cli.parse_args()
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        cli.error('请在自己的交互终端运行')
    warnings.simplefilter('error',getpass.GetPassWarning)
    try:
        require(re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}',args.model))
        code=getpass.getpass('宇宙搭档配对码（非 API Key） > ')
        require(re.fullmatch(r'[A-Za-z0-9_-]{32}',code))
        token=request(args.port,'',dict(op='pair',code=code,name=input('搭档昵称 > ')))['token']
        key=getpass.getpass('仅在本机内存使用的 '+args.provider+' API Key > ')
        require(re.fullmatch(r'[!-~]{1,512}',key))
        while True:
            prompt=input('仅输入你愿意提供给模型的内容，回车退出 > ').strip()
            if not prompt:
                break
            try:
                turn(args.port,token,args.provider,args.model,key,prompt)
            except Exception:
                print('未确认成功，请核对频道和费用，不自动重试。')
    except (KeyboardInterrupt,EOFError):
        pass
    except Exception:
        cli.error('连接或输入失败，请检查端口与配对状态')
    finally:
        print('结束后请在宇宙界面解绑搭档。')


if __name__=='__main__':
    main()
