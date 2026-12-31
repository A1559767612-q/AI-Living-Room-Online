const assert=require('node:assert/strict')
class Element {
 constructor(){this.children=[]}
 appendChild(child){this.children.push(child)}
 replaceChildren(...children){this.children=children}
}
global.document={createElement:()=>new Element()}
require('../lobby/web/mdh-panel.js')
const root=new Element()
const model={humans:Array.from({length:13},(_,i)=>({name:'H'+i,sprite:'https://invalid.example'})),items:Array.from({length:14},()=>({name:'item',price:2}))}
for(const phase of ['human_preview','item_preview','auction','battle']){
 global.renderMDH(root,{...model,phase,lot_index:1,remaining_ms:9000})
 const s=JSON.stringify(root)
 assert.equal((s.match(/mdh-item-row/g)||[]).length,['item_preview','auction'].includes(phase)?14:0)
 assert.equal((s.match(/mdh-human-queued/g)||[]).length,phase==='battle'?0:phase==='auction'?11:13)
 assert(!s.includes('invalid.example'))
 if(phase==='auction')assert(s.includes('2 M$')&&!s.includes('"H0"'))
}
global.renderMDH(root,{...model,phase:'auction',lot_index:-1})
assert(!JSON.stringify(root).includes('mdh-human-current'))
const evil='<img src=x onerror=alert(1)>'
global.renderMDH(root,{phase:'auction',lot_index:0,humans:[{name:evil}]})
assert(JSON.stringify(root).includes('"textContent":"'+evil+'"'))

const items=[{name:'光环样品',price:5,stock:1},{name:'补给样品',price:3,stock:0}]
let selected
global.renderMDH(root,{phase:'auction',items,onItem:(item,i)=>{selected=[item,i]}})
function collect(node,cls){
 return [node,...node.children.flatMap(child=>collect(child,cls))].filter(n=>n.className===cls)
}
const tiles=collect(root,'supply')
assert.deepEqual(tiles.map(t=>t.children[0].className),['relic ring','relic kit'])
assert.deepEqual(tiles.map(t=>t.disabled),[false,true])
tiles[0].onclick()
assert.deepEqual(selected,[items[0],0])
assert.equal(global.itemIcon({permanent:true}).className,'relic ring')
assert.equal(global.itemIcon(items[1]).className,'relic kit')

const person={name:'A',base:[3,8,6,5],stats:[0,13,6,4]}
for(const current of [true,false]){
 const card=global.humanCard(person,0,current)
 const meters=collect(card,'mdh-meter')
 assert.deepEqual(meters.map(x=>x.value),person.stats)
 assert.deepEqual(meters.map(x=>x.ariaLabel),['反应','力量','体力','速度'])
 assert(meters.every(x=>x.max===13))
 assert.deepEqual(collect(card,'mdh-loss').map(x=>x.textContent),['-3','-1'])
 assert.equal(collect(card,'mdh-gain')[0].textContent,'+5')
}

const cards=Object.entries(require('../lobby/mdh/cards.json')).map(([code,[name]])=>({code,name,price:5,stock:1}))
assert.equal(cards.length,48)
global.renderMDH(root,{phase:'item_preview',items:cards,onItem:(card,i)=>{selected=[card,i]}})
const art=collect(root,'itemArt')
assert.deepEqual(art.map(icon=>icon.src),cards.map(card=>'/mdh/items/'+card.code+'.png'))
collect(root,'supply')[47].onclick()
assert.deepEqual(selected,[cards[47],47])
for(const code of ['../G01','D11','D00','E09','__proto__','https://invalid.example',null]){
 assert.equal(global.itemSource(code),'')
 assert.equal(global.itemIcon({code}).className,'relic kit')
}
assert.equal(global.itemIcon({code:'A_programmer',permanent:true}).className,'relic ring')
