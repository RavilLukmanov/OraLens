import unittest

from logic_tree import conditions
from oralens import Source, analyze


def trees(sql):
    return list(conditions(Source(sql).masked))


def shape(node):
    if not node.children:
        return node.kind
    return (node.kind, *(shape(child) for child in node.children))


class LogicTree(unittest.TestCase):
    def root(self, expr):
        tree, = trees('select 1 from t where ' + expr)
        return shape(tree.root)

    def test_precedence(self):
        self.assertEqual(self.root('a or not b=2 and c'),
                         ('OR', 'A', ('AND', ('NOT', ('=', 'B', '2')), 'C')))
        self.assertEqual(self.root('not (a or b) and c'),
                         ('AND', ('NOT', ('GROUP', ('OR', 'A', 'B'))), 'C'))

    def test_between(self):
        self.assertEqual(self.root('a not between :lo and :hi and x is not null'),
                         ('AND', ('NOT', ('BETWEEN', 'A', ':LO', ':HI')), ('IS NOT', 'X', 'NULL')))
        self.assertFalse(analyze('select a from t where a between abs(1) and 2 or b=3'))

    def test_lists_and_subqueries(self):
        self.assertEqual(self.root('a not in (1,2) or not exists (select 1 from t)'),
                         ('OR', ('NOT', ('IN', 'A', ('GROUP', ('VALUE', '1', ',', '2')))),
                          ('NOT', ('EXISTS', 'QUERY'))))
        sql = 'select a from t where a in (select b from u where c=1 and d=2) or x=3'
        self.assertEqual([x.root.kind for x in trees(sql)], ['AND', 'OR'])
        self.assertFalse(analyze(sql))

    def test_join_and_having_boundaries(self):
        sql = ('select a.id from a join b on b.id=a.id or b.x=0 and b.y=1 '
               'where a.id is not null group by a.id having count(*)>1 and sum(a.x)>0')
        self.assertEqual([x.clause for x in trees(sql)], ['ON', 'WHERE', 'HAVING'])
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL001', 1, sql.index('and')+1)])

    def test_case_restores_outer_scope(self):
        sql = ('select x from t where case when x=null then case when a or b and c '
               'then 1 end else 0 end = 1 or y=2 and z=3')
        self.assertEqual([x.code for x in analyze(sql)], ['OL005', 'OL001', 'OL001'])

    def test_plsql(self):
        sql = 'begin if a or b and c then null; elsif x=(null) then null; end if; end;'
        self.assertEqual([x.clause for x in trees(sql)], ['IF', 'ELSIF'])
        self.assertEqual([x.code for x in analyze(sql)], ['OL001', 'OL005'])

    def test_procedural_case_multiple_arms(self):
        for sql in (
            'begin case when ok then null; when x=null then null; end case; end;',
            'begin case when ok then begin null; end; when x=null then null; end case; end;',
            'begin case when ok then case when x=null then null; end case; else null; end case; end;',
            'begin case when ok then null; else if x=null then null; end if; end case; end;',
        ):
            self.assertEqual([x.code for x in analyze(sql)], ['OL005'], sql)
        sql = 'begin case when ok then null; when x=1 or y=2 and z=3 then null; end case; end;'
        self.assertEqual([x.code for x in analyze(sql)], ['OL001'])

    def test_direct_null_only(self):
        for expr in ('x is not null', 'x=null+1', 'nvl(null,1)=x', 'x=(null)||y', 'x=:null'):
            self.assertFalse(analyze('select x from t where ' + expr))
        self.assertEqual(analyze('select x from t where ((null)) != x')[0].code, 'OL005')

    def test_locations_and_literals(self):
        sql = "select 1 from t where a=q'[or and]' /* where */ or b=1\n and c=null"
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL001', 2, 2), ('OL005', 2, 7)])

    def test_independent_statements(self):
        sql = 'select 1 from t where (a or b; select 2 from t where x=null;'
        self.assertEqual([x.code for x in analyze(sql)], ['OL005'])

    def test_deep_and_wide(self):
        sql = 'select 1 from t where ' + '(' * 2000 + 'a or b and c' + ')' * 2000
        self.assertEqual([x.code for x in analyze(sql)], ['OL001'])
        repeated = analyze('select 1 from t where ' + ' and '.join(['x=1'] * 3000))
        self.assertEqual([x.code for x in repeated], ['OL023'])
        self.assertFalse(analyze('select 1 from t where ' + ' and '.join(f'x{i}=1' for i in range(3000))))
