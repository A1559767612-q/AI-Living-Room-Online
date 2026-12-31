"""Controlled 3v3 opening only, not the live round resolver."""
from fractions import Fraction
import unittest

from lobby.mdh.combat import START_GAP, first_delay, move_speed


def opening(speeds, enemy_speed=1, reaction=6, hp=6, power=2, gap=START_GAP):
    # Narrow front, melee contact. Defenders stop at first contact.
    # Nearest target wins, ties go to the corresponding lane if available.
    rates = [move_speed(s) for s in speeds]
    contact = Fraction(gap) / (max(rates) + move_speed(enemy_speed))
    arrivals = [max(rates) * contact / rate for rate in rates]
    delay = first_delay(reaction)
    strike = None if delay is None else contact + delay
    hits = [0] * 3
    if strike is not None:
        present = [i for i, arrival in enumerate(arrivals) if arrival <= strike]
        for lane in range(3):
            target = min(present, key=lambda i: abs(lane-i))
            hits[target] += 1
    return contact, max(arrivals), strike, hits, [max(0, hp-power*n) for n in hits]


class FormationProbe(unittest.TestCase):
    def test_isolated_sprinter(self):
        contact, support, strike, hits, health = opening([1,8,1],reaction=7)
        self.assertLess(contact, strike)
        self.assertLess(strike, support)
        self.assertEqual(hits,[0,3,0])
        self.assertEqual(health,[6,0,6])

    def test_cohesion(self):
        for speeds in ([1,1,1],[8,8,8],[1,6,1]):
            self.assertEqual(opening(speeds)[3],[1,1,1])

    def test_timing_boundary(self):
        self.assertEqual(opening([1,8,1],reaction=5)[3],[1,1,1])
        contact,_,strike,hits,_=opening([1,8,1],reaction=0)
        self.assertEqual(strike-contact,2)
        self.assertEqual(hits,[1,1,1])
        self.assertEqual(opening([1,8,1],gap=1)[3],[1,1,1])
