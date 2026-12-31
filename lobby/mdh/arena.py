"""Fixed-step server simulation. Never writes to human or equipment records."""
from collections import Counter, deque
from dataclasses import dataclass
import heapq
import math
from math import cos,sin,pi,hypot
import random
from . import rules as R
from .items import CARDS
from .effects import prepare, contact, periodic, death
from .rules import HZ,REACH

STATUS=dict(vote='临时转队',lie='躺平',shield='黄袍护盾',immune='外交豁免',speech='演讲',
            zone='代码污染',rush='临时强化',rest='休息',promise='承诺',orbit='高速绕行',phone='接听电话')


def distance(a,b):
    return hypot(a.x-b.x,a.y-b.y)

@dataclass(eq=False)
class Status:
    code:str
    tag:str
    source:object
    delta:tuple
    until:int
    negative:bool=False
    control:bool=False

class Unit:
    def __init__(self,seat,index,person,x,y):
        self.seat=self.side=seat
        self.i=index
        self.roles={person.get('identity')}
        self.name=person.get('name','人类')
        self.sprite=person.get('sprite','')
        self.x,self.y=x,y
        self.base=tuple(person.get('base',person['stats']))
        self.has_died=False
        self.zone_seen=set()
        self.traits=person.get('tags',[])
        self.raw=tuple(person['stats'])
        self.stat=self.raw
        self.hp=self.cap=self.raw[2]*R.HP_FACTOR
        self.state='alive'
        self.effects=[]
        self.tags=set()
        self.flags=set()
        self.used=set()
        self.focus=self.target_team=self.ally=None
        self.ready=None
        self.contact_tick=None
        self.swung=False
        self.last_hit=0
        self.clone=False
        self.lived=0
        self.stunned=False
        self.binding_ended=False

    def has(self,tag):
        return tag in self.tags

    def once(self,code):
        if code in self.used or code not in self.flags:
            return False
        self.used.add(code)
        return True

    def recalc(self):
        self.tags={e.tag for e in self.effects}
        self.stat=tuple(max(0,v+sum(e.delta[j] for e in self.effects)) for j,v in enumerate(self.raw))
        cap=self.clone_cap if self.clone else self.stat[2]*R.HP_FACTOR
        if self.state in ('alive','hidden'):
            self.hp=min(cap,self.hp+max(0,cap-self.cap))
        self.cap=cap
        self.stunned=any(e.control for e in self.effects)
        if not self.swung and self.contact_tick is not None:
            self.ready=self.contact_tick+R.windup(self.stat[0])

    def export(self):
        return dict(index=self.i,seat=self.seat,hp=self.hp,max_hp=self.cap,name=self.name,
                    sprite=self.sprite,clone=self.clone,state=self.state,alive=self.state=='alive',
                    power=self.stat[1],x=self.x,y=self.y)

class Arena:
    def __init__(self,owned,life,gear=None,seed=0,record=True):
        self.rng=random.Random(seed)
        self.seed=seed
        self.t=0
        self.seats=[s for s in life if life[s]>0]
        self.bombs=0
        self.rows={s:[] for s in life}
        self.units=[]
        self.gear=gear or {}
        self.timers=[]
        self.serial=0
        self.queue=deque()
        self.zones=[]
        self.peace={}
        self.certain=False
        self.record=record
        self.frames=[]
        self.hits=[]
        self.events=[]
        self.proc=set()
        self.amounts=Counter()
        self.counters=set()
        self.reason='victory'
        for slot,s in enumerate(self.seats):
            angle=pi+2*pi*slot/len(self.seats)
            dx,dy=cos(angle),sin(angle)
            for j,h in enumerate(owned[s]):
                depth,lane=divmod(j,6)
                offset=(lane-(min(6,len(owned[s])-6*depth)-1)/2)*.52
                r=R.RADIUS+depth*.65
                u=Unit(s,len(self.units),h,r*dx-offset*dy,r*dy+offset*dx)
                if not u.hp:
                    u.state='dead'
                self.units.append(u)
                self.rows[s].append(u)
        self.bound=max([6]+[hypot(u.x,u.y)+2 for u in self.units])

    def log(self,u,code,msg,target=None,location=None):
        if self.record:
            self.events.append([self.t,u.i,code,msg,target.i if target else -1]+([location] if location else []))

    def trigger(self,u,code,msg='触发',target=None):
        self.proc.add((u.seat,code))
        self.log(u,code,msg+'「'+CARDS[code]['name']+'」',target)

    def after(self,seconds,fn,*args):
        self.serial+=1
        heapq.heappush(self.timers,(self.t+round(seconds*HZ),self.serial,fn,args))

    def alive(self):
        return [u for u in self.units if u.state=='alive']

    def others(self,u,enemy=True):
        return [v for v in self.units if v.state=='alive' and v!=u and (v.side!=u.side)==enemy]

    def near(self,u,pool):
        return min(pool,key=lambda v:(v.x-u.x)**2+(v.y-u.y)**2,default=None)

    def chance(self,p):
        return self.certain or self.rng.randrange(100)<p

    def place(self,u,x,y):
        for n in range(1+len(self.units)*8):
            d=.14*(n//8+1) if n else 0
            a,b=x+d*cos(n*pi/4),y+d*sin(n*pi/4)
            if abs(a)<=self.bound and abs(b)<=self.bound and all(
                    v==u or v.state!='alive' or hypot(v.x-a,v.y-b)>.09 for v in self.units):
                u.x,u.y=a,b
                return

    def add(self,u,code,delta=(0,0,0,0),seconds=0,tag='',source=None,negative=False,control=False,reflect=True):
        if u.state!='alive':
            return
        source=source or u
        if negative and reflect and u.once('P05'):
            self.trigger(u,'P05','免疫并反射',source)
            if source!=u and source.state=='alive':
                self.add(source,code,delta,seconds,tag,u,True,control,False)
            return
        e=Status(code,tag or code,source,delta,self.t+round(seconds*HZ) if seconds else 0,negative,control)
        u.effects.append(e)
        if e.tag=='vote':
            u.side=source.side
        u.recalc()
        self.log(u,code,'获得 '+STATUS.get(e.tag,CARDS[code]['name'])+(' 属性 '+str(delta) if any(delta) else ''))
        if not u.hp:
            self.queue.append((None,u,0,'zero',False))
        return e

    def remove(self,u,e):
        if e in u.effects:
            u.effects.remove(e)
            u.recalc()
            self.log(u,e.code,'结束 '+STATUS.get(e.tag,CARDS[e.code]['name'])+'，属性 '+str(u.stat))
            if e.tag=='vote':
                u.side=next((v.source.side for v in reversed(u.effects) if v.tag=='vote'),u.seat)
            if u.state=='alive' and not u.hp:
                self.queue.append((None,u,0,'zero',False))

    def cleanse(self,u,controls=False):
        for e in u.effects[:]:
            if e.negative and (not controls or e.control):
                self.remove(u,e)

    def heal(self,u,amount,code,source=None):
        if u.state!='alive' or u.hp<=0:
            return 0
        value=min(u.cap-u.hp,amount)
        if value:
            u.hp+=value
            self.amounts[(source or u).seat,code,'heal']+=value
            self.log(u,code,f'恢复 {value} HP')
        return value

    def hurt(self,a,b,amount,code):
        self.queue.append((a,b,amount,code,False))

    def settle(self):
        # All strikes in a wave are committed before death passives start.
        while self.queue:
            dead={}
            wave=self.queue
            self.queue=deque()
            while wave:
                a,b,n,code,moved=wave.popleft()
                if b.state!='alive' or b in dead:
                    continue
                execute=code=='G01'
                normal=code=='hit'
                if code=='zero':
                    if not b.hp:
                        dead[b]=None
                    continue
                if execute:
                    n=b.hp
                if n<=0:
                    continue
                if a!=b and b.has('shield'):
                    self.remove(b,next(e for e in b.effects if e.tag=='shield'))
                    self.trigger(b,'D05','抵挡处决' if execute else '抵挡伤害',a)
                    continue
                if normal and b.has('lie'):
                    n=round(n*(100-CARDS['U02']['params'][0])/100)
                if n>=b.hp and a!=b and not moved and (not execute or R.TRANSFER_EXECUTION) and 'G04' in b.flags:
                    friend=self.near(b,[v for v in self.others(b,False) if v.hp>0])
                    if friend and b.once('G04'):
                        self.trigger(b,'G04','转移致命伤害',friend)
                        wave.appendleft((a,friend,n,code,True))
                        continue
                taken=min(n,b.hp)
                b.hp-=taken
                if taken:
                    b.last_hit=self.t
                    self.amounts[a.seat,code,'damage']+=taken
                    self.log(a,code,('处决 ' if execute else '造成 ')+str(taken)+' HP 伤害',b)
                if normal and self.record:
                    self.hits.append([self.t,a.i,b.i,taken])
                if b.hp<=0:
                    dead[b]=a
                    if execute:
                        self.amounts[a.seat,code,'kills']+=1
                    continue
                if normal and b.once('U04'):
                    self.trigger(b,'U04')
                    self.add(b,'U04',seconds=CARDS['U04']['seconds'],control=True)
                    self.add(a,'U04',seconds=CARDS['U04']['params'][0],control=True,negative=True,source=b)
                if b.hp*100<b.cap*CARDS['P09']['params'][0] and b.once('P09'):
                    self.trigger(b,'P09')
                    self.cleanse(b,True)
                    self.heal(b,CARDS['P09']['params'][1],'P09')
            for b,a in dead.items():
                b.state='dead'
                self.log(b,'dead','死亡')
                if a and a!=b:
                    self.log(a,'kill','击杀',b)
            for b,a in dead.items():
                death(self,b,a)

    def expire(self):
        for u in self.units:
            for e in u.effects[:]:
                if e.until and e.until<=self.t:
                    self.remove(u,e)
                    if e.tag=='lie':
                        self.add(u,'U02',(CARDS['U02']['params'][1],0,0,0))
                    if e.tag=='rush':
                        self.add(u,'U06',seconds=CARDS['U06']['params'][1],tag='rest',control=True)
                    if e.tag=='promise':
                        loss=CARDS['G03']['params'][1]
                        self.add(u,'G03',(0,-loss,0,-loss),negative=True,reflect=False)
        self.settle()
        while self.timers and self.timers[0][0]<=self.t:
            _,_,fn,args=heapq.heappop(self.timers)
            fn(*args)
        self.settle()

    def target(self,u,active):
        mad='E08' in u.flags
        pool=[v for v in active if v!=u and (mad or v.side!=u.side)
              and not v.has('immune') and not v.has('orbit')
              and (not self.peace or frozenset((u.side,v.side)) not in self.peace)]
        if not pool:
            return
        if not mad and (u.flags or u.focus or u.target_team is not None):
            if u.focus in pool:
                return u.focus
            for flag,role in [('D06','programmer'),('D08','politician')]:
                if flag in u.flags:
                    pool=[v for v in pool if role in v.roles] or pool
            if u.target_team is not None:
                pool=[v for v in pool if v.side==u.target_team] or pool
        return self.near(u,pool)

    def step(self):
        active=self.alive()
        moves=[]
        strikes=[]
        for u in active:
            if u.stunned or u.has('orbit'):
                continue
            v=self.target(u,active)
            if not v:
                continue
            d=distance(u,v)
            if d>REACH+1e-7:
                step=min(R.rate(u.stat[3])/HZ,d-REACH)/d
                if step:
                    moves.append((u,(v.x-u.x)*step,(v.y-u.y)*step))
                continue
            if contact(self,u,v):
                continue
            if u.ready is None:
                u.contact_tick=self.t
                u.ready=self.t+R.windup(u.stat[0])
            if self.t>=u.ready:
                strikes.append((u,v))
        self.settle()
        for u,v in strikes:
            if u.state!='alive' or v.state!='alive':
                continue
            u.ready=self.t+HZ*R.ATTACK_SECONDS
            u.swung=True
            for e in u.effects[:]:
                if e.tag=='immune':
                    self.remove(u,e)
            if 'P10' in u.flags and self.chance(CARDS['P10']['params'][1]):
                v=self.near(u,[q for q in self.others(u,False) if not q.has('immune') and not q.has('orbit')])
                self.trigger(u,'P10','幻觉',v)
                if not v:
                    continue
            power=u.stat[1]*R.ATTACK_FACTOR
            if 'U01' in u.flags:
                step_hp,bonus=CARDS['U01']['params']
                extra=(u.cap-u.hp)//step_hp*bonus
                power+=extra
                if extra:
                    self.trigger(u,'U01',f'缺血加攻 +{extra}')
            if v.side==u.target_team:
                power+=CARDS['G09']['params'][0]
            self.hurt(u,v,power,'hit')
        self.settle()
        for u,dx,dy in moves:
            if u.state=='alive' and not u.stunned:
                u.x+=dx
                u.y+=dy
        return moves or strikes

    def run(self):
        prepare(self)
        self.settle()
        for t in range(R.MAX_SECONDS*HZ+1):
            self.t=t
            self.expire()
            viable={u.seat for u in self.units if u.state in ('alive','hidden','waiting')}
            self.peace={pair:end for pair,end in self.peace.items() if end>t and len(viable)>2}
            if len(viable)>1:
                periodic(self)
                self.settle()
            pending=any(u.state in ('hidden','waiting') for u in self.units) or self.bombs
            done=len(viable)<=1 and not pending
            if not done and t<R.MAX_SECONDS*HZ:
                acted=self.step()
                current=self.alive()
                for u in current:
                    u.lived+=1
                done=len({u.seat for u in current})<=1 and not (
                    self.bombs or any(u.state in ('hidden','waiting') for u in self.units))
                if not done and (not acted or all(not u.stat[1] for u in current)) and not self.timers and not self.zones and not self.peace and all(
                        not any(e.until for e in u.effects) and not u.flags.intersection(('P03','U08','E07','U01'))
                        and (not u.stat[1] or not u.stat[3]) for u in current):
                    done=all(not u.stat[1] or all(distance(u,v)>REACH for v in self.others(u)) for u in current)
                    if done:
                        self.reason='stalemate'
            if not done and t==R.MAX_SECONDS*HZ:
                self.reason='limit'
                done=True
            if self.record and (done or t%4==0 or (self.events and self.events[-1][0]==t)):
                self.frames.append([t,[[round(u.x*100),round(u.y*100),u.hp if u.state=='alive' else 0,u.cap,u.state,u.side,
                                        [e.tag for e in u.effects]] for u in self.units]])
            if done:
                break
        if self.record and self.frames:
            # Keep seekable keyframes within the transport's response budget.
            stride=max(1,math.ceil(len(self.frames)*len(self.units)/9000))
            self.frames=self.frames[:-1:stride]+self.frames[-1:]
        return self
