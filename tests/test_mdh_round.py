import unittest
from pathlib import Path
from xml.etree import ElementTree

from lobby.http_ui import ASSETS
from lobby.mdh.rounds import IDENTITIES, Round, portrait
from lobby.mdh.sprites import draw


class RoundTests(unittest.TestCase):
    def test_boundary(self):
        for n in range(2,6):
            r=Round(n,0)
            h=2*n+3
            self.assertEqual(r.state(0)['human_count'],h)
            self.assertEqual(r.state(60000)['item_count'],2*n+4)
            self.assertEqual(r.state(60000)['phase'],'item_preview')
            self.assertFalse(r.state(74999)['speech_open'])
            self.assertFalse(r.state(74999)['shop_open'])
            for i in range(h):
                for dt in (0,9999):
                    s=r.state(75000+10000*i+dt)
                    self.assertEqual(s['lot_index'],i)
                    self.assertTrue(s['shop_open'] and s['speech_open'])
            end=r.state(75000+10000*h)
            self.assertEqual(end['phase'],'battle')
            self.assertFalse(end['shop_open'] or end['speech_open'])

    def test_custom(self):
        with self.assertRaises(ValueError):
            Round(3,0,items=8)
        r=Round(3,100,True,2,9,3000)
        self.assertEqual(r.state(78100)['lot_index'],1)
        self.assertEqual(r.state(81100)['phase'],'battle')

    def test_art(self):
        self.assertEqual(len(set(map(draw,IDENTITIES))),4)
        for key in IDENTITIES:
            name,mime=ASSETS[portrait(key)['sprite']]
            self.assertEqual(mime,'image/svg+xml')
            data=(Path(__file__).parents[1]/'lobby/web'/name).read_text()
            self.assertEqual(data,draw(key))
            self.assertEqual(ElementTree.fromstring(data).get('viewBox'),'0 0 32 40')
