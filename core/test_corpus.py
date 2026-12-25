"""Run with python3 core/test_corpus.py for a per-category report."""
from collections import Counter
from pathlib import Path
import unittest

from corpus import cases
from metadata import load_metadata
from oralens import RULES, analyze


def results():
    catalog = load_metadata(Path(__file__).with_name('columns.csv'))
    for key, sql, expected in cases():
        actual = [f.code for f in analyze(sql, catalog)]
        yield key, sql, expected, actual


class Corpus(unittest.TestCase):
    def test_inventory(self):
        rows = list(cases())
        self.assertEqual({code for _, _, expected in rows for code in expected}, set(RULES))
        self.assertEqual(len(set(key for key, _, _ in rows)), 1000)
        self.assertEqual(len(set(sql for _, sql, _ in rows)), 1000)
        self.assertEqual(Counter(key.split('-')[0] for key, _, _ in rows),
                         dict(joins=50, nulls=50, dates=50, logic=50,
                              subqueries=50, analytics=50, procedural=100, constraints=60, grouped_joins=40, disconnected=20, dml_scope=20, division=20, aggregate_nulls=20, tagged_union=20, scalar_review=20, grouped_distinct=20, handler_status=20, cursor_scope=20, select_scope=20, dml_constants=20, repeated_outputs=20, nested_queries=40, cte_chains=40, alias_scopes=40, correlated_queries=40, analytic_windows=40, merge_statements=40, procedural_dml=20))

    def test_incomplete_derived_sources(self):
        catalog = load_metadata(Path(__file__).with_name('columns.csv'))
        for body in ('select * from books', 'select upper(title) label from books',
                     'select title t, book_id t from books', 'select title from missing',
                     'select title from books union all select name from authors'):
            self.assertFalse(analyze(f'select q.bad from ({body}) q', catalog))

    def test_expectations(self):
        for key, sql, expected, actual in results():
            with self.subTest(case=key, sql=sql):
                self.assertEqual(actual, expected)


if __name__ == '__main__':
    totals = {}
    for key, sql, expected, actual in results():
        row = totals.setdefault(key.split('-')[0], Counter())
        row['cases'] += 1
        row['exact'] += expected == actual
        row['extra'] += sum((Counter(actual) - Counter(expected)).values())
        row['missed'] += sum((Counter(expected) - Counter(actual)).values())
        if actual != expected:
            print(key, expected, actual, sql)
    for name, row in totals.items():
        print(name, dict(row))
    unittest.main()
