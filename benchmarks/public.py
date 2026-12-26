"""Reproduce the curated benchmark. Only generated inputs are accepted."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'core'))
from test_corpus import results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path, help='Create a new UTF-8 JSONL file')
    args = parser.parse_args()
    rows = list(results())
    if len(rows) != 1000 or len({r[1] for r in rows}) != len(rows):
        raise SystemExit('Corpus inventory changed')
    counts = Counter()
    for key, _, expected, actual in rows:
        counts['exact'] += expected == actual
        counts['extra'] += sum((Counter(actual) - Counter(expected)).values())
        counts['missed'] += sum((Counter(expected) - Counter(actual)).values())
        counts['positive' if expected else 'control'] += 1
    print(json.dumps(counts, sort_keys=True), flush=True)
    if counts['exact'] != len(rows):
        raise SystemExit('Unexpected Python results')
    subprocess.run([sys.executable, 'tools/compare_engines.py'], cwd=ROOT, check=True)
    if args.export:
        with args.export.open('x', encoding='utf-8', newline='\n') as out:
            for key, sql, expected, _ in rows:
                print(json.dumps(dict(id=key, sql=sql, expected=expected), ensure_ascii=False), file=out)


if __name__ == '__main__':
    main()
