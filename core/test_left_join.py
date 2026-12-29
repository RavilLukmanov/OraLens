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
                self.assertNotIn('OL004', [x.code for x in analyze(QUERY + clause)])

    def test_scope(self):
        self.assertFalse(analyze(QUERY + 'a.id=1; select * from t b where b.id=1'))
        self.assertFalse(analyze(QUERY.replace('left outer', 'inner') + 'b.id=1'))
        self.assertEqual(len(analyze('select * from a left join books on a.id=books.id where books.id=1')), 1)

    def test_grouped_conditions(self):
        for clause in ('(b.id=1)', '(b.id)=1', ':id=b.id', 'not (b.id is null)',
                       'b.id=1 and (a.x=1 or a.y=2)', 'b.id=1 or b.title is not null',
                       'not (b.id is null or a.x=1)', 'b.id not between 2 and 5'):
            with self.subTest(clause=clause):
                self.assertEqual([x.code for x in analyze(QUERY + clause)], ['OL004'])

    def test_unknowns_and_preserved_rows(self):
        for clause in ('not (b.id is not null)', 'not (b.id is null and a.x=1)',
                       'a.x=1 or (b.id=1 and a.y=2)', 'b.id=1 or nvl(b.id,0)=0',
                       'case when b.id is null then 1 else 0 end=1', 'coalesce(b.id,1)=1',
                       'b.id is null or b.title is not null', 'b.title || :suffix = :name'):
            with self.subTest(clause=clause):
                self.assertNotIn('OL004', [x.code for x in analyze(QUERY + clause)])

    def test_alias_isolation(self):
        base = QUERY.replace('where ', 'left join demo.c c on a.id=c.id where ')
        self.assertFalse(analyze(base + 'b.id=1 or c.id=1'))
        rows = analyze(base + '(b.id=1 or b.id=2) and c.id=3')
        self.assertEqual([r.code for r in rows], ['OL004', 'OL004'])
        self.assertIn('JOIN B', rows[0].message)
        self.assertIn('JOIN C', rows[1].message)

    def test_offsets(self):
        sql = QUERY + '\n ((1=b.id) or b.title is not null)'
        self.assertEqual([r[:3] for r in analyze(sql)], [('OL004', 2, 6)])
        self.assertEqual([r.code for r in analyze(QUERY + '(b.id=null)')], ['OL005'])

    def test_marked_legacy_predicates(self):
        base = 'select a.id from a,b where a.id=b.id(+) and '
        self.assertFalse(analyze(base + '(b.flag(+)=1)'))
        self.assertFalse(analyze(base + '(1=b.flag(+))'))
        self.assertEqual([r.code for r in analyze(base + '(1=b.flag)')], ['OL004'])

    def test_deep_filter(self):
        sql = QUERY + '(' * 2000 + 'b.id=1' + ')' * 2000
        self.assertEqual([r.code for r in analyze(sql)], ['OL004'])
