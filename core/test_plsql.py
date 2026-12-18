from pathlib import Path
import unittest

from oralens import analyze


class PlsqlReview(unittest.TestCase):
    def codes(self, sql):
        return [r.code for r in analyze(sql)]

    def test_example(self):
        sql = Path(__file__).with_name('plsql_review.sql').read_text()
        self.assertEqual([x[:3] for x in analyze(sql)],
                         [('OL014', 2, 5), ('OL016', 7, 9), ('OL015', 10, 5)])

    def test_routine(self):
        sql = """create or replace function f(p_id number) return number is
            v_id number(12,2) := p_id;
            v_text varchar2(30);
            begin return v_id; end f;"""
        self.assertEqual(self.codes(sql), ['OL014'])

    def test_assignments_and_defaults(self):
        self.assertFalse(analyze('declare x number; y number default x; begin y := 1; end;'))

    def test_shadow(self):
        sql = 'declare x number; begin declare x number; begin x:=1; end; end;'
        self.assertEqual([f[:3] for f in analyze(sql)], [('OL014', 1, 9)])

    def test_capture(self):
        self.assertFalse(analyze('declare x number; procedure p is begin x:=1; end p; begin p; end;'))

    def test_exception(self):
        for body in ['null; raise;', 'log_error; null;', 'raise;', 'null; null;']:
            self.assertFalse(analyze('begin null; exception when others then '+body+' end;'))
        self.assertFalse(analyze('begin null; exception when no_data_found then null; end;'))
        self.assertEqual(self.codes('begin null; exception when no_data_found then null; '
                                    'when others then /* note */ null; end;'), ['OL015'])

    def test_branch_and_loop(self):
        sql = '''begin while a loop if b then commit work; end if;
                 loop commit; end loop; end loop; commit; end;'''
        self.assertEqual(self.codes(sql), ['OL016', 'OL016'])

    def test_routine_boundary(self):
        sql = '''begin loop declare procedure p as begin commit; end p;
                 begin p; commit; end; end loop; end;'''
        self.assertEqual(self.codes(sql), ['OL016'])

    def test_case(self):
        self.assertEqual(self.codes('begin loop x := case when a then 1 else 0 end; '
                                    'case when a then null; end case; commit; end loop; end;'), ['OL016'])

    def test_mask(self):
        sql = """declare v_unused number; begin
            -- commit; v_unused := 1;
            execute immediate q'[loop commit; end loop; v_unused]';
            dbms_output.put_line('exception when others then null; end;');
            end;"""
        self.assertEqual(self.codes(sql), ['OL014'])

    def test_incomplete_and_separate_units(self):
        self.assertFalse(analyze('declare x number; begin loop commit;'))
        self.assertEqual(self.codes('declare x number; begin null; end;\n/\nbegin x:=1; end;'), ['OL014'])

    def test_plain_sql(self):
        self.assertFalse(analyze('select case when x=1 then 1 else 2 end from t; commit;'))

    def test_parameter_shadowing(self):
        sql = '''declare x number; procedure p(x in number) is
                 begin dbms_output.put_line(x); end; begin p(1); end;'''
        self.assertEqual(self.codes(sql), ['OL014'])

    def test_quoted_reference(self):
        self.assertFalse(analyze('declare x number; begin "X" := 1; end;'))

    def test_package_body(self):
        sql = '''create or replace package body demo as
                 procedure p is v number; begin null; end p;
                 procedure q is begin loop commit; exit; end loop; end q;
                 end demo;'''
        self.assertEqual(self.codes(sql), ['OL014', 'OL016'])


class ReviewContext(unittest.TestCase):
    def message(self, sql, code):
        return next(f.message for f in analyze(sql) if f.code == code)

    def test_nested_exception(self):
        sql = """begin null; exception when others then
                 begin cleanup(); exception when others then null; end;
                 /* propagate */ raise; end;"""
        self.assertIn('inner error', self.message(sql, 'OL015'))
        self.assertNotIn('inner error', self.message(sql.replace('raise;', 'null;'), 'OL015'))

    def test_dynamic_binds(self):
        sql = "begin execute immediate 'delete from ' || tab || ' where id=:1' using k; end;"
        self.assertIn('USING', self.message(sql, 'OL021'))
        other = "begin execute immediate 'using ' || tab; execute immediate stmt using k; end;"
        self.assertNotIn('USING', self.message(other, 'OL021'))

    def test_loop_insert(self):
        sql = 'begin for i in 1..3 loop insert into demo values(i); end loop; end;'
        self.assertIn('FORALL', self.message(sql, 'OL017'))
