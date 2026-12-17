from pathlib import Path
import unittest

from oralens import analyze


class ScopeTests(unittest.TestCase):
    def hits(self, sql):
        return [(f.line, f.column) for f in analyze(sql) if f.code == 'OL026']

    def test_examples(self):
        sql = Path(__file__).with_name('dml_scope.sql').read_text(encoding='utf-8')
        self.assertEqual(self.hits(sql), [(2, 1), (3, 1)])

    def test_scope(self):
        for sql in ('delete t', 'delete from demo.t a returning id into :id',
                    "update t set x=q'[; where id=1]' /* where */",
                    'update t a set a.x=(select max(x) from u where u.id=a.id)',
                    'update t set x=case when id=1 then 2 else 3 end'):
            self.assertEqual(self.hits(sql), [(1, 1)], sql)
        for sql in ('update t set x=1 where exists(select 1 from u)',
                    'delete from t where current of c', 'select * from t for update',
                    'begin null; delete from t; end;', 'delete from', 'update t set x=',
                    'merge into t using s on (s.id=t.id) when matched then update set t.x=1',
                    "select 'delete from t' from dual", 'delete from (select * from t where x=1)'):
            self.assertFalse(self.hits(sql), sql)

    def test_script(self):
        self.assertEqual(self.hits('begin null; delete t; end;\n/\n  delete t;'), [(3, 3)])
