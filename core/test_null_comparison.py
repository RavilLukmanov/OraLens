import unittest
from pathlib import Path
from oralens import analyze


class NullComparisonTests(unittest.TestCase):
    def test_demo(self):
        sql = Path(__file__).with_name('null_comparison.sql').read_text()
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL005', 3, 17)])

    def test_directions(self):
        for op in ('=', '<>', '!=', '<', '>', '<=', '>=', 'LIKE'):
            for lhs, rhs in [('a.id', 'null'), ('NULL', 'a.id')]:
                rows = analyze(f'select * from a where ({lhs} {op} /*note*/ {rhs})')
                self.assertEqual(len(rows), 1)
                self.assertIn('IS NULL' if op == '=' else 'IS NOT NULL', rows[0].message)

    def test_ignored(self):
        for expr in ['id IS NULL', 'id IS NOT NULL', "id = 'NULL'", 'id = :null',
                     "id = q'[= NULL]'", 'id = nullable', 'id = 1 /* = NULL */',
                     'id = 2 -- <> NULL', 'id = "NULL"']:
            with self.subTest(expr=expr):
                self.assertFalse(analyze('select * from a where ' + expr))

    def test_scope(self):
        sql = ('update a set x=null where y=null; update b set z=null; '
               'select * from a join b on b.id != null '
               'where exists (select 1 from t where id=null) '
               'group by a.id having max(a.id) <> null')
        self.assertEqual([x.code for x in analyze(sql)], ['OL005', 'OL026', 'OL005', 'OL005', 'OL005'])
