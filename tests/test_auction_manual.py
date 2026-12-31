"""Execute the published MCP examples against an isolated two-player auction."""
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from lobby.hub import Hub
from lobby.partner import Partner, TOOLS


class Manual(unittest.TestCase):
    def test_examples(self):
        text=(Path(__file__).resolve().parents[1]/'docs/ai-auction.md').read_text()
        samples=[json.loads(x) for x in re.findall(r'```json\n(.*?)\n```',text,re.S)]
        self.assertEqual(len(samples),5)
        now=100
        hub=Hub(clock=lambda:now)
        def call(token,op,**fields):
            return hub.call(token,dict(op=op,**fields))
        a=call('','join',name='玩家甲',code=hub.host_code)['token']
        b=call('','join',name='玩家乙',code=call(a,'invite')['code'])['token']
        ai=call('','pair',name='甲搭档',code=call(a,'link')['code'])['token']
        table=call(a,'create',title='验证',private=False)['id']
        call(b,'enter',id=table)
        for k in (a,b):
            call(k,'ready',id=table,ready=True)
        call(a,'alpha',funds=100)
        game=hub.rooms[table]['game']
        game.id='0123456789abcdef'
        game.items[3]['price']=5
        call(a,'budget',match=game.id,limit=45)
        agent=Partner(dict(port=8780,token=ai))
        agent.handle(dict(id=0,method='initialize'))
        agent.handle(dict(method='notifications/initialized'))
        schemas={t['name']:t['inputSchema'] for t in TOOLS}
        def execute(index):
            request=samples[index]
            params=request['params']
            self.assertEqual(set(params['arguments']),set(schemas[params['name']]['required']))
            self.assertTrue(all(isinstance(x,str) for x in params['arguments'].values()))
            result=agent.handle(request)['result']
            self.assertFalse(result.get('isError'))
            return json.loads(result['content'][0]['text'])
        with patch('lobby.partner.request',side_effect=lambda port,token,data:hub.call(token,data)):
            self.assertEqual(execute(0)['game']['match'],game.id)
            self.assertIn('seq',execute(3))
            self.assertFalse(call(b,'state')['game']['chat']['private'])
            now+=75
            call(b,'trade',kind='bid',target='0',mid='competing',match=game.id,price=11)
            self.assertTrue(execute(1)['accepted'])
            self.assertTrue(execute(1)['duplicate'])
            now+=1
            self.assertTrue(agent.handle(samples[2])['result']['isError'])
            self.assertEqual(execute(0)['game']['bag'],[])
            call(a,'trade',kind='buy',target='3',mid='manual',match=game.id,price=5)
            self.assertIn('seq',execute(4))
            self.assertEqual(len(call(b,'state')['game']['chat']['public']),1)
            now+=10
            current=execute(0)['game']
            self.assertEqual(current['roster'],[0])
            self.assertEqual(current['bag'],['3'])
            self.assertEqual(current['spent'],12)
