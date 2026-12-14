import unittest

from metadata import Column
from oralens import analyze


class CteScopeTests(unittest.TestCase):
    catalog = {('DEMO', 'BOOKS', 'AUTHOR_ID'): Column('NUMBER', True)}
    query = 'select 1 from dual where id not in (select b.author_id from books b)'

    def check(self, sql, lines):
        hits = [f for f in analyze(sql, self.catalog) if f.code == 'OL002']
        self.assertEqual([(f.line, f.column) for f in hits],
                         [(n, sql.splitlines()[n-1].index('not in') + 1) for n in lines])

    def test_unrelated_cte(self):
        self.check('with x as (select 1 from dual)\n' + self.query, [2])

    def test_declaration_order_and_columns(self):
        self.check('with x as (\n' + self.query + '\n), books (author_id) as '
                   '(select id from x), y as (\n' + self.query + '\n)\n' + self.query, [2])

    def test_nested_scope_does_not_leak(self):
        self.check('select * from (with books as (select 1 from dual)\n' +
                   self.query + '\n) union all\n' + self.query, [4])

    def test_outer_name_visible_in_nested_select(self):
        self.check('with books as (select 1 from dual) select * from (\n' +
                   self.query + '\n)', [])

    def test_comments_quotes_and_binds(self):
        self.check("with /* books */ x as (select q'[), books as (]' s, :with from dual)\n"
                   + self.query, [2])

    def test_unknown_header_skips_unqualified_only(self):
        self.check('with "BOOKS" as (select 1 from dual)\n' + self.query +
                   '\nunion all\n' + self.query.replace('from books', 'from demo.books'), [4])

    def test_deep_parentheses(self):
        self.check('with x as (select 1 from dual)\n' + '(' * 1500 +
                   self.query + ')' * 1500, [2])
