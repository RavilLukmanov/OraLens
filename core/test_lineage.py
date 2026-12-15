import unittest
from pathlib import Path
from metadata import load_metadata
from oralens import Source, analyze_source

DATA = load_metadata(Path(__file__).with_name('columns.csv'))


class LineageTests(unittest.TestCase):
    def check(self, sql, expected):
        refs = []
        findings = analyze_source(Source(sql), DATA, refs)
        self.assertEqual(findings, [])
        refs.sort(key=lambda r: (r['line'], r['column']))
        self.assertEqual([r['target'] for r in refs], expected)

    def test_cte_chain(self):
        self.check('with x as (select title as label from books), '
                   'y as (select x.label caption from x) select y.caption from y',
                   ['DEMO.BOOKS.TITLE'] * 3)

    def test_nested_views(self):
        self.check('select v.t from (select d.title t from (select title from books) d) v',
                   ['DEMO.BOOKS.TITLE'] * 3)

    def test_explicit_names(self):
        self.check('with x(n,t) as (select book_id,title from books) select t from x',
                   ['DEMO.BOOKS.BOOK_ID', 'DEMO.BOOKS.TITLE', 'DEMO.BOOKS.TITLE'])

    def test_distinct_inputs(self):
        self.check('with x as (select b.title, a.name from books b join authors a '
                   'on a.author_id=b.author_id) select x.name from x',
                   ['DEMO.BOOKS.TITLE', 'DEMO.AUTHORS.NAME', 'DEMO.AUTHORS.NAME'])

    def test_no_guessing(self):
        for inner in ['select upper(title) title from books', 'select * from books']:
            self.check('select x.title from (' + inner + ') x', [None])
        self.check('select x.t from (select title t, book_id t from books) x',
                   [None, 'DEMO.BOOKS.TITLE', 'DEMO.BOOKS.BOOK_ID'])
        self.check('select x.t from (select title t from books union all select name from authors) x',
                   [None, 'DEMO.BOOKS.TITLE', 'DEMO.AUTHORS.NAME'])

    def test_shadow_and_reset(self):
        self.check('with books as (select name title from authors) select title from books; '
                   'select title from books',
                   ['DEMO.AUTHORS.NAME', 'DEMO.AUTHORS.NAME', 'DEMO.BOOKS.TITLE'])
