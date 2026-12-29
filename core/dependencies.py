"""Static references for Desktop. Names are lexical, not dictionary identities."""
import re
from collections import Counter
if __package__:
    from . import oracle_lexer
else:
    import oracle_lexer
if __package__:
    from .oralens import CTE_HEADER, Source
else:
    from oralens import CTE_HEADER, Source

IDENT = re.compile(r'[A-Z][A-Z0-9_$#]*')
BOUNDARY = {';', 'BEGIN', 'THEN', 'ELSE', 'LOOP', 'CALL', 'EXEC', 'EXECUTE'}
STOP = {'WHERE', 'GROUP', 'ORDER', 'CONNECT', 'START', 'HAVING', 'UNION',
        'MINUS', 'INTERSECT', 'FETCH', 'RETURNING', 'SET', 'VALUES'}
SKIP = {'SELECT', 'WITH', 'SET', 'ONLY', 'TABLE', 'XMLTABLE', 'JSON_TABLE', 'LATERAL'}
MAX_ROWS = 2000


def qualified(words, i):
    if not IDENT.fullmatch(words[i]):
        return '', i
    end = i + 1
    while words[end] == '.' and IDENT.fullmatch(words[end+1]):
        end += 2
    return ''.join(words[i:end]), end


def references(source, definitions=None):
    text = source.masked
    local_calls = set(re.findall(r'(?i)\b(?:FUNCTION|PROCEDURE)\s+([A-Z][A-Z0-9_$#]*)', text.upper()))
    current = None
    unit = 0
    routine = 'Script'
    frames = []
    package = ''
    # Slash-delimited units may contain many statements. CTEs never leak
    # across statement boundaries, while routine context survives semicolons.
    for stmt in re.finditer(r'[^;]+', text):
        stream = [(m[0].upper(), m.start()) for m in oracle_lexer.MASKED.finditer(text, stmt.start(), stmt.end())]
        words = [w for w, _ in stream] + [''] * 4
        if not stream:
            continue
        contexts = []
        visible = {}
        openings = {}
        context = routine
        in_from = query = merge = False
        multi_insert = None
        header = False
        skip = 0
        for i, (word, pos) in enumerate(stream):
            if i < skip:
                continue
            prev = words[i-1] if i else ';'
            nxt = words[i+1]
            if word == '/' and not i:
                routine = context = 'Script'
                package = ''
                frames.clear()
                current = None
                unit += 1
                continue
            if word == 'PACKAGE':
                package, skip = qualified(words, i + 1 + (nxt == 'BODY'))
                continue
            if word in ('FUNCTION', 'PROCEDURE'):
                name, skip = qualified(words, i+1)
                if name and any(w in ('AS', 'IS') for w in words[skip:]):
                    frames.append(('routine', routine, current))
                    routine = context = (package + '.' if package else '') + name
                    if definitions is not None and len(definitions) <= MAX_ROWS:
                        line, column = source.location(stream[i+1][1])
                        definitions.append(dict(name=routine, parent=current, unit=unit,
                                                kind=word, line=line, column=column, package=package,
                                                complexity=1, callers=0, callees=0, unverified=0,
                                                reads=0, writes=0,
                                                local=bool(current is not None or
                                                           (not package and 'CREATE' not in words[:i]))))
                        current = len(definitions)-1
                continue
            # Count decisions in the owning routine only. LOOP covers
            # FOR and WHILE once. END IF / END LOOP are not decisions.
            if current is not None and prev != 'END' and word in ('IF', 'ELSIF', 'LOOP', 'WHEN'):
                definitions[current]['complexity'] += 1
            if word == 'BEGIN':
                if frames and frames[-1][0] == 'routine':
                    frames[-1] = ('body', *frames[-1][1:])
                else:
                    frames.append(('body', routine, current))
                continue
            if word == 'CASE' and prev != 'END':
                frames.append(('case', routine, current))
            if word == 'END' and nxt not in ('IF', 'LOOP'):
                if frames:
                    _, routine, current = frames.pop()
                    context = routine
                continue
            if word == 'WITH' or (word == ',' and header):
                match = CTE_HEADER.match(text, pos + len(word), stmt.end())
                if match:
                    name = match[1].upper()
                    line, col = source.location(match.start(1))
                    node = f'{name} · CTE {line}:{col}'
                    visible[name] = node
                    openings[match.end()-1] = node
                    skip = next(k for k in range(i+1, len(stream)) if stream[k][1] == match.end()-1)
                    header = False
                    continue
            header = False
            if word == '(':
                child = openings.get(pos)
                contexts.append((context, in_from, query, visible, bool(child)))
                context = child or context
                in_from = query = False
                if nxt == 'WITH':
                    visible = visible.copy()
                continue
            if word == ')' and contexts:
                context, in_from, query, visible, header = contexts.pop()
                continue
            if word == 'INSERT' and nxt in ('ALL', 'FIRST') and prev in BOUNDARY:
                multi_insert = len(contexts)
            if word in ('SELECT', 'WITH') and multi_insert == len(contexts):
                multi_insert = None
            if word == 'SELECT':
                query = True
                in_from = False
            if word in STOP:
                in_from = False

            op = None
            start = i + 1
            if word in ('INSERT', 'MERGE') and nxt == 'INTO':
                op, start = word, i+2
                merge = word == 'MERGE'
            elif word == 'INTO' and multi_insert == len(contexts):
                op = 'INSERT'
            elif word == 'UPDATE' and nxt not in ('SET', 'OF', 'ON') and prev != 'FOR' and not merge:
                op = 'UPDATE'
            elif word == 'DELETE' and nxt not in ('WHERE', 'ON', 'CASCADE') and not merge:
                op, start = 'DELETE', i+1+(nxt == 'FROM')
            elif word == 'USING' and merge:
                op = 'SELECT'
            elif (word == 'FROM' and query) or word == 'JOIN' or (word == ',' and in_from):
                op = 'SELECT'
                in_from = True
            if op:
                name, stop = qualified(words, start)
                if not name or name in SKIP or words[stop] == '@':
                    continue
                skip = stop
                kind = 'Table / view'
                if op == 'SELECT' and name in visible:
                    kind, name = 'CTE', visible[name]
            elif IDENT.fullmatch(word) and prev != '.' and word not in SKIP:
                name, stop = qualified(words, i)
                # Qualified calls, explicit CALL and standalone procedure calls.
                if not ((words[stop] == '(' and ('.' in name or name in local_calls or prev in BOUNDARY))
                        or (prev in BOUNDARY and not words[stop] and ('.' in name or name in local_calls))):
                    continue
                if word in ('IF', 'WHILE', 'RETURN', 'OPEN', 'FOR', 'EXIT', 'VALUES',
                            'NOT', 'RAISE', 'INSERT', 'UPDATE', 'DELETE', 'MERGE', 'EXECUTE'):
                    continue
                start, op, kind = i, 'CALL', 'Call candidate'
            else:
                continue
            line, column = source.location(stream[start][1])
            row = dict(context=context, name=name, operation=op, kind=kind,
                       line=line, column=column)
            if definitions is not None and op != 'CALL':
                row['owner'] = current
                if current is not None and kind != 'CTE':
                    definitions[current]['reads' if op == 'SELECT' else 'writes'] += 1
            if definitions is not None and op == 'CALL':
                row['caller'] = current
                row['unit'] = unit
            yield row


def components(edges):
    """Iterative Kosaraju traversal, including direct self calls."""
    reverse = [[] for _ in edges]
    for src, targets in enumerate(edges):
        for dst in targets:
            reverse[dst].append(src)
    visited, order = set(), []
    for root in range(len(edges)):
        stack = [(root, False)]
        while stack:
            node, closing = stack.pop()
            if closing:
                order.append(node)
            elif node not in visited:
                visited.add(node)
                stack.append((node, True))
                stack.extend((dst, False) for dst in edges[node] if dst not in visited)
    visited.clear()
    groups = []
    for root in reversed(order):
        if root in visited:
            continue
        stack = [root]
        group = []
        while stack:
            node = stack.pop()
            if node in visited:
                continue
            visited.add(node)
            group.append(node)
            stack.extend(reverse[node])
        if len(group) > 1 or root in edges[root]:
            groups.append(sorted(group))
    return groups


def link_calls(nodes, rows, incomplete, source):
    # Local declarations take precedence over package and standalone names.
    index = {}
    for i, node in enumerate(nodes):
        name = node['name']
        if node['local']:
            keys = [(node['unit'], node['parent'], name.split('.')[-1])]
        else:
            keys = [name]
            if '.' in name and (not node['package'] or '.' in node['package']):
                keys.append(name.split('.', 1)[1])
        for key in keys:
            index.setdefault(key, []).append(i)
    edges = [set() for _ in nodes]
    for row in rows:
        if row['operation'] != 'CALL':
            continue
        src, unit = row['caller'], row.pop('unit')
        name = row['name']
        row['target'] = None
        if incomplete:
            continue
        candidates = []
        if '.' not in name:
            scope = src
            while scope is not None:
                candidates = index.get((unit, scope, name))
                if candidates:
                    break
                scope = nodes[scope]['parent']
            if not candidates:
                candidates = index.get((unit, None, name))
            if not candidates and src is not None:
                prefix = nodes[src]['package'] or nodes[src]['name'].rpartition('.')[0]
                if prefix:
                    candidates = index.get(prefix+'.'+name)
        candidates = candidates or index.get(name, [])
        if len(candidates) == 1:
            dst = candidates[0]
            row['target'] = dst
            if src is not None:
                edges[src].add(dst)
        elif src is not None:
            nodes[src]['unverified'] += 1

    # A bare function reference can omit parentheses. Any second lexical
    # occurrence suppresses the unused hint, even if it is ambiguous.
    local_names = {n['name'].split('.')[-1] for n in nodes if n['local']}
    mentions = Counter()
    if local_names and not incomplete:
        previous = ''
        for token in oracle_lexer.MASKED.finditer(source.masked):
            word = token[0].upper()
            if word.startswith('?') and source.text[token.start()] == '"':
                word = source.text[token.start()+1:token.end()-1].upper()
            if word in local_names and previous != 'END':
                mentions[word] += 1
            previous = word
    for src, targets in enumerate(edges):
        nodes[src]['callees'] = len(targets)
        for dst in targets:
            nodes[dst]['callers'] += 1
    for node in nodes:
        short = node['name'].split('.')[-1]
        node['unused_candidate'] = (not incomplete and node['local'] and
                                    not node['callers'] and mentions[short] == 1)
        for key in ('local', 'package', 'unit', 'parent'):
            del node[key]
    return components(edges)


def dependencies(sql):
    rows, nodes = [], []
    truncated = False
    source = Source(sql)
    for row in references(source, nodes):
        if len(rows) == MAX_ROWS or len(nodes) > MAX_ROWS:
            truncated = True
            break
        rows.append(row)
    truncated = truncated or len(nodes) > MAX_ROWS
    nodes = nodes[:MAX_ROWS]
    cycles = link_calls(nodes, rows, truncated, source)
    return dict(rows=rows, truncated=truncated, routines=nodes, cycles=cycles)
