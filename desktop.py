"""Local OraLens Desktop preview."""
import base64
import csv
import json
import secrets
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from core.metadata import load_metadata
from core.oralens import analyze

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)


def review(data):
    catalog = None
    if data.get('file'):
        ext = Path(data['file']).suffix.lower()
        if ext not in ('.csv', '.xlsx'):
            raise ValueError('Choose CSV or XLSX.')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ('columns' + ext)
            path.write_bytes(base64.b64decode(data['body'], validate=True))
            catalog = load_metadata(path)
    return dict(columns=len(catalog or {}), findings=[
        f._asdict() for f in analyze(data['sql'], catalog)])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, mime='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Content-Security-Policy', "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        return self.path == '/' + TOKEN and self.headers.get('Host') == self.server.address

    def do_GET(self):
        if not self.valid():
            return self.send_error(404)
        self.reply((ROOT / 'desktop.html').read_bytes(), 'text/html')

    def do_POST(self):
        if not self.valid() or self.headers.get('Origin') != 'http://' + self.server.address:
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 12000000:
                raise ValueError('Request exceeds 12 MB or is empty.')
            result = review(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError, csv.Error, OSError) as exc:
            return self.reply(json.dumps(dict(error=str(exc))).encode(), status=400)
        self.reply(json.dumps(result).encode())


def serve():
    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        server.address = '127.0.0.1:' + str(server.server_port)
        url = 'http://' + server.address + '/' + TOKEN
        print('Open', url, flush=True)
        print('Press Ctrl+C to stop.')
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    serve()
