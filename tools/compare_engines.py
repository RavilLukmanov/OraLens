"""Check the offline browser rules against the shared synthetic corpus."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'core'))
from corpus import cases
from oralens import analyze, BASIC_RULES

def main():
    rows = list(cases())
    web = json.loads(subprocess.check_output(
        ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
        input=json.dumps([sql for _, sql, _ in rows]), text=True))
    rules = set(web['rules'])
    if len(rules) != 25 or not rules.issubset(BASIC_RULES):
        raise SystemExit('Unexpected browser rule set')
    if len(rows) != 1000 or len({key for key, _, _ in rows}) != len(rows) or len(web['results']) != len(rows) or len(web['dmlLocations']) != len(rows):
        raise SystemExit('Unexpected corpus size or duplicate key')
    differences = {}
    location_differences = []
    for (key, sql, _), js, js_locations in zip(rows, web['results'], web['dmlLocations']):
        findings = analyze(sql)
        py = sorted(item.code for item in findings if item.code in rules)
        if sorted([item.line, item.column] for item in findings if item.code == 'OL026') != sorted(js_locations):
            location_differences.append(key)
        if py != sorted(js):
            differences[key] = (py, sorted(js))
    print(f'{len(rows)} inputs, {len(rules)} shared codes, {len(differences)} differences')
    print(f'OL026 locations: {len(location_differences)} mismatched inputs')
    if location_differences:
        print('Location regression:', ', '.join(location_differences))
        raise SystemExit('Shared DML findings disagree in location')
    if differences:
        for key, observed in sorted(differences.items()):
            print(key, observed)
        raise SystemExit('Shared engines disagree')


if __name__ == '__main__':
    main()
