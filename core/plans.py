"""Read one plain-text DBMS_XPLAN operation table per input."""
from collections import Counter
import re

SAMPLE_A = """Plan hash value: 100001

----------------------------------------------------------------------------------------------------------------------
| Id  | Operation                    | Name         | Starts | E-Rows | A-Rows | Buffers |      A-Time | Cost (%CPU) |
----------------------------------------------------------------------------------------------------------------------
|   0 | SELECT STATEMENT             |              |      1 |        |    800 |    4820 | 00:00:00.12 |             |
|   1 |  NESTED LOOPS                |              |      1 |     40 |    800 |    4820 | 00:00:00.12 |     180 (1) |
|*  2 |   TABLE ACCESS FULL          | AUTHORS      |      1 |     40 |     40 |      20 | 00:00:00.01 |       8 (0) |
|   3 |   TABLE ACCESS BY INDEX ROWID| BOOKS        |     40 |      1 |    800 |    4800 | 00:00:00.11 |       4 (0) |
|*  4 |    INDEX RANGE SCAN          | BOOKS_AUTHOR |     40 |      1 |    800 |      80 | 00:00:00.02 |       2 (0) |
----------------------------------------------------------------------------------------------------------------------"""

SAMPLE_B = """Plan hash value: 100002

--------------------------------------------------------------------------------------------------------
| Id  | Operation           | Name    | Starts | E-Rows | A-Rows | Buffers |      A-Time | Cost (%CPU) |
--------------------------------------------------------------------------------------------------------
|   0 | SELECT STATEMENT    |         |      1 |        |    800 |     420 | 00:00:00.06 |             |
|*  1 |  HASH JOIN          |         |      1 |    750 |    800 |     420 | 00:00:00.06 |     120 (2) |
|   2 |   TABLE ACCESS FULL | AUTHORS |      1 |     40 |     40 |      20 | 00:00:00.01 |       8 (0) |
|   3 |   TABLE ACCESS FULL | BOOKS   |      1 |    750 |    800 |     400 | 00:00:00.04 |     110 (1) |
--------------------------------------------------------------------------------------------------------"""

NUMBER = re.compile(r'(\d{1,15}(?:\.\d{1,6})?)\s*([KMGTP]?)', re.I)
HEADER = re.compile(r'^\s*\|\s*Id\s*\|\s*Operation\s*\|', re.I)
HASH = re.compile(r'^\s*Plan hash value:\s*(\d{1,20})\s*$', re.I)
STEP = re.compile(r'([*\- ]*)(\d{1,8})')


def number(value):
    match = NUMBER.fullmatch(value.strip())
    if not match:
        return None
    scale = ' KMGTP'.find(match[2].upper()) if match[2] else 0
    return float(match[1]) * 1000 ** scale


def category(operation):
    if re.match(r'TABLE ACCESS (?:STORAGE |INMEMORY )?FULL\b', operation):
        return 'Full scan'
    for name in ('NESTED LOOPS', 'HASH JOIN', 'MERGE JOIN'):
        if operation.startswith(name):
            return name.title()
    return ''


def parse_plan(text):
    if not isinstance(text, str) or len(text) > 1_000_000:
        raise ValueError('Use plain text up to one million characters per plan.')
    columns = None
    rows, stack, ids = [], [], set()
    plan_hash = None
    finished = False
    flat = False
    for line in text.lstrip('\ufeff').splitlines():
        if HEADER.match(line):
            if columns:
                raise ValueError('Paste only one plan in each field.')
            columns = [s.strip().upper() for s in line.strip().strip('|').split('|')]
            if len(set(columns)) != len(columns):
                raise ValueError('Duplicate column names. Copy the original plan header.')
            continue
        if columns is None:
            match = HASH.match(line)
            if match:
                plan_hash = match[1]
            continue
        if finished and re.match(r'^\s*\|[* \-]*\d+\s*\|', line):
            raise ValueError('Interrupted operation table. Copy the full plan without page breaks.')
        if finished or not line.strip():
            continue
        if not line.strip().startswith('|'):
            if rows:
                finished = True
            continue
        cells = line.strip()[1:].removesuffix('|').split('|')
        if len(cells) != len(columns):
            raise ValueError('Broken plan row. Copy the full table without wrapping.')
        fields = dict(zip(columns, cells))
        step = STEP.fullmatch(fields['ID'].strip())
        op = fields['OPERATION'].expandtabs(8)
        if not step or not op.strip() or len(op) > 512:
            raise ValueError('Invalid operation row. Preserve the Id and Operation columns.')
        key = int(step[2])
        if key in ids or len(rows) >= 1000:
            raise ValueError('Use a single plan with unique IDs and up to 1,000 operations.')
        ids.add(key)
        indent = len(op) - len(op.lstrip())
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if rows and not stack:
            flat = True
        op = ' '.join(op.upper().split())
        values = {k: fields.get(k, '').strip() for k in ('STARTS', 'A-ROWS', 'BUFFERS', 'NAME', 'A-TIME')}
        estimate = fields.get('E-ROWS', fields.get('ROWS', '')).strip()
        starts, actual, est = map(number, [values['STARTS'], values['A-ROWS'], estimate])
        inactive = '-' in step[1]
        expected = est * starts if not inactive and starts and est is not None else None
        ratio = actual / expected if expected and actual is not None else None
        rows.append(dict(id=key, op=op, name=values['NAME'], depth=len(stack),
                         parent=stack[-1][1] if stack else None, category=category(op),
                         inactive=inactive, starts=values['STARTS'], estimate=estimate,
                         actual=values['A-ROWS'], buffers=values['BUFFERS'], elapsed=values['A-TIME'],
                         cost=next((v.strip() for k,v in fields.items() if k.startswith('COST')), ''),
                         expected=expected, ratio=ratio))
        stack.append((indent, key))
    if not rows:
        raise ValueError('Paste a DBMS_XPLAN table starting with | Id | Operation |.')
    if flat:
        for row in rows:
            row.update(depth=0, parent=None)
    return dict(rows=rows, hash=plan_hash, flat=flat,
                scans=sum(r['category'] == 'Full scan' and not r['inactive'] for r in rows),
                joins=sum(r['category'] not in ('', 'Full scan') and not r['inactive'] for r in rows))


def plans(data):
    if data.get('sample') is True:
        return dict(a=SAMPLE_A, b=SAMPLE_B)
    first, second = data.get('a'), data.get('b', '')
    if not isinstance(second, str):
        raise ValueError('Plan B must be text.')
    result = dict(a=parse_plan(first), b=None, changes=[])
    if second.strip():
        try:
            result['b'] = parse_plan(second)
        except ValueError as exc:
            raise ValueError('Plan B — ' + str(exc)) from exc

        def counts(plan):
            return Counter((r['op'], r['name']) for r in plan['rows'] if not r['inactive'])

        before, after = counts(result['a']), counts(result['b'])
        for key in sorted(before.keys() | after.keys()):
            if before[key] != after[key]:
                result['changes'].append(dict(op=key[0], name=key[1], a=before[key], b=after[key]))
    return result
