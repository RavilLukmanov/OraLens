import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).with_name('review_ci.py').resolve()


class ReviewCI(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root).decode().strip()

    def commit(self):
        self.git('add', '-A')
        self.git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                 '-c', 'commit.gpgsign=false', 'commit', '-qm', 'Fixture')
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git('init', '-q')
        (self.root / 'old.sql').write_text('select * from t where id=null')
        (self.root / 'deleted.sql').write_text('select * from t where x=null')
        self.base = self.commit()
        (self.root / 'deleted.sql').unlink()
        (self.root / 'data.csv').write_text('OWNER,TABLE_NAME,COLUMN_NAME,DATA_TYPE,NULLABLE\nD,T,ID,NUMBER,Y\n')
        (self.root / 'a,%.SQL').write_text('select private_name from t where id=null')
        (self.root / 'link.sql').symlink_to('old.sql')
        self.commit()

    def check_run(self, status, **options):
        output = self.root / 'counts'
        env = dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(self.root/'summary'),
                   ORALENS_BASE=self.base, ORALENS_STRICT='false', ORALENS_SCHEMA='')
        env.update(options)
        result = subprocess.run([sys.executable, '-I', SCRIPT], env=env, cwd=self.root,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stdout + result.stderr)
        self.assertNotIn('private_name', result.stdout.lower())
        self.assertNotIn('Traceback', result.stderr)
        return result.stdout

    def test_diff(self):
        (self.root / 'a,%.SQL').write_text('select 1 from dual')
        self.assertIn('::warning file=a%2C%25.SQL,line=1', self.check_run(0))
        self.assertEqual((self.root/'counts').read_text(), 'files=1\nfindings=1\n')

    def test_strict_schema(self):
        log = self.check_run(1, ORALENS_STRICT='true', ORALENS_SCHEMA='data.csv')
        self.assertIn('::error file=', log)
        self.assertIn('OL006', log)
        self.assertIn('2 findings', log)

    def test_no_changes(self):
        self.assertIn('0 SQL files', self.check_run(0, ORALENS_BASE=self.git('rev-parse', 'HEAD')))

    def test_limits(self):
        (self.root/'many.sql').write_text('select * from t where id=null;\n' * 12)
        self.commit()
        log = self.check_run(0, ORALENS_BASE='')
        self.assertEqual(log.count('::warning'), 10)
        self.assertIn('14 findings', log)

    def test_bad_inputs(self):
        self.check_run(2, ORALENS_BASE='bad')
        self.check_run(2, ORALENS_BASE='0'*40)
        self.check_run(2, ORALENS_SCHEMA='missing.csv')
        self.check_run(2, ORALENS_STRICT='maybe')

    def test_strict_clean(self):
        (self.root / 'a,%.SQL').write_text('select id from t where id is null')
        self.commit()
        self.assertIn('0 findings', self.check_run(0, ORALENS_STRICT='true', ORALENS_SCHEMA='data.csv'))

    def test_dynamic_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'dynamic_review.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('file=sample.sql,line=7,col=37,title=OraLens OL005'), 1)
        self.assertNotIn('author_id', log)

    def test_filtered_column_annotation(self):
        (self.root / 'a,%.SQL').write_text('select * from t where lower(secret_col)=:b')
        self.commit()
        log = self.check_run(0)
        self.assertIn('OL009', log)
        self.assertNotIn('secret_col', log)

    def test_plsql_files(self):
        for ext in ['PKB', 'pls', 'plsql', 'fnc', 'prc', 'pks']:
            (self.root / ('sample.' + ext)).write_text('declare private_name number; begin null; end;')
        self.commit()
        log = self.check_run(0)
        self.assertEqual(log.count('OL014'), 6)

    def test_disconnected_annotation(self):
        (self.root / 'sample.sql').write_text('select * from private_a a, private_b b where a.id=1')
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertIn('OL025', log)
        self.assertNotIn('private_a', log)

    def test_dml_annotation(self):
        (self.root / 'sample.sql').write_text('delete from private_table; update private_table set x=2 where 1=1')
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL026'), 2)
        self.assertNotIn('private_table', log)

    def test_division_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'aggregate_division.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL027'), 1)
        self.assertNotIn('demo.books', log)

    def test_aggregate_nulls_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'aggregate_not_in.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL028'), 1)
        self.assertNotIn('demo.books', log)

    def test_tagged_union_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'tagged_union.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL029'), 1)
        self.assertNotIn('demo.books', log)

    def test_scalar_review_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'scalar_review.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL030'), 1)
        self.assertNotIn('demo.books', log)

    def test_grouped_distinct_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'grouped_distinct.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL031'), 1)
        self.assertNotIn('demo.books', log)

    def test_handler_status_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'handler_status.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL032'), 1)
        self.assertNotIn('demo.books', log)

    def test_cursor_scope_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'cursor_scope.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL033'), 1)
        self.assertNotIn('demo.books', log)

    def test_performance_annotations(self):
        source = (SCRIPT.parents[1] / 'core' / 'plan_review.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual([log.count(code) for code in ('OL009', 'OL035', 'OL017')], [1, 2, 1])
        self.assertNotIn('first_title', log)

    def test_select_scope_annotation(self):
        source = (SCRIPT.parents[1] / 'core' / 'select_scope.sql').read_text(encoding='utf-8')
        (self.root / 'sample.sql').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        self.assertEqual(log.count('OL034'), 1)
        self.assertNotIn('demo.books', log)

    def test_constraint_annotations(self):
        sql = 'select 1 from t where private_id=1 and private_id=2 and y>2 and y>1 and z not in (1,null)'
        (self.root / 'sample.sql').write_text(sql)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        for code in ('OL022', 'OL023', 'OL024'):
            self.assertIn(code, log)
        self.assertNotIn('private_id', log)

    def test_procedure_annotations(self):
        source = (SCRIPT.parents[1] / 'core' / 'plsql_loop.sql').read_text()
        (self.root / 'a,%.SQL').write_text(source)
        self.commit()
        log = self.check_run(1, ORALENS_STRICT='true')
        for code in ('OL017', 'OL018', 'OL019'):
            self.assertIn(code, log)
        self.assertNotIn('p_note', log)
