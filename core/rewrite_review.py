"""Conservative source-level review of SELECT blocks in Performance Advisor."""
from .aliases import declarations, END, JOIN
from .query_tree import NAME, parse_statement

GUIDANCE = {
    'SOURCE': ('Repeated source',
               'The same source name occurs more than once in this statement.',
               'Compare predicates and grain. If both reads need the same rows, test one grouped input or conditional aggregation.',
               'This may reduce repeated reads. Self joins and different time windows can require separate inputs. Compare buffers and row counts.'),
    'CORRELATED': ('Correlated subquery',
                   'A nested query references a visible outer alias.',
                   'For a scalar aggregate, test grouping by the correlation key and joining once. For an existence test, compare the current semi-join plan first.',
                   'Fewer starts may help. Preserve missing rows, NULLs, duplicates and the zero returned by COUNT on empty input.'),
    'LEFT_ONLY': ('Check LEFT JOIN usage',
                  'The right alias appears only in the join condition.',
                  'Check uniqueness on the right join key. Test removing the join only if each left row has at most one match.',
                  'A redundant lookup may disappear. Multiple matches change the result, even if no right column is selected. Compare row multiplicities.'),
    'UNUSED_CTE': ('Unreferenced CTE',
                   'No path from the main query reaches this named block.',
                   'Check the full statement and remove the unreachable CTE chain together. Keep shared dependencies.',
                   'This simplifies maintenance. Runtime savings are not guaranteed. Verify compilation and compare results.'),
}


def sources(group):
    """Return simple relations or None if ownership cannot be resolved."""
    if not group.select or group.select.implicit_join:
        return None
    tokens = group.tokens
    words = [w for w, _ in tokens] + [''] * 4
    i = group.select.from_index
    result = []
    while i < len(tokens) and words[i] not in END:
        w = words[i]
        if w in JOIN - {'JOIN'}:
            i += 1
            continue
        if w == 'ON':
            i += 1
            while i < len(tokens) and words[i] not in END | JOIN | {','}:
                i += 1
            continue
        if w not in ('FROM', 'JOIN', ',') or not NAME.fullmatch(words[i+1]):
            return None
        i += 1
        pos = tokens[i][1]
        name = alias = words[i]
        if words[i+1] == '.' and NAME.fullmatch(words[i+2]):
            i += 2
            alias = words[i]
            name += '.' + alias
        i += 1
        if words[i] and words[i] not in END | JOIN | {',', 'ON'}:
            if not NAME.fullmatch(words[i]):
                return None
            alias = words[i]
            i += 1
        result.append((name, alias, pos))
    if len({r[1] for r in result}) != len(result):
        return None
    return result


def left_candidate(group, relations):
    """Require one LEFT equijoin, explicit qualified projections and no tails."""
    if len(relations) != 2:
        return False
    select = group.select
    if not select.columns or len(select.columns) != select.width or group.tokens[0][0] not in ('SELECT', 'WITH', 'ALL', 'DISTINCT'):
        return False
    left, right = (r[1] for r in relations)
    if any(c.qualifier != left for c in select.columns):
        return False
    words = [w for w, _ in group.tokens[select.from_index:]]
    if words.count('JOIN') != 1 or 'ON' not in words or 'LEFT' not in words:
        return False
    j = words.index('JOIN')
    if words[j-1] != 'LEFT' and words[j-2:j] != ['LEFT', 'OUTER']:
        return False
    on = words[words.index('ON')+1:]
    return (len(on) == 7 and on[1::2] == ['.', '=', '.'] and
            {on[0], on[4]} == {left, right} and
            all(NAME.fullmatch(on[k]) for k in (2, 6)))


def review_blocks(sql):
    tree = parse_statement(sql)
    if not tree or not tree.groups[0].select:
        return
    groups = tree.groups
    root = groups[0].tokens
    # Set branches without WITH can share a source name but not aliases.
    if (root[0][0] == 'WITH' and any(g.operator for g in groups)) or any(
            t[0] == 'WITH' for g in groups[1:] for t in g.tokens):
        return
    headers = {}
    if root[0][0] == 'WITH':
        headers = declarations(root, {pos: groups[idx].tokens for pos, idx in tree.openings.items()})
        if not headers:
            return
    owners = {tree.openings[pos]: name for name, (pos, _) in headers.items()}
    dependencies = {key: set() for key in [None, *headers]}
    scopes, blocks, reads = [], [], []
    complete = True
    for i, group in enumerate(groups):
        if i and i not in owners:
            owners[i] = owners.get(group.parent)
        if not group.select:
            scopes.append(None)
            blocks.append(None)
            continue
        rels = sources(group)
        blocks.append(rels)
        scopes.append({alias for _, alias, _ in rels} if rels else set())
        if not rels:
            complete = False
            continue
        for name, alias, pos in rels:
            if name in headers:
                dependencies[owners.get(i)].add(name)
            elif name not in ('DUAL', 'SYS.DUAL'):
                reads.append((pos, name, owners.get(i)))

    reachable = {None}
    todo = [None]
    while todo:
        for name in dependencies[todo.pop()] - reachable:
            reachable.add(name)
            todo.append(name)
    if complete and headers:
        offsets = {w: pos for w, pos in root[:groups[0].select.start] if w in headers}
        for name in headers:
            if name not in reachable:
                yield 'UNUSED_CTE', offsets[name], None
    else:
        reachable.update(headers)

    seen, reported = {}, set()
    for pos, name, owner in sorted(reads):
        if owner not in reachable or name in reported:
            continue
        if name in seen:
            yield 'SOURCE', pos, seen[name]
            reported.add(name)
        else:
            seen[name] = pos

    # Scope parents stop at CTE and inline-view boundaries. Preserve the
    # nearest SELECT even for references inside expression parentheses.
    nearest, correlated = [], set()
    for i, group in enumerate(groups):
        parent = group.scope_parent
        inherited = nearest[parent] if parent is not None else None
        block = i if group.select else inherited
        nearest.append(block)
        if owners.get(i) not in reachable or block is None or not scopes[block]:
            continue
        if group.select and left_candidate(group, blocks[i]):
            yield 'LEFT_ONLY', blocks[i][1][2], None
        if block == 0 or block in correlated:
            continue
        tokens = group.tokens
        for k in range(len(tokens)-2):
            alias = tokens[k][0]
            if (tokens[k+1][0] != '.' or not NAME.fullmatch(tokens[k+2][0])
                    or alias in scopes[block] or (k and tokens[k-1][0] == '.')
                    or (k+3 < len(tokens) and tokens[k+3][0] in ('()', '.'))
                    or (k and tokens[k-1][0] in ('FROM', 'JOIN'))):
                continue
            ancestor = groups[block].scope_parent
            for _ in range(32):
                if ancestor is None or (scopes[ancestor] is not None and not scopes[ancestor]):
                    break
                if scopes[ancestor] and alias in scopes[ancestor]:
                    correlated.add(block)
                    node = groups[block]
                    yield 'CORRELATED', node.tokens[node.select.start][1], None
                    break
                ancestor = groups[ancestor].scope_parent
            if block in correlated:
                break
