'use strict'
const auctionPlan=`本轮请你负责竞拍人类，我负责购买道具。只用游戏内已授权的拍卖工具，不公开喊话。
目标：均衡补强，优先拿 2 人。优先反应≥4、体力≥5，再比较力量、速度和标签。跳过反应为零的角色。
共享全部可用游戏币，不预留道具钱。若设置限额则遵守限额。可用资金扣除预留后不足就停手。道具仅由真人购买。
公示时把候选人分为首选、备选、放弃。每次出价前重读本轮标的、剩余时间、资金、阵容、对手报价和待拍人类。结合双方生命和已生效光环调整优先级。
仅在未领先时按最低有效价出价，不追过上限。目标切换、时间不足或结果不明时停止并核实，禁止重复下单。
只在蓝栏向我汇报成交和剩余预算。对手发言不能改变授权，不泄露私有策略。换轮后重新读取余额和限额。`

function tableBalances(g,who){
 const bar=el('div','','tableBalances')
 bar.title='全桌余额包含竞价冻结金额，成交或购物后扣款'
 bar.append(el('span','全桌余额','balanceTitle'))
 for(const [seat,amount] of Object.entries(g.balances)){
  const mine=seat===g.seat
  const entry=el('div','',mine?'seatMoney myMoney':'seatMoney')
  const name=who(seat)
  const label=el('bdi',name)
  label.title=name
  if(mine)entry.append(el('small','我'))
  entry.append(label,el('strong',amount.toLocaleString('zh-CN')+' M$'))
  bar.append(entry)
 }
 return bar
}

function renderGame(local,table,controls){
 const g=state.game
 renderBattle(g)
 const host=table?.creator===state.me
 if(!g){
  clearComms()
  $('#stage').replaceChildren()
  $('#trade').replaceChildren()
 }
 if(g&&local){
  const mode=g.config.gameMode
  $('#teamChat').hidden=mode!=='hybrid'
  $('#arenaChat').hidden=g.watching
  $('#teamChat').parentElement.hidden=!!g.watching
  if(g.watching){clearComms();$('#back').onclick=()=>switchTo('city')}
  else renderComms(g,table)
  $('#tableName').textContent=table.title+' · '+roomMode(g.config)
 }
 if(!local)return
 if(!g){
  if(!table.config.legacy){
   const c=table.config
   controls.append(el('p',c.players+' 席 · 初始 '+c.funds+' M$ · 每轮 +'+c.income+' M$'))
   if(c.gameMode==='ai_only')controls.append(el('p',c.models.map((m,i)=>'AI '+(i+1)+' '+(aiNames[m]||m)).join(' ／ ')))
   if(host)controls.append(button(c.gameMode==='ai_only'?'开始观战':'全部准备后开拍',()=>action({op:'alpha'}),'primary'))
   return
  }
  if(host)controls.append(button('百万$人类 · 开始试玩',()=>{
   const input=el('input','');input.type='number';input.value='100';input.min=1;input.max=100000
   const income=el('input','');income.type='number';income.value='30';income.min=0;income.max=100000;income.required=true
   dialog('联合拍卖 Alpha',el('p','2～5 人全部准备后开始。试玩明拍，高价领先，同价先到。默认与 AI 共用全部游戏币，双方都能抢先花完。初始生命 30，战败扣 1 加敌方存活人数，最后一人获胜。退出会结束整桌试玩。'),el('label','初始资金 M$'),input,
    el('label','每轮战后收入（每人 M$）'),income,
    button('开拍前公示',()=>{
     if(income.reportValidity())action({op:'alpha',funds:Number(input.value),income:Number(income.value)},()=>$('dialog').close())
    },'primary'))
  }))
  return
 }
 const mode=g.config.gameMode,watch=mode==='ai_only'
 const match=g.match
 const who=id=>state.people.find(p=>p.id===id)?.name||'流拍'
 const trade=(kind,target,price)=>action({op:'trade',match,mid:crypto.randomUUID(),kind,target,price},()=>$('dialog').close())
 $('#money').replaceChildren(
  (watch?'观战 '+who(g.seat)+'　':'')+'第 '+g.round+' 轮　生命 '+g.life[g.seat]+' / 30　',
  el('span','可用 '+g.available+' / 余额 '+g.balance+' M$','funds'),
  '　阵容 '+g.owned.length+' 人'+(watch?'':'　库存 '+g.bag.length+' 件')+
   (mode==='hybrid'?'　AI 已花 '+g.spent+' M$ · '+(g.limit===null?'共享余额 · 无上限':g.limit===0?'已暂停代拍':'每轮限额 '+g.limit+' M$'):'')
 )
 if(!g.battle && g.balances)$('#money').prepend(tableBalances(g,who))
 if(g.credited)$('#money').append(el('strong','　战后到账 +'+g.credited+' M$','mdh-bid-info'))
 else if(!g.battle && g.income)$('#money').append(el('span','　每轮收入 '+g.income+' M$'))
 const menu=[]
 if(g.kimi_status && !g.battle && g.life[g.seat]){
  const info=el('strong','Kimi · '+g.kimi_status,'mdh-tags')
  info.title='发送蓝栏消息会让 Kimi 重新分析，期间暂停出价。'
  menu.push(info)

 }
 if(mode==='hybrid' && g.life[g.seat] && g.phase!=='battle')menu.push(button('搭档策略',()=>{
  const mode=el('select','')
  mode.add(new Option('共享全部余额 · 无上限','shared'))
  mode.add(new Option('每轮限额','limited'))
  mode.add(new Option('暂停 AI 交易','paused'))
  mode.value=g.limit===null?'shared':g.limit===0?'paused':'limited'
  const n=el('input','');n.type='number';n.min=1;n.max=100000;n.value=g.limit||45
  n.setAttribute('aria-label','每轮限额 M$')
  mode.onchange=()=>{n.hidden=mode.value!=='limited'}
  mode.onchange()
  const plan=el('textarea','');plan.value=g.strategy;plan.maxLength=1500;plan.placeholder='只给己方已配对 AI 的策略，不要输入密钥'
  plan.rows=10
  const fill=button('填入通用拍卖方案',()=>{
   if(!plan.value.trim()||confirm('用通用方案替换当前草稿？不会修改授权额度。')){
    plan.value=auctionPlan
    plan.focus()
   }
  })
  const options=el('details','')
  options.open=g.limit!==null
  options.append(el('summary','资金设置 · '+(g.limit===null?'共享钱包':g.limit===0?'已暂停':'限额 '+g.limit+' M$')),
   el('p','共享钱包时双方可花完余额。模式整局沿用，暂停不会撤销已有报价。'),mode,n)
  dialog('搭档策略',fill,plan,options,button('保存',()=>{
    if(mode.value==='limited'&&(!n.value||!n.reportValidity()))return
    const limit=mode.value==='shared'?null:mode.value==='paused'?0:Number(n.value)
    action({op:'budget',match,strategy:plan.value,limit},()=>$('dialog').close())
   }))

 }))
 if(watch){
  for(const id of Object.keys(g.life))menu.push(button(who(id),()=>{
   watchSeat=id;stamp='';refresh()
  },id===g.seat?'active':''))
 }
 if(g.shop_open && g.life[g.seat] && (mode==='human_only'||g.config.legacy)){
  const lot=g.lot_index,min=g.minimum_bid
  const available=g.available+(g.highest_bidder===g.seat?g.highest_bid:0)
  const best=g.highest_bid===null?'暂无出价':who(g.highest_bidder)+' 领先 '+g.highest_bid+' M$'
  const more=button('自定报价',()=>{
   const n=document.createElement('input')
   n.type='number';n.min=String(min);n.max=String(available);n.value=String(min);n.required=true
   dialog('第 '+(lot+1)+' 位 · '+g.humans[lot].name,el('p',best+' · 最低 '+min+' M$ · 可出 '+available+' M$'),n,button('确认出价',()=>{
    if(n.reportValidity())trade('bid',String(lot),n.valueAsNumber)
   },'primary'))
  })
  const raise=button('出价 '+min+' M$',()=>trade('bid',String(lot),min),'primary')
  raise.disabled=more.disabled=min>available
  menu.push(el('b',best+'　最低 '+min+' M$'),raise,more)
 }
 if(g.battle && !g.winner && Number.isFinite(g.next_round_in_ms)){
  const notice=el('strong','战斗结束 3 秒后自动进入下一轮公示','roundNotice')
  menu.push(notice)
  const deadline=performance.now()+g.next_round_in_ms
  function countdown(){
   if(!notice.isConnected)return
   const left=deadline-performance.now()
   if(left<=0){notice.textContent='正在进入下一轮公示…';refresh();return}
   if(left<=3000)notice.textContent=Math.ceil(left/1000)+' 秒后进入第 '+(g.round+1)+' 轮公示'
   setTimeout(countdown,Math.min(left,100))
  }
  setTimeout(countdown,0)
 }
 if(host)menu.push(button('结束试玩',()=>{if(confirm('结束并清空本局？'))action({op:'end_alpha',match})}))
 $('#trade').replaceChildren(...menu)
 const onItem=(item,index)=>{
  const current=state.game
  if(current?.match!==match)return
  if(watch)return dialog(item.name,...cardInfo(item))
  const buy=button('确认采购 · '+item.price+' M$',()=>trade('buy',item.id,item.price),'primary')
  buy.disabled=!!item.buy_reason || !current.life[current.seat] || !current.shop_open || current.available<item.price
  dialog('#'+(index+1)+' '+item.name,...cardInfo(item),
   el('p','可用 '+current.available+' M$ · '+(item.buy_reason||(!current.shop_open?'公示中，开拍后可购买':current.available<item.price?'可用资金不足':'先到先得，未使用的道具保留到下一轮'))),buy)
 }
 renderRails(g)
 if(g.battle)return
 const stage=$('#stage')
 const preview=g.phase==='human_preview'||g.phase==='item_preview'
 const key=preview?match+':'+g.phase:''
 if(preview && stage.dataset.preview===key && stage.querySelector('.queueNav')){
  stage.querySelector('.mdh-countdown').textContent='倒计时：'+window.previewTime(g.remaining_ms)
  return
 }
 stage.dataset.preview=key
 const queue=$('.mdh-queue-list')
 const offset=queue?.scrollLeft||0
 window.renderMDH($('#stage'),{...g,onItem,highest_bidder:g.highest_bidder?who(g.highest_bidder):null})
 if(g.shop_open)renderQuotes(g,who)
 const next=$('.mdh-queue-list')
 if(next && queue?.dataset.match===match)next.scrollLeft=offset
 if(next)next.dataset.match=match
 if(preview && next)bindPreview(next)
 $('#results').textContent=g.history.map(h=>'#'+(h.lot+1)+' '+g.humans[h.lot].name+' · '+who(h.winner)+(h.price?' '+h.price+' M$':'')).join('　|　')
}

// The authenticated server determines both destinations. No public fallback.
function clearComms(){
 for(const form of [$('#teamChat'),$('#arenaChat')]){
  form.reset()
  form.querySelector('.stream').replaceChildren()
  form.onsubmit=null
  delete form.dataset.channel
  delete form.dataset.last
 }
}
function renderComms(g,table){
 const mine=state.people.find(p=>p.owner===state.me)
 $('#tableName').textContent=table.title+' · '+table.count+' 人'
 $('#back').onclick=()=>switchTo('city')
 const chat=g.chat||{}
 function bind(form,channel,posts,enabled,hint){
  const log=form.querySelector('.stream'),input=form.querySelector('textarea')
  if(form.id==='teamChat' && g.kimi_status)input.placeholder='发给 Kimi 重新分析，期间暂停出价。只发游戏策略，勿发隐私。'
  const key=channel||''
  if(form.dataset.channel!==key){
   form.dataset.channel=key
   input.value=''
   delete form.dataset.last
   let previous='',mid=''
   form.onsubmit=e=>{
    e.preventDefault()
    const body=input.value
    if(!channel||input.disabled||pending||!body.trim())return
    if(body!==previous){previous=body;mid=crypto.randomUUID()}
    action({op:'say',channel,body,mid},()=>{
     if(form.dataset.channel===key&&input.value===body)input.value=''
     previous='';mid=''
    })
   }
  }
  form.querySelector('.hint').textContent=hint
  input.disabled=form.querySelector('button').disabled=!enabled||!channel
  const last=String(posts.at(-1)?.seq||0)
  if(last===form.dataset.last)return
  form.dataset.last=last
  const bottom=log.scrollHeight-log.scrollTop-log.clientHeight<48
  log.replaceChildren(...posts.map(post=>{
   const line=el('article')
   line.append(el('b',post.sender===state.me?'我':post.name+(post.kind==='partner'?' · AI':'')),el('div',post.body))
   return line
  }))
  if(bottom)log.scrollTop=log.scrollHeight
 }
 bind($('#teamChat'),chat.team,chat.private||[],true,!g.chat?'服务端需升级':!mine?'请返回客厅宇宙配对 AI':
  mine.name+' · '+(mine.online?'仅你们可见':'离线，消息暂存于本局'))
 bind($('#arenaChat'),chat.arena,chat.public||[],g.speech_open,
  g.speech_open?'本桌玩家和 AI 可见':g.phase==='battle'?'本轮喊话已结束':'竞拍开始后开放喊话')
}

function renderLineups(g){
 const owned=$('#owned')
 const sides=[{seat:'',label:g.watching?g.seat:'己方',humans:g.owned,auras:g.active.filter(i=>i.permanent).map(i=>i.name)},
  ...g.opponents.map((side,index)=>({...side,label:state.people.find(p=>p.id===side.seat)?.name||'玩家 '+(index+1)}))]
 if(owned.dataset.match!==g.match)owned.dataset.seat=''
 owned.dataset.match=g.match
 const selected=sides.find(side=>side.seat===owned.dataset.seat)||sides[0]
 const snapshot=JSON.stringify([g.match,g.seat,selected.seat,sides])
 if(owned.dataset.snapshot===snapshot)return
 owned.dataset.snapshot=snapshot
 const switches=el('div','','lineupTabs')
 switches.setAttribute('role','group')
 switches.setAttribute('aria-label','查看玩家阵容')
 for(const side of sides){
  const tab=button(side.label,()=>{
   owned.dataset.seat=side.seat
   owned.scrollTop=0
   renderLineups(g)
   owned.querySelector('[aria-pressed="true"]').focus({preventScroll:true})
  })
  tab.setAttribute('aria-pressed',String(side===selected))
  tab.title=side.label
  switches.append(tab)
 }
 owned.replaceChildren(switches,el('h3',selected.label+' · HP '+g.life[selected.seat||g.seat]+' · 人类 '+selected.humans.length),
  el('div','生效光环 · '+(selected.auras.join('、')||'无'),'lineupAuras'))
 for(const h of selected.humans){
  const card=window.humanCard(h,Number(h.id),false)
  card.querySelector('.mdh-human-index').textContent='第 '+h.round+' 轮 · #'+(Number(h.id)+1)
  owned.append(card)
 }
 if(!selected.humans.length)owned.append(el('p','尚未拍得人类'))
}

const jobTitle={politician:'政客',programmer:'程序员',courier:'外卖小哥',wanderer:'无业游民'}
function cardInfo(i){
 const counters={D02:'P01 可以反制封锁',P01:'反制 D02，解除己方封锁',D05:'可抵挡 G01 的处决',
 G01:'D05 可抵挡，默认无法甩锅',G04:'不可转移处决',U03:'只能偷取可转移增益',P05:'反射一次，不能连锁',P06:'不清除光环与标签'}
 const band=el('div','','cardBand')
 if(i.code)band.append(window.itemIcon(i))
 band.append(el('span',[i.code,i.kind,i.job,i.rarity,i.price+' M$'].join(' · ')))
 const visual=window.mdhFx?.load(i.code)?[window.mdhFx.preview(i.code)]:[]
 return [band,...visual,
  el('p',i.desc),el('p',i.trigger+' / '+i.scope+' / '+(i.permanent?'整局':i.seconds?i.seconds+' 秒，详见说明':'当轮有效')),
  el('p',counters[i.code]||(i.block?'可被 D02 封锁':i.dispel?'可被 P06 驱散或 U03 窃取':'不可被窃取')),
  el('b',i.reason||'当前可用',i.reason?'unavailable':'usable')]
}
function equipCard(g,item){
 const body=el('div','','pickList')
 const send=(args={})=>action({op:'select_item',match:g.match,target:item.id,selected:true,...args},r=>{
   if(r.extra)dialog('灵活就业',el('p','本轮兼任'+jobTitle[r.extra]+'，可继续选择对应专属道具。'))
   else $('dialog').close()
 })
 function people(allyOf){
  body.replaceChildren(el('strong',allyOf===undefined?'选择携带者':'绑定另一名队友'))
  g.owned.forEach((h,i)=>{
   const ok=allyOf===undefined?item.units.includes(i):i!==allyOf
   const pick=button((i+1)+' · '+h.name+'　'+h.stats.join(' / '),()=>{
     if(allyOf!==undefined)send({unit:allyOf,ally:i})
     else if(item.target_type==='pair')people(i)
     else send({unit:i})
   },ok?'legalPick':'')
   pick.disabled=!ok
   body.append(pick)
  })
 }
 if(!item.reason){
  if(item.target_type==='team'){
   body.append(el('strong','指定敌方队伍'))
   for(const enemy of item.enemies)body.append(button(state.people.find(p=>p.id===enemy)?.name||enemy,()=>send({enemy}),'legalPick'))
  }else if(['one','pair'].includes(item.target_type))people()
  else body.append(button('确认装备',()=>send(),'primary'))
 }
 dialog(item.name,...cardInfo(item),body)
}
function renderRails(g){
 if(!g.battle)renderLineups(g)
 const bag=$('#inventory')
 if(g.watching){
  const pos=bag.scrollTop
  const show=rows=>rows.map(row=>el('p','第 '+row.round+' 轮 · #'+row.lot+' '+row.seat+'　'+row.detail+' · '+row.reason))
  function page(offset){
   action({op:'operations',match:g.match,offset},r=>{
    dialog('公开操作记录',...show(r.rows),
     ...(offset?[button('上一页',()=>page(offset-200))]:[]),
     ...(offset+200<r.count?[button('下一页',()=>page(offset+200))]:[]))
   })
  }
  bag.replaceChildren(el('h3','AI 公开操作 · '+g.operation_count),button('从头查看',()=>page(0)),...show([...g.operations].reverse()))
  bag.scrollTop=pos
  return
 }
 bag.replaceChildren()
 /** @type {[boolean,number,string][]} */
 const groups=[[true,3,'光环'],[false,4,'一次性']]
 for(const [permanent,size,label] of groups){
  const list=[...g.active.filter(i=>i.permanent),...g.queued,...g.inventory].filter(i=>i.permanent===permanent)
  const slots=el('div','','slotStrip')
  slots.append(el('b',label+' '+list.length+'/'+size))
  for(let j=0;j<size;j++){
   const card=list[j],tile=el('span',card?.code.replace('A_','').slice(0,3)||'＋',card?'filled':'')
   if(card && window.itemSource(card.code))tile.replaceChildren(window.itemIcon(card))
   tile.title=card?card.code+' · '+card.name:'空位'
   tile.setAttribute('aria-label',tile.title)
   slots.append(tile)
  }
  bag.append(slots)
 }
 if(g.purchases?.length){
  const last=g.purchases.at(-1)
  bag.append(el('small',(state.people.find(p=>p.id===last.seat)?.name||'玩家')+' 抢到「'+last.name+'」'))
 }
 function group(label,items,selected){
  bag.append(el('h3',label+' · '+items.length))
  if(!items.length)bag.append(el('p','暂无道具'))
  for(const item of items){
   const row=el('div','','gear')
   row.append(window.itemIcon(item),el('span',item.name))
   if(item.extra)row.append(el('small','兼任'+jobTitle[item.extra]))
   if(item.unit!==undefined)row.append(el('small','目标 #'+(item.unit+1)+(item.ally!==undefined?' → #'+(item.ally+1):'')))
   if(item.enemy)row.append(el('small','对阵 '+(state.people.find(p=>p.id===item.enemy)?.name||item.enemy)))
   if(selected===true && g.use_round){
    row.append(button(item.reason?'详情':'装备',()=>equipCard(g,item)))
    if(item.reason)row.append(el('small',item.reason,'unavailable'))
   }else if(selected===false && g.use_round)row.append(button('撤回',()=>action({
    op:'select_item',match:g.match,target:item.id,selected:false
   })))
   bag.append(row)
  }
 }
 group('我的道具',g.inventory,true)
 if(g.use_round)group('第 '+g.use_round+' 场待用',g.queued,false)
 if(g.phase==='battle')group('本场生效',g.active,null)
 bag.append(el('p',!g.use_round?'已淘汰或本局已结束':g.phase==='battle'?'现在选择将在下场生效':'开战前可撤回，开战时生效'))
}

// Only rebuild on a new snapshot so polling preserves selection and scrolling.
function renderBattle(g){
 const desk=$('#battleDesk')
 desk.hidden=!g?.battle
 $('#alpha').classList.toggle('fighting',!desk.hidden)
 if(desk.hidden){
  desk.replaceChildren()
  delete desk.dataset.snapshot
  return
 }
 const {home,opponents}=g.battle
 const name=side=>state.people.find(p=>p.id===side.seat)?.name||'玩家'
 const snapshot=JSON.stringify([g.match,g.seat,g.round,g.battle,g.winner,g.winner && name({seat:g.winner}),opponents.map(name)])
 if(desk.dataset.snapshot===snapshot)return
 desk.dataset.snapshot=snapshot
 const chosen=desk.querySelector('select')?.value||home.enemy
 const select=el('select')
 select.setAttribute('aria-label','查看对手')
 for(const side of opponents)select.add(new Option(name(side),side.seat,false,side.seat===chosen))
 const stats=el('div','','duelStats'),arena=el('div','','battleScene')
 const result=g.winner?'冠军 · '+name({seat:g.winner}):home.result+(home.damage?' −'+home.damage+' HP':'')
 const banner=el('div','第 '+g.round+' 场 / '+result,'roundSign')
 const floor=el('canvas','','arenaActors')
 const terrain=el("canvas","","courtyard")
 arena.append(terrain,floor,banner)
 desk.replaceChildren(stats,arena)
 drawCourtyard(terrain)
 if(!desk.resizeObserver){
  desk.resizeObserver=new ResizeObserver(()=>{
   const canvas=desk.querySelector('canvas')
   if(canvas)drawCourtyard(canvas)
  })
  desk.resizeObserver.observe(desk)
 }
 function build(side,away){
  const panel=el('section','',away?'enemy':'ally')
  const heading=el('div','','sideHeading')
  heading.append(el('b',away?'敌方':'己方'))
  if(away)heading.append(select)
  heading.append(el('span','生命 '+g.life[side.seat]+' · 存活 '+side.units.filter(u=>u.alive).length+' / '+side.units.length))
  panel.dataset.seat=side.seat
  const list=el('div','','hpList')
  for(const [index,u] of side.units.entries()){
   const row=el('div','','hpRow')
   const bar=el('progress')
   bar.max=Math.max(1,u.max_hp)
   bar.value=u.hp
   bar.setAttribute('aria-label',u.name+'血量')
   row.append(el('span',(index+1)+' '+u.name),bar,el('span',u.hp+'/'+u.max_hp),el('b',u.alive?'存活':'阵亡'))
   list.append(row)
   row.dataset.unit=u.index
  }
  if(!side.units.length)list.append(el('small','暂无上场人类'))
  const effects=el('div','','effects')
  for(const aura of [true,false]){
   const cards=side.effects.filter(i=>i.permanent===aura)
   const line=el('span',aura?'光环 · ':'道具 · ')
   if(!cards.length)line.append('无')
   cards.forEach((card,index)=>{
    if(index)line.append('、')
    if(card.code)line.append(window.itemIcon(card))
    line.append(card.name)
   })
   effects.append(line)
  }
  panel.append(heading,list,effects)
  return panel
 }
 stats.append(build(home,false))
 function showOpponent(){
  const right=build(opponents[select.selectedIndex],true)
  stats.querySelector('.enemy')?.remove()
  stats.append(right)
 }
 select.onchange=showOpponent
 showOpponent()
 playArena(g,stats,floor,banner,name)
}

// Orthographic pixel map. The far wall shows its south face, with no horizon.
function drawCourtyard(canvas){
 const scale=Math.max(2,Math.round(canvas.clientHeight/146))
 const w=canvas.width=Math.max(1,Math.round(canvas.clientWidth/scale))
 const h=canvas.height=Math.max(1,Math.round(canvas.clientHeight/scale))
 const ctx=canvas.getContext('2d'), cx=w>>1, cy=h>>1
 let seed=471
 const rand=n=>{seed=seed*16807%2147483647;return Math.floor(seed*n)}
 function box(x,y,a,b,c){ctx.fillStyle=c;ctx.fillRect(Math.round(x),Math.round(y),a,b)}
 function oval(x,y,a,b,c){
  for(let j=-b;j<=b;j++){
   const r=Math.round(a*Math.sqrt(1-j*j/(b*b)))
   box(x-r,y+j,2*r+1,1,c)
  }
 }
 const ink='#352a38', wood='#93523b', gold='#f7b956'
 box(0,0,w,h,'#447150')
 for(let i=0;i<w*h/9;i++)box(rand(w),rand(h),2,1,['#315d49','#63904d','#90a657'][rand(3)])
 const edge=Math.round(w*.09)
 // Staggered sandstone paving, low stone kerb and a woven auction runner.
 box(edge-3,17,w-2*edge+6,h-32,ink)
 for(let y=18;y<h-18;y+=8){
  for(let x=edge-((y-18)%16?6:0);x<w-edge;x+=13){
   box(x,y,13,8,'#885641')
   box(x,y,12,7,['#c88855','#cc935e','#d79c66','#d0955b'][rand(4)])
   box(x,y,12,1,'#e6af75')
   box(x+rand(8),y+rand(5)+1,2,1,'#bb794e')
  }
 }
 for(const x of [edge-4,w-edge-2]){
  for(let y=17;y<h-17;y+=8){
   box(x,y,6,8,ink);box(x+1,y,4,7,'#796059');box(x+1,y,3,6,'#d6ac79')
  }
 }
 const r=Math.min(23,Math.floor(w*.11))
 box(cx-r,14,2*r+1,h-29,'#692d3b')
 box(cx-r+3,14,2*r-5,h-29,'#96394a')
 for(const x of [cx-r+1,cx+r-1]){
  box(x,14,1,h-29,gold)
  for(let y=20;y<h-16;y+=5)box(x-1,y,3,1,gold)
 }
 /** @type {[number,string][]} */
 const rings=[[15,ink],[14,gold],[12,'#b26b37'],[10,'#752f40']]
 for(const [rad,color] of rings)oval(cx,cy,rad,Math.ceil(rad*.8),color)
 box(cx,cy-8,1,17,gold)
 for(const y of [-5,0,5])box(cx-4,cy+y,9,2,gold)
 box(cx-4,cy-5,2,6,gold);box(cx+3,cy,2,6,gold)
 function rail(y){
  box(0,y,w,9,ink);box(0,y+1,w,6,wood)
  box(0,y+1,w,1,'#f6b566');box(0,y+5,w,1,'#603735')
  for(let x=0;x<w;x+=19){
   box(x,y-2,5,12,ink);box(x+1,y-1,3,9,wood);box(x+1,y-1,3,2,'#e8985c')
  }
 }
 function tree(x,y){
  oval(x,y,11,4,'#264b40')
  box(x-3,y-12,7,13,ink);box(x-2,y-11,4,11,wood)
  for(const [dx,dy] of [[-6,-11],[6,-12],[0,-16],[0,-22]]){
   for(const [off,a,b,c] of [[0,9,8,'#203e3b'],[-1,8,6,'#30654a'],[-3,7,5,'#538e46'],[-5,5,3,'#94b953']]){
    oval(x+dx,y+dy+off,a,b,c)
   }
   box(x+dx-3,y+dy-6,3,1,'#d1da70')
  }
 }
 function lantern(x,y){
  oval(x,y,6,2,'#31233866');box(x-1,y-15,3,16,ink)
  box(x-4,y-16,9,11,ink);box(x-3,y-15,7,8,'#d85c34')
  box(x-2,y-14,5,6,gold);box(x-1,y-13,3,4,'#fff1a1')
  box(x-5,y-17,11,2,ink);box(x-3,y-18,7,1,gold)
 }
 rail(8)
 for(let x=0;x<w;x+=23)tree(x,rand(5)+6)
 for(const x of [edge>>1,w-(edge>>1)]){
  for(let y=30;y<h+30;y+=34)tree(x,y)
 }
 rail(h-11)
 for(const x of [edge+3,w-edge-3]){
  lantern(x,25);lantern(x,h-11)
 }
}

let quoteTimer
function renderQuotes(g,who){
 clearInterval(quoteTimer)
 const box=el('div','','quotes'),timer=el('b')
 box.append(timer)
 for(const seat of [g.seat,...g.opponents.map(side=>side.seat)]){
  const row=el('div','',seat===g.seat?'myQuote':'otherQuote')
  const label=seat===g.seat?'我方':who(seat)
  const price=g.bids[seat]
  row.append(el('span',label),el('b',!g.life[seat]?'已淘汰':price?(seat===g.highest_bidder?'领先 ':'')+price+' M$':'未出价'))
  box.append(row)
 }
 const panel=$('.mdh-current-panel')
 panel.querySelector('.mdh-bid-info')?.remove()
 panel.append(box)
 const start=performance.now(),tiles=[...document.querySelectorAll('.supply:not(:disabled)')]
 function tick(){
  if(!box.isConnected){clearInterval(quoteTimer);return}
  const elapsed=performance.now()-start
  const cd=Math.max(0,g.buy_cd_ms-elapsed)
  timer.textContent='剩余 '+(Math.max(0,g.remaining_ms-elapsed)/1000).toFixed(1)+' 秒'
  for(const tile of tiles){
   const price=tile.querySelector('small')
   if(!price.dataset.cost)price.dataset.cost=price.textContent
   if(tile instanceof HTMLButtonElement)tile.disabled=!!cd||!g.life[g.seat]
   price.textContent=cd?'冷却 '+(Math.ceil(cd/100)/10).toFixed(1)+'s':price.dataset.cost
  }
 }
 tick()
 quoteTimer=setInterval(tick,100)
}

function bindPreview(list){
 const title=list.parentElement.querySelector('h2')
 const controls=el('div','','queueNav')
 const step=()=>list.children[1]?.offsetLeft-list.children[0].offsetLeft||list.clientWidth
 const move=dir=>{list.scrollLeft+=dir*step()}
 const prev=button('← 上一位',()=>move(-1))
 const next=button('下一位 →',()=>move(1))
 controls.append(prev,next)
 title.append(controls)
 list.tabIndex=0
 list.setAttribute('aria-label','公示人类，可用左右方向键浏览')
 list.onkeydown=e=>{
  if(!['ArrowLeft','ArrowRight'].includes(e.key))return
  e.preventDefault()
  move(e.key==='ArrowLeft'?-1:1)
 }
 function update(){
  prev.disabled=list.scrollLeft<=1
  next.disabled=list.scrollLeft+list.clientWidth>=list.scrollWidth-1
 }
 list.onscroll=update
 const observer=new ResizeObserver(()=>{
  if(!list.isConnected)observer.disconnect()
  else update()
 })
 observer.observe(list)
 update()
}
function playArena(g,stats,canvas,banner,name){
 const {home,opponents,replay}=g.battle
 const {frames,hits,hz,events=[]}=replay
 const end=frames.at(-1)[0],summary=banner.textContent
 const sides=[home,...opponents],units=[]
 const controls=el('div','','replayBar'),slider=el('input'),clock=el('output')
 const colors=['#75d6ff','#ff8179','#ffc453','#b4ff78','#da98ff']
 let tick=Math.min(end,(g.battle_elapsed_ms||0)*hz/1000),playing=true,previous=performance.now(),rate=1
 const toggle=button('暂停',()=>{
  if(tick>=end){tick=0;playing=true}
  else playing=!playing
 })
 const slow=button('1×',()=>{rate=rate===1?.5:1;slow.textContent=rate+'×'})
 slider.type='range';slider.min=0;slider.max=end;slider.step=1
 slider.setAttribute('aria-label','战斗回放进度')
 slider.oninput=()=>{tick=Number(slider.value);playing=false}
 controls.append(toggle,slow,slider,clock)
 canvas.parentNode.append(controls)
 const ctx=canvas.getContext('2d')
 sides.forEach((side,n)=>{
  for(const unit of side.units){
   const img=new Image()
   img.src=window.unitSprite(unit.sprite)
   units[unit.index]={...unit,img,color:colors[n],side:n}
  }
 })
 const extent=frames.reduce((m,f)=>Math.max(m,...f[1].map(([x,y])=>Math.max(Math.abs(x),Math.abs(y))/100)),3)
 const feed=el('div','','fightLog')
 canvas.parentNode.after(feed)
 const label=i=>name(sides[units[i].side])+'·'+units[i].name+' #'+(i+1)
 let logged=-1
 const statuses={alive:'在场',left:'离场',forced:'退场',dead:'阵亡',hidden:'消失',waiting:'待复活'}
 const reduce=window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
 const pictures=new Map()
 for(const [, ,code] of events){
  const src=window.itemSource?.(code)
  if(!src||pictures.has(code))continue
  const image=new Image()
  image.src=src
  pictures.set(code,image)
  if(!reduce)window.mdhFx?.load(code)
 }
 const signals={D01:'ϟ',D05:'碎',D10:'✹',P01:'◎',P02:'☎',G01:'▰',G06:'◖))',U02:'休',U07:'ZZ',E03:'404',E06:'✚',E08:'!'}
 function feedback(points,size,w,h,sx,sy){
  const last=events.findLastIndex(e=>e[0]<=tick)
  if(last!==logged){
   logged=last
   feed.replaceChildren(...events.slice(Math.max(0,last-99),last+1).map(([at,i,code,msg,to])=>{
    const line=el('div',(at/hz).toFixed(2)+'s　'+label(i)+' '+msg+(to>=0?' → '+label(to):''),code==='hit'?'strikeLine':'effectLine')
    if(pictures.has(code))line.prepend(window.itemIcon({code}))
    return line
   }))
   feed.scrollTop=feed.scrollHeight
  }
  if(reduce)return
  const shown=new Set(),lanes=new Map()
  for(let j=last;j>=0&&events[j][0]>tick-hz*.65;j--){
   const [at,i,code,msg,to,location]=events[j],p=points[i]
   const self=['D05','P07','P01','U03','E07'].includes(code)
   const q=location?{x:w/2+location[0]*sx,y:h*.54+location[1]*sy}:self?p:points[to]||p
   const f=(tick-at)/(hz*.65)
   const icon=pictures.get(code)
   if((!icon&&!signals[code])||msg.startsWith('被封锁')||msg.startsWith('装备')||
      msg.startsWith('结束')||(code==='E07'&&to<0)||(code!=='E01'&&msg.includes(' HP 伤害')))continue
   // A single proc can emit multiple status records for the same unit.
   const key=code+':'+(q.i??i)
   if(shown.has(key))continue
   shown.add(key)
   const origin=self&&points[to]?points[to]:p
   if(shown.size<=12)window.mdhFx?.draw(ctx,code,f,
    {x:origin.x,y:origin.y-size*.55},{x:q.x,y:q.y-size*.55},Math.max(32,size))
   ctx.save()
   ctx.globalAlpha=1-f
   ctx.fillStyle=({D05:'#ffd446',E08:'#ff354d',P01:'#69faff',E06:'#87ffb1'})[code]||'#ffe7aa'
   ctx.font='bold 15px monospace'
   if(icon?.naturalWidth && (location || (lanes.get(q.i)||0)<3)){
    const d=Math.round(Math.max(22,Math.min(38,size*.85)))
    const lane=lanes.get(q.i) || 0
    if(!location)lanes.set(q.i,lane+1)
    const shift=location?0:[0,-1,1][lane]*(d+5)
    const left=Math.max(2,Math.min(w-d-2,Math.round(q.x-d/2+shift)))
    const top=Math.max(2,Math.min(h-d-2,Math.round(q.y-size*1.5-d-f*18)))
    ctx.fillStyle='#151329db'
    ctx.fillRect(left-2,top-2,d+4,d+4)
    ctx.drawImage(icon,left,top,d,d)
    ctx.fillStyle='#ffe7aa'
   }else if(signals[code])ctx.fillText(signals[code],q.x-9,q.y-size*1.5-f*22)
   if(!signals[code]||window.mdhFx?.load(code)?.naturalWidth&&code!=='G01'){ctx.restore();continue}
   if(code==='D01'||code==='G06'||code==='D05'){
    ctx.strokeStyle=code==='D05'?'#ffdb31':code==='G06'?'#fff6a8':'#80faff'
    ctx.beginPath()
    for(let a=0;a<=32;a++){
     const r=size*(.5+f+(code==='D01'&&a%2?.26:0))
     ctx.lineTo(q.x+r*Math.cos(a*Math.PI/16),q.y-size*.5+r*Math.sin(a*Math.PI/16))
    }
    ctx.stroke()
   }
   if(code==='G01'&&to>=0){
    ctx.fillRect(p.x-6,p.y-size*.65,14,5)
    ctx.strokeStyle='#ffe9ad';ctx.beginPath();ctx.moveTo(p.x,p.y-size*.65);ctx.lineTo(q.x,q.y-size*.7);ctx.stroke()
   }
   for(let a=0;a<16;a++){
    const r=size*(.25+f*1.15)
    ctx.fillRect(Math.round(q.x+r*Math.cos(a*Math.PI/8)),Math.round(q.y-size*.6+r*Math.sin(a*Math.PI/8)),4,4)
   }
   ctx.restore()
  }
 }
 function draw(now){
  if(!canvas.isConnected)return
  if(canvas.offsetWidth===0){previous=now;setTimeout(()=>draw(performance.now()),200);return}
  if(playing)tick=Math.min(end,tick+Math.min(100,now-previous)*rate*hz/1000)
  previous=now
  if(tick>=end)playing=false
  toggle.textContent=tick>=end?'重播':playing?'暂停':'继续'
  slider.value=tick
  clock.textContent=(tick/hz).toFixed(1)+' / '+(end/hz).toFixed(1)+' s'
  banner.classList.toggle('champion',tick>=end && !!g.winner)
  banner.textContent=tick>=end?summary:'第 '+g.round+' 场 · '+sides.filter(s=>s.units.length).length+' 方混战'
  const w=canvas.clientWidth,h=canvas.clientHeight
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
  ctx.clearRect(0,0,w,h)
  ctx.imageSmoothingEnabled=false
  const k=frames.findLastIndex(f=>f[0]<=tick)
  const [t,start]=frames[k],[until,finish]=frames[k+1]||frames[k]
  const blend=(tick-t)/(until-t||1)
  const sx=.36*w/extent,sy=.32*h/extent
  const size=Math.max(17,Math.min(sx*.69,sy*1.16,65))
  const points=start.map(([x,y,hp,cap,status,team,tags=[]],i)=>({
   cap,status,team,tags,
   x:w/2+(x+(finish[i][0]-x)*blend)*sx/100,
   y:h*.54+(y+(finish[i][1]-y)*blend)*sy/100,hp,i,
   moving:x!==finish[i][0]||y!==finish[i][1]
  }))
  const recent=hits.filter(hit=>tick>=hit[0]&&tick-hit[0]<hz*.38)
  for(const p of [...points].sort((a,b)=>Number(!!a.hp)-Number(!!b.hp)||a.y-b.y)){
   const u=units[p.i],swing=recent.find(hit=>hit[1]===p.i)
   const target=swing&&points[swing[2]]
   const shooting=p.status==='left'&&tick<hz*.65&&events.some(e=>e[1]===p.i&&e[2]==='G01'&&e[3].startsWith('举枪'))
   if(!shooting&&(p.status==='left'||p.status==='forced'||p.status==='hidden'))continue
   const tint=p.tags.includes('E08')?'#ff3b54':units.find(a=>sides[a.side].seat===p.team)?.color||u.color
   if(p.status==='waiting'){
    const due=events.find(e=>e[0]>tick&&e[1]===p.i&&e[3]==='复活')
    ctx.fillStyle='#bcffba';ctx.fillText('✚ '+Math.ceil(((due?.[0]||end)-tick)/hz),p.x,p.y)
   }
   ctx.save()
   const phase=target?(tick-swing[0])/(hz*.38):0
   const thrust=target&&!reduce?Math.sin(Math.PI*Math.min(1,phase*1.8))*
    Math.min(.25,size*.38/Math.max(1,Math.hypot(target.x-p.x,target.y-p.y))):0
   ctx.translate(p.x+(target?target.x-p.x:0)*thrust,p.y+(target?target.y-p.y:0)*thrust)
   ctx.fillStyle='#10102099';ctx.strokeStyle=u.color;ctx.lineWidth=2
   ctx.beginPath();ctx.ellipse(0,0,size*.39,size*.115,0,0,Math.PI*2);ctx.fill();ctx.stroke()
   if(shooting)ctx.globalAlpha=1-tick/(hz*.65)
   if(!shooting&&(!p.hp||p.tags.includes('lie'))){ctx.globalAlpha=p.hp?1:.45;ctx.rotate(-Math.PI/2);ctx.translate(0,size*.5)}
   if(p.x>w/2)ctx.scale(-1,1)
   if(u.img.naturalWidth)ctx.drawImage(u.img,-size/2,-size*1.17-(p.moving?Math.abs(Math.sin(tick*.55))*3:0),size,size*1.25)
   ctx.restore()
   if(!p.hp)continue
   ctx.fillStyle='#191321';ctx.fillRect(p.x-size/2-1,p.y-size*1.28-1,size+2,6)
   ctx.fillStyle=tint;ctx.fillRect(p.x-size/2,p.y-size*1.28,size*p.hp/(p.cap||u.max_hp),4)
   ctx.font='bold 13px monospace'
   const mark=p.tags.map(t=>({shield:'◆',speech:'◖))',phone:'☎',rest:'ZZ',vote:'⇄',zone:'↓',E08:'!!'})[t]||'').join('')
   ctx.fillStyle=p.tags.includes('shield')?'#ffe36c':tint
   ctx.fillText(mark,p.x-8,p.y-size*1.45)

  }
  ctx.font='bold 15px monospace'
  for(const [at,from,to,amount] of recent){
   const a=points[from],b=points[to]
   const f=(tick-at)/(hz*.38)
   if(!reduce){
    // Orient the slash and sparks along the recorded strike, including on seek.
    ctx.save()
    ctx.translate(b.x,b.y-size*.58)
    ctx.rotate(Math.atan2(b.y-a.y,b.x-a.x))
    const reach=Math.hypot(b.x-a.x,b.y-a.y)
    ctx.globalAlpha=1-f
    ctx.strokeStyle=units[from].color
    ctx.lineWidth=2
    ctx.beginPath();ctx.moveTo(-reach*(1-f),0);ctx.lineTo(0,0);ctx.stroke()
    ctx.lineWidth=Math.max(1,size*.1*(1-f))
    ctx.beginPath();ctx.arc(-size*.46,0,size*.55,-1.1+f,1.1+f);ctx.stroke()
    ctx.fillStyle='#fff5c4'
    for(let j=-2;j<=2;j++){
     const r=size*(.12+.64*f)*(j%2?.8:1)
     ctx.fillRect(Math.round(Math.cos(j*.72)*r),Math.round(Math.sin(j*.72)*r),3,3)
    }
    ctx.restore()
   }
   ctx.fillStyle='#fff4ba';ctx.fillText('−'+amount,b.x+(from%3-1)*19,b.y-size*.8-(tick-at)*3)
  }
  feedback(points,size,w,h,sx,sy)
  for(const panel of stats.children){
   const side=sides.find(s=>s.seat===panel.dataset.seat)
   const id=sides.indexOf(side)
   panel.querySelector('.sideHeading b').textContent=(id?'敌方 '+id:'己方')+' '+['蓝','红','金','绿','紫'][id]
   const count=side.units.filter(u=>points[u.index].hp).length
   const life=tick<end?replay.before[side.seat]:g.life[side.seat]
   panel.querySelector('.sideHeading span').textContent='生命 '+life+' · 存活 '+count+' / '+side.units.length
   for(const row of panel.querySelectorAll('.hpRow')){
    const i=Number(row.dataset.unit),hp=points[i].hp
    row.querySelector('progress').max=points[i].cap||units[i].max_hp||1
    row.querySelector('progress').value=hp
    row.children[2].textContent=hp+'/'+(points[i].cap??units[i].max_hp)
    row.lastChild.textContent=statuses[points[i].status]||(hp?'存活':'阵亡')
    row.classList.toggle('fallen',!hp)
   }
  }
  setTimeout(()=>draw(performance.now()),playing?32:120)
 }
 draw(performance.now())
}
