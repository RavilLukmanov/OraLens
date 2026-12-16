import unittest
from pathlib import Path

from oralens import analyze


class DynamicReview(unittest.TestCase):
    def codes(self, body):
        return [f.code for f in analyze('begin ' + body + '; end;')]

    def test_sample(self):
        sql = Path(__file__).with_name('plsql_dynamic.sql').read_text()
        self.assertEqual([f[:3] for f in analyze(sql)], [('OL020', 4, 5), ('OL021', 5, 5)])

    def test_package(self):
        sql = """create or replace package body demo as
          function f return number is n number;
          begin select x into n from t union all select y from u; return n; end f;
          procedure p is begin execute immediate ('a' || 'b'); end p;
        end demo;"""
        self.assertEqual([f.code for f in analyze(sql)], ['OL020', 'OL021'])

    def test_exclusions(self):
        for sql in ('select count(*) into n from t',
                    'select x bulk collect into a from t group by x',
                    'select x into n from t group by x fetch first 1 row only',
                    'select count(*) into n from (select x from t group by x)',
                    'execute immediate :stmt using a || b',
                    "execute immediate q'[select a || b from t]' into n",
                    "execute immediate 'begin null; end;' /* || x */"):
            with self.subTest(sql=sql):
                self.assertEqual(self.codes(sql), [])

    def test_loop(self):
        self.assertEqual(self.codes('loop select x into n from t group by x; end loop'),
                         ['OL017', 'OL020'])

    def test_incomplete(self):
        self.assertFalse(analyze("begin execute immediate 'a' || b;"))
