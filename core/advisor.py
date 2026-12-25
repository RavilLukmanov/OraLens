"""Desktop-only static performance triage. No SQL or identifiers in results."""
import re
from types import SimpleNamespace

from . import dml, oracle_lexer
from .rewrite_review import GUIDANCE, review_blocks

LIMIT = 200
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
BOUNDARY = {';', 'BEGIN', 'THEN', 'ELSE', 'LOOP', '/'}
TITLES = {
    **{code: entry[0] for code, entry in GUIDANCE.items()},
    'OL009': 'Function on filtered column', 'OL010': 'Possible implicit conversion',
    'OL011': 'Leading wildcard', 'OL012': 'Cartesian product',
    'OL013': 'Redundant DISTINCT candidate', 'OL016': 'Commit inside loop',
    'OL017': 'SQL inside loop', 'OL025': 'Disconnected sources',
    'OL026': 'Unrestricted data change', 'OL029': 'UNION duplicate elimination',
    'OL030': 'Correlated scalar aggregate', 'OL031': 'Grouped DISTINCT',
    'OL035': 'Repeated projection', 'N1': 'Possible N+1 lookup',
    'REPEAT': 'Repeated SELECT', 'CALL': 'Repeated function candidate',
    'FILTER': 'Function on DML filter', 'RANGE': 'Open-ended DML range',
}
HIGH = {'OL026', 'OL025', 'OL012', 'N1'}
MEDIUM = {'CORRELATED', 'OL016', 'OL017', 'OL030', 'REPEAT', 'CALL', 'FILTER'}


def repeated_calls(words, local):
    """Compare bounded, complete calls in one SQL statement."""
    stack, seen = [], {}
    for i, word in enumerate(words):
        if word == '(':
            stack.append(i)
        elif word == ')' and stack:
            start = stack.pop()
            if start < 1 or i-start > 96 or not NAME.fullmatch(words[start-1]):
                continue
            j = start-1
            while j >= 2 and words[j-1] == '.' and NAME.fullmatch(words[j-2]):
                j -= 2
            if (j == start-1 and words[j] not in local) or (j and words[j-1] in
                    ('FROM', 'INTO', 'UPDATE', 'JOIN', 'TABLE', 'FUNCTION', 'PROCEDURE')):
                continue
            if 'SELECT' in words[start:i]:
                continue
            key = tuple(words[j:i+1])
            if key in seen:
                if seen[key] is not None:
                    yield seen[key], j
                    seen[key] = None
            else:
                seen[key] = j


def change_hint(masked, raw):
    if next(dml.hints(SimpleNamespace(masked=masked, text=raw)), None):
        return 'OL026', dml.MESSAGES['OL026']
    tokens = dml.top_level(masked, raw)
    words = [w for w, _ in tokens]
    if 'WHERE' not in words:
        return
    where = words.index('WHERE')
    if not dml.target(words[:where]):
        return
    clause = masked[tokens[where][1]+5:].strip()
    if re.match(r'(?:TRUNC|UPPER|LOWER|TO_CHAR|TO_NUMBER|NVL)\s*\(\s*[A-Z][\w$#.]*(?:\s*[,)])', clause, re.I):
        return 'FILTER', 'Check the filter access path and any matching function-based index. Measure affected rows and redo.'
    if re.fullmatch(r'[A-Z][\w$#.]*\s*(?:<=?|>=?)\s*(?:\d+|:[\w$#]+|[A-Z][\w$#]*|\?+)', clause, re.I):
        return 'RANGE', 'A single range bound can match many rows. Check selectivity, undo and lock duration before execution.'


def advise(source, findings):
    items = {}
    local = set(re.findall(r'\bFUNCTION\s+([A-Z][\w$#]*)', source.masked.upper()))

    def add(code, offset, message, first=None):
        line, column = source.location(offset)
        row = dict(code=code, title=TITLES[code], line=line, column=column,
                   priority=1 if code in HIGH else 2 if code in MEDIUM else 3,
                   message=message)
        advice = GUIDANCE.get('CORRELATED' if code == 'OL030' else code)
        if advice:
            row.update(rewrite=advice[2], effect=advice[3])
        if first is not None:
            row['first'] = source.location(first)
        items[code, offset] = row

    for f in findings:
        if f.code in TITLES:
            add(f.code, source.starts[f.line-1]+f.column-1, f.message)
    loops, seen = [], {}
    for chunk in re.finditer(r'[^;]+', source.masked):
        stream = list(oracle_lexer.MASKED.finditer(source.masked, *chunk.span()))
        words = [source.text[t.start():t.end()] if t[0].startswith('?') else t[0].upper() for t in stream]
        pending = None
        for i, word in enumerate(words):
            prev = words[i-1] if i else ';'
            if word in ('FUNCTION', 'PROCEDURE', 'DECLARE') or (word == '/' and not i):
                seen.clear()
                loops.clear()
            if word == 'END' and (i+1 == len(words) or words[i+1] not in ('LOOP', 'IF', 'CASE')):
                seen.clear()
            if word == 'FOR' and i+2 < len(words) and words[i+2] == 'IN':
                pending = words[i+1]
            if word == 'LOOP':
                if prev == 'END':
                    if loops:
                        loops.pop()
                else:
                    loops.append(pending)
                pending = None
            assignment = word == ':=' or (word == 'RETURN' and prev in BOUNDARY)
            cursor_query = (word in ('SELECT', 'WITH') and i >= 3 and
                            ((prev == 'FOR' and words[i-3] == 'OPEN') or
                             (prev == 'IS' and words[i-3] == 'CURSOR')))
            if not assignment and not cursor_query and (prev not in BOUNDARY or word not in
                                   ('SELECT', 'DELETE', 'UPDATE', 'INSERT', 'MERGE', 'WITH')):
                continue
            pos = stream[i].start()
            sql = words[i:]
            masked = source.masked[pos:chunk.end()]
            if word in ('DELETE', 'UPDATE'):
                hint = change_hint(masked, source.text[pos:chunk.end()])
                if hint:
                    add(hint[0], pos, hint[1])
            if word in ('SELECT', 'WITH') and 'FROM' in sql:
                for code, offset, first in review_blocks(masked):
                    if code == 'CORRELATED' and ('OL030', pos+offset) in items:
                        continue
                    add(code, pos+offset, GUIDANCE[code][1], pos+first if first is not None else None)
                if ('OL017', pos) in items and 'WHERE' in sql:
                    predicate = sql[sql.index('WHERE')+1:]
                    active = set(loops)
                    if any(w in active and (not j or predicate[j-1] != '.')
                           for j, w in enumerate(predicate)):
                        del items['OL017', pos]
                        add('N1', pos, 'The filter references a loop variable. Compare execution counts with iterations and check whether a join preserves missing and duplicate rows.')
                # Optimizer hints can change the plan even when tokens match.
                hints = re.findall(r'/\*\+.*?\*/|--\+[^\r\n]*', source.text[pos:chunk.end()], re.S)
                key = (tuple(sql), tuple(hints))
                if key in seen:
                    if seen[key] is not None:
                        add('REPEAT', pos, 'Same SELECT tokens in this block. Compare inputs, intervening writes and consistency requirements before sharing results.', seen[key])
                        seen[key] = None
                else:
                    seen[key] = pos
            for original, repeat in repeated_calls(sql, local):
                add('CALL', stream[i+repeat].start(), 'Repeated call syntax with identical arguments. Exclude collection access and check execution counts, side effects and determinism before sharing results.', stream[i+original].start())
            break
    rows = sorted(items.values(), key=lambda r: (r['priority'], r['line'], r['column'], r['code']))
    return dict(rows=rows[:LIMIT], total=len(rows), truncated=len(rows)>LIMIT)
