import base64
import http.client
import json
import re
import threading
import unittest

from desktop import Handler, HTTPServer, ROOT, TOKEN


class StartupTests(unittest.TestCase):
    def test_browser_handoff(self):
        import desktop
        from unittest.mock import patch
        for enabled, result in [(True, True), (True, False), (True, OSError()),
                                (True, desktop.webbrowser.Error()), (False, None)]:
            with self.subTest(enabled=enabled, result=result), patch('desktop.HTTPServer') as server, \
                    patch('desktop.webbrowser.open') as launch, patch('builtins.print') as output:
                instance = server.return_value.__enter__.return_value
                instance.server_port = 43210
                if isinstance(result, Exception):
                    launch.side_effect = result
                else:
                    launch.return_value = result
                desktop.serve(open_browser=enabled)
                instance.serve_forever.assert_called_once_with()
                if enabled:
                    launch.assert_called_once_with('http://127.0.0.1:43210/#' + TOKEN)
                else:
                    launch.assert_not_called()
                fallback = any('Browser unavailable' in str(c.args[0]) for c in output.call_args_list)
                self.assertEqual(fallback, enabled and result is not True)


class DesktopTests(unittest.TestCase):
    def setUp(self):
        server = HTTPServer(('127.0.0.1', 0), Handler)
        server.address = '127.0.0.1:' + str(server.server_port)
        self.origin = 'http://' + server.address
        self.client = http.client.HTTPConnection(server.address, timeout=5)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.addCleanup(self.client.close)

    def test_page_policy(self):
        nonces = set()
        for _ in range(2):
            self.client.request('GET', '/')
            response = self.client.getresponse()
            page = response.read().decode()
            nonce = re.search(r'<script nonce="([a-f0-9]{32})">', page)[1]
            nonces.add(nonce)
            self.assertIn(f"script-src 'nonce-{nonce}';", response.getheader('Content-Security-Policy'))
            self.assertEqual(response.getheader('Referrer-Policy'), 'no-referrer')
            self.assertEqual(response.getheader('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(len(nonces), 2)

    def test_severity(self):
        from desktop import RULES, REVIEW_RULES, WARNING_RULES, review
        self.assertEqual(REVIEW_RULES | WARNING_RULES, set(RULES))
        self.assertFalse(REVIEW_RULES & WARNING_RULES)
        result = review(dict(sql='delete from t; select 1 from t where x>5 and x>1;'))
        self.assertEqual([(r['code'], r['severity']) for r in result['findings']],
                         [('OL026', 'warning'), ('OL023', 'review')])

    def test_examples(self):
        self.client.request('GET', '/')
        page = self.client.getresponse().read().decode()
        sql = re.search('<textarea[^>]*>(.*?)</textarea>', page, re.S)[1]
        headers = {'Origin': self.origin, 'X-OraLens': TOKEN}
        self.client.request('POST', '/', json.dumps(dict(sql=sql)), headers)
        result = json.load(self.client.getresponse())
        self.assertEqual([x['code'] for x in result['findings']], ['OL004', 'OL005'])
        core = ROOT / 'core'
        body = base64.b64encode((core / 'columns.csv').read_bytes()).decode()
        payload = dict(sql=(core / 'not_in.sql').read_text(), file='columns.csv', body=body)
        self.client.request('POST', '/', json.dumps(payload), headers)
        result = json.load(self.client.getresponse())
        self.assertEqual(result['columns'], 5)
        self.assertEqual(result['findings'][0]['code'], 'OL002')

    def test_connection_notice(self):
        from unittest.mock import patch
        headers = {'Origin': self.origin, 'X-OraLens': TOKEN}
        with patch('builtins.print') as output:
            for body, auth, status in [('{}', {}, 403), ('{', headers, 400),
                                       ('{"sql":"select 1 from dual"}', headers, 200),
                                       ('{"sql":"select 2 from dual"}', headers, 200)]:
                self.client.request('POST', '/', body, auth)
                with self.client.getresponse() as response:
                    response.read()
                    self.assertEqual(response.status, status)
                if status != 200:
                    output.assert_not_called()
            output.assert_called_once_with('Editor connected.', flush=True)

    def test_session_header_required(self):
        self.client.request('POST', '/', '{}', {'Origin': self.origin})
        with self.client.getresponse() as response:
            self.assertEqual(response.status, 403)
            response.read()

    def test_foreign_origin(self):
        self.client.request('POST', '/', '{}', {'Origin': 'https://example.org', 'X-OraLens': TOKEN})
        with self.client.getresponse() as response:
            self.assertEqual(response.status, 403)
            response.read()


class OverviewTests(unittest.TestCase):
    def test_function(self):
        from desktop import review
        sql = """-- select
        create or replace editionable function demo return number is
        begin
          select 1 into n from dual where 'join' = 'join';
          return n;
        end;"""
        result = review({'sql': sql})
        self.assertEqual(result['overview'], dict(kind='Function', lines=6, selects=1, joins=0))
        self.assertNotIn('OL002', result['rules'])

    def test_kinds(self):
        from desktop import overview
        for sql, kind in [('/* begin */ select 1 from dual', 'SQL'),
                          ('CREATE PACKAGE BODY p AS', 'Package Body'),
                          ('declare x number;', 'Anonymous block')]:
            self.assertEqual(overview(sql)['kind'], kind)


class ImportTests(unittest.TestCase):
    def test_sample(self):
        from desktop import review
        catalog = review({'action': 'inspect', 'sample': True})
        self.assertEqual(len(catalog['rows']), 5)
        self.assertIn(['DEMO','BOOKS','AUTHOR_ID','NUMBER','Y'], catalog['rows'])
        sql = catalog['example']
        self.assertEqual(review({'sql': sql})['findings'], [])
        self.assertEqual(review({'sql': sql, 'sample': True})['findings'][0]['code'], 'OL002')

    def test_csv_inspection(self):
        from desktop import review
        csv_data = (ROOT / 'core' / 'columns.csv').read_bytes()
        result = review(dict(action='inspect', file='data.csv',
                             body=base64.b64encode(csv_data).decode()))
        self.assertEqual(result['rows'], review(dict(action='inspect', sample=True))['rows'])
        self.assertIsNone(result['example'])

    def test_missing_headers(self):
        from desktop import review
        with self.assertRaises(ValueError):
            review(dict(action='inspect', file='bad.csv', body='YQo='))


class ComparisonTests(unittest.TestCase):
    def compare(self, before, after):
        from desktop import review
        return review(dict(action='compare', before=before, after=after))

    def test_equal_and_line_endings(self):
        self.assertEqual(self.compare('a\r\nb', 'a\nb')['changes'], [])
        self.assertEqual(self.compare('a', 'a\n')['added'], 1)

    def test_empty(self):
        self.assertEqual(self.compare('', 'one\ntwo')['added'], 2)
        self.assertEqual(self.compare('one', '')['removed'], 1)

    def test_positions(self):
        result = self.compare('a\nb\nc\nd\ne', 'a\nB\nextra\nc\ne')
        self.assertEqual(result, dict(added=1, removed=1, modified=1,
                                     changes=[[1, 2, 1, 3], [3, 4, 4, 4]]))

    def test_preserve_text(self):
        self.assertEqual(self.compare("select 'a  b'", "select 'a b'")['modified'], 1)
        self.assertEqual(self.compare('-- Note', '-- note')['modified'], 1)

    def test_large_repeated_block(self):
        rows = ['same'] * 3000
        changed = rows.copy()
        changed[1499] = 'new'
        self.assertEqual(self.compare('\n'.join(rows), '\n'.join(changed))['changes'],
                         [[1499, 1500, 1499, 1500]])

    def test_limits(self):
        with self.assertRaises(ValueError):
            self.compare(None, 'SQL')
        with self.assertRaises(ValueError):
            self.compare('x\n' * 20000, '')


class FormattingTests(unittest.TestCase):
    def test_preview(self):
        from desktop import review
        source = 'select x,y from t'
        data = dict(action='format', sql=source, case='upper', indent=4,
                    comma='leading', align=False)
        self.assertEqual(review(data)['formatted'], 'SELECT x\n  , y\nFROM t')
        self.assertEqual(data['sql'], source)

    def test_invalid_settings(self):
        from desktop import review
        with self.assertRaises(ValueError):
            review(dict(action='format', sql='select x from t', indent=-1))


class ColumnSourceTests(unittest.TestCase):
    def refs(self, sql):
        from desktop import review
        return review(dict(sql=sql, sample=True))['sources']

    def test_nested_alias_and_location(self):
        refs = self.refs('select b.title from books b where exists (\n'
                         'select b.name from authors b where b.author_id=1)')
        self.assertEqual([r['target'] for r in refs], ['DEMO.BOOKS.TITLE', 'DEMO.AUTHORS.NAME'])
        self.assertEqual((refs[1]['line'], refs[1]['column']), (2, 8))

    def test_join(self):
        refs = self.refs('select a.name as writer, title, author_id, b.name '
                         'from demo.authors a left join books b on b.author_id=a.author_id')
        self.assertEqual([r['status'] for r in refs], ['resolved', 'resolved', 'ambiguous', 'unresolved'])

    def test_cte(self):
        refs = self.refs('with books as (select name from authors) select b.title from books b')
        self.assertEqual([r['target'] for r in refs], ['DEMO.AUTHORS.NAME', None])

    def test_union_and_statement(self):
        refs = self.refs('select x.name from authors x union all select x.title from books x; '
                         'select x.name from books b')
        self.assertEqual([r['target'] for r in refs], ['DEMO.AUTHORS.NAME', 'DEMO.BOOKS.TITLE', None])

    def test_derived_and_outer(self):
        refs = self.refs('select d.title from (select b.title from books b) d')
        self.assertEqual([r['target'] for r in refs], ['DEMO.BOOKS.TITLE'] * 2)

    def test_ambiguous_owner(self):
        from core.aliases import column_sources
        from core.oralens import Source
        catalog = {(owner, 'BOOKS', 'TITLE'): True for owner in ('A', 'B')}
        refs = column_sources(Source('select title from books'), catalog)
        self.assertEqual(next(refs)['status'], 'unresolved')

    def test_expressions_and_comments(self):
        refs = self.refs("select 'b.title', upper(b.title), /* b.name */ b.title t from books b")
        self.assertEqual([r['target'] for r in refs], ['DEMO.BOOKS.TITLE'])

    def test_limit_and_no_catalog(self):
        from desktop import review
        sql = 'select title from books;' * 501
        self.assertEqual(review(dict(sql=sql))['sources'], [])
        report = review(dict(sql=sql, sample=True))
        self.assertEqual(len(report['sources']), 500)
        self.assertTrue(report['sources_truncated'])

    def test_correlated_projection(self):
        refs = self.refs('select (select b.title from authors a) from books b')
        self.assertEqual(refs[0]['target'], 'DEMO.BOOKS.TITLE')

    def test_local_unknown_hides_outer(self):
        refs = self.refs('select (select b.title from unknown_table b) from books b')
        self.assertEqual(refs[0]['status'], 'unresolved')

    def test_no_correlation_into_cte(self):
        refs = self.refs('with x as (select b.title from authors a) select b.title from books b')
        self.assertEqual([r['target'] for r in refs], [None, 'DEMO.BOOKS.TITLE'])

    def test_plsql_cardinality_and_dynamic_sql(self):
        from desktop import review
        sql = "begin select count(*) into n from t group by k; execute immediate 'drop table ' || t; end;"
        report = review(dict(sql=sql))
        self.assertEqual([f['code'] for f in report['findings']], ['OL020', 'OL021'])

    def test_grouped_join_locations(self):
        from desktop import review
        sql = (ROOT / 'core/grouped_joins.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line'], r['column']) for r in rows],
                             [('OL004', 4, 8), ('OL004', 9, 7)])

    def test_disconnected_sources(self):
        from desktop import review
        sql = (ROOT / 'core/disconnected.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line'], r['column']) for r in rows],
                             [('OL025', 3, 20)])

    def test_dml_scope(self):
        from desktop import review
        sql = (ROOT / 'core/dml_scope.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL026', 2), ('OL026', 3), ('OL026', 10), ('OL026', 11)])

    def test_division(self):
        from desktop import review
        sql = (ROOT / 'core/aggregate_division.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL027', 2)])

    def test_aggregate_nulls(self):
        from desktop import review
        sql = (ROOT / 'core/aggregate_not_in.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL028', 2)])

    def test_tagged_union(self):
        from desktop import review
        sql = (ROOT / 'core/tagged_union.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL029', 2)])

    def test_scalar_review(self):
        from desktop import review
        sql = (ROOT / 'core/scalar_review.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL030', 2)])

    def test_grouped_distinct(self):
        from desktop import review
        sql = (ROOT / 'core/grouped_distinct.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL031', 2)])

    def test_handler_status(self):
        from desktop import review
        sql = (ROOT / 'core/handler_status.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL032', 2)])

    def test_cursor_scope(self):
        from desktop import review
        sql = (ROOT / 'core/cursor_scope.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL033', 2)])

    def test_parameter_simulation(self):
        from desktop import review
        sql = "begin open c for 'select ''{{N}} :skip'' from t where id='||n||' and x=:a or y=:a' using v; end;"
        args = dict(sql=sql, action='dynamic_simulate', index=0)
        data = review(dict(args, values={'N':'NULL'}))
        self.assertIn("{{N}} :skip", data['text'])
        self.assertEqual(data['bindings']['missing'], [dict(position=2, name=':a')])
        self.assertIn('OL005', [f['code'] for f in data['findings']])
        for bad in [{}, {'N':''}, {'X':'1'}, {'N':2}, {'N':'1'*1025}, {'N':'1; delete from t'}]:
            with self.assertRaises(ValueError):
                review(dict(args, values=bad))
        self.assertEqual(review(dict(args, sql=sql.replace('using v','using f(v)'), values={'N':'1'}))['bindings'], data['bindings'])
        self.assertEqual(review(dict(sql=sql))['dynamic'][0]['status'], 'Partial')

    def test_bind_previews(self):
        from desktop import review

        def check(sql):
            return review(dict(sql=sql, action='dynamic_preview', index=0))['bindings']

        cursor = "open c for 'select :x, :x, :3 from dual' using "
        result = check(cursor + "pkg.f(a, g(b,c)), 'a,b';")
        self.assertEqual(result['missing'], [dict(position=3, name=':3')])
        for tail in ('x,', ',x', 'f(x,y', 'x)', 'x,,y', 'in'):
            self.assertIsNone(check(cursor + tail + ';'))
        self.assertEqual(check("execute immediate 'select :x from dual' into v using in f(1,2);")['arguments'], 1)
        self.assertEqual(check("execute immediate 'update t set x=:a' using a,b;")['arguments'], 2)
        self.assertEqual(check("execute immediate 'delete from t where x=:a';")['arguments'], 0)
        self.assertEqual(check("execute immediate 'delete from t returning x into :x' returning into v;")['returning']['arguments'], 1)
        self.assertIsNone(check("execute immediate 'begin p(:x,:x); end;' using v;"))

    def test_returning_map(self):
        from desktop import review
        sql = """execute immediate q'[update books set n=:n where id=:n
        returning id, n into :a, :b]'
        using f(1,2), key_id returning bulk collect into ids;"""
        def check(text):
            return review(dict(action='dynamic_preview', sql=text, index=0))['bindings']
        data = check(sql)
        self.assertEqual([r['target'] for r in data['rows']], [(3, 15), (3, 23)])
        self.assertEqual([r['name'] for r in data['rows']], [':n', ':n'])
        self.assertEqual(data['returning']['missing'], [dict(position=2, name=':b')])
        self.assertNotIn('key_id', json.dumps(data))
        self.assertEqual(check(sql.split(' returning bulk')[0]+';')['returning']['arguments'], 0)
        self.assertIsNone(check(sql.replace('into ids', 'into ids,')))
        self.assertEqual(check(sql.replace('into ids', 'into ids, nums, more'))['returning']['rows'][2]['name'], None)

    def test_dynamic_branches(self):
        from desktop import review
        sql = """begin if flag then s := 'select :a from dual';
        else s := 'select :b from dual where x=null'; end if;
        open c for s using v; end;"""
        report = review(dict(sql=sql))
        self.assertEqual([(r['branch'],r['findings']) for r in report['dynamic']], [('IF',0),('ELSE',1)])
        self.assertIn('ELSE', report['findings'][0]['message'])
        for i, name in enumerate((':a', ':b')):
            data = review(dict(sql=sql, action='dynamic_preview', index=i))
            self.assertEqual(data['bindings']['rows'][0]['name'], name)
        for changed in (sql.replace('else s','else other'), sql.replace('open c','mutate(s); open c')):
            self.assertEqual(review(dict(sql=changed))['dynamic'][0]['status'], 'Unresolved')

    def test_simulate_branch_call(self):
        from desktop import review
        sql = """s:='select :id from dual';
        if a then s:=s||' where n='||pkg.compute(2);
        elsif b then s:=s||' where n=3';
        else s:=s||' where n=4'; end if;
        open c for s using v;"""
        report = review(dict(sql=sql))
        self.assertEqual([x['status'] for x in report['dynamic']], ['Partial', 'Reviewed', 'Reviewed'])
        args = dict(sql=sql, index=0)
        data = review(dict(args, action='dynamic_preview'))
        name = next(part['parameter'] for part in data['parts'] if 'parameter' in part)
        self.assertTrue(name.startswith('@CALL_L2_C'))
        self.assertNotIn('compute', json.dumps(data))
        sim = review(dict(args, action='dynamic_simulate', values={name: '42'}))
        self.assertEqual(sim['text'], 'select :id from dual where n=42')
        self.assertEqual(sim['bindings']['positions'], 1)

    def test_procedure_effects_note(self):
        from desktop import review
        sql = """s := 'select 1 from dual';
        unknown_call(s);
        open c for s;"""
        row = review(dict(sql=sql))['dynamic'][0]
        self.assertEqual(row['status'], 'Unresolved')
        self.assertIn('L2', row['note'])
        self.assertNotIn('unknown_call', json.dumps(row))

    def test_dynamic_preview(self):
        from desktop import review
        sql = "begin open c for 'select :v from dual where id='||arg using 1; end;"
        report = review(dict(sql=sql))
        self.assertEqual(report['dynamic'][0]['status'], 'Partial')
        self.assertNotIn('select :v', json.dumps(report))
        data = review(dict(action='dynamic_preview', index=0, sql=sql))
        self.assertEqual(data['parts'][1], {'parameter':'ARG'})
        self.assertIn(':v', data['parts'][0]['text'])
        for index in (-1, 1, True, 100):
            with self.assertRaises(ValueError):
                review(dict(action='dynamic_preview', index=index, sql=sql))

    def test_dynamic_review(self):
        from desktop import review
        sql = (ROOT / 'core/dynamic_review.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            report = review(dict(sql=sql, sample=sample))
            self.assertEqual([(r['code'], r['line'], r['column']) for r in report['findings']],
                             [('OL005', 7, 37)])
            self.assertEqual([r['status'] for r in report['dynamic']], ['Reviewed', 'Reviewed', 'Unresolved'])
            self.assertNotIn('get_report_sql', json.dumps(report))
        report = review(dict(sql="begin open c for 'select title from books where title=1'; end;", sample=True))
        self.assertEqual([f['code'] for f in report['findings']], ['OL010'])
        report = review(dict(sql='begin open c for stmt; end; '*101))
        self.assertEqual(len(report['dynamic']), 100)
        self.assertTrue(report['dynamic_truncated'])

    def test_plan_review_example(self):
        from desktop import review
        sql = (ROOT / 'core/plan_review.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows],
                             [('OL009', 2), ('OL035', 6), ('OL035', 8), ('OL017', 14)])
            self.assertTrue(all(r['severity'] == 'review' for r in rows))

    def test_select_scope(self):
        from desktop import review
        sql = (ROOT / 'core/select_scope.sql').read_text(encoding='utf-8')
        for sample in (False, True):
            rows = review(dict(sql=sql, sample=sample))['findings']
            self.assertEqual([(r['code'], r['line']) for r in rows], [('OL034', 2)])

    def test_constraints(self):
        from desktop import review
        sql = "select 1 from t where x=1 and x=2 and y>2 and y>1 and z not in (1,null)"
        report = review(dict(sql=sql))
        self.assertEqual([x['code'] for x in report['findings']], ['OL022', 'OL023', 'OL024'])

    def test_validation_beyond_panel_limit(self):
        from desktop import review
        sql = 'select title from books;\n' * 500 + 'select b.typo from books b'
        report = review(dict(sql=sql, sample=True))
        self.assertEqual(len(report['rules']), 35)
        self.assertEqual(report['findings'][0]['line'], 501)
        self.assertEqual(report['findings'][0]['code'], 'OL006')
        self.assertTrue(report['sources_truncated'])
        self.assertNotIn('issue', report['sources'][0])
        self.assertEqual(len(review(dict(sql=sql))['rules']), 30)

    def test_lineage_example(self):
        from desktop import review
        sql = (ROOT / 'core' / 'lineage.sql').read_text()
        report = review(dict(sql=sql, sample=True))
        self.assertEqual(report['findings'], [])
        self.assertEqual([(r['line'], r['target']) for r in report['sources']],
                         [(n, 'DEMO.BOOKS.TITLE') for n in (2, 5, 7)])

    def test_performance_review(self):
        from desktop import review
        sql = (ROOT / 'core' / 'performance.sql').read_text()
        for sample in (False, True):
            report = review(dict(sql=sql, sample=sample))
            expected = ['OL009', 'OL010', 'OL011', 'OL012', 'OL013']
            if not sample:
                expected.remove('OL010')
            self.assertEqual([x['code'] for x in report['findings']], expected)
            self.assertTrue(set(expected).issubset(report['rules']))

    def test_plsql_example(self):
        from desktop import review
        sql = (ROOT / 'core' / 'plsql_review.sql').read_text()
        for sample in (False, True):
            report = review(dict(sql=sql, sample=sample))
            self.assertEqual(report['overview']['kind'], 'Anonymous block')
            self.assertEqual([x['code'] for x in report['findings']], ['OL014', 'OL016', 'OL015'])

    def test_plsql_loop_example(self):
        from desktop import review
        sql = (ROOT / 'core' / 'plsql_loop.sql').read_text()
        for sample in (False, True):
            report = review(dict(sql=sql, sample=sample))
            self.assertEqual(report['overview']['kind'], 'Procedure')
            self.assertEqual([x['code'] for x in report['findings']], ['OL019', 'OL017', 'OL018'])

class RewriteReviewTests(unittest.TestCase):
    def report(self, sql):
        from desktop import review
        return review(dict(sql=sql, action='performance'))['rows']

    def codes(self, sql):
        return [r['code'] for r in self.report(sql)]

    def test_source_names_and_offsets(self):
        sql = "select id from app.books\nunion all select id from APP.BOOKS"
        row, = self.report(sql)
        self.assertEqual((row['code'], row['line'], row['column'], row['first']),
                         ('SOURCE', 2, 26, (1, 16)))
        self.assertNotIn('SOURCE', self.codes(sql.replace('APP.', 'OTHER.')))
        self.assertNotIn('SOURCE', self.codes('select * from books; select id from books;'))
        self.assertNotIn('SOURCE', self.codes("select 'from books' from books -- from books"))
        self.assertNotIn('SOURCE', self.codes('select 1 from dual union all select 2 from dual'))

    def test_correlated_scope(self):
        sql = 'select a.id from authors a where exists(select 1 from books b where lower(b.n)=lower(a.n))'
        self.assertEqual(self.codes(sql).count('CORRELATED'), 1)
        self.assertNotIn('CORRELATED', self.codes(sql.replace('books b','books a')))
        self.assertNotIn('CORRELATED', self.codes(sql.replace('lower(a.n)','lower(b.m)')))
        self.assertNotIn('CORRELATED', self.codes(sql.replace('lower(a.n)','a.n(b.id)')))
        self.assertIn('CORRELATED', self.codes('begin open c for '+sql+'; end;'))
        scalar = 'select (select count(*) from books b where b.id=a.id) from authors a'
        row, = self.report(scalar)
        self.assertEqual(row['code'], 'OL030')
        self.assertTrue(row['rewrite'])

    def test_left_join_scope(self):
        query = 'select a.id from authors a left outer join profiles p on p.author_id=a.id'
        self.assertEqual(self.codes(query), ['LEFT_ONLY'])
        for sql in [query.replace('left outer', 'inner'), query+' where p.id is null',
                    query.replace('a.id from', '* from'), query.replace('a.id from','p.id from'),
                    query.replace('a.id from', 'id from'), query+' order by p.id']:
            self.assertNotIn('LEFT_ONLY', self.codes(sql))

    def test_cte_reachability(self):
        sql = """with base(id) as (select id from books),
        child as (select id from base),
        used as (select id from authors)
        select id from used"""
        rows = self.report(sql)
        self.assertEqual([(r['code'],r['line']) for r in rows], [('UNUSED_CTE',1),('UNUSED_CTE',2)])
        self.assertNotIn('UNUSED_CTE', self.codes(sql+' where exists (select 1 from child)'))
        self.assertEqual(self.codes(sql+' where exists (select 1 from app.child)').count('UNUSED_CTE'), 2)
        self.assertNotIn('UNUSED_CTE', self.codes(sql+' union all select id from child'))
        self.assertNotIn('UNUSED_CTE', self.codes(sql.replace('from used','from (select id from used)')))

    def test_rewrite_demo(self):
        html = (ROOT / 'desktop.html').read_text(encoding='utf-8')
        demo = html.split("addDoc('rewrite_demo.sql',`")[1].split('`')[0]
        rows = self.report(demo)
        self.assertEqual([r['code'] for r in rows],
                         ['CORRELATED','CORRELATED','SOURCE','LEFT_ONLY','UNUSED_CTE'])
        self.assertTrue(all(r['rewrite'] and r['effect'] for r in rows))
        self.assertNotIn('authors',json.dumps(rows).lower())


class EditorActions(unittest.TestCase):
    def lookup(self,sql,word,**options):
        from desktop import review
        return review(dict(action='identifier',sql=sql,offset=sql.rindex(word),**options))

    def test_mask_and_rename(self):
        sql="""declare
        v_sum number := 1;
        s varchar2(80) := q'[v_sum]';
        begin -- v_sum
        V_SUM := v_sum + 1;
        end;"""
        data=self.lookup(sql,'v_sum',replacement='v_total')
        self.assertEqual(data['total'],3)
        self.assertEqual(data['definitions'][0]['line'],2)
        self.assertEqual([sql[r['start']:r['end']] for r in data['rows']],['v_sum','V_SUM','v_sum'])

    def test_boundaries(self):
        for sql in ('declare x number; v_other number; begin x:=2; end;',
                    'declare x number; begin select id into x from t; end;',
                    'declare x number; begin begin x:=2; end; end;',
                    'declare x number; begin pkg.f(x); end;'):
            with self.assertRaises(ValueError):
                self.lookup(sql,'x',replacement='v_other')
        self.assertEqual(self.lookup("select :x, 'x', x from t",'x')['total'],1)

    def test_definitions(self):
        for sql,name,kind in [('with src as (select 1 from dual) select * from src','src','CTE'),
                             ('function f return number is begin return f(); end;','f','FUNCTION')]:
            self.assertEqual(self.lookup(sql,name)['definitions'][0]['kind'],kind)

    def test_spaced_alias(self):
        from desktop import review
        sql='select b . ti from demo.books b'
        self.assertIn('TITLE',review(dict(action='complete',sql=sql,sample=True,dot=sql.index('.')))['names'])


    def test_formal_modes(self):
        sql = """procedure p(a number, b out varchar2, c in out nocopy t,
                 d in number default round(2,1)) is begin null; end;"""
        for name, mode in [('a','IN'),('b','OUT'),('c','IN OUT'),('d','IN')]:
            from desktop import review
            info = review(dict(action='identifier',sql=sql,offset=sql.index(name+' ',sql.index('('))))
            self.assertEqual(info['definitions'][0]['kind'], 'Parameter '+mode)

    def test_cte_with_explicit_columns(self):
        sql = 'with a(id) as (select 1 from dual), b(x,y) as (select id,id from a) select x from b'
        data = self.lookup(sql,'b')
        self.assertEqual(data['definitions'][0]['kind'],'CTE')
        self.assertEqual([x['column'] for x in data['rows']],[sql.index('b(')+1,len(sql)])
        self.assertFalse(self.lookup(sql,'x')['definitions'])

    def test_reference_positions(self):
        sql = "select x, 'x', :x, X from t -- x\nwhere x=1"
        data = self.lookup(sql,'x')
        self.assertEqual([(r['line'],r['column']) for r in data['rows']],[(1,8),(1,20),(2,7)])


class AdvisorTests(unittest.TestCase):
    def report(self, sql):
        from desktop import review
        return review(dict(sql=sql, action='performance'))

    def codes(self, sql):
        return [r['code'] for r in self.report(sql)['rows']]

    def test_loop_dependency(self):
        sql = """begin for r in (select id from authors) loop
        select count(*) into n from books b where b.author_id=r.id;
        end loop; end;"""
        self.assertEqual(self.codes(sql), ['N1'])
        self.assertEqual(self.codes(sql.replace('r.id', ':id')), ['OL017'])
        self.assertEqual(self.codes(sql.replace('r.id', 'b.r')), ['OL017'])

    def test_repeat_identity(self):
        sql = "select 'a' from books;\nSELECT /* comment */ 'a' FROM books;"
        row, = self.report(sql)['rows']
        self.assertEqual((row['code'], row['line'], row['first']), ('REPEAT', 2, (1, 1)))
        self.assertFalse(self.codes(sql.replace('SELECT /* comment */', 'SELECT /*+ full(books) */')))
        self.assertFalse(self.codes(sql.replace("'a'", "'A'", 1)))
        self.assertFalse(self.codes("begin select 1 into n from t; end; begin select 1 into n from t; end;"))

    def test_calls(self):
        for sql in ("select pkg.score(id) from t where pkg.score(id)>1;",
                    "begin n:=pkg.f(1) + pkg.f(1); end;",
                    "declare function f return number is begin return 1; end; begin n:=f()+f(); end;"):
            self.assertIn('CALL', self.codes(sql))
        self.assertFalse(self.codes("select pkg.score('a'),pkg.score('b') from t;"))
        self.assertFalse(self.codes("select pkg.score(id),pkg.score(other_id) from t;"))

    def test_changes(self):
        self.assertEqual(self.codes('begin delete from books; end;'), ['OL026'])
        self.assertEqual(self.codes('update t set x=1 where 1=1;'), ['OL026'])
        self.assertEqual(self.codes('delete from t where created<:d;'), ['RANGE'])
        self.assertEqual(self.codes('update t set x=1 where trunc(created)=:d;'), ['FILTER'])
        self.assertFalse(self.codes('delete from t where id=:id;'))
        self.assertFalse(self.codes('delete from t where created>:a and created<:b;'))
        self.assertFalse(self.codes('select * from books for update;'))
        self.assertEqual(self.codes('delete from "Books";'), ['OL026'])
        self.assertEqual(self.codes('delete from "Books" where created<:d;'), ['RANGE'])
        self.assertFalse(self.codes('delete from "Books" where id=:key;'))
        self.assertFalse(self.codes("delete from 'invalid';"))

    def test_priorities_limits_and_privacy(self):
        report = self.report('delete from private_table where x>:n;' * 201 + 'delete from private_table;')
        self.assertEqual((report['total'],len(report['rows']),report['truncated']), (202,200,True))
        self.assertEqual(report['rows'][0]['priority'], 1)
        self.assertNotIn('private_table',json.dumps(report))

    def test_example(self):
        html = (ROOT / 'desktop.html').read_text(encoding='utf-8')
        demo = html.split("addDoc('performance_demo.sql',`")[1].split('`')[0]
        self.assertEqual(self.codes(demo), ['N1','REPEAT','FILTER','CALL'])


class DependencyPanelTests(unittest.TestCase):
    def test_sample(self):
        from desktop import review
        data = review(dict(action='dependencies', sql=''))
        self.assertEqual(data['rows'], [])
        self.assertEqual(len(review(dict(action='dependencies', sql=data['example']))['rows']), 8)
        self.assertNotIn('dependencies', review(dict(sql=data['example'])))

class ExecutionPlanTests(unittest.TestCase):
    def test_advisor_plan_link(self):
        from desktop import review
        pair = review(dict(action='plans', sample=True))
        def link(sql):
            return review(dict(action='plans', **pair, match_sql=sql))
        sql = "select * from books where upper(title)='PRIVATE_VALUE'"
        data = link(sql)
        self.assertEqual(data['a']['links'][0]['steps'], [3])
        self.assertEqual(data['b']['links'][0]['steps'], [3])
        self.assertNotIn('PRIVATE_VALUE',json.dumps(data))
        self.assertEqual(link(sql.replace('books','other'))['a']['links'], [])
        nested = link('select a.id from authors a where exists(select 1 from books b where b.id=a.id)')
        self.assertEqual(nested['a']['links'][0]['steps'], [3])
        ambiguous = link('select a.id from one.books a left join two.books b on a.id=b.id')
        self.assertFalse(ambiguous['a']['links'])
        with self.assertRaises(ValueError):
            link(sql+';'+sql)

    def test_sample(self):
        from desktop import review
        pair = review(dict(action='plans', sample=True))
        result = review(dict(action='plans', **pair))
        self.assertEqual(result['a']['rows'][1]['category'], 'Nested Loops')
        self.assertEqual(result['b']['rows'][1]['category'], 'Hash Join')
        self.assertIsNone(review(dict(action='plans', a=pair['a']))['b'])
        self.assertNotIn('plans', review(dict(sql='select 1 from dual')))


class InsightsTests(unittest.TestCase):
    def test_completion(self):
        from desktop import review
        for sql, expected in [
            ('select b. from books b', 'TITLE'),
            ('select * from books b where exists (select b. from authors b)', 'NAME'),
            ('with x as (select title caption from books) select v. from x v', 'CAPTION'),
            ('select * from books b; select b. from authors b', 'NAME'),
        ]:
            names = review(dict(action='complete', sample=True, sql=sql, dot=sql.index('.')))['names']
            self.assertIn(expected, names)
            self.assertNotIn('NAME' if expected == 'TITLE' else 'TITLE', names)

    def test_output_lineage(self):
        from desktop import review
        sql = ('select upper(b.title) as caption, b.book_id+b.author_id as total, '
               'b.title label, count(*) as n from books b')
        rows = review(dict(sample=True, sql=sql))['lineage']
        self.assertEqual([r['output'] for r in rows], ['CAPTION', 'TOTAL', 'LABEL', 'N'])
        self.assertEqual(rows[0]['inputs'], ['DEMO.BOOKS.TITLE'])
        self.assertEqual(rows[1]['inputs'], ['DEMO.BOOKS.BOOK_ID', 'DEMO.BOOKS.AUTHOR_ID'])
        self.assertEqual([r['kind'] for r in rows], ['derived', 'derived', 'direct', 'unresolved'])
        rows = review(dict(sample=True, sql='select author_id from authors a join books b on 1=1'))['lineage']
        self.assertEqual(rows[0]['inputs'], [])

    def test_complexity(self):
        from desktop import review
        sql = ("with x as (select id from t) select * from x join y on x.id=y.id "
               "where y.n between 1 and 2 or y.n=5; -- SELECT JOIN\n"
               "select 'AND OR' from dual; select ( from dual")
        result = review(dict(sql=sql))['complexity']['rows']
        self.assertEqual([r['score'] for r in result], [7, 1])
        self.assertEqual(result[0]['connectors'], 1)
        self.assertEqual(result[1]['line'], 2)
        self.assertTrue(review(dict(sql='select 1 from dual;'*101))['complexity']['truncated'])
