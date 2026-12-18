"""Static extraction only. Never evaluate PL/SQL or substitute runtime values."""
import re
from typing import NamedTuple, Optional

if __package__:
    from .oracle_lexer import MASKED, PAIRS
else:
    from oracle_lexer import MASKED, PAIRS

NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
LIMIT = 100_000


class Value(NamedTuple):
    text: str
    offsets: tuple
    slots: tuple = ()  # (start, end, name) in decoded text


class Site(NamedTuple):
    kind: str
    offset: int
    value: Optional[Value]
    using_count: Optional[int] = None


def literal(raw, start):
    """Keep the original offset of each decoded character."""
    if len(raw) > LIMIT or not raw.endswith("'"):
        return None
    prefix = 1 if raw[:1].upper() == 'N' else 0
    if raw[prefix:prefix+2].upper() == "Q'":
        i = prefix + 2
        if len(raw) < i + 3 or raw[-2] != PAIRS.get(raw[i], raw[i]):
            return None
        return Value(raw[i+1:-2], tuple(range(start+i+1, start+len(raw)-2)))
    if raw[prefix:prefix+1] != "'" or len(raw) < prefix + 2:
        return None
    offsets = []
    i = prefix + 1
    while i < len(raw)-1:
        offsets.append(start+i)
        if raw[i] == "'":
            if i+1 >= len(raw)-1 or raw[i+1] != "'":
                return None
            i += 1
        i += 1
    return Value(raw[prefix+1:-1].replace("''", "'"), tuple(offsets))


def expression(tokens, source, values, budget):
    """Keep unknown simple operands as spans, never infer their values."""
    parts = []
    depth = 0
    operand = True
    for word, pos, end in tokens:
        if operand and word == '(':
            depth += 1
        elif not operand and word == ')' and depth:
            depth -= 1
        elif not operand and word == '||':
            operand = True
        elif operand:
            if word.startswith('?'):
                value = literal(source.text[pos:end], pos)
            else:
                value = values.get(word)
                if (value is None and len(tokens) > 1 and NAME.fullmatch(word)
                        and word not in ('NULL', 'TRUE', 'FALSE')):
                    marker = '{{' + word + '}}'
                    value = Value(marker, (pos,) * len(marker), ((0, len(marker), word),))
            if value is None:
                return None
            if len(value.text) > budget[0]:
                budget[0] = 0
                return None
            budget[0] -= len(value.text)
            parts.append(value)
            operand = False
        else:
            return None
    if operand or depth:
        return None
    if len(parts) == 1:
        return parts[0]
    slots = []
    base = 0
    for part in parts:
        if len(slots) + len(part.slots) > 512:
            budget[0] = 0
            return None
        slots.extend((base+a, base+b, name) for a, b, name in part.slots)
        base += len(part.text)
    return Value(''.join(p.text for p in parts),
                 tuple(n for p in parts for n in p.offsets), tuple(slots))


def assignment(stmt, source, values, budget):
    # Only consecutive, straight-line assignments can share values.
    if len(stmt) < 3 or not NAME.fullmatch(stmt[0][0]) or stmt[1][0] != ':=':
        values.clear()
        return
    name = stmt[0][0]
    value = expression(stmt[2:], source, values, budget)
    if value is None:
        values.clear()
    else:
        values[name] = value


def count_using(tail):
    """Count outer argument slots without evaluating expressions."""
    if any(word in ('RETURN', 'RETURNING') for word in tail):
        return None
    if 'USING' not in tail:
        return 0
    start = tail.index('USING') + 1
    count = depth = 0
    for i in range(start, len(tail) + 1):
        word = tail[i] if i < len(tail) else ','
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
            if depth < 0:
                return None
        elif word == 'USING':
            return None
        elif word == ',' and depth == 0:
            if start == i or tail[start:i] in (['IN'], ['OUT'], ['IN', 'OUT']):
                return None
            count += 1
            start = i + 1
    return None if depth else count


def bind_summary(inner, template):
    """Limit positional comparisons to one ordinary SQL statement."""
    args = template['using_count']
    sql = inner.masked
    if args is None or not supported(inner) or re.search(r'\bRETURN(?:ING)?\b|:"|:\?', sql, re.I):
        return None
    if template['kind'] == 'OPEN FOR' and not re.match(r'\s*(SELECT|WITH)\b', sql, re.I):
        return None
    positions = 0
    missing = []
    for token in MASKED.finditer(sql):
        if not re.fullmatch(r':[\w$#]+', token[0]):
            continue
        positions += 1
        if positions > args and len(missing) < 10:
            missing.append(dict(position=positions, name=inner.text[token.start():token.end()][:128]))
    return dict(positions=positions, arguments=args, missing=missing)


def sites(source):
    """Only inspect SQL operands of dynamic statements ending in semicolons."""
    if not re.search(r'\b(?:EXECUTE|OPEN)\b', source.masked, re.I):
        return
    values = {}
    budget = [500_000]
    tokens = []
    for m in MASKED.finditer(source.masked):
        word = m[0].upper()
        if word != ';':
            tokens.append((word, m.start(), m.end()))
            continue
        stmt, tokens = tokens, []
        boundary = max((i for i, token in enumerate(stmt) if token[0] in
                        ('BEGIN', 'THEN', 'ELSE', 'LOOP', 'EXCEPTION')), default=-1)
        if boundary >= 0:
            values.clear()
            stmt = stmt[boundary+1:]
        if not stmt:
            values.clear()
            continue
        if stmt[0][0] not in ('EXECUTE', 'OPEN'):
            assignment(stmt, source, values, budget)
            continue
        op, pos, _ = stmt[0]
        if op == 'EXECUTE' and len(stmt) > 1 and stmt[1][0] == 'IMMEDIATE':
            start, kind = 2, 'EXECUTE IMMEDIATE'
        elif (op == 'OPEN' and len(stmt) > 2 and NAME.fullmatch(stmt[1][0])
              and stmt[2][0] == 'FOR' and (len(stmt) == 3 or stmt[3][0] not in ('SELECT', 'WITH'))):
            start, kind = 3, 'OPEN FOR'
        else:
            values.clear()
            continue
        end = next((j for j in range(start, len(stmt))
                    if stmt[j][0] in ('INTO', 'BULK', 'USING', 'RETURNING')), len(stmt))
        using_count = count_using([t[0] for t in stmt[end:]])
        yield Site(kind, pos, expression(stmt[start:end], source, values, budget), using_count)
        values.clear()


def review_sites(source, catalog, analyze_inner, reports):
    """Analyze one SQL level. Never return reconstructed text in the report."""
    for site in sites(source):
        value = site.value
        status = 'Unresolved'
        count = 0
        if value is not None and value.slots:
            status = 'Partial'
        elif value is not None:
            inner = type(source)(value.text)
            status = 'Unsupported'
            if supported(inner):
                status = 'Reviewed'
                for finding in analyze_inner(inner, catalog, scan_dynamic=False):
                    pos = inner.starts[finding.line-1] + finding.column - 1
                    if 0 <= pos < len(value.offsets):
                        line, column = source.location(value.offsets[pos])
                        count += 1
                        yield finding._replace(line=line, column=column,
                                               message='Dynamic SQL · ' + finding.message)
        if reports is not None and len(reports) < 101:
            line, column = source.location(site.offset)
            reports.append(dict(kind=site.kind, line=line, column=column, status=status, findings=count,
                                previewable=value is not None))


def preview(source, index):
    """Return one requested template, separate from the exportable report."""
    if type(index) is not int or not 0 <= index < 100:
        raise ValueError('Invalid call index.')
    for i, site in enumerate(sites(source)):
        if i != index:
            continue
        value = site.value
        if value is None:
            break
        parts = []
        last = 0
        for start, end, name in value.slots:
            parts.append(dict(text=value.text[last:start]))
            parts.append(dict(parameter=name))
            last = end
        parts.append(dict(text=value.text[last:]))
        return dict(parts=parts, kind=site.kind, using_count=site.using_count)
    raise ValueError('No preview available for this call.')


def simulate(parts, values):
    """Substitute only marked operands. Values are literal text fragments."""
    required = {p['parameter'] for p in parts if 'parameter' in p}
    if not required or not isinstance(values, dict) or set(values) != required:
        raise ValueError('Provide exactly one test value per parameter.')
    if any(not isinstance(v, str) or not v or len(v) > 1024 for v in values.values()):
        raise ValueError('Use 1 to 1,024 characters per test value.')
    result = []
    size = 0
    for part in parts:
        fragment = part['text'] if 'text' in part else values[part['parameter']]
        size += len(fragment)
        if size > 250_000:
            raise ValueError('Simulated SQL exceeds the preview limit.')
        result.append(fragment)
    return ''.join(result)


def supported(inner):
    return (re.match(r'\s*(SELECT|WITH|INSERT|DELETE|UPDATE|MERGE)\b', inner.masked, re.I)
            and ';' not in inner.masked.rstrip().removesuffix(';'))
