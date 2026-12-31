'use strict'
const $=s=>document.querySelector(s)
function el(tag,text,cls=''){const n=document.createElement(tag);n.textContent=text;n.className=cls;return n}
function button(text,click,cls=''){const n=el('button',text,cls);n.type='button';n.onclick=click;return n}
const drafts=new Map()
let state, channel='city', pending=false, stamp='', msgKey='', msgId='', poll=0
let watchSeat=''
const modeNames={hybrid:'人机协作',ai_only:'单 AI · 全自动观战',human_only:'无 AI · 真人对战'}
const aiNames={balanced:'均衡 · 阵容补强',rush:'强攻 · 反应优先',value:'节流 · 性价比'}
function roomMode(c){
 return modeNames[c?.gameMode??'hybrid']+'　道具 '+(c?.itemPriceMultiplier??1)+'×'
}
const label=p=>({bot:'自动席位',host:'服主',guest:'玩家',partner:'AI 搭档 · 自报'})[p.kind]
function warn(message){
 const n=$('dialog').open?$('#dialogError'):$('#notice')
 n.textContent=message;n.hidden=!message
}
function dialog(title,...nodes){
 $('#title').textContent=title
 const err=el('p','');err.id='dialogError'
 $('#details').replaceChildren(...nodes,err)
 $('dialog').showModal()
}
$('#close').onclick=()=>$('dialog').close()
$('dialog').onclose=()=>$('#details').replaceChildren()
function showCode(title,code,info){
 const input=el('input','');input.value=code;input.readOnly=true
 dialog(title,el('p',info),input,button('复制',async e=>{
  try{await navigator.clipboard.writeText(code);e.target.textContent='已复制'}
  catch{input.select()}
 }))
}
async function api(data){
 const headers={'Content-Type':'application/json'}
 if(sessionStorage.cityKey)headers.Authorization='Bearer '+sessionStorage.cityKey
 const r=await fetch('/room',{method:'POST',headers,body:JSON.stringify(data),signal:AbortSignal.timeout(8000)})
 const j=await r.json()
 if(!r.ok)throw Error(j.error||'请求失败')
 return j
}
function reset(){
 delete sessionStorage.cityKey
 location.reload()
}
async function action(data,ok=(_result)=>{}){
 if(pending)return
 pending=true;poll++
 try{warn('');const result=await api(data);ok(result)}
 catch(e){warn(e.message)}
 finally{pending=false;refresh()}
}
function switchTo(next){
 drafts.set(channel,$('#body').value)
 channel=next;$('#body').value=drafts.get(next)||''
 stamp='';render()
}
function render(){
 const me=state.people.find(p=>p.id===state.me)
 const table=state.tables.find(t=>t.id===state.table)
 const mine=state.people.find(p=>p.owner===state.me)
 if(channel!=='city'&&channel!==state.table){
  channel='city';$('#body').value=drafts.get('city')||''
  warn('原房间已关闭或你已退出，已切回公开频道。')
 }
 const local=channel!=='city'
 $('#login').hidden=true;$('#app').hidden=false
 $('#city').textContent='UNIVERSE / '+state.room+'　·　'+me.name+'　'+label(me)
 const buttons=[]
 if(me.kind==='host')buttons.push(button('邀请玩家',()=>action({op:'invite'},r=>showCode('宇宙入场码',r.code,'单人单次，10 分钟有效。新码会废止旧码。请私下交给受邀玩家。'))))
 if(!table||table.config?.gameMode==='hybrid'){
 if(mine)buttons.push(button('解绑 '+mine.name,()=>{if(confirm('确认撤销搭档权限？'))action({op:'unlink'})}))
 else buttons.push(button('配对 AI 搭档',()=>action({op:'link'},r=>showCode('你的搭档配对码',r.code,'在自己的终端任选一种方式。MCP 运行 python3 -m lobby.partner --pair --port '+location.port+' 。API 模式运行 python3 -m lobby.api_partner --port '+location.port+' --provider deepseek --model 模型名（也可选 openai）。配对码仅用一次，10 分钟有效。API Key 只在终端的密钥提示中输入。'))))
 }
 if(me.kind!=='host')buttons.push(button('离开宇宙',()=>{if(confirm('同时断开你的 AI，若你是房主还会解散房间。确定吗？'))action({op:'leave'},reset)}))
 $('#actions').replaceChildren(...buttons)
 $('#create').disabled=!!table
 const rooms=state.tables.map(t=>{
  const box=el('section','','tile')
  box.append(el('b',t.title),el('p',(t.private?'邀请房':'公开房')+' · '+(t.config.gameMode==='ai_only'?t.config.players+' 席 · '+t.count+' 人观战':t.count+'/'+(t.config.players??5)+' 人')+' · '+roomMode(t.config)))
  if(t===table)box.append(button('我的房间 →',()=>switchTo(t.id)))
  else if(!table)box.append(button('加入',()=>{
   const pin=t.private?prompt('输入房间码'):''
   if(pin!==null)action({op:'enter',id:t.id,pin},()=>{drafts.set(channel,$('#body').value);channel=t.id;$('#body').value=''})
  }))
  return box
 })
 $('#rooms').replaceChildren(...(rooms.length?rooms:[el('p','还没有房间，来开第一间吧。')]))
 $('#tabs').replaceChildren(button('公开频道',()=>switchTo('city'),local?'':'active'))
 if(table)$('#tabs').append(button(table.title,()=>switchTo(table.id),local?'active':''))
 const controls=$('#roomTools');controls.replaceChildren()
 if(local){
  const creator=table.creator===me.id
  controls.append(el('b',roomMode(table.config)))
  if(table.config.gameMode!=='ai_only')controls.append(button(me.ready?'取消准备':'准备好了',()=>action({op:'ready',id:table.id,ready:!me.ready})))
  controls.append(button(creator?'解散房间':'退出房间',()=>{
    if(confirm(creator?'解散将清空本房间消息，确定吗？':'确定离开房间？正在进行的试玩会结束。'))action({op:'exit',id:table.id},()=>switchTo('city'))
   }))
 }
 const playing=!!(local&&state.game)
 $('#app').hidden=playing
 $('#alpha').hidden=!playing
 document.title=playing?'百万$人类 · 联合竞拍':'客厅宇宙 · AI Living Room Online'
 if(state.game&&!playing&&table)$('#actions').prepend(button('返回对局 →',()=>switchTo(table.id),'primary'))
 renderGame(local,table,controls)
 const feed=$('#feed'),end=feed.scrollHeight-feed.clientHeight-feed.scrollTop<55||feed.dataset.channel!==channel
 feed.dataset.channel=channel
 const posts=(local?state.local:state.messages).map(x=>{
  const row=el('article','','post '+x.kind)
  const who=el('b',x.name)
  const clock=new Date(x.at*1000).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit'})
  row.append(who,el('small',' #'+x.sender+' · '+label(x)+' · '+clock),el('div',x.body))
  return row
 })
 feed.replaceChildren(...(posts.length?posts:[el('p',local?'队伍已集合，先聊聊分工吧。':'欢迎来到公开频道。所有加入宇宙的人和搭档都能看到这里的消息。')]))
 if(end)feed.scrollTop=feed.scrollHeight
 const people=state.people.filter(p=>!local||p.table===channel)
 $('#roster').textContent=(local?'房内成员':'宇宙成员')+' · '+people.length
 $('#people').replaceChildren(...people.map(p=>{
  const tile=el('section','','person')
  const who=el('b',(p.online?'● ':'○ ')+p.name,p.online?'online':'')
  const role=label(p)+(p.owner?' #'+p.owner+' 的搭档':'')+(local&&p.ready?' · 已准备':'')
  tile.append(who,el('small','#'+p.id+' '+role))
  if(me.kind==='host'&&me.id!==p.id&&p.kind!=='bot')tile.append(button('移出宇宙',()=>{
   if(confirm('确定将 '+p.name+' 移出宇宙？'))action({op:'kick',id:p.id})
  }))
  return tile
 }))
 $('#dest').textContent=local?'发给房间 · '+table.title:'发给公开频道'
}
async function refresh(){
 if(!sessionStorage.cityKey||pending)return
 const id=++poll
 try{
  const data=await api({op:'state',watchSeat})
  if(id!==poll)return
  $('#live').textContent='● 已连接'
  const hash=JSON.stringify(data,channel==='city'?(key,value)=>key==='game'?value?.match:key==='local'?null:value:null)
  if(hash!==stamp){state=data;render();stamp=hash}
 }catch(e){
  if(id!==poll)return
  $('#live').textContent='连接中断'
  if(e.message.includes('会话已失效'))reset()
 }
}
$('#create').onclick=()=>{
 const name=el('input','');name.placeholder='房间名称（最多 36 字）';name.maxLength=36
 const field=(title,input)=>{
  const box=el('label',title)
  box.append(input)
  return box
 }
 function select(options){
  const n=document.createElement('select')
  for(const [value,title] of Object.entries(options))n.add(new Option(String(title),value))
  return n
 }
 function number(initial,min,max){
  const n=document.createElement('input')
  n.type='number';n.min=String(min);n.max=String(max);n.value=String(initial);n.required=true
  return n
 }
 const mode=select(modeNames),count=select({2:2,3:3,4:4,5:5})
 const funds=number(100,1,100000),income=number(30,0,100000)
 const ratio=document.createElement('select')
 for(const value of [0,.25,.5,1,1.5,2,3,5,10])ratio.add(new Option(value===0?'0× · 免费':value+'×',String(value)))
 ratio.add(new Option('自定义','custom'));ratio.value='1'
 const custom=number(1,0,100000);custom.step='any'
 const customBox=field('自定义倍率',custom)
 ratio.onchange=()=>{customBox.hidden=ratio.value!=='custom'}
 customBox.hidden=true
 const seats=el('div','','modelSeats'),hint=el('p','')
 const options={...aiNames}
 for(const key of state.aiModels||[])options[key]=key+' · 可能计费'
 const models=Array.from({length:5},(_,i)=>{
  const n=select(options);n.selectedIndex=i%3;return n
 })
 function update(){
  seats.replaceChildren()
  const auto=mode.value==='ai_only'
  seats.hidden=!auto
  if(auto)models.slice(0,+count.value).forEach((n,i)=>seats.append(field('AI '+(i+1),n)))
  hint.textContent=auto?'每席独立决策，玩家仅观战。内置策略在本机运行，不使用 API。':
   mode.value==='human_only'?'真人自行出价、购买和装备。无需模型或密钥，离线不托管。':
    'AI 竞拍，你负责采购和装备。可配对自己的搭档，未配对时由本地均衡策略竞拍。'
 }
 count.onchange=mode.onchange=update
 update()
 const fields=el('div','','roomFields')
 fields.append(field('游戏模式',mode),field('参赛人数',count),field('初始资金 M$',funds),field('每轮收入 M$',income),field('道具价格倍率',ratio),customBox)
 function create(locked){
  if(!name.value.trim())return warn('请填写房间名称')
  if(!funds.reportValidity()||!income.reportValidity()||(!customBox.hidden&&!custom.reportValidity()))return
  const multiplier=customBox.hidden?+ratio.value:custom.valueAsNumber
  if(!Number.isFinite(multiplier)||multiplier<0)return warn('倍率无效')
  const choices=mode.value==='ai_only'?models.slice(0,+count.value).map(n=>n.value):[]
  action({op:'create',title:name.value,private:locked,gameMode:mode.value,players:+count.value,
   funds:funds.valueAsNumber,income:income.valueAsNumber,itemPriceMultiplier:multiplier,models:choices},r=>{
   drafts.set(channel,$('#body').value);channel=r.id;$('#body').value=''
   if(r.pin){
    const input=el('input','');input.value=r.pin;input.readOnly=true
    $('#title').textContent='邀请房房间码'
    $('#details').replaceChildren(el('p','仅显示一次，请私下分享给已加入宇宙的队友。'),input)
    input.select()
   }else $('dialog').close()
  })
 }
 dialog('百万$人类 · 创建房间',name,fields,hint,seats,el('p','房间名称在宇宙内公开，邀请房需凭码加入。'),
  button('创建邀请房',()=>create(true),'primary'),button('创建公开房',()=>create(false)))
}
$('#send').onsubmit=e=>{
 e.preventDefault()
 const body=$('#body').value,dest=channel
 if(!body.trim()||pending||(state.game&&dest!=='city'))return
 const key=JSON.stringify([dest,body])
 if(key!==msgKey){msgKey=key;msgId=crypto.randomUUID()}
 action({op:'say',channel:dest,body,mid:msgId},()=>{
  if(channel===dest&&$('#body').value===body)$('#body').value=''
  drafts.delete(dest);msgKey=''
 })
}
$('#join').onsubmit=e=>{
 e.preventDefault()
 action({op:'join',name:$('#name').value,code:$('#code').value.trim()},r=>{
  sessionStorage.cityKey=r.token;$('#code').value=''
 })
}
fetch('/city-info',{cache:'no-store'}).then(r=>r.json()).then(info=>{
 if(info.protocol!=='alr-city/1')throw Error()
 $('#endpoint').textContent=info.name+' · 宇宙编号 '+info.city+' · 最多 '+info.capacity+' 人'
 if(sessionStorage.cityId!==info.city){
  delete sessionStorage.cityKey
  sessionStorage.cityId=info.city
 }
 refresh();setInterval(refresh,1000)
}).catch(()=>warn('宇宙服务不可用，请检查端口并刷新'))
if(location.hash){
 $('#code').value=location.hash.slice(1)
 history.replaceState(null,'','/')
 delete sessionStorage.cityKey
}
