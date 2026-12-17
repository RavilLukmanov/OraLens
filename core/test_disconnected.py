from pathlib import Path
import unittest

from oralens import analyze


class DisconnectedSources(unittest.TestCase):
    def hits(self, sql):
        return [(f.line, f.column) for f in analyze(sql) if f.code == 'OL025']

    def test_positions(self):
        sql = "select 1 from t;\nselect * from demo.books b,\n  demo.authors a where b.book_id=2"
        self.assertEqual(self.hits(sql), [(3, 3)])

    def test_graph(self):
        base = 'select * from t a, t b, t c, t d where '
        for clause in ('a.x=b.x and c.x=d.x', 'a.x=b.x and b.y=c.y',
                       'a.x=a.y', "a.x='AND b.x=c.x'", 'a.x=:x and b.y is null',
                       '1=1', 'a.x=1 /* and b.x=c.x */ order by a.x,b.y'):
            self.assertEqual(len(self.hits(base + clause)), 1, clause)
        for clause in ('b.x=c.x and d.x=a.x and c.y=d.y',
                       'a.x=b.x and a.y>c.y and d.z<=c.z'):
            self.assertFalse(self.hits(base + clause))

    def test_skip(self):
        for clause in ('a.x=b.x(+)', 'a.x=b.x or b.y=1', 'a.x=col',
                       'a.x=other.id', 'a.x=f(b.id)', 'a.x in (select x from u)',
                       'a.x="other"', 'a.x=1 and b.y=a.x', 'a.x=1 and'):
            self.assertFalse(self.hits('select * from t a, u b where ' + clause), clause)
        for sources in ('t a, u a', 't a join u b on a.x=b.x, v c',
                        't a, (select * from u) b', 't a, "u" b'):
            self.assertFalse(self.hits('select * from ' + sources + ' where a.x=1'))
        for sql in ('select * from t,u', 'select * from t cross join u'):
            self.assertEqual([f.code for f in analyze(sql)], ['OL012'])

    def test_docs(self):
        sql = Path(__file__).with_name('disconnected.sql').read_text(encoding='utf-8')
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(sql)], [('OL025', 3, 20)])

    def test_published_rule_inventory(self):
        from oralens import RULES, BASIC_RULES
        root = Path(__file__).resolve().parents[1]
        readme = (root / 'README.md').read_text(encoding='utf-8')
        desktop = (root / 'desktop.html').read_text(encoding='utf-8')
        for code in RULES:
            self.assertIn(f'| {code} |', readme)
            self.assertIn(f"{code}:'", desktop)
        self.assertIn(f'{len(BASIC_RULES)} of {len(RULES)} rules', readme)
        for rules in (BASIC_RULES, RULES):
            self.assertIn(f'{len(rules)} rules available', desktop)
