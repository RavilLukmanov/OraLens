"""Lexical checks for completed PL/SQL blocks, without executing code."""
import re
if __package__:
    from . import oracle_lexer
else:
    import oracle_lexer
from dataclasses import dataclass, field

MESSAGES = {
    'OL034': 'Review SELECT INTO cardinality. Confirm that NO_DATA_FOUND and TOO_MANY_ROWS are handled or intentionally propagated to the caller.',
    'OL033': 'Local cursor opened without a later visible CLOSE. Check its lifetime and any reopen within the same scope.',
    'OL032': 'WHEN OTHERS replaces the error with a fixed status. Check how callers can identify the original error before changing the error contract.',
    'OL014': 'Local variable has no visible references. Check the declaration and any initializer before removing it.',
    'OL015': 'WHEN OTHERS silently exits. Check whether the original failure should be recorded or propagated.',
    'OL016': 'COMMIT inside a loop. Review transaction boundaries, restart behavior and commit frequency.',
    'OL017': 'SQL statement inside a loop. Check the iteration count and whether a set-based or bulk operation preserves the required behavior.',
    'OL018': 'Literal zero divisor. Check the expression and define how a zero denominator should be handled.',
    'OL019': 'Input parameter has no visible references. Verify the routine contract and callers before changing its signature.',
    'OL020': 'Grouped or combined SELECT INTO may return multiple rows. Check for TOO_MANY_ROWS and verify the intended cardinality.',
    'OL021': 'EXECUTE IMMEDIATE builds SQL by concatenation. Prefer binds for values and validate any dynamic identifiers.',
}
NAME = re.compile(r'[A-Z][A-Z0-9_$#]*')
SCALARS = set('NUMBER INTEGER PLS_INTEGER BINARY_INTEGER VARCHAR2 NVARCHAR2 CHAR NCHAR '
              'BOOLEAN DATE TIMESTAMP CLOB BLOB RAW FLOAT BINARY_FLOAT BINARY_DOUBLE'.split())


@dataclass
class Block:
    phase: str
    loops: int = 0
    cases: int = 0
    in_sql: bool = False
    parameters: dict = field(default_factory=dict)
    declarations: dict = field(default_factory=dict)
    references: set = field(default_factory=set)
    pending: list = field(default_factory=list)
    first: bool = True
    inherited: int = 0
    lookups: list = field(default_factory=list)
    handled: set = field(default_factory=set)
    cursors: set = field(default_factory=set)
    opened: dict = field(default_factory=dict)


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


def routine_block(tokens, words, index, body):
    """Record all formal names for shadowing, but only check input positions."""
    block = Block('declare')
    depth = 0
    for i in range(index + 1, body):
        word = words[i]
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
            if depth == 0:
                break
        elif depth == 1 and words[i-1] in ('(', ',') and NAME.fullmatch(word):
            output = words[i+1] == 'OUT' or words[i+1:i+3] == ['IN', 'OUT']
            block.parameters[word] = None if output else tokens[i][1]
        elif depth and word in block.parameters:
            block.references.add(word)
    return block


SQL_START = {'SELECT', 'INSERT', 'UPDATE', 'DELETE', 'MERGE'}
BOUNDARY = {'BEGIN', ';', 'LOOP', 'THEN', 'ELSE'}


def statement_hint(words, start):
    """Inspect one statement without consuming references from the block scanner."""
    dynamic = words[start] == 'EXECUTE'
    depth = 0
    into = grouped = False
    for i in range(start + 1, len(words) - 1):
        word = words[i]
        if word == ';':
            if not depth and grouped:
                return 'OL020'
            return None
        if word == '(':
            depth += 1
        elif word == ')':
            depth -= 1
            if depth < 0:
                return None
        elif dynamic:
            if not depth and word in ('INTO', 'BULK', 'USING', 'RETURNING', 'RETURN'):
                return None
            if word == '||':
                return 'OL021'
        elif not depth:
            if word == 'INTO':
                if words[i-1] == 'COLLECT':
                    return None
                into = True
            elif into and (word == 'UNION' or (word == 'GROUP' and words[i+1] == 'BY')):
                grouped = True
            elif word in ('FETCH', 'ROWNUM'):
                return None


CARDINALITY = frozenset(('NO_DATA_FOUND', 'TOO_MANY_ROWS'))


def simple_lookup(words, start):
    i = start + 1
    if not NAME.fullmatch(words[i]):
        return False
    if words[i+1] == '.' and NAME.fullmatch(words[i+2]):
        i += 2
    if words[i+1] != 'INTO' or not NAME.fullmatch(words[i+2]) or words[i+3] != 'FROM':
        return False
    table = i + 4
    if not NAME.fullmatch(words[table]):
        return False
    for j in range(table, len(words)):
        if words[j] == ';':
            return True
        if words[j] in ('DUAL', 'GROUP', 'HAVING', 'FETCH', 'ROWNUM', 'SELECT',
                        'UNION', 'MINUS', 'INTERSECT', 'OFFSET'):
            return False
    return False


def record_handler(block, words, i, pos):
    j = i + 1
    while NAME.fullmatch(words[j]):
        if words[j+1] not in ('OR', 'THEN'):
            return
        if words[j] == 'OTHERS':
            block.handled.update(CARDINALITY)
            if words[j+1] == 'THEN':
                start = j + 2
                rollback = words[start:start+2] == ['ROLLBACK', ';']
                if rollback:
                    start += 2
                if ((rollback and words[start] == 'END') or
                        (words[start] in ('NULL', 'RETURN') and words[start+1:start+3] == [';', 'END'])):
                    block.pending.append(('OL015', pos))
                elif fixed_status(words, start):
                    block.pending.append(('OL032', pos))
        elif words[j] in CARDINALITY:
            block.handled.add(words[j])
        if words[j+1] == 'THEN':
            break
        j += 2


def fixed_status(words, start):
    if words[start] == 'RETURN':
        start += 1
    elif NAME.fullmatch(words[start]) and words[start+1] == ':=':
        start += 2
    else:
        return False
    if words[start] in ('+', '-'):
        start += 1
    value = words[start]
    return (value in ('TRUE', 'FALSE', 'NULL') or value.isdecimal()) and words[start+1:start+3] == [';', 'END']


def loop_query(words, i):
    """Locate a query started by a statement inside an existing loop."""
    if words[i] in SQL_START or words[i] == 'WITH':
        return i
    if words[i] == 'FOR' and NAME.fullmatch(words[i+1]) and words[i+2:i+4] == ['IN', '(']:
        if words[i+4] in ('SELECT', 'WITH'):
            return i + 4
    if words[i] == 'OPEN' and NAME.fullmatch(words[i+1]) and words[i+2] == 'FOR':
        if words[i+3] in ('SELECT', 'WITH'):
            return i + 3


def review_unit(text, base, original):
    tokens = [(m[0].upper(), base + m.start()) for m in oracle_lexer.MASKED.finditer(text)]
    words = [w for w, _ in tokens] + [''] * 6
    scanned = False
    stack = []
    i = 0
    while i < len(tokens):
        word, pos = tokens[i]
        nxt = words[i+1]
        parent = stack[-1] if stack else None
        if word == ';':
            scanned = False
        hint = None
        if (not scanned and parent and parent.phase != 'declare' and not parent.in_sql
                and words[i-1] in BOUNDARY
                and (word == 'SELECT' or (word == 'EXECUTE' and nxt == 'IMMEDIATE'))):
            scanned = True
            hint = statement_hint(words, i)
            if word == 'SELECT' and not hint and parent.phase == 'body' and simple_lookup(words, i):
                parent.lookups.append((pos, CARDINALITY))
        if parent and word.startswith('?') and original[pos] == '"':
            # A quoted uppercase identifier can refer to an unquoted local.
            parent.references.add(original[pos+1:pos+len(word)-1])
        if word in ('FUNCTION', 'PROCEDURE') and (not parent or parent.phase == 'declare'):
            body = routine_body(words, i)
            if body is not None:
                stack.append(routine_block(tokens, words, i, body))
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
            elif parent.first and word == 'CURSOR' and NAME.fullmatch(nxt) and words[i+2] in ('IS', '('):
                parent.cursors.add(nxt)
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
                for offset, required in parent.lookups:
                    missing = required - parent.handled
                    if missing:
                        if stack and stack[-1].phase == 'body':
                            stack[-1].lookups.append((offset, missing))
                        else:
                            parent.pending.append(('OL034', offset))
                parent.pending.extend(('OL033', offset) for offset in parent.opened.values())
                for name, start in parent.parameters.items():
                    if start is not None and name not in parent.references:
                        parent.pending.append(('OL019', start))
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
        elif (word in ('OPEN', 'CLOSE') and words[i-1] in BOUNDARY
              and NAME.fullmatch(nxt) and words[i+2] in (';', '(')):
            for scope in reversed(stack):
                if nxt in scope.cursors:
                    if word == 'OPEN':
                        scope.opened.setdefault(nxt, pos)
                    else:
                        scope.opened.pop(nxt, None)
                    break
                if scope.phase == 'declare' or nxt in scope.declarations or nxt in scope.parameters:
                    break
        elif word == 'CASE':
            parent.cases += 1
        elif word == 'LOOP':
            parent.loops += 1
        elif word == 'EXCEPTION':
            parent.phase = 'exception'
        elif parent.phase == 'exception' and not parent.cases and word == 'WHEN':
            record_handler(parent, words, i, pos)
        elif word == ';':
            parent.in_sql = False
        elif (parent.loops and not parent.in_sql and words[i-1] in BOUNDARY
              and (query := loop_query(words, i)) is not None):
            # MERGE branches can contain THEN UPDATE and THEN INSERT.
            # A cursor header has no semicolon before the nested loop body.
            parent.in_sql = word != 'FOR'
            parent.pending.append(('OL017', tokens[query][1]))
        elif word == 'COMMIT' and parent.loops and nxt in (';', 'WORK', 'WRITE', 'COMMENT', 'FORCE'):
            parent.pending.append(('OL016', pos))
        elif NAME.fullmatch(word):
            parent.references.add(word)
        if hint:
            parent.pending.append((hint, pos))
        i += 1


ZERO = r'(?:[+-]\s*)?0+(?:\.0+)?'
DIVISION = re.compile(rf'/\s*(?:\(\s*{ZERO}\s*\)|{ZERO})(?![\w$.#]|\s*\*\*)')
SEPARATOR = re.compile(r'^[ \t]*/[ \t]*\r?$', re.M)


def hints(source):
    procedural = 'BEGIN' in source.masked.upper()
    if not procedural and '/' not in source.masked:
        return
    start = 0
    for sep in SEPARATOR.finditer(source.masked):
        yield from unit_hints(source, start, sep.start(), procedural)
        start = sep.end()
    yield from unit_hints(source, start, len(source.masked), procedural)


def unit_hints(source, start, end, procedural):
    for match in DIVISION.finditer(source.masked, start, end):
        yield 'OL018', match.start()
    if procedural:
        yield from review_unit(source.masked[start:end], start, source.text)


_RERAISE = re.compile(
    r'WHEN\s+OTHERS\s+THEN\s+NULL\s*;\s*END\s*;\s*(?:END\s+IF\s*;\s*)?RAISE\s*;', re.I)
_USING = re.compile(r'(?<![\w$#.:])USING(?![\w$#])', re.I)


def review_message(code, masked, position):
    """Describe nearby syntax without assuming intent or control flow."""
    if code == 'OL015' and _RERAISE.match(masked, position):
        return ('WHEN OTHERS ignores an inner error. A RAISE follows the block. '
                'Check whether suppressing the inner failure is intentional.')
    if code == 'OL021':
        end = masked.find(';', position)
        if end >= 0 and _USING.search(masked, position, end):
            return ('EXECUTE IMMEDIATE combines concatenation with USING. '
                    'Binds cover only placeholders. Check the source of each concatenated fragment.')
    if code == 'OL017' and masked[position:position+6].upper() == 'INSERT':
        return ('INSERT inside a loop. Check the row count and whether INSERT SELECT or FORALL '
                'would preserve per-row processing and error handling.')
    return MESSAGES[code]
