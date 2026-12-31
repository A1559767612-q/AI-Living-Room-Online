from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path

from security import require

ASSETS = {'/mdh-game.js':('mdh-game.js','text/javascript'),'/mdh-panel.js':('mdh-panel.js','text/javascript'),'/':('index.html','text/html'), '/room.js':('room.js','text/javascript'),
          '/mdh/ui.png':('mdh/ui.png','image/png'),
          '/room.css':('room.css','text/css')}


# Only the shipped card IDs are public. Never resolve a requested filename.
ITEM_CODES = tuple(f'{prefix}{i:02d}' for prefix in 'DPGUE'
                   for i in range(1, 9 if prefix == 'E' else 11))
for code in ITEM_CODES:
    path = f'mdh/items/{code}.png'
    ASSETS['/'+path] = (path,'image/png')

ART_FILES = ('city.jpg','stage.jpg',*(f'fx/{n}.jpg' for n in range(1,7)))
for art in ART_FILES:
    ASSETS['/mdh/'+art]=('mdh/'+art,'image/jpeg')
ASSETS['/mdh-fx.js']=('mdh-fx.js','text/javascript')

for sprite in ['mdh/politician.svg', 'mdh/programmer.svg', 'mdh/wanderer.svg', 'mdh/courier.svg']:
    ASSETS['/'+sprite]=(sprite,'image/svg+xml')


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(6)

    def log_message(self, *args):
        pass

    def respond(self, status, data, mime='application/json'):
        body = data if isinstance(data, bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host') != self.server.host:
            return self.respond(404,{})
        if self.path == '/city-info':
            return self.respond(200,self.server.hub.info())
        if self.path == '/ai-auction.md':
            root=Path(__file__).resolve().parents[1]
            guide=root/'docs/ai-auction.md'
            if not guide.is_file():
                guide=root/'ai-auction.md'
            return self.respond(200,guide.read_bytes(),'text/plain')
        if self.path not in ASSETS:
            return self.respond(404,{})
        name, mime = ASSETS[self.path]
        self.respond(200,(Path(__file__).parent/'web'/name).read_bytes(), mime)

    def do_POST(self):
        try:
            require(self.path=='/room' and self.headers.get('Host')==self.server.host)
            require(self.headers.get('Origin')=='http://'+self.server.host)
            require(self.headers.get_content_type()=='application/json')
            length = int(self.headers.get('Content-Length','0'))
            require(0 < length <= 16384)
            data = json.loads(self.rfile.read(length).decode('utf8'))
            auth = self.headers.get('Authorization','')
            require(self.headers.get('X-City-ID',self.server.hub.room)==self.server.hub.room,'宇宙已重启，请重新连接')
            result = self.server.hub.call(auth[7:] if auth.startswith('Bearer ') else '', data)
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            return self.respond(400,dict(error='请求格式无效'))
        except ValueError as exc:
            return self.respond(403,dict(error=str(exc)))
        self.respond(200,result)
