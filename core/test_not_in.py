import unittest
from pathlib import Path
from metadata import load_metadata
from oralens import analyze

HERE = Path(__file__).parent
DATA = load_metadata(HERE / 'columns.csv')
SQL = (HERE / 'not_in.sql').read_text()


class NotInTests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual([x[:3] for x in analyze(SQL, DATA)], [('OL002', 3, 19)])
        self.assertEqual(analyze(SQL), [])

    def test_ambiguity(self):
        data = dict(DATA)
        data['OTHER', 'BOOKS', 'ID'] = DATA['DEMO', 'BOOKS', 'TITLE']
        query = 'select * from authors where id not in (select author_id from books)'
        self.assertFalse(analyze(query, data))
        self.assertEqual(len(analyze(query, DATA)), 1)
        self.assertEqual(len(analyze(SQL, data)), 1)

    def test_skip(self):
        for source in ['authors', 'unknown', 'books where author_id is not null']:
            self.assertFalse(analyze(f'x not in (select author_id from {source})', DATA))
        for wrapper in ["'{}'", "q'[{}]'", '/* {} */', '-- {}']:
            self.assertFalse(analyze(wrapper.format('x not in (select author_id from books)'), DATA))

    def test_both_rules(self):
        sql = 'x not /* demo */ in (select distinct b.author_id from books b); '
        self.assertEqual([f.code for f in analyze(sql + 'select * from t where a=1 or b=2 and c=3', DATA)],
                         ['OL002', 'OL001'])
