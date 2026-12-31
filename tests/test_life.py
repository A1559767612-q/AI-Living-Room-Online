import unittest
from lobby.mdh.alpha import Game
from lobby.mdh.combat import resolve


class Life(unittest.TestCase):
    def test_bid_and_cooldown(self):
        g=Game(['a','b'],0)
        def trade(seat,actor,mid,kind,target,price,now):
            return g.act(seat,actor,dict(op='trade',kind=kind,target=target,price=price,mid=mid,match=g.id),now)
        from lobby.mdh.items import offer
        g.items[:2]=[offer('D03',0),offer('D04',1)]
        g.limit['a']=100
        trade('a','a','one','bid','0',2,75)
        trade('b','b','two','bid','0',3,75.1)
        self.assertEqual(g.view('a',76)['bids'],{'a':2,'b':3})
        trade('a','a','p','buy','0',g.items[0]['price'],76)
        self.assertEqual(g.view('a',76.5)['buy_cd_ms'],500)
        with self.assertRaises(ValueError):
            trade('a','ai','q','buy','1',g.items[1]['price'],76.8)
        with self.assertRaises(ValueError):
            trade('a','ai','q','buy','1',g.items[1]['price'],77)
        trade('a','a','q','buy','1',g.items[1]['price'],77)
        self.assertFalse(g.view('a',85)['bids'])

    def test_elimination_after_five(self):
        g=Game(['a','b'],0)
        g.owned['a']=[dict(stats=[5,5,5,5],sprite='',name='a')]*2
        for n in range(1,11):
            now=n*145
            for _ in range(2):
                v=g.view('b',now)
                self.assertEqual(v['life']['b'],30-3*n)
                self.assertEqual(v['battle']['home']['damage'],3)
            if n<10:
                g=g.next_round(now)
        self.assertEqual(g.winner,'a')
        with self.assertRaises(ValueError):
            g.next_round(now)
        with self.assertRaises(ValueError):
            g.act('b','b',dict(op='budget',match=g.id,limit=9),now)

    def test_draw_and_death(self):
        life=dict(b=30,c=30)
        owned={k:[dict(stats=[1,5,5,1])] for k in life}
        units,result=resolve(owned,life,1)
        self.assertEqual(result['b']['result'],'平局')
        self.assertEqual(units['b'][0]['hp'],0)
        owned['b'][0]['stats'][0]=0
        units,result=resolve(owned,life,1)
        self.assertEqual(life['b'],28)
        self.assertEqual(units['c'][0]['hp'],5)
