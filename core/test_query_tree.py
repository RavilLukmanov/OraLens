import unittest
from pathlib import Path

from formatter import lex, signature
from metadata import load_metadata
from oralens import Source, analyze
from query_tree import parse_statement

DATA = load_metadata(Path(__file__).with_name('columns.csv'))


class LexerTests(unittest.TestCase):
    def test_mask_and_position(self):
        for literal in ("N'it''s = null'", "q'[) or x=null;]'", "nq'!a''b!'", '"x""y"'):
            sql = f"select {literal} from books\nwhere book_id=null"
            source = Source(sql)
            self.assertEqual(len(source.masked), len(sql))
            self.assertEqual(source.masked[7:7+len(literal)], '?' * len(literal))
            self.assertEqual([x[:3] for x in analyze(sql)], [('OL005', 2, 14)])

    def test_comment_and_bind(self):
        sql = "select :from, N'--' /* select */ from books"
        self.assertEqual(signature(sql), ['SELECT', ':from', ',', "N'--'", '/* select */', 'FROM', 'books'])
        self.assertEqual([sql[a:b] for _, a, b, kind in lex(sql) if kind == 'bind'], [':from'])

    def test_incomplete(self):
        for tail in ("'abc''", '/*', '/*/', '"abc', "nq'[abc"):
            with self.subTest(tail=tail):
                self.assertFalse(analyze("select " + tail + ' where id=null'))
                with self.assertRaises(ValueError):
                    lex('select ' + tail)

    def test_quoted_keywords(self):
        sql = "select q'{from x) and y;}' from books where title=:or and book_id=1"
        self.assertFalse(analyze(sql, DATA))
        with self.assertRaises(ValueError):
            lex(sql)


class TreeTests(unittest.TestCase):
    def parse(self, sql):
        return parse_statement(Source(sql).masked)

    def test_derived_and_scalar_scope(self):
        sql = ('select q.t, (select b.title from books b where b.book_id=q.id) '
               'from (select title t, book_id id from books) q')
        tree = self.parse(sql)
        outer, scalar, view = tree.groups
        self.assertEqual(tree.postorder, [1, 2, 0])
        self.assertEqual(outer.select.width, 2)
        self.assertEqual(outer.select.columns, ((7, 'Q', 'T', 'T'),))
        self.assertEqual((scalar.parent, scalar.scope_parent), (0, 0))
        self.assertEqual((view.parent, view.scope_parent), (0, None))
        self.assertEqual([c.label for c in view.select.columns], ['T', 'ID'])
        self.assertFalse(analyze(sql, DATA))

    def test_set_branches(self):
        tree = self.parse('select title from books union all select name from authors')
        self.assertEqual([n.operator for n in tree.groups], [None, 'UNION'])
        self.assertEqual([n.select.columns[0].name for n in tree.groups], ['TITLE', 'NAME'])
        self.assertEqual(tree.postorder, [0, 1])

    def test_cte_shadowing(self):
        sql = 'with books as (select name as title from authors) select books.book_id from books'
        self.assertEqual([x[:3] for x in analyze(sql, DATA)], [('OL006', 1, sql.index('books.book_id') + 1)])

    def test_unbalanced(self):
        for sql in ('select (title from books', 'select title) from books'):
            self.assertIsNone(self.parse(sql))

    def test_deep_groups(self):
        tree = self.parse('select ' + '(' * 2000 + '1' + ')' * 2000 + ' from dual')
        self.assertEqual(len(tree.groups), 2001)
        self.assertEqual(tree.postorder[-1], 0)
