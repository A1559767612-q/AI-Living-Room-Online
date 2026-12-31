"""Ordered effect registry and lifecycle hooks. Times are server ticks."""
import math
from .items import CARDS
from .rules import HZ,TAGS

HANDLERS={}

def value(k,index=0):
    return CARDS[k]['params'][index]

def duration(k):
    return CARDS[k]['seconds']

def on(*codes):
    def register(fn):
        for code in codes:
            HANDLERS[code]=fn
        return fn
    return register

def dist(a,b):
    return math.hypot(a.x-b.x,a.y-b.y)

def leave(b,u,forced=False):
    if u.state=='alive':
        u.state='forced' if forced else 'left'
        b.log(u,'leave','被迫离场' if forced else '主动离场')

def prepare(b):
    b.zones=[]
    b.bombs=0
    b.ves=[]
    b.strike=[]
    b.shooters=[]
    b.teleports=[]
    b.counts={s:len(b.rows[s]) for s in b.seats}
    entries=[]
    for s in b.seats:
        row=b.rows[s]
        for card in b.gear.get(s,[]):
            if card['code']=='U05':
                row[card['unit']].roles.add(card['extra'])
        for card in b.gear.get(s,[]):
            code=card['code']
            spec=CARDS[code]
            valid=[u for u in row if spec['role'] in u.roles and u.state=='alive']
            if spec['target_type'] in ('one','pair'):
                unit=row[card['unit']]
                valid=[unit] if unit in valid else []
            if not valid:
                continue
            if code=='D02':
                b.ves.extend(valid)
            entries.append((code,card,valid))
    protected={units[0].seat for k,_,units in entries if k=='P01'}
    order=['U05','D02','P07','aura','P01','P05','G02','G03','G08','E02','E05','P08',
           'P06','U03','D06','G01','U10','P02','G06','G07','E03','E04','E01']
    def rank(entry):
        code=entry[0]
        if code.startswith('A_'):
            code='aura'
        return order.index(code) if code in order else order.index('G02')
    b.peaks=None
    executed=False
    staged=[]
    for code,item,units in sorted(entries,key=rank):
        u=units[0]
        if CARDS[code].get('block') and u.seat not in protected and any(v.seat!=u.seat for v in b.ves):
            b.log(u,code,'被封锁「'+CARDS[code]['name']+'」')
            continue
        if code in ('P02','G06','G07','E03','E04','E01'):
            staged.append((code,item,units))
            continue
        if code=='U10' and not executed:
            execute(b)
            executed=True
        units=[v for v in units if v.state=='alive']
        if not units:
            continue
        u=units[0]
        b.log(u,code,'装备「'+CARDS[code]['name']+'」')
        HANDLERS[code](b,u,code,item,units)
        b.settle()
    if not executed:
        execute(b)
    for u,v in b.teleports:
        if u.state=='alive' and v.state=='alive':
            b.place(u,v.x+.22,v.y)
            u.focus=v
            b.log(u,'P01','传送集火',v)
    for code,item,units in staged:
        units=[v for v in units if v.state=='alive']
        if units:
            b.log(units[0],code,'装备「'+CARDS[code]['name']+'」')
            HANDLERS[code](b,units[0],code,item,units)
            b.settle()

@on('D01','D07','D10','P04','P05','P09','G04','G10','U01','U04','U07','U08','U09','E06','E07')
def passive(b,u,k,item,units):
    for v in units:
        v.flags.add(k)
        if k=='E07':
            v.ally=b.rows[v.seat][item['ally']]

@on('U05','D02','E02')
def rule(b,u,k,item,units):
    if k=='E02':
        b.certain=True
    b.trigger(u,k)

@on('D03','D04','D08','D09','P10','U06','E08')
def boost(b,u,k,item,units):
    p=CARDS[k]['params']
    value=p[0]
    stats={'D03':(0,0,0,value),'D04':(value,value,0,value),'D08':(-CARDS['D08']['params'][1],value,0,0),
           'D09':(0,0,0,value),'P10':(0,value,0,0),'U06':(value,)*4,'E08':(value,)*4}
    b.add(u,k,stats[k],CARDS[k]['seconds'],'rush' if k=='U06' else k)
    if k in ('D08','D09','P10','E08'):
        u.flags.add(k)
    b.trigger(u,k)

@on('D05','G05','U02')
def guard(b,u,k,item,units):
    b.add(u,k,tag={'D05':'shield','G05':'immune','U02':'lie'}[k],
          seconds=CARDS[k]['seconds'],control=k=='U02')
    if k!='D05':
        b.trigger(u,k)

@on(*(c for c in CARDS if c.startswith('A_')))
def aura(b,u,k,item,units):
    for v in units:
        b.add(v,k,(0,value(k),0,0))
    b.trigger(u,k)

@on('P07')
def mirror(b,u,k,item,units):
    v=b.near(u,b.others(u))
    if v:
        base=v.base
        u.raw=tuple(max(0,x+sum(TAGS[t][i] for t in u.traits)) for i,x in enumerate(base))
        u.recalc()
        if not u.hp:
            b.queue.append((None,u,0,'zero',False))
        b.trigger(u,k,'复制基础属性',v)

@on('P01')
def counter(b,u,k,item,units):
    enemies=[v for v in b.ves if v.seat!=u.seat]
    for v in units:
        b.add(v,k,(value(k,1),value(k,1),0,0) if enemies else (0,value(k),0,0))
        if enemies:
            nearest=min(dist(v,t) for t in enemies)
            target=b.rng.choice([t for t in enemies if abs(dist(v,t)-nearest)<1e-7])
            b.teleports.append((v,target))
    if enemies:
        b.counters.add(u.seat)
    b.trigger(u,k,'解除封锁' if enemies else '常规强化')

@on('G02','G03','G08','G09','P03')
def team(b,u,k,item,units):
    if k=='G08' and b.counts[u.seat]!=min(b.counts.values()):
        return
    b.trigger(u,k)
    for v in b.rows[u.seat]:
        if k=='G02' and 'programmer' not in v.roles:
            b.add(v,k,(0,value(k,1),0,0),source=u)
        if k=='G03':
            b.add(v,k,(0,value(k),0,value(k)),duration(k),'promise',u)
        if k=='G08':
            b.add(v,k,(value(k),)*4,source=u)
        if k=='G09':
            v.target_team=item['enemy']
        if k=='P03' and v in units:
            b.add(v,k,(value(k,1),value(k),0,0),source=u)
            v.flags.add(k)
    if k=='G02':
        for v in b.others(u):
            if 'programmer' in v.roles:
                b.add(v,k,(0,-value(k),0,0),source=u,negative=True)

@on('E05')
def peak(b,u,k,item,units):
    if not b.peaks:
        b.peaks=[max(v.stat[i] for v in b.alive() if not v.clone)+value(k) for i in range(4)]
    b.add(u,k,tuple(x-y for x,y in zip(b.peaks,u.stat)),duration(k))
    b.trigger(u,k)

@on('P08')
def duplicate(b,u,k,item,units):
    v=type(u)(u.seat,len(b.units),dict(stats=u.stat,name=u.name+'·影',sprite=u.sprite),u.x,u.y)
    v.clone=True
    v.roles=u.roles.copy()
    v.cap=max(1,u.cap//value(k))
    v.hp=max(1,u.hp//value(k))
    v.raw=v.stat=(u.stat[0],u.stat[1]//value(k),u.stat[2],u.stat[3])
    v.clone_cap=v.cap
    b.place(v,u.x+.3,u.y)
    b.units.append(v)
    b.rows[u.seat].append(v)
    b.trigger(u,k,'生成复制体',v)

@on('P06','U03')
def dispel(b,u,k,item,units):
    pool=[(v,e) for v in b.others(u) for e in v.effects
          if not e.negative and CARDS[e.code].get('steal' if k=='U03' else 'dispel')]
    if pool:
        if k=='P06':
            team=b.rng.choice(list(dict.fromkeys(v.side for v,e in pool)))
            keys=list(dict.fromkeys((e.source,e.code) for v,e in pool if v.side==team))
            chosen=b.rng.sample(keys,min(value(k),len(keys)))
            for v,e in pool:
                if v.side==team and (e.source,e.code) in chosen:
                    b.remove(v,e)
                    b.log(v,k,'被驱散 '+e.code)
        else:
            v,e=b.rng.choice(pool)
            b.remove(v,e)
            b.add(u,e.code,e.delta,(e.until-b.t)/HZ if e.until else 0,e.tag)
        b.trigger(u,k)
    if k=='P06':
        leave(b,u)

@on('D06')
def flank(b,u,k,item,units):
    enemies=b.others(u)
    if enemies:
        v=max(enemies,key=lambda x:dist(u,x))
        d=max(.001,dist(v,u))
        b.place(u,v.x+(v.x-u.x)*.48/d,v.y+(v.y-u.y)*.48/d)
        u.flags.add(k)
        b.trigger(u,k)

@on('G01')
def mark(b,u,k,item,units):
    b.shooters.append(u)
    for s in b.seats:
        targets=[v for v in b.rows[s] if v.state=='alive' and not v.clone and s!=u.seat]
        if targets:
            slow=min(v.stat[3] for v in targets)
            b.strike.append((u,b.rng.choice([v for v in targets if v.stat[3]==slow])))

def execute(b):
    for u,v in b.strike:
        b.trigger(u,'G01','举枪',v)
        b.hurt(u,v,v.hp,'G01')
    b.settle()
    for u in b.shooters:
        leave(b,u)
    b.strike.clear()

@on('U10')
def quit_job(b,u,k,item,units):
    v=b.near(u,b.others(u))
    leave(b,u)
    b.trigger(u,k)
    if v and b.chance(value(k)):
        leave(b,v,True)

@on('P02')
def call(b,u,k,item,units):
    for v in sorted(b.others(u),key=lambda v:dist(u,v))[:value(k)]:
        if dist(u,v)<=5:
            b.trigger(u,k,'电话',v)
            b.add(v,k,seconds=duration(k),tag='phone',source=u,negative=True,control=True)

@on('G06')
def speech(b,u,k,item,units):
    b.trigger(u,k)
    for v in b.alive():
        if dist(u,v)<=4:
            b.add(v,k,seconds=duration(k),tag='speech',source=u,control=True,negative=v!=u)
    def finish():
        if u.state=='alive' and not u.has_died:
            for v in b.alive():
                if v.side==u.side:
                    b.add(v,k,(value(k),0,0,0))
    b.after(duration(k),finish)

@on('G07')
def vote(b,u,k,item,units):
    v=b.near(u,[v for v in b.others(u) if 'wanderer' in v.roles])
    if v:
        b.trigger(u,k,'拉票',v)
        b.add(v,k,seconds=duration(k),tag='vote',source=u,negative=True)

@on('E03')
def hide(b,u,k,item,units):
    pool=b.others(u)
    if pool:
        v=b.rng.choice(pool)
        v.state='hidden'
        b.trigger(u,k,'暂时消失',v)
        def back():
            v.state='alive'
            b.place(v,b.rng.uniform(-3,3),b.rng.uniform(-3,3))
            b.log(v,k,'像素重构')
        b.after(duration(k),back)

@on('E04')
def peace(b,u,k,item,units):
    if len(b.seats)>2:
        b.peace[frozenset((u.side,item['enemy']))]=b.t+duration(k)*HZ
        b.trigger(u,k)

@on('E01')
def orbit(b,u,k,item,units):
    v=b.near(u,b.others(u))
    if v:
        u.orbit=v
        b.add(u,k,seconds=duration(k),tag='orbit')
        b.trigger(u,k)
        for second in range(1,duration(k)+1):
            b.after(second,orbit_hit,b,u,v)

def orbit_hit(b,u,v):
    if u.state==v.state=='alive':
        b.hurt(u,v,value('E01'),'E01')

def explode(b,u,x,y,radius,damage,k):
    b.log(u,k,'爆炸',location=[x,y])
    for v in b.alive():
        if math.hypot(v.x-x,v.y-y)<=radius+1e-7:
            b.hurt(u,v,damage,k)
    if k=='D10':
        b.bombs-=1

def contact(b,u,v):
    if u.once('D09'):
        b.trigger(u,'D09','碰撞',v)
        b.hurt(u,v,value('D09',1),'D09')
        b.hurt(v,u,value('D09',1),'D09')
    if u.once('D10'):
        b.trigger(u,'D10','放下外卖',v)
        b.bombs+=1
        b.after(duration('D10'),explode,b,u,u.x,u.y,2,value('D10',1),'D10')
        d=max(dist(u,v),.001)
        for steps in range(value('D10')*10,0,-1):
            x,y=u.x+(u.x-v.x)*steps/(10*d),u.y+(u.y-v.y)*steps/(10*d)
            if max(abs(x),abs(y))<=b.bound:
                u.x,u.y=x,y
                break
        return True
    return False

def death(b,u,killer):
    u.has_died=True
    for bound in b.units:
        if bound.ally is u:
            bound.binding_ended=True
    if killer and killer.state=='alive' and killer.side!=u.side and 'D07' in killer.flags:
        b.trigger(killer,'D07')
        b.heal(killer,value('D07'),'D07')
        b.add(killer,'D07',(0,value('D07',1),0,0))
    if u.once('D01') and b.chance(value('D01')):
        b.trigger(u,'D01')
        explode(b,u,u.x,u.y,1,value('D01',1),'D01')
    if 'P04' in u.flags:
        b.trigger(u,'P04')
        b.zones.append((u,u.x,u.y,b.t+duration('P04')*HZ))
    if 'U09' in u.flags and killer and killer!=u and killer.state=='alive':
        b.trigger(u,'U09','抱住',killer)
        b.add(killer,'U09',seconds=duration('U09'),control=True,negative=True,source=u)
        b.hurt(u,killer,value('U09'),'U09')
    if 'G10' in u.flags:
        b.trigger(u,'G10')
        for v in b.others(u,False):
            b.cleanse(v)
            b.heal(v,value('G10'),'G10',u)
    if u.once('E06'):
        u.state='waiting'
        b.trigger(u,'E06','3秒后复活')
        def revive():
            if u.cap>0:
                u.hp=max(1,u.cap*value('E06')//100)
                u.state='alive'
                u.ready=None
                b.log(u,'E06','复活')
            else:
                u.state='dead'
        b.after(duration('E06'),revive)

def periodic(b):
    for zone in b.zones[:]:
        owner,x,y,end=zone
        for v in b.units:
            inside=v.state=='alive' and b.t<end and v.side!=owner.side and math.hypot(v.x-x,v.y-y)<=2
            old=next((e for e in v.effects if e.tag=='zone' and e.source==owner),None)
            if inside and not old and owner not in v.zone_seen:
                v.zone_seen.add(owner)
                b.add(v,'P04',(-value('P04',1),0,0,-value('P04')),tag='zone',source=owner,negative=True)
            if not inside:
                v.zone_seen.discard(owner)
                if old:
                    b.remove(v,old)
        if end<=b.t:
            b.zones.remove(zone)
    for u in b.alive():
        if u.has('orbit') and u.orbit.state=='alive':
            u.x=u.orbit.x+.5*math.cos(b.t*.4)
            u.y=u.orbit.y+.5*math.sin(b.t*.4)
        if not b.t or not u.flags:
            continue
        if 'U07' in u.flags and (b.t-u.last_hit)%(duration('U07')*HZ)==0 and u.hp<u.cap:
            b.trigger(u,'U07')
            b.heal(u,value('U07'),'U07')
        if b.t%HZ==0 and 'E07' in u.flags and not u.binding_ended and u.ally.state=='alive' and u.hp<u.cap:
            n=min(value('E07'),u.cap-u.hp,u.ally.hp)
            if n:
                b.trigger(u,'E07','转移生命',u.ally)
                b.settle()
                if u.state==u.ally.state=='alive':
                    n=min(n,u.ally.hp,u.cap-u.hp)
                    b.heal(u,n,'E07')
                    b.amounts[u.seat,'E07','transfer']+=n
                    b.hurt(u.ally,u.ally,n,'E07')
                    b.settle()
        if b.t%(5*HZ)==0:
            if 'P03' in u.flags:
                b.hurt(u,u,value('P03',2),'P03')
            if 'U08' in u.flags:
                b.trigger(u,'U08')
                gain=value('U08')
                b.add(u,'U08',(gain,gain,0,gain))
