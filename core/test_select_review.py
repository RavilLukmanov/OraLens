from pathlib import Path
import unittest

from oralens import analyze


class SelectReview(unittest.TestCase):
    def example(self, name, code, column):
        sql = Path(__file__).with_name(name + '.sql').read_text(encoding='utf-8')
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(sql)], [(code, 2, column)])

    def test_union(self):
        self.example('tagged_union', 'OL029', 1)
        sql = 'select distinct 1, a.id from t a union select distinct 2, b.id from u b'
        self.assertEqual([r.code for r in analyze(sql)], ['OL029'])
        for variant in (sql.replace(' 2,', ' 01,'), sql.replace('distinct', '', 1),
                        sql.replace('union', 'union /*hint*/ all'), sql.replace(' 1,', ' :id,'),
                        sql.replace(' 1,', ' 1+2,'), sql + ' union select 3,x from v',
                        "select 'union' from dual", sql.replace(' 2,', ' 2, y,')):
            self.assertNotIn('OL029', [r.code for r in analyze(variant)], variant)

    def test_scalar(self):
        self.example('scalar_review', 'OL030', 9)
        base = 'select (select max(b.val) from items b where {}) from items a'
        for cond in ('b.id=a.id', 'a.id = b.id'):
            self.assertEqual([r.code for r in analyze(base.format(cond))], ['OL030'])
        for cond in ('b.id=b.parent', 'c.id=b.id', 'id=b.id', 'a.id=:p', 'b.id=:id',
                     'a.id=b.id or b.flag=1', 'a.id=b.id group by b.id'):
            self.assertNotIn('OL030', [r.code for r in analyze(base.format(cond))], cond)
        for sql in ('select * from items a where exists (select count(*) from items b where b.id=a.id)',
                    'select (select count(*) from items a where a.id=a.id) from items a',
                    "select '(select count(*) from items b where b.id=a.id)' from items a"):
            self.assertNotIn('OL030', [r.code for r in analyze(sql)], sql)

    def test_grouped_distinct(self):
        self.example('grouped_distinct', 'OL031', 8)
        for sql in ('select distinct b.y, b.x, sum(b.n) from t b group by b.x,b.y',
                    'select distinct x as key_col from t where id>1 group by x',
                    'select distinct x from t group by x order by x'):
            self.assertEqual([r.code for r in analyze(sql)], ['OL031'], sql)
        for sql in ('select distinct x from t group by x,y',
                    'select distinct y as x from t group by x,y',
                    'select distinct upper(x) from t group by x',
                    'select distinct count(*) from t group by x',
                    'select distinct a.id from t a join u b on a.id=b.id group by b.id',
                    'select distinct x from t group by rollup(x)',
                    'select distinct x from t group by grouping sets ((x),())',
                    'select distinct x from t group by x, cube(y)',
                    'select distinct x from t group by x+1',
                    'select x from t group by x'):
            self.assertNotIn('OL031', [r.code for r in analyze(sql)], sql)
