"""Review committed blobs. Never execute SQL or import code from the consumer."""
import csv
import io
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'core'))
from constraints import MESSAGES as CONSTRAINT_MESSAGES
from dml import MESSAGES as DML_MESSAGES
from metadata import parse_rows
from oralens import analyze
from plsql import MESSAGES as PLSQL_MESSAGES
from performance import MESSAGES as PERFORMANCE_MESSAGES

EXTENSIONS = (b'.sql', b'.pls', b'.plsql', b'.pkb', b'.pks', b'.prc', b'.fnc')
LIMIT = 2 * 1024 * 1024
MESSAGES = {
    **PERFORMANCE_MESSAGES,
    **PLSQL_MESSAGES,
    **CONSTRAINT_MESSAGES,
    **DML_MESSAGES,
    'OL001': 'Check grouping of AND and OR.',
    'OL002': 'A nullable NOT IN subquery can discard rows.',
    'OL003': 'Check the inclusive midnight cutoff.',
    'OL004': 'A filter can discard unmatched LEFT JOIN rows.',
    'OL005': 'Check the NULL comparison. Consider IS NULL or IS NOT NULL.',
    'OL006': 'Column absent from the supplied catalog. Verify catalog coverage.',
    'OL007': 'Ambiguous column. Qualify it with a table alias.',
    'OL008': 'Check the undeclared table qualifier.',
}


def git(*args):
    return subprocess.check_output(['git', *args], stderr=subprocess.DEVNULL)


def escape(path):
    return (path.replace('%', '%25').replace('\r', '%0D').replace('\n', '%0A')
            .replace(':', '%3A').replace(',', '%2C'))


def read_blob(oid):
    if int(git('cat-file', '-s', oid)) > LIMIT:
        raise ValueError('File exceeds the 2 MiB limit.')
    return git('cat-file', 'blob', oid).decode('utf-8-sig')


def review():
    base = os.environ.get('ORALENS_BASE', '')
    strict = os.environ.get('ORALENS_STRICT', 'false').lower()
    schema = os.environ.get('ORALENS_SCHEMA', '')
    if strict not in ('true', 'false'):
        raise ValueError('Expected true or false.')
    changed = None
    if base:
        if not re.fullmatch(r'[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?', base):
            raise ValueError('Use a full base commit SHA.')
        changed = set(git('diff', '--no-ext-diff', '--no-renames', '--name-only',
                          '-z', base + '...HEAD', '--').split(b'\0'))
    files = []
    catalog = None
    for entry in git('ls-tree', '-rz', 'HEAD').split(b'\0'):
        if not entry:
            continue
        meta, raw = entry.split(b'\t', 1)
        mode, _, oid = meta.decode('ascii').split()
        if mode not in ('100644', '100755'):
            continue
        if schema and raw == schema.encode():
            if not schema.lower().endswith('.csv'):
                raise ValueError('Expected CSV.')
            text = read_blob(oid)
            header = next((s for s in text.splitlines() if s.strip()), '')
            delimiter = max(',;\t', key=header.count)
            catalog = parse_rows(csv.reader(io.StringIO(text), delimiter=delimiter, strict=True))
        if raw.lower().endswith(EXTENSIONS) and (changed is None or raw in changed):
            files.append((raw.decode(), oid))
    if schema and not catalog:
        raise ValueError('Missing or empty CSV schema.')
    if len(files) > 250:
        raise ValueError('Too many files.')
    total = 0
    for path, oid in files:
        for finding in analyze(read_blob(oid), catalog):
            total += 1
            if total <= 10:
                code = finding.code
                level = 'error' if strict == 'true' else 'warning'
                print(f'::{level} file={escape(path)},line={finding.line},'
                      f'col={finding.column},title=OraLens {code}::{MESSAGES[code]}')
    print(f'OraLens: {len(files)} SQL files, {total} findings.')
    for key, text in [
        ('GITHUB_OUTPUT', f'files={len(files)}\nfindings={total}'),
        ('GITHUB_STEP_SUMMARY', f'### OraLens\n\n{len(files)} SQL files · {total} findings · '
         f'{min(total, 10)} annotations. Strict mode: {strict}.'),
    ]:
        if os.environ.get(key):
            with open(os.environ[key], 'a', encoding='utf-8') as stream:
                print(text, file=stream)
    return int(strict == 'true' and total > 0)


if __name__ == '__main__':
    try:
        sys.exit(review())
    except subprocess.CalledProcessError:
        print('::error::Cannot read Git history. Check out the PR head with fetch-depth: 0.')
        sys.exit(2)
    except (ValueError, OSError, csv.Error):
        print('::error::Check inputs, UTF-8 encoding, CSV schema and file limits. Review incomplete.')
        sys.exit(2)
