import unittest
from dynamic_sql import sites
from oralens import Source, analyze


class DynamicReview(unittest.TestCase):
    def test_literal_positions(self):
        for literal in ["'select ''a'' from t'", "N'select ''a'' from t'",
                        "q'[select 'a' from t]'", "nq'!select 'a' from t!'"]:
            sql = 'begin execute immediate '+literal+' into v; end;'
            value = list(sites(Source(sql)))[0].value
            self.assertEqual(value.text, "select 'a' from t")
            self.assertEqual(value.offsets[value.text.index('from')], sql.index('from'))

    def test_sinks(self):
        sql = """begin -- execute immediate 'delete from t';
        open c for select 1 from dual;
        v := 'open c for x;';
        open c for q'{select :1 from dual}' using n;
        execute immediate stmt;
        end;"""
        a, b = sites(Source(sql))
        self.assertEqual(a.value.text, 'select :1 from dual')
        self.assertIsNone(b.value)
        self.assertFalse(list(sites(Source("execute immediate 'unclosed;"))))
