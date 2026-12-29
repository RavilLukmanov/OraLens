"""Partial boolean AST over masked Oracle SQL. Offsets refer to original text."""
from typing import NamedTuple

if __package__:
    from . import constraints
    from .oracle_lexer import MASKED
else:
    import constraints
    from oracle_lexer import MASKED


class Expr(NamedTuple):
    kind: str
    offset: int
    children: tuple = ()


class Condition(NamedTuple):
    clause: str
    root: Expr
    offset: int


START = {'WHERE', 'HAVING', 'ON', 'IF', 'ELSIF'}
STOP = set('SELECT FROM GROUP ORDER UNION INTERSECT MINUS FETCH OFFSET CONNECT '
           'START MODEL QUALIFY FOR RETURNING SET VALUES THEN ELSE JOIN LEFT '
           'RIGHT FULL INNER CROSS NATURAL WHEN END LOOP'.split())
COMPARE = {'=', '!=', '<>', '<', '>', '<=', '>=', 'IS', 'LIKE', 'IN', 'BETWEEN'}
LOGICAL = {'AND', 'OR'}


def operand(items):
    if len(items) == 1:
        return items[0]
    return Expr('VALUE', items[0].offset, tuple(items))


def predicate(items):
    """Keep scalar expressions opaque. Preserve explicit and infix negation."""
    start = 0
    while start < len(items) and items[start].kind == 'NOT':
        start += 1
    if start == len(items):
        return None
    if items[start].kind == 'EXISTS' and start + 1 < len(items):
        result = Expr('EXISTS', items[start].offset, (operand(items[start+1:]),))
    else:
        result = None
        for i in range(start + 1, len(items)):
            op = items[i]
            if op.kind not in COMPARE:
                continue
            negated = op.kind in ('IN', 'LIKE', 'BETWEEN') and items[i-1].kind == 'NOT'
            end = i - int(negated)
            if end == start or i + 1 == len(items):
                return None
            # Do not infer predicates from split/malformed comparison operators.
            if items[i+1].kind in COMPARE:
                return None
            left = operand(items[start:end])
            if op.kind == 'BETWEEN':
                split = next((j for j in range(i+1, len(items)) if items[j].kind == 'AND'), None)
                if split is None or split == i+1 or split+1 == len(items):
                    return None
                args = (left, operand(items[i+1:split]), operand(items[split+1:]))
            elif op.kind == 'IS' and items[i+1].kind == 'NOT' and i+2 < len(items):
                op = Expr('IS NOT', op.offset)
                args = (left, operand(items[i+2:]))
            else:
                args = (left, operand(items[i+1:]))
            result = Expr(op.kind, op.offset, args)
            if negated:
                result = Expr('NOT', items[i-1].offset, (result,))
            break
        if result is None:
            result = operand(items[start:])
    for i in range(start-1, -1, -1):
        result = Expr('NOT', items[i].offset, (result,))
    return result


def expression(items):
    """Reduce conjunctions before disjunctions, with no recursive calls."""
    if not items:
        return None
    if len(items) == 1:
        return items[0] if items[0].kind not in LOGICAL else None
    start = 0
    between = False
    result = term = or_pos = None
    for i in range(len(items) + 1):
        op = items[i] if i < len(items) else None
        if op:
            if op.kind == 'BETWEEN':
                between = True
            if op.kind == 'AND' and between:
                between = False
                continue
            if op.kind not in LOGICAL:
                continue
        atom = predicate(items[start:i])
        if atom is None:
            return None
        term = atom if term is None else Expr('AND', items[start-1].offset, (term, atom))
        if not op or op.kind == 'OR':
            result = term if result is None else Expr('OR', or_pos, (result, term))
            term = None
            if op:
                or_pos = op.offset
        start = i + 1
    return result


def conditions(masked):
    """Yield separate trees for subqueries and CASE arms, one statement at a time."""
    frames = []
    mode = clause = previous = None
    clause_pos = -1
    items = []
    for token in MASKED.finditer(masked):
        word, pos = token[0].upper(), token.start()
        if word == ';':
            if clause and (not frames or mode == 'CASE_STMT'):
                root = expression(items)
                if root:
                    yield Condition(clause, root, clause_pos)
            # Semicolons end SQL expressions, not enclosing procedural CASE arms.
            while frames and mode != 'CASE_STMT':
                mode, _, _, _, _ = frames.pop()
            if mode != 'CASE_STMT':
                frames.clear()
                mode = None
            clause = None
            items = []
        elif word == '(' or (word == 'CASE' and previous != 'END'):
            procedural = (word == 'CASE' and mode in (None, 'CASE_STMT')
                          and previous in ('BEGIN', ';', 'LOOP', 'THEN', 'ELSE'))
            frames.append((mode, clause, items, pos, clause_pos))
            mode = 'CASE_STMT' if procedural else 'CASE' if word == 'CASE' else 'GROUP'
            clause, items = None, []
        elif ((word == ')' and mode in ('GROUP', 'QUERY')) or
              (word == 'END' and (mode == 'CASE' or (mode == 'CASE_STMT' and
               (following := MASKED.search(masked, token.end())) is not None and
               following[0].upper() == 'CASE')))):
            root = expression(items) if clause or mode == 'GROUP' else None
            if root and clause:
                yield Condition(clause, root, clause_pos)
            kind = mode
            mode, clause, items, opening, clause_pos = frames.pop()
            if clause or mode == 'GROUP':
                items.append(Expr(kind, opening, (root,) if kind == 'GROUP' and root else ()))
        elif word in START or word in STOP or (word == ',' and clause):
            if clause:
                root = expression(items)
                if root:
                    yield Condition(clause, root, clause_pos)
            if word == 'SELECT' and mode == 'GROUP':
                mode = 'QUERY'
            clause = word if word in START and not (word == 'IF' and previous == 'END') else None
            if word == 'WHEN' and mode in ('CASE', 'CASE_STMT'):
                clause = word
            clause_pos = pos
            items = []
        elif clause or mode == 'GROUP':
            items.append(Expr(word, pos))
        previous = word
    if clause and not frames:
        root = expression(items)
        if root:
            yield Condition(clause, root, clause_pos)


def direct_null(node):
    while node.kind == 'GROUP' and node.children:
        node = node.children[0]
    return node.kind == 'NULL'


def issues(condition, dates=""):
    """Report one mixed-operator site per explicit group and direct NULL comparisons."""
    for code, offset in constraints.issues(condition.root, dates):
        yield code, offset, None
    groups = [condition.root]
    while groups:
        pending = [groups.pop()]
        first = None
        mixed = False
        while pending:
            node = pending.pop()
            if node.kind == 'GROUP':
                groups.extend(node.children)
            elif node.kind in LOGICAL:
                # In-order traversal reports the first change in operator.
                pending.extend((node.children[1], Expr('@' + node.kind, node.offset), node.children[0]))
            elif node.kind in ('@AND', '@OR'):
                if first and first != node.kind and not mixed:
                    yield 'OL001', node.offset, None
                    mixed = True
                first = node.kind
            elif node.kind == 'NOT':
                pending.extend(node.children)
            elif node.kind in COMPARE - {'IS', 'IN', 'BETWEEN'} and any(map(direct_null, node.children)):
                test = 'IS NULL' if node.kind == '=' else 'IS NOT NULL' if node.kind in ('<>', '!=') else None
                yield 'OL005', node.offset, test
