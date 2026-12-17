import unittest
from itertools import combinations, product

from oralens import analyze


class InConflictTests(unittest.TestCase):
    def conflicts(self, clause):
        return [r for r in analyze('select 1 from t where ' + clause)
                if r.code == 'OL022']

    def test_intersections(self):
        sets = [set(s) for n in range(1, 4)
                for s in combinations((-1, 0, 1), n)]
        for a, b in product(sets, repeat=2):
            clause = ' and '.join('x in (' + ','.join(map(str, sorted(s))) + ')'
                                  for s in (a, b))
            self.assertEqual(bool(self.conflicts(clause)), a.isdisjoint(b), clause)

    def test_both_orders(self):
        for other in ('x > 2', '3 <= x', 'x is null', 'x between 0 and 1',
                      'x <> 2 and x != -1.5', 'x = 0'):
            for clause in ('x in (-1.50,2,2) and ' + other,
                           other + ' and x in (-1.50,2,2)'):
                self.assertEqual(len(self.conflicts(clause)), 1, clause)

    def test_skip(self):
        for clause in ('x in (1,2) and x >= 2', 'x in (1,2) or x = 3',
                       'x in (1,2) and y = 3', 'x not in (1,2) and x = 3',
                       'x in (select id from u) and x = 3',
                       'x in (1,2) and x between 2 and 3',
                       'x in (1,2) and x <> 1', 'x in (1,2) and x is not null'):
            self.assertFalse(self.conflicts(clause), clause)
        for member in (':v', 'null', '1+2', 'f(3)', "'3'", 'other_id', '(1,2)'):
            self.assertFalse(self.conflicts(f'x in (1,{member}) and x = 3'), member)

    def test_distinct_limit(self):
        items = ','.join(map(str, range(64)))
        self.assertTrue(self.conflicts(f'x in ({items},0) and x = 70'))
        self.assertFalse(self.conflicts(f'x in ({items},64) and x = 70'))

    def test_position(self):
        rows = self.conflicts('t.x = 4\n and t.x in (1,2)')
        self.assertEqual([(r.line, r.column) for r in rows], [(2, 10)])
