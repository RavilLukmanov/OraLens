import unittest
from metadata import Column
from oralens import analyze, mask_literals


class ReviewRegressions(unittest.TestCase):
    def codes(self, sql, catalog=None):
        return [f.code for f in analyze(sql, catalog)]

    def test_cte_shadowing_is_statement_local(self):
        catalog = {('DEMO', 'BOOKS', 'AUTHOR_ID'): Column('NUMBER', True)}
        query = 'select 1 from dual where 1 not in (select author_id from books)'
        cte = 'with books as (select author_id from demo.authors) '
        self.assertEqual(self.codes(cte + query, catalog), [])
        self.assertEqual(self.codes(cte + query.replace('from books', 'from demo.books'), catalog), ['OL002'])
        self.assertEqual(self.codes(cte + query + ';' + query, catalog), ['OL002'])

    def test_concatenation(self):
        for expr in ["name = null /* note */ || 'end'", "'a' || null != name"]:
            self.assertFalse(analyze('select * from t where ' + expr))
        self.assertEqual(self.codes('select * from t where null <> name'), ['OL005'])

    def test_parenthesized_null(self):
        self.assertEqual(self.codes('select * from t where name = (NULL)'), ['OL005'])
        self.assertFalse(analyze('select * from t where nvl(null,1) = x'))

    def test_focus_on_null_comparison_first(self):
        sql = 'select * from a left join b on b.id=a.id where b.id=null'
        self.assertEqual(self.codes(sql), ['OL005'])

    def test_unfinished_alternative_quote(self):
        for text in ["q'[incomplete = null", "nq'!WHERE x=null"]:
            self.assertFalse(analyze('select * from t where a=' + text))

    def test_mask_and_locations(self):
        sql = "-- test\nselect 'é;📌' from t\nwhere x = null;"
        self.assertEqual(len(mask_literals(sql)), len(sql))
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL005', 3, 9)])

    def test_repeated_locations(self):
        rows = analyze('select 1 from t where x=null;\n' * 1000)
        self.assertEqual([x.line for x in rows], list(range(1, 1001)))
