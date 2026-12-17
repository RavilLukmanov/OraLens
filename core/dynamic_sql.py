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


class Site(NamedTuple):
    kind: str
    offset: int
    value: Optional[Value]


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


def expression(tokens, source):
    if len(tokens) == 1 and tokens[0][0].startswith('?'):
        _, pos, end = tokens[0]
        return literal(source.text[pos:end], pos)


def sites(source):
    """Only inspect SQL operands of dynamic statements ending in semicolons."""
    if not re.search(r'\b(?:EXECUTE|OPEN)\b', source.masked, re.I):
        return
    tokens = []
    for m in MASKED.finditer(source.masked):
        word = m[0].upper()
        if word != ';':
            tokens.append((word, m.start(), m.end()))
            continue
        stmt, tokens = tokens, []
        for i, (op, pos, _) in enumerate(stmt):
            if op == 'EXECUTE' and i+1 < len(stmt) and stmt[i+1][0] == 'IMMEDIATE':
                start, kind = i+2, 'EXECUTE IMMEDIATE'
            elif (op == 'OPEN' and i+2 < len(stmt) and NAME.fullmatch(stmt[i+1][0])
                  and stmt[i+2][0] == 'FOR'):
                start, kind = i+3, 'OPEN FOR'
                if start < len(stmt) and stmt[start][0] in ('SELECT', 'WITH', '('):
                    break
            else:
                continue
            end = next((j for j in range(start, len(stmt))
                        if stmt[j][0] in ('INTO', 'BULK', 'USING', 'RETURNING')), len(stmt))
            yield Site(kind, pos, expression(stmt[start:end], source))
            break
