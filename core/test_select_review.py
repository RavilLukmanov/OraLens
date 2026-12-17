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
