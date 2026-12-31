import unittest
from lobby.mdh.combat import resolve


def run(n,speed):
    life={i+1:30 for i in range(n)}
    owned={s:[dict(stats=[3 if s==1 else 6,2,6,speed if s==1 and i==1 else 1])
              for i in range(3)] for s in life}
    replay={}
    teams,result=resolve(owned,life,1,replay)
    return teams,result,replay


class Arena(unittest.TestCase):
    def test_focus(self):
        _,_,r=run(2,8)
        self.assertEqual({h[1] for h in r['hits'][:3]},{3,4,5})
        self.assertEqual([h[2] for h in r['hits'][:3]],[1]*3)
        self.assertEqual(r['hits'][2][0],39)
        self.assertEqual(len({h[2] for h in run(2,1)[2]['hits'][:3]}),3)

    def test_free_for_all(self):
        for n in (3,4,5):
            teams,result,r=run(n,8)
            self.assertNotIn('轮空',[v['result'] for v in result.values()])
            self.assertEqual(len(r['frames'][0][1]),3*n)
            self.assertEqual(r,run(n,8)[2])
            hp=[90]*(3*n)
            for tick,a,b,damage in r['hits']:
                self.assertNotEqual(a//3,b//3)
                hp[b]=max(0,hp[b]-damage)
            self.assertEqual(hp,[u['hp'] for team in teams.values() for u in team])
            self.assertEqual(hp,[v[2] for v in r['frames'][-1][1]])
            self.assertGreater(len({a//3 for _,a,_,_ in r['hits']}),1)

    def test_double_ko_and_stalemate(self):
        for reaction in [0,8]:
            life={'a':30,'b':30}
            teams,results=resolve({u:[dict(stats=[reaction,6,5,1])] for u in life},life,1)
            self.assertEqual(life,{'a':30,'b':30})
            self.assertEqual(teams['a'][0]['hp'],0)
