"""Build only the explicitly listed runtime files, never a working-tree dump."""
from pathlib import Path
from lobby.http_ui import ITEM_CODES, ART_FILES
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
COMMON=['lobby/provider.py','docs/ai-auction.md','lobby/web/mdh-game.js','lobby/web/mdh-panel.js','security.py','lobby/__init__.py','lobby/http_ui.py','lobby/protocol.py',
        'lobby/web/index.html','lobby/web/room.js','lobby/web/room.css','docs/hosting.md']
COMMON += ['lobby/web/mdh/ui.png', 'lobby/web/mdh/politician.svg', 'lobby/web/mdh/programmer.svg', 'lobby/web/mdh/wanderer.svg', 'lobby/web/mdh/courier.svg']
COMMON += [f'lobby/web/mdh/items/{code}.png' for code in ITEM_CODES]
COMMON += ['lobby/web/mdh-fx.js', *('lobby/web/mdh/'+name for name in ART_FILES)]
PARTS={'Server':['lobby/mdh/modes.py','lobby/mdh/pilot.py','lobby/mdh/cards.json','lobby/mdh/items.py','lobby/mdh/effects.py','lobby/mdh/arena.py','lobby/mdh/rules.py','lobby/mdh/combat.py','lobby/mdh/alpha.py','lobby/mdh/wallet.py','lobby/mdh/__init__.py','lobby/mdh/rounds.py','lobby/mdh/identities.json','lobby/hub.py','lobby/server.py','lobby/host.py','宇宙开服工具.command'],
       'Client':['lobby/client.py','lobby/api_partner.py','lobby/partner.py','连接客厅宇宙.command']}


def build(folder):
    folder.mkdir(exist_ok=True)
    for role,files in PARTS.items():
        name='AI-Living-Room-'+role
        with ZipFile(folder/(name+'.zip'),'w',ZIP_DEFLATED) as archive:
            for file in COMMON+files:
                src=ROOT/file
                if src.resolve()!=src:
                    raise ValueError('拒绝打包符号链接')
                archive.write(src,name+'/'+('README.md' if file=='docs/hosting.md' else 'ai-auction.md' if file=='docs/ai-auction.md' else file))


if __name__=='__main__':
    build(ROOT/'dist')
