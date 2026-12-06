"""Loopback website. The browser loads a menu by POST and displays one server push."""
from base64 import b64encode
from contextlib import contextmanager
from hashlib import sha1
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

ENTRY = """<!doctype html><title>Menu fixture</title><h1>Workspace</h1><p id="identity">Signed in</p>
<form method="post" action="/menu"><button>Open menu</button></form><output id="init"></output>
<script>
const init = new XMLHttpRequest();
const lookalike = location.pathname === '/entry-lookalike';
const form = location.pathname === '/entry-form' || lookalike;
const bootstrap = lookalike ? 'http://127.0.0.1:' + location.port + '/bootstrap'
  : location.pathname === '/entry-foreign' ? '/own-bootstrap' : '/bootstrap';
init.open('POST', form ? bootstrap + '?view=a&view=b' : bootstrap, false);
init.setRequestHeader('Content-Type', form ? 'application/x-www-form-urlencoded' : 'application/json');
init.send(form ? 'tag=x&tag=y' : (location.pathname === '/entry-invalid' ? '{' : '{}'));
if (init.status === 200) document.querySelector('#init').textContent = init.responseText;
if (location.pathname === '/entry-repeat') {
  init.open('POST', '/bootstrap', false);
  init.setRequestHeader('Content-Type', 'application/json');
  init.send('{}');
}
if (location.pathname === '/entry-foreign') {
  const iframe = document.createElement('iframe');
  const other = new URL('/frame', location.href);
  other.hostname = 'localhost';
  iframe.src = other.href;
  document.body.append(iframe);
}
</script>"""
MENU = """<!doctype html><title>Menu result</title><h1>Menu from server</h1><output id="push"></output>
<script>const socket = new WebSocket('ws://' + location.host + '/updates');
socket.onmessage = event => document.querySelector('#push').textContent = event.data;</script>"""


@contextmanager
def menu_site(*, deny=False, ledger=None):
    ledger = [] if ledger is None else ledger  # Allow the independent verifier to retain the wire ledger.

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, content_type):
            data = body.encode()
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            origin = 'http://localhost:' + str(self.server.server_port)
            if self.headers.get('Origin') == origin:  # Only the second loopback origin participates in this fixture.
                self.send_header('Access-Control-Allow-Origin', origin)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            ledger.append(('GET', self.path))
            if self.path == '/entry-redirect':
                self.send_response(302)
                self.send_header('Location', f'http://localhost:{self.server.server_port}/entry-lookalike')
                self.end_headers()
            elif self.path in ('/entry', '/entry-repeat', '/entry-invalid', '/entry-foreign', '/entry-form', '/entry-lookalike'):
                self.send(200, ENTRY, 'text/html; charset=utf-8')
            elif self.path == '/frame':
                self.send(200, """<script>const r = new XMLHttpRequest();r.open('POST','/bootstrap',false);
                    r.setRequestHeader('Content-Type','application/json');r.send('{}');</script>""", 'text/html')
            elif self.path == '/updates' and self.headers.get('Upgrade', '').lower() == 'websocket':
                key = self.headers['Sec-WebSocket-Key'] + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11'
                self.send_response_only(101, 'Switching Protocols')
                self.send_header('Upgrade', 'websocket')
                self.send_header('Connection', 'Upgrade')
                self.send_header('Sec-WebSocket-Accept', b64encode(sha1(key.encode()).digest()).decode())
                self.end_headers()
                self.wfile.write(b'\x81\x0cPush arrived\x88\x02\x03\xe8')  # Server text frame, then normal close.
            else:
                self.send(404, '', 'text/plain')

        def do_POST(self):
            ledger.append(('POST', self.path))
            self.rfile.read(int(self.headers.get('Content-Length', 0)))
            if self.path.partition('?')[0] in ('/bootstrap', '/own-bootstrap'):
                self.send(200, 'Workspace ready', 'text/plain')
            elif self.path == '/menu':
                self.send(403 if deny else 200, 'Menu unavailable' if deny else MENU, 'text/html')
            else:
                self.send(404, '', 'text/plain')

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/entry', ledger
        finally:
            server.shutdown()
            worker.join()
