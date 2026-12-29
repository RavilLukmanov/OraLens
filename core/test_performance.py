from pathlib import Path
import unittest

from metadata import load_metadata
from oralens import analyze

HERE = Path(__file__).parent
DATA = load_metadata(HERE / 'columns.csv')


class PerformanceTests(unittest.TestCase):
    def codes(self, sql, data=DATA):
        return [r.code for r in analyze(sql, data) if r.code >= 'OL009']

    def test_examples(self):
        sql = (HERE / 'performance.sql').read_text()
        self.assertEqual(self.codes(sql), ['OL009', 'OL010', 'OL011', 'OL012', 'OL013'])
        self.assertEqual(self.codes(sql, None), ['OL009', 'OL011', 'OL012', 'OL013'])

    def test_location(self):
        sql = "select title from books\nwhere /* a */ lower(b.title) = :name"
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL009', 2, 15)])

    def test_functions(self):
        for clause in ['trunc(b.created_at) >= :d', 'lower(title)=:v', 'upper(title) like :v']:
            self.assertEqual(self.codes('select * from books b where '+clause), ['OL009'])
        for sql in ['select upper(title) from books', 'select * from books where title=upper(:v)',
                    'select * from books where upper(:v)=title', 'select * from books where pkg.upper(title)=:v']:
            self.assertFalse(self.codes(sql))

    def test_type_evidence(self):
        for expr in ['title=12', 'b.title >= -10.5']:
            self.assertEqual(self.codes('select * from books b where '+expr), ['OL010'])
        for expr in ["title='123'", 'book_id=123', 'title=:n', 'x.title=1', 'title=1+2', 'title=1||2']:
            self.assertFalse(self.codes('select * from books b where '+expr))
        other = dict(DATA)
        other['OTHER', 'BOOKS', 'TITLE'] = DATA['DEMO', 'BOOKS', 'TITLE']
        self.assertFalse(self.codes('select * from books where title=1', other))
        self.assertFalse(self.codes('select * from books b join authors a on 1=1 where b.title=1'))

    def test_reverse_function_filters(self):
        for clause in (':v=upper(title)', "'X'=lower(b.title)", '1=trunc(book_id)', 'b.title=trim(title)'):
            self.assertIn('OL009', self.codes('select * from books b where '+clause), clause)
        for clause in (':v=upper(:name)', '1+2=trunc(book_id)', '1=trunc(sysdate)', '1=trunc(book_id)+1'):
            self.assertNotIn('OL009', self.codes('select * from books b where '+clause), clause)

    def test_numeric_column_text_conversion(self):
        for clause in ("book_id='abc'", "'abc'=b.book_id", "b.book_id='1,2'", "title=1e2", ".5=b.title"):
            with self.subTest(clause=clause):
                rows = [r for r in analyze('select * from books b where '+clause, DATA) if r.code == 'OL010']
                self.assertEqual(len(rows), 1)
                self.assertNotIn("'abc'", rows[0].message)
        for clause in ("book_id='123'", "book_id=''", "book_id='1e2'", "book_id=:value", "title='abc'", "book_id='abc'||suffix"):
            self.assertNotIn('OL010', self.codes('select * from books b where '+clause), clause)
        self.assertIn('OL010', self.codes('select b.title from books b join authors a on b.author_id=a.author_id where b.title=a.author_id'))
        self.assertNotIn('OL010', self.codes('select b.title from books b join authors a on b.author_id=a.author_id where b.book_id=a.author_id'))

    def test_like(self):
        for pattern in ["'%abc'", "'_abc'", "'%a;b'"]:
            self.assertEqual(self.codes('select * from books where title like '+pattern), ['OL011'])
        for pattern in ["'abc%'", "':x%'", ":p", "'%abc' escape '%'", "'%' || :p", "'%unfinished"]:
            self.assertFalse(self.codes('select * from books where title like '+pattern))

    def test_products(self):
        self.assertEqual(self.codes('select * from books cross join authors'), ['OL012'])
        for sql in ['select * from books b, authors a where a.author_id=b.author_id',
                    'select book_id,title from books order by book_id,title',
                    'select * from books b join authors a on b.author_id=a.author_id']:
            self.assertFalse(self.codes(sql))

    def test_aggregate(self):
        self.assertEqual(self.codes('select distinct max(b.book_id) as n from books b'), ['OL013'])
        for sql in ['select count(distinct book_id) from books', 'select distinct title from books',
                    'select distinct count(*) from books group by title',
                    'select distinct count(*) over () from books']:
            self.assertFalse(self.codes(sql))
        self.assertEqual(self.codes('select distinct count(*), title from books group by title'),
                         ['OL031'])

    def test_mask_and_scope(self):
        for sql in ["select q'[where title like '%a']' from dual", 'select 1 from dual -- cross join t',
                    'select * from books where exists (select 1 from t where upper(x)=:v)',
                    'select * from books /* where title=123 */']:
            self.assertFalse(self.codes(sql))

    def test_extended_filter_functions(self):
        for fn in ('TRIM', 'LTRIM', 'RTRIM', 'TO_NUMBER', 'TO_CHAR', 'ABS', 'ROUND'):
            with self.subTest(fn=fn):
                base = 'select * from books b where '
                self.assertEqual(self.codes(base + fn + '(b.title) = :v'), ['OL009'])
                self.assertFalse(self.codes(base + fn + '(:v) = b.title'))
                self.assertFalse(self.codes(base + fn + '(sysdate) = :v'))
        self.assertEqual(self.codes('select * from books where round(book_id, 2)=1'), ['OL009'])
        self.assertEqual(self.codes('select * from books where trim(title) is null'), ['OL009'])

    def test_repeated_outputs(self):
        for expr in ('upper(b.title)', '(select count(*) from books)',
                     '(select max(x.id) from t x where x.id=b.id)'):
            sql = 'select '+expr+' a,\n  '+expr.upper()+' as second from books b'
            self.assertEqual([(r.line, r.column) for r in analyze(sql) if r.code == 'OL035'], [(2, 3)])
        for body in ['f(id), f(id)', "upper('A'),upper('B')", 'upper(a),upper(b)',
                     'upper(a), upper(a)||b', '(select max(x) from t),(select max(y) from t)',
                     'upper(a) from t; select upper(a)', 'upper(a) from t union select upper(a)']:
            self.assertNotIn('OL035', self.codes('select '+body+' from t'))
