"""One process, one ephemeral room. No access to the personal lounge database."""
from collections import deque
import secrets
from threading import RLock
import time
from lobby.protocol import text

from security import require, digest

TTL = 75
LIMIT = 32
ROOM_LIMIT = 8


class Hub:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = RLock()
        self.people = {}
        self.models = {}
        self.sessions = {}
        self.tickets = {}
        self.posts = deque(maxlen=120)
        self.rooms = {}
        self.number = 0
        self.seq = 0
        self.room = secrets.token_hex(3).upper()
        self.name = '客厅宇宙'
        self.capacity = LIMIT
        self.open = True
        self.host_code = self.issue('host')

    def info(self):
        with self.lock:
            return dict(protocol='alr-city/1',city=self.room,name=self.name,
                        capacity=self.capacity,accepting=self.open)

    def issue(self, kind, owner=None):
        # One outstanding ticket per purpose and issuing player.
        self.tickets = {k:v for k,v in self.tickets.items()
                        if v[:2] != (kind, owner) and v[2] > self.clock()}
        code = secrets.token_urlsafe(24)
        self.tickets[digest(code)] = (kind, owner, self.clock()+600)
        return code

    def join(self, data):
        code = data.get('code')
        require(isinstance(code, str) and len(code) == 32 and code.isascii(), '邀请码无效')
        ticket = self.tickets.get(digest(code))
        require(ticket and ticket[2] > self.clock(), '邀请码无效或已过期')
        kind, owner, _ = ticket
        require((kind == 'partner') == (data['op'] == 'pair'), '邀请码用途不符')
        name = text(data.get('name'), 24)
        require('\n' not in name, '昵称不能换行')
        require(all(p['name'].casefold() != name.casefold() for p in self.people.values()), '昵称已占用')
        if kind == 'partner':
            require(owner in self.people and not self.partner(owner), '请重新配对')
            room=self.rooms.get(self.people[owner]['table'])
            require(not room or room['config'].mode=='hybrid','本房间不需要 AI 搭档')
        else:
            require(kind=='host' or self.open, '服主已暂停加入宇宙')
            require(sum(p['kind'] != 'partner' for p in self.people.values()) < self.capacity, '宇宙已满')
        self.tickets.pop(digest(code))
        self.number += 1
        uid = str(self.number)
        token = secrets.token_urlsafe(32)
        self.sessions[digest(token)] = uid
        self.people[uid] = dict(id=uid, name=name, kind=kind, owner=owner,
                                ready=False, seen=self.clock(), last=-100, recent={})
        self.people[uid]["table"] = self.people[owner]["table"] if owner else None
        return dict(token=token, id=uid, room=self.room)

    def partner(self, uid):
        return next((k for k,p in self.people.items() if p['owner']==uid), None)

    def move(self, uid, table):
        for k,p in self.people.items():
            if k==uid or p['owner']==uid:
                p.update(table=table,ready=False)

    def exit_table(self, uid):
        table = self.people[uid]['table']
        if table and (self.rooms[table]['creator']==uid or
                      self.rooms[table].get('config').mode!='ai_only'):
            self.stop_game(self.rooms[table])
        if table and self.rooms[table]['creator']==uid:
            for p in self.people.values():
                if p['table']==table:
                    p.update(table=None,ready=False)
            del self.rooms[table]
        else:
            self.move(uid,None)

    def remove(self, uid):
        if self.people[uid]['kind']!='partner':
            self.exit_table(uid)
        if self.people[uid]['kind']=='partner':
            game = self.rooms.get(self.people[uid]['table'],{}).get('game')
            if game:
                game.private.pop(uid,None)
        targets = {uid, self.partner(uid)} - {None}
        for k in targets:
            self.people.pop(k, None)
        self.sessions = {k:v for k,v in self.sessions.items() if v not in targets}
        self.tickets = {k:v for k,v in self.tickets.items() if v[1] not in targets}

    @staticmethod
    def stop_game(room):
        room.pop('pilots',None)
        room.pop('game',None)

    def advance_room(self,room,now):
        game=room['game']
        state=game.advance(now)
        if game.next_round_ms is not None and int(now*1000)>=game.next_round_ms:
            room['game']=game=game.next_round(game.next_round_ms/1000)
            state=game.advance(now)
        if game.winner:
            room.pop('pilots',None)
        pilots=list(room.get('pilots',{}).values())
        if pilots:
            offset=(game.number+(state['lot_index'] or 0))%len(pilots)
            for pilot in pilots[offset:]+pilots[:offset]:
                if game.config.mode=='hybrid' and self.partner(pilot.seat):
                    continue
                try:
                    pilot.step(game,game.advance(now),now)
                except (ValueError,KeyError,TypeError,IndexError,OverflowError):
                    # Rejected commands consume the decision window, never the round.
                    continue
        return game

    def tick(self):
        with self.lock:
            for room in self.rooms.values():
                if room.get('pilots'):
                    self.advance_room(room,self.clock())

    def call(self, token, data):
        require(isinstance(data, dict), '请求格式无效')
        with self.lock:
            op = data.get('op')
            if op in ('join','pair'):
                return self.join(data)
            uid = self.sessions.get(digest(token))
            require(uid in self.people, '会话已失效，请重新加入')
            me = self.people[uid]
            now = self.clock()
            me['seen'] = now
            host = me['kind'] == 'host'
            table = me['table']
            room = self.rooms.get(table)
            game=room.get('game') if room else None
            config=room.get('config') if room else None
            watching=bool(config and config.mode=='ai_only')
            solo=bool(config and config.mode=='human_only')
            if (watching or solo) and me['kind']=='partner':
                require(op not in ('trade','budget','select_item','say'),'本房间不允许搭档操作')
                room=table=game=None
            if game:
                game=self.advance_room(room,now)
            seat=me['owner'] or uid
            if game and watching:
                choice=data.get('watchSeat')
                seat=choice if type(choice) is str and choice in game.cash else next(iter(game.cash))
            partner = self.partner(seat) if game and not (watching or solo) else None
            team = f'team:{game.id}:{partner}' if game and partner else None
            arena = f'arena:{game.id}' if game and not watching else None
            if op=='alpha':
                from lobby.mdh.alpha import Game
                require(room and uid==room['creator'] and not game)
                from lobby.mdh.modes import Config
                require(not any(k in data for k in ('gameMode','itemPriceMultiplier','players','models')),'请在建房时设置')
                seats=[p for p in self.people.values() if p['table']==table and p['kind']!='partner']
                if config.legacy:
                    require('funds' in data)
                    config=Config.parse(data)
                else:
                    require(data.get('funds',config.funds)==config.funds and data.get('income',config.income)==config.income,'房间配置已锁定')
                if watching:
                    ids=[f'AI{i+1}' for i in range(config.players)]
                else:
                    require(2<=len(seats)<=5 and (not config.players or len(seats)==config.players)
                            and all(p['ready'] and now-p['seen']<TTL for p in seats),'需要指定人数的在线玩家全部准备')
                    ids=[p['id'] for p in seats]
                room['game']=Game(ids,now,config=config)
                if not solo and not config.legacy:
                    from lobby.mdh.pilot import Pilot
                    models=config.models if watching else ['balanced']*len(ids)
                    room['pilots']={s:Pilot(s,m,self.models.get(m)) for s,m in zip(ids,models)}
                return {}
            if op=='end_alpha':
                require(game and room['creator']==uid and data.get('match')==game.id)
                self.stop_game(room)
                for p in self.people.values():
                    if p['table']==table:
                        p['ready']=False
                return {}
            if op in ('trade','budget','select_item'):
                require(game,'对局已结束')
                require(not watching and seat in game.cash,'观战者不能操作')
                return game.act(seat,uid,data,now)
            if op=='operations':
                require(game and watching and data.get('match')==game.id)
                start=data.get('offset',0)
                require(type(start) is int and start>=0)
                return dict(rows=game.operations[start:start+200],count=len(game.operations))
            if op == 'state':
                roster = [dict(id=p['id'], name=p['name'], kind=p['kind'], owner=p['owner'],
                               table=p['table'],ready=p['ready'] and now-p['seen'] < TTL,
                               online=now-p['seen'] < TTL) for p in self.people.values()]
                tables = [dict(id=k,title=t['title'],creator=t['creator'],private=bool(t['pin']),config=t['config'].public(),
                               count=sum(p['table']==k and p['kind']!='partner' for p in self.people.values()))
                          for k,t in self.rooms.items()]
                view = game.view(seat,now) if game else None
                if game and watching:
                    roster.extend(dict(id=s,name=s+' · '+m,kind='bot',table=table,owner=None,ready=True,online=True)
                                  for s,m in zip(game.cash,config.models))
                    view.update(watching=True,operations=game.operations[-200:],operation_count=len(game.operations),
                                strategy='',limit=None,inventory=[],queued=[],bag=[],use_round=None)
                if game:
                    view['chat'] = dict(team=team, arena=arena,
                        private=list(game.private.get(partner, ())) if partner else [],
                        public=list(game.shouts))
                return dict(room=self.room, game=view, me=uid,aiModels=list(self.models) if host else [], people=roster, messages=list(self.posts),
                            tables=tables, table=table, local=list(game.shouts) if game else list(room['posts']) if room else [])
            if op == 'say':
                channel = data.get('channel')
                require(isinstance(channel,str) and channel, '频道不可用')
                if channel=='city':
                    posts = self.posts
                elif game and channel==team:
                    # Never accept an owner, partner or seat supplied by the sender.
                    posts = game.private.setdefault(partner,deque(maxlen=120))
                elif game and channel in (table,arena):
                    require(not watching,'仅限观战')
                    require(game.advance(now)['speech_open'],'仅限拍卖期间喊话')
                    posts = game.shouts
                    channel = arena
                elif table and channel==table:
                    posts = room['posts']
                else:
                    raise ValueError('频道不可用或对局已变更')
                body = text(data.get('body'), 1200)
                mid = channel+':'+text(data.get('mid'), 80)
                if mid in me['recent']:
                    prev, seq = me['recent'][mid]
                    require(body==prev, '消息编号冲突')
                    return dict(seq=seq)
                require(now-me['last'] >= (30 if me['kind']=='partner' else 1), '发言冷却中')
                self.seq += 1
                posts.append(dict(seq=self.seq, sender=uid, name=me['name'], kind=me['kind'],
                                       owner=me['owner'], body=body, at=int(time.time())))
                me['last'] = now
                if len(me['recent']) >= 128:
                    me['recent'].pop(next(iter(me['recent'])))
                me['recent'][mid] = (body, self.seq)
                return dict(seq=self.seq)
            require(me['kind'] != 'partner')
            if op == 'create':
                require(not table,'请先退出当前房间')
                title = text(data.get('title'),36)
                require('\n' not in title and type(data.get('private')) is bool)
                from lobby.mdh.modes import Config,LOCAL_MODELS
                cfg=Config.parse(data,(*LOCAL_MODELS,*(self.models if host else ())))
                rid = 'r'+secrets.token_hex(8)
                pin = secrets.token_urlsafe(12) if data['private'] else ''
                self.rooms[rid] = dict(title=title, creator=uid, config=cfg, pin=digest(pin) if pin else '',
                                       posts=deque(maxlen=120))
                self.move(uid,rid)
                return dict(id=rid,pin=pin)
            if op == 'enter':
                rid = data.get('id')
                require(not table and isinstance(rid,str) and rid in self.rooms, '房间不存在或已入房')
                target = self.rooms[rid]
                require('game' not in target or target['config'].mode=='ai_only','该房间正在对局')
                pin = data.get('pin','')
                require(isinstance(pin,str) and pin.isascii() and
                        (not target['pin'] or secrets.compare_digest(target['pin'],digest(pin))), '房间码错误')
                require(sum(p['table']==rid and p['kind']!='partner' for p in self.people.values()) < (ROOM_LIMIT if target['config'].mode=='ai_only' else target['config'].players or ROOM_LIMIT),
                        '房间已满')
                self.move(uid,rid)
                return {}
            if op == 'exit':
                require(table and data.get('id')==table, '房间已变更')
                self.exit_table(uid)
                return {}
            if op == 'invite':
                require(host)
                return dict(code=self.issue('guest',None))
            if op == 'link':
                require(not (watching or solo),'本房间不需要 AI 搭档')
                require(not self.partner(uid), '请先解除现有搭档')
                return dict(code=self.issue('partner',uid))
            if op == 'unlink':
                other = self.partner(uid)
                if other:
                    self.remove(other)
                self.tickets = {k:v for k,v in self.tickets.items() if v[:2]!=('partner',uid)}
            elif op == 'ready':
                require(table and data.get('id')==table and type(data.get('ready')) is bool)
                me['ready'] = data['ready']
            elif op == 'leave':
                require(not host, '房主请在服务器终端结束房间')
                self.remove(uid)
            elif op == 'kick':
                other = data.get('id')
                require(host and isinstance(other,str) and other in self.people and other!=uid)
                self.remove(other)
            else:
                raise ValueError('不支持的操作')
            return {}
