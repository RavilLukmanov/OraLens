"""Offline Oracle SQL review. This prototype scans tokens, not a full grammar."""
import argparse
if __package__:
    from . import plsql
    from .performance import hints, MESSAGES
else:
    import plsql
    from performance import hints, MESSAGES
from bisect import bisect_right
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
            pos = len(sql) if end < 0 else end + 2
        yield sql[m.start():pos], m.start()


IDENT = r'[A-Z][A-Z0-9_$#]*'
NOT_IN = re.compile(
    rf'(?<![\w$#])NOT\s+IN\s*\(\s*SELECT\s+(?:DISTINCT\s+)?'
    rf'(?:(?P<qual>{IDENT})\s*\.\s*)?(?P<col>{IDENT})\s+FROM\s+'
    rf'(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})'
    rf'(?:\s+(?P<alias>{IDENT}))?\s*\)', re.I | re.ASCII)


class Source:
    """One position index and two length-preserving views per review."""

    def __init__(self, sql):
        self.text = sql
        self.starts = [0] + [m.end() for m in re.finditer(r'\n', sql)]
        masked, dates = [], []
        pos = 0
        for word, start in tokens(sql):
            comment = word.startswith(('--', '/*'))
            if not (comment or word.startswith(("'", '"')) or word[:2].upper() == "Q'" or word[:3].upper() == "NQ'"):
                continue
            gap = sql[pos:start]
            blank = (' ' if comment else '?') * len(word)
            masked.extend((gap, blank))
            dates.extend((gap, word if re.fullmatch(r"'(?:\d{4}-\d{2}-\d{2}|\d{2}[./-]\d{2}[./-]\d{4}|YYYY-MM-DD|DD[./-]MM[./-](?:YYYY|RRRR))'", word, re.I) else blank))
            pos = start + len(word)
        masked.append(sql[pos:])
        dates.append(sql[pos:])
        self.masked = ''.join(masked)
        self.dates = ''.join(dates)

    def location(self, offset):
        line = bisect_right(self.starts, offset)
        return line, offset - self.starts[line - 1] + 1


def mask_literals(sql, keep_days=False):
    source = Source(sql)
    return source.dates if keep_days else source.masked


SCOPE_TOKEN = re.compile(r':[\w$#]+|[\w$#]+|[()]')
CTE_HEADER = re.compile(
    rf'\s*({IDENT})\s*(?:\(\s*{IDENT}(?:\s*,\s*{IDENT})*\s*\)\s*)?AS\s*\(',
    re.I | re.ASCII)
CTE_NEXT = re.compile(r'\s*(,|SEARCH\b|CYCLE\b)', re.I)


def catalog_references(query, pattern=NOT_IN):
    """Stream table references with lexical WITH visibility."""
    matches = pattern.finditer(query)
    if not re.search(r'\bWITH\b', query, re.I):
        yield from matches
        return

    # Each parenthesis owns its declarations. Count repeated names so
    # closing an inner scope restores any identically named outer CTE.
    frames = [([], False)]
    visible = {}
    body_start = None
    stream = iter(SCOPE_TOKEN.finditer(query))
    token = next(stream, None)
    for match in matches:
        while token and token.start() < match.start():
            word = token[0].upper()
            header_at = None
            if word == 'WITH':
                header_at = token.end()
            elif word == '(':
                frames.append(([], token.start() == body_start))
            elif word == ')' and len(frames) > 1:
                names, is_body = frames.pop()
                for name in names:
                    visible[name] -= 1
                if is_body:
                    tail = CTE_NEXT.match(query, token.end())
                    if tail:
                        header_at = tail.end() if tail[1] == ',' else tail.start()
            if header_at is not None:
                header = CTE_HEADER.match(query, header_at)
                # Unknown declarations hide all unqualified names locally.
                name = header[1].upper() if header else None
                body_start = header.end() - 1 if header else None
                frames[-1][0].append(name)
                visible[name] = visible.get(name, 0) + 1
            token = next(stream, None)
        if match['owner'] or not (visible.get(None) or visible.get(match['table'].upper())):
            yield match


def nullable_not_in(source, catalog):
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        query = statement[0]
        if not NOT_IN.search(query):
            continue
        for match in catalog_references(query):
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
                offset = statement.start() + match.start()
                yield Finding('OL002', *source.location(offset),
                              f'{owner}.{table}.{col} is nullable. A NULL in the subquery '
                              'can prevent NOT IN from being TRUE. Check whether to filter '
                              'out NULLs or use NOT EXISTS after reviewing outer NULLs.')


DAY = (r"(?:DATE\s*'\d{4}-\d{2}-\d{2}'|"
       r"TO_DATE\s*\(\s*'[\d./-]{10}'\s*,\s*'[DMYR./-]{10}'\s*\))")
DATE_RANGE = re.compile(
    rf'(?<![\w$#.:])(?:{IDENT}\s*\.\s*)*{IDENT}'
    rf'(?:(?:\s+(?P<op>BETWEEN)\s+(?P<start>{DAY})\s+AND\s+)|\s*(?P<le><=)\s*)'
    rf'(?P<end>{DAY})'
    r'(?=\s*(?:$|[);,]|(?:AND|OR|ORDER|GROUP|HAVING|UNION|FETCH|THEN|ELSE|END)\b))',
    re.I | re.ASCII)


def calendar_day(expr):
    parts = expr.upper().split("'")
    value = parts[1]
    if len(parts) == 3 or parts[3] == 'YYYY-MM-DD':
        return date.fromisoformat(value)
    sep = value[2]
    if sep not in './-' or value[5] != sep or parts[3] not in (
            f'DD{sep}MM{sep}YYYY', f'DD{sep}MM{sep}RRRR'):
        raise ValueError('Unsupported date format')
    return date(int(value[6:]), int(value[3:5]), int(value[:2]))


def midnight_ranges(source):
    """Flag simple inclusive ranges ending at midnight."""
    masked = source.dates
    if "'" not in masked:
        return
    for match in DATE_RANGE.finditer(masked):
        if match[0].split()[0].upper() == 'NOT':
            continue
        try:
            end = calendar_day(match['end'])
            start = calendar_day(match['start']) if match['start'] else end
        except ValueError:
            continue
        if start > end:
            continue
        offset = match.start('op' if match['op'] else 'le')
        yield Finding('OL003', *source.location(offset),
                      f'Inclusive upper bound is {end} 00:00:00. If the column stores time, '
                      'later rows that day are excluded. For whole days, use >= '
                      'the start and < the following midnight.')


LEFT_JOIN = re.compile(
    rf'\bLEFT\s+(?:OUTER\s+)?JOIN\s+(?:{IDENT}\s*\.\s*)?'
    rf'(?P<table>{IDENT})(?:\s+(?P<alias>(?!ON\b){IDENT}))?\s+ON\b',
    re.I | re.ASCII)
REQUIRED_RIGHT = re.compile(
    rf'(?:^|\bAND\s+)(?P<alias>{IDENT})\s*\.\s*{IDENT}\s*'
    r'(?P<op><>|!=|<=|>=|[=<>]|(?:NOT\s+)?(?:LIKE|IN|BETWEEN)\b|IS\s+NOT\s+NULL\b)',
    re.I | re.ASCII)
MARKED_OPERAND = re.compile(rf'\s*{IDENT}\s*\.\s*{IDENT}\s*\(\s*\+\s*\)', re.I)
CLAUSE_END = re.compile(r'\b(?:GROUP\s+BY|ORDER\s+BY|HAVING|FETCH|OFFSET|FOR\s+UPDATE)\b', re.I)


def left_join_filters(source):
    """Review flat SELECT statements with conjunctive WHERE filters."""
    for statement in re.finditer(r'[^;]+', source.masked):
        query = statement[0]
        if len(re.findall(r'\bSELECT\b', query, re.I)) != 1:
            continue
        where = re.search(r'\bWHERE\s*', query, re.I)
        if not where:
            continue
        joins = { (m['alias'] or m['table']).upper()
                  for m in LEFT_JOIN.finditer(query[:where.start()]) }
        filters = CLAUSE_END.split(query[where.end():], 1)[0]
        legacy = {m[1].upper() for m in re.finditer(
            rf'(?<![\w$#.:])({IDENT})\s*\.\s*{IDENT}\s*\(\s*\+\s*\)', filters, re.I)}
        if not joins and not legacy:
            continue
        if re.search(r'\b(?:OR|CASE)\b', filters, re.I):
            continue
        for match in REQUIRED_RIGHT.finditer(filters):
            alias = match['alias'].upper()
            if alias not in joins and alias not in legacy:
                continue
            if MARKED_OPERAND.match(filters, match.end()):
                continue
            if match['op'] in ('=', '<>', '!=') and DIRECT_NULL.match(filters, match.end()):
                continue  # OL005 is the actionable finding here.
            offset = statement.start() + where.end() + match.start('alias')
            if alias in legacy:
                yield Finding('OL004', *source.location(offset),
                              f'Filter on {alias} can discard unmatched (+) rows. Review the join and filter together.')
                continue
            yield Finding('OL004', *source.location(offset),
                          f'WHERE rejects unmatched rows from LEFT JOIN {alias}. '
                          'If all left rows must survive, consider moving this '
                          'filter into ON.')


PREDICATE_TOKEN = re.compile(r':[\w$#]+|[\w$#]+|<>|!=|<=|>=|:=|=>|\|\||\S')


DIRECT_NULL = re.compile(r'\s*(?:NULL(?![\w$#])|\(\s*NULL\s*\))(?!\s*(?:\|\||[+*/-]))', re.I)


def null_comparisons(source):
    """Check direct NULL operands in SQL predicates, keeping SET out of scope."""
    masked = source.masked
    stack = []
    active = False
    previous = ''
    before_previous = ''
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
        elif word in ('WHERE', 'ON', 'HAVING', 'ELSIF') or (word == 'IF' and previous != 'END'):
            active = True
        elif word in ('THEN', 'SET', 'SELECT', 'FROM', 'RETURNING', 'ORDER', 'GROUP', 'VALUES'):
            active = False
        elif active and word in ('=', '<>', '!='):
            right = DIRECT_NULL.match(masked, current.end())
            left = previous == 'NULL' and before_previous not in ('||', '+', '-', '*', '/')
            if left or right:
                offset = current.start()
                test = 'IS NULL' if word == '=' else 'IS NOT NULL'
                yield Finding('OL005', *source.location(offset),
                              f'Comparison with NULL evaluates to UNKNOWN. '
                              f'For a null check, use {test}.')
        before_previous = previous
        previous = word
        current = following


def analyze(sql: str, catalog=None):
    """Return one-based findings, optionally using an Oracle column catalog."""
    return analyze_source(Source(sql), catalog)


RULES = ('OL001', 'OL002', 'OL003', 'OL004', 'OL005', 'OL006', 'OL007', 'OL008') + tuple(MESSAGES) + tuple(plsql.MESSAGES)
BASIC_RULES = tuple(code for code in RULES if code not in ('OL002', 'OL006', 'OL007', 'OL008', 'OL010'))
COLUMN_MESSAGES = {
    'OL006': '{} was not found in the loaded columns for this source. Verify the spelling and catalog coverage.',
    'OL007': '{} occurs in multiple sources. Qualify the column with a table alias.',
    'OL008': '{} uses a qualifier not declared in this query block. Check the FROM and JOIN aliases.',
}


def analyze_source(source, catalog=None, references=None):
    sql = source.text
    findings = []
    # Each parenthesis level tracks WHERE scope, first operator and BETWEEN.
    stack = []
    active, first, between = False, None, False
    cases = []
    for word, offset in tokens(sql):
        word = word.upper()
        if word == ';':
            stack.clear()
            active, first, between = False, None, False
            cases.clear()
        elif word == 'CASE':
            cases.append((active, first, between, len(stack)))
            active, first, between = False, None, False
        elif cases and word == 'END':
            active, first, between, _ = cases.pop()
        elif cases and word in ('WHEN', 'THEN', 'ELSE') and len(stack) == cases[-1][3]:
            active, first, between = word == 'WHEN', None, False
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
                    'OL001', *source.location(offset),
                    'AND binds more tightly than OR. Check which filters '
                    'apply to each branch and group them explicitly.'))
                first = 'reported'
    for code, position in plsql.hints(source):
        findings.append(Finding(code, *source.location(position), plsql.MESSAGES[code]))
    for code, position in hints(source, catalog):
        findings.append(Finding(code, *source.location(position), MESSAGES[code]))
    findings.extend(midnight_ranges(source))
    findings.extend(left_join_filters(source))
    findings.extend(null_comparisons(source))
    if catalog:
        findings.extend(nullable_not_in(source, catalog))
        if __package__:
            from .aliases import column_sources
        else:
            from aliases import column_sources
        for ref in column_sources(source, catalog):
            code = ref.pop('issue')
            if references is not None and len(references) < 501:
                references.append(ref)
            if code:
                findings.append(Finding(code, ref['line'], ref['column'],
                                        COLUMN_MESSAGES[code].format(ref['reference'])))
    return sorted(findings, key=lambda x: (x.line, x.column))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--encoding', choices=('utf-8-sig', 'utf-8', 'cp1251'), default='utf-8-sig',
                        help='SQL file encoding (default UTF-8 with optional BOM)')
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
        results = analyze(args.file.read_text(encoding=args.encoding), catalog)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    for item in results:
        print(f'{item.line}:{item.column} {item.code} {item.message}')
    if not results:
        rules = '/'.join(RULES if catalog else BASIC_RULES)
        print(f'No {rules} warnings. SQL validity was not checked.')
