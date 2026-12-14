import unittest
from pathlib import Path
from oralens import analyze


class GroupingTests(unittest.TestCase):
    def test_demo(self):
        sql = Path(__file__).with_name('demo.sql').read_text(encoding='utf8')
        self.assertEqual([x[:3] for x in analyze(sql)], [('OL001', 6, 3)])

    def test_scopes(self):
        for clause, count in [
            ('a=1 and b=2 or c=3 or d=4', 1),
            ('(a=1 and b=2) or c=3', 0),
            ('(a=1 and b=2 or c=3)', 1),
            ('a between 1 and 2 or b=3', 0),
            ('a between abs(1) and 2 or b=3 and c=4', 1),
            ("a='it''s AND' or b=1 /* AND */ -- AND", 0),
            ("a=q'[it's AND]' or b=1", 0),
            ('"AND"=1 or b=:and', 0),
            ('a=1 or exists (select 1 from t where x=1 and y=2)', 0),
            ('a=1 or case when x=1 and y=2 then 1 end=1', 0),
            ('a=1 or b=2; select 1 from t where x=1 and y=2', 0),
        ]:
            with self.subTest(clause=clause):
                self.assertEqual(len(analyze('select * from t where ' + clause)), count)
