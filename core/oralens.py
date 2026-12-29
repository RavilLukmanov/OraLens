"""Offline Oracle SQL review. This prototype scans tokens, not a full grammar."""
import argparse
if __package__:
    from . import plsql, dynamic_sql
    from .performance import hints, MESSAGES
else:
    import plsql, dynamic_sql
    from performance import hints, MESSAGES
from bisect import bisect_right
from datetime import date
import csv
import re
if __package__:
    from . import constraints, dml, logic_tree, oracle_lexer, outer_join
else:
    import constraints, dml, logic_tree, oracle_lexer, outer_join
from pathlib import Path
from typing import NamedTuple


class Finding(NamedTuple):
    code: str
    line: int
    column: int
    message: str




IDENT = r'[A-Z][A-Z0-9_$#]*'
NOT_IN = re.compile(
    rf'(?<![\w$#])NOT\s+IN\s*\(\s*SELECT\s+(?:DISTINCT\s+)?'
    rf'(?:(?P<qual>{IDENT})\s*\.\s*)?(?P<col>{IDENT})\s+FROM\s+'
    rf'(?:(?P<owner>{IDENT})\s*\.\s*)?(?P<table>{IDENT})'
    rf'(?:\s+(?P<alias>(?!WHERE\b){IDENT}))?\s*'
    rf'(?:(?P<where>WHERE)\b|\))', re.I | re.ASCII)


class Source:
    """One position index and two length-preserving views per review."""

    def __init__(self, sql):
        self.text = sql
        self.starts = [0] + [m.end() for m in re.finditer(r'\n', sql)]
        masked, dates = [], []
        pos = 0
        for kind, start, end in oracle_lexer.protected(sql):
            comment = kind == 'comment'
            word = sql[start:end]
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
    stream = iter(oracle_lexer.SCOPE.finditer(query))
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


# Inspect the actual projected column and complete lexical WHERE tree.
# Unsupported expressions remain unknown. A nested query is never a guard.
SIMPLE_PROOF_VALUE = re.compile(r'(?:[:][\w$#]+|[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:E[+-]?\d+)?)', re.I | re.ASCII)


def nullable_filter(where, alias, column):
    """Report a possible NULL only for a supported path, not an unknown proof."""
    if where is None:
        return True
    outer = next((c for c in logic_tree.conditions('WHERE ' + where) if c.offset == 0), None)
    if not outer:
        return False
    def projected(node):
        name = constraints.column(node)
        return name in (column, alias + '.' + column)
    def simple(node):
        if constraints.column(node):
            return True
        parts = constraints.parts(node)
        return (all(not x.children for x in parts) and
                (bool(SIMPLE_PROOF_VALUE.fullmatch(''.join(x.kind for x in parts))) or
                 (len(parts) == 1 and (parts[0].kind.startswith('?') or parts[0].kind == 'NULL'))))
    def proof_value(node):
        parts = constraints.parts(node)
        return all(not x.children for x in parts) and bool(SIMPLE_PROOF_VALUE.fullmatch(''.join(x.kind for x in parts)))
    def nvl_projected(node):
        parts = constraints.parts(node)
        if len(parts) != 2 or parts[0].kind != 'NVL' or parts[1].kind != 'GROUP' or not parts[1].children:
            return None
        args = constraints.parts(parts[1].children[0])
        comma = next((i for i, t in enumerate(args) if t.kind == ','), -1)
        if comma < 1:
            return None
        left = logic_tree.operand(args[:comma])
        right = logic_tree.operand(args[comma+1:]) if comma+1 < len(args) else None
        return right if projected(left) and right is not None and proof_value(right) else None
    # True = may admit the projected NULL, False = proven non-TRUE, None = unknown.
    todo, values = [(outer.root, False)], []
    while todo:
        node, visited = todo.pop(); node = constraints.unwrap(node)
        if node.kind in ('AND', 'OR') and node.children:
            if not visited:
                todo.append((node, True));todo.extend((ch, False) for ch in reversed(node.children));continue
            right, left = values.pop(), values.pop()
            if node.kind == 'AND':
                values.append(False if False in (left,right) else True if left is right is True else None)
            else:
                values.append(True if True in (left,right) else False if left is right is False else None)
        elif node.kind == 'EXISTS':
            values.append(True)  # could be true for a NULL; never inspect its inner query
        elif node.kind in ('IS','IS NOT') and len(node.children)==2 and constraints.unwrap(node.children[1]).kind=='NULL':
            lhs = node.children[0]
            values.append(not (projected(lhs) and node.kind=='IS NOT') if constraints.column(lhs) else None)
        elif node.kind in ('=','<>','!=','<','>','<=','>=') and len(node.children)==2:
            left,right=node.children
            if (projected(left) and proof_value(right)) or (projected(right) and proof_value(left)):
                values.append(False)
            else:
                fallback = nvl_projected(left) if proof_value(right) else None
                other = right
                if fallback is None and proof_value(left):
                    fallback, other = nvl_projected(right), left
                # A known equal fallback may satisfy the predicate even for NULL.
                # Other functions and unproved projected-column comparisons stay unknown.
                if fallback is not None and node.kind == '=' and constraints.parts(fallback) and ''.join(x.kind for x in constraints.parts(fallback)) == ''.join(x.kind for x in constraints.parts(other)):
                    values.append(True)
                elif projected(left) or projected(right):
                    values.append(None)
                else:
                    values.append(True if simple(left) and simple(right) else None)
        else:
            values.append(None)
    return values == [True]


def nullable_not_in(source, catalog):
    owners = {}
    for owner, table, _ in catalog:
        owners.setdefault(table, set()).add(owner)
    for statement in re.finditer(r'[^;]+', source.masked):
        query = statement[0]
        if not NOT_IN.search(query):
            continue
        for match in catalog_references(query):
            qual, col, owner, table, alias = (match[k].upper() if match[k] else None for k in ('qual', 'col', 'owner', 'table', 'alias'))
            if qual and qual != (alias or table):
                continue
            where = None
            if match['where']:
                depth, end = 0, None
                for count, token in enumerate(oracle_lexer.MASKED.finditer(query, match.end())):
                    if count >= 2048:
                        break  # bound work per candidate WHERE
                    word = token[0].upper()
                    if word == '(':
                        depth += 1
                    elif word == ')':
                        if not depth:
                            end = token.start(); break
                        depth -= 1
                    elif not depth and (word in logic_tree.STOP or word in logic_tree.START or word == ','):
                        break
                if end is None:
                    continue
                where = query[match.end():end]
            if not nullable_filter(where, alias or table, col):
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


def analyze(sql: str, catalog=None):
    """Return one-based findings, optionally using an Oracle column catalog."""
    return analyze_source(Source(sql), catalog)


RULES = tuple(sorted(('OL001', 'OL002', 'OL003', 'OL004', 'OL005', 'OL006', 'OL007', 'OL008') + tuple(MESSAGES) + tuple(plsql.MESSAGES) + tuple(constraints.MESSAGES) + tuple(dml.MESSAGES)))
BASIC_RULES = tuple(code for code in RULES if code not in ('OL002', 'OL006', 'OL007', 'OL008', 'OL010'))
COLUMN_MESSAGES = {
    'OL006': '{} was not found in the loaded columns for this source. Verify the spelling and catalog coverage.',
    'OL007': '{} occurs in multiple sources. Qualify the column with a table alias.',
    'OL008': '{} uses a qualifier not declared in this query block. Check the FROM and JOIN aliases.',
}


def analyze_source(source, catalog=None, references=None, outputs=None, dynamic=None, *, scan_dynamic=True):
    findings = []
    join_scopes = outer_join.scopes(source.masked)
    for condition in logic_tree.conditions(source.masked):
        for code, offset, test in logic_tree.issues(condition, source.dates):
            if code in constraints.MESSAGES:
                message = constraints.MESSAGES[code]
            elif code == 'OL001':
                message = ('AND binds more tightly than OR. Check which filters '
                           'apply to each branch and group them explicitly.')
            else:
                message = ('Comparison with NULL evaluates to UNKNOWN. ' +
                           (f'For a null check, use {test}.' if test else 'Use an explicit IS NULL / IS NOT NULL check if intended.'))
            findings.append(Finding(code, *source.location(offset), message))
        if condition.clause == 'WHERE':
            for offset, message in outer_join.filters(join_scopes.get(condition.offset), condition.root):
                findings.append(Finding('OL004', *source.location(offset), message))
    for code, position in dml.hints(source):
        findings.append(Finding(code, *source.location(position), dml.MESSAGES[code]))
    for code, position in plsql.hints(source):
        findings.append(Finding(code, *source.location(position), plsql.review_message(code, source.masked, position)))
    comparisons = {}
    for code, position in hints(source, catalog, comparisons):
        message = MESSAGES[code]
        if code == 'OL010' and position in comparisons:
            message = comparisons.pop(position) + '. ' + message + (
                ' Compare identifiers as text if leading zeros matter. '
                'For numeric values verify the source format and decimal separator.')
        findings.append(Finding(code, *source.location(position), message))
    findings.extend(midnight_ranges(source))
    if catalog:
        findings.extend(nullable_not_in(source, catalog))
        if __package__:
            from .aliases import column_sources
        else:
            from aliases import column_sources
        for ref in column_sources(source, catalog, outputs):
            code = ref.pop('issue')
            if references is not None and len(references) < 501:
                references.append(ref)
            if code:
                findings.append(Finding(code, ref['line'], ref['column'],
                                        COLUMN_MESSAGES[code].format(ref['reference'])))
    if scan_dynamic:
        findings.extend(dynamic_sql.review_sites(source, catalog, analyze_source, dynamic))
    return sorted(findings, key=lambda x: (x.line, x.column))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path)
    parser.add_argument('--encoding', choices=('utf-8-sig', 'utf-8', 'cp1251'), default='utf-8-sig',
                        help='SQL file encoding (default UTF-8 with optional BOM)')
    parser.add_argument('--metadata', type=Path, help='Oracle column export (.csv or .xlsx)')
    parser.add_argument('--fail-on-findings', action='store_true',
                        help='exit with status 1 when findings are present (default advisory)')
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
    return int(args.fail_on_findings and bool(results))


if __name__ == '__main__':
    raise SystemExit(main())
