from pathlib import Path
import unittest

from oralens import analyze


class ScopeTests(unittest.TestCase):
    def hits(self, sql):
        return [(f.line, f.column) for f in analyze(sql) if f.code == 'OL026']

    def test_examples(self):
        sql = Path(__file__).with_name('dml_scope.sql').read_text(encoding='utf-8')
        self.assertEqual(self.hits(sql), [(2, 1), (3, 1), (10, 1), (11, 1)])

    def test_scope(self):
        for sql in ('delete t', 'delete from demo.t a returning id into :id',
                    "update t set x=q'[; where id=1]' /* where */",
                    'update t a set a.x=(select max(x) from u where u.id=a.id)',
                    'update t set x=case when id=1 then 2 else 3 end'):
            self.assertEqual(self.hits(sql), [(1, 1)], sql)
        for sql in ('update t set x=1 where exists(select 1 from u)',
                    'delete from t where current of c', 'select * from t for update',
                    'begin null; delete from t where id=:id; end;', 'delete from', 'update t set x=',
                    'merge into t using s on (s.id=t.id) when matched then update set t.x=1',
                    "select 'delete from t' from dual", 'delete from (select * from t where x=1)'):
            self.assertFalse(self.hits(sql), sql)

    def test_script(self):
        self.assertEqual(self.hits('begin null; delete t; end;\n/\n  delete t;'), [(1, 13), (3, 3)])

    def test_procedural_boundaries(self):
        for sql in ('begin delete from t; end;',
                    'begin if ok then update t set x=1; end if; end;',
                    'begin if ok then null; else delete t; end if; end;',
                    'begin loop delete t; exit; end loop; end;',
                    'begin null; delete t where 1=1; end;'):
            self.assertEqual(len(self.hits(sql)), 1, sql)
        for sql in ('begin select id into x from t for update; end;',
                    'begin merge into t using s on (s.id=t.id) when matched then update set t.x=1; end;',
                    "begin x:=q'[delete t;]'; end;",
                    'begin if ok then update t set x=1 where id=:id; end if; end;'):
            self.assertFalse(self.hits(sql), sql)

    def test_quoted_names(self):
        for sql in ('delete from "Books"', 'delete from "Demo"."Books" "B"',
                    'update "Books" set "Title"=:title', 'delete from "A""B"',
                    'delete from "WHERE"', 'update demo."Books" "B" set "B"."Title"=:title'):
            self.assertEqual(self.hits(sql), [(1, 1)], sql)
        for sql in ("delete from 'invalid'", 'delete from ""',
                    'delete from "WHERE" where id=:key',
                    'update "Books" set "Title"=:title where "ID"=:key'):
            self.assertFalse(self.hits(sql), sql)

    def test_case_and_locations(self):
        sql = 'begin case when ok then delete t; else update t set x=1; end case; end;'
        self.assertEqual(self.hits(sql), [(1, sql.index('delete')+1), (1, sql.index('update')+1)])
        sql = "/* 😀 */ delete from t;\r\n  update t set x=1;"
        self.assertEqual(self.hits(sql), [(1, sql.index('delete')+1), (2, 3)])

    def test_constant_truth(self):
        for clause in ('1=1', '(-2) < 0', '1<>2', '1!=2', '3>=3', '2<=3',
                       '1=1 or id=:p', '(id=1 or 1=1) and 2 > 1',
                       'id=:p and flag=2 or 1=1', '1 /* filter */ = 1'):
            for verb in ('update t set x=1', 'delete from t'):
                self.assertEqual(self.hits(verb + ' where ' + clause), [(1, 1)], clause)

    def test_restricted_or_unknown(self):
        for clause in ('1=0', '1=1 and id=:p', 'id=id', ':p=:p', 'null=null',
                       '1=1 and (id=2 or id=3)', 'id=1 or 1=1 and flag=:v',
                       '1=1 and exists (select 1 from t)', 'not (1=1)',
                       '1=1 and x between 1 and 2', '1=1 and rownum <= 1',
                       "x='1=1'", '1=1 and case when 1=1 then x end = 2',
                       '1=1 and id in (1,2)', '1=1 and x is null'):
            self.assertFalse(self.hits('delete from t where ' + clause), clause)

    def test_depth(self):
        self.assertEqual(self.hits('delete from t where ' + '(' * 1500 + '1=1' + ')' * 1500),
                         [(1, 1)])
