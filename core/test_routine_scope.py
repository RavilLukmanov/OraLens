from pathlib import Path
import unittest

from oralens import analyze


class RoutineScope(unittest.TestCase):
    def example(self, file, code, column):
        text = Path(__file__).with_name(file + '.sql').read_text(encoding='utf-8')
        self.assertEqual([(r.code, r.line, r.column) for r in analyze(text)], [(code, 2, column)])

    def test_handler(self):
        self.example('handler_status', 'OL032', 11)
        for body in ('return -1;', 'return null;', 'ok := false;', 'rc := /*note*/ 0;'):
            sql = 'function f return number is begin return 1; exception when others then ' + body + ' end;'
            self.assertEqual([r.code for r in analyze(sql)], ['OL032'])
        for body in ('log_error; return 0;', 'rc := sqlcode;', 'return sqlerrm;',
                     'rc:=0; raise;', 'raise;', 'return get_status();', 'null;'):
            sql = 'begin null; exception when others then ' + body + ' end;'
            self.assertNotIn('OL032', [r.code for r in analyze(sql)])
        self.assertFalse(analyze('begin null; exception when others then rc:=0;'))

    def test_cursor(self):
        self.example('cursor_scope', 'OL033', 3)
        base = 'declare cursor c is select id from t; begin '
        for body in ('open c; close c;', 'for r in c loop null; end loop;',
                     'open c; begin close c; end;', 'open c; exception when others then close c; raise;'):
            self.assertNotIn('OL033', [r.code for r in analyze(base + body + ' end;')], body)
        for sql in ('begin open rc for select 1 from dual; end;',
                    'begin open pkg.c; end;', base + 'open c;',
                    "begin execute immediate 'open c;'; end;"):
            self.assertFalse(analyze(sql), sql)
        for body in ('open c; close c; open c;', 'open c; -- close c;\n null;',
                     'open c; declare cursor c is select id from u; begin open c; close c; end;'):
            self.assertEqual([r.code for r in analyze(base + body + ' end;')], ['OL033'], body)

    def test_select_scope(self):
        self.example('select_scope', 'OL034', 3)
        query = 'select a.x into v from t a where a.id=:id;'
        def hits(sql):
            return sum(r.code == 'OL034' for r in analyze(sql))
        for handler in ('', 'exception when no_data_found then raise;',
                        'exception when too_many_rows then raise;', 'exception when value_error then raise;'):
            self.assertEqual(hits('begin ' + query + handler + ' end;'), 1)
        for handler in ('when others then raise;', 'when no_data_found or too_many_rows then raise;',
                        'when no_data_found then raise; when too_many_rows then raise;'):
            self.assertEqual(hits('begin begin ' + query + ' end; exception ' + handler + ' end;'), 0)
        self.assertEqual(hits('begin begin ' + query + ' exception when no_data_found then raise; '
                              'end; exception when too_many_rows then raise; end;'), 0)
        self.assertEqual(hits('begin begin null; exception when others then raise; end; ' + query + ' end;'), 1)
        self.assertEqual(hits('declare procedure p is begin ' + query + ' end; begin null; '
                              'exception when others then raise; end;'), 1)
        self.assertEqual(hits('begin ' + query), 0)

    def test_select_exclusions(self):
        for stmt in ('select count(*) into v from t', 'select max(x) into v from t',
                     'select x bulk collect into v from t', 'select dummy into v from dual',
                     'select x into v from t group by x', 'select x into v from t where rownum=1',
                     'select x into v from t fetch first 1 row only', 'select x into v from t union select x from s'):
            self.assertNotIn('OL034', [r.code for r in analyze('begin ' + stmt + '; end;')], stmt)
