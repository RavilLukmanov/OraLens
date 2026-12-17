import unittest
from pathlib import Path
from itertools import product

from oralens import analyze


class GroupedConflicts(unittest.TestCase):
    def hits(self, clause):
        return [(r.line, r.column) for r in analyze('select 1 from t where ' + clause)
                if r.code == 'OL022']

    def test_documented_example(self):
        sql = Path(__file__).with_name('grouped_conflicts.sql').read_text(encoding='utf-8')
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(sql)],
                         [('OL022', 4, 3)])
        self.assertFalse(list(analyze(sql.replace('book_id = 3', 'book_id = 1'))))

    def test_examples(self):
        for clause in ('status=1 and (status=2 or status=3)',
                       '(amount<500 or amount=700) and amount>1000',
                       'x in (1,2) and (x is null or x between 3 and 5)',
                       'x=1 and (x=2 or (y=3 and (x>4 or x<0)))',
                       "(d < date '2024-01-01' or d is null) and d >= to_date('01.02.2024','dd.mm.rrrr')",
                       '(x=1 or x=2) and (x=3 or x=4)',
                       '(x=1 and (x=2 or x=3)) or y=1'):
            self.assertEqual(len(self.hits(clause)), 1, clause)

    def test_keep_possible_branches(self):
        for clause in ('x=1 and (x=2 or x=1)', 'x=1 and (x=2 or y=3)',
                       'a.x=1 and (a.x=2 or b.x=3)', 'x=1 and (x=2 or x=:v)',
                       'x=1 and (x=2 or f(x)=3)', 'x=1 and not (x=2 or x=3)',
                       'x=1 and (x=2 or exists (select 1 from t where x=3))',
                       '(x=1 or x=2) and (x=2 or x=3)',
                       'x=1 and (x=2 or (y=3 and (x=1 or x<0)))'):
            self.assertFalse(self.hits(clause), clause)

    def test_position(self):
        self.assertEqual(self.hits('x=1\n  AND (x=2 OR x=3)'), [(2, 3)])

    def test_truth_sets(self):
        for a, b, c, d in product(range(3), repeat=4):
            clause = f'(x={a} or x={b}) and (x={c} or x={d})'
            self.assertEqual(bool(self.hits(clause)), {a, b}.isdisjoint({c, d}), clause)

    def test_multiple_groups_one_anchor(self):
        clause = '(x=1 or (y=1 and (z=1 or z=2))) and (x=2 or x=3) and y=2'
        self.assertEqual(len(self.hits(clause)), 1)

    def test_budget(self):
        groups = ' and '.join(f'(y{i}=0 or y{i}=1)' for i in range(20))
        self.assertFalse(self.hits(groups + ' and x=1 and (x=2 or x=3)'))
        self.assertEqual(len(self.hits(groups + ' and x=1 and x=2')), 1)
