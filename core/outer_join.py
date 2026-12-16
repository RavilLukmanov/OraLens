"""Find direct filters that reject null-extended rows of a flat outer join."""
import re

if __package__:
    from .constraints import unwrap
else:
    from constraints import unwrap

IDENT = r'[A-Z][A-Z0-9_$#]*'
LEFT_JOIN = re.compile(
    rf'\bLEFT\s+(?:OUTER\s+)?JOIN\s+(?:{IDENT}\s*\.\s*)?'
    rf'(?P<table>{IDENT})(?:\s+(?P<alias>(?!ON\b){IDENT}))?\s+ON\b',
    re.I | re.ASCII)
LEGACY = re.compile(rf'(?<![\w$#.:])({IDENT})\s*\.\s*{IDENT}\s*\(\s*\+\s*\)', re.I)
COMPARISONS = {'=', '<>', '!=', '<', '>', '<=', '>=', 'LIKE'}


def sources(statement):
    """Do not resolve nested or compound SELECTs against a shared alias list."""
    if len(re.findall(r'\bSELECT\b', statement, re.I)) != 1:
        return set(), set()
    where = re.search(r'\bWHERE\b', statement, re.I)
    if not where:
        return set(), set()
    aliases = {(m['alias'] or m['table']).upper()
               for m in LEFT_JOIN.finditer(statement, 0, where.start())}
    legacy = {m[1].upper() for m in LEGACY.finditer(statement, where.end())}
    return aliases | legacy, legacy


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


def filters(statement, root):
    aliases, legacy = sources(statement)
    if not aliases:
        return
    for alias, offset in rejected(root, aliases).items():
        if alias in legacy:
            message = f'Filter on {alias} can discard unmatched (+) rows. Review the join and filter together.'
        else:
            message = (f'WHERE rejects unmatched rows from LEFT JOIN {alias}. '
                       'If all left rows must survive, review which filters belong in ON.')
        yield offset, message
