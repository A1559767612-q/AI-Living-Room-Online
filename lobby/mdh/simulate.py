"""Run paired, headless arena experiments with deterministic loadouts."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import random
import statistics

from .alpha import human
from .arena import Arena
from .rules import HZ
from .items import CARDS,ROLES

CODES=[k for k,v in CARDS.items() if not v['permanent']]

def loadouts(owned,rng):
    result={}
    for s,row in owned.items():
        enemies=[e for e in owned if e!=s]
        gear=result[s]=[]
        for i,u in enumerate(row):
            options=[c for c in CODES if CARDS[c]['role']==u['identity'] and
                     (c!='E04' or len(enemies)>1) and all(it['code']!=c for it in gear)]
            k=rng.choice(options)
            gear.append(dict(code=k,unit=i,enemy=rng.choice(enemies),ally=1-i,
                             extra=rng.choice([r for r in ROLES if r!='wanderer'])))
    return result

def batch(args):
    n,start,end,seed=args
    stats=[(Counter(),[]) for _ in range(2)]
    for index in range(start,end):
        key=seed+n*1000000+index
        rng=random.Random(key)
        owned={s:[human(i,rng) for i in range(2)] for s in range(n)}
        decks=loadouts(owned,rng)
        for enabled,(counts,times) in enumerate(stats):
            b=Arena(owned,dict.fromkeys(owned,30),decks if enabled else {},key,record=False).run()
            times.append(b.t/HZ)
            counts[b.reason]+=1
            survivors={u.seat for u in b.alive()}
            winner=next(iter(survivors)) if len(survivors)==1 and b.reason=='victory' else None
            counts['draw']+=winner is None
            for s,row in owned.items():
                for i,h in enumerate(row):
                    role=h['identity']
                    counts[role,'count']+=1
                    counts[role,'time']+=b.rows[s][i].lived
                if not enabled:
                    continue
                for card in decks[s]:
                    k=card['code']
                    counts[k,'uses']+=1
                    counts[k,'proc']+=(s,k) in b.proc
                    counts[k,'wins']+=winner==s
                    for metric in ('damage','heal','kills'):
                        counts[k,metric]+=b.amounts[s,k,metric]
                    if k=='P01' and any(v.seat!=s for v in b.ves):
                        counts['opportunities']+=1
                        counts['counters']+=s in b.counters
    return n,stats

def ratio(a,b):
    return round(a/b,4) if b else None

def summary(n,c,t,enabled):
    t.sort()
    size=len(t)
    report=dict(games=size,mean=round(statistics.mean(t),3),median=statistics.median(t),
        p10=t[int(.1*(size-1))],p90=t[int(.9*(size-1))],
        within5=ratio(sum(x<=5 for x in t),size),within10=ratio(sum(x<=10 for x in t),size),
        over60=ratio(sum(x>60 for x in t),size),draws=c['draw'],stalemate=c['stalemate'],
        cutoff=c['limit'],abnormal=size-c['limit']-c['victory']-c['stalemate'],
        survival={r:ratio(c[r,'time'],HZ*c[r,'count']) for r in ROLES})
    report['cards']={}
    for k in CODES:
        uses=c[k,'uses']
        report['cards'][k]=dict(uses=uses,usage=ratio(uses,size*n),trigger=ratio(c[k,'proc'],uses),
            win=ratio(c[k,'wins'],uses),damage=ratio(c[k,'damage'],uses),heal=ratio(c[k,'heal'],uses))
    report.update(executions=ratio(c['G01','kills'],c['G01','uses']),
                  counter=ratio(c['counters'],c['opportunities']),opportunities=c['opportunities'])
    return report

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--games',type=int,default=1000)
    p.add_argument('--seed',type=int,default=2077)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--output',type=Path,default=Path('docs/million-humans/balance.json'))
    a=p.parse_args()
    results={'seed':a.seed}
    groups={(n,i):(Counter(),[]) for n in range(2,6) for i in range(2)}
    tasks=[(n,j,min(j+25,a.games),a.seed) for n in range(2,6) for j in range(0,a.games,25)]
    with ProcessPoolExecutor(a.workers) as pool:
        for n,stats in pool.map(batch,tasks):
            for i,(c,t) in enumerate(stats):
                groups[n,i][0].update(c)
                groups[n,i][1].extend(t)
    for (n,i),(c,t) in groups.items():
        name=str(n)+('_items' if i else '_base')
        results[name]=summary(n,c,t,i)
        print(name,results[name]['mean'],c['limit'])
    a.output.write_text(json.dumps(results,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    main()
