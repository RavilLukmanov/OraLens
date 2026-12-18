"""Local editor actions on masked, unquoted PL/SQL identifiers."""
import re

TOKEN = re.compile(r':[\w$#]+|[\w$#]+|:=|=>|\?+|\S')
IDENT = re.compile(r'[A-Z][A-Z0-9_$#]*')
TYPES = {'NUMBER','VARCHAR2','DATE','PLS_INTEGER','INTEGER','BOOLEAN','TIMESTAMP','CHAR','CLOB'}


def identifier(source, offset, replacement=None):
    if type(offset) is not int or not 0 <= offset <= len(source.text):
        raise ValueError('Place the caret on an identifier.')
    tokens = list(TOKEN.finditer(source.masked))
    words = [m[0].upper() for m in tokens]
    index = next((i for i, t in enumerate(tokens) if t.start() <= offset <= t.end()
                  and IDENT.fullmatch(words[i])), None)
    if index is None:
        raise ValueError('Select an unquoted identifier outside strings and comments.')
    name = words[index]
    matches = [i for i, w in enumerate(words) if w == name]
    definitions = []
    locals_found = []
    for i in matches:
        prev = words[i-1] if i else ''
        after = words[i+1:i+3]
        kind = None
        if prev in ('FUNCTION','PROCEDURE'):
            kind = prev
        elif prev in ('WITH', ',') and after == ['AS','(']:
            kind = 'CTE'
        elif after and after[0] in TYPES and prev in ('DECLARE','AS','IS',';','(',','):
            kind = 'Variable'
            locals_found.append(i)
        if kind:
            line, column = source.location(tokens[i].start())
            definitions.append(dict(kind=kind, line=line, column=column))
    rows = [dict(start=tokens[i].start(), end=tokens[i].end(),
                 line=source.location(tokens[i].start())[0]) for i in matches[:2000]]
    result = dict(name=name, rows=rows, total=len(matches), definitions=definitions[:100])
    if replacement is None:
        return result
    if not isinstance(replacement,str) or not re.fullmatch(r'[vV]_[A-Za-z][A-Za-z0-9_]{0,27}', replacement):
        raise ValueError('Use a v_ name with up to 30 ASCII characters.')
    if replacement.upper() in words:
        raise ValueError('That name already occurs in this document.')
    # Deliberately narrow grammar. SQL, routines, nested blocks and
    # named arguments require a more complete name resolver.
    if (len(matches)>2000 or len(locals_found)!=1 or words[:1]!=['DECLARE']
            or words.count('BEGIN')!=1 or words.count('END')!=1
            or words[words.index('END'):] not in (['END',';'],['END',';','/'])
            or '"' in source.text or locals_found[0]!=matches[0]):
        raise ValueError('Rename requires a single flat DECLARE block with one local definition.')
    begin = words.index('BEGIN')
    if locals_found[0]>=begin:
        raise ValueError('Choose a local variable declaration.')
    known = set()
    for lo, hi in [(1,begin),(begin+1,words.index('END'))]:
        start = lo
        for i in range(lo,hi):
            if words[i]!=';':
                continue
            stmt = words[start:i]
            start = i+1
            if lo==1:
                if len(stmt)<2 or stmt[1] not in TYPES or stmt[0] in known or not IDENT.fullmatch(stmt[0]):
                    raise ValueError('Only simple scalar declarations are supported.')
                known.add(stmt[0])
                stmt = stmt[2:]
                if stmt[:1]==['('] and ')' in stmt:
                    end = stmt.index(')')
                    if all(w.isdecimal() or w==',' for w in stmt[1:end]):
                        stmt=stmt[end+1:]
                if not stmt:
                    continue
            else:
                if stmt==['NULL']:
                    continue
                if not stmt or stmt[0] not in known:
                    raise ValueError('Only local assignments are supported.')
                stmt=stmt[1:]
            if not stmt or stmt[0]!=':=' or any(
                    w not in known | {'NULL','TRUE','FALSE','+','-','*','/','(',')','|'}
                    and not w.isdecimal() and not w.startswith('?') for w in stmt[1:]):
                raise ValueError('Only simple assignments without SQL or calls are supported.')
        if start!=hi:
            raise ValueError('Incomplete block.')
    if name not in known or name in TYPES | {'NULL','TRUE','FALSE'}:
        raise ValueError('Choose a local variable.')
    result['replacement']=replacement
    return result
