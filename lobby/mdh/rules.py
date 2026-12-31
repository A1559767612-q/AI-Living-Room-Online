"""Arena constants. Times outside the engine are in seconds."""
HP_FACTOR=15
ATTACK_FACTOR=1
ATTACK_SECONDS=1
HZ=20
REACH=.78
MAX_SECONDS=150
RADIUS=2.35
TRANSFER_EXECUTION=False
EXTEND_MS=2000
LAST_MS=1000

def rate(speed):
    return 1+speed/10 if speed>0 else 0

def windup(reaction):
    return round(HZ*(max(0,11-reaction)/10 if reaction>0 else ATTACK_SECONDS+1))


TAGS = {'奋斗':(0,0,0,1),'健康':(0,0,1,0),'拖沓':(-1,0,0,-1),
        '加班':(-1,2,0,0),'愤怒':(-3,3,0,0),'我不想努力了':(0,0,-5,0)}
