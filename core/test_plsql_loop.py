from pathlib import Path
import unittest

from oralens import analyze


class RoutineReview(unittest.TestCase):
    def codes(self, sql):
        return [r.code for r in analyze(sql)]

    def test_demo_positions(self):
        sql = Path(__file__).with_name('plsql_loop.sql').read_text()
        self.assertEqual([x[:3] for x in analyze(sql)],
                         [('OL019', 3, 5), ('OL017', 8, 9), ('OL018', 9, 38)])

    def test_loop_dml(self):
        for stmt in ['insert into t select id from s', 'update t set x=1',
                     'delete from t', 'merge into t using s on (t.id=s.id) '
                     'when matched then update set t.x=s.x']:
            self.assertEqual(self.codes('begin loop '+stmt+'; end loop; end;'),
                             ['OL026', 'OL017'] if stmt.startswith(('update', 'delete')) else ['OL017'])

    def test_loop_lookup(self):
        self.assertEqual(self.codes('begin loop select x into y from t; end loop; end;'),
                         ['OL017', 'OL034'])
        self.assertEqual(self.codes('begin loop select x into y from t; end loop; '
                                    'exception when others then raise; end;'), ['OL017'])

    def test_cursor_header_and_nested_sql(self):
        self.assertFalse(analyze('begin for r in (select * from t) loop null; end loop; end;'))
        self.assertEqual(self.codes('begin while ok loop if x then update t set x=(select max(y) from s); '
                                    'end if; end loop; end;'), ['OL026', 'OL017'])

    def test_nested_blocks_and_routines(self):
        sql = '''begin loop declare procedure p is begin delete from t; end;
                 begin p; delete from s; end; end loop; end;'''
        self.assertEqual(self.codes(sql), ['OL026', 'OL026', 'OL017'])

    def test_outside_and_dynamic(self):
        sql = "begin loop execute immediate 'delete from t'; end loop; delete from s; end;"
        self.assertEqual(self.codes(sql), ['OL026', 'OL026'])

    def test_literal_zero(self):
        for denominator in ['0', '00.00', '(-0)', '+0.0', '( 0 )', '/* ok */0']:
            self.assertEqual(self.codes('select x / '+denominator+' from t'), ['OL018'])
        for denominator in ['0.01', '0.1e2', '1', 'n', '(0+1)', 'nullif(n,0)', ':p', '0 ** 0']:
            self.assertFalse(analyze('select x / '+denominator+' from t'))

    def test_mask_and_separator(self):
        self.assertFalse(analyze("begin x:=q'[1/0]'; -- 1/0\nend;\n/\n0"))
        self.assertEqual(self.codes('begin x:=a/0; end;'), ['OL018'])

    def test_in_only(self):
        sql = '''procedure p(a number, b in varchar2, c out number, d in out nocopy number)
                 as begin c := a; end;'''
        self.assertEqual(self.codes(sql), ['OL019'])

    def test_nested_parameter_shadowing(self):
        sql = '''procedure p(n number) is procedure q(n number) is begin x:=n; end;
                 begin q(1); end;'''
        self.assertEqual([(r.code, r.column) for r in analyze(sql)], [('OL019', 13)])

    def test_default_and_capture(self):
        sql = '''procedure p(n number, m number default n, k number default round(1,2)) is
                 procedure q is begin x:=m+k; end; begin q; end;'''
        self.assertFalse(analyze(sql))

    def test_no_body(self):
        self.assertFalse(analyze('create package p as procedure q(a number); end;'))
        self.assertFalse(analyze('procedure q(a number) is begin null;'))

    def test_reopened_query(self):
        for body in ('for r in (select id from t) loop null; end loop;',
                     'open c for select id from t;',
                     'with x as (select id from t) select id into v from x;',
                     'for r in (with x as (select id from t) select * from x) loop null; end loop;'):
            with self.subTest(body=body):
                sql = 'begin loop\n  ' + body + '\nend loop; end;'
                self.assertEqual([(x.code, x.line) for x in analyze(sql)], [('OL017', 2)])
                self.assertNotIn('OL017', self.codes('begin '+body+' end;'))
        for body in ('open c for sql_text;', 'for i in 1..10 loop null; end loop;',
                     "v := 'open c for select x from t';", 'open c; close c;'):
            self.assertNotIn('OL017', self.codes('begin loop '+body+' end loop; end;'))
