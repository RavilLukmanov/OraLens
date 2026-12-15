from pathlib import Path
import unittest
from dependencies import dependencies


class Dependencies(unittest.TestCase):
    def pairs(self, sql):
        return [(r['operation'], r['name']) for r in dependencies(sql)['rows']]

    def test_synthetic_package(self):
        rows = dependencies(Path(__file__).with_name('dependencies.sql').read_text())['rows']
        self.assertEqual(len(rows), 8)
        self.assertEqual(rows[0]['context'], 'DEMO.REPORTING.REFRESH_TITLES')
        self.assertEqual(rows[2]['context'], rows[3]['name'])
        self.assertEqual(rows[3]['context'], rows[6]['name'])
        self.assertEqual((rows[2]['line'], rows[2]['column']), (8, 46))

    def test_merge(self):
        sql = '''merge into demo.target t using demo.source s on (t.id=s.id)
                 when matched then update set t.a=s.a delete where t.a=0
                 when not matched then insert (id) values (s.id);'''
        self.assertEqual(self.pairs(sql), [('MERGE', 'DEMO.TARGET'), ('SELECT', 'DEMO.SOURCE')])

    def test_nested_sources(self):
        sql = 'update x set val=(select max(val) from y) where exists(select 1 from z); delete from t;'
        self.assertEqual(self.pairs(sql), [('UPDATE','X'),('SELECT','Y'),('SELECT','Z'),('DELETE','T')])

    def test_dynamic_and_comments(self):
        self.assertFalse(self.pairs("begin execute immediate q'[delete from abc]'; -- update xyz\n null; end;"))

    def test_comma_and_extract(self):
        sql = 'select extract(year from d), n from a, b where a.id=b.id order by n,d'
        self.assertEqual(self.pairs(sql), [('SELECT','A'),('SELECT','B')])

    def test_local_and_qualified_calls(self):
        sql = '''declare function get_n return number is begin return 3; end;
                 begin pkg.log_value(get_n()); end;'''
        self.assertEqual(self.pairs(sql), [('CALL','PKG.LOG_VALUE'),('CALL','GET_N')])

    def test_scoped_cte(self):
        sql = 'select * from (with a as (select 1 from dual) select * from a) v join a on 1=1;select * from a'
        self.assertEqual([x['kind'] for x in dependencies(sql)['rows']],
                         ['Table / view','CTE','Table / view','Table / view'])

    def test_distinct_cte_locations(self):
        rows = dependencies('with a as (select * from a.x) select * from a; '*2)['rows']
        self.assertNotEqual(rows[1]['name'], rows[3]['name'])

    def test_truncation(self):
        data = dependencies('select * from demo.t;\n'*2001)
        self.assertTrue(data['truncated'])
        self.assertEqual(len(data['rows']), 2000)
