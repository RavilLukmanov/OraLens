"""Local OraLens Desktop preview."""
import base64
import csv
import json
import re
import secrets
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from core.metadata import load_metadata
from core.oralens import analyze, mask_literals

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)


def overview(sql):
    """Describe lexical features without claiming full PL/SQL support."""
    code = mask_literals(sql)
    words = re.findall(r'[\w$#]+', code.upper())
    obj = re.match(
        r'\s*(?:CREATE\s+(?:OR\s+REPLACE\s+)?(?:(?:NON)?EDITIONABLE\s+)?)?'
        r'(PACKAGE\s+BODY|FUNCTION|PROCEDURE|PACKAGE|TRIGGER|DECLARE|BEGIN)\b',
        code, re.I)
    kind = 'SQL'
    if obj:
        kind = ' '.join(obj[1].title().split())
        if kind in ('Begin', 'Declare'):
            kind = 'Anonymous block'
    return dict(kind=kind, lines=len(sql.splitlines()), selects=words.count('SELECT'),
                joins=words.count('JOIN'))


def review(data):
    if not isinstance(data, dict):
        raise ValueError('Expected SQL text.')
    catalog = None
    if data.get('sample') is True:
        catalog = load_metadata(ROOT / 'core' / 'columns.csv')
    elif data.get('file'):
        ext = Path(data['file']).suffix.lower()
        if ext not in ('.csv', '.xlsx'):
            raise ValueError('Choose CSV or XLSX.')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ('columns' + ext)
            path.write_bytes(base64.b64decode(data['body'], validate=True))
            catalog = load_metadata(path)
    if data.get('action') == 'inspect':
        if not catalog:
            raise ValueError('Choose a column export first.')
        return dict(rows=[[*key, column.data_type, 'Y' if column.nullable else 'N']
                          for key, column in sorted(catalog.items())],
                    example=(ROOT / 'core' / 'not_in.sql').read_text(encoding='utf-8')
                    if data.get('sample') is True else None)
    if not isinstance(data.get('sql'), str):
        raise ValueError('Expected SQL text.')
    return dict(columns=len(catalog or {}), overview=overview(data['sql']),
                rules=[code for code in ('OL001', 'OL002', 'OL003', 'OL004', 'OL005')
                       if catalog or code != 'OL002'], findings=[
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
