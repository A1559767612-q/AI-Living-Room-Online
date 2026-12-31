"""One independently discoverable case per card and contract."""
from copy import deepcopy
import random
import threading
import unittest

from lobby.hub import Hub
from lobby.mdh.alpha import Game
from lobby.mdh.arena import Arena,HZ
from lobby.mdh.effects import HANDLERS,prepare,contact,periodic
from lobby.mdh.items import CARDS,TEXT,offer
from lobby.mdh.rounds import portrait
from tests import test_alpha

D,P,G,U='courier','programmer','politician','wanderer'


def person(role,stats=(5,5,6,5)):
    return dict(portrait(role),base=stats,stats=stats,tags=[],round=1,id='0')


def card(k,i=0):
    return dict(offer(k,k),unit=i,enemy='b',ally=1,extra=D)


def arena(roles,gear,run=False):
    owned={s:[person(r) for r in row] for s,row in roles.items()}
    b=Arena(owned,dict.fromkeys(roles,30),gear)
    if run:
        return b.run()
    prepare(b)
    return b


def select(g,k,**kw):
    d=dict(op='select_item',match=g.id,target=k,selected=True)
    d.update({'one':dict(unit=0),'pair':dict(unit=0,ally=1),'team':dict(enemy='b')}.get(CARDS[k]['target_type'],{}))
    return g.act('a','a',dict(d,**kw),80)


def issue(g,k):
    g.bags['a'].append(k)
    g.inventory['a'][k]=offer(k,k)


def game(k):
    g=Game('abc',0,rng=random.Random(42))
    g.owned=dict(a=[person(CARDS[k]['role']),person(G)],b=[person(U),person(P)],c=[person(D),person(G)])
    issue(g,k)
    return g


def hit(b,a,u,n):
    b.hurt(a,u,n,'hit')
    b.settle()


def tick(b,t):
    b.t=t*HZ
    b.expire()
    periodic(b)
    b.settle()


class Contracts(unittest.TestCase):
    def test_registry(self):
        self.assertEqual(len(TEXT),48)
        self.assertEqual(set(CARDS),set(HANDLERS))


def trigger(self,k):
    g=game(k)
    g.owned['b'][0]=person(U,(4,6,7,4))
    b=Arena(g.owned,g.life,dict(a=[card(k)],c=[card('D03')]))
    u,w=b.rows['a']
    v=b.rows['b'][0]
    v.x,v.y=u.x+.5,u.y
    b.certain=k!='E02'
    prepare(b)
    if k in ('D01','P04','U09','G10','E06'):
        w.hp=40
        hit(b,v,u,100)
    if k in ('D05','U04','P09','G04'):
        hit(b,v,u,100 if k=='G04' else 70)
    if k in ('U01','P10'):
        u.hp-=15
        u.ready=0
        b.step()
    if k=='D07':
        u.hp=20
        hit(b,u,v,120)
    if k in ('D09','D10'):
        contact(b,u,v)
        b.settle()
    if k=='P05':
        b.add(u,'P02',source=v,negative=True,control=True)
    if k in ('E07','U07'):
        u.hp=40
    if k in ('D10','P03','G03','G06','U07','U08','E01','E07'):
        tick(b,dict(D10=2,P03=5,G03=5,G06=3,U07=3,U08=5,E01=1,E07=1)[k])
    self.assertIn(('a',k),b.proc)
    checks={
        'D01':v.hp==75,'D02':b.ves==[u],'D03':u.stat[3]==10,'D04':u.stat==(8,8,6,8),
        'D05':u.hp==90 and not u.has('shield'),'D06':b.target(u,b.alive())==b.rows['b'][1],
        'D07':u.hp==65 and u.stat[1]==6,'D08':u.stat==(3,11,6,5),'D09':u.hp==45 and v.hp==60,'D10':v.hp==45,
        'P01':u.stat[1]==7,'P02':v.stunned,'P03':u.hp==75 and u.stat[1]==9,'P04':len(b.zones)==1,
        'P05':v.stunned and not u.stunned,'P06':u.state=='left' and b.rows['c'][0].stat[3]==5,
        'P07':u.stat==v.base,'P08':b.rows['a'][-1].hp==45,'P09':u.hp==65,'P10':w.hp==77,
        'G01':v.state=='dead' and u.state=='left','G02':b.rows['b'][1].stat[1]==2 and w.stat[1]==6,
        'G03':u.stat[1]==3,'G04':w.state=='dead' and u.hp==90,'G05':u.has('immune'),
        'G06':w.stat[0]==8,'G07':v.side=='a','G08':w.hp==120,'G09':w.target_team=='b','G10':w.hp==70,
        'U01':v.hp==98,'U02':u.stunned,'U03':u.stat[3]==10 and b.rows['c'][0].stat[3]==5,
        'U04':u.stunned and v.stunned,'U05':u.roles=={U,D},'U06':u.hp==180,'U07':u.hp==70,
        'U08':u.stat==(6,6,6,6),'U09':v.hp==60 and v.stunned,'U10':v.state=='forced',
        'E01':v.hp==75,'E02':b.certain,'E03':any(x.state=='hidden' for x in b.units),
        'E04':frozenset('ab') in b.peace,'E05':u.stat==(6,7,8,11),'E06':u.state=='waiting',
        'E07':w.hp==75 and u.hp==55,'E08':u.stat==(10,10,11,10)}
    self.assertTrue(checks[k],(u.stat,v.hp,b.events))


def missing(self,k):
    g=game(k)
    g.owned['a']=[]
    with self.assertRaises(ValueError):
        select(g,k)
    self.assertFalse(g.queued['a'])


def illegal(self,k):
    g=game(k)
    with self.assertRaises(ValueError):
        select(g,k,**({'team':dict(enemy='a'),'pair':dict(ally=0)}.get(CARDS[k]['target_type'],dict(unit=-1))))
    self.assertEqual(g.bags['a'],[k])


def cleanup(self,k):
    g=game(k)
    original=deepcopy(g.owned)
    select(g,k)
    g.advance(165)
    self.assertEqual(len(g.active['a']),1)
    nxt=g.next_round(400)
    self.assertEqual(nxt.owned,original)
    for store in (nxt.active,nxt.inventory,nxt.queued,nxt.bags):
        self.assertFalse(store['a'])


def repeated(self,k):
    g=game(k)
    select(g,k)
    select(g,k)
    g.inventory['a']['copy']=offer(k,'copy')
    g.bags['a'].append('copy')
    with self.assertRaises(ValueError):
        select(g,k,target='copy')
    self.assertEqual(g.queued['a'],[k])


def conflict(self,k):
    g=game(k)
    select(g,k)
    b=Arena(g.owned,g.life,dict(a=[g.inventory['a'][k]],c=[card('D02')])).run()
    self.assertEqual(any(e[2]==k and '被封锁' in e[3] for e in b.events),CARDS[k]['block'])
    if CARDS[k]['block']:
        self.assertNotIn(('a',k),b.proc)
    elif k=='P01':
        self.assertIn('a',b.counters)
    else:
        self.assertTrue(any(e[2]==k and '装备' in e[3] for e in b.events))


for code in TEXT:
    for check in (trigger,missing,illegal,cleanup,repeated,conflict):
        setattr(Contracts,'test_'+code+'_'+check.__name__,lambda self,c=code,f=check:f(self,c))


class Combinations(unittest.TestCase):
    def test_lock_counter_and_multi_focus(self):
        roles=dict(a=[D,P],b=[D,P],c=[P,P],d=[P])
        teams={s:[card('D02'),card('E02',1)] for s in 'ab'}
        for s in 'cd':
            teams[s]=[card('P01'),card('P03')]
        b=arena(roles,teams)
        self.assertFalse(b.certain)
        self.assertEqual(b.counters,set('cd'))
        for s in 'cd':
            for u in b.rows[s]:
                self.assertEqual(u.stat[:2],(12,14))
                self.assertIn(u.focus,b.ves)
                self.assertIs(u.focus,b.target(u,b.alive()))
        self.assertEqual(len(b.teleports),3)
        self.assertEqual(sum('被封锁' in e[3] for e in b.events),2)

    def test_execution(self):
        b=arena(dict(a=[G],b=[D],c=[G,G]),dict(a=[card('G01')],b=[card('D05')],
            c=[card('G04'),card('G04',1)]))
        self.assertEqual(b.rows['b'][0].hp,90)
        self.assertFalse(b.rows['b'][0].has('shield'))
        self.assertNotIn(('c','G04'),b.proc)
        self.assertEqual(b.amounts['a','G01','kills'],1)
        b=arena(dict(a=[G],b=[G]),{s:[card('G01')] for s in 'ab'},True)
        self.assertEqual([u.state for u in b.units],['dead','dead'])
        self.assertEqual(b.t,0)

    def test_chain_and_revive(self):
        b=arena(dict(a=[U,D],b=[P]),dict(a=[card(k) for k in ('U05','D01','E06')]+[card('D01',1)],b=[card('E02')]))
        u,v,w=b.units
        v.hp=20
        hit(b,w,u,90)
        self.assertEqual((u.state,v.state),('waiting','dead'))
        self.assertEqual(sum(e[3]=='爆炸' for e in b.events),2)
        tick(b,3)
        self.assertEqual(u.hp,45)
        hit(b,w,u,100)
        self.assertEqual(u.state,'dead')
        self.assertFalse(b.timers)
        self.assertEqual(sum(e[3]=='爆炸' for e in b.events),2)

    def test_delayed_bomb(self):
        b=arena(dict(a=[D],b=[G]),dict(a=[card('D10')]))
        u,v=b.units
        v.x=u.x+.4
        self.assertTrue(contact(b,u,v))
        self.assertFalse(contact(b,u,v))
        hit(b,v,u,100)
        tick(b,2)
        self.assertEqual((b.bombs,v.hp),(0,30))

    def test_employment_and_four_cards(self):
        g=game('U05')
        r=select(g,'U05')['extra']
        k={G:'G05',D:'D04',P:'P08'}[r]
        for c in [k,'U06','U08']:
            issue(g,c)
            select(g,c)
        with self.assertRaises(ValueError):
            select(g,'U05',selected=False)
        self.assertEqual(g.view('a',81)['queued'][0]['extra'],r)
        g.advance(165)
        self.assertEqual(len(g.active['a']),4)
        self.assertTrue(any(e[2]==k for e in g.replay['events']))
        self.assertEqual(g.owned['a'][0]['identity'],U)

    def test_clone_reflect(self):
        b=arena(dict(a=[P],b=[P]),dict(a=[card('P08'),card('P05')],b=[card('P05')]))
        u,v,c=b.units
        self.assertTrue(c.clone)
        self.assertFalse(c.flags)
        self.assertEqual((c.hp,c.stat[1]),(45,2))
        b.add(u,'P02',source=v,control=True,negative=True)
        self.assertTrue(v.stunned)
        self.assertFalse(u.stunned)
        self.assertNotIn('P05',v.used)
        self.assertEqual(len(b.units),3)

    def test_dispel_before_theft(self):
        b=arena(dict(a=[P],b=[U],c=[D]),dict(a=[card('P06')],b=[card('U03')],
                c=[card('D04'),card('D05'),card('A_courier')]))
        self.assertEqual(b.units[0].state,'left')
        self.assertEqual(b.units[1].stat,(5,5,6,5))
        self.assertEqual(b.units[2].stat,(5,6,6,5))
        self.assertFalse(b.units[2].has('shield'))

    def test_hidden_departure_and_vote(self):
        b=arena(dict(a=[P],b=[G]),dict(a=[card('E03')]),True)
        self.assertGreaterEqual(b.t,5*HZ)
        self.assertGreaterEqual(b.hits[0][0],5*HZ)
        b=arena(dict(a=[U],b=[U]),{s:[card('U10')] for s in 'ab'},True)
        self.assertFalse(b.alive())
        self.assertFalse(any(u.has_died for u in b.units))
        b=arena(dict(a=[G],b=[U]),dict(a=[card('G07')]))
        v=b.units[1]
        self.assertEqual((v.side,v.seat),('a','b'))
        tick(b,6)
        self.assertEqual(v.side,'b')

    def test_stamina_and_stalemate(self):
        b=arena(dict(a=[U],b=[P]),dict(a=[card('U06')]))
        u,v=b.units
        hit(b,v,u,100)
        tick(b,3)
        tick(b,9)
        self.assertEqual((u.hp,u.cap,u.stunned),(80,90,False))
        for speed,power in ((0,5),(4,0)):
            b=Arena({s:[person(P,(5,power,6,speed))] for s in 'ab'},dict(a=30,b=30)).run()
            self.assertEqual(b.reason,'stalemate')
            self.assertEqual([v.hp for v in b.units],[90,90])


class Market(unittest.TestCase):
    def setUp(self):
        self.hub=Hub()
        fixture=test_alpha.Alpha()
        self.a,self.b,self.ai,_=fixture.setup_room(self.hub,self.call)
        fixture.now=176.
        self.game=next(iter(self.hub.rooms.values()))['game']
        self.game.items[0]=offer('D03',0)

    def call(self,token,op,**kw):
        return self.hub.call(token,dict(kw,op=op))

    def race(self,pairs):
        barrier=threading.Barrier(2)
        results=[]
        def submit(token,kind):
            barrier.wait(timeout=4)
            try:
                results.append((token,self.call(token,'trade',match=self.game.id,mid='1',
                               kind=kind,target='0',price=5 if kind=='buy' else 99)))
            except ValueError:
                results.append((token,None))
        threads=[threading.Thread(target=submit,args=pair) for pair in pairs]
        for th in threads:
            th.start()
        for th in threads:
            th.join(5)
        self.assertEqual(len(results),2)
        self.assertEqual(sum(bool(r) for _,r in results),1)
        return next(t for t,r in results if r)

    def test_buy_reconnect(self):
        winner=self.race([(self.a,'buy'),(self.b,'buy')])
        self.assertEqual(self.call(winner,'state')['game']['bag'],['0'])
        self.assertTrue(self.call(winner,'trade',mid='1',match=self.game.id,kind='buy',target='0',price=5)['duplicate'])
        state=self.call(winner,'state')['game']
        self.assertEqual((state['balance'],len(state['purchases'])),(95,1))
        self.assertEqual(sum(len(b) for b in self.game.bags.values()),1)

    def test_shared_funds(self):
        winner=self.race([(self.a,'buy'),(self.ai,'bid')])
        self.assertEqual(self.call(self.a,'state')['game']['available'],95 if winner==self.a else 1)


class Boundaries(unittest.TestCase):
    def test_catalog_types(self):
        schema=dict(code=str,name=str,role=str,job=str,kind=str,rarity=str,price=int,desc=str,
            target_type=str,trigger=str,phase=int,seconds=int,scope=str,params=list,stack=bool,
            dispel=bool,copy=bool,steal=bool,block=bool,handler=str,fx=str,enabled=bool)
        for k in TEXT:
            spec=CARDS[k]
            for field,t in schema.items():
                self.assertIs(type(spec[field]),t,(k,field))
            self.assertEqual(spec['handler'],k)
            self.assertTrue(all(type(v) is int for v in spec['params']))
            self.assertTrue(spec['enabled'])

    def test_ownership_slots_and_price(self):
        g=game('D03')
        g.owned['a']=[]
        g.items=[offer('D04',i) for i in range(5)]
        def buy(i,n,price=15):
            return g.act('a','a',dict(op='trade',kind='buy',match=g.id,mid=str(i),
                                     price=price,target=str(i)),n)
        for i,n,p in [(0,74,15),(0,76,1),(9,77,15)]:
            with self.assertRaises(ValueError):
                buy(i,n,p)
        for i in range(3):
            buy(i,78+i)
        with self.assertRaises(ValueError):
            buy(3,81)
        self.assertEqual(g.cash['a'].balance,55)
        self.assertEqual(g.items[3]['stock'],1)
        with self.assertRaises(ValueError):
            select(g,'D03')

    def test_peak_copy_and_tags(self):
        b=arena(dict(a=[G],b=[G]),{s:[card('E05')] for s in 'ab'})
        self.assertEqual([u.stat for u in b.units],[(6,6,7,6)]*2)
        u=dict(person(P,(0,7,6,4)),base=(1,4,6,4),tags=['愤怒'])
        b=Arena(dict(a=[u],b=[person(D)]),dict(a=30,b=30),dict(a=[card('P07')],b=[card('D04')]))
        prepare(b)
        self.assertEqual(b.units[0].stat,(2,8,6,5))

    def test_once_not_per_frame(self):
        b=arena(dict(a=[D],b=[P]),dict(a=[card('D09')],b=[card('P04')]))
        u,v=b.units
        v.x=u.x+.2
        for _ in range(3):
            contact(b,u,v)
            b.settle()
        self.assertEqual(u.hp,45)
        hit(b,u,v,90)
        for _ in range(6):
            periodic(b)
        self.assertEqual(u.stat,(3,5,6,9))
        tick(b,6)
        self.assertEqual(u.stat,(5,5,6,13))

    def test_heal_and_bind(self):
        b=arena(dict(a=[U,U],b=[D]),dict(a=[card('E07'),card('E06',1)]))
        u,v,w=b.units
        v.hp=7
        u.hp=80
        tick(b,1)
        self.assertEqual((u.hp,v.hp,v.state),(87,0,'waiting'))
        tick(b,4)
        self.assertEqual((u.hp,v.hp),(87,45))
        b.heal(u,999,'U07')
        self.assertEqual(u.hp,90)

    def test_direct_death_and_no_target(self):
        b=arena(dict(a=[P],b=[G]),dict(a=[card('P09')],b=[card('G04')]))
        hit(b,b.units[1],b.units[0],90)
        self.assertNotIn(('a','P09'),b.proc)
        self.assertEqual(b.units[0].state,'dead')
        hit(b,b.units[0],b.units[1],90)
        self.assertNotIn(('b','G04'),b.proc)
        self.assertFalse(b.alive())
        g=Game('ab',0)
        g.owned['a']=[person(G)]
        issue(g,'E04')
        with self.assertRaises(ValueError):
            select(g,'E04')

    def test_repeated_overtime(self):
        g=Game('ab',0)
        for i,t in enumerate([84.5,86.5,88.5]):
            g.act('a','a',dict(op='trade',match=g.id,kind='bid',price=i+1,mid=str(i),target='0'),t)
            self.assertEqual(g.advance(t)['remaining_ms'],2500)
        self.assertEqual(g.advance(91)['lot_index'],1)
        self.assertEqual(g.cash['a'].balance,97)
        self.assertEqual(g.advance(151)['phase'],'battle')
