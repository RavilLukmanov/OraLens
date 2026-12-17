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
