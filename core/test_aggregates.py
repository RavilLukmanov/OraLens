import unittest
from pathlib import Path

from oralens import analyze


class AggregateReview(unittest.TestCase):
    def hits(self, sql, code):
        return [(r.line, r.column) for r in analyze(sql) if r.code == code]

    def test_denominators(self):
        for expr in ('SUM(b.price)', 'AVG(price)', 'COUNT(*)', 'count(b.id)', 'sum /*x*/ (price)'):
            self.assertEqual(self.hits(f'select 1 / {expr} from books b', 'OL027'), [(1, 10)])
        for expr in ('NULLIF(sum(price),0)', 'count(*) over ()', 'sum(x)+1 as n from t having sum(x)<>0 --',
                     'case when sum(x)=0 then 1 else sum(x) end', '(sum(x)+1)', '0', ':p', 'price'):
            self.assertFalse(self.hits(f'select 1 / {expr} from t', 'OL027'), expr)

    def test_scopes(self):
        for sql in ('select a / count(*) from t group by a',
                    'select case when sum(x)<>0 then 1/sum(x) end from t',
                    "select q'[1/sum(x)]' from t", 'select 1 from t -- /sum(x)',
                    'select 1/sum(x) from t having sum(x)>0'):
            self.assertFalse(self.hits(sql, 'OL027'), sql)
        sql = "select 1 from t;\nselect 1/count(x) from t group by y"
        self.assertEqual(self.hits(sql, 'OL027'), [(2, 9)])

    def test_division_example(self):
        sql = Path(__file__).with_name('aggregate_division.sql').read_text(encoding='utf-8')
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(sql)], [('OL027', 2, 12)])
