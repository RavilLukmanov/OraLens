from pathlib import Path
import unittest

from metadata import load_metadata
from oralens import analyze

HERE = Path(__file__).parent
DATA = load_metadata(HERE / 'columns.csv')


class OracleReview(unittest.TestCase):
    def test_comparisons(self):
        for clause in ['12=title', '-1.5 < b.title', 'b.title=b.book_id', 'book_id<>title']:
            sql = 'select * from books b where ' + clause
            self.assertEqual([x.code for x in analyze(sql, DATA)], ['OL010'], clause)
            self.assertFalse(analyze(sql))
        for clause in ['book_id=author_id', 'title=title', 'other.title=book_id',
                       '12=book_id', '12=title||title']:
            self.assertFalse(analyze('select * from books b where ' + clause, DATA), clause)

    def test_explicit_conversion_only_has_access_path_hint(self):
        sql = 'select * from books b where to_number(title)=book_id'
        self.assertEqual([x.code for x in analyze(sql, DATA)], ['OL009'])

    def test_join_types(self):
        for condition, count in [('b.title=a.author_id', 1), ('a.name=b.book_id', 1),
                                 ('b.title=a.name', 0), ('b.author_id=a.author_id', 0),
                                 ('b.title=missing.id', 0), ('b.title=to_char(a.author_id)', 0)]:
            sql = 'select * from demo.books b left join demo.authors a on ' + condition
            self.assertEqual(sum(f.code == 'OL010' for f in analyze(sql, DATA)), count)

    def test_outer_edges(self):
        sql = 'select * from t a, t b, t c where '
        for link in ['a.id = b.id(+)', 'b.id ( + ) = a.id', 'a.id=b.id /* marker */ (+)']:
            hits = [f for f in analyze(sql + link) if f.code == 'OL025']
            self.assertEqual([(f.line, f.column) for f in hits], [(1, sql.index('t c')+1)])
            self.assertNotIn('OL025', [f.code for f in analyze(sql + link + ' and c.id=a.id')])
        for expr in ['a.id(+)=b.id(+)', 'a.id=f(b.id)', 'a.id=b.id(+) or c.id=1']:
            self.assertNotIn('OL025', [f.code for f in analyze(sql + expr)])

    def test_many_sources(self):
        for suffix in ['x,y,z', 't a, t b, t c, t d order by a.id']:
            self.assertEqual([f.code for f in analyze('select * from '+suffix)], ['OL012'])
        self.assertFalse(analyze('select * from t a, table(f(1,2)) b, t c'))

    def test_silent_exits(self):
        template = 'begin null; exception when others then {} end;'
        for body in ['return;', 'rollback;', 'rollback; null;', 'rollback; /* exit */ return;']:
            self.assertEqual([f.code for f in analyze(template.format(body))], ['OL015'])
        for body in ['rollback; raise;', 'raise_application_error(-20001, sqlerrm);',
                     'log_error; return;', 'rollback to checkpoint1; raise;', 'null; raise;']:
            self.assertNotIn('OL015', [f.code for f in analyze(template.format(body))])
        for body in ['rollback; return -1;', 'rollback; rc := 0;']:
            self.assertEqual([f.code for f in analyze(template.format(body))], ['OL032'])
        self.assertFalse(analyze('begin null; exception when others then rollback; return;'))

    def test_documented_example(self):
        sql = (HERE / 'oracle_review.sql').read_text(encoding='utf-8')
        self.assertEqual([f.code for f in analyze(sql, DATA)],
                         ['OL010', 'OL010', 'OL025', 'OL012', 'OL015'])

class ConversionEvidence(unittest.TestCase):
    def test_comparison_names_both_types(self):
        sql = 'select * from demo.books b join demo.authors a on a.author_id=b.title'
        warning = next(r for r in analyze(sql, DATA) if r.code == 'OL010')
        self.assertIn('DEMO.AUTHORS.AUTHOR_ID (NUMBER) vs DEMO.BOOKS.TITLE (VARCHAR2)', warning.message)
        self.assertEqual(warning.column, sql.index('=') + 1)

    def test_literal_not_echoed(self):
        warning, = analyze('select * from books where 987654=title', DATA)
        self.assertIn('DEMO.BOOKS.TITLE (VARCHAR2) vs numeric literal', warning.message)
        self.assertNotIn('987654', warning.message)

    def test_unknown_column_no_guess(self):
        self.assertFalse(any(r.code == 'OL010' for r in
                            analyze('select * from books where missing=title', DATA)))
