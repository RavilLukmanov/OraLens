import unittest
from oralens import analyze


class ToDateConstraints(unittest.TestCase):
    def results(self, clause):
        return [(r.code, r.line, r.column)
                for r in analyze('select 1 from t where ' + clause)
                if r.code in ('OL022', 'OL023')]

    def test_formats(self):
        formats = [('2024-02-29', 'YYYY-MM-DD')]
        for sep in './-':
            for year in ('YYYY', 'RRRR'):
                formats.append((f'29{sep}02{sep}2024', f'DD{sep}MM{sep}{year}'))
        for value, fmt in formats:
            with self.subTest(fmt=fmt):
                expr = f"to_date('{value}', /* mask */ '{fmt.lower()}')"
                self.assertEqual(self.results(f"d >= {expr}\n and d < DATE '2024-02-29'"),
                                 [('OL022', 2, 8)])
                self.assertFalse(self.results(f"d > {expr} and d < DATE '2024-03-01'"))

    def test_bounds(self):
        a = "to_date('01.11.2026','dd.mm.rrrr')"
        b = "TO_DATE('2026-12-01','YYYY-MM-DD')"
        for clause, code in [(f'd between {b} and {a}', 'OL022'),
                             (f'{b} <= d and d < {a}', 'OL022'),
                             (f'd >= {a} and d >= {b}', 'OL023'),
                             (f'd between {a} and {b} and d > {b}', 'OL022')]:
            self.assertEqual([r[0] for r in self.results(clause)], [code], clause)
        self.assertFalse(self.results(f'd >= {b} or d < {a}'))

    def test_opaque_calls(self):
        for args in ("'29.02.2023','DD.MM.YYYY'", "'01.01.24','dd.mm.rrrr'",
                     "'01.01.2024'", " :p7,'dd.mm.yyyy'", "'01.01.2024',:fmt",
                     "'01.01.2024','DD/MM/YYYY'", "'01.01.2024','MM.DD.YYYY'",
                     "'01.01.2024','DD.MM.YYYY','NLS_DATE_LANGUAGE=English'",
                     "'01.01.2024'||'','DD.MM.YYYY'", "'01.01.0000','DD.MM.YYYY'"):
            self.assertFalse(self.results(f"d >= DATE '2026-01-01' and d < to_date({args})"), args)
        call = "to_date('01.01.2024','dd.mm.yyyy')"
        for expr in (call + ' + 1000', 'pkg.' + call, 'my_' + call, f"q'[{call}]'"):
            self.assertFalse(self.results(f"d >= DATE '2026-01-01' and d < {expr}"), expr)
