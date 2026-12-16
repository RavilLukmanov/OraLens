"""Static references for Desktop. Names are lexical, not dictionary identities."""
import re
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


def references(source):
    text = source.masked
    local_calls = set(re.findall(r'(?i)\b(?:FUNCTION|PROCEDURE)\s+([A-Z][A-Z0-9_$#]*)', text.upper()))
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
                continue
            if word == 'PACKAGE':
                package, skip = qualified(words, i + 1 + (nxt == 'BODY'))
                continue
            if word in ('FUNCTION', 'PROCEDURE'):
                name, skip = qualified(words, i+1)
                if name and any(w in ('AS', 'IS') for w in words[skip:]):
                    frames.append(('routine', routine))
                    routine = context = (package + '.' if package else '') + name
                continue
            if word == 'BEGIN':
                if frames and frames[-1][0] == 'routine':
                    frames[-1] = ('body', frames[-1][1])
                else:
                    frames.append(('body', routine))
                continue
            if word == 'CASE' and prev != 'END':
                frames.append(('case', routine))
            if word == 'END' and nxt not in ('IF', 'LOOP'):
                if frames:
                    _, routine = frames.pop()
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
            yield dict(context=context, name=name, operation=op, kind=kind,
                       line=line, column=column)


def dependencies(sql):
    rows = []
    for row in references(Source(sql)):
        if len(rows) == MAX_ROWS:
            return dict(rows=rows, truncated=True)
        rows.append(row)
    return dict(rows=rows, truncated=False)
