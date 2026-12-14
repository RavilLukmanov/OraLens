import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from importlib.util import find_spec
from metadata import FIELDS, load_metadata, parse_rows

SAMPLE = Path(__file__).with_name('columns.csv')


class MetadataTests(unittest.TestCase):
    def test_sample(self):
        data = load_metadata(SAMPLE)
        self.assertEqual(len(data), 5)
        self.assertEqual(data['DEMO', 'BOOKS', 'AUTHOR_ID'], ('NUMBER', True))
        self.assertFalse(data['DEMO', 'AUTHORS', 'AUTHOR_ID'].nullable)

    def test_csv_variants(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'data.csv'
            for sep in (';', '\t', ','):
                path.write_text('nullable,owner,column_name,data_type,table_name\n'
                                'N,A,Id,NUMBER,T\n'.replace(',', sep), encoding='utf-8-sig')
                self.assertIn(('A', 'T', 'Id'), load_metadata(path))

    def test_invalid(self):
        row = ['A', 'T', 'C', 'NUMBER', 'N']
        for rows in ([], [FIELDS], [FIELDS[:-1]], [FIELDS + ['OWNER']],
                     [FIELDS, row, row], [FIELDS, row[:-1]],
                     [FIELDS, row[:-1] + ['?']], [FIELDS, [''] + row[1:]],
                     [FIELDS, ['=1'] + row[1:]]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                parse_rows(rows)

    @unittest.skipUnless(find_spec('openpyxl'), 'Install openpyxl for Excel tests')
    def test_excel(self):
        from openpyxl import Workbook
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'data.xlsx'
            book = Workbook()
            for line in SAMPLE.read_text().splitlines():
                book.active.append(line.split(','))
            book.save(path)
            self.assertEqual(load_metadata(path), load_metadata(SAMPLE))
            book.active['A2'] = '=1'
            book.save(path)
            with self.assertRaisesRegex(ValueError, 'Row 2'):
                load_metadata(path)
            book.close()
