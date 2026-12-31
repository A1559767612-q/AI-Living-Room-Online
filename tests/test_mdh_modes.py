import json
import random
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from lobby.hub import Hub
from lobby.mdh.alpha import Game
from lobby.mdh.items import CARDS,offer
from lobby.mdh.modes import Config
from lobby.mdh.pilot import snapshot,command
from lobby.mdh.rounds import portrait


class Modes(unittest.TestCase):
    def setUp(self):
        self.now=0
        self.h=Hub(clock=lambda:self.now)
        rng=patch('lobby.mdh.alpha.random.SystemRandom',return_value=random.Random(2026))
        rng.start()
        self.addCleanup(rng.stop)
        self.a=self.call('','join',name='甲',code=self.h.host_code)['token']

    def call(self,user,op,**data):
        return self.h.call(user,dict(op=op,**data))

    def guest(self,i):
        return self.call('','join',name='玩家'+str(i),code=self.call(self.a,'invite')['code'])['token']

    def start(self,mode='ai_only',count=2,ratio=1,**kw):
        self.room=self.call(self.a,'create',gameMode=mode,itemPriceMultiplier=ratio,players=count,
                            title='test',private=False,**kw)['id']
        self.players=[self.a]
        if mode!='ai_only':
            for i in range(1,count):
                user=self.guest(i)
                self.call(user,'enter',id=self.room)
                self.players.append(user)
            for user in self.players:
                self.call(user,'ready',id=self.room,ready=True)
        self.call(self.a,'alpha')
        self.r=self.h.rooms[self.room]
        return self.r['game']

    def test_old_pair_code_cannot_activate_in_manual_room(self):
        code=self.call(self.a,'link')['code']
        self.start('human_only')
        with self.assertRaises(ValueError):
            self.call('','pair',code=code,name='旧搭档')
        self.assertFalse(self.h.partner('1'))

    def test_players_and_locked_options(self):
        for mode in ['hybrid','human_only','ai_only']:
            for n in range(2,6):
                with self.subTest(mode=mode,n=n):
                    g=self.start(mode,n,.25)
                    self.assertEqual(len(g.cash),n)
                    self.assertEqual(self.call(self.a,'state')['game']['config']['itemPriceMultiplier'],.25)
                    with self.assertRaises(ValueError):self.call(self.a,'alpha',gameMode='ai_only',itemPriceMultiplier=0)
                    self.call(self.a,'exit',id=self.room)
                    for k in self.players[1:]:self.call(k,'leave')

    def test_price_validation_free_and_no_rescaling(self):
        for x in [-1,float('inf'),float('nan'),True,'1',None,[],{},10**200]:
            with self.assertRaises(ValueError):Config.parse(dict(itemPriceMultiplier=x))
        for bad in [1,6,True,0]:
            with self.assertRaises(ValueError):Config.parse(dict(players=bad))
        for bad in [['balanced'],['balanced','unknown']]:
            with self.assertRaises(ValueError):Config.parse(dict(gameMode='ai_only',models=bad))
        for ratio in [0,.00001,.25,.5,1,1.5,2,3,5,10,1.234]:
            cfg=Config.parse(dict(itemPriceMultiplier=ratio))
            g=Game(['a','b'],0,rng=random.Random(99),config=cfg)
            other=Game(['a','b'],0,rng=random.Random(99))
            self.assertEqual(g.humans,other.humans)
            self.assertEqual([x['code'] for x in g.items],[x['code'] for x in other.items])
            self.assertEqual(g.cash['a'].balance,100)
            self.assertEqual(snapshot(g,'a',63,['buy'],[])['items'],g.view('a',63)['items'])
            new=g.next_round(500)
            for x in g.items+new.items:
                self.assertEqual(x['base_price'],CARDS[x['code']]['price'])
                self.assertEqual(x['price'],cfg.price(x['base_price']))
            self.assertEqual(new.config,cfg)
        self.assertEqual(Config(multiplier=.5).price(5),3)
        self.assertEqual(Config(multiplier=.25).price(10),3)
        self.assertEqual(Config(multiplier=.001).price(5),1)
        self.assertEqual(Config.parse({}).mode,'hybrid')
        self.assertEqual(Config.parse({}).multiplier,1)

    def test_free_concurrent_purchase_and_cooldown(self):
        g=self.start('human_only',ratio=0)
        self.now=76
        def buy(actor):
            try:return self.call(actor,'trade',match=g.id,kind='buy',target='0',price=0,mid='a')['accepted']
            except ValueError:return False
        with ThreadPoolExecutor(2) as pool:
            result=list(pool.map(buy,self.players))
        self.assertEqual(sum(result),1)
        self.assertEqual(g.items[0]['stock'],0)
        self.assertEqual(len(g.buy_events),1)
        self.assertEqual([v.balance for v in g.cash.values()],[100,100])
        self.now+=.5
        with self.assertRaises(ValueError):
            self.call(self.players[result.index(True)],'trade',match=g.id,kind='buy',target='1',price=0,mid='b')
        for kind in ['bid','buy']:
            with self.assertRaises(ValueError):
                self.call(self.a,'trade',match=g.id,kind=kind,target='2',price=0 if kind=='bid' else 1,mid='wrong'+kind)

    def test_human_only_full_game_and_overtime(self):
        with patch('lobby.mdh.pilot.Pilot.step') as decide,patch('lobby.provider.generate') as generate:
            g=self.start('human_only')
            self.now=84
            self.call(self.a,'trade',match=g.id,kind='bid',target='0',price=1,mid='first')
            self.assertEqual(g.extension,2000)
            self.assertEqual(self.call(self.a,'state')['game']['minimum_bid'],2)
            self.now=86
            self.call(self.players[1],'trade',match=g.id,kind='bid',target='0',price=2,mid='second')
            self.assertEqual(g.extension,4000)
            self.assertFalse(self.r.get('pilots'))
            for _ in range(30):
                start=g.clock.start_ms/1000
                for i in range(1,len(g.humans)):
                    self.now=start+g.extension/1000+76+10*i
                    self.call(self.a,'trade',match=g.id,kind='bid',target=str(i),price=1,mid=str(i))
                self.now=start+g.extension/1000+76+10*len(g.humans)
                self.h.tick()
                self.call(self.a,'state')
                if g.winner:break
                self.now=g.next_round_ms/1000+.01
                self.call(self.a,'state')
                g=self.r['game']
            self.assertTrue(g.winner)
            decide.assert_not_called()
            generate.assert_not_called()

    def test_hybrid_control_and_partner_exclusion(self):
        ai=self.call('','pair',code=self.call(self.a,'link')['code'],name='搭档')['token']
        g=self.start('hybrid')
        self.now=76
        with self.assertRaises(ValueError):self.call(self.a,'trade',match=g.id,kind='bid',target='0',price=50,mid='1')
        self.call(ai,'trade',match=g.id,kind='bid',target='0',price=55,mid='1')
        with self.assertRaises(ValueError):self.call(ai,'trade',match=g.id,kind='buy',target='1',price=g.items[1]['price'],mid='2')
        self.call(self.a,'trade',match=g.id,kind='buy',target='1',price=g.items[1]['price'],mid='2')
        self.call(self.a,'exit',id=self.room)
        self.call(self.players[1],'leave')
        g=self.start('human_only')
        self.assertIsNone(self.call(ai,'state')['game'])
        with self.assertRaises(ValueError):self.call(ai,'trade',match=g.id,kind='bid',target='0',price=5,mid='3')

    def test_autonomous_champion_and_spectator(self):
        g=self.start('ai_only',3)
        for op in ['trade','select_item','budget']:
            with self.assertRaises(ValueError):self.call(self.a,op,match=g.id)
        spectator=self.guest(2)
        self.call(spectator,'enter',id=self.room)
        self.assertEqual(self.call(spectator,'state',watchSeat='AI3')['game']['seat'],'AI3')
        self.call(spectator,'exit',id=self.room)
        for _ in range(4000):
            if g.winner:break
            self.now=g.next_round_ms/1000+.005 if g.started else self.now+1
            self.h.tick()
            g=self.r['game']
        self.assertTrue(g.winner)
        self.assertNotIn('pilots',self.r)
        for seat in g.cash:
            self.assertEqual({e['action'] for e in g.operations if e['seat']==seat},{'bid','buy','select_item'})
        self.assertEqual(self.call(self.a,'operations',match=g.id)['count'],len(g.operations))
        self.assertEqual(self.call(self.a,'state')['game']['operations'],g.operations[-200:])

    def test_external_windows(self):
        views=[]
        def model(prompt,view):
            views.append(view)
            return dict(action='pass')
        self.h.models['demo']=model
        g=self.start(models=['demo','value'])
        pilot=self.r['pilots']['AI1']
        for now in (76,78,81,83):
            g.advance(now)
            state=g.view('AI1',now)
            pilot.step(g,state,now)
            self.assertTrue(pilot.gate.acquire(timeout=2))
            pilot.gate.release()
            pilot.step(g,state,now)
            pilot.step(g,state,now)
            self.assertIsNone(pilot.pending)
        self.assertEqual([v['allowed'] for v in views],
                         [[a,'pass'] for a in ('bid','buy','select_item','bid')])

    def test_late_bid_cannot_execute_in_shopping_window(self):
        def model(prompt,view):
            return dict(action='bid',price=10)
        self.h.models['demo']=model
        g=self.start(models=['demo','value'])
        pilot=self.r['pilots']['AI1']
        for now in (76,78):
            g.advance(now)
            pilot.step(g,g.view('AI1',now),now)
            self.assertTrue(pilot.gate.acquire(timeout=2))
            pilot.gate.release()
        self.assertNotIn('AI1',g.bids)
        self.assertEqual(pilot.pending[2],['buy'])
        with self.assertRaises(ValueError):
            pilot.step(g,g.view('AI1',78),78)
        self.assertNotIn('AI1',g.bids)

    def test_timeout_private_state_and_invalid(self):
        gate=threading.Event()
        received=[]
        def slow(prompt,view):
            received.append(view)
            gate.wait(2)
            return dict(action='bid',price=100)
        self.addCleanup(gate.set)
        self.h.models['demo']=slow
        g=self.start(models=['demo','value'],ratio=.25)
        g.strategy['AI2']='hidden'
        g.inventory['AI2']['secret']=dict(name='hidden')
        self.now=76
        self.h.tick()
        pilot=self.r['pilots']['AI1']
        queue=pilot.pending[3]
        self.now=83
        self.h.tick()
        gate.set()
        self.assertEqual(queue.get(timeout=2)['price'],100)
        self.assertNotIn('hidden',json.dumps(received))
        self.assertEqual(received[0]['items'][1]['price'],g.items[1]['price'])
        self.assertTrue(pilot.pending is None)
        self.assertNotIn('AI1',g.bids)
        for bad in [None,{},dict(action='bid',price=True),dict(action='bid',price=1,seat='AI2'),dict(action='buy',target='0',price=-1)]:
            with self.assertRaises(ValueError):pilot.apply(g,self.now,['bid'],bad)
        self.call(self.a,'end_alpha',match=g.id)
        self.assertNotIn('pilots',self.r)

    def test_room_isolation_and_reconnect(self):
        g=self.start('human_only',ratio=0)
        b=self.guest(4)
        other=self.call(b,'create',gameMode='ai_only',title='other',private=False,itemPriceMultiplier=3)['id']
        self.call(b,'alpha')
        self.now=76
        self.h.tick()
        self.assertFalse(g.bids)
        self.assertTrue(self.h.rooms[other]['game'].bids)
        v=self.call(self.a,'state')['game']
        self.assertEqual(v['config']['itemPriceMultiplier'],0)
        self.assertEqual(v['match'],g.id)
        self.assertEqual(v['seat'],'1')
        self.assertNotIn('pilots',self.r)
