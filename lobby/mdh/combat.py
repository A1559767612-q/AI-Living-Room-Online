"""Simultaneous arena combat. HP is local to the fight, life persists."""
from fractions import Fraction
from .rules import ATTACK_SECONDS, rate, windup, HZ, REACH
from .arena import Arena


ATTACK_INTERVAL = Fraction(ATTACK_SECONDS)
START_GAP = 2


def move_speed(points):
    return Fraction(str(rate(points)))


def first_delay(reaction):
    return Fraction(windup(reaction),HZ)


def duel(a, b, *, gap=START_GAP, trace=None):
    """Close the gap together. Only a unit's first swing gets a reaction bonus."""
    i = j = 0
    tick = Fraction(0)
    ready = [None, None]
    while i < len(a) and j < len(b):
        units = [a[i], b[j]]
        speed=sum(move_speed(u['stats'][3]) for u in units)
        if not speed and gap:
            return
        if gap:
            tick+=gap/speed
        if trace is not None:
            trace.append(('contact', tick, i, j))
        for side, unit in enumerate(units):
            reaction, power, _, _ = unit['stats']
            delay = first_delay(reaction)
            if delay is None or not power:
                continue
            if ready[side] is None:
                ready[side] = tick + delay
            else:
                ready[side] = max(tick, ready[side])
        if ready == [None, None]:
            return
        while all(unit['hp'] for unit in units):
            tick = min(t for t in ready if t is not None)
            # Both strikes scheduled at the same instant land, even on a double KO.
            for side, due in enumerate(ready):
                if due == tick:
                    target = units[1-side]
                    target['hp'] = max(0, target['hp'] - units[side]['stats'][1])
                    ready[side] = tick + ATTACK_INTERVAL
                    if trace is not None:
                        trace.append(('hit', tick, side, target['hp']))
        if not units[0]['hp']:
            ready[0] = None
            i += 1
        if not units[1]['hp']:
            ready[1] = None
            j += 1


def resolve(owned, life, number, replay=None, *, gear=None, seed=0):
    battle=Arena(owned,life,gear,seed,record=replay is not None).run()
    teams={s:[v.export() for v in row] for s,row in battle.rows.items()}
    if replay is not None:
        replay.update(hz=HZ,frames=battle.frames,hits=battle.hits,events=battle.events,
                      reason=battle.reason,seed=seed)
    live=battle.seats
    alive={s:sum(u.state=='alive' for u in battle.rows[s]) for s in live}
    remaining=[s for s in live if alive[s]]
    winner=remaining[0] if len(remaining)==1 and battle.reason!='limit' else None
    results={}
    for u in life:
        enemy=next((v for v in live if v!=u),None) if len(live)==2 else None
        survivors=sum(v.state=='alive' and not v.clone for v in battle.rows.get(winner,[]))
        loss=1+survivors if winner is not None and u in live and u!=winner else 0
        result='已淘汰' if u not in live else '战败' if loss else '胜利' if winner==u else '平局'
        results[u]=dict(enemy=enemy,damage=loss,result=result)
        life[u]=max(0,life[u]-loss)
    return teams,results
