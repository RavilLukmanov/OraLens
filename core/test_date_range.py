import unittest
from pathlib import Path
from oralens import analyze

PRED = "t.ts between date '2024-02-01' and date '2024-02-29'"


class RangeTests(unittest.TestCase):
    def test_demo(self):
        sql = Path(__file__).with_name('date_range.sql').read_text()
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL003', 3, 19)])

    def test_calendar(self):
        for sql in [PRED, PRED.replace('02-01', '02-29'),
                    PRED.replace(' and ', '\n AND /* upper */ ') + ' and id=1']:
            self.assertEqual([x.code for x in analyze(sql)], ['OL003'])

    def test_skip(self):
        for sql in [PRED + ' + 1', PRED.replace('2024', '2023'),
                    PRED.replace('t.ts', 'trunc(t.ts)'), '-- ' + PRED,
                    "q'[" + PRED + "]'", PRED.replace('between', 'not between'),
                    PRED.replace('02-01', '03-01'), '/* ' + PRED + ' */']:
            with self.subTest(sql=sql):
                self.assertFalse(analyze(sql))

    def test_combined(self):
        sql = 'select * from t where ' + PRED + ' and x=2 or y=3'
        self.assertEqual([x.code for x in analyze(sql)], ['OL003', 'OL001'])
