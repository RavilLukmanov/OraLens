import unittest

from oralens import analyze


class ConstraintTests(unittest.TestCase):
    def codes(self, clause):
        return [r.code for r in analyze('select 1 from t where ' + clause)]

    def test_scopes(self):
        for clause in ('a.x=1 and b.x=2', 'x=1 and not (x=2 and x=3)',
                       'x=1 and exists (select 1 from u where x=2)',
                       'x=1 and (x=2 or y=3)', 'x=1 and x=:v',
                       'x=1 and f(x)=2', "x='1' and x='2'", 'x=1 and x=1+1',
                       'x not in (nvl(null,1),2)', 'x not in (1+null,2)',
                       '(x,y) not in ((1,null))', 'x not in (select null from dual)',
                       'x between 1 and 5 and x between 4 and 8',
                       'x>0 and x between -5 and 2', 'x between 1 and 5 and x>2',
                       'x between 1 and 5 and x=3', 'x between 1 and 5 and x<=4'):
            with self.subTest(clause=clause):
                self.assertEqual(self.codes(clause), [])

    def test_positions(self):
        sql = 'select 1 from t where a.x>0\n and (a.x<=0) or (y not in (1, NULL))'
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(sql)],
                         [('OL022', 2, 10), ('OL001', 2, 15), ('OL024', 2, 32)])

    def test_literals(self):
        self.assertEqual(self.codes('a.x=1.20 and 1.2=A.X'), ['OL023'])
        self.assertEqual(self.codes('x>=-2.5 and x < -2.5'), ['OL022'])
        self.assertEqual(self.codes('x=123456789012345678901234567891 and x<>123456789012345678901234567891'), ['OL022'])

    def test_groups(self):
        self.assertEqual(self.codes('(a=1 and (a=2)) or (a=3 and a=4)'), ['OL022', 'OL022'])
        self.assertEqual(self.codes('not (x in (1,null))'), ['OL024'])
        self.assertEqual(self.codes('x not in (1, (null), 3)'), ['OL024'])
        self.assertEqual(self.codes('x=1 and x=2 and x=3'), ['OL022'])

    def test_numeric_pairs_against_truth_sets(self):
        from itertools import product
        from operator import eq, ne, lt, le, gt, ge

        # All endpoints and one point in each interval cover every ordering.
        ops = {'=': eq, '<>': ne, '<': lt, '<=': le, '>': gt, '>=': ge}
        predicates = {}
        for (symbol, compare), bound in product(ops.items(), (-1, 0, 1)):
            predicates[f'x{symbol}{bound}'] = {i for i in range(-3, 4) if compare(i / 2, bound)}
        for (a, left), (b, right) in product(predicates.items(), repeat=2):
            sql = a + ' and ' + b
            codes = self.codes(sql)
            self.assertEqual('OL022' in codes, not left.intersection(right), sql)
            if 'OL023' in codes:
                self.assertTrue(left <= right or right <= left, sql)
