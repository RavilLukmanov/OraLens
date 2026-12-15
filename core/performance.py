"""Conservative review hints for a subset of flat SELECT statements."""
import re

FLAGS = re.I | re.ASCII
IDENT = r'[A-Z][A-Z0-9_$#]*'
COLUMN = rf'(?:(?P<qual>{IDENT})\s*\.\s*)?(?P<col>{IDENT})'
RELATION = rf'(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})(?:\s+(?P<alias>{IDENT}))?'
TABLE = re.compile(rf'\s*{RELATION}\s*', FLAGS)
PLAIN = rf'(?:{IDENT}\s*\.\s*)?{IDENT}(?:\s+{IDENT})?'
PAIR = re.compile(rf'\s*{PLAIN}\s*(?P<comma>,)\s*{PLAIN}\s*', FLAGS)
SELECT = re.compile(r'\s*SELECT\b', FLAGS)
COMPLEX = re.compile(r'\b(?:SELECT|UNION|INTERSECT|MINUS|CONNECT|MODEL|MATCH_RECOGNIZE)\b', FLAGS)
FROM = re.compile(r'\bFROM\b', FLAGS)
TAIL = re.compile(r'\b(?:WHERE|GROUP|HAVING|ORDER|FETCH|OFFSET|FOR|START)\b', FLAGS)
CROSS = re.compile(r'\bCROSS\s+JOIN\b', FLAGS)
AGG = re.compile(rf'\s*(DISTINCT)\s+(?:COUNT|MIN|MAX|AVG|SUM)\s*\(\s*(?:\*|{COLUMN})\s*\)(?:\s+(?:AS\s+)?{IDENT})?\s*', FLAGS)
PREFIX = r'(?:^|\bAND\b|\bOR\b)\s*\(*\s*'
END = r'(?=\s*(?:$|\)|\bAND\b|\bOR\b))'
FUNC = re.compile(rf'{PREFIX}(TRUNC|LOWER|UPPER)\s*\(\s*{COLUMN}\s*\)\s*(?:[=<>]|LIKE\b)', FLAGS)
NUMBER = re.compile(rf'{PREFIX}{COLUMN}\s*(?P<op><>|!=|>=|<=|[=<>])\s*[+-]?[0-9]+(?:\.[0-9]+)?{END}', FLAGS)
LIKE = re.compile(rf'{PREFIX}{COLUMN}\s+(?P<like>LIKE)\s*(?P<value>\?+){END}', FLAGS)

MESSAGES = {
    'OL009': 'Function on a filtered column. Check the access plan and any matching function-based index.',
    'OL010': 'Character column compared with a numeric literal. Check intended types and possible conversion of nonnumeric values.',
    'OL011': 'Leading LIKE wildcard. Check whether a prefix search would preserve the intended matches.',
    'OL012': 'Cartesian product. Confirm that every combination of rows is intended.',
    'OL013': 'DISTINCT on a single ungrouped aggregate. Check whether DISTINCT can be removed.',
}


def hints(source, catalog):
    if not catalog:
        upper = source.masked.upper()
        if not any(key in upper for key in ('LIKE', 'DISTINCT', 'CROSS', ',', 'LOWER', 'UPPER', 'TRUNC')):
            return
    owners = {}
    for owner, table, _ in catalog or ():
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        sql = statement[0]
        start = SELECT.match(sql)
        if not start or COMPLEX.search(sql, start.end()):
            continue
        frm = FROM.search(sql, start.end())
        if not frm:
            continue
        base = statement.start()
        tail = TAIL.search(sql, frm.end())
        relations = sql[frm.end():tail.start() if tail else None]
        cross = CROSS.search(relations)
        pair = PAIR.fullmatch(relations) if ',' in relations else None
        if cross:
            yield 'OL012', base + frm.end() + cross.start()
        elif pair and not re.search(r'\bWHERE\b', sql, FLAGS):
            yield 'OL012', base + frm.end() + pair.start('comma')
        agg = AGG.fullmatch(sql, start.end(), frm.start())
        if agg and not re.search(r'\bGROUP\s+BY\b', sql, FLAGS):
            yield 'OL013', base + agg.start(1)
        if not tail or tail[0].upper() != 'WHERE':
            continue
        stop = TAIL.search(sql, tail.end())
        clause = sql[tail.end():stop.start() if stop else None]
        offset = base + tail.end()
        for m in FUNC.finditer(clause):
            if m['col'].upper() not in ('SYSDATE', 'SYSTIMESTAMP', 'CURRENT_DATE', 'NULL', 'USER'):
                yield 'OL009', offset + m.start(1)
        for m in LIKE.finditer(clause):
            value = source.text[offset+m.start('value'):offset+m.end('value')]
            if len(value) >= 3 and value.startswith(("'%", "'_")) and value.endswith("'"):
                yield 'OL011', offset + m.start('like')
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
        for m in NUMBER.finditer(clause):
            if m['qual'] and m['qual'].upper() != alias:
                continue
            field = catalog.get((owner, table, m['col'].upper()))
            if field and field.data_type.upper() in ('VARCHAR2', 'NVARCHAR2', 'CHAR', 'NCHAR'):
                yield 'OL010', offset + m.start('op')
