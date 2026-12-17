import unittest
from itertools import product
from formatter import format_sql, parse_select, signature


class FormatterTests(unittest.TestCase):
    def test_layout(self):
        sql = "SELECT a.id,b.title FROM authors a LEFT JOIN books b ON b.id=a.id WHERE b.n=1 AND b.x BETWEEN 2 AND 3 ORDER BY a.id;"
        self.assertEqual(format_sql(sql), """select a.id,
       b.title
  from authors a
  left join books b
    on b.id=a.id
 where b.n=1
   and b.x between 2 and 3
order by a.id;""")

    def test_tree(self):
        tree = parse_select("select round(x,2), y from t where (a=1 or b=2) and c=3")
        self.assertEqual(tree.clauses[0].parts, ('round(x,2)', 'y'))
        self.assertEqual(tree.clauses[-1].parts, ('(a=1 or b=2)', 'and c=3'))

    def test_preservation(self):
        sql = """-- Keep SELECT
SELECT "Order", N'WHERE a;  b', 'it''s AND', :from, MixedName FROM "Table" """
        out = format_sql(sql)
        for text in ['-- Keep SELECT', '"Order"', "N'WHERE a;  b'", "'it''s AND'", ':from', 'MixedName']:
            self.assertIn(text, out)

    def test_options(self):
        sql = "select x,y,sum(nvl(p,0)) from t where x=1 and(y=2 or z=3) group by x,y having sum(p)>0 order by x,y"
        for opts in product(('lower','upper'), (2,4,8), ('leading','trailing'), (True,False)):
            with self.subTest(opts=opts):
                result = format_sql(sql, *opts)
                self.assertEqual(signature(sql), signature(result))
                self.assertEqual(result, format_sql(result, *opts))

    def test_refusals(self):
        for sql in ['', 'begin null; end;', 'select a from t; select b from t',
                    "select 'oops from t", 'select (a from t', 'select /*+ FULL(t) */ a from t',
                    'select a from (select * from t union select * from u)', 'select a -- x\nfrom t',
                    "select q'[hello]' from dual", 'update t set x=1']:
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                format_sql(sql)


class ScriptTests(unittest.TestCase):
    def fmt(self, sql, *args):
        from formatter import format_script
        return format_script(sql, *args)

    def test_ten_queries(self):
        sql = "SELECT a,b FROM t;" * 10
        result = self.fmt(sql)
        self.assertEqual(result['count'], 10)
        self.assertEqual(result['formatted'].count('select a,'), 10)
        self.assertEqual(self.fmt(result['formatted']), dict(result, end=len(result['formatted'])))

    def test_trivia(self):
        gap = " -- ; note\n\n/* SELECT ; */\n"
        sql = """SELECT 'a;b', "semi;colon" FROM t;""" + gap + "SELECT x FROM b -- end"
        result = self.fmt(sql)
        self.assertEqual(result['count'], 2)
        self.assertIn(gap, result['formatted'])
        self.assertTrue(result['formatted'].endswith(' -- end'))

    def test_current(self):
        sql = "-- 📌\nSELECT a FROM t;\n-- note\nSELECT b FROM u;"
        for cursor, expected in [(0,'a'),(sql.index(';')+1,'a'),(sql.index('note'),'b'),
                                 (sql.index('b FROM'),'b'), (len(sql),'b')]:
            result = self.fmt(sql, 'current', cursor, cursor)
            self.assertTrue(result['formatted'].startswith('select '+expected))

    def test_selection(self):
        before, body, after = 'SELECT x FROM a;\n', 'SELECT y FROM b;', '\n-- keep'
        result = self.fmt(before+body+after, 'selection', len(before), len(before+body))
        self.assertEqual(result['formatted'], 'select y\n  from b;')
        self.assertEqual((result['start'],result['end']), (len(before),len(before+body)))

    def test_reject_partial_or_unsupported(self):
        with self.assertRaisesRegex(ValueError, 'Statement 2'):
            self.fmt('select x from a; update b set x=2;')
        with self.assertRaises(ValueError):
            self.fmt("SELECT 'SELECT x FROM t' FROM dual", 'selection', 8, 23)
        with self.assertRaises(ValueError):
            self.fmt('select 1 from dual', 'selection', 0, 0)

    def test_nested_options(self):
        from pathlib import Path
        demo = Path(__file__).with_name('format_nested.sql').read_text(encoding='utf-8')
        for sql in (demo, 'select a from (select * from t)',
                    "select case a when 1 then case when b=1 and c=2 then 'END' end else :v end x from t",
                    "with a as (select 'A\nB' x from dual), b as (select x from a) select x from b",
                    'select (select count(*) from t where id=a.id) n from a'):
            for opts in product(('lower','upper'), (2,4,8), ('leading','trailing'), (True,False)):
                with self.subTest(sql=sql, opts=opts):
                    result = format_sql(sql, *opts)
                    self.assertEqual(signature(sql), signature(result))
                    self.assertEqual(result, format_sql(result, *opts))
        self.assertIn('where exists (\n', format_sql(demo))

    def test_nested_rejections(self):
        for sql in ('with a as (select x from t)', 'select case when x=2 then x from t',
                    'select 1 from (select /*+ hint */ x from t)',
                    'select * from (' * 14 + 'select x from t' + ')' * 14):
            with self.assertRaises(ValueError):
                self.fmt(sql)
