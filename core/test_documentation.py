"""Verify published examples by static review only, including catalog requirements."""
from pathlib import Path
import re
import unittest

from corpus import cases
from metadata import load_metadata
from oralens import analyze, BASIC_RULES, RULES

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / 'README.md').read_text(encoding='utf-8')


class DocumentationTests(unittest.TestCase):
    def test_examples(self):
        rows = re.findall(r'^\| (OL\d{3}) \| (.+)$', README, re.M)
        self.assertEqual([code for code, _ in rows], list(RULES))
        catalog = load_metadata(ROOT / 'core/columns.csv')
        for code, row in rows:
            paths = re.findall(r'\]\((core/[a-z_0-9]+\.sql)\)', row)
            self.assertTrue(paths, code)
            for path in paths:
                with self.subTest(rule=code, example=path):
                    sql = (ROOT / path).read_text(encoding='utf-8')
                    self.assertIn(code, [r.code for r in analyze(sql, catalog)])
                    self.assertEqual(code in [r.code for r in analyze(sql)], code in BASIC_RULES)

    def test_inventory(self):
        pairs = sum(1 for key, _, _ in cases() if key.endswith('-hit'))
        self.assertIn(f'{pairs} pairs covering all {len(RULES)} rules', README)
        self.assertIn(f'{len(RULES)} SQL and PL/SQL checks', README)
        self.assertIn(f'{len(BASIC_RULES)} of {len(RULES)} rules', README)
        desktop = (ROOT / 'desktop.html').read_text(encoding='utf-8')
        for rules in (BASIC_RULES, RULES):
            self.assertIn(f'{len(rules)} rules available', desktop)
        self.assertEqual(sorted(re.findall(r"(OL\d{3}):'", desktop)), list(RULES))
        action = (ROOT / 'ACTION.md').read_text(encoding='utf-8')
        self.assertIn(f'{RULES[0]}–{RULES[-1]}', action)
        self.assertIn(f'{len(BASIC_RULES)} checks run without a schema', action)

    def test_local_links(self):
        for name in ('README.md', 'core/README.md', 'ACTION.md', 'DESKTOP.md',
                     'ARCHITECTURE.md', 'CHANGELOG.md'):
            doc = ROOT / name
            for link in re.findall(r'\]\(([^ )#]+)', doc.read_text(encoding='utf-8')):
                if ':' not in link:
                    with self.subTest(document=name, target=link):
                        self.assertTrue((doc.parent / link).exists())
