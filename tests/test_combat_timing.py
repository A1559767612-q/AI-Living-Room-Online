import unittest
from fractions import Fraction as F

from lobby.mdh.combat import duel, first_delay, move_speed


def fighter(reaction, speed=0, hp=3):
    return dict(stats=[reaction, 1, hp, speed], hp=hp)


class CombatTiming(unittest.TestCase):
    def test_attributes(self):
        self.assertEqual([move_speed(i) for i in range(10)],
                         [F(str(x)) for x in (0,1.1,1.2,1.3,1.4,1.5,1.6,1.7,1.8,1.9)])
        self.assertEqual([first_delay(i) for i in range(9)],
                         [F(2),F(1),F(9,10),F(8,10),F(7,10),F(6,10),F(5,10),F(4,10),F(3,10)])

    def test_all_base_pairs(self):
        for speed in range(9):
            for reaction in range(1,9):
                trace=[]
                duel([fighter(reaction,speed)], [fighter(0,1)], trace=trace)
                contact=F(2)/(move_speed(speed)+move_speed(1))
                self.assertEqual(trace[0][1],contact)
                self.assertEqual([t for kind,t,side,_ in trace if kind=='hit' and side==0],
                                 [contact+F(11-reaction,10)+i for i in range(3)])
                self.assertGreaterEqual(trace[-1][1],contact+2)

    def test_zero_reaction_second_swing(self):
        trace=[]
        duel([fighter(0,8)], [fighter(0,2)], trace=trace)
        self.assertEqual(trace[0],('contact',F(2,3),0,0))
        self.assertEqual([h[1] for h in trace[1:]],[F(2,3)+i for i in (2,2,3,3,4,4)])

    def test_speed_does_not_break_tie(self):
        a,b=fighter(1,0,1),fighter(1,8,1)
        duel([a],[b])
        self.assertEqual((a['hp'],b['hp']),(0,0))

    def test_switch_does_not_refresh_bonus(self):
        trace=[]
        duel([fighter(8,8)], [fighter(0,8,1),fighter(0,8,1)],trace=trace)
        hits=[t for kind,t,_,_ in trace if kind=='hit']
        self.assertEqual(hits[1]-hits[0],1)
