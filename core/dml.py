"""Review standalone DML without executing it or exposing SQL in messages."""
import re

if __package__:
    from .oracle_lexer import MASKED
else:
    from oracle_lexer import MASKED

MESSAGES = {
    'OL026': 'Unrestricted data change. Every target row may be affected. Verify the intended scope before running this statement.',
}
STATEMENT = re.compile(r'[^;]+')
SCRIPT_BREAK = re.compile(r'(?m)^[ \t]*/[ \t]*\r?$')
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')


def top_level(sql):
    depth = 0
    tokens = []
    for token in MASKED.finditer(sql):
        word = token[0].upper()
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
    """Recognize ordinary unquoted targets with optional schema and alias."""
    i = 1
    if words[0] == 'DELETE' and words[1:2] == ['FROM']:
        i += 1
    if i >= len(words) or not NAME.fullmatch(words[i]) or words[i] in ('FROM', 'WHERE', 'SET'):
        return False
    i += 1
    if words[i:i+1] == ['.']:
        if i+1 >= len(words) or not NAME.fullmatch(words[i+1]):
            return False
        i += 2
    if i < len(words) and NAME.fullmatch(words[i]) and words[i] != 'SET':
        i += 1
    if words[0] == 'DELETE':
        return i == len(words)
    return (words[i:i+1] == ['SET'] and '=' in words[i+2:-1])


def hints(source):
    masked = source.masked
    if not re.search(r'\b(?:UPDATE|DELETE)\b', masked, re.I):
        return
    # A slash on its own line ends a procedural unit in a SQL script.
    start = 0
    for end in [m.start() for m in SCRIPT_BREAK.finditer(masked)] + [len(masked)]:
        for stmt in STATEMENT.finditer(masked, start, end):
            first = MASKED.search(stmt[0])
            if not first:
                continue
            verb = first[0].upper()
            if verb in ('BEGIN', 'DECLARE', 'PROCEDURE', 'FUNCTION', 'PACKAGE', 'TRIGGER') or (
                    verb == 'CREATE' and re.search(r'\b(PROCEDURE|FUNCTION|PACKAGE|TRIGGER|TYPE)\b', stmt[0], re.I)):
                break
            if verb not in ('UPDATE', 'DELETE'):
                continue
            tokens = top_level(stmt[0])
            if not tokens:
                continue
            words = [word for word, _ in tokens]
            stop = next((i for i, w in enumerate(words)
                         if w in ('RETURNING', 'RETURN') or words[i:i+2] == ['LOG', 'ERRORS']), len(words))
            if 'WHERE' not in words[:stop] and target(words[:stop]):
                yield 'OL026', stmt.start() + tokens[0][1]
        start = end + 1
