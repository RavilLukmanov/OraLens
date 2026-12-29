"""Cross-engine targeted regression tests, independent of the corpus expectations."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'core'))
from oralens import analyze


class WebRegressions(unittest.TestCase):
    def test_public_demo(self):
        subprocess.run(['node', 'tools/demo_diagnostics.cjs'], cwd=ROOT, timeout=30,
                       check=True, stdout=subprocess.PIPE)

    def test_incomplete_case_diagnostic(self):
        for sql, message in (
            ('begin case when ok then null;', 'Unclosed procedural CASE. Expected END CASE.'),
            ('select case when ok then 1', 'Unclosed CASE expression. Expected END.'),
            ('select (1', 'Unclosed parenthesis.'),
        ):
            result = subprocess.run(
                ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
                input=json.dumps([sql]), text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Error: ' + message, result.stderr)

    def test_examples(self):
        rows = json.loads((ROOT / 'web/regression.json').read_text(encoding='utf-8'))
        # Exercise comment masking and mixed-case tokens without altering quoted text.
        cases = [(r['sql'], r['codes']) for r in rows]
        cases += [('/* synthetic control */\n' + sql, codes) for sql, codes in cases]
        web = json.loads(subprocess.check_output(
            ['node', 'tools/compare_engines.cjs'], cwd=ROOT, timeout=60,
            input=json.dumps([sql for sql, _ in cases]), text=True))
        self.assertEqual(len(web['results']), len(cases))
        self.assertEqual(len(web['locations']), len(cases))
        for (sql, codes), actual, locations in zip(cases, web['results'], web['locations']):
            with self.subTest(sql=sql):
                self.assertEqual(sorted(actual), sorted(codes))
                findings = analyze(sql)
                self.assertEqual(sorted(f.code for f in findings if f.code in web['rules']),
                                 sorted(codes))
                self.assertEqual(sorted([f.code, f.line, f.column] for f in findings if f.code in web['rules']),
                                 sorted(locations))

    def test_followup_expected_findings(self):
        # Independent controls: expected rule codes, not just engine agreement.
        cases = [
          ('select * from a,b where (a.id=b.id(+)) and b.x=1',['OL004']),
          ('select * from a,b where (((a.id=b.id(+)))) and b.x=1',['OL004']),
          ('select * from a,b where (a.id=b.id(+)) and (b.x=1 or b.x is null)',[]),
          ('select * from a,b where exists(select 1 from t b where a.id=b.id(+)) and b.x=1',[]),
          ('select * from a left join b on a.id=b.id where not (b.x is null)',['OL004']),
          ('select * from a left join b on a.id=b.id where not (b.x is not null)',[]),
          ('select * from a left join b on a.id=b.id where not (b.x is null or a.x=1)',['OL004']),
          ('select * from a left join b on a.id=b.id where not (b.x is null and a.x=1)',[]),
          ('select * from a left join b on a.id=b.id where b.x not in (select x from empty_table)',[]),
          ('with q as (select id from t union select id from u) select * from a left join b on a.id=b.id where b.x=1',['OL004']),
          ('select * from a left join b on a.id=b.id where b.x=1 and exists(select 1 from t union select 1 from u)',['OL004']),
          ('select * from a left join b on a.id=b.id where b.x=1 union select * from t',[]),
          ('select * from t where id=nvl(p_id,-1)',[]),
          ('select * from t where p_id=nvl(p_x,0)',[]),
          ('select * from t where id=nvl(t.id,-1)',['OL009']),
          ('select * from t x where id=nvl(y.id,-1)',[]),
          ('select * from t where nvl(x,:v)=:w',['OL009']),
          ('select * from t where a < > null',[]),
          ('select * from t where a <> null',['OL005']),
          ('select * from t where a between 1 and 3 and a > 2',[]),
          ('select * from t where a >= 1 and a > 2',['OL023']),
          ('select * from t where a <= -1.5 and a > -1.5',['OL022']),
          ('select * from t where a = 1 and a = 2',['OL022']),
          ('select * from t where a in (1,2) and a=3',['OL022']),
          ('select * from t where a is null or a=1',[]),
          ('select * from t where t.x=1 and u.x=2',[]),
          ('select * from t where a=1 and a=2 and b=1 and b=2',['OL022','OL022']),
          ('select * from t where a=3 and (a=1 or a=2)',['OL022']),
          ('select * from t where a=3 and (a=1 or a=3)',[]),
          ('select * from t where a=99999999999999999999999999999999999998 and a=99999999999999999999999999999999999999',['OL022']),
          ('select * from t where a=99999999999999999999999999999999999998 and a<=99999999999999999999999999999999999999',['OL023']),
          ('select * from t where a=100 and a=1e2',[]),
          ('select * from t where a=0.000000000000000000000000000000000001 and a=0.000000000000000000000000000000000002',['OL022']),
          ('select * from a,b,c,d where a.x=b.x and c.x=d.x',['OL025']),
          ('select * from a,b,c where a.x=b.x and c.x=1',['OL025']),
          ('select * from a,b where a.x=b.x',[]),
          ('select * from a,b where a.x=z.x',[]),
          ('select * from a,b where 1<a.x',['OL025']),
          ('select * from a,b where a.x=-1.5',['OL025']),
          ('select * from a,b,c where a.x=b.x(+) and c.x=1',['OL025']),
          ('select * from a,b where a.x=b.x(+) and b.x=1',['OL004']),
        ]
        target={'OL004','OL005','OL009','OL022','OL023','OL025'}
        web=json.loads(subprocess.check_output(['node','tools/compare_engines.cjs'],cwd=ROOT,
                       input=json.dumps([sql for sql,_ in cases]),text=True,timeout=60))
        for (sql,expected),loc in zip(cases,web['locations']):
            with self.subTest(sql=sql):
                py=[list(f[:3]) for f in analyze(sql) if f.code in target]
                js=[f for f in loc if f[0] in target]
                self.assertEqual(sorted(f[0] for f in py),sorted(expected))
                self.assertEqual(sorted(f[0] for f in js),sorted(expected))
                self.assertEqual(sorted(py),sorted(js))

    def test_seeded_numeric_parity(self):
        # Broader deterministic matrix for the documented numeric subset; not universal SQL parity.
        import random
        rng = random.Random(129)
        queries=[]
        for _ in range(500):
            clauses=[]
            for _ in range(rng.randint(2,5)):
                x=rng.choice(['a','b','t.x'])
                op=rng.choice(['=','<>','!=','<','>','<=','>=','IS NULL','IS NOT NULL','BETWEEN','IN'])
                n=rng.choice(['0','1','2','-1','1.5'])
                clauses.append(x+' '+op+('' if op.startswith('IS') else ' '+(n+' AND 2' if op=='BETWEEN' else '('+n+',2)' if op=='IN' else n)))
            queries.append('select * from t where '+' and '.join(clauses))
        web=json.loads(subprocess.check_output(['node','tools/compare_engines.cjs'],cwd=ROOT,
                       input=json.dumps(queries),text=True,timeout=60))
        target={'OL022','OL023'}
        for sql,loc in zip(queries,web['locations']):
            with self.subTest(sql=sql):
                self.assertEqual(sorted(list(f[:3]) for f in analyze(sql) if f.code in target),
                                 sorted(f for f in loc if f[0] in target))


if __name__ == '__main__':
    unittest.main()
