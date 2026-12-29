"""Review ordinary static DML without executing it or exposing SQL in messages."""
import operator
import re

if __package__:
    from . import logic_tree, constraints
    from .oracle_lexer import MASKED
else:
    import logic_tree, constraints
    from oracle_lexer import MASKED

MESSAGES = {
    'OL026': 'Unrestricted data change. Every target row may be affected. Verify the intended scope before running this statement. Full-table cleanup can be intentional; a table name or subsequent refill does not prove that it is safe.',
}
STATEMENT = re.compile(r'[^;]+')
SCRIPT_BREAK = re.compile(r'(?m)^[ \t]*/[ \t]*\r?$')
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
RESERVED = {'FROM', 'WHERE', 'SET', 'INTO', 'RETURNING', 'RETURN', 'LOG', 'ERRORS', 'END', 'LOOP', 'THEN'}
BOUNDARIES = {'BEGIN', 'THEN', 'ELSE', 'LOOP'}


def name(word):
    return bool(NAME.fullmatch(word)) and word not in RESERVED


def top_level(sql, raw=None):
    depth = 0
    tokens = []
    for token in MASKED.finditer(sql):
        word = token[0].upper()
        if raw is not None and word.startswith('?') and re.fullmatch(r'"(?:""|[^"])+"', raw[token.start():token.end()]):
            word = 'QUOTED_ID'
        if word == '(':
            if not depth:
                tokens.append(('()', token.start()))
            depth += 1
        elif word == ')':
            depth -= 1
            if depth < 0:
                return []
        elif not depth:
            tokens.append((word, token.start()))
    return [] if depth else tokens


def target(words):
    """Recognize ordinary targets with optional schema, quoted names and alias."""
    i = 1
    if words[0] == 'DELETE' and words[1:2] == ['FROM']:
        i += 1
    if i >= len(words) or not name(words[i]):
        return False
    i += 1
    if words[i:i+1] == ['.']:
        if i+1 >= len(words) or not name(words[i+1]):
            return False
        i += 2
    if i < len(words) and name(words[i]):
        i += 1
    if words[0] == 'DELETE':
        return i == len(words)
    return (words[i:i+1] == ['SET'] and '=' in words[i+2:-1])


COMPARE = {'=': operator.eq, '!=': operator.ne, '<>': operator.ne,
           '<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge}


def integer(node):
    tokens = constraints.parts(node)
    if len(tokens) > 2 or any(t.children or len(t.kind) > 15 for t in tokens):
        return None
    text = ''.join(t.kind for t in tokens)
    if re.fullmatch(r'[+-]?[0-9]{1,15}', text):
        return int(text)
    return None


def always_true(clause):
    """Prove TRUE only. Unknown leaves cannot prove a conjunction."""
    # Do not let a partial tree ending at a clause boundary prove the whole filter.
    for token in MASKED.finditer(clause):
        word = token[0].upper()
        if word in logic_tree.STOP or word in logic_tree.START or word in ('CASE', 'WHEN', ','):
            return False
    condition = next(logic_tree.conditions('WHERE ' + clause), None)
    if not condition:
        return False
    pending = [(condition.root, False)]
    values = []
    while pending:
        node, visited = pending.pop()
        node = constraints.unwrap(node)
        if node.kind in ('AND', 'OR') and len(node.children) == 2:
            if not visited:
                pending.append((node, True))
                pending.extend((child, False) for child in node.children)
                continue
            left, right = values.pop(), values.pop()
            values.append((left and right) if node.kind == 'AND' else (left or right))
        elif node.kind in COMPARE and len(node.children) == 2:
            a, b = map(integer, node.children)
            values.append(a is not None and b is not None and COMPARE[node.kind](a, b))
        else:
            values.append(False)
    return values == [True]


def forall_prefix(tokens, begin, index):
    """Recognize a FORALL index IN bounds prefix at a PL/SQL boundary."""
    if begin < 0 or tokens[begin][0] != 'FORALL' or (begin and tokens[begin-1][0] not in BOUNDARIES):
        return False
    words = [w for w, _ in tokens[begin:index]]
    return len(words) >= 5 and name(words[1]) and words[2] == 'IN' and (
        words[3] in ('INDICES', 'VALUES') and words[4] == 'OF' or
        any(words[j:j+2] == ['.', '.'] for j in range(3, len(words)-1)))


def hints(source):
    masked = source.masked
    if not re.search(r'\b(?:UPDATE|DELETE)\b', masked, re.I):
        return
    # Inspect ordinary DML at statement boundaries, including PL/SQL bodies.
    # Parenthesized subqueries and quoted/dynamic SQL are handled separately.
    start = 0
    for end in [m.start() for m in SCRIPT_BREAK.finditer(masked)] + [len(masked)]:
        for stmt in STATEMENT.finditer(masked, start, end):
            tokens = top_level(stmt[0], source.text[stmt.start():stmt.end()])
            forall = -1
            for i, (verb, offset) in enumerate(tokens):
                if verb == 'FORALL':
                    forall = i
                elif verb in BOUNDARIES:
                    forall = -1
                if verb not in ('UPDATE', 'DELETE'):
                    continue
                is_forall = forall_prefix(tokens, forall, i)
                forall = -1
                if i and tokens[i-1][0] not in BOUNDARIES and not is_forall:
                    continue
                remaining = tokens[i:]
                words = [word for word, _ in remaining]
                stop = next((j for j, w in enumerate(words)
                             if w in ('RETURNING', 'RETURN') or words[j:j+2] == ['LOG', 'ERRORS']), len(words))
                where = words.index('WHERE') if 'WHERE' in words[:stop] else stop
                if not target(words[:where]):
                    continue
                limit = remaining[stop][1] if stop < len(remaining) else len(stmt[0])
                if where == stop or always_true(stmt[0][remaining[where][1] + 5:limit]):
                    yield 'OL026', stmt.start() + offset
        start = end + 1
