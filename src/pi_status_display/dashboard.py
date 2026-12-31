import ipaddress
import json
import os
import socket
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .settings import check_patch

ASSETS = Path(__file__).with_name('assets')
SOCKET = '/run/pi-status-display/control.sock'
ROUTES = {'/': ('index.html','text/html'), '/app.js': ('app.js','application/javascript'),
          '/style.css': ('style.css','text/css'), '/favicon.svg': ('favicon.svg','image/svg+xml')}
LAN = [ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','169.254.0.0/16','127.0.0.0/8')]

def request_control(message):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(45)
        sock.connect(SOCKET)
        sock.sendall(json.dumps(message).encode()+b'\n')
        with sock.makefile('rb') as stream:
            return json.loads(stream.readline(524288))

class Handler(BaseHTTPRequestHandler):
    timeout = 8

    def allowed(self):
        local, port = self.connection.getsockname()[:2]
        names = {local, socket.gethostname(), socket.gethostname()+'.local', 'localhost'}
        hosts = {name+':'+str(port) for name in names}
        if port == 80:
            hosts.update(names)
        return (any(ipaddress.ip_address(self.client_address[0]) in network for network in LAN)
                and self.headers.get_all('Host', []) in [[host] for host in hosts])

    def send_data(self, code, mime, body):
        self.send_response(code)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.allowed():
            return self.send_error(403)
        if self.path not in ROUTES:
            return self.send_error(404)
        name, mime = ROUTES[self.path]
        self.send_data(200, mime+'; charset=utf-8', (ASSETS/name).read_bytes())

    def do_POST(self):
        if not self.allowed() or self.headers.get_all('Origin') != ['http://'+self.headers['Host']]:
            return self.send_error(403)
        if self.path != '/api' or self.headers.get('Content-Type') != 'application/json':
            return self.send_error(400)
        try:
            size = int(self.headers['Content-Length'])
            if not 0 < size <= 8000:
                raise ValueError('Anfrage zu groß')
            msg = json.loads(self.rfile.read(size))
            if not isinstance(msg, dict):
                raise ValueError('JSON-Objekt erwartet')
            check_patch(msg.get('settings', {}))
            result = getattr(self.server, 'control', request_control)(msg)
        except (ValueError, TypeError) as exc:
            result = dict(error=str(exc))
        except (OSError, subprocess.SubprocessError):
            result = dict(error='Display-Schnittstelle nicht erreichbar')
        self.send_data(400 if 'error' in result else 200, 'application/json', json.dumps(result).encode())

def main():
    port = int(os.getenv('DISPLAY_PORT', '8080'))
    with ThreadingHTTPServer(('0.0.0.0', port), Handler) as server:
        server.serve_forever()

if __name__ == '__main__':
    main()
