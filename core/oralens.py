"""Offline Oracle SQL review. This prototype scans tokens, not a full grammar."""
import argparse
from datetime import date
import csv
import re
from pathlib import Path
from typing import NamedTuple


class Finding(NamedTuple):
    code: str
    line: int
    column: int
    message: str


TOKEN = re.compile(
    r"""--[^\r\n]*|/\*.*?(?:\*/|\Z)|n?q'(?P<delimiter>\S)|"""
    r"""'(?:''|[^'])*(?:'|\Z)|"(?:""|[^"])*(?:"|\Z)|"""
    r""":[\w$#]+|[\w$#]+|[();,]""", re.I | re.S)
STOP = set("GROUP ORDER HAVING UNION INTERSECT MINUS FETCH OFFSET CONNECT START MODEL QUALIFY FOR RETURNING".split())


def tokens(sql):
    pos = 0
    while True:
        m = TOKEN.search(sql, pos)
        if not m:
            return
        pos = m.end()
        d = m['delimiter']
        if d:
            end = sql.find(dict(zip('[({<', '])}>')).get(d, d) + "'", pos)
            if end < 0:
                return
            pos = end + 2
        yield sql[m.start():pos], m.start()


IDENT = r'[A-Z][A-Z0-9_$#]*'
NOT_IN = re.compile(
    rf'(?<![\w$#])NOT\s+IN\s*\(\s*SELECT\s+(?:DISTINCT\s+)?'
    rf'(?:(?P<qual>{IDENT})\s*\.\s*)?(?P<col>{IDENT})\s+FROM\s+'
    rf'(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})'
    rf'(?:\s+(?P<alias>{IDENT}))?\s*\)', re.I | re.ASCII)


def mask_literals(sql, keep_days=False):
    """Preserve offsets and keep strings from acting as SQL tokens."""
    parts = []
    pos = 0
    for word, start in tokens(sql):
        if word.startswith(('--', '/*', "'", '"')) or re.match(r"N?Q'", word, re.I):
            if keep_days and re.fullmatch(r"'\d{4}-\d{2}-\d{2}'", word):
                continue
            parts.append(sql[pos:start])
            parts.append((' ' if word.startswith(('--', '/*')) else '?') * len(word))
            pos = start + len(word)
    return ''.join(parts) + sql[pos:]


def nullable_not_in(sql, catalog):
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    masked = mask_literals(sql)
    for match in NOT_IN.finditer(masked):
        qual, col, owner, table, alias = (x.upper() if x else None for x in match.groups())
        if qual and qual != (alias or table):
            continue
        if not owner:
            candidates = owners.get(table, set())
            if len(candidates) != 1:
                continue
            owner = next(iter(candidates))
        field = catalog.get((owner, table, col))
        if field and field.nullable:
            offset = match.start()
            yield Finding('OL002', sql.count('\n', 0, offset) + 1,
                          offset - sql.rfind('\n', 0, offset),
                          f'{owner}.{table}.{col} is nullable. A NULL in the subquery '
                          'can prevent NOT IN from being TRUE. Check whether to filter '
                          'out NULLs or use NOT EXISTS after reviewing outer NULLs.')


DAY = r"DATE\s*'(\d{4}-\d{2}-\d{2})'"
DATE_RANGE = re.compile(
    rf'(?<![\w$#.:])(?:{IDENT}\s*\.\s*)*{IDENT}\s+'
    rf'(?P<op>BETWEEN)\s+{DAY}\s+AND\s+{DAY}'
    r'(?=\s*(?:$|[);,]|(?:AND|OR|ORDER|GROUP|HAVING|UNION|FETCH|THEN|ELSE|END)\b))',
    re.I | re.ASCII)


def midnight_ranges(sql):
    """Flag simple inclusive ranges ending at midnight."""
    masked = mask_literals(sql, keep_days=True)
    for match in DATE_RANGE.finditer(masked):
        if match[0].split()[0].upper() == 'NOT':
            continue
        try:
            start, end = map(date.fromisoformat, match.group(2, 3))
        except ValueError:
            continue
        if start > end:
            continue
        offset = match.start('op')
        yield Finding('OL003', sql.count('\n', 0, offset) + 1,
                      offset - sql.rfind('\n', 0, offset),
                      f'BETWEEN ends at {end} 00:00:00. If the column stores time, '
                      'later rows that day are excluded. For whole days, use >= '
                      'the start and < the following midnight.')


LEFT_JOIN = re.compile(
    rf'\bLEFT\s+(?:OUTER\s+)?JOIN\s+(?:{IDENT}\s*\.\s*)?'
    rf'(?P<table>{IDENT})(?:\s+(?P<alias>(?!ON\b){IDENT}))?\s+ON\b',
    re.I | re.ASCII)
REQUIRED_RIGHT = re.compile(
    rf'(?:^|\bAND\s+)(?P<alias>{IDENT})\s*\.\s*{IDENT}\s*'
    r'(?:[=<>]|!=|(?:NOT\s+)?(?:LIKE|IN|BETWEEN)\b|IS\s+NOT\s+NULL\b)',
    re.I | re.ASCII)
CLAUSE_END = re.compile(r'\b(?:GROUP\s+BY|ORDER\s+BY|HAVING|FETCH|OFFSET|FOR\s+UPDATE)\b', re.I)


def left_join_filters(sql):
    """Review flat SELECT statements with conjunctive WHERE filters."""
    for statement in re.finditer(r'[^;]+', mask_literals(sql)):
        query = statement[0]
        if len(re.findall(r'\bSELECT\b', query, re.I)) != 1:
            continue
        where = re.search(r'\bWHERE\s*', query, re.I)
        if not where:
            continue
        joins = { (m['alias'] or m['table']).upper()
                  for m in LEFT_JOIN.finditer(query[:where.start()]) }
        if not joins:
            continue
        filters = CLAUSE_END.split(query[where.end():], 1)[0]
        if re.search(r'\b(?:OR|CASE)\b', filters, re.I):
            continue
        for match in REQUIRED_RIGHT.finditer(filters):
            alias = match['alias'].upper()
            if alias not in joins:
                continue
            offset = statement.start() + where.end() + match.start('alias')
            yield Finding('OL004', sql.count('\n', 0, offset) + 1,
                          offset - sql.rfind('\n', 0, offset),
                          f'WHERE rejects unmatched rows from LEFT JOIN {alias}. '
                          'If all left rows must survive, consider moving this '
                          'filter into ON.')


PREDICATE_TOKEN = re.compile(r':[\w$#]+|[\w$#]+|<>|!=|<=|>=|:=|=>|\S')


def null_comparisons(sql):
    """Check direct NULL operands in SQL predicates, keeping SET out of scope."""
    masked = mask_literals(sql)
    stack = []
    active = False
    previous = ''
    matches = iter(PREDICATE_TOKEN.finditer(masked))
    current = next(matches, None)
    while current:
        following = next(matches, None)
        word = current[0].upper()
        if word == ';':
            stack.clear()
            active = False
        elif word == '(':
            stack.append(active)
        elif word == ')':
            active = stack.pop() if stack else False
        elif word in ('WHERE', 'ON', 'HAVING'):
            active = True
        elif word in ('SET', 'SELECT', 'FROM', 'RETURNING', 'ORDER', 'GROUP', 'VALUES'):
            active = False
        elif active and word in ('=', '<>', '!='):
            right = following and following[0].upper() == 'NULL'
            if previous == 'NULL' or right:
                offset = current.start()
                test = 'IS NULL' if word == '=' else 'IS NOT NULL'
                yield Finding('OL005', sql.count('\n', 0, offset) + 1,
                              offset - sql.rfind('\n', 0, offset),
                              f'Comparison with NULL evaluates to UNKNOWN. '
                              f'For a null check, use {test}.')
        previous = word
        current = following


def analyze(sql: str, catalog=None):
    """Return one-based findings, optionally using an Oracle column catalog."""
    findings = []
    # Each parenthesis level tracks WHERE scope, first operator and BETWEEN.
    stack = []
    active, first, between = False, None, False
    case_depth = 0
    for word, offset in tokens(sql):
        word = word.upper()
        if word == ';':
            stack.clear()
            active, first, between, case_depth = False, None, False, 0
        elif word == 'CASE':
            case_depth += 1
        elif case_depth:
            case_depth -= int(word == 'END')
        elif word == '(':
            stack.append((active, first, between))
            first, between = None, False
        elif word == ')' and stack:
            active, first, between = stack.pop()
        elif word == 'WHERE' or word == 'SELECT' or word in STOP:
            active, first, between = word == 'WHERE', None, False
        elif active and word == 'BETWEEN':
            between = True
        elif active and word == 'AND' and between:
            between = False
        elif active and word in ('AND', 'OR'):
            if first is None:
                first = word
            elif first != word and first != 'reported':
                findings.append(Finding(
                    'OL001', sql.count('\n', 0, offset) + 1,
                    offset - sql.rfind('\n', 0, offset),
                    'AND binds more tightly than OR. Check which filters '
                    'apply to each branch and group them explicitly.'))
                first = 'reported'
    findings.extend(midnight_ranges(sql))
    findings.extend(left_join_filters(sql))
    findings.extend(null_comparisons(sql))
    if catalog:
        findings.extend(nullable_not_in(sql, catalog))
    return sorted(findings, key=lambda x: (x.line, x.column))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--metadata', type=Path, help='Oracle column export (.csv or .xlsx)')
    args = parser.parse_args()
    try:
        catalog = None
        if args.metadata:
            if __package__:
                from .metadata import load_metadata
            else:
                from metadata import load_metadata
            catalog = load_metadata(args.metadata)
        results = analyze(args.file.read_text(encoding='utf-8-sig'), catalog)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    for item in results:
        print(f'{item.line}:{item.column} {item.code} {item.message}')
    if not results:
        rules = 'OL001/OL002/OL003/OL004/OL005' if catalog else 'OL001/OL003/OL004/OL005'
        print(f'No {rules} warnings. SQL validity was not checked.')
