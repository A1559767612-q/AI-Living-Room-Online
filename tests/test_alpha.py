import json
import os
import threading
import unittest
from lobby.hub import Hub
from lobby.mdh.items import offer
from lobby.mdh.rounds import portrait
from lobby.partner import Partner, request
from lobby.server import make_server


class Alpha(unittest.TestCase):
    def setup_room(self,hub,call):
        self.now=100.
        hub.clock=lambda:self.now
        host=call('', 'join',name='A',code=hub.host_code)['token']
        guest=call('', 'join',name='B',code=call(host,'invite')['code'])['token']
        table=call(host,'create',title='alpha',private=False)['id']
        call(guest,'enter',id=table)
        for k in (host,guest):
            call(k,'ready',id=table,ready=True)
        ai=call('','pair',code=call(host,'link')['code'],name='robot')['token']
        call(host,'alpha',funds=100)
        return host,guest,ai,table

    def test_battle_visibility(self):
        hub=Hub()
        def call(k,op,**kw):
            return hub.call(k,dict(kw,op=op))
        a,b,ai,_=self.setup_room(hub,call)
        game=next(iter(hub.rooms.values()))['game']
        game.items[:2]=[offer('A_programmer',0),offer('D03',1)]
        self.now=176.
        g=call(a,'state')['game']
        self.assertIsNone(g['battle'])
        call(a,'trade',match=g['match'],mid='bid',kind='bid',target='0',price=1)
        for i,item in enumerate(g['items'][:2]):
            self.now+=1
            call(a,'trade',match=g['match'],mid=str(i),kind='buy',target=item['id'],price=item['price'])
        call(a,'select_item',match=g['match'],target='0',selected=True)
        self.now=245.
        home=call(ai,'state')['game']['battle']['home']
        enemy=call(b,'state')['game']['battle']['opponents'][0]
        self.assertEqual(home,enemy)
        self.assertEqual(set(enemy),{'seat','units','effects','result','damage','enemy'})
        self.assertEqual(len(enemy['effects']),1)
        self.assertEqual(enemy['units'][0]['hp'],g['humans'][0]['stats'][2]*15)
        self.assertTrue(enemy['units'][0]['alive'])

    def test_lineup_privacy(self):
        from lobby.mdh.alpha import Game
        game=Game(['one','two','three'],0)
        game.active['one']=[dict(name='光环',permanent=True),dict(name='秘密效果',permanent=False)]
        game.inventory['one']['x']=dict(name='预选秘密',permanent=True)
        game.queued['one'].append('x')
        for now in (1,61,86):
            if now==86:
                game.act('one','one',dict(op='trade',match=game.id,mid='1',kind='bid',target='0',price=1),76)
            view=game.view('two',now)
            self.assertEqual(len(view['opponents']),2)
            side=view['opponents'][0]
            self.assertEqual(set(side),{'seat','humans','auras'})
            self.assertEqual(side['auras'],['光环'])
            self.assertNotIn('秘密',json.dumps(view,ensure_ascii=False))
            self.assertEqual(len(side['humans']),int(now>=85))

    def test_selection_boundary(self):
        hub=Hub()
        def call(k,op,**kw):
            return hub.call(k,dict(kw,op=op))
        a,b,ai,_=self.setup_room(hub,call)
        def view():
            return call(a,'state')['game']
        self.now=175.
        next(iter(hub.rooms.values()))['game'].items[:3]=[
            offer('A_'+role,i) for i,role in enumerate(('programmer','politician','courier'))]
        match=view()['match']
        for item in view()['items'][:3]:
            call(a,'trade',match=match,mid=item['id'],kind='buy',target=item['id'],price=item['price'])
            self.now+=1
        def select(k,target,on=True):
            return call(k,'select_item',match=match,target=target,selected=on)
        for k in (ai,b):
            with self.assertRaises(ValueError):
                select(k,'0')
        self.assertEqual(select(a,'0')['use_round'],1)
        select(a,'0')
        select(a,'1')
        select(a,'1',False)
        self.now=245.
        self.assertEqual(select(a,'1')['use_round'],2)
        self.assertEqual([i['id'] for i in view()['active']],['0'])
        with self.assertRaises(ValueError):
            call(b,'next_round',match=match)
        with self.assertRaises(ValueError):
            call(a,'next_round',match=match)
        self.now=248.
        with self.assertRaises(ValueError):
            select(a,'2')
        match=view()['match']
        self.assertEqual(select(a,'2')['use_round'],2)
        self.now+=145
        self.assertEqual([i['id'] for i in view()['active']][-2:],['1','2'])
        self.assertFalse(view()['queued'])

    def test_auto_round_after_last_frame(self):
        hub=Hub()
        def call(k,op,**kw):
            return hub.call(k,dict(kw,op=op))
        a,b,ai,t=self.setup_room(hub,call)
        game=hub.rooms[t]['game']
        for seat,person in zip(game.owned,game.humans):
            game.owned[seat].append(dict(person,round=1,stats=[6,3,6,2]))
        self.now=245.
        g=call(b,'state')['game']
        replay=g['battle']['replay']
        duration=replay['frames'][-1][0]/replay['hz']
        self.assertGreater(duration,0)
        self.now=245+duration-.001
        self.assertEqual(call(b,'state')['game']['balance'],100)
        self.now=245+duration
        for key in (a,b,ai,a,b):
            snapshot=call(key,'state')['game']
            self.assertEqual((snapshot['balance'],snapshot['available'],snapshot['credited']),(130,130,30))
        self.now=245+duration+2.999
        self.assertEqual(call(a,'state')['game']['round'],1)
        self.now=245+duration+3
        new=call(b,'state')['game']
        self.assertEqual((new['round'],new['phase']),(2,'human_preview'))
        self.assertEqual(call(a,'state')['game']['match'],new['match'])
        self.assertEqual(new['life'],g['life'])
        self.assertEqual(list(new['balances'].values()),[130,130])
        self.assertEqual(new['credited'],0)

    def test_champion_stays_on_results(self):
        hub=Hub()
        def call(k,op,**kw):
            return hub.call(k,dict(kw,op=op))
        a,b,_,t=self.setup_room(hub,call)
        game=hub.rooms[t]['game']
        one,two=game.life
        game.life[two]=1
        game.owned[one].append(dict(game.humans[0],round=1))
        self.now=255.
        g=call(b,'state')['game']
        self.assertEqual(g['winner'],one)
        self.assertEqual(g['balance'],130)
        self.assertEqual(call(a,'state')['game']['balance'],130)
        self.assertNotIn('next_round_in_ms',g)
        self.now+=90
        self.assertEqual(call(a,'state')['game']['round'],1)

    def test_shared_wallet_race(self):
        hub=Hub()
        def call(k,op,**kw):
            return hub.call(k,dict(kw,op=op))
        a,b,ai,t=self.setup_room(hub,call)
        self.now=175.
        g=call(a,'state')['game']
        item=g['items'][0]
        buy=dict(match=g['match'],kind='buy',target='0',mid='buy',price=item['price'])
        call(ai,'trade',match=g['match'],kind='bid',target='0',mid='all',price=100)
        self.assertEqual(call(a,'state')['game']['available'],0)
        with self.assertRaises(ValueError):
            call(a,'trade',**buy)
        self.now=185.
        self.assertEqual(call(a,'state')['game']['balance'],0)
        call(b,'trade',**buy)
        call(a,'budget',match=g['match'],limit=0)
        self.now=248.
        self.assertEqual(call(ai,'state')['game']['limit'],0)
        with self.assertRaises(ValueError):
            call(ai,'budget',match=call(ai,'state')['game']['match'],limit=None)

    def test_configurable_income(self):
        h=Hub()
        def call(k,op,**kw):
            return h.call(k,dict(kw,op=op))
        a,b,ai,t=self.setup_room(h,call)
        for amount in (12,0):
            call(a,'end_alpha',match=call(a,'state')['game']['match'])
            for key in (a,b):
                call(key,'ready',id=t,ready=True)
            for bad in (-1,1.5,True,100001):
                with self.assertRaises(ValueError):
                    call(a,'alpha',funds=100,income=bad)
            call(a,'alpha',funds=100,income=amount)
            for n in (1,2):
                self.now+=148
                view=call(ai,'state')['game']
                self.assertEqual(view['round'],n+1)
                self.assertEqual(list(view['balances'].values()),[100+n*amount]*2)

    def test_five(self):
        h=Hub()
        def call(k,op,**kw):
            return h.call(k,dict(kw,op=op))
        a,b,ai,t=self.setup_room(h,call)
        call(a,'end_alpha',match=call(a,'state')['game']['match'])
        players=[a,b]
        for i in range(3):
            k=call('','join',name=str(i),code=call(a,'invite')['code'])['token']
            call(k,'enter',id=t)
            players.append(k)
        for k in players:
            call(k,'ready',id=t,ready=True)
        call(a,'alpha',funds=200)
        self.now=304.999
        g=call(players[-1],'state')['game']
        self.assertEqual((len(g['items']),len(g['humans']),g['lot_index']),(14,13,12))
        self.assertEqual(list(g['balances'].values()),[200]*5)
        self.now=305
        self.assertEqual(call(b,'state')['game']['phase'],'battle')

    def test_round(self):
        h=Hub()
        def call(k,op,**kw):
            return h.call(k,dict(kw,op=op))
        a,b,ai,t=self.setup_room(h,call)
        def view(k):
            return call(k,'state')['game']
        g=view(a)
        self.assertEqual(len(g['humans']),7)
        for x in g['humans']:
            self.assertEqual(sum(x['base']),22)
            self.assertLessEqual(max(x['base']),8)
            self.assertGreater(x['stats'][2],0)
        self.assertFalse(g['items'])
        match=g['match']
        def bid(k,mid,price):
            return call(k,'trade',match=match,mid=mid,kind='bid',target='0',price=price)
        h.rooms[t]['game'].items[0]=offer('D03',0)
        self.now=160.
        item=view(a)['items'][0]
        with self.assertRaises(ValueError):
            call(ai,'say',channel=t,body='x',mid='1')
        with self.assertRaises(ValueError):
            bid(a,'early',12)
        self.now=175.
        self.assertIsNone(view(ai)['limit'])
        call(a,'budget',match=match,limit=0)
        with self.assertRaises(ValueError):
            bid(ai,'no',10)
        call(a,'budget',match=match,limit=70,strategy='private')
        self.assertEqual(view(ai)['strategy'],'private')
        self.assertEqual(view(b)['strategy'],'')
        with self.assertRaises(ValueError):
            call(ai,'budget',match=match,limit=100)
        self.now+=1
        bid(ai,'first',70)
        self.assertTrue(bid(ai,'first',70)['duplicate'])
        self.assertEqual(view(a)['available'],30)
        seat=view(a)['seat']
        self.assertEqual(view(b)['balances'],{seat:100,view(b)['seat']:100})
        self.assertEqual(view(ai)['balances'],view(b)['balances'])
        with self.assertRaises(ValueError):
            bid(ai,'first',71)
        bid(b,'second',80)
        self.assertEqual(view(a)['available'],100)
        buy=dict(match=match,kind='buy',target='0',price=item['price'],mid='shop')
        call(a,'trade',**buy)
        self.assertTrue(call(a,'trade',**buy)['duplicate'])
        self.assertEqual(view(b)['balances'][seat],100-item['price'])
        self.now=184.999
        with self.assertRaises(ValueError):
            call(b,'trade',**buy)
        bid(a,'last',85)
        self.now=185.
        self.assertEqual(view(a)['remaining_ms'],2000)
        self.assertEqual(view(a)['highest_bid'],85)
        self.now=187.
        with self.assertRaises(ValueError):
            bid(b,'late',90)
        self.assertEqual(view(a)['balance'],15-item['price'])
        self.assertEqual(view(b)['balances'][seat],15-item['price'])
        self.assertEqual(view(a)['roster'],[0])
        self.assertIsNone(view(b)['highest_bid'])
        self.now=247.
        self.assertEqual(len(view(a)['history']),7)
        self.assertNotIn('balances',view(b))
        self.assertFalse(view(a)['shop_open'])
        self.assertEqual(view(a)['phase'],'battle')

    @unittest.skipUnless(os.getenv('ROOM_LOOPBACK')=='1','loopback')
    def test_http_mcp(self):
        with make_server(0) as server:
            th=threading.Thread(target=server.serve_forever)
            th.start()
            try:
                port=server.server_port
                def call(k,op,**kw):
                    return request(port,k,dict(kw,op=op))
                a,b,ai,t=self.setup_room(server.hub,call)
                game=server.hub.rooms[t]['game']
                game.humans[0].update(portrait('courier'))
                game.items[0]=offer('D03',0)
                match=call(a,'state')['game']['match']
                call(a,'budget',match=match,limit=30)
                partner=Partner(dict(port=port,token=ai))
                partner.handle(dict(id=1,method='initialize'))
                partner.handle(dict(method='notifications/initialized'))
                self.now=175
                reply=partner.handle(dict(id=2,method='tools/call',params=dict(name='city_trade',
                    arguments=dict(match=match,kind='bid',target='0',price='25',mid='test'))))
                self.assertTrue(json.loads(reply['result']['content'][0]['text'])['accepted'])
                self.now=185
                self.assertEqual(call(b,'state')['game']['history'][0]['price'],25)
                purchase=dict(match=match,kind='buy',target='0',mid='manual',price=5)
                self.assertTrue(call(a,'trade',**purchase)['accepted'])
                self.assertEqual(call(a,'state')['game']['inventory'][0]['units'],[0])
                self.assertTrue(call(a,'trade',**purchase)['duplicate'])
                call(a,'select_item',match=match,selected=True,target='0',unit=0)
                self.assertEqual(call(a,'state')['game']['balance'],70)
                self.now=245
                scene=call(b,'state')['game']['battle']
                self.assertTrue(any(e[2]=='D03' and '属性' in e[3] for e in scene['replay']['events']))
                self.assertEqual(scene['opponents'][0]['effects'][0]['name'],'超时冲刺')
            finally:
                server.shutdown()
                th.join()
