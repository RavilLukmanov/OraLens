"""Synthetic pairs based on reported Oracle review gaps."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oralens import analyze


class LegacyPatterns(unittest.TestCase):
    def test_pairs(self):
        for code, hit, miss in [
            ('OL003', "d <= date '2026-01-31'", "d < date '2026-02-01'"),
            ('OL003', "d between to_date('01.01.2026','dd.mm.rrrr') and to_date('31.01.2026','dd.mm.yyyy')",
             "d <= to_date('31.02.2026','dd.mm.yyyy')"),
            ('OL003', "d <= to_date('2026-02-01','YYYY-MM-DD')", "d <= date '2026-02-01' - 1"),
            ('OL004', 'select a.x from a,b where a.id=b.id(+) and b.flag=1',
             'select a.x from a,b where a.id=b.id(+) and b.flag(+)=1'),
            ('OL004', 'select a.x from a,b where b.flag=1 and b.id(+)=a.id',
             'select a.x from a,b where b.id(+)=a.id and b.flag is null'),
            ('OL005', 'begin if v = null then null; end if; end;',
             'begin if v is null then null; end if; end;'),
            ('OL005', 'begin if ok then null; elsif null <> v then null; end if; end;',
             'begin if ok then update t set x=null where id=:id; end if; end;'),
            ('OL001', 'select case when a=1 or b=2 and c=3 then 1 end from t',
             'select case when (a=1 or b=2) and c=3 then 1 end from t'),
            ('OL001', 'select case when a between 1 and 2 or b and c then 1 end from t',
             'select case when a or b then 1 when c and d then 2 end from t'),
        ]:
            for sql, expected in [(hit, [code]), (miss, [])]:
                with self.subTest(sql=sql):
                    self.assertEqual([x.code for x in analyze(sql)], expected)

    def test_cp1251(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'sample.sql'
            path.write_bytes('-- Пример\nbegin if v = null then null; end if; end;'.encode('cp1251'))
            cmd = [sys.executable, str(Path(__file__).with_name('oralens.py')), str(path)]
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            output = subprocess.check_output(cmd + ['--encoding', 'cp1251'])
            self.assertIn(b'2:12 OL005', output)

    def test_sheet_limits(self):
        from unittest.mock import Mock
        from metadata import bounded_rows
        for rows, cols in [(200002, 5), (1, 129), (200001, 12)]:
            sheet = Mock(max_row=rows, max_column=cols)
            with self.assertRaises(ValueError):
                list(bounded_rows(sheet))
            sheet.iter_rows.assert_not_called()
        sheet = Mock(max_row=None, max_column=None)
        sheet.iter_rows.return_value = [[None] * 129]
        with self.assertRaises(ValueError):
            list(bounded_rows(sheet))
