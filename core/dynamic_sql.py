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
    inputs: Optional[tuple] = ()
    outputs: Optional[tuple] = ()
    branch: str = ''
    note: str = ''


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


def call_slots(tokens, source):
    """Treat a call inside a concatenation as one unknown text fragment."""
    if not any(t[0] == '||' for t in tokens):
        return tokens
    result = []
    i = 0
    while i < len(tokens):
        word, pos, end = tokens[i]
        j = i + 1
        if NAME.fullmatch(word):
            while j + 1 < len(tokens) and tokens[j][0] == '.' and NAME.fullmatch(tokens[j+1][0]):
                j += 2
            if j < len(tokens) and tokens[j][0] == '(':
                depth = 1
                j += 1
                while j < len(tokens) and depth:
                    depth += (tokens[j][0] == '(') - (tokens[j][0] == ')')
                    j += 1
                if depth:
                    return []
                line, column = source.location(pos)
                result.append((f'@CALL_L{line}_C{column}', pos, tokens[j-1][2]))
                i = j
                continue
        result.append(tokens[i])
        i += 1
    return result if any(t[0] == '||' for t in result) else tokens


def expression(tokens, source, values, budget):
    """Keep unknown simple operands as spans, never infer their values."""
    tokens = call_slots(tokens, source)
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
                value = None if word.startswith('@') else values.get(word)
                if (value is None and len(tokens) > 1 and (NAME.fullmatch(word) or word.startswith('@'))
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


def argument_locations(tokens, source):
    """Expose source coordinates only, never raw argument expressions."""
    result = []
    start = depth = 0
    for i, (word, pos, _) in enumerate(tokens + [(',', 0, 0)]):
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
            if depth < 0:
                return None
        elif word == 'USING':
            return None
        elif word == ',' and depth == 0:
            if i == start or [t[0] for t in tokens[start:i]] in (['IN'], ['OUT'], ['IN', 'OUT']):
                return None
            result.append(source.location(tokens[start][1]))
            start = i + 1
    return None if depth else tuple(result)


def clauses(tail, source):
    words = [t[0] for t in tail]
    split = next((i for i, w in enumerate(words) if w in ('RETURN', 'RETURNING')), len(tail))
    inputs = outputs = ()
    if 'USING' in words[:split]:
        inputs = argument_locations(tail[words.index('USING')+1:split], source)
    if split < len(tail):
        start = split + 1
        if words[start:start+2] == ['BULK', 'COLLECT']:
            start += 2
        if words[start:start+1] != ['INTO']:
            return None, None
        outputs = argument_locations(tail[start+1:], source)
    return inputs, outputs


def match_positions(names, locations):
    rows = []
    for i in range(min(100, max(len(names), len(locations)))):
        rows.append(dict(position=i+1, name=names[i] if i < len(names) else None,
                         target=locations[i] if i < len(locations) else None))
    missing = [dict(position=i+1, name=names[i])
               for i in range(len(locations), min(len(names), len(locations)+10))]
    return dict(positions=len(names), arguments=len(locations), missing=missing, rows=rows)


def bind_summary(inner, template):
    sql = inner.masked
    if (template['inputs'] is None or template['outputs'] is None or not supported(inner)
            or re.search(r':\s*\?', sql)):
        return None
    dml = re.match(r'\s*(INSERT|UPDATE|DELETE)\b', sql, re.I)
    if template['kind'] == 'OPEN FOR' and not re.match(r'\s*(SELECT|WITH)\b', sql, re.I):
        return None
    inputs, outputs = [], []
    returning = into = False
    for token in MASKED.finditer(sql):
        word = token[0].upper()
        if word in ('RETURN', 'RETURNING'):
            if not dml or returning:
                return None
            returning = True
        elif returning and word == 'INTO':
            into = True
        elif re.fullmatch(r':[\w$#]+', word):
            (outputs if into else inputs).append(inner.text[token.start():token.end()][:128])
    if returning and (not into or not outputs):
        return None
    result = match_positions(inputs, template['inputs'])
    if returning or template['outputs']:
        result['returning'] = match_positions(outputs, template['outputs'])
    return result


MAX_PATHS = 16
MAX_DEPTH = 8


def fork(paths, label):
    return [(f'{path} / {label}' if path else label, env.copy()) for path, env in paths]


def empty_paths():
    return [('', {})]


def case_paths(tokens, paths):
    """Expand one complete CASE expression without evaluating predicates."""
    words = [t[0] for t in tokens]
    if 'CASE' not in words:
        return [(label, env, tokens) for label, env in paths]
    if words.count('CASE') != 1 or words.count('END') != 1 or words.count('ELSE') != 1:
        return []
    start, other, end = map(words.index, ('CASE', 'ELSE', 'END'))
    whens = [i for i, word in enumerate(words) if word == 'WHEN']
    if (not whens or not start < whens[0] <= whens[-1] < other < end
            or (len(whens)+1) * len(paths) > MAX_PATHS):
        return []
    arms = []
    for n, (a, b) in enumerate(zip(whens, whens[1:] + [other]), 1):
        if words[a+1:b].count('THEN') != 1:
            return []
        then = words.index('THEN', a+1, b)
        if then == a+1 or then+1 == b:
            return []
        arms.append((f'CASE WHEN {n}', tokens[then+1:b]))
    if other+1 == end:
        return []
    arms.append(('CASE ELSE', tokens[other+1:end]))
    return [(label, env, tokens[:start]+body+tokens[end+1:])
            for name, body in arms for label, env in fork(paths, name)]


def local_procedures(source):
    """Restrict resolution to one block with flat, unambiguous declarations."""
    sql = source.masked.upper()
    if not re.search(r'\bPROCEDURE\b', sql):
        return {}
    if (len(re.findall(r'\bDECLARE\b', sql)) > 1 or
            re.search(r'\bPACKAGE\b|(?:^|\n)\s*/\s*\n\s*\S', sql)):
        return {}
    if re.match(r'\s*DECLARE\b', sql):
        prefix = 0
    elif re.match(r'\s*(?:CREATE\s+(?:OR\s+REPLACE\s+)?)?(?:PROCEDURE|FUNCTION)\b', sql):
        prefix = 1
    else:
        return {}
    heads = list(re.finditer(r'\b(PROCEDURE|FUNCTION)\b', sql))
    begins = list(re.finditer(r'\bBEGIN\b', sql))
    if (len(begins) != len(heads)-prefix+1 or len(heads) > 64
            or any(h.start() > b.start() for h, b in zip(heads[prefix:], begins))):
        return {}
    result = {}
    seen = set()
    for head, begin in zip(heads[prefix:], begins):
        if head[1] != 'PROCEDURE':
            return {}
        header = sql[head.end():begin.start()]
        match = re.fullmatch(r'\s*([A-Z][\w$#]*)\s*\(([^();]*)\)\s*(?:AS|IS)\s*', header)
        if not match or match[1] in seen:
            return {}
        seen.add(match[1])
        modes = {}
        for param in match[2].split(','):
            spec = re.fullmatch(r'\s*([A-Z][\w$#]*)\s+(?:(IN\s+OUT|IN|OUT)\s+)?'
                                r'(?:NOCOPY\s+)?[A-Z][\w$#.%]*\s*', param)
            if not spec or spec[1] in modes:
                return {}
            modes[spec[1]] = ' '.join((spec[2] or 'IN').split())
        # An IN formal alone cannot exclude writes to enclosing variables.
        stop = re.compile(r'\bEND\b').search(sql, begin.end())
        if not stop:
            return {}
        body = sql[begin.end():stop.start()].split(';')
        if not body[-1].strip() and all(safe_statement(line.strip(), modes) for line in body[:-1]):
            result[match[1]] = (begins[-1].start(), modes)
    return result


def safe_statement(line, modes):
    if line == 'NULL':
        return True
    match = re.fullmatch(r'([A-Z][\w$#]*)\s*:=\s*([\w$#]+|\?+)', line)
    return bool(match and modes.get(match[1]) in ('OUT', 'IN OUT') and
                (match[2] in modes or match[2].isdigit() or match[2].startswith('?') or match[2] == 'NULL'))


def procedure_call(stmt, signatures, paths, source):
    words = [t[0] for t in stmt]
    if len(words) < 4 or words[1] != '(' or words[-1] != ')' or not NAME.fullmatch(words[0]):
        return None
    line = source.location(stmt[0][1])[0]
    unknown = (empty_paths(), f'L{line} · Cannot verify procedure effects.')
    start, modes = signatures.get(words[0], (0, {}))
    if not modes or stmt[0][1] < start:
        return unknown
    names = list(modes)
    actuals = {}
    named = False
    i = 2
    while i < len(words)-1:
        if len(actuals) >= len(names):
            return unknown
        if words[i+1] == '=>':
            named = True
            formal = words[i]
            i += 2
        elif not named:
            formal = names[len(actuals)]
        else:
            return unknown
        if (formal not in modes or formal in actuals or i >= len(words)-1
                or not NAME.fullmatch(words[i]) or words[i+1] not in (',', ')')):
            return unknown
        actuals[formal] = words[i]
        if words[i+1] == ')' and i+1 != len(words)-1:
            return unknown
        i += 2
    if len(actuals) != len(names) or i != len(words):
        return unknown
    for _, env in paths:
        for formal, actual in actuals.items():
            if modes[formal] != 'IN':
                env.pop(actual, None)
    summary = ', '.join(modes[key] for key in actuals)
    return paths, f'L{line} · Local procedure modes: {summary}.'


def control(stmt, paths, stack):
    """Split conditional prefixes and rejoin alternatives only at END IF."""
    words = [t[0] for t in stmt]
    if words in (['END', 'IF'], ['END', 'CASE']):
        if not stack:
            return [], empty_paths()
        frame = stack.pop()
        if frame is None or not frame['has_else'] or frame['case'] != (words[1] == 'CASE'):
            return [], empty_paths()
        joined = frame['done'] + paths
        return [], joined if len(joined) <= MAX_PATHS else empty_paths()

    i = 0
    while i < len(words):
        word = words[i]
        is_case = word == 'CASE'
        if is_case:
            word = 'IF'
            while i < len(words) and words[i] != 'WHEN':
                i += 1
        elif word == 'WHEN' and stack and stack[-1] and stack[-1]['case']:
            word = 'ELSIF'
        if word in ('IF', 'ELSIF', 'ELSE'):
            if word == 'IF':
                stack.append(dict(base=paths, done=[], count=0, has_else=False, case=is_case)
                             if len(stack) < MAX_DEPTH else None)
            frame = stack[-1] if stack else None
            if frame is not None and word != 'IF':
                if frame['has_else'] or len(frame['done']) + len(paths) >= MAX_PATHS:
                    stack[-1] = frame = None
                else:
                    frame['done'].extend(paths)
            if frame is None:
                paths = empty_paths()
            else:
                label = word
                if word == 'ELSIF':
                    frame['count'] += 1
                    label += ' ' + str(frame['count'])
                if frame['case']:
                    label = 'CASE ELSE' if word == 'ELSE' else f"CASE WHEN {frame['count']+1}"
                frame['has_else'] = word == 'ELSE'
                paths = fork(frame['base'], label)
            i += 1
            if word != 'ELSE':
                while i < len(words) and words[i] != 'THEN':
                    if words[i] == 'CASE':
                        if stack:
                            stack[-1] = None
                        return [], empty_paths()
                    i += 1
                if i == len(words):
                    return [], empty_paths()
                i += 1
        elif word in ('BEGIN', 'LOOP', 'EXCEPTION'):
            paths = empty_paths()
            i += 1
        else:
            break
    if ('CASE' in words[i:] and i < len(words) and
            (words[i] in ('OPEN', 'EXECUTE') or words[i+1:i+2] == [':='])):
        return stmt[i:], paths
    boundary = max((j for j in range(i, len(words)) if words[j] in
                    ('BEGIN', 'THEN', 'ELSE', 'LOOP', 'EXCEPTION')), default=-1)
    if boundary >= 0:
        return stmt[boundary+1:], empty_paths()
    return stmt[i:], paths


def sites(source):
    """Only inspect SQL operands of dynamic statements ending in semicolons."""
    if not re.search(r'\b(?:EXECUTE|OPEN)\b', source.masked, re.I):
        return
    paths = empty_paths()
    stack = []
    signatures = local_procedures(source)
    note = ''
    budget = [500_000]
    tokens = []
    for m in MASKED.finditer(source.masked):
        word = m[0].upper()
        if word != ';':
            tokens.append((word, m.start(), m.end()))
            continue
        stmt, tokens = tokens, []
        previous_note, note = note, ''
        stmt, paths = control(stmt, paths, stack)
        if not stmt:
            continue
        if stmt[0][0] not in ('EXECUTE', 'OPEN'):
            call = procedure_call(stmt, signatures, paths, source)
            if call:
                paths, note = call
            elif len(stmt) < 3 or stmt[1][0] != ':=':
                paths = empty_paths()
            else:
                alternatives = case_paths(stmt[2:], paths)
                paths = []
                for label, values, rhs in alternatives:
                    assignment(stmt[:2]+rhs, source, values, budget)
                    paths.append((label, values))
                paths = paths or empty_paths()
            continue
        op, pos, _ = stmt[0]
        if op == 'EXECUTE' and len(stmt) > 1 and stmt[1][0] == 'IMMEDIATE':
            start, kind = 2, 'EXECUTE IMMEDIATE'
        elif (op == 'OPEN' and len(stmt) > 2 and NAME.fullmatch(stmt[1][0])
              and stmt[2][0] == 'FOR' and (len(stmt) == 3 or stmt[3][0] not in ('SELECT', 'WITH'))):
            start, kind = 3, 'OPEN FOR'
        else:
            paths = empty_paths()
            continue
        end = next((j for j in range(start, len(stmt))
                    if stmt[j][0] in ('INTO', 'BULK', 'USING', 'RETURNING')), len(stmt))
        inputs, outputs = clauses(stmt[end:], source)
        operand = stmt[start:end]
        if len(paths) > 1 and (not operand or not any(
                word in env for _, env in paths for word, _, _ in operand)):
            paths = empty_paths()
        if len(paths) > 1 and len(operand) == 1 and any(
                operand[0][0] not in env for _, env in paths):
            paths = empty_paths()
        alternatives = case_paths(operand, paths)
        if not alternatives:
            yield Site(kind, pos, None, inputs, outputs)
        for label, values, rhs in alternatives:
            yield Site(kind, pos, expression(rhs, source, values, budget), inputs, outputs, label, previous_note)
        paths = empty_paths()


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
                                               message='Dynamic SQL · ' + (site.branch + ' · ' if site.branch else '') + finding.message)
        if reports is not None and len(reports) < 101:
            line, column = source.location(site.offset)
            reports.append(dict(kind=site.kind, branch=site.branch, line=line, column=column, status=status, findings=count,
                                previewable=value is not None, note=site.note))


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
        return dict(parts=parts, kind=site.kind, inputs=site.inputs, outputs=site.outputs)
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
