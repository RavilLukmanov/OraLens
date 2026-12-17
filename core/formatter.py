"""Preview layout for Oracle SELECT blocks, CTEs and CASE expressions."""
if __package__:
    from . import oracle_lexer
else:
    import oracle_lexer
from typing import NamedTuple
import re


class Clause(NamedTuple):
    name: str
    parts: tuple


class Select(NamedTuple):
    comments: tuple
    clauses: tuple
    terminated: bool


KEYS = set('WITH EXISTS CASE WHEN THEN ELSE END SELECT DISTINCT ALL FROM WHERE GROUP BY HAVING ORDER ASC DESC NULLS '
           'FIRST LAST INNER OUTER LEFT RIGHT FULL CROSS JOIN ON AS AND OR NOT '
           'IS NULL BETWEEN LIKE IN DATE TIMESTAMP'.split())
HEADS = sorted((tuple(x.split()) for x in (
    'SELECT', 'FROM', 'WHERE', 'GROUP BY', 'ORDER BY', 'HAVING', 'ON',
    'JOIN', 'INNER JOIN', 'LEFT JOIN', 'LEFT OUTER JOIN', 'RIGHT JOIN',
    'RIGHT OUTER JOIN', 'FULL JOIN', 'FULL OUTER JOIN', 'CROSS JOIN'
)), key=len, reverse=True)
PAD = {'FROM': 2, 'WHERE': 1, 'ON': 4, 'JOIN': 2, 'HAVING': 0}
UNSUPPORTED = set('UNION INTERSECT MINUS MODEL CONNECT START PIVOT UNPIVOT '
                  'MATCH_RECOGNIZE FETCH OFFSET FOR QUALIFY WITH'.split())


def lex(sql):
    return list(oracle_lexer.layout_tokens(sql))


def signature(sql):
    return [key if key in KEYS else sql[a:b] for key, a, b, _ in lex(sql)]


def parse_select(sql):
    tokens = lex(sql)
    comments, clauses, pieces = [], [], []
    head = None
    depth = cases = 0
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
            raise ValueError('Only SELECT statements are supported. Select a query first.')
        if ((word in UNSUPPORTED and not (word == 'WITH' and depth))
                or (word == 'SELECT' and head and not depth)):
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
        if word == 'CASE':
            cases += 1
        elif word == 'END':
            cases -= 1
            if cases < 0:
                raise ValueError('Unmatched CASE ending.')
        if not depth and not cases:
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
    if depth or cases or not head:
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
    convert = str.lower if case == 'lower' else str.upper
    result = query(sql, 0, (convert, indent, comma, align))
    if len(result) > 250000:
        raise ValueError('Formatted SQL exceeds the editor limit.')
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


def closing(tokens, start, opening, ending):
    depth = 0
    for i in range(start, len(tokens)):
        word = tokens[i][0]
        if word == opening:
            depth += 1
        elif word == ending:
            depth -= 1
            if not depth:
                return i
    raise ValueError('Missing ' + ending + '.')


def expression(text, level, options, base):
    """Indent only inserted breaks, never line breaks inside a literal."""
    if level > 12:
        raise ValueError('Preview supports up to 12 nesting levels.')
    indent = options[1]
    inner = base + ' ' * indent
    tokens = lex(text)
    chunks = []
    pos = i = 0
    while i < len(tokens):
        word, a, b, _ = tokens[i]
        if word == '(' and i+1 < len(tokens) and tokens[i+1][0] in ('SELECT', 'WITH'):
            end = closing(tokens, i, '(', ')')
            body = query(text[b:tokens[end][1]].strip(), level+1, options, inner)
            chunks.extend((text[pos:b], '\n', body, '\n', base, ')'))
        elif word == 'CASE':
            end = closing(tokens, i, 'CASE', 'END')
            cuts = [i]
            j = i + 1
            while j < end:
                key = tokens[j][0]
                if key == 'CASE':
                    j = closing(tokens, j, 'CASE', 'END')
                elif key in ('WHEN', 'ELSE'):
                    cuts.append(j)
                j += 1
            if len(cuts) < 2 or tokens[cuts[1]][0] != 'WHEN':
                raise ValueError('Expected CASE with a WHEN branch.')
            chunks.append(text[pos:a])
            for start, stop in zip(cuts, cuts[1:] + [end]):
                part = text[tokens[start][2]:tokens[stop][1]].strip()
                chunks.append(('\n' + inner if start != i else '') + tokens[start][0])
                if part:
                    chunks.append(' ' + expression(part, level+1, options, inner))
            chunks.append('\n' + base + 'END')
        else:
            i += 1
            continue
        pos = tokens[end][2]
        i = end + 1
    return ''.join(chunks) + text[pos:]


def query(sql, level, options, base=''):
    if level > 12:
        raise ValueError('Preview supports up to 12 nesting levels.')
    convert, indent, comma, align = options
    inner = base + ' ' * indent
    tokens = lex(sql)
    if tokens and tokens[0][0] == 'WITH':
        lines = []
        i = 1
        while i + 3 < len(tokens):
            name, a, b, kind = tokens[i]
            if (kind != 'word' or not re.fullmatch(r'[A-Z][A-Z0-9_$#]*', name)
                    or tokens[i+1][0] != 'AS' or tokens[i+2][0] != '('):
                raise ValueError('Expected WITH name AS (SELECT ...).')
            end = closing(tokens, i+2, '(', ')')
            body = sql[tokens[i+2][2]:tokens[end][1]].strip()
            if lines:
                lines[-1] += ','
            lines.append(base + ('WITH ' if not lines else '     ') + sql[a:b] + ' AS (')
            lines.append(query(body, level+1, options, inner))
            lines.append(base + ')')
            i = end + 1
            if i < len(tokens) and tokens[i][0] == 'SELECT':
                lines.append(query(sql[tokens[i][1]:], level, options, base))
                return '\n'.join(lines)
            if i >= len(tokens) or tokens[i][0] != ',':
                break
            i += 1
        raise ValueError('Expected a SELECT after the CTE list.')
    tree = parse_select(sql)
    lines = list(tree.comments)
    for name, raw in tree.clauses:
        pad = PAD.get(name, indent if name.endswith(' JOIN') else 0) if align else 0
        prefix = ' ' * pad + convert(name) + ' '
        parts = [expression(part, level, options,
                            base + ' ' * (len(prefix) if align or not i else indent))
                 for i, part in enumerate(raw)]
        lines.append(base + prefix + parts[0])
        for part in parts[1:]:
            if name in ('ON', 'WHERE', 'HAVING'):
                width = len(prefix) - (4 if part[:3].upper() == 'AND' else 3) if align else indent
                lines.append(base + ' ' * max(0, width) + part)
            else:
                width = len(prefix) if align else indent
                if comma == 'trailing':
                    lines[-1] += ','
                    lines.append(base + ' ' * width + part)
                else:
                    lines.append(base + ' ' * (width-2) + ', ' + part)
    return '\n'.join(lines) + (';' if tree.terminated else '')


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
