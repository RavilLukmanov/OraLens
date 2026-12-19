"""Local OraLens Desktop preview."""
import base64
from collections import Counter
from difflib import SequenceMatcher
import csv
import json
import re
import secrets
import tempfile
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from core.advisor import advise
from core.editor import identifier
from core.aliases import complete_alias, declarations
from core.logic_tree import conditions
from core.query_tree import parse_statement
from core.dependencies import dependencies
from core.dynamic_sql import preview as dynamic_preview, simulate, supported, bind_summary
from core.plans import plans, number as plan_number
from core.rewrite_review import sources as block_sources
from core.formatter import format_script
from core.metadata import load_metadata
from core.oralens import BASIC_RULES, RULES, Source, analyze_source

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)


# Desktop priority is independent of CI strict mode.
REVIEW_RULES = frozenset('''
    OL001 OL003 OL006 OL008 OL009 OL010 OL011 OL012 OL013 OL014 OL016 OL017
    OL019 OL020 OL021 OL023 OL025 OL027 OL028 OL029 OL030 OL031 OL032 OL033 OL034 OL035
'''.split())
WARNING_RULES = frozenset(RULES) - REVIEW_RULES


def overview(sql, source=None):
    """Describe lexical features without claiming full PL/SQL support."""
    code = (source or Source(sql)).masked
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


def compare_sql(data):
    """Return line ranges only. The client already has both source texts."""
    left, right = data.get('before'), data.get('after')
    if not isinstance(left, str) or not isinstance(right, str):
        raise ValueError('Expected two SQL texts.')

    def lines(text):
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        return text.split('\n') if text else []

    a, b = lines(left), lines(right)
    if max(len(a), len(b)) > 20000:
        raise ValueError('Compare supports up to 20,000 lines per version.')
    if a == b:
        return dict(changes=[], added=0, removed=0, modified=0)
    # Bound work for repetitive exports without silently dropping common lines.
    start = 0
    while start < min(len(a), len(b)) and a[start] == b[start]:
        start += 1
    end_a, end_b = len(a), len(b)
    while end_a > start and end_b > start and a[end_a-1] == b[end_b-1]:
        end_a -= 1
        end_b -= 1
    old, new = a[start:end_a], b[start:end_b]
    counts = Counter(old)
    if sum(counts[line] for line in new) > 2000000:
        raise ValueError('Too many repeated lines. Compare smaller sections.')
    changes = []
    added = removed = modified = 0
    for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == 'equal':
            continue
        paired = min(j-i, m-k)
        modified += paired
        removed += j-i-paired
        added += m-k-paired
        changes.append([start+i, start+j, start+k, start+m])
    return dict(changes=changes, added=added, removed=removed, modified=modified)


def complexity(source):
    """Report structural review effort per statement, independent of findings."""
    rows = []
    for statement in re.finditer(r'[^;]+', source.masked):
        sql = statement[0]
        if not re.search(r'\bSELECT\b', sql, re.I):
            continue
        tree = parse_statement(sql)
        if tree is None:
            continue
        selects = joins = nesting = branches = 0
        depths = []
        first = None
        for group in tree.groups:
            depth = depths[group.parent] if group.parent is not None else 0
            tokens = [pos for word, pos in group.tokens if word == 'SELECT']
            if tokens:
                first = tokens[0] if first is None else min(first, tokens[0])
                selects += len(tokens)
                nesting = max(nesting, depth)
                depth += 1
            depths.append(depth)
            joins += sum(word == 'JOIN' for word, _ in group.tokens)
        if first is None:
            continue
        root = tree.groups[0].tokens
        ctes = 0
        if root and root[0][0] == 'WITH':
            children = {pos: tree.groups[idx].tokens for pos, idx in tree.openings.items()}
            ctes = len(declarations(root, children))
        for condition in conditions(sql):
            if condition.clause not in ('WHERE', 'ON', 'HAVING'):
                continue
            stack = [condition.root]
            while stack:
                node = stack.pop()
                branches += int(node.kind in ('AND', 'OR'))
                stack.extend(node.children)
        line, column = source.location(statement.start() + first)
        rows.append(dict(line=line, column=column, selects=selects, joins=joins,
                         depth=nesting, ctes=ctes, connectors=branches,
                         score=selects + joins + 2 * nesting + ctes + branches))
        if len(rows) == 101:
            break
    return dict(rows=rows[:100], truncated=len(rows) > 100)


def plan_advice(report, sql):
    """Offer candidate links only when the SQL source can be narrowed down."""
    source = Source(sql)
    statements = [s for s in source.masked.split(';') if s.strip()]
    if len(statements) != 1 or not re.match(r'\s*(SELECT|WITH|UPDATE|DELETE)\b', statements[0], re.I):
        raise ValueError('Use one SELECT, WITH, UPDATE or DELETE in the editor for plan matching.')
    refs = dependencies(sql)
    if refs['truncated']:
        raise ValueError('Too many SQL references for plan matching.')
    objects = {(r['line'], r['column']): r['name'] for r in refs['rows']
               if r['kind'] == 'Table / view'}
    names = set(objects.values())
    counts = Counter(name.split('.')[-1] for name in names)
    hints = advise(source, analyze_source(source))['rows']
    # Scalar and EXISTS findings point to the nested SELECT, not FROM.
    if any(h['code'] in ('OL030', 'CORRELATED') for h in hints):
        tree = parse_statement(source.masked)
        for group in tree.groups if tree else ():
            relations = block_sources(group)
            if relations and len(relations) == 1:
                table = objects.get(source.location(relations[0][2]))
                if table:
                    objects[source.location(group.tokens[group.select.start][1])] = table
    for plan in (report['a'], report['b']):
        if not plan:
            continue
        links = []
        for hint in hints:
            name = objects.get((hint['line'], hint['column']))
            if not name and len(names) == 1:
                name = next(iter(names))
            if not name or hint['code'] == 'UNUSED_CTE':
                continue
            short = name.split('.')[-1]
            matches = [r['id'] for r in plan['rows'] if not r['inactive'] and plan_number(r['starts']) != 0
                       and r['op'].startswith('TABLE ACCESS ')
                       and (r['name'] == name and '.' in name or
                            r['name'] == short and counts[short] == 1)]
            if matches:
                links.append(dict(code=hint['code'], title=hint['title'], line=hint['line'],
                                  column=hint['column'], steps=matches[:20], total=len(matches)))
        plan['links'] = links
    return report


def review(data):
    if not isinstance(data, dict):
        raise ValueError('Expected SQL text.')
    if data.get('action') == 'plans':
        report = plans(data)
        if data.get('sample') is not True and 'match_sql' in data:
            if not isinstance(data['match_sql'], str):
                raise ValueError('Expected editor SQL.')
            return plan_advice(report, data['match_sql'])
        return report
    if data.get('action') == 'format':
        return format_script(data.get('sql'), data.get('scope', 'file'),
                             data.get('start', 0), data.get('end', 0),
                             case=data.get('case', 'lower'), indent=data.get('indent', 2),
                             comma=data.get('comma', 'trailing'), align=data.get('align', True))
    if data.get('action') == 'compare':
        return compare_sql(data)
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
    if data.get('action') == 'dependencies':
        return dict(dependencies(data['sql']), example=(ROOT / 'core/dependencies.sql').read_text(encoding='utf-8'))
    source = Source(data['sql'])
    if data.get('action') == 'identifier':
        return identifier(source, data.get('offset'), data.get('replacement'))
    if data.get('action') == 'performance':
        return advise(source, analyze_source(source, catalog))
    if data.get('action') == 'dynamic_simulate':
        template = dynamic_preview(source, data.get('index'))
        text = simulate(template['parts'], data.get('values'))
        inner = Source(text)
        if not supported(inner):
            raise ValueError('Expected one supported SQL statement.')
        issues = analyze_source(inner, catalog, scan_dynamic=False)
        bindings = bind_summary(inner, template)
        return dict(text=text, total=len(issues), bindings=bindings,
                    findings=[f._asdict() for f in issues[:100]])
    if data.get('action') == 'dynamic_preview':
        template = dynamic_preview(source, data.get('index'))
        if len(template['parts']) == 1:
            template['bindings'] = bind_summary(Source(template['parts'][0]['text']), template)
        return {key: template[key] for key in ('parts', 'kind', 'bindings') if key in template}
    if data.get('action') == 'complete':
        return dict(names=complete_alias(source, catalog or {}, int(data['dot'])))
    refs = []
    outputs = []
    dynamic = []
    findings = analyze_source(source, catalog, refs, outputs, dynamic)
    return dict(sources=sorted(refs[:500], key=lambda r: (r['line'], r['column'])),
                dynamic=dynamic[:100], dynamic_truncated=len(dynamic) > 100,
                complexity=complexity(source),
                lineage=outputs[:500], lineage_truncated=len(outputs) > 500,
                sources_truncated=len(refs) > 500,
                columns=len(catalog or {}), overview=overview(data['sql'], source),
                rules=list(RULES if catalog else BASIC_RULES),
                findings=[dict(f._asdict(), severity='warning' if f.code in WARNING_RULES else 'review')
                          for f in findings])


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, mime='application/json', status=200, nonce=None):
        self.send_response(status)
        self.send_header('Content-Type', mime + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        scripts = f"'nonce-{nonce}'" if nonce else "'none'"
        self.send_header('Content-Security-Policy', f"default-src 'none'; script-src {scripts}; worker-src blob:; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def valid(self):
        return self.path == '/' and self.headers.get('Host') == self.server.address

    def do_GET(self):
        if not self.valid():
            return self.send_error(404)
        nonce = secrets.token_hex(16)
        page = (ROOT / 'desktop.html').read_bytes()
        page = page.replace(b'<script>', f'<script nonce="{nonce}">'.encode(), 1)
        self.reply(page, 'text/html', nonce=nonce)

    def do_POST(self):
        if (not self.valid() or self.headers.get('Origin') != 'http://' + self.server.address
                or not secrets.compare_digest(self.headers.get('X-OraLens', '').encode(), TOKEN.encode())):
            return self.send_error(403)
        try:
            size = int(self.headers.get('Content-Length', 0))
            if not 0 < size <= 12000000:
                raise ValueError('Request exceeds 12 MB or is empty.')
            result = review(json.loads(self.rfile.read(size)))
        except (ValueError, KeyError, TypeError, csv.Error, OSError) as exc:
            return self.reply(json.dumps(dict(error=str(exc))).encode(), status=400)
        self.reply(json.dumps(result).encode())
        if not getattr(self.server, 'editor_connected', False):
            self.server.editor_connected = True
            print('Editor connected.', flush=True)


def serve(open_browser=True):
    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        server.address = '127.0.0.1:' + str(server.server_port)
        url = 'http://' + server.address + '/#' + TOKEN
        print('Open', url, flush=True)
        print('Press Ctrl+C to stop.')
        if open_browser:
            try:
                opened = webbrowser.open(url)
            except (OSError, webbrowser.Error):
                opened = False
            if not opened:
                print('Browser unavailable. Open the local URL above in your browser.', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    serve()
