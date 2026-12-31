"""Server-owned catalogue. Item id identifies stock, code identifies a rule."""
import json
from pathlib import Path
from security import require
from .rounds import IDENTITIES

PRICES={'普通':5,'优秀':10,'稀有':15,'史诗':25,'传奇':40}
EGG_WEIGHT=.04
SLOTS={False:4,True:3}
ROLES=list(IDENTITIES)
CARDS={}
# phase, trigger, seconds (0 = conditional/round), scope, parameters
RULES="""
D01 7 死亡 0 半径1 20 30
D02 2 封锁 0 敌方程序员
D03 3 强化 0 自身 5
D04 3 强化 0 自身 3
D05 3 首次外伤 0 自身 1
D06 4 潜入 0 最远队后方
D07 7 击杀 0 自身 45 1
D08 3 追击 0 最近政客 6 2
D09 3 加速及首触 0 双方 8 45
D10 6 首触 2 半径2 3 60
P01 2 反制 0 己方程序员 2 5
P02 5 电话 3 半径5 3
P03 3 每5秒 0 己方程序员 4 2 15
P04 7 死亡 6 半径2 4 2
P05 3 首次负面 0 自身
P06 4 离场驱散 0 随机敌队 2
P07 3 基础复制 0 最近敌人
P08 3 分身 0 自身 2
P09 6 首次濒危 0 己方程序员 30 45
P10 3 普攻 0 自身 8 20
G01 4 处决 0 每支敌队
G02 3 宣传 0 全场 3 1
G03 3 短期增益 5 己方全体 3 2
G04 7 首次致命 0 最近友军
G05 3 主动攻击前 5 自身
G06 5 演讲 3 半径4 3
G07 5 拉票 6 最近敌方游民
G08 3 人数最少 0 己方全体 2
G09 3 集火 0 指定敌队 2
G10 7 死亡 0 存活友军 30
U01 6 缺血 0 自身 15 2
U02 3 躺下 5 自身 80 5
U03 4 窃取 0 随机敌人
U04 6 首次受击 2 普攻者 4
U05 0 选用 0 自身
U06 3 短期增益 3 自身 6 6
U07 6 无伤 3 自身 30
U08 6 每5秒 5 自身 1
U09 7 死亡 4 击杀者 45
U10 4 主动离场 0 最近敌人 50
E01 5 绕行 3 最近敌人 30
E02 3 概率改写 0 全场 100
E03 5 消失 5 随机敌人
E04 5 停战 8 指定敌队
E05 3 属性快照 5 自身 1
E06 7 首次死亡 3 自身 50
E07 6 每秒 1 绑定友军 15
E08 3 狂乱 0 最近其他人类 5
"""
TEXT=json.loads(Path(__file__).with_name('cards.json').read_text())
for line in RULES.strip().splitlines():
    code,phase,trigger,seconds,scope,*params=line.split()
    name,role,rarity,desc=TEXT[code]
    target=('team' if code in ('G09','E04') else 'pair' if code=='E07' else
            'all' if code in 'P01 P03 P09 G02 G03 G08 E02 E03'.split() else 'one')
    transferable=code in 'D03 D04 D05 D08 D09 P01 P03 P10 G02 G03 G05 G08 U06 E05 E08'.split()
    CARDS[code]=dict(code=code,name=name,role=role,job=IDENTITIES[role][0],rarity=rarity,
        price=PRICES[rarity],desc=desc,target_type=target,permanent=False,
        kind='彩蛋' if code.startswith('E') else '一次性',phase=int(phase),trigger=trigger,
        seconds=int(seconds),scope=scope,params=list(map(int,params)),stack=code in ('U08','D07'),
        dispel=transferable,steal=transferable,copy=False,block=role=='programmer' and code!='P01',
        handler=code,fx=code,enabled=True)
for role in ROLES:
    job=IDENTITIES[role][0]
    code='A_'+role
    CARDS[code]=dict(code=code,name=job+'应援',role=role,job=job,rarity='优秀',price=10,
        desc='己方'+job+'力量 +1，持续至本局结束。同名限一。',target_type='aura',permanent=True,
        kind='光环',phase=3,trigger='每轮开场',seconds=0,scope=job,params=[1],enabled=True)

def offer(code,key):
    return dict(CARDS[code],id=str(key),stock=1)

def shelf(rng,state):
    pools={k:[c for c,v in CARDS.items() if v['enabled'] and v['kind']==k] for k in ('彩蛋','一次性','光环')}
    result=[]
    regular=False
    for i in range(state['item_count']):
        aura=rng.random()<state['aura_probability']
        kind='光环' if aura else '彩蛋' if regular and rng.random()<EGG_WEIGHT else '一次性'
        regular |= kind=='一次性'
        result.append(offer(rng.choice(pools[kind]),i))
    return result

def choices(game,seat,item,queue=None):
    queue=game.queued[seat] if queue is None else queue
    equipped=[game.inventory[seat][k] for k in queue if k!=item['id']]
    own=game.owned[seat]
    extra={i['unit']:i['extra'] for i in equipped if i['code']=='U05'}
    ids=[i for i,h in enumerate(own) if item['role'] in (h.get('identity'),extra.get(i))]
    enemies=[k for k,hp in game.life.items() if hp and k!=seat]
    err=''
    if item['target_type'] in ('one','pair'):
        ids=[j for j in ids if not any(v['code']==item['code'] and v.get('unit')==j for v in equipped)]
    elif any(v['code']==item['code'] for v in equipped):
        err='同名效果不可重复装备'
    if item['target_type']!='aura' and not ids:
        err='需要未装备该卡的己方'+item['job']
    elif item['code']=='E07' and len(own)<2:
        err='还需另一名友军'
    elif item['code']=='E04' and len(enemies)<2:
        err='停战需要至少三支存活队伍'
    elif item['target_type']=='team' and not enemies:
        err='没有敌方队伍'
    elif item['target_type']=='aura' and any(x['name']==item['name'] for x in game.active[seat]+equipped):
        err='同名光环已装备'
    return dict(units=ids,enemies=enemies,reason=err)

def validate(game,seat,item,queue):
    options=choices(game,seat,item,queue)
    require(not options['reason'],options['reason'])
    kind=item['target_type']
    if kind in ('one','pair'):
        i=item.get('unit')
        require(type(i)==int and i in options['units'],'请选择符合身份的己方人类')
        require(not any(x['code']==item['code'] and x.get('unit')==i for x in
                    (game.inventory[seat][k] for k in queue if k!=item['id'])),'同一人不能重复携带同名卡')
    if kind=='pair':
        j=item.get('ally')
        require(type(j)==int and 0<=j<len(game.owned[seat]) and i!=j,'请绑定另一名友军')
    if kind=='team':
        require(item.get('enemy') in options['enemies'],'请选择存活的敌方队伍')
    if kind in ('all','team'):
        require(not any(game.inventory[seat][k]['code']==item['code'] for k in queue if k!=item['id']),'同名全队效果不叠加')

def buy_reason(game,seat,item):
    held=list(game.inventory[seat].values())+[v for v in game.active[seat] if v['permanent']]
    permanent=item['permanent']
    if sum(v['permanent']==permanent for v in held)>=SLOTS[permanent]:
        return '库存槽位已满'
    if permanent and any(v['name']==item['name'] for v in held):
        return '同名光环已拥有'
    return ''


def select(game,seat,d):
    key=d.get('target')
    require(type(key)==str and key in game.inventory[seat] and type(d.get('selected'))==bool,'道具或操作无效')
    queue,bag=game.queued[seat],game.bags[seat]
    item=game.inventory[seat][key]
    fields={'one':{'unit'},'pair':{'unit','ally'},'team':{'enemy'}}.get(item['target_type'],set()) if d['selected'] else set()
    require(set(d)=={'op','match','target','selected'}|fields,'目标字段无效')
    if d['selected']:
        candidate=dict(item,**{k:d[k] for k in fields})
        if key in queue:
            require(candidate==item,'请先撤回再选目标')
        else:
            validate(game,seat,candidate,queue)
            if item['code']=='U05':
                candidate['extra']=game.job_for(seat,candidate['unit'])
            game.inventory[seat][key]=candidate
            bag.remove(key)
            queue.append(key)
        return dict(extra=candidate.get('extra'))
    if key in queue:
        remaining=[k for k in queue if k!=key]
        for k in remaining:
            validate(game,seat,game.inventory[seat][k],remaining)
        queue.remove(key)
        bag.append(key)
        for k in ('unit','ally','enemy','extra'):
            item.pop(k,None)
    return {}
