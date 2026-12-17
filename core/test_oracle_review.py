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
                       'to_number(title)=book_id', '12=book_id', '12=title||title']:
            self.assertFalse(analyze('select * from books b where ' + clause, DATA), clause)

    def test_join_types(self):
        for condition, count in [('b.title=a.author_id', 1), ('a.name=b.book_id', 1),
                                 ('b.title=a.name', 0), ('b.author_id=a.author_id', 0),
                                 ('b.title=missing.id', 0), ('b.title=to_char(a.author_id)', 0)]:
            sql = 'select * from demo.books b left join demo.authors a on ' + condition
            self.assertEqual(sum(f.code == 'OL010' for f in analyze(sql, DATA)), count)
