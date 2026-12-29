"""Find direct filters that reject null-extended rows of a flat outer join."""
import re

if __package__:
    from .constraints import unwrap
    from . import query_tree
else:
    from constraints import unwrap
    import query_tree

IDENT = r'[A-Z][A-Z0-9_$#]*'
LEFT_JOIN = re.compile(
    rf'\bLEFT\s+(?:OUTER\s+)?JOIN\s+(?:{IDENT}\s*\.\s*)?'
    rf'(?P<table>{IDENT})(?:\s+(?P<alias>(?!ON\b){IDENT}))?\s+ON\b',
    re.I | re.ASCII)
LEGACY = re.compile(rf'(?<![\w$#.:])({IDENT})\s*\.\s*{IDENT}\s*\(\s*\+\s*\)', re.I)
COMPARISONS = {'=', '<>', '!=', '<', '>', '<=', '>=', 'LIKE'}


def scopes(masked):
    """Map WHERE offsets to aliases in that SELECT block, never its children."""
    result = {}
    if not re.search(r'\bLEFT\s+(?:OUTER\s+)?JOIN\b|\(\s*\+\s*\)', masked, re.I):
        return result
    for statement in re.finditer(r'[^;]+', masked):
        sql = statement[0]
        if not re.search(r'\bLEFT\s+(?:OUTER\s+)?JOIN\b|\(\s*\+\s*\)', sql, re.I):
            continue
        tree = query_tree.parse_statement(sql)
        if not tree:
            continue
        for group in tree.groups:
            if not group.select or group.compound:
                continue
            words = [w for w, _ in group.tokens]
            if 'WHERE' not in words:
                continue
            where = words.index('WHERE')
            if where <= group.select.from_index:
                continue
            relations = ' '.join(words[group.select.from_index+1:where])
            aliases = {(m['alias'] or m['table']).upper() for m in LEFT_JOIN.finditer(relations)}
            # Traverse expression groups without crossing a SELECT boundary.
            # Keep parentheses so a legacy (+) marker survives grouped joins.
            predicate = []
            end = next((i for i in range(where+1, len(words))
                        if words[i] in ('GROUP', 'ORDER', 'HAVING', 'FETCH', 'OFFSET', 'FOR', 'CONNECT', 'START')), len(words))
            pending = list(reversed(group.tokens[where+1:end]))
            while pending:
                word, pos = pending.pop()
                if word != '()':
                    predicate.append(word)
                    continue
                nested = tree.groups[tree.openings[pos]]
                if nested.select or nested.compound or any(w in ('SELECT', 'WITH') for w, _ in nested.tokens):
                    predicate.append('()')
                    continue
                predicate.append('(')
                pending.append((')', pos))
                pending.extend(reversed(nested.tokens))
            legacy = {m[1].upper() for m in LEGACY.finditer(' '.join(predicate))}
            if aliases or legacy:
                result[statement.start()+group.tokens[where][1]] = (aliases | legacy, legacy)
    return result


def required(node, negative, aliases):
    """A direct comparison with a NULL column stays UNKNOWN under NOT."""
    op = node.kind
    if not node.children:
        return {}
    args = [unwrap(x) for x in node.children]
    if op in ('IS', 'IS NOT'):
        if args[1].kind != 'NULL' or (op == 'IS NOT') == negative:
            return {}
        args = args[:1]
    elif op in ('BETWEEN', 'IN'):
        if op == 'IN' and (not args[1].children and args[1].kind == 'GROUP' or negative and args[1].kind == 'QUERY'):
            return {}
        args = args[:1]
    elif op not in COMPARISONS or any(x.kind == 'NULL' for x in args):
        return {}
    # A (+) in the predicate belongs to the join, on either side.
    result = {}
    for arg in args:
        items = arg.children
        if arg.kind != 'VALUE':
            continue
        if any(t.kind == 'GROUP' and t.children and t.children[0].kind == '+' for t in items):
            return {}
        if (len(items) == 3 and items[1].kind == '.' and items[0].kind in aliases
                and re.fullmatch(IDENT, items[2].kind)):
            result.setdefault(items[0].kind, items[0].offset)
    return result


def rejected(root, aliases):
    """Iterative postorder. Keep the earliest evidence for each rejected alias."""
    pending = [(root, False, False)]
    values = []
    while pending:
        node, negative, combine = pending.pop()
        node = unwrap(node)
        if combine:
            right, left = values.pop(), values.pop()
            if (node.kind == 'AND') != negative:
                for alias, pos in right.items():
                    left.setdefault(alias, pos)
                values.append(left)
            else:
                values.append({key: left[key] for key in left.keys() & right.keys()})
        elif node.kind == 'NOT' and node.children:
            pending.append((node.children[0], not negative, False))
        elif node.kind in ('AND', 'OR') and node.children:
            pending.append((node, negative, True))
            pending.append((node.children[1], negative, False))
            pending.append((node.children[0], negative, False))
        else:
            values.append(required(node, negative, aliases))
    return values[0]


def filters(scope, root):
    if not scope:
        return
    aliases, legacy = scope
    for alias, offset in rejected(root, aliases).items():
        if alias in legacy:
            message = f'Filter on {alias} can discard unmatched (+) rows. Review the join and filter together.'
        else:
            message = (f'WHERE rejects unmatched rows from LEFT JOIN {alias}. '
                       'If all left rows must survive, review which filters belong in ON.')
        yield offset, message
