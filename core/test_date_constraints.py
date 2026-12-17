import unittest

from oralens import analyze


class DateConstraints(unittest.TestCase):
    def results(self, clause):
        return [(r.code, r.line, r.column)
                for r in analyze('select 1 from t where ' + clause)
                if r.code in ('OL022', 'OL023')]

    def test_positions(self):
        self.assertEqual(self.results("d >= DATE '2026-12-01'\n AND d < DATE '2026-11-01'"),
                         [('OL022', 2, 8)])

    def test_bounds(self):
        a, b = "DATE '2024-02-29'", "date '2024-03-01'"
        for clause in (f'd between {b} and {a}', f'{a} > t.d and t.d >= {a}',
                       f'd = {a} and d <> {a}', f'd is null and d < {a}',
                       f'd between {a} and {b} and d > {b}',
                       f'd between {a} and {a} and d between {b} and {b}',
                       f"d >= date /* leap */ '2024-02-29' and d < ({a})"):
            self.assertEqual([x[0] for x in self.results(clause)], ['OL022'], clause)
        for clause in (f'd >= {a} and d >= {b}', f'd between {a} and {b} and d <= {b}'):
            self.assertEqual([x[0] for x in self.results(clause)], ['OL023'], clause)

    def test_skip(self):
        a, b = "DATE '2024-02-29'", "DATE '2024-03-01'"
        for clause in (f'd > {a} and d < {b}', f'd >= {a} and d <= {a}',
                       f'd between {a} and {b} and d between {b} and {b} + 1',
                       f'd > {b} or d < {a}', f'a.d > {b} and b.d < {a}',
                       f'd > {b} and d < 1', f'd > 9999999 and d < {a}',
                       f'd in (1,2) and d = {a}', f'd between {a} and 1',
                       f"d > {b} and d < date '2023-02-29'",
                       f"d > {b} and d < '2024-02-29'",
                       f"d > {b} and d < to_date('2024-02-29','YYYY-MM-DD')",
                       f'd > {b} and d < :limit', f"d > {b} /* and d < {a} */"):
            self.assertEqual(self.results(clause), [], clause)

    def test_comparison_pairs(self):
        from datetime import datetime, timedelta
        from itertools import product
        from operator import eq, ne, lt, le, gt, ge

        leap = datetime(2024, 2, 29)
        samples = [leap + timedelta(hours=i * 12) for i in range(-3, 4)]
        ops = {'=': eq, '<': lt, '>': gt, '<=': le, '>=': ge, '<>': ne}
        cases = {}
        for (symbol, compare), day in product(ops.items(), (-1, 0, 1)):
            endpoint = leap + timedelta(days=day)
            case = f"d {symbol} DATE '{endpoint:%Y-%m-%d}'"
            cases[case] = {v for v in samples if compare(v, endpoint)}
        for (a, left), (b, right) in product(cases.items(), repeat=2):
            clause = a + ' and ' + b
            codes = [x[0] for x in self.results(clause)]
            self.assertEqual('OL022' in codes, left.isdisjoint(right), clause)
            if 'OL023' in codes:
                self.assertTrue(left <= right or right <= left, clause)
