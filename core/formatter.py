"""Conservative layout for flat Oracle SELECTs. Expressions remain opaque."""
import re
from typing import NamedTuple


class Clause(NamedTuple):
    name: str
    parts: tuple


class Select(NamedTuple):
    comments: tuple
    clauses: tuple
    terminated: bool


LEX = re.compile(
    r"""(?P<space>\s+)|(?P<comment>--[^\r\n]*|/\*.*?\*/)"""
    r"""|(?P<quoted>[nN]?'(?:''|[^'])*'|"(?:""|[^"])*")"""
    r"""|(?P<bind>:[\w$#]+)|(?P<word>[\w$#]+)|(?P<symbol>.)""", re.S)
KEYS = set('SELECT DISTINCT ALL FROM WHERE GROUP BY HAVING ORDER ASC DESC NULLS '
           'FIRST LAST INNER OUTER LEFT RIGHT FULL CROSS JOIN ON AS AND OR NOT '
           'IS NULL BETWEEN LIKE IN DATE TIMESTAMP'.split())
HEADS = sorted((tuple(x.split()) for x in (
    'SELECT', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'HAVING', 'ON',
    'JOIN', 'INNER JOIN', 'LEFT JOIN', 'LEFT OUTER JOIN', 'RIGHT JOIN',
    'RIGHT OUTER JOIN', 'FULL JOIN', 'FULL OUTER JOIN', 'CROSS JOIN'
)), key=len, reverse=True)
PAD = {'FROM': 2, 'WHERE': 1, 'ON': 4, 'JOIN': 2, 'HAVING': 0}
UNSUPPORTED = set('UNION INTERSECT MINUS MODEL CONNECT START PIVOT UNPIVOT '
                  'MATCH_RECOGNIZE CASE FETCH OFFSET FOR QUALIFY WITH'.split())


def lex(sql):
    result = []
    for m in LEX.finditer(sql):
        text = m[0]
        if m.lastgroup == 'space':
            continue
        if m.lastgroup == 'symbol' and (text in "'\"" or sql.startswith('/*', m.start())):
            raise ValueError('Unclosed quote or comment.')
        if m.lastgroup == 'word' and text.upper() in ('Q', 'NQ') and sql[m.end():m.end()+1] == "'":
            raise ValueError('Alternative quoting is not supported in this preview.')
        key = text.upper() if m.lastgroup == 'word' else text
        result.append((key, m.start(), m.end(), m.lastgroup))
    return result


def signature(sql):
    return [key if key in KEYS else sql[a:b] for key, a, b, _ in lex(sql)]


def parse_select(sql):
    tokens = lex(sql)
    comments, clauses, pieces = [], [], []
    head = None
    depth = 0
    pending_between = False
    start = end = None

    def flush():
        nonlocal start
        if start is None:
            raise ValueError('Incomplete clause or expression.')
        pieces.append(sql[start:end])
        start = None

    i = 0
    while i < len(tokens):
        word, a, b, kind = tokens[i]
        if kind == 'comment':
            if head:
                raise ValueError('Inline comments and hints are preserved by skipping formatting.')
            comments.append(sql[a:b])
            i += 1
            continue
        if not head and word != 'SELECT':
            raise ValueError('Only flat SELECT statements are supported. Select a query first.')
        if word in UNSUPPORTED or (word == 'SELECT' and head):
            raise ValueError('This query uses an unsupported construct: ' + word)
        if word == ';':
            if depth or i != len(tokens)-1:
                raise ValueError('Choose a single SELECT statement.')
            break
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
            if depth < 0:
                raise ValueError('Unbalanced parentheses.')
        if not depth:
            keys = tuple(t[0] for t in tokens[i:i+3])
            match = next((h for h in HEADS if keys[:len(h)] == h), None)
            if match:
                if head:
                    flush()
                    clauses.append(Clause(head, tuple(pieces)))
                head = ' '.join(match)
                pieces = []
                pending_between = False
                i += len(match)
                continue
            if head in ('SELECT', 'ORDER BY', 'GROUP BY') and word == ',':
                flush()
                i += 1
                continue
            if head in ('ON', 'WHERE', 'HAVING'):
                if word == 'BETWEEN':
                    pending_between = True
                elif word == 'AND' and pending_between:
                    pending_between = False
                elif word in ('AND', 'OR'):
                    flush()
        if start is None:
            start = a
        end = b
        i += 1
    if depth or not head:
        raise ValueError('Expected a complete SELECT with balanced parentheses.')
    flush()
    clauses.append(Clause(head, tuple(pieces)))
    if len(clauses) < 2 or clauses[1].name != 'FROM':
        raise ValueError('This preview requires a FROM clause.')
    return Select(tuple(comments), tuple(clauses), tokens[-1][0] == ';')


def format_sql(sql, case='lower', indent=2, comma='trailing', align=True):
    if not isinstance(sql, str) or len(sql) > 250000:
        raise ValueError('Select up to 250,000 characters.')
    if case not in ('lower', 'upper') or indent not in (2, 4, 8) or comma not in ('leading', 'trailing'):
        raise ValueError('Invalid formatting options.')
    if type(indent) is not int or type(align) is not bool:
        raise ValueError('Invalid indentation or alignment.')
    tree = parse_select(sql)
    convert = str.lower if case == 'lower' else str.upper
    lines = list(tree.comments)
    for name, parts in tree.clauses:
        pad = PAD.get(name, indent if name.endswith(' JOIN') else 0) if align else 0
        prefix = ' ' * pad + convert(name) + ' '
        lines.append(prefix + parts[0])
        for part in parts[1:]:
            if name in ('ON', 'WHERE', 'HAVING'):
                width = len(prefix) - (4 if part[:3].upper() == 'AND' else 3) if align else indent
                lines.append(' ' * max(0, width) + part)
            else:
                width = len(prefix) if align else indent
                if comma == 'trailing':
                    lines[-1] += ','
                    lines.append(' ' * width + part)
                else:
                    lines.append(' ' * (width-2) + ', ' + part)
    result = '\n'.join(lines) + (';' if tree.terminated else '')
    # Convert SQL keywords only. Never change strings, binds or quoted names.
    chunks = []
    pos = 0
    for key, a, b, kind in lex(result):
        if kind == 'word' and key in KEYS:
            chunks.extend((result[pos:a], convert(key)))
            pos = b
    chunks.append(result[pos:])
    result = ''.join(chunks)
    if signature(sql) != signature(result):
        raise ValueError('Token verification failed. Formatting cancelled.')
    return result


def statement_ranges(sql):
    """Exclude inter-statement trivia. Quoted and commented semicolons are opaque."""
    start = end = None
    for word, a, b, kind in lex(sql):
        if kind == 'comment':
            continue
        if word == ';':
            if start is not None:
                yield start, b
            start = end = None
            continue
        if start is None:
            start = a
        end = b
    if start is not None:
        yield start, end


def format_script(sql, scope='file', start=0, end=0, **options):
    """Return a replacement and code-point offsets into the original buffer."""
    if not isinstance(sql, str) or len(sql) > 250000:
        raise ValueError('Format supports up to 250,000 characters per tab.')
    if scope not in ('file', 'current', 'selection'):
        raise ValueError('Unknown format scope.')
    if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(sql):
        raise ValueError('Invalid selection range.')
    lo, hi = 0, len(sql)
    if scope == 'selection':
        if start == end:
            raise ValueError('Select one or more complete SELECT queries first.')
        lo, hi = start, end
        for _, a, b, _ in lex(sql):
            if a < lo < b or a < hi < b:
                raise ValueError('Selection cuts through a token. Select the complete query.')
    ranges = list(statement_ranges(sql[lo:hi]))
    if not ranges:
        raise ValueError('No SQL found. Enter a SELECT statement first.')
    if scope == 'current':
        # In a gap prefer the next query, except immediately after a terminator.
        lo, hi = next(((a, b) for a, b in ranges if a == start or start < b), ranges[-1])
        for a, b in ranges:
            if b == start and start < lo:
                lo, hi = a, b
                break
        ranges = [(0, hi-lo)]
    text = sql[lo:hi]
    parts = []
    pos = 0
    for n, (a, b) in enumerate(ranges, 1):
        gap = text[pos:a]
        if n > 1 and not gap.strip() and '\n' not in gap:
            gap = '\n\n'
        parts.append(gap)
        try:
            parts.append(format_sql(text[a:b], **options))
        except ValueError as exc:
            line = sql.count('\n', 0, lo+a) + 1
            raise ValueError(f'Statement {n}, line {line}: {exc} No edits applied.') from exc
        pos = b
    parts.append(text[pos:])
    result = ''.join(parts)
    if signature(sql) != signature(sql[:lo] + result + sql[hi:]):
        raise ValueError('Token verification failed. No edits applied.')
    return dict(formatted=result, start=lo, end=hi, count=len(ranges))
