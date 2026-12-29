"""Partial SELECT AST. Keep expression groups opaque and source offsets intact."""
from dataclasses import dataclass, field
import re
from typing import NamedTuple, Optional

if __package__:
    from .oracle_lexer import MASKED
else:
    from oracle_lexer import MASKED

NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
SET_OP = {'UNION', 'MINUS', 'INTERSECT'}


class ColumnRef(NamedTuple):
    offset: int
    qualifier: Optional[str]
    name: str
    label: str


class Select(NamedTuple):
    start: int
    from_index: int
    columns: tuple
    width: int
    implicit_join: bool


@dataclass
class Group:
    parent: Optional[int]
    scope_parent: Optional[int]
    tokens: list = field(default_factory=list)
    select: Optional[Select] = None
    operator: Optional[str] = None
    compound: bool = False


@dataclass
class QueryTree:
    groups: list
    openings: dict
    postorder: list


def projections(block, start, stop):
    item = []
    for i in range(start, stop + 1):
        word, pos = block[i]
        if i == start and word in ('ALL', 'DISTINCT', 'UNIQUE'):
            continue
        if i != stop and word != ',':
            if not item:
                offset = pos
            item.append(word)
            continue
        label = item[-1] if item else None
        if len(item) >= 2 and item[-2] == 'AS':
            item = item[:-2]
        if len(item) in (2, 4) and NAME.fullmatch(item[-1]):
            item.pop()
        if len(item) == 1 and NAME.fullmatch(item[0]) and item[0] not in ('NULL', 'SYSDATE', 'USER'):
            yield ColumnRef(offset, None, item[0], label)
        elif len(item) == 3 and item[1] == '.' and all(NAME.fullmatch(x) for x in item[::2]):
            yield ColumnRef(offset, item[0], item[2], label)
        item = []


def parse_select(block):
    words = [word for word, _ in block]
    if 'SELECT' not in words or 'FROM' not in words:
        return None
    start, end = words.index('SELECT'), words.index('FROM')
    if end <= start:
        return None
    return Select(start, end, tuple(projections(block, start + 1, end)),
                  words[start:end].count(',') + 1, 'NATURAL' in words or 'USING' in words)


def parse_statement(masked):
    """Parse one masked statement iteratively. Indices avoid recursive traversal."""
    groups = [Group(None, None)]
    stack = [0]
    openings, closed = {}, []
    for token in MASKED.finditer(masked):
        word, pos = token[0].upper(), token.start()
        index = stack[-1]
        node = groups[index]
        if word == '(':
            # Scalar expressions inherit scope. CTE bodies and ordinary inline views do not.
            outer = index if node.tokens and node.tokens[-1][0] not in ('AS', 'FROM', 'JOIN') else None
            node.tokens.append(('()', pos))
            openings[pos] = len(groups)
            stack.append(len(groups))
            groups.append(Group(index, outer))
        elif word == ')':
            if len(stack) == 1:
                return None
            closed.append(stack.pop())
        elif word in SET_OP:
            node.compound = True
            closed.append(index)
            stack[-1] = len(groups)
            groups.append(Group(node.parent, node.scope_parent, operator=word, compound=True))
        else:
            node.tokens.append((word, pos))
    if len(stack) != 1:
        return None
    closed.append(stack[0])
    for node in groups:
        node.select = parse_select(node.tokens)
    return QueryTree(groups, openings, closed)
