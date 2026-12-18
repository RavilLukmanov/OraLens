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


def seconds(value):
    m = re.fullmatch(r'(\d{1,8}):([0-5]\d):([0-5]\d(?:[.,]\d{1,9})?)', value)
    if m:
        return int(m[1])*3600 + int(m[2])*60 + float(m[3].replace(',', '.'))
    return None


def diagnostics(rows):
    """Rank observed counters independently. Ancestor counters can overlap."""
    active = [r for r in rows if not r['inactive'] and number(r['starts']) != 0]
    by_id = {r['id']: r for r in active}
    gaps, repeats = [], []
    for r in active:
        starts, actual = number(r['starts']), number(r['actual'])
        r['per_start'] = actual / starts if starts and actual is not None else None
        ratio = r['ratio']
        if ratio is not None and (ratio >= 10 or ratio <= .1):
            direction = 'Underestimate' if ratio >= 10 else 'Overestimate'
            gaps.append(dict(id=r['id'], direction=direction))
        elif r['expected'] == 0 and actual:
            gaps.append(dict(id=r['id'], direction='Zero estimate with output'))
        if starts and starts > 1:
            parent = by_id.get(r['parent'])
            parent_starts = number(parent['starts']) if parent else None
            buffers = number(r['buffers'])
            repeats.append(dict(id=r['id'], per_parent=starts/parent_starts if parent_starts else None,
                                buffers_per_start=buffers/starts if buffers is not None else None))
    repeats.sort(key=lambda x: -number(by_id[x['id']]['starts']))
    metrics = {}
    for key in ('buffers', 'reads', 'writes', 'elapsed'):
        parse = seconds if key == 'elapsed' else number
        measured = [(parse(r[key]), r['id']) for r in active if r is not rows[0]]
        ranked = sorted(((value, i) for value, i in measured if value and value > 0),
                        key=lambda pair: (-pair[0], pair[1]))
        if ranked:
            metrics[key] = [i for _, i in ranked[:5]]
    return dict(gaps=gaps, repeats=repeats, metrics=metrics,
                actuals=any(number(r['actual']) is not None for r in active))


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
            columns = [re.sub(r'\s+', ' ', s.strip().upper()) for s in line.strip()[1:].removesuffix('|').split('|')]
            aliases = {'E ROWS':'E-ROWS', 'A ROWS':'A-ROWS', 'A TIME':'A-TIME',
                       'DISK READS':'READS', 'DISK WRITES':'WRITES'}
            columns = [aliases.get(k, k) for k in columns]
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
                         reads=fields.get('READS', '').strip(), writes=fields.get('WRITES', '').strip(),
                         memory=fields.get('USED-MEM', '').strip(), temp=fields.get('USED-TMP', '').strip(),
                         per_start=None,
                         cost=next((v.strip() for k,v in fields.items() if k.startswith('COST')), ''),
                         expected=expected, ratio=ratio))
        stack.append((indent, key))
    if not rows:
        raise ValueError('Paste a DBMS_XPLAN table starting with | Id | Operation |.')
    if flat:
        for row in rows:
            row.update(depth=0, parent=None)
    return dict(rows=rows, hash=plan_hash, flat=flat, diagnostics=diagnostics(rows),
                scans=sum(r['category'] == 'Full scan' and not r['inactive'] for r in rows),
                joins=sum(r['category'] not in ('', 'Full scan') and not r['inactive'] for r in rows))


METRICS = ('elapsed', 'buffers', 'reads', 'writes', 'actual', 'starts')


def metric(row, key):
    if row['inactive'] or number(row['starts']) == 0:
        return None
    return (seconds if key == 'elapsed' else number)(row[key])


def compare_runtime(first, second):
    """Use only the two statement roots. Never total nested counters."""
    roots = [p['rows'][0] for p in (first, second)]
    metrics = {}
    for key in METRICS:
        a, b = [metric(row, key) if row['id'] == 0 else None for row in roots]
        diff = percent = None
        if a is not None and b is not None:
            diff = round(b-a, 9)
            if a:
                percent = round(100 * diff / a, 9)
        metrics[key] = dict(a=a, b=b, delta=diff, percent=percent)
    reason = ''
    if metrics['elapsed']['percent'] is None:
        reason = 'A positive baseline and both root A-Time values are required.'
    elif metrics['actual']['delta'] is None:
        reason = 'Both root A-Rows values are required.'
    elif metrics['actual']['delta'] != 0:
        reason = 'Root row counts differ. Check the workload and fetch depth.'
    elif metrics['starts']['delta'] != 0:
        reason = 'Root Starts must be present and equal.'
    return dict(metrics=metrics, reason=reason)


def annotate_operations(first, second):
    """Match unique labels independently of operation IDs."""
    def index(plan):
        groups, labels = {}, {}
        for row in plan['rows']:
            if not row['inactive']:
                key = (row['op'], row['name'])
                labels[row['id']] = key
                groups.setdefault(key, []).append(row)
        return groups, labels

    a, left = index(first)
    b, right = index(second)
    for key in a.keys() | b.keys():
        old, new = a.get(key, []), b.get(key, [])
        if not old or not new:
            for row in old or new:
                row['change'] = 'Removed' if old else 'Added'
            continue
        if len(old) != 1 or len(new) != 1:
            for row in old + new:
                row['change'] = 'Count changed' if len(old) != len(new) else 'Ambiguous'
            continue
        x, y = old[0], new[0]
        changes = []
        if not first['flat'] and not second['flat'] and left.get(x['parent']) != right.get(y['parent']):
            changes.append('Parent')
        counters = {}
        for field in METRICS:
            av, bv = metric(x, field), metric(y, field)
            if av is not None and bv is not None and av != bv:
                changes.append(field)
                counters[field] = [av, bv]
        if changes:
            x['change'] = y['change'] = 'Changed'
            x['fields'] = y['fields'] = changes
            x['counters'] = y['counters'] = counters
            x['peer'], y['peer'] = y['id'], x['id']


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

        result['comparison'] = compare_runtime(result['a'], result['b'])
        annotate_operations(result['a'], result['b'])
        before, after = counts(result['a']), counts(result['b'])
        for key in sorted(before.keys() | after.keys()):
            if before[key] != after[key]:
                result['changes'].append(dict(op=key[0], name=key[1], a=before[key], b=after[key]))
    return result
