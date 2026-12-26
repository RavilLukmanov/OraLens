"""Cross-engine targeted regression tests, independent of the corpus expectations."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'core'))
from oralens import analyze


class WebRegressions(unittest.TestCase):
    def test_public_demo(self):
        subprocess.run(['node', 'tools/demo_diagnostics.cjs'], cwd=ROOT, timeout=30,
                       check=True, stdout=subprocess.PIPE)

    def test_incomplete_case_diagnostic(self):
        for sql, message in (
            ('begin case when ok then null;', 'Unclosed procedural CASE. Expected END CASE.'),
            ('select case when ok then 1', 'Unclosed CASE expression. Expected END.'),
            ('select (1', 'Unclosed parenthesis.'),
        ):
            result = subprocess.run(
                ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
                input=json.dumps([sql]), text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Error: ' + message, result.stderr)

    def test_examples(self):
        rows = json.loads((ROOT / 'web/regression.json').read_text(encoding='utf-8'))
        # Exercise comment masking and mixed-case tokens without altering quoted text.
        cases = [(r['sql'], r['codes']) for r in rows]
        cases += [('/* synthetic control */\n' + sql, codes) for sql, codes in cases]
        web = json.loads(subprocess.check_output(
            ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
            input=json.dumps([sql for sql, _ in cases]), text=True))
        self.assertEqual(len(web['results']), len(cases))
        self.assertEqual(len(web['locations']), len(cases))
        for (sql, codes), actual, locations in zip(cases, web['results'], web['locations']):
            with self.subTest(sql=sql):
                self.assertEqual(sorted(actual), sorted(codes))
                findings = analyze(sql)
                self.assertEqual(sorted(f.code for f in findings if f.code in web['rules']),
                                 sorted(codes))
                self.assertEqual(sorted([f.code, f.line, f.column] for f in findings if f.code in web['rules']),
                                 sorted(locations))


if __name__ == '__main__':
    unittest.main()
