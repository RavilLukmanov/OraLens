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
        for body in ["v := get_sql();",
                     "v := 'delete from t'; if ok then v := 'x'; end if;",
                     "v := 'delete from t'; change_sql(v);", "v := 'x'; v := v || :input;"]:
            sql = 'begin '+body+' execute immediate v; end;'
            self.assertIsNone(list(sites(Source(sql)))[0].value)
        sql = "begin v:='abc';" + 'v:=v||v;'*40 + 'execute immediate v; end;'
        self.assertIsNone(list(sites(Source(sql)))[0].value)

    def test_findings_map_to_definitions(self):
        sql = """begin
        s := q'[select 'x' from dual]';
        s := s || ' where ''a'' = null';
        open c for s;
        end;"""
        rows = analyze(sql)
        self.assertEqual([x[:3] for x in rows], [('OL005', 3, sql.splitlines()[2].index('= null')+1)])
        self.assertTrue(rows[0].message.startswith('Dynamic SQL'))

    def test_no_partial_or_recursive_analysis(self):
        for body in ["open c for 'select * from t where x=null' || runtime_value;",
                     "execute immediate q'[begin execute immediate 'delete from t'; end;]' ;",
                     "execute immediate 'delete from t; delete from s';"]:
            self.assertFalse(analyze('begin '+body+' end;'))
        self.assertEqual([f.code for f in analyze("begin execute immediate 'delete from t'; end;")], ['OL026'])

    def test_partial_chain(self):
        sql = """begin
        s := 'select ''{{X}}'' from dual where n=' || x;
        s := s || ' or m=' || X;
        open c for s using y;
        end;"""
        value = next(sites(Source(sql))).value
        self.assertEqual(value.text.count('{{X}}'), 3)
        self.assertEqual([name for _, _, name in value.slots], ['X', 'X'])
        for a, b, name in value.slots:
            self.assertEqual(value.text[a:b], '{{X}}')
            self.assertEqual(sql[value.offsets[a]].upper(), name)
        self.assertFalse(analyze(sql))

    def test_partial_never_emits_dml_diagnostic(self):
        sql = "begin v:='delete from t' || suffix; execute immediate v; end;"
        self.assertTrue(next(sites(Source(sql))).value.slots)
        self.assertFalse(analyze(sql))
        partial = next(sites(Source("open c for 'select '||get_name();"))).value
        self.assertEqual(partial.text, 'select {{@CALL_L1_C23}}')
        self.assertFalse(analyze("open c for 'delete from t '||get_name();"))
        self.assertIsNone(next(sites(Source("open c for get_name();"))).value)

    def test_nested_accumulation(self):
        sql = """begin s := 'select ';
        if a then
          if b then s := s || '1'; else s := s || '2'; end if;
        elsif c then s := s || '3';
        elsif d then s := s || '4';
        else s := s || '5'; end if;
        s := s || ' from dual';
        open c for s; end;"""
        paths = list(sites(Source(sql)))
        self.assertEqual([x.branch for x in paths],
                         ['IF / IF', 'IF / ELSE', 'ELSIF 1', 'ELSIF 2', 'ELSE'])
        self.assertEqual([x.value.text for x in paths],
                         [f'select {i} from dual' for i in range(1, 6)])

    def test_branch_limits(self):
        for n in (16, 17):
            sql = "if a then s:='select 0 from dual';" + (
                "elsif b then s:='select 1 from dual';" * (n-2)
            ) + "else s:='select 2 from dual'; end if; open c for s;"
            paths = list(sites(Source(sql)))
            if n == 16:
                self.assertEqual(len(paths), 16)
            else:
                self.assertEqual(len(paths), 1)
                self.assertIsNone(paths[0].value)

    def test_path_offsets(self):
        sql = """s := 'select * from books';
        if flag then s := s || ' where x = null';
        elsif other then s := s || ' where y = null';
        else s := s || ' where z is null'; end if;
        open c for s;"""
        rows = [r for r in analyze(sql) if r.code == 'OL005']
        self.assertEqual([r.line for r in rows], [2, 3])
        self.assertIn('ELSIF 1', rows[1].message)

    def test_opaque_calls(self):
        sql = """open c for 'select '||pkg.f(g(1,2), 'a'||'b')||','||pkg.f(3)||' from dual';"""
        value = next(sites(Source(sql))).value
        self.assertEqual(len(value.slots), 2)
        self.assertNotEqual(value.slots[0][2], value.slots[1][2])
        self.assertNotIn('pkg', value.text)
        self.assertIsNone(next(sites(Source("open c for 'select '||f(x;"))).value)

    def test_case_expression_and_statement(self):
        for body in [
            "s := 'select ' || case k when 1 then 'a' when 2 then 'b' else 'c' end || ' from t';",
            """s := 'select ';
            case when k=1 then s:=s||'a';
                 when k=2 then s:=s||'b';
                 else s:=s||'c'; end case;
            s:=s||' from t';""",
        ]:
            rows = list(sites(Source("begin "+body+" open c for s; end;")))
            self.assertEqual([x.branch for x in rows], ['CASE WHEN 1', 'CASE WHEN 2', 'CASE ELSE'])
            self.assertEqual([x.value.text for x in rows], ['select '+c+' from t' for c in 'abc'])

    def test_case_offsets_and_limits(self):
        sql = """execute immediate case when flag then 'delete from books'
            else 'select * from books where id=null' end;"""
        self.assertEqual([(r.code, r.line) for r in analyze(sql)], [('OL026', 1), ('OL005', 2)])
        for body in ["when x then 'x'", "when x then case when y then 'y' else 'z' end else 'n'",
                     "when x then 'x' " * 16 + "else 'y'"]:
            self.assertIsNone(next(sites(Source('open c for case '+body+' end;'))).value)

    def test_local_modes(self):
        def probe(params, args, body='null', extra=''):
            sql = f"""declare s varchar2(200); v varchar2(200);
                procedure inspect({params}) is begin {body}; end;
                {extra}
                begin s:='select 1 from dual'; inspect({args}); open c for s; end;"""
            return next(sites(Source(sql)))

        for mode in ('', 'in'):
            row = probe('a '+mode+' varchar2', 's')
            self.assertEqual(row.value.text, 'select 1 from dual')
            self.assertIn('IN', row.note)
        params = 'a in varchar2, b out nocopy varchar2'
        self.assertEqual(probe(params, 'b=>v, a=>s', 'b:=a').value.text, 'select 1 from dual')
        for args in ('v,s', 's,s', 's', 'b=>s,a=>v', 's, v,', 's, f(v)', 'a=>s,a=>v'):
            self.assertIsNone(probe(params, args).value)
        for mode in ('out', 'in out'):
            self.assertIsNone(probe('a '+mode+' varchar2', 's').value)
        for body in ("s:='delete from t'", 'mutate(s)'):
            self.assertIsNone(probe('a varchar2', 's', body).value)
        self.assertIsNone(probe('a varchar2', 's', extra='procedure inspect(a number) is begin null; end;').value)
