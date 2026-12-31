"""Build an offline arena comparison using only synthetic local fixtures."""
import base64
import json
import random
from lobby.mdh.items import offer
from lobby.http_ui import ITEM_CODES, ART_FILES
from pathlib import Path
from lobby.mdh.alpha import Game
from lobby.mdh.rounds import IDENTITIES, portrait

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'lobby/web'


def fixture(count,speed):
    seats=list('abcde'[:count])
    game=Game(seats,0,rng=random.Random(2077))
    for i,seat in enumerate(seats):
        for j in range(3):
            human=portrait(list(IDENTITIES)[(i+j)%4])
            human.update(stats=[3 if i==0 else 6,2,6,8 if speed==8 and (i,j)==(0,1) else 1])
            game.owned[seat].append(human)
    if speed=='items':
        for seat in seats:
            roles=(['politician','programmer','wanderer'] if seat=='a' else ['courier','programmer','wanderer'])
            codes=(['G06','P01','P02','E06'] if seat=='a' else ['D02','E02','D01','U02'])
            for j,role in enumerate(roles):
                game.owned[seat][j].update(portrait(role))
            for k in codes:
                item=offer(k,k)
                game.active[seat].append(dict(item,unit=roles.index(item['role'])))
    view=game.view('a',220)
    return dict(match=f'{count}-{speed}',**{k:view[k] for k in ('battle','round','life','winner')})


def build():
    dest=ROOT/'dist'/'arena-alpha'
    dest.mkdir(exist_ok=True,parents=True)
    games={f'{n}-{s}':fixture(n,s) for n in range(2,6) for s in (0,8,"items")}
    panel=(WEB/'mdh-panel.js').read_text()
    images={k:'data:image/png;base64,'+base64.b64encode(
        (WEB/f'mdh/items/{k}.png').read_bytes()).decode() for k in ITEM_CODES}
    panel=panel.replace('const embeddedItems = {};','const embeddedItems = '+json.dumps(images)+';')
    for key in IDENTITIES:
        path=f'/mdh/{key}.svg'
        data=base64.b64encode((WEB/path[1:]).read_bytes()).decode()
        panel=panel.replace(': "'+path+'"',': "data:image/svg+xml;base64,'+data+'"')
    atlas=base64.b64encode((WEB/'mdh/ui.png').read_bytes()).decode()
    css=(WEB/'room.css').read_text().replace('/mdh/ui.png','data:image/png;base64,'+atlas)
    fx=(WEB/'mdh-fx.js').read_text()
    for name in ART_FILES:
        url='/mdh/'+name
        data='data:image/jpeg;base64,'+base64.b64encode((WEB/url[1:]).read_bytes()).decode()
        css=css.replace(url,data)
        fx=fx.replace(url,data)
    helpers=(WEB/'room.js').read_text().split('const drafts=')[0]
    html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>百万$人类 · 庭院混战</title><style>"""+css+"""
#choices{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-bottom:12px}
#choices b{margin-right:auto;color:#ffd78a}#choices button{padding:7px 10px}
#catalog{margin:16px 0;padding:12px;background:#242039;border:1px solid #544c78}
#catalog summary{cursor:pointer;color:#ffe0a5;padding:8px}
#cardGrid .mdh-item-list{grid-template-columns:repeat(auto-fit,minmax(125px,1fr))}
</style><main id="alpha" class="showroom">
<div class="sky"><small>百万$人类　/　像素拍卖场</small><h1>道具与战斗</h1>
<button id="look">查看道具特效</button> <button id="tour">预览竞拍舞台</button></div>
<section id="sample" hidden></section><div id="choices"><b>百万$人类　/　庭院混战</b></div>
<section id="battleDesk"></section>
<p>离线对照实验 · 每方 3 人，力量 2、体力 6。蓝方反应 3，其余反应 6。整队速度点均为 1，冲锋模式只把蓝方中位提高到 8。可切换对手查看血量，拖动时间轴检查集火。</p>
<details id="catalog"><summary>查看全部 48 枚道具 · 点击图标查看作用</summary><div id="cardGrid"></div></details>
<dialog><h2 id="title"></h2><div id="details"></div><button id="close">关闭</button></dialog>
</main><script>"""+helpers+'\n'+panel+'\n'+fx+'\n'+(WEB/'mdh-game.js').read_text()+"""
const games="""+json.dumps(games,ensure_ascii=False)+"""
const state={people:[...'abcde'].map((id,i)=>({id,name:['蓝队','红队','金队','绿队','紫队'][i]}))}
let count=2,speed='items'
function choose(){
 const bar=$('#choices')
 bar.replaceChildren(bar.firstElementChild)
 for(const n of [2,3,4,5])bar.append(button(n+' 方',()=>{count=n;choose()},count===n?'active':''))
 for(const s of ['items',0,8])bar.append(button(s==='items'?'道具对抗':s?'单人冲锋':'整队推进',()=>{speed=s;choose()},speed===s?'active':''))
 delete $('#battleDesk').dataset.snapshot
 renderBattle(games[count+'-'+speed])
}
choose()
const cards="""+json.dumps([offer(k,k) for k in ITEM_CODES],ensure_ascii=False).replace('<',r'\u003c')+"""
const grid=el('div','','mdh-item-list')
for(const card of cards){
 const tile=button('',()=>{
  $('#title').textContent=card.name
  $('#details').replaceChildren(...cardInfo(card))
  $('dialog').showModal()
 },'supply')
 tile.setAttribute('data-rarity',card.rarity)
 tile.append(window.itemIcon(card),el('b',card.name),el('small',card.code))
 grid.append(tile)
}
$('#cardGrid').append(grid)
$('#look').onclick=()=>{
 $('#catalog').open=true
 $('#catalog').scrollIntoView()
}
$('#tour').onclick=()=>{
 const scene=$('#sample')
 scene.hidden=!scene.hidden
 if(!scene.hidden){
  const humans=[{name:'夜班骑手',sprite:'courier',stats:[6,5,4,7],price:30}]
  window.renderMDH(scene,{humans,items:cards.slice(0,8),lot_index:0,phase:'auction',remaining_ms:8000,highest_bid:36,
   onItem:(_,i)=>grid.children[i].click()})
  const bid=scene.querySelector('.mdh-bid-info')
  const quotes=el('div','','quotes')
  quotes.append(el('b','出价示例'))
  for(const [name,value] of [['我方','领先 36 M$'],['红队','34 M$'],['金队','未出价']]){
   const row=el('div','',name==='我方'?'myQuote':'otherQuote')
   row.append(el('span',name),el('b',value))
   quotes.append(row)
  }
  bid.replaceWith(quotes)
  scene.scrollIntoView()
 }
}
$('#close').onclick=()=>$('dialog').close()
</script></html>"""
    (dest/'battle.html').write_text(html)


if __name__=='__main__':
    build()
