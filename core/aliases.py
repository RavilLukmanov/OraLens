"""Catalog-backed sources for direct SELECT items in simple query blocks."""
import re
if __package__:
    from .oralens import IDENT, catalog_references
else:
    from oralens import IDENT, catalog_references

SPECIAL = set("""
    ROWNUM ROWID LEVEL CURRVAL NEXTVAL SYSDATE SYSTIMESTAMP USER UID
    CURRENT_DATE CURRENT_TIMESTAMP LOCALTIMESTAMP SESSIONTIMEZONE DBTIMEZONE
    CONNECT_BY_ISLEAF CONNECT_BY_ISCYCLE ORA_ROWSCN VERSIONS_STARTSCN
    VERSIONS_ENDSCN VERSIONS_STARTTIME VERSIONS_ENDTIME VERSIONS_XID
    VERSIONS_OPERATION XMLDATA OBJECT_ID OBJECT_VALUE COLUMN_VALUE
""".split())

TOKEN = re.compile(r':[\w$#]+|[\w$#]+|\S')
TABLE = re.compile(rf'\b(?:FROM|JOIN)\s+(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})(?![\w$#])', re.I | re.ASCII)
NAME = re.compile(IDENT, re.ASCII)
END = set('WHERE GROUP HAVING ORDER FETCH OFFSET CONNECT START FOR'.split())
JOIN = set('JOIN INNER OUTER LEFT RIGHT FULL CROSS NATURAL'.split())
SET_OP = {'UNION', 'MINUS', 'INTERSECT'}


def blocks(query, children, closed):
    """Keep nested expressions opaque to their parent and isolate set branches."""
    # Record parents in opening order so outer FROM clauses are complete
    # before resolving a scalar subquery in the projection.
    groups = [([], None)]
    stack = [0]
    openings = []
    for m in TOKEN.finditer(query):
        word = m[0].upper()
        block, parent = groups[stack[-1]]
        if word == '(':
            outer = stack[-1] if block and block[-1][0] not in ('AS', 'FROM', 'JOIN') else None
            block.append(('()', m.start()))
            stack.append(len(groups))
            groups.append(([], outer))
            openings.append(m.start())
            children[m.start()] = groups[-1][0]
        elif word == ')':
            if len(stack) == 1:
                return
            stack.pop()
            closed.append(openings.pop())
        elif word in SET_OP:
            stack[-1] = len(groups)
            groups.append(([], parent))
        else:
            block.append((word, m.start()))
    if len(stack) == 1:
        yield from groups


def lookup(scopes, index, alias):
    while index is not None:
        local, index = scopes[index]
        if not local or alias in local:
            return local.get(alias)
    return None


def bindings(block, start, tables):
    result = {}
    i = start
    while i < len(block):
        word, pos = block[i]
        if word in END:
            break
        if word == 'ON':
            i += 1
            while i < len(block) and block[i][0] not in JOIN | END | {','}:
                i += 1
            continue
        if word in JOIN - {'JOIN'}:
            i += 1
            continue
        if word not in ('FROM', 'JOIN') or i + 1 >= len(block):
            return {}
        target = tables.get(pos)
        i += 1
        table = block[i][0]
        if i + 2 < len(block) and block[i+1][0] == '.':
            i += 2
            table = block[i][0]
        i += 1
        alias = table
        if i < len(block) and block[i][0] not in JOIN | END | {'ON'}:
            alias = block[i][0]
            if not NAME.fullmatch(alias):
                return {}
            i += 1
        result[alias] = target if alias not in result else None
    return result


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
            yield offset, None, item[0], label
        elif len(item) == 3 and item[1] == '.' and all(NAME.fullmatch(x) for x in item[::2]):
            yield offset, item[0], item[2], label
        item = []


def origins(targets, col, catalog):
    if not targets or not all(targets):
        return []
    hits = []
    for target in targets:
        if isinstance(target, dict):
            if col in target:
                hits.append(target[col])
        elif (*target, col) in catalog:
            hits.append('.'.join((*target, col)))
    return hits


def declarations(root, children):
    """Index simple top-level WITH headers by their opening parenthesis."""
    headers = {}
    i = 1
    while i < len(root):
        name = root[i][0]
        if not NAME.fullmatch(name) or name in headers:
            return {}
        i += 1
        names = []
        if i < len(root) and root[i][0] == '()':
            tokens = [w for w, _ in children[root[i][1]]]
            names = tokens[::2]
            if (len(tokens) % 2 == 0 or any(w != ',' for w in tokens[1::2])
                    or not all(NAME.fullmatch(w) for w in names)):
                return {}
            i += 1
        if [w for w, _ in root[i:i+2]] != ['AS', '()']:
            return {}
        headers[name] = (root[i+1][1], names)
        i += 2
        if i < len(root) and root[i][0] == 'SELECT':
            return headers
        if i >= len(root) or root[i][0] != ',':
            return {}
        i += 1
    return {}


def trace_sources(groups, children, closed, tables, catalog):
    """Resolve children before consumers, without recursive traversal."""
    root = groups[0][0]
    headers = declarations(root, children) if root and root[0][0] == 'WITH' else {}
    labels = dict(headers.values())
    outputs = {}
    for key in closed + [None]:
        block = root if key is None else children[key]
        words = [w for w, _ in block]
        if 'SELECT' not in words or 'FROM' not in words:
            continue
        start, end = words.index('SELECT'), words.index('FROM')
        for i in range(end, len(block)-1):
            word, pos = block[i]
            if word not in ('FROM', 'JOIN') or pos in tables:
                continue
            table, opening = block[i+1]
            if table in headers and words[i+2:i+3] != ['.']:
                opening = headers[table][0]
            elif table != '()':
                continue
            if opening in outputs:
                tables[pos] = outputs[opening]
        if key is None or start or 'NATURAL' in words or 'USING' in words:
            continue
        scope = bindings(block, end, tables)
        count = words[:end].count(',') + 1
        items = list(projections(block, 1, end))
        names = labels.get(key, [])
        if len(items) != count or (names and len(names) != count):
            continue
        result = {}
        for index, (_, alias, col, label) in enumerate(items):
            name = names[index] if names else label
            targets = [scope.get(alias)] if alias else scope.values()
            hits = origins(targets, col, catalog)
            if col in SPECIAL or len(hits) != 1 or name in result:
                break
            result[name] = hits[0]
        else:
            outputs[key] = result


def column_sources(source, catalog):
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        query = statement[0]
        tables = {}
        for match in catalog_references(query, TABLE):
            table = match['table'].upper()
            candidates = owners.get(table, set())
            owner = (match['owner'] or '').upper()
            if owner in candidates or (not owner and len(candidates) == 1):
                tables[match.start()] = (owner or next(iter(candidates)), table)
        scopes = []
        children, closed = {}, []
        groups = list(blocks(query, children, closed))
        if (groups and children and not re.search(r'\b(?:UNION|MINUS|INTERSECT)\b', query, re.I)
                and len(re.findall(r'\bWITH\b', query, re.I)) <= 1):
            trace_sources(groups, children, closed, tables, catalog)
        for block, parent in groups:
            scopes.append(({}, parent))
            words = [w for w, _ in block]
            if 'SELECT' not in words or 'FROM' not in words:
                continue
            start, end = words.index('SELECT'), words.index('FROM')
            scope = bindings(block, end, tables)
            scopes[-1] = (scope, parent)
            # trace_sources publishes a map only after resolving every output.
            # Missing or ambiguous bindings must still suppress validation.
            complete = bool(scope) and all(scope.values()) and not {'NATURAL', 'USING'}.intersection(words)
            for offset, alias, col, _ in projections(block, start + 1, end):
                if col in SPECIAL or not col.isascii():
                    continue
                targets = [lookup(scopes, len(scopes) - 1, alias)] if alias else scope.values()
                hits = origins(targets, col, catalog)
                issue = None
                if complete:
                    if len(hits) > 1:
                        issue = 'OL007'
                    elif not hits and alias and alias not in scope and parent is None:
                        issue = 'OL008'
                    elif not hits and (alias in scope or (not alias and parent is None)):
                        issue = 'OL006'
                line, column = source.location(statement.start() + offset)
                yield dict(issue=issue, line=line, column=column, reference=f'{alias}.{col}' if alias else col,
                           target=hits[0] if len(hits) == 1 else None,
                           status='ambiguous' if len(hits) > 1 else 'resolved' if hits else 'unresolved')
