const assert=require('node:assert/strict')
const vm=require('node:vm')
const fs=require('node:fs')
const window={}
const draws=[],sources=[]
const paint={drawImage(img,...args){draws.push(args)},save(){},restore(){},beginPath(){},ellipse(){},stroke(){},moveTo(){},lineTo(){},rotate(){},translate(){},fillRect(){}}
const black=new Uint8ClampedArray([4,2,0,255,0,120,30,255])
const document={createElement:()=>({getContext:()=>({drawImage(){},getImageData:()=>({data:black.slice()}),putImageData({data}){assert.deepEqual([...data],[4,2,0,0,0,255,64,120])}})})}
class Image{naturalWidth=1344;naturalHeight=756;set src(url){this.url=url;sources.push(url)}}
vm.runInNewContext(fs.readFileSync(__dirname+'/../lobby/web/mdh-fx.js','utf8'),{window,document,Image})
const fx=window.mdhFx
const cells=new Set()
const origin={x:40,y:60},target={x:180,y:130}
for(const code of Object.keys(require('../lobby/mdh/cards.json'))){
 const img=fx.load(code)
 draws.length=0
 for(const f of [0,.35,.85])fx.draw(paint,code,f,origin,target,42)
 assert.ok(draws.length>=3)
 for(const args of draws)assert.ok(args.every(Number.isFinite))
 const [x,y,w,h]=draws[0]
 assert.ok(x>=0&&y>=0&&x+w<=img.naturalWidth&&y+h<=img.naturalHeight)
 cells.add([img.url,x,y].join(':'))
 draws.length=0
 fx.draw(paint,code,1,origin,target,42)
 assert.equal(draws.length,0)
}
assert.equal(cells.size,48)
assert.equal(sources.length,6)
for(const code of ['__proto__','A_courier','../','E09'])assert.equal(fx.load(code),undefined)

// The same timestamp must reproduce the same geometry after a backward seek.
const record=[]
const capture=new Proxy(paint,{get(obj,k){
 const value=obj[k]
 if(typeof value!=='function')return value
 return (...args)=>record.push([k,...args.filter(x=>typeof x==='number')])
}})
function at(code,f){
 record.length=0
 fx.draw(capture,code,f,origin,target,45)
 assert.ok(record.flat().filter(v=>typeof v==='number').every(Number.isFinite))
 return JSON.stringify(record)
}
const traces=new Set()
for(const code of Object.keys(require('../lobby/mdh/cards.json'))){
 const first=at(code,.2)
 assert.notEqual(first,at(code,.7))
 assert.equal(first,at(code,.2))
 traces.add(first)
}
assert.equal(traces.size,48)
