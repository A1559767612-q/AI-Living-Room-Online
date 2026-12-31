// Exercise the shipped selection and playback functions without a network.
const assert=require('node:assert/strict')
const vm=require('node:vm')
const fs=require('node:fs')
function el(tag,text,cls){
 return {tag,textContent:text,cls,children:[],prepend(...xs){this.children.unshift(...xs)},append(...xs){this.children.push(...xs)},
  replaceChildren(...xs){this.children=xs},setAttribute(){},classList:{toggle(){}}}
}
let body,sent,log
const ctx={
 el,dialog:(title,...xs)=>{body=xs.at(-1)},state:{people:[{id:'b',name:'对手'}]},
 button:(s,click,cls)=>({...el('button',s,cls),click}),action:d=>{sent=d},
 performance:{now:()=>0},window:{unitSprite:s=>s},Image:class {},setTimeout(){}
}
vm.runInNewContext(fs.readFileSync(__dirname+'/../lobby/web/mdh-game.js','utf8'),ctx)
const g={match:'m',owned:[{name:'甲',stats:[1,2,3,4]},{name:'乙',stats:[4,3,2,1]}]}
const item={id:'x',name:'卡',units:[0],target_type:'pair'}
ctx.equipCard(g,item)
assert.equal(body.children[1].cls,'legalPick')
assert.equal(body.children[2].disabled,true)
body.children[1].click()
assert.equal(body.children[1].disabled,true)
body.children[2].click()
assert.deepEqual({...sent},{op:'select_item',match:'m',target:'x',unit:0,ally:1,selected:true})
ctx.equipCard(g,{...item,target_type:'team',enemies:['b']})
body.children[1].click()
assert.equal(sent.enemy,'b')
ctx.equipCard(g,{...item,reason:'身份不符'})
assert.equal(body.children.length,0)
const canvas={isConnected:true,offsetWidth:700,clientWidth:700,clientHeight:380,
 parentNode:{append(){},after(n){log=n}},getContext:()=>new Proxy({},{get:()=>()=>()=>{}})}
const replay={hz:20,frames:[[0,[[0,0,45,90,'alive','a',['shield']]]]],hits:[],
 events:['D01','D05','D10','P01','P02','G01','G06','U02','U07','E03','E06','E08'].map(k=>[0,0,k,'触发',0])}
ctx.playArena({battle:{home:{seat:'a',units:[{name:'甲',index:0}]},opponents:[],replay}},
 el('div'),canvas,el('div'),()=> '蓝')
assert.equal(log.children.length,12)
assert.ok(log.children[0].textContent.includes('蓝·甲'))

// Exercise each card separately, with simultaneous duplicate status records.
ctx.window.itemSource=code=>'/mdh/items/'+code+'.png'
ctx.window.itemIcon=({code})=>code
ctx.Image=class {naturalWidth=320}
let reduced=false
ctx.window.matchMedia=()=>({matches:reduced})
for(const code of Object.keys(require('../lobby/mdh/cards.json'))){
 for(reduced of [false,true]){
  let slashes=0
  const icons=[]
  const paint=new Proxy({arc(){slashes++},drawImage(img){if(img.src)icons.push(img.src)}},
   {get:(o,k)=>o[k]||(()=>{})})
  canvas.getContext=()=>paint
  const units=[{name:'甲',index:0},{name:'乙',index:1}]
  const frames=[[0,[[0,0,45,90,'alive','a'],[100,0,45,90,'alive','a']]]]
  const events=[[0,0,code,'触发',1],[0,0,code,'获得 加速',1]]
  const battle={home:{seat:'a',units},opponents:[],replay:{hz:20,frames,hits:[[0,0,1,10]],events}}
  ctx.playArena({battle},el('div'),canvas,el('div'),()=> '蓝')
  assert.equal(log.children[0].children[0],code)
  assert.deepEqual(icons,reduced?[]:['/mdh/items/'+code+'.png'])
  assert.equal(slashes,reduced?0:1)
 }
}
