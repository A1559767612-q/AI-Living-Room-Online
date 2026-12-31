// Gemini paints the eight motifs per sheet. Motion is a pure function of replay time.
(function(global){
 'use strict'
 const sources=['/mdh/fx/1.jpg','/mdh/fx/2.jpg','/mdh/fx/3.jpg','/mdh/fx/4.jpg','/mdh/fx/5.jpg','/mdh/fx/6.jpg']
 /** @type {HTMLImageElement[]} */
 const sheets=[]
 const textures=new WeakMap()
 // The actor layer is transparent. Screen alone would leave black squares on the terrain.
 // Decode the emissive matte once per sheet; keep the source JPEG untouched.
 function texture(img){
  if(textures.has(img))return textures.get(img)
  const surface=document.createElement('canvas')
  surface.width=img.naturalWidth;surface.height=img.naturalHeight
  const cx=surface.getContext('2d')
  cx.drawImage(img,0,0)
  const data=cx.getImageData(0,0,surface.width,surface.height)
  const rgba=data.data
  for(let i=0;i<rgba.length;i+=4){
   const peak=Math.max(rgba[i],rgba[i+1],rgba[i+2])
   rgba[i+3]=peak<18?0:peak
   if(peak>=18)for(let k=0;k<3;k++)rgba[i+k]=Math.round(rgba[i+k]*255/peak)
  }
  cx.putImageData(data,0,0)
  textures.set(img,surface)
  return surface
 }
 // Clockwise turns, emission pattern, accent and relative radius for each card.
 const profiles={
  D01:[.09,'burst','73edff',1.38],D02:[-.1,'lock','c9a2ff',1.1],
  D03:[0,'dash','ff8656',1.04],D04:[-.04,'rise','ffce62',.94],
  D05:[.03,'break','ffda65',1.12],D06:[-.4,'orbit','72caff',1.08],
  D07:[.08,'rise','ffe596',.9],D08:[-.07,'break','ff5b66',1],
  D09:[.32,'dash','86ffca',1.1],D10:[-.06,'burst','ff9947',1.34],
  P01:[.5,'lock','62ebff',1.2],P02:[0,'wave','ff98cc',1.06],
  P03:[-.07,'rise','ffd291',.88],P04:[-.21,'pool','aaf992',1.3],
  P05:[.12,'wave','88ffdf',.9],P06:[.13,'break','ff8055',1.13],
  P07:[-.12,'pull','87d5ff',1],P08:[0,'split','8ffffb',.92],
  P09:[.05,'rise','76ffc0',1],P10:[0,'dash','df91ff',.9],
  G01:[0,'bolt','ffda83',1.03],G02:[.02,'wave','ff635d',1.22],
  G03:[-.18,'rain','ffdb82',1.1],G04:[.83,'bolt','ffc179',.97],
  G05:[.01,'lock','70ceff',1.12],G06:[-.02,'wave','ffae67',1.35],
  G07:[.24,'split','abccff',.91],G08:[.01,'rise','a6fecc',1.03],
  G09:[-.25,'lock','ff7570',.99],G10:[.29,'orbit','fff0b3',1.27],
  U01:[-.04,'burst','ff9956',.89],U02:[.04,'pool','9dcdff',.93],
  U03:[-.48,'pull','61ffbd',1.01],U04:[.25,'break','b5eaff',1.04],
  U05:[.77,'orbit','ffe799',.95],U06:[-.05,'dash','d28aff',1.14],
  U07:[-.11,'rise','a8ceff',.84],U08:[.13,'rain','ff8780',1.03],
  U09:[-.06,'lock','ff6568',1.03],U10:[0,'pull','ffbc77',1.1],
  E01:[.68,'orbit','ffdf65',1.27],E02:[-.13,'burst','ff7567',1.14],
  E03:[0,'break','80cfff',1.08],E04:[0,'split','84e5ff',.95],
  E05:[-.03,'rise','ffde74',1.17],E06:[0,'rise','7affb9',1.42],
  E07:[.04,'bolt','ff848d',.84],E08:[-.02,'burst','ff404b',1.23]
 }
 const codes=Object.keys(profiles)
 const tau=2*Math.PI
 function load(code){
  const i=codes.indexOf(code)
  if(i<0)return
  const n=i>>3
  if(!sheets[n]){
   const img=new Image()
   sheets[n]=img
   img.src=sources[n]
  }
  return sheets[n]
 }
 function draw(ctx,code,f,a,b,size){
  const img=load(code)
  if(!img?.naturalWidth||f<0||f>=1)return
  const i=codes.indexOf(code), [spin,mode,color,scale]=profiles[code]
  const r=size*scale, life=Math.min(1,(1-f)*2.2), u=1-(1-f)**3
  const angle=Math.atan2(b.y-a.y,b.x-a.x), dx=b.x-a.x,dy=b.y-a.y
  const travel=code==='E07'?Math.min(1,f*1.45):mode==='bolt'?Math.min(1,f*3):1
  ctx.save()
  ctx.translate(Math.round(a.x+dx*travel),Math.round(a.y+dy*travel))
  ctx.globalCompositeOperation='screen'
  ctx.globalAlpha=.88*life
  ctx.imageSmoothingEnabled=false
  ctx.fillStyle=ctx.strokeStyle='#'+color
  ctx.lineWidth=Math.max(1,Math.round(size*.045))
  const sw=img.naturalWidth/4,sh=img.naturalHeight/2
  function stamp(x,y,k,rot){
   const d=Math.round(r*k)
   ctx.save()
   ctx.translate(Math.round(x),Math.round(y))
   ctx.rotate(rot)
   ctx.drawImage(texture(img),(i%4)*sw,((i%8)>>2)*sh,sw,sh,-d/2,-d*sh/sw/2,d,d*sh/sw)
   ctx.restore()
  }
  const rot=spin*tau*(u-.55), bloom=.74+.98*u
  if(code==='E07'){
   // Trail the packet from the bound ally towards the recipient.
   for(let j=1;j<=6;j++){
    const k=Math.min(travel,j*.055)
    ctx.fillRect(-dx*k,-dy*k-5*Math.sin(tau*k),5-j*.5,5-j*.5)
   }
  }
  if(code==='E06'||code==='E05'){
   for(let j=-2;j<=2;j++){
    const h=size*(.25+.85*u)/(1+.3*Math.abs(j))
    ctx.fillRect(j*size*.23,-h,2,h+size*.4)
   }
  }
  if(code==='E03'){
   for(let n=0;n<5;n++){
    const y=Math.round(size*(n-2)*.18)
    ctx.fillRect(Math.round(r*(Math.sin(32*f+n)*.5-.3)),y,r*.58,2)
   }
  }
  if(mode==='wave'||mode==='pool'||mode==='orbit'){
   for(let n=0;n<2;n++){
    const k=f-n*.19
    if(k<0)continue
    ctx.beginPath()
    ctx.ellipse(0,mode==='pool'?r*.35:0,r*(.18+k),r*(.18+k)*(mode==='pool' ? .28 : .82),0,0,tau)
    ctx.stroke()
   }
  }
  if(mode==='bolt'||mode==='pull'){
   const ox=mode==='pull'?-dx*(1-u):-dx*travel,oy=mode==='pull'?-dy*(1-u):-dy*travel
   ctx.beginPath();ctx.moveTo(ox,oy);ctx.lineTo(0,0);ctx.stroke()
  }
  if(mode==='split'){
   for(const s of [-1,1])stamp(s*r*u*.43,0,1.25-u*.22,rot)
  }else if(mode==='orbit'){
   stamp(r*.42*Math.cos(f*tau),r*.28*Math.sin(f*tau),1.44,rot)
  }else if(mode==='dash'){
   stamp(-r*(1-u)*.68,0,bloom,rot)
  }else stamp(0,mode==='rise'?-r*.54*u:mode==='pool'?r*.29:0,
     mode==='pull'?2-u:mode==='lock'?1.95-.66*u:bloom,rot)
  for(let j=0;j<12;j++){
   const t=(f+j%3*.11)%1,theta=j*tau/12+rot
   const radius=r*(mode==='pull'||mode==='lock'?1-t:.16+t*.89)
   let x=Math.cos(theta)*radius,y=Math.sin(theta)*radius
   if(mode==='rain'||mode==='rise'){
    x=r*(j%7-3)/5+Math.cos(theta)*3
    y=r*(t-.55)*(mode==='rise'?-1.6:1.45)
   }else if(mode==='break')y+=r*t*t*.72
   else if(mode==='dash'){x=-t*r*1.35;y*=.46}
   else if(mode==='pool')y=y*.25+r*.35
   else if(mode==='bolt'){x+=Math.cos(angle)*r*.26;y+=Math.sin(angle)*r*.26}
   const dot=Math.ceil(size*(j%3===0 ? .082 : .045))
   ctx.fillRect(Math.round(x),Math.round(y),mode==='dash'?dot*4:dot,dot)
  }
  ctx.restore()
 }
 function preview(code){
  const box=document.createElement('div')
  box.className='skillPreview'
  const canvas=document.createElement('canvas')
  canvas.width=420;canvas.height=162
  canvas.setAttribute('aria-label',code+' 特效演示')
  const ctx=canvas.getContext('2d')
  const play=document.createElement('button')
  play.type='button';play.textContent='重播特效'
  box.append(canvas,play)
  const img=load(code)
  let frame=0
  function start(still){
   cancelAnimationFrame(frame)
   const origin=performance.now()
   function paint(now){
    if(!box.isConnected||!box.closest('dialog[open]'))return
    const t=still ? .33 : Math.min(.999,(now-origin)/1200)
    ctx.clearRect(0,0,420,162)
    draw(ctx,code,t,{x:100,y:86},{x:210,y:86},65)
    if(!still&&t<.999)frame=requestAnimationFrame(paint)
    else if(!still)start(true)
   }
   frame=requestAnimationFrame(paint)
  }
  play.onclick=()=>start(false)
  const ready=()=>start(global.matchMedia('(prefers-reduced-motion: reduce)').matches)
  if(img.naturalWidth)ready()
  else img.addEventListener('load',ready,{once:true})
  return box
 }
 global.mdhFx={load,draw,preview}
})(window)
