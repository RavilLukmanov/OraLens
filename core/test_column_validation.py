import unittest
from pathlib import Path
from metadata import load_metadata
from oralens import analyze

DATA = load_metadata(Path(__file__).with_name('columns.csv'))


class ColumnValidation(unittest.TestCase):
    def codes(self, sql, catalog=DATA):
        return [f.code for f in analyze(sql, catalog)]

    def test_positions(self):
        sql = ('select b.typo,\n author_id,\n z.title from books b '
               'join authors a on a.author_id=b.author_id')
        self.assertEqual([f[:3] for f in analyze(sql, DATA)],
                         [('OL006', 1, 8), ('OL007', 2, 2), ('OL008', 3, 2)])
        self.assertEqual(analyze(sql), [])

    def test_known(self):
        self.assertEqual(self.codes('select b.title as label, a.name, b.author_id '
                                    'from books b join authors a on a.author_id=b.author_id'), [])

    def test_partial(self):
        self.assertEqual(self.codes('select missing, x.title from books b join other o on o.id=b.book_id'), [])
        self.assertEqual(self.codes('select typo from books'), ['OL006'])

    def test_shadow(self):
        self.assertEqual(self.codes('with books as (select name from authors) select b.name from books b'), [])
        self.assertEqual(self.codes('select (select b.title from authors b) from books b'), ['OL006'])
        self.assertEqual(self.codes('select (select b.title from authors a) from books b'), [])

    def test_correlated_qualifiers(self):
        for projection, expected in [('z.title', ['OL008']), ('b.missing', ['OL006']),
                                     ('b.title', []), ('a.name', [])]:
            sql = f'select (select {projection} from authors a) from books b'
            self.assertEqual(self.codes(sql), expected, sql)
        self.assertFalse(self.codes('select (select z.title from authors a) from unknown_source b'))
        self.assertFalse(self.codes('select (select b.title from unknown_source b) from books b'))

    def test_special(self):
        for sql in ['select rownum, b.rowid, level, current_date, sysdate from books b',
                    'select seq.nextval, upper(title), b.* from books b',
                    'select author_id from books natural join authors',
                    'select author_id from books join authors using (author_id)',
                    'select d.title from (select title from books) d',
                    'select title from books b where exists (select title from authors a)']:
            with self.subTest(sql=sql):
                self.assertEqual(self.codes(sql), [])

    def test_ambiguous_owner(self):
        catalog = dict(DATA)
        catalog['OTHER', 'BOOKS', 'TITLE'] = DATA['DEMO', 'BOOKS', 'TITLE']
        self.assertEqual(self.codes('select b.typo from books b', catalog), [])
        self.assertEqual(self.codes('select b.typo from demo.books b', catalog), ['OL006'])
