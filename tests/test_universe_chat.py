import unittest
from lobby.hub import Hub


class MatchChat(unittest.TestCase):
    def setUp(self):
        self.now=1000
        self.hub=Hub(lambda:self.now)
        self.a=self.call('', 'join',code=self.hub.host_code,name='甲')['token']
        self.b=self.call('', 'join',code=self.call(self.a,'invite')['code'],name='乙')['token']
        self.table=self.call(self.a,'create',title='试玩',private=False)['id']
        self.call(self.b,'enter',id=self.table)
        self.left=self.pair(self.a,'甲搭档')
        self.right=self.pair(self.b,'乙搭档')
        self.start()

    def start(self):
        for k in (self.a,self.b):
            self.call(k,'ready',id=self.table,ready=True)
        self.call(self.a,'alpha',funds=100)

    def pair(self,k,name):
        return self.call('','pair',code=self.call(k,'link')['code'],name=name)['token']

    def call(self,k,op,**kw):
        return self.hub.call(k,dict(op=op,**kw))

    def chat(self,k):
        return self.call(k,'state')['game']['chat']

    def say(self,k,channel,body='private_marker'):
        return self.call(k,'say',channel=channel,body=body,mid=body)

    def test_team_acl(self):
        team=self.chat(self.a)['team']
        self.say(self.a,team)
        self.say(self.left,team,'partner_reply')
        self.assertEqual(len(self.chat(self.a)['private']),2)
        self.assertEqual(self.chat(self.left)['private'],self.chat(self.a)['private'])
        for k in (self.b,self.right):
            self.assertNotIn('private_marker',str(self.call(k,'state')))
            with self.assertRaises(ValueError):
                self.say(k,team)
        self.call(self.a,'unlink')
        self.assertIsNone(self.chat(self.a)['team'])
        other=self.pair(self.a,'新搭档')
        self.assertFalse(self.chat(other)['private'])
        with self.assertRaises(ValueError):
            self.say(other,team)

    def test_auction_only(self):
        dest=self.chat(self.b)['arena']
        for t in (0,60,74):
            self.now=1000+t
            with self.assertRaises(ValueError):
                self.say(self.a,dest,'public_marker')
        self.now=1075
        self.say(self.a,dest,'public_marker')
        self.say(self.right,dest,'answer')
        for k in (self.a,self.b,self.left,self.right):
            self.assertEqual(len(self.chat(k)['public']),2)
            self.assertNotIn('public_marker',str(self.call(k,'state')['messages']))
        self.assertFalse(self.chat(self.left)['private'])
        self.now=1145
        with self.assertRaises(ValueError):
            self.say(self.a,dest,'after')
        self.call(self.a,'end_alpha',match=self.call(self.a,'state')['game']['match'])
        self.assertNotIn('public_marker',str(self.call(self.b,'state')))
        self.start()
        self.now+=75
        with self.assertRaises(ValueError):
            self.say(self.b,dest,'stale')

    def test_city_is_separate(self):
        self.say(self.b,'city','universe_message')
        self.assertTrue(self.call(self.a,'state')['messages'])
        self.assertFalse(self.chat(self.a)['public'])
        self.assertFalse(self.chat(self.a)['private'])
