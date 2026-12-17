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

    def test_append_and_map(self):
        sql = """begin
        a := 'select ';
        b := a || q'[title from books]';
        b := b || ' where title = null';
        open c for b;
        execute immediate ('delete ' || 'from books');
        end;"""
        a, b = sites(Source(sql))
        self.assertEqual(a.value.text, 'select title from books where title = null')
        self.assertEqual(a.value.offsets[a.value.text.index('=')], sql.index('= null'))
        self.assertEqual(b.value.text, 'delete from books')

    def test_unknown_or_interrupted(self):
        for body in ["v := 'delete from t' || suffix;", "v := get_sql();",
                     "v := 'delete from t'; if ok then v := 'x'; end if;",
                     "v := 'delete from t'; change_sql(v);", "v := 'x'; v := v || :input;"]:
            sql = 'begin '+body+' execute immediate v; end;'
            self.assertIsNone(list(sites(Source(sql)))[0].value)
        sql = "begin v:='abc';" + 'v:=v||v;'*40 + 'execute immediate v; end;'
        self.assertIsNone(list(sites(Source(sql)))[0].value)
