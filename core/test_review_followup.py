"""Synthetic controls for conservative review coverage and CLI exit behavior."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from metadata import load_metadata
from oralens import analyze

HERE = Path(__file__).parent
DATA = load_metadata(HERE / 'columns.csv')


class ReviewFollowup(unittest.TestCase):
    def hits(self, sql, code, catalog=None):
        return [r for r in analyze(sql, catalog) if r.code == code]

    def test_not_in_filters(self):
        base = 'select * from authors where id not in (select b.author_id from books b where '
        for predicate in ('book_id=10', 'b.book_id = :n', 'b.book_id=10 or b.author_id is not null',
                          'b.book_id is not null', 'b.author_id is null', 'exists(select 1 from t)', 'nvl(author_id,5)=5'):
            with self.subTest(predicate=predicate):
                self.assertEqual(len(self.hits(base+predicate+')', 'OL002', DATA)), 1)
        for predicate in ('b.author_id is not null', 'book_id=10 and author_id is not null',
                          'author_id is not null and book_id=10 or b.author_id is not null',
                          'upper(title)=:x', '(author_id=5 and book_id=10)', 'author_id=:x'):
            with self.subTest(predicate=predicate):
                self.assertFalse(self.hits(base+predicate+')', 'OL002', DATA))
        self.assertFalse(self.hits('with books as (select 1 author_id from dual) '+base+'book_id=10)', 'OL002', DATA))
        self.assertFalse(self.hits(base + ' ' * 50000, 'OL002', DATA))

    def test_numeric_lists_ranges(self):
        base = 'select * from books b where '
        for predicate in ('title in (1,2)', 'b.title not in (-1.25, 2e3)',
                          'title between 1 and 2', 'title not between -.5 and +2'):
            with self.subTest(predicate=predicate):
                hits = self.hits(base+predicate, 'OL010', DATA)
                self.assertEqual(len(hits), 1)
                self.assertIn('VARCHAR2', hits[0].message)
                self.assertFalse(self.hits(base+predicate, 'OL010'))
        for predicate in ("title in ('1','2')", 'title in (:a,:b)', 'title in (1+2,3)',
                          'title between 1 and 2+3', 'book_id in (1,2)', 'x.title in (1,2)'):
            self.assertFalse(self.hits(base+predicate, 'OL010', DATA), predicate)

    def test_join_scopes(self):
        base = 'select * from authors a left join books b on a.id=b.author_id where '
        for sql in (base+'b.book_id=1 and exists(select 1 from t where id=2)',
                    base+'exists(select 1 from t b where b.id=2) and b.book_id=1',
                    'with q as (select id from t) '+base+'b.book_id=1'):
            self.assertEqual(len(self.hits(sql, 'OL004')), 1, sql)
        for sql in (base+'b.book_id=1 or exists(select 1 from t)',
                    base+'exists(select 1 from t b where b.id=2)',
                    base+'b.book_id is null and exists(select 1 from t)',
                    'with q as (select * from a left join b on a.id=b.id) select * from t b where b.id=1'):
            self.assertFalse(self.hits(sql, 'OL004'), sql)

    def test_functions(self):
        base = 'select * from books where '
        for clause in ("to_char(book_id,'YYYY')='X'", "trunc(book_id,'MM')=1",
                       'substr(title,1,2)=:x', 'nvl(title,:none)=:x', '1=round(book_id,2)'):
            self.assertEqual(len(self.hits(base+clause, 'OL009')), 1, clause)
        for clause in ('substr(:x,1,2)=title', 'nvl(title,other)=:x', 'substr(title,1+2)=:x',
                       'pkg.substr(title,1,2)=:x'):
            self.assertFalse(self.hits(base+clause, 'OL009'), clause)

    def test_forall(self):
        for prefix in ('forall i in 1..n ', 'forall i in indices of arr ', 'forall i in values of arr '):
            self.assertEqual(len(self.hits('begin '+prefix+'delete from t; end;', 'OL026')), 1)
            self.assertFalse(self.hits('begin '+prefix+'delete from t where id=arr(i); end;', 'OL026'))
        self.assertFalse(self.hits('begin x:=1; delete from t where id=1; end;', 'OL026'))

    def test_cli_status(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'synthetic.sql'
            for sql, advisory, strict in [('delete from t;', 0, 1), ('select 1 from dual;', 0, 0)]:
                path.write_text(sql)
                for flags, result in [([], advisory), (['--fail-on-findings'], strict)]:
                    run = subprocess.run([sys.executable, str(HERE/'oralens.py'), str(path), *flags], capture_output=True)
                    self.assertEqual(run.returncode, result, run.stderr)
            path.unlink()
            self.assertEqual(subprocess.run([sys.executable, str(HERE/'oralens.py'), str(path), '--fail-on-findings'], capture_output=True).returncode, 2)

    def test_followup_null_guard(self):
        base='select * from authors where id not in (select b.author_id from books b where '
        for predicate in ('author_id=5','b.author_id>0','author_id<>1','author_id=:x','5=b.author_id',
                          '(author_id=5 and book_id=10)','author_id=5 or author_id>0',
                          'exists(select 1 from t where id=5) and author_id=:x'):
            with self.subTest(predicate=predicate):
                self.assertFalse(self.hits(base+predicate+')','OL002',DATA))
        for predicate in ('author_id=5 or book_id=10','(author_id=5 OR book_id=10) AND book_id>1',
                          'nvl(author_id,5)=5','book_id=5','x.author_id=5','b.author_id is null',
                          'exists(select 1 from t b where b.author_id=5)'):
            with self.subTest(predicate=predicate):
                self.assertEqual(len(self.hits(base+predicate+')','OL002',DATA)),1)
        for predicate in ('nvl(author_id,5)=6','author_id=book_id','not (author_id=5)','upper(title)=:x'):
            self.assertFalse(self.hits(base+predicate+')','OL002',DATA),predicate)

    def test_followup_grouped_outer_join(self):
        for sql in ('select * from a,b where (a.id=b.id(+)) and b.x=1',
                    'select * from a,b where (((a.id=b.id(+)))) and b.x=1',
                    'select * from a,b where (a.id=b.id(+)) and not (b.x is null)',
                    'with q as (select id from t union select id from u) select * from a left join b on a.id=b.id where b.x=1',
                    'select * from a left join b on a.id=b.id where b.x=1 and exists(select 1 from t union select 1 from u)'):
            self.assertEqual(len(self.hits(sql,'OL004')),1,sql)
        for sql in ('select * from a,b where (a.id=b.id(+)) and (b.x=1 or b.x is null)',
                    'select * from a,b where exists(select 1 from t b where a.id=b.id(+)) and b.x=1',
                    'select * from a left join b on a.id=b.id where b.x=1 union select * from t',
                    'select * from a left join b on a.id=b.id where b.x not in (select x from empty_table)',
                    'select * from a left join b on a.id=b.id where not (b.x is not null)'):
            self.assertFalse(self.hits(sql,'OL004'),sql)

    def test_followup_nvl_and_malformed_null(self):
        for clause in ('id=nvl(p_id,-1)','p_id=nvl(p_x,0)','id=nvl(pkg.p_id,-1)'):
            self.assertFalse(self.hits('select * from t where '+clause,'OL009'),clause)
        for clause in ('id=nvl(t.id,-1)','nvl(id,0)=1'):
            self.assertEqual(len(self.hits('select * from t where '+clause,'OL009')),1)
        self.assertFalse(self.hits('select * from t where a < > null','OL005'))
        self.assertEqual(len(self.hits('select * from t where a <> null','OL005')),1)
