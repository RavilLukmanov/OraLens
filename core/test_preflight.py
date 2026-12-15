from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from dependencies import dependencies
from metadata import load_metadata
from oralens import analyze
from plans import parse_plan, SAMPLE_A


class PreflightTests(unittest.TestCase):
    def test_oracle_identifier(self):
        for name in ('null$col', 'NULL#VALUE', 'null_foo'):
            self.assertFalse(analyze('select * from t where id = ' + name))

    def test_non_direct_left_operand(self):
        for op in ('+', '-', '*', '/', '||'):
            self.assertFalse(analyze(f'select * from t where id {op} null = 2'))

    def test_direct_controls(self):
        for expr in ['null != id', 'id = /* check */ (NULL)', 'id = NULL']:
            self.assertEqual([x.code for x in analyze('select * from t where '+expr)], ['OL005'])

    def test_join_then_comma(self):
        sql = 'select * from a join b on a.x=coalesce(b.x,b.y), c where c.x=b.x'
        self.assertEqual([r['name'] for r in dependencies(sql)['rows']], ['A','B','C'])

    def test_no_phantom_sources(self):
        sql = 'select x, y from a join b on a.x in (1,2) where b.x in (3,4) order by x,y'
        self.assertEqual([r['name'] for r in dependencies(sql)['rows']], ['A','B'])

    def test_interrupted_plan(self):
        for gap in ['wrapped text', '-----']:
            with self.assertRaises(ValueError):
                parse_plan(SAMPLE_A.replace('|*  2',gap+'\n|*  2'))

    def test_plan_trailer(self):
        self.assertEqual(len(parse_plan(SAMPLE_A+'\nPredicate Information\n 2 - filter(X=1)')['rows']), 5)

    def test_duplicate_plan_header(self):
        with self.assertRaises(ValueError):
            parse_plan(SAMPLE_A.replace('E-Rows', 'A-Rows'))

    def test_invalid_workbook(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)/'bad.xlsx'
            p.write_bytes(b'plain text')
            with self.assertRaises(ValueError):
                load_metadata(p)

    def test_expanded_workbook_budget(self):
        with TemporaryDirectory() as folder:
            p = Path(folder)/'sample.xlsx'
            with ZipFile(p, 'w') as archive:
                archive.writestr('example.xml', '123456789')
            with patch('metadata.XLSX_BYTES', 8, create=True):
                with self.assertRaisesRegex(ValueError, 'expanded'):
                    load_metadata(p)
