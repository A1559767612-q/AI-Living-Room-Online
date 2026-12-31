"""Generate original transparent pixel portraits. Run python3 -m lobby.mdh.sprites."""
from pathlib import Path
from .rounds import IDENTITIES


def draw(key):
    ink, white = '19182e', 'fff7da'
    coat, light, hair, skin = {
        'politician': ('374679','798dc9','bac5da','ffbd8e'),
        'programmer': ('5c3d99','ab87f5','26223e','f6ac81'),
        'wanderer': ('39716c','8ec4a4','763d32','c67b53'),
        'courier': ('dc5429','ffd043','422039','ffb580')
    }[key]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 40" shape-rendering="crispEdges">']
    def box(x,y,w,h,c=ink):
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#{c}"/>')
    for x in (10,18):
        box(x,29,6,9); box(x+1,30,4,5,'34324c')
        box(x-1,36,8,3); box(x,37,6,1,light)
    if key=='courier':
        box(1,18,12,14); box(2,19,10,11,light); box(2,22,9,2,coat)
    box(7,19,18,12); box(9,18,14,14); box(10,19,12,11,coat)
    for x in (6,22):
        box(x,21,5,10); box(x+1,22,3,5,light); box(x+1,28,3,2,skin)
    box(8,6,16,12); box(10,4,12,16); box(12,17,8,4)
    box(9,7,14,10,hair); box(11,5,10,6,hair)
    box(11,10,11,8,skin); box(13,17,7,3,skin); box(9,14,2,3,skin)
    for x in (14,20):
        box(x,12,2,3); box(x,12,1,1,white)
    box(16,17,3,1)
    if key=='politician':
        box(7,6,6,6); box(8,7,5,4,hair); box(10,5,10,2,white)
        box(13,10,4,1); box(19,10,3,1); box(15,17,5,1,white)
        box(13,21,6,3,white); box(15,22,2,7,'ee384a'); box(19,23,2,2,'ffca48')
        box(24,19,3,10); box(23,15,5,6); box(24,16,3,3,'849bb2')
    if key=='programmer':
        box(10,3,5,4,hair); box(18,2,2,5,hair)
        box(12,11,12,5)
        for x in (13,19):
            box(x,12,4,3,'4395b7'); box(x,12,2,1,'95faff')
        box(7,11,3,6,light); box(11,21,2,5,white); box(19,21,2,5,white)
        box(12,24,16,9); box(13,25,14,6,'535776'); box(19,27,3,2,'65ffdf')
    if key=='wanderer':
        box(9,14,2,4,hair); box(12,18,9,2,hair); box(14,20,5,2,hair)
        box(7,6,18,5); box(9,3,14,5); box(11,2,9,3)
        box(10,4,12,4,'b44b43'); box(8,7,16,3,'fa8352')
        box(11,22,10,3,light); box(11,24,3,5,light); box(17,26,4,3,'cb9e5e')
    if key=='courier':
        box(6,6,20,5); box(8,3,15,6); box(11,1,9,4)
        box(7,7,18,3,coat); box(9,4,13,5,light); box(12,2,7,4,light)
        box(13,3,3,4,white); box(16,8,12,2,light); box(7,10,4,5,coat)
        box(11,22,10,7,light); box(15,21,2,9,ink); box(11,25,10,2,white)
    return ''.join(parts)+'</svg>\n'


if __name__=='__main__':
    for key in IDENTITIES:
        (Path(__file__).parents[1]/'web'/'mdh'/(key+'.svg')).write_text(draw(key))
