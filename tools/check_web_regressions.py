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
    def test_examples(self):
        rows = json.loads((ROOT / 'web/regression.json').read_text(encoding='utf-8'))
        # Exercise comment masking and mixed-case tokens without altering quoted text.
        cases = [(r['sql'], r['codes']) for r in rows]
        cases += [('/* synthetic control */\n' + sql, codes) for sql, codes in cases]
        web = json.loads(subprocess.check_output(
            ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
            input=json.dumps([sql for sql, _ in cases]), text=True))
        self.assertEqual(len(web['results']), len(cases))
        for (sql, codes), actual in zip(cases, web['results']):
            with self.subTest(sql=sql):
                self.assertEqual(sorted(actual), sorted(codes))
                self.assertEqual(sorted(f.code for f in analyze(sql) if f.code in web['rules']),
                                 sorted(codes))


if __name__ == '__main__':
    unittest.main()
