"""Auction and battle staging for playtesting, serialized by Hub.lock."""
from collections import deque
import random
import secrets
from .rounds import IDENTITIES, Round, portrait
from .wallet import Wallet
from .modes import Config
from .combat import resolve
from .items import shelf,choices,select,buy_reason,ROLES,validate
from .rules import LAST_MS,EXTEND_MS,TAGS
from math import ceil
from security import require



def human(i,rng):
    while True:
        base=[0]*4
        for _ in range(22):
            base[rng.choice([j for j,v in enumerate(base) if v<8])]+=1
        person=portrait(rng.choice(list(IDENTITIES)))
        tags=rng.sample(list(TAGS),rng.choices([0,1,2],[50,35,15])[0])
        stats=[max(0,v+sum(TAGS[t][j] for t in tags)) for j,v in enumerate(base)]
        if stats[2]:
            return dict(person,id=str(i),base=base,stats=stats,tags=tags)


class Game:
    def __init__(self,seats,now,funds=100,rng=None,*,income=30,config=None):
        self.config=config or Config(funds=funds,income=income,legacy=True)
        funds,income=self.config.funds,self.config.income
        self.operations=[]
        require(type(income) is int and 0<=income<=100000,'每轮收入须为 0 至 100000 的整数')
        self.income=income
        self.income_paid=False
        rng=rng or random.SystemRandom()
        self.id=secrets.token_hex(8)
        self.clock=Round(len(seats),int(now*1000))
        self.cash={u:Wallet(funds) for u in seats}
        self.strategy={u:'' for u in seats}
        self.limit={u:None for u in seats}
        self.used={u:0 for u in seats}
        self.roster={u:[] for u in seats}
        self.history=[]
        self.private={}
        self.shouts=deque(maxlen=120)
        self.recent={}
        self.last={}
        self.high=None
        s=self.clock.state(int(now*1000))
        self.humans=[human(i,rng) for i in range(s['human_count'])]
        self.items=shelf(rng,s)
        for item in self.items:
            item['base_price']=item['price']
            item['price']=self.config.price(item['base_price'])
        self.seed=rng.randrange(2**32)
        self.extension=0
        self.jobs={}
        self.buy_events=[]
        self.bags={u:[] for u in seats}
        self.number=1
        self.owned={u:[] for u in seats}
        self.inventory={u:{} for u in seats}
        self.queued={u:[] for u in seats}
        self.active={u:[] for u in seats}
        self.started=False
        self.last_buy={}
        self.life={u:30 for u in seats}
        self.bids={}
        self.winner=None
        self.next_round_ms=None

    def next_round(self,now):
        require(self.advance(now)['phase']=='battle' and not self.winner,'不能开启下一轮')
        game=Game(list(self.cash),now,config=self.config)
        game.operations=self.operations
        game.number=self.number+1
        game.life=self.life.copy()
        game.limit=self.limit.copy()
        for item in game.items:
            item['id']=str(game.number)+'-'+item['id']
        for u,wallet in self.cash.items():
            game.cash[u]=Wallet(int(wallet.balance))
            game.active[u]=[item for item in self.active[u] if item['permanent']]
        game.jobs={k:v for k,v in self.jobs.items() if k[0]==game.number}
        game.owned=self.owned
        game.inventory=self.inventory
        game.bags=self.bags
        game.queued=self.queued
        return game

    def job_for(self,u,i):
        n=self.number+int(self.started)
        key=(n,u,i)
        if key not in self.jobs:
            self.jobs[key]=random.Random(f'{self.seed}:{u}:{i}:{n}').choice([r for r in ROLES if r!='wanderer'])
        return self.jobs[key]

    def advance(self,now):
        # Project the unchanged round clock after removing earned overtime.
        elapsed=int(now*1000)-self.extension
        s=self.clock.state(elapsed)
        if s['phase']=='auction' and (s['lot_index'] or 0)<len(self.history):
            s.update(lot_index=len(self.history),remaining_ms=self.clock.start_ms+75000+
                     (len(self.history)+1)*self.clock.lot_ms-elapsed)
        s['auction_duration_ms']+=self.extension
        s['extension_ms']=self.extension
        if s['phase']=='battle':
            if not self.started:
                for u,queue in self.queued.items():
                    for key in queue:
                        validate(self,u,self.inventory[u][key],queue)
                    for key in queue:
                        self.active[u].append(self.inventory[u].pop(key))
                    queue.clear()
                self.started=True
            count=len(self.humans)
        else:
            count=s['lot_index'] or 0
        while len(self.history)<count:
            lot=len(self.history)
            result=dict(lot=lot,winner=None,price=0)
            if self.high:
                u,price,key,ai=self.high
                self.cash[u].capture(key)
                self.roster[u].append(lot)
                self.owned[u].append(dict(self.humans[lot],round=self.number))
                if ai:
                    self.used[u]+=price
                result.update(winner=u,price=price)
                self.high=None
            self.bids.clear()
            self.history.append(result)
        if self.started and not hasattr(self,'results'):
            self.battle_start_ms=self.clock.start_ms+75000+s["auction_duration_ms"]
            self.replay={'before':self.life.copy()}
            self.teams,self.results=resolve(self.owned,self.life,self.number,self.replay,gear=self.active,seed=self.seed)
            duration_ms=ceil(self.replay['frames'][-1][0]*1000/self.replay['hz'])
            self.battle_end_ms=self.battle_start_ms+duration_ms
            live=[k for k,hp in self.life.items() if hp]
            if len(live)==1:
                self.winner=live[0]
            elif len(live)>1:
                self.next_round_ms=self.battle_end_ms+3000
        # Under Hub.lock, settle once even if the first poll skips the countdown.
        if self.started and not self.income_paid and int(now*1000)>=self.battle_end_ms:
            for seat,hp in self.replay['before'].items():
                if hp>0:
                    self.cash[seat].credit(self.income)
            self.income_paid=True
        return s

    def public_lineup(self,seat):
        fields=('id','round','name','sprite','bio','base','stats','tags')
        return dict(seat=seat,
                    humans=[{k:h[k] for k in fields} for h in self.owned[seat]],
                    auras=[i['name'] for i in self.active[seat] if i['permanent']])

    def battle_side(self,seat):
        units=[]
        for unit in self.teams[seat]:
            units.append({k:unit[k] for k in ('name','index','sprite','hp','max_hp','alive','state','clone')})
        return dict(seat=seat,units=units,**self.results[seat],
                    effects=[dict(code=i.get('code'),name=i['name'],permanent=i['permanent']) for i in self.active[seat]])

    def view(self,u,now):
        s=self.advance(now)
        battle=None
        if not self.started:
            # Outstanding bids reserve funds without changing the public balance.
            s['balances']={seat:int(wallet.balance) for seat,wallet in self.cash.items()}
        if self.started:
            s['battle_elapsed_ms']=max(0,int(now*1000)-self.battle_start_ms)
            if self.next_round_ms is not None:
                s['next_round_in_ms']=max(0,self.next_round_ms-int(now*1000))
            battle=dict(replay=self.replay,home=self.battle_side(u),
                        opponents=[self.battle_side(k) for k in self.cash if k!=u])
        def display(item):
            return dict(item,buy_reason=buy_reason(self,u,item),**choices(self,u,item))
        return dict(s,battle=battle,income=self.income,config=self.config.public(),
                    minimum_bid=(self.high[1] if self.high else 0)+1,
                    credited=self.income if self.income_paid and self.replay['before'][u]>0 else 0,
                    life=self.life.copy(),winner=self.winner,seat=u,
                    bids=self.bids.copy(),buy_cd_ms=max(0,ceil((self.last_buy.get(u,-1)+1-now)*1000)),
                    opponents=[] if battle else [self.public_lineup(k) for k in self.cash if k!=u],
                    match=self.id,humans=self.humans,round=self.number,
                    owned=self.owned[u],inventory=[display(self.inventory[u][k]) for k in self.bags[u]],
                    queued=[self.inventory[u][k] for k in self.queued[u]],active=self.active[u],
                    use_round=self.number+int(self.started) if self.life[u] and not self.winner else None,
                    purchases=self.buy_events,
                    items=[] if s['phase']=='human_preview' else [display(i) for i in self.items],
                    balance=int(self.cash[u].balance),available=int(self.cash[u].available),
                    roster=self.roster[u],bag=self.bags[u],history=self.history,
                    strategy=self.strategy[u],limit=self.limit[u],spent=self.used[u],
                    highest_bid=self.high[1] if self.high else None,
                    highest_bidder=self.high[0] if self.high else None)

    def act(self,u,actor,d,now):
        s=self.advance(now)
        require(d.get('match')==self.id,'对局已变更')
        require(self.life[u]>0 and not self.winner,'已淘汰或已结局')
        ai=actor!=u
        if d['op']=='budget':
            require(self.config.mode=='hybrid','本模式不能设置搭档预算')
            n=d.get('limit')
            require(not ai and 'limit' in d and (n is None or (type(n)==int and 0<=n<=100000)))
            strategy=d.get('strategy',self.strategy[u])
            require(isinstance(strategy,str) and len(strategy)<=1500)
            self.strategy[u]=strategy
            self.limit[u]=n
            return {}
        kind=d.get('kind') if d['op']=='trade' else d['op']
        require(type(kind) is str and self.config.permits(kind,ai),'本模式未授权此操作')
        if d['op']=='select_item':
            return dict(select(self,u,d),use_round=self.number+int(self.started))
        require(set(d)=={'op','match','mid','kind','target','price'},'操作字段无效')
        mid,kind,target,price=(d[k] for k in ('mid','kind','target','price'))
        require(isinstance(mid,str) and 0<len(mid)<=80 and type(price)==int and (price>0 or kind=='buy' and price==0))
        key=actor+':'+mid
        if key in self.recent:
            require(self.recent[key]==d,'操作编号冲突')
            return dict(duplicate=True)
        require(s['shop_open'] and now-self.last.get(actor,-1)>=.1,'交易关闭或操作太快')
        self.last[actor]=now
        w=self.cash[u]
        hold=self.high
        if kind=='bid':
            require(target==str(s['lot_index']),'标的已切换')
            require(not hold or price>hold[1],'出价须高于当前价')
            require(not ai or self.limit[u] is None or self.used[u]+price<=self.limit[u],'超过 AI 预算')
            require(price<=w.available+(hold[1] if hold and hold[0]==u else 0),'可用资金不足')
            if hold:
                self.cash[hold[0]].release(hold[2])
            w.hold(key,price)
            self.high=(u,price,key,ai)
            self.bids[u]=price
            if s['remaining_ms']<=LAST_MS:
                self.extension+=EXTEND_MS
        else:
            require(kind=='buy','未知交易')
            item=next((i for i in self.items if i['id']==target),None)
            require(item and item['stock'] and price==item['price'],'已售出或价格不符')
            reason=buy_reason(self,u,item)
            require(not reason,reason)
            require(now-self.last_buy.get(u,-1)>=1,'采购间隔为一秒')
            if price:
                w.hold(key,price)
                w.capture(key)
            self.last_buy[u]=now
            self.inventory[u][target]=item.copy()
            self.buy_events.append(dict(seat=u,id=target,name=item['name']))
            item['stock']=0
            self.bags[u].append(target)
        self.recent[key]=d.copy()
        return dict(accepted=True)
