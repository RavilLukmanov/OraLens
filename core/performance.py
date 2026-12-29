"""Conservative review hints for a subset of flat SELECT statements."""
import re

if __package__:
    from . import query_tree
else:
    import query_tree

FLAGS = re.I | re.ASCII
IDENT = r'[A-Z][A-Z0-9_$#]*'
COLUMN = rf'(?:(?P<qual>{IDENT})\s*\.\s*)?(?P<col>{IDENT})'
RELATION = rf'(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})(?:\s+(?P<alias>{IDENT}))?'
TABLE = re.compile(rf'\s*{RELATION}\s*', FLAGS)
PLAIN = rf'(?:{IDENT}\s*\.\s*)?{IDENT}(?:\s+{IDENT})?'
SELECT = re.compile(r'\s*SELECT\b', FLAGS)
COMPLEX = re.compile(r'\b(?:SELECT|UNION|INTERSECT|MINUS|CONNECT|MODEL|MATCH_RECOGNIZE)\b', FLAGS)
FROM = re.compile(r'\bFROM\b', FLAGS)
TAIL = re.compile(r'\b(?:WHERE|GROUP|HAVING|ORDER|FETCH|OFFSET|FOR|START)\b', FLAGS)
CROSS = re.compile(r'\bCROSS\s+JOIN\b', FLAGS)
AGG = re.compile(rf'\s*(DISTINCT)\s+(?:COUNT|MIN|MAX|AVG|SUM)\s*\(\s*(?:\*|{COLUMN})\s*\)(?:\s+(?:AS\s+)?{IDENT})?\s*', FLAGS)
PREFIX = r'(?:^|\bAND\b|\bOR\b)\s*\(*\s*'
END = r'(?=\s*(?:$|\)|\bAND\b|\bOR\b))'
FUNC_NAME = r'(TRUNC|LOWER|UPPER|TRIM|LTRIM|RTRIM|TO_NUMBER|TO_CHAR|ABS|ROUND|SUBSTR|NVL)'
# Additional arguments must be simple literals or binds, not expressions.
FUNC_ARGS = r'(?:\s*,\s*(?:\?+|:[\w$#]+|[+-]?\d+(?:\.\d+)?)){0,2}'
FUNC = re.compile(rf'{PREFIX}{FUNC_NAME}\s*\(\s*{COLUMN}{FUNC_ARGS}\s*\)\s*(?:[=<>]|!=|LIKE\b|IS\s+(?:NOT\s+)?NULL\b|BETWEEN\b|IN\s*\()', FLAGS)
NUMERIC_LITERAL = r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:E[+-]?[0-9]+)?'
FUNC_REVERSED = re.compile(
    rf'{PREFIX}(?:{NUMERIC_LITERAL}|:[\w$#]+|\?+|(?:{IDENT}\s*\.\s*)?{IDENT})\s*(?:<>|!=|>=|<=|[=<>])\s*'
    rf'{FUNC_NAME}\s*\(\s*{COLUMN}{FUNC_ARGS}\s*\){END}', FLAGS)
NUMBER = re.compile(rf'{PREFIX}{COLUMN}\s*(?P<op><>|!=|>=|<=|[=<>])\s*{NUMERIC_LITERAL}{END}', FLAGS)
NUMERIC_LIST = re.compile(rf'{PREFIX}{COLUMN}\s+(?:NOT\s+)?(?P<op>IN)\s*\(\s*{NUMERIC_LITERAL}(?:\s*,\s*{NUMERIC_LITERAL})*\s*\){END}', FLAGS)
NUMERIC_RANGE = re.compile(rf'{PREFIX}{COLUMN}\s+(?:NOT\s+)?(?P<op>BETWEEN)\s+{NUMERIC_LITERAL}\s+AND\s+{NUMERIC_LITERAL}{END}', FLAGS)
LIKE = re.compile(rf'{PREFIX}{COLUMN}\s+(?P<like>LIKE)\s*(?P<value>\?+){END}', FLAGS)

REVERSED = re.compile(rf'{PREFIX}{NUMERIC_LITERAL}\s*(?P<op><>|!=|>=|<=|[=<>])\s*{COLUMN}{END}', FLAGS)
TEXT_COMPARISON = (
    re.compile(rf'{PREFIX}{COLUMN}\s*(?P<op><>|!=|>=|<=|[=<>])\s*(?P<literal>\?+){END}', FLAGS),
    re.compile(rf'{PREFIX}(?P<literal>\?+)\s*(?P<op><>|!=|>=|<=|[=<>])\s*{COLUMN}{END}', FLAGS),
)
FIELD = rf'(?:{IDENT}\s*\.\s*)?{IDENT}'
FIELDS = re.compile(rf'{PREFIX}({FIELD})\s*(<>|!=|>=|<=|[=<>])\s*({FIELD}){END}', FLAGS)
TWO_TABLES = re.compile(
    rf'\s*({PLAIN})\s+(?:(?:LEFT|RIGHT|FULL|INNER)\s+(?:OUTER\s+)?)?JOIN\s+({PLAIN})\s+ON\s+(.+)', FLAGS | re.S)
TEXT_TYPES = {'VARCHAR2', 'NVARCHAR2', 'CHAR', 'NCHAR'}
NUMBER_TYPES = {'NUMBER', 'FLOAT', 'BINARY_FLOAT', 'BINARY_DOUBLE', 'INTEGER', 'DECIMAL'}


def field_conversions(tables, predicate, owners, catalog):
    scope = {}
    for table in tables:
        name = table['table'].upper()
        alias = (table['alias'] or name).upper()
        candidates = owners.get(name, set())
        owner = (table['owner'] or '').upper()
        if alias in scope or (not owner and len(candidates) != 1):
            return
        scope[alias] = (owner or next(iter(candidates)), name)

    def family(field):
        parts = re.split(r'\s*\.\s*', field.upper())
        if len(parts) == 1 and len(scope) != 1:
            return
        target = scope.get(parts[0]) if len(parts) == 2 else next(iter(scope.values()))
        column = target and catalog.get((*target, parts[-1]))
        if column:
            kind = column.data_type.upper().split('(')[0].strip()
            label = '.'.join((*target, parts[-1])) + ' (' + kind + ')'
            if kind in TEXT_TYPES:
                return 'text', label
            if kind in NUMBER_TYPES:
                return 'number', label

    for match in FIELDS.finditer(predicate):
        left, right = family(match[1]), family(match[3])
        if left and right and left[0] != right[0]:
            yield match.start(2), left[1] + ' vs ' + right[1]


# Only compare direct columns and literals. An opaque expression could hide a link.
OPERAND = rf'(?:{IDENT}\s*\.\s*{IDENT}(?:\s*\(\s*\+\s*\))?|:[\w$#]+|[+-]?\d+(?:\.\d+)?|\?+)'
PREDICATE = re.compile(
    rf'\s*(?P<lhs>{OPERAND})\s*(?:(?:<>|!=|<=|>=|=|<|>)\s*(?P<rhs>{OPERAND})'
    rf'|\bIS\s+(?:NOT\s+)?NULL)\s*', FLAGS)
AND = re.compile(r'(?<![\w$#:])AND(?![\w$#])', FLAGS)
QUALIFIER = re.compile(rf'({IDENT})\s*\.', FLAGS)


def disconnected(relations, clause, raw):
    """Return the first source outside the first component, or skip unknown syntax."""
    positions = {}
    start = 0
    for part in relations.split(','):
        match = TABLE.fullmatch(part)
        if not match:
            return
        alias = (match['alias'] or match['table']).upper()
        if alias in positions:
            return
        positions[alias] = start + len(part) - len(part.lstrip())
        start += len(part) + 1

    graph = {name: set() for name in positions}
    start = 0
    for term in AND.split(clause):
        match = PREDICATE.fullmatch(term)
        if not match or (match['lhs'].endswith(')') and (match['rhs'] or '').endswith(')')):
            return
        refs = []
        for side in ('lhs', 'rhs'):
            operand = match[side] or ''
            if operand.startswith('?') and raw[start + match.start(side)] != "'":
                return
            qualifier = QUALIFIER.match(operand)
            if qualifier:
                name = qualifier[1].upper()
                if name not in graph:
                    return
                refs.append(name)
        if len(refs) == 2:
            left, right = refs
            graph[left].add(right)
            graph[right].add(left)
        start += len(term) + 3  # AND

    pending = [next(iter(graph))]
    seen = set()
    while pending:
        name = pending.pop()
        if name not in seen:
            seen.add(name)
            pending.extend(graph[name] - seen)
    return next((pos for name, pos in positions.items() if name not in seen), None)


DIVISOR = re.compile(
    rf'/\s*(?P<fn>SUM|AVG|COUNT)\s*\(\s*(?P<arg>\*|{COLUMN})\s*\)'
    r'(?!\s*(?:OVER|KEEP)\b)', FLAGS)
GUARD = re.compile(r'\b(?:CASE|HAVING)\b', FLAGS)

TAGGED = re.compile(
    rf'\s*SELECT\s+DISTINCT\s+([0-9]{{1,15}})(?:\s+(?:AS\s+)?{IDENT})?'
    rf'\s*,\s*{COLUMN}\s+FROM\s+{PLAIN}\s*', FLAGS)
UNION = re.compile(r'(?<![\w$#.:])UNION(?![\w$#])', FLAGS)


def tagged_union(sql):
    op = UNION.search(sql)
    if op and not UNION.search(sql, op.end()):
        left = TAGGED.fullmatch(sql, 0, op.start())
        right = TAGGED.fullmatch(sql, op.end())
        if left and right and int(left[1]) != int(right[1]):
            return op.start()


ALIASED = re.compile(rf'(?:{IDENT} \. )?{IDENT} ({IDENT})', FLAGS)
LINK = re.compile(rf'({IDENT}) \. {IDENT} = ({IDENT}) \. {IDENT}', FLAGS)


def scalar_review(sql):
    if not SELECT.match(sql) or not re.search(r'\(\s*SELECT\b', sql, FLAGS):
        return
    tree = query_tree.parse_statement(sql)
    if not tree or any(g.operator for g in tree.groups):
        return
    outer = tree.groups[0]
    if not outer.select:
        return
    frm = outer.select.from_index
    tail = [word for word, _ in outer.tokens[frm+1:]]
    source = ALIASED.fullmatch(' '.join(tail[:tail.index('WHERE')] if 'WHERE' in tail else tail))
    if not source:
        return
    for word, pos in outer.tokens[1:frm]:
        if word != '()':
            continue
        block = tree.groups[tree.openings[pos]].tokens
        words = [w for w, _ in block]
        if (len(words) < 5 or words[0] != 'SELECT' or words[1] not in ('COUNT', 'MIN', 'MAX', 'SUM', 'AVG')
                or words[2:4] != ['()', 'FROM'] or 'WHERE' not in words):
            continue
        where = words.index('WHERE')
        inner = ALIASED.fullmatch(' '.join(words[4:where]))
        link = LINK.fullmatch(' '.join(words[where+1:]))
        if inner and link and inner[1] != source[1] and set(link.groups()) == {inner[1], source[1]}:
            yield block[0][1]


def grouped_distinct(sql):
    if not re.match(r'\s*SELECT\s+DISTINCT\b', sql, FLAGS) or not re.search(r'\bGROUP\s+BY\b', sql, FLAGS):
        return
    tree = query_tree.parse_statement(sql)
    if not tree or any(g.operator or (g.parent is not None and g.select) for g in tree.groups):
        return
    root = tree.groups[0]
    if not root.select:
        return
    words = [word for word, _ in root.tokens]
    if words.count('GROUP') != 1 or words[1] != 'DISTINCT':
        return
    group = words.index('GROUP')
    if words[group+1:group+2] != ['BY']:
        return
    projected = {(ref.qualifier, ref.name) for ref in root.select.columns}
    key = []
    for word in words[group+2:] + [';']:
        if word not in (',', 'HAVING', 'ORDER', 'FETCH', 'OFFSET', ';'):
            key.append(word)
            continue
        if len(key) not in (1, 3):
            return
        match = re.fullmatch(COLUMN, ' '.join(key), FLAGS)
        if not match or match.groups() not in projected:
            return
        if word != ',':
            return root.tokens[1][1]
        key = []


REPEATABLE = {'ABS', 'ROUND', 'TRIM', 'LTRIM', 'RTRIM', 'UPPER', 'LOWER', 'TRUNC', 'TO_CHAR', 'TO_NUMBER'}
SCALAR_AGG = re.compile(
    rf'SELECT (?:COUNT|MIN|MAX|AVG|SUM) \(\) FROM (?:{IDENT} \. )?{IDENT}'
    rf'(?: {IDENT})?(?: WHERE {IDENT} \. {IDENT} = {IDENT} \. {IDENT})?', FLAGS)


def repeated_outputs(sql):
    """Match complete projection items in one SELECT, ignoring their labels."""
    if '(' not in sql or ',' not in sql or not SELECT.match(sql):
        return
    tree = query_tree.parse_statement(sql)
    if not tree or any(g.operator for g in tree.groups):
        return
    root = tree.groups[0]
    if not root.select:
        return
    seen = set()
    begin = root.select.start + 1
    if root.tokens[begin][0] in ('ALL', 'DISTINCT', 'UNIQUE'):
        begin += 1
    for end in range(begin, root.select.from_index + 1):
        if end != root.select.from_index and root.tokens[end][0] != ',':
            continue
        item = root.tokens[begin:end]
        begin = end + 1
        if not item:
            continue
        fn, offset = item[0]
        size = 1 if fn == '()' else 2
        if len(item) < size or item[size-1][0] != '()':
            continue
        suffix = [word for word, _ in item[size:]]
        if suffix and not (len(suffix) <= 2 and (len(suffix) == 1 or suffix[0] == 'AS')
                           and query_tree.NAME.fullmatch(suffix[-1])):
            continue
        group = tree.groups[tree.openings[item[size-1][1]]].tokens
        words = tuple(word for word, _ in group)
        if fn == '()' and SCALAR_AGG.fullmatch(' '.join(words)):
            args = tree.groups[tree.openings[group[2][1]]].tokens
            fields = tuple(word for word, _ in args)
            if fields != ('*',) and not re.fullmatch(FIELD, ' '.join(fields), FLAGS):
                continue
            key = (fn, words, fields)
        elif fn in REPEATABLE and re.fullmatch(FIELD, ' '.join(words), FLAGS):
            key = (fn, words)
        else:
            continue
        if key in seen:
            yield offset
        seen.add(key)


MESSAGES = {
    'OL035': 'Repeated SELECT expression. Compare plan starts and verify that sharing the expression preserves the intended output.',
    'OL031': 'DISTINCT includes every simple GROUP BY key. Verify whether duplicate elimination is needed and compare the plans.',
    'OL030': 'A scalar aggregate references an outer row. Check plan starts and actual row counts before considering a grouped join.',
    'OL029': 'Distinct branches have different numeric tags. Check output types and the plan before considering UNION ALL. Keep duplicate removal within each branch.',
    'OL028': 'An ungrouped aggregate may return a single NULL on empty or all-null input. Check how NOT IN should handle that result.',
    'OL027': 'Possible zero aggregate divisor. Check empty inputs and zero totals. Consider NULLIF only if a NULL result is appropriate.',
    'OL025': 'Disconnected FROM sources. Filters leave separate groups of tables. Check for a missing join condition or confirm that every combination is intended.',
    'OL009': 'Function on a filtered column. Compare the execution plan and any matching function-based index; a range or normalized bind may help when equivalent.',
    'OL010': 'Character and numeric values are compared. Check for nonnumeric text before implicit conversion (ORA-01722).',
    'OL011': 'Leading LIKE wildcard. Check whether a prefix search would preserve the intended matches.',
    'OL012': 'Cartesian product. Confirm that every combination of rows is intended.',
    'OL013': 'DISTINCT on a single ungrouped aggregate. Check whether DISTINCT can be removed.',
}


def aggregate_not_in(sql):
    """Match scalar NOT IN at its own query depth, preserving statement offsets."""
    if not re.search(r'\bNOT\s+IN\s*\(', sql, FLAGS):
        return
    tree = query_tree.parse_statement(sql)
    if not tree or any(group.operator for group in tree.groups):
        return
    for parent in tree.groups:
        tokens = parent.tokens
        for i in range(1, len(tokens) - 2):
            if tokens[i][0] != 'NOT' or tokens[i+1][0] != 'IN' or tokens[i+2][0] != '()':
                continue
            if not query_tree.NAME.fullmatch(tokens[i-1][0]):
                continue
            block = tree.groups[tree.openings[tokens[i+2][1]]].tokens
            words = [w for w, _ in block]
            if len(words) < 5 or words[0] != 'SELECT' or words[1] not in ('MIN', 'MAX', 'SUM', 'AVG'):
                continue
            if words[2:4] != ['()', 'FROM']:
                continue
            args = [w for w, _ in tree.groups[tree.openings[block[2][1]]].tokens]
            if args[:1] == ['DISTINCT']:
                args = args[1:]
            if len(args) not in (1, 3) or not re.fullmatch(COLUMN, ' '.join(args), FLAGS):
                continue
            if set(words) & {'GROUP', 'HAVING', 'FETCH', 'OFFSET', 'MODEL', 'CONNECT', 'ORDER'}:
                continue
            end = block[words.index('WHERE')][1] if 'WHERE' in words else block[-1][1] + len(words[-1])
            table = TABLE.fullmatch(sql[block[3][1] + 4:end])
            if table and table['table'].upper() != 'DUAL':
                yield tokens[i][1]


def hints(source, catalog, details=None):
    def conversion(position, comparison):
        if details is not None:
            details[position] = comparison
        return 'OL010', position

    if not catalog:
        upper = source.masked.upper()
        if not any(key in upper for key in ('(', 'NOT', '/', 'LIKE', 'DISTINCT', 'CROSS', ',', 'LOWER', 'UPPER', 'TRUNC')):
            return
    owners = {}
    for owner, table, _ in catalog or ():
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        sql = statement[0]
        for pos in repeated_outputs(sql):
            yield 'OL035', statement.start() + pos
        distinct = grouped_distinct(sql)
        if distinct is not None:
            yield 'OL031', statement.start() + distinct
        for pos in scalar_review(sql):
            yield 'OL030', statement.start() + pos
        tag = tagged_union(sql)
        if tag is not None:
            yield 'OL029', statement.start() + tag
        for pos in aggregate_not_in(sql):
            yield 'OL028', statement.start() + pos
        start = SELECT.match(sql)
        if not start or COMPLEX.search(sql, start.end()):
            continue
        frm = FROM.search(sql, start.end())
        if not frm:
            continue
        base = statement.start()
        if '/' in sql and not GUARD.search(sql):
            grouped = re.search(r"\bGROUP\s+BY\b", sql, FLAGS)
            for divisor in DIVISOR.finditer(sql, start.end(), frm.start()):
                if divisor['arg'] == '*' and (divisor['fn'].upper() != 'COUNT' or grouped):
                    continue
                yield 'OL027', base + divisor.start()
        tail = TAIL.search(sql, frm.end())
        relations = sql[frm.end():tail.start() if tail else None]
        joined = TWO_TABLES.fullmatch(relations) if catalog else None
        if joined:
            tables = [TABLE.fullmatch(joined[i]) for i in (1, 2)]
            for pos, comparison in field_conversions(tables, joined[3], owners, catalog):
                yield conversion(base + frm.end() + joined.start(3) + pos, comparison)
        cross = CROSS.search(relations)
        parts = relations.split(',')
        if cross:
            yield 'OL012', base + frm.end() + cross.start()
        elif (len(parts) > 1 and not re.search(r'\bWHERE\b', sql, FLAGS)
              and all(TABLE.fullmatch(part) for part in parts)):
            yield 'OL012', base + frm.end() + len(parts[0])
        agg = AGG.fullmatch(sql, start.end(), frm.start())
        if agg and not re.search(r'\bGROUP\s+BY\b', sql, FLAGS):
            yield 'OL013', base + agg.start(1)
        if not tail or tail[0].upper() != 'WHERE':
            continue
        stop = TAIL.search(sql, tail.end())
        clause = sql[tail.end():stop.start() if stop else None]
        offset = base + tail.end()
        if ',' in relations and clause.strip():
            pos = disconnected(relations, clause, source.text[offset:offset + len(clause)])
            if pos is not None:
                yield 'OL025', base + frm.end() + pos
        for pattern in (FUNC, FUNC_REVERSED):
            for m in pattern.finditer(clause):
                if pattern is FUNC_REVERSED and m[1].upper() == 'NVL':
                    # A bare NVL argument on the right may be a PL/SQL variable.
                    # Only a qualified field of an unambiguous single FROM table counts.
                    target = TABLE.fullmatch(relations)
                    if not target or not m['qual'] or m['qual'].upper() != (target['alias'] or target['table']).upper():
                        continue
                if m['col'].upper() not in ('SYSDATE', 'SYSTIMESTAMP', 'CURRENT_DATE', 'CURRENT_TIMESTAMP', 'LOCALTIMESTAMP', 'ROWNUM', 'LEVEL', 'NULL', 'USER'):
                    yield 'OL009', offset + m.start(1)
        for m in LIKE.finditer(clause):
            value = source.text[offset+m.start('value'):offset+m.end('value')]
            if len(value) >= 3 and value.startswith(("'%", "'_")) and value.endswith("'"):
                yield 'OL011', offset + m.start('like')
        if joined:
            for pos, comparison in field_conversions(tables, clause, owners, catalog):
                yield conversion(offset + pos, comparison)
        relation = TABLE.fullmatch(relations)
        if not catalog or not relation:
            continue
        table = relation['table'].upper()
        candidates = owners.get(table, set())
        owner = relation['owner']
        if not owner and len(candidates) != 1:
            continue
        owner = owner.upper() if owner else next(iter(candidates))
        alias = (relation['alias'] or table).upper()
        for pos, comparison in field_conversions([relation], clause, owners, catalog):
            yield conversion(offset + pos, comparison)
        for m in (match for pattern in (NUMBER, REVERSED, NUMERIC_LIST, NUMERIC_RANGE) for match in pattern.finditer(clause)):
            if m['qual'] and m['qual'].upper() != alias:
                continue
            field = catalog.get((owner, table, m['col'].upper()))
            if field and field.data_type.upper().split('(')[0].strip() in TEXT_TYPES:
                label = '.'.join((owner, table, m['col'].upper()))
                kind = field.data_type.upper().split('(')[0].strip()
                yield conversion(offset + m.start('op'), f'{label} ({kind}) vs numeric literal')

        for m in (match for pattern in TEXT_COMPARISON for match in pattern.finditer(clause)):
            if m['qual'] and m['qual'].upper() != alias:
                continue
            field = catalog.get((owner, table, m['col'].upper()))
            kind = field.data_type.upper().split('(')[0].strip() if field else ''
            if kind not in NUMBER_TYPES:
                continue
            raw = source.text[offset+m.start('literal'):offset+m.end('literal')]
            literal = re.fullmatch(r"N?'((?:''|[^'])*)'", raw, re.I)
            if not literal:
                continue
            value = literal[1].replace("''", "'").strip()
            if not value or re.fullmatch(NUMERIC_LITERAL, value, FLAGS):
                continue
            label = '.'.join((owner, table, m['col'].upper()))
            yield conversion(offset + m.start('op'), f'{label} ({kind}) vs character literal requiring conversion')
