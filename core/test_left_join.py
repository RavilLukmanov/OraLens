import unittest
from pathlib import Path
from oralens import analyze

QUERY = 'select a.id from authors a left outer join demo.books b on a.id=b.author_id where '


class LeftJoinTests(unittest.TestCase):
    def test_demo(self):
        sql = Path(__file__).with_name('left_join.sql').read_text()
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL004', 5, 7)])

    def test_required(self):
        for clause in ["a.id=1 and B.title like 'OR'", 'b.id is not null',
                       'b.id in (1,2)', 'b.id <> :id', 'b.id between 1 and 2']:
            with self.subTest(clause=clause):
                self.assertEqual([x.code for x in analyze(QUERY + clause)], ['OL004'])

    def test_preserved_or_unsupported(self):
        for clause in ['b.id is null', 'b.id=1 or b.id is null', 'a.id=1',
                       'nvl(b.id,0)=0', "a.name='b.id=1'", '1=1 /* and b.id=1 */',
                       'exists (select 1 from t b where b.id=1)']:
            with self.subTest(clause=clause):
                self.assertFalse(analyze(QUERY + clause))

    def test_scope(self):
        self.assertFalse(analyze(QUERY + 'a.id=1; select * from t b where b.id=1'))
        self.assertFalse(analyze(QUERY.replace('left outer', 'inner') + 'b.id=1'))
        self.assertEqual(len(analyze('select * from a left join books on a.id=books.id where books.id=1')), 1)
