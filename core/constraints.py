"""Conservative checks on conjunctions and bounded groups of alternatives."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
import re

MESSAGES = {
    'OL022': 'Conflicting conditions. For a stable value and exact numeric or DATE comparisons, this branch cannot be TRUE. Check the bounds and NULL requirements.',
    'OL023': 'Repeated or redundant condition. A constraint in the same AND branch already implies another. Check the intended filter before simplifying.',
    'OL024': 'A scalar NOT IN list contains NULL. The predicate cannot be TRUE. Check whether NULL should be excluded from the list or handled separately.',
}
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)')
REVERSE = {'=': '=', '<>': '<>', '!=': '<>', '>': '<', '<': '>', '>=': '<=', '<=': '>='}


def unwrap(node):
    while node.kind == 'GROUP' and node.children:
        node = node.children[0]
    return node


def parts(node):
    node = unwrap(node)
    return node.children if node.kind == 'VALUE' and node.children else (node,)


def column(node):
    tokens = parts(node)
    if len(tokens) not in (1, 3) or (len(tokens) == 3 and tokens[1].kind != '.'):
        return None
    if any(t.children or not NAME.fullmatch(t.kind) for t in tokens[::2]):
        return None
    if tokens[-1].kind in ('NULL', 'NEXTVAL', 'CURRVAL', 'SYSDATE', 'SYSTIMESTAMP', 'CASE', 'QUERY', 'GROUP'):
        return None
    return ''.join(t.kind for t in tokens)


def numeric_tokens(tokens):
    if len(tokens) > 4 or any(t.children or len(t.kind) > 38 for t in tokens):
        return None
    value = ''.join(t.kind for t in tokens)
    if len(value) <= 38 and NUMBER.fullmatch(value):
        return Decimal(value)
    return None


def date_text(tokens, dates):
    """Read only exact quoted date and format spans preserved by Source."""

    def quoted(token):
        if token.kind == '?' * 12:
            return dates[token.offset:token.offset + 12]
        return ''

    if tokens[0].kind == 'DATE':
        return quoted(tokens[1])
    group = tokens[1]
    if group.kind != 'GROUP' or len(group.children) != 1:
        return ''
    body = group.children[0]
    if body.kind != 'VALUE' or len(body.children) != 3:
        return ''
    value, comma, mask = body.children
    if comma.kind != ',':
        return ''
    text = quoted(value)
    fmt = quoted(mask).upper()
    if fmt == "'YYYY-MM-DD'":
        return text
    match = re.fullmatch(r"'([0-9]{2})([./-])([0-9]{2})\2([0-9]{4})'", text)
    if match:
        day, sep, month, year = match.groups()
        if fmt in (f"'DD{sep}MM{sep}YYYY'", f"'DD{sep}MM{sep}RRRR'"):
            return f"'{year}-{month}-{day}'"
    return ''


def literal(node, dates):
    tokens = parts(node)
    if len(tokens) == 2 and tokens[0].kind in ('DATE', 'TO_DATE'):
        text = date_text(tokens, dates)
        if re.fullmatch(r"'[0-9]{4}-[0-9]{2}-[0-9]{2}'", text):
            try:
                # Ordinals preserve endpoint order. Never round a column to a day.
                return 'date', Decimal(date.fromisoformat(text[1:-1]).toordinal())
            except ValueError:
                pass
        return 'date', None
    return 'number', numeric_tokens(tokens)


def numeric_list(node):
    """Reject the entire list if any member is opaque. Bound work per predicate."""
    if node.kind != 'GROUP' or len(node.children) != 1:
        return None
    body = node.children[0]
    seq = body.children if body.kind == 'VALUE' else (body,)
    values = set()
    start = 0
    for end in range(len(seq) + 1):
        if end < len(seq) and seq[end].kind != ',':
            continue
        value = numeric_tokens(seq[start:end])
        if value is None:
            return None
        values.add(value)
        if len(values) > 64:
            return None
        start = end + 1
    return values


def null_member(node):
    """Only direct scalar members count. A NULL inside a function is opaque."""
    if node.kind != 'GROUP' or not node.children:
        return None
    body = node.children[0]
    seq = body.children if body.kind == 'VALUE' else (body,)
    for i, item in enumerate(seq):
        if (unwrap(item).kind == 'NULL' and (not i or seq[i-1].kind == ',')
                and (i+1 == len(seq) or seq[i+1].kind == ',')):
            return unwrap(item).offset
    return None


@dataclass
class Limits:
    domain: str = ''
    null: bool = False
    present: bool = False
    low: tuple = ()
    high: tuple = ()
    excluded: set = field(default_factory=set)
    candidates: set = field(default_factory=set)
    failed: bool = False
    reported: bool = False
    simple_low: bool = False
    simple_high: bool = False

    def add(self, op, value, paired):
        if self.failed:
            return None
        redundant = False
        if op == 'IN':
            self.present = True
            if self.candidates:
                self.candidates.intersection_update(value)
            else:
                self.candidates = value
        elif op == 'IS':
            redundant = self.null
            self.null = True
        elif op == 'IS NOT':
            redundant = self.present
            self.present = True
        else:
            self.present = True
            if op == '<>':
                redundant = value in self.excluded
                self.excluded.add(value)
            if op in ('=', '>', '>='):
                bound = (value, op == '>')
                redundant = self.simple_low or (self.low >= bound and op != '=')
                self.low = max(self.low, bound)
                self.simple_low |= not paired
            if op in ('=', '<', '<='):
                bound = (value.copy_negate(), op == '<')
                redundant |= self.simple_high or (self.high >= bound and op != '=')
                self.high = max(self.high, bound)
                self.simple_high |= not paired
        self.failed = self.null and self.present
        if self.low and self.high:
            lo, left_open = self.low
            neg_hi, right_open = self.high
            hi = neg_hi.copy_negate()
            if lo > hi or (lo == hi and (left_open or right_open or lo in self.excluded)):
                self.failed = True
        if op == 'IN' or self.candidates:
            self.candidates = {
                x for x in self.candidates if x not in self.excluded
                and (x, False) >= self.low and (x.copy_negate(), False) >= self.high
            }
            if not self.candidates:
                self.failed = True
        if self.failed:
            return 'OL022'
        return 'OL023' if redundant else None


def check(node, states, dates):
    op = node.kind
    if op == 'NOT' and node.children:
        member = unwrap(node.children[0])
        if member.kind != 'IN' or len(member.children) != 2:
            return
        left, right = member.children
        if column(left):
            offset = null_member(right)
            if offset is not None:
                yield 'OL024', offset
        return
    if not node.children or (op not in REVERSE and op not in ('IS', 'IS NOT', 'BETWEEN', 'IN')):
        return
    left, right = node.children[:2]
    name = column(left)
    domain = ''
    if op == 'IN':
        domain = 'number'
        values = numeric_list(right)
        if values is None:
            return
        tests = [(op, values)]
    elif op in ('IS', 'IS NOT'):
        if unwrap(right).kind != 'NULL':
            return
        tests = [(op, None)]
    elif op == 'BETWEEN':
        domain, low = literal(right, dates)
        other, high = literal(node.children[2], dates)
        if domain != other:
            return
        tests = [('>=', low), ('<=', high)]
        if any(value is None for _, value in tests):
            return
    else:
        if not name:
            name, left, right = column(right), right, left
            op = REVERSE[op]
        domain, value = literal(right, dates)
        if value is None:
            return
        tests = [('<>' if op == '!=' else op, value)]
    if not name:
        return
    if name not in states:
        states[name] = Limits()
    # A tighter endpoint alone does not make an entire BETWEEN redundant.
    state = states[name]
    if domain and state.domain and state.domain != domain:
        return
    state.domain = domain or state.domain
    implied = False
    if op == 'BETWEEN':
        implied = (state.low and state.high and state.low[0] >= tests[0][1]
                   and state.high[0].copy_negate() <= tests[1][1])
    codes = [state.add(operator, value, op == 'BETWEEN') for operator, value in tests]
    if 'OL022' in codes:
        yield 'OL022', node.offset
    elif not state.reported and (implied or (op != 'BETWEEN' and 'OL023' in codes)):
        state.reported = True
        yield 'OL023', node.offset


def grouped_conflicts(groups, dates):
    """Prove every alternative impossible. An unfinished proof stays quiet."""
    remaining = 2048
    for root, direct in groups:
        if any(state.failed for state in direct.values()):
            continue
        paths = [([root], [])]
        alternatives = 1
        while paths:
            todo, atoms = paths.pop()
            while todo:
                remaining -= 1
                if remaining < 0:
                    return
                node = unwrap(todo.pop())
                if node.kind == 'AND':
                    todo.extend(reversed(node.children))
                elif node.kind == 'OR':
                    alternatives += 1
                    if alternatives > 64:
                        break
                    left, right = node.children
                    paths.append((todo + [right], atoms.copy()))
                    todo.append(left)
                else:
                    atoms.append(node)
            else:
                # Replay shared predicates into fresh limits for each path.
                remaining -= len(atoms)
                if remaining < 0:
                    return
                states = {}
                if any(code == 'OL022' for atom in atoms
                       for code, _ in check(atom, states, dates)):
                    continue
            break
        else:
            yield 'OL022', root.offset


def issues(root, dates=''):
    """Keep local checks independent of the additional grouped proof budget."""
    root = unwrap(root)
    if root.kind not in ('AND', 'OR', 'NOT', 'BETWEEN'):
        return
    groups = {}
    pending = [(root, {}, None)]
    while pending:
        node, states, conjunction = pending.pop()
        node = unwrap(node)
        if node.kind == 'AND':
            if conjunction is None:
                conjunction = node
            for child in reversed(node.children):
                pending.append((child, states, conjunction))
        elif node.kind == 'OR':
            if conjunction is not None:
                groups[conjunction.offset] = (conjunction, states)
            for child in reversed(node.children):
                pending.append((child, {}, None))
        else:
            yield from check(node, states, dates)
    yield from grouped_conflicts(groups.values(), dates)
