"""Lexical checks for completed PL/SQL blocks, without executing code."""
import re
from dataclasses import dataclass, field

MESSAGES = {
    'OL014': 'Local variable has no visible references. Check the declaration and any initializer before removing it.',
    'OL015': 'WHEN OTHERS contains only NULL. Check whether failures should be recorded or propagated.',
    'OL016': 'COMMIT inside a loop. Review transaction boundaries, restart behavior and commit frequency.',
}
TOKEN = re.compile(r':[\w$#]+|[\w$#]+|:=|\?+|\S')
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
SCALARS = set('NUMBER INTEGER PLS_INTEGER BINARY_INTEGER VARCHAR2 NVARCHAR2 CHAR NCHAR '
              'BOOLEAN DATE TIMESTAMP CLOB BLOB RAW FLOAT BINARY_FLOAT BINARY_DOUBLE'.split())


@dataclass
class Block:
    phase: str
    loops: int = 0
    cases: int = 0
    parameters: set = field(default_factory=set)
    declarations: dict = field(default_factory=dict)
    references: set = field(default_factory=set)
    pending: list = field(default_factory=list)
    first: bool = True
    inherited: int = 0


def routine_body(words, index):
    """Stop at a forward declaration or call specification."""
    for i in range(index + 1, len(words)):
        if words[i] in (';', 'BEGIN', 'FUNCTION', 'PROCEDURE'):
            return None
        if words[i] in ('IS', 'AS'):
            if words[i+1] not in ('LANGUAGE', 'EXTERNAL'):
                return i + 1
            return None
    return None


def parameters(header):
    depth = 0
    for i, word in enumerate(header):
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
        elif depth == 1 and header[i-1] in ('(', ',') and NAME.fullmatch(word):
            yield word


def review_unit(text, base, original):
    tokens = [(m[0].upper(), base + m.start()) for m in TOKEN.finditer(text)]
    words = [w for w, _ in tokens] + [''] * 6
    stack = []
    i = 0
    while i < len(tokens):
        word, pos = tokens[i]
        nxt = words[i+1]
        parent = stack[-1] if stack else None
        if parent and word.startswith('?') and original[pos] == '"':
            # A quoted uppercase identifier can refer to an unquoted local.
            parent.references.add(original[pos+1:pos+len(word)-1])
        if word in ('FUNCTION', 'PROCEDURE') and (not parent or parent.phase == 'declare'):
            body = routine_body(words, i)
            if body is not None:
                stack.append(Block('declare', parameters=set(parameters(words[i:body]))))
                i = body
                continue
        if word == 'DECLARE' or (word == 'BEGIN' and (not parent or parent.phase != 'declare')):
            depth = parent.loops if parent else 0
            stack.append(Block('declare' if word == 'DECLARE' else 'body', depth, inherited=depth))
        elif not parent:
            pass
        elif parent.phase == 'declare':
            if word == 'BEGIN':
                parent.phase = 'body'
            elif parent.first and NAME.fullmatch(word) and nxt in SCALARS:
                parent.declarations[word] = pos
            elif NAME.fullmatch(word):
                parent.references.add(word)
            parent.first = word == ';'
        elif word == 'END':
            if nxt == 'LOOP':
                if parent.loops <= parent.inherited:
                    return
                parent.loops -= 1
                i += 1
            elif nxt == 'IF':
                i += 1
            elif parent.cases:
                parent.cases -= 1
                if nxt == 'CASE':
                    i += 1
            else:
                end = i + 1 if nxt == ';' else i + 2
                if words[end] != ';' or parent.loops != parent.inherited:
                    return
                stack.pop()
                for name, start in parent.declarations.items():
                    if name not in parent.references:
                        parent.pending.append(('OL014', start))
                if stack:
                    outer = stack[-1]
                    outer.references.update(parent.references.difference(parent.declarations, parent.parameters))
                    outer.pending.extend(parent.pending)
                    outer.first = True
                else:
                    yield from parent.pending
                i = end
        elif word == 'CASE':
            parent.cases += 1
        elif word == 'LOOP':
            parent.loops += 1
        elif word == 'EXCEPTION':
            parent.phase = 'exception'
        elif (parent.phase == 'exception' and word == 'WHEN'
              and words[i+1:i+6] == ['OTHERS', 'THEN', 'NULL', ';', 'END']):
            parent.pending.append(('OL015', pos))
        elif word == 'COMMIT' and parent.loops and nxt in (';', 'WORK', 'WRITE', 'COMMENT', 'FORCE'):
            parent.pending.append(('OL016', pos))
        elif NAME.fullmatch(word):
            parent.references.add(word)
        i += 1


def hints(source):
    if 'BEGIN' not in source.masked.upper():
        return
    start = 0
    for separator in re.finditer(r'^[ \t]*/[ \t]*\r?$', source.masked, re.M):
        yield from review_unit(source.masked[start:separator.start()], start, source.text)
        start = separator.end()
    yield from review_unit(source.masked[start:], start, source.text)
