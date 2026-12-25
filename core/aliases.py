"""Catalog-backed sources for direct SELECT items in simple query blocks."""
import re
if __package__:
    from .oralens import IDENT, catalog_references
    from .query_tree import NAME, parse_statement
else:
    from oralens import IDENT, catalog_references
    from query_tree import NAME, parse_statement

SPECIAL = set("""
    ROWNUM ROWID LEVEL CURRVAL NEXTVAL SYSDATE SYSTIMESTAMP USER UID
    CURRENT_DATE CURRENT_TIMESTAMP LOCALTIMESTAMP SESSIONTIMEZONE DBTIMEZONE
    CONNECT_BY_ISLEAF CONNECT_BY_ISCYCLE ORA_ROWSCN VERSIONS_STARTSCN
    VERSIONS_ENDSCN VERSIONS_STARTTIME VERSIONS_ENDTIME VERSIONS_XID
    VERSIONS_OPERATION XMLDATA OBJECT_ID OBJECT_VALUE COLUMN_VALUE
""".split())

TABLE = re.compile(rf'\b(?:FROM|JOIN)\s+(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})(?![\w$#])', re.I | re.ASCII)
END = set('WHERE GROUP HAVING ORDER FETCH OFFSET CONNECT START FOR'.split())
JOIN = set('JOIN INNER OUTER LEFT RIGHT FULL CROSS NATURAL'.split())


def lookup(scopes, index, alias):
    while index is not None:
        local, index = scopes[index]
        if not local or alias in local:
            return local.get(alias)
    return None


def qualifier_state(scopes, complete_scopes, index, alias):
    """Distinguish a proven missing qualifier from incomplete scope evidence."""
    while index is not None:
        local, parent = scopes[index]
        if not complete_scopes[index]:
            return 'unknown'
        if alias in local:
            return 'bound'
        index = parent
    return 'missing'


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


def trace_sources(tree, tables, catalog):
    """Resolve children before consumers, without recursive traversal."""
    root = tree.groups[0].tokens
    children = {offset: tree.groups[index].tokens for offset, index in tree.openings.items()}
    headers = declarations(root, children) if root and root[0][0] == 'WITH' else {}
    labels = dict(headers.values())
    offsets = {index: pos for pos, index in tree.openings.items()}
    outputs = {}
    for index in tree.postorder:
        key = offsets.get(index)
        node = tree.groups[index]
        if node.select is None:
            continue
        block = node.tokens
        end = node.select.from_index
        for i in range(end, len(block)-1):
            word, pos = block[i]
            if word not in ('FROM', 'JOIN') or pos in tables:
                continue
            table, opening = block[i+1]
            if table in headers and (i+2 == len(block) or block[i+2][0] != '.'):
                opening = headers[table][0]
            elif table != '()':
                continue
            if opening in outputs:
                tables[pos] = outputs[opening]
        if key is None or node.select.start or node.select.implicit_join:
            continue
        scope = bindings(block, end, tables)
        count = node.select.width
        items = node.select.columns
        names = labels.get(key, [])
        if len(items) != count or (names and len(names) != count):
            continue
        result = {}
        for ordinal, (_, alias, col, label) in enumerate(items):
            name = names[ordinal] if names else label
            targets = [scope.get(alias)] if alias else scope.values()
            hits = origins(targets, col, catalog)
            if col in SPECIAL or len(hits) != 1 or name in result:
                break
            result[name] = hits[0]
        else:
            outputs[key] = result


def column_sources(source, catalog, outputs=None):
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        query = statement[0]
        tree, tables = resolve_tree(query, owners, catalog)
        if tree is None:
            continue
        scopes = []
        complete_scopes = []
        for node in tree.groups:
            parent = node.scope_parent
            scopes.append(({}, parent))
            complete_scopes.append(False)
            if node.select is None:
                continue
            scope = bindings(node.tokens, node.select.from_index, tables)
            scopes[-1] = (scope, parent)
            if outputs is not None and len(outputs) < 501:
                project_outputs(source, statement.start(), node, tree, scope, catalog, outputs)
            # trace_sources publishes a map only after resolving every output.
            # Missing or ambiguous bindings must still suppress validation.
            complete = bool(scope) and all(scope.values()) and not node.select.implicit_join
            complete_scopes[-1] = complete
            for offset, alias, col, _ in node.select.columns:
                if col in SPECIAL or not col.isascii():
                    continue
                targets = [lookup(scopes, len(scopes) - 1, alias)] if alias else scope.values()
                hits = origins(targets, col, catalog)
                issue = None
                if complete:
                    if len(hits) > 1:
                        issue = 'OL007'
                    elif not hits and alias:
                        state = qualifier_state(scopes, complete_scopes, len(scopes)-1, alias)
                        if state == 'missing':
                            issue = 'OL008'
                        elif state == 'bound':
                            issue = 'OL006'
                    elif not hits and parent is None:
                        issue = 'OL006'
                line, column = source.location(statement.start() + offset)
                yield dict(issue=issue, line=line, column=column, reference=f'{alias}.{col}' if alias else col,
                           target=hits[0] if len(hits) == 1 else None,
                           status='ambiguous' if len(hits) > 1 else 'resolved' if hits else 'unresolved')


def resolve_tree(query, owners, catalog):
    tables = {}
    for match in catalog_references(query, TABLE):
        table = match['table'].upper()
        candidates = owners.get(table, set())
        owner = (match['owner'] or '').upper()
        if owner in candidates or (not owner and len(candidates) == 1):
            tables[match.start()] = (owner or next(iter(candidates)), table)
    tree = parse_statement(query)
    if tree is None:
        return None, {}
    if (tree.openings and not any(node.operator for node in tree.groups)
            and len(re.findall(r'\bWITH\b', query, re.I)) <= 1):
        trace_sources(tree, tables, catalog)
    return tree, tables


def complete_alias(source, catalog, dot):
    """Resolve the qualifier immediately before the cursor's dot."""
    masked = source.masked
    if not 0 <= dot < len(masked) or masked[dot] != '.':
        return []
    start = masked.rfind(';', 0, dot) + 1
    end = masked.find(';', dot)
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    tree, tables = resolve_tree(masked[start:end if end >= 0 else None], owners, catalog)
    if tree is None:
        return []
    scopes = []
    for index, node in enumerate(tree.groups):
        scope = bindings(node.tokens, node.select.from_index, tables) if node.select else {}
        scopes.append((scope, node.scope_parent))
        for i, (word, pos) in enumerate(node.tokens):
            if word == '.' and pos == dot - start and i:
                alias = node.tokens[i-1][0]
                target = lookup(scopes, index, alias)
                if isinstance(target, dict):
                    return sorted(target)
                if target:
                    return sorted(c for o, t, c in catalog if (o, t) == target)
                return []
    return []


def project_outputs(source, base, node, tree, scope, catalog, outputs):
    """Describe each projection without changing direct-reference lint rules."""
    block, select = node.tokens, node.select
    direct = {c.offset: c for c in select.columns}
    begin = select.start + 1
    if block[begin][0] in ('ALL', 'DISTINCT', 'UNIQUE'):
        begin += 1
    ordinal = 0
    for end in range(begin, select.from_index + 1):
        if len(outputs) >= 501:
            return
        if end != select.from_index and block[end][0] != ',':
            continue
        item = block[begin:end]
        begin = end + 1
        ordinal += 1
        if not item:
            continue
        offset = item[0][1]
        ref = direct.get(offset)
        name = ref.label if ref else '#' + str(ordinal)
        if len(item) >= 3 and item[-2][0] == 'AS' and NAME.fullmatch(item[-1][0]):
            name = item[-1][0]
            item = item[:-2]
        if ref:
            item = item[:3 if ref.qualifier else 1]
        inputs = expression_inputs(item, tree, scope, catalog) if not select.implicit_join else []
        line, column = source.location(base + offset)
        outputs.append(dict(line=line, column=column, output=name, inputs=inputs,
                            kind='direct' if inputs and ref else 'derived' if inputs else 'unresolved'))


def expression_inputs(tokens, tree, scope, catalog):
    """Only accept column operands, basic arithmetic and simple case conversions."""
    if not scope or not all(scope.values()):
        return []
    found = []
    i = 0
    while i < len(tokens):
        word, pos = tokens[i]
        if i and word in ('+', '-', '*', '/'):
            i += 1
            if i == len(tokens):
                return []
            word, pos = tokens[i]
        elif i:
            return []
        if word in ('UPPER', 'LOWER', 'TRIM') and i+1 < len(tokens) and tokens[i+1][0] == '()':
            inner = tree.groups[tree.openings[tokens[i+1][1]]].tokens
            if len(inner) not in (1, 3) or any(t[0] == '()' for t in inner):
                return []
            hits = expression_inputs(inner, tree, scope, catalog)
            i += 2
        else:
            targets = scope.values()
            if i+2 < len(tokens) and tokens[i+1][0] == '.':
                targets = [scope.get(word)]
                i += 2
                word = tokens[i][0]
            if not NAME.fullmatch(word) or word in SPECIAL:
                return []
            hits = origins(targets, word, catalog)
            i += 1
        if len(hits) != 1:
            return []
        found.extend(hits)
    return list(dict.fromkeys(found))
