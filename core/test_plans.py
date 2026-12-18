import unittest
from plans import SAMPLE_A, SAMPLE_B, number, parse_plan, plans


class PlanTests(unittest.TestCase):
    def test_tree(self):
        plan = parse_plan(SAMPLE_A)
        self.assertEqual([r['parent'] for r in plan['rows']], [None, 0, 1, 1, 3])
        self.assertEqual([r['depth'] for r in plan['rows']], [0, 1, 2, 2, 3])
        self.assertEqual((plan['hash'], plan['scans'], plan['joins']), ('100001', 1, 1))
        self.assertEqual(plan['rows'][3]['ratio'], 20)

    def test_normalize(self):
        for value, expected in [('2K', 2000), ('1.5M', 1500000), ('3 G', 3000000000),
                                ('0', 0), ('', None), ('-', None), ('1,000', None)]:
            self.assertEqual(number(value), expected)

    def test_missing_and_zero(self):
        sql = '''| Id | Operation | A-Rows | E-Rows | Starts |
        | 0 | SELECT STATEMENT | 1 | | |
        | 1 |  VIEW | 0 | 10 | 2 |
        | 2 |   VIEW | 10 | 0 | 1 |
        | 3 |   VIEW | 1 | 2 | 0 |
        | 4 |   VIEW | 1 | 2 | |
        | 5 |   VIEW | 1K | 10 | 100 |'''
        self.assertEqual([r['ratio'] for r in parse_plan(sql)['rows']], [None,0,None,None,None,1])

    def test_estimates_only(self):
        sql = '''SQL> explain plan
| Id | Operation | Name | Rows | Cost (%CPU)| Time |
| 0  | SELECT STATEMENT | | 4 | 20 (1) | 00:01:00 |
|* 1 |  TABLE ACCESS FULL | BOOKS | 4 | 20 (1) | 00:01:00 |
--------------------
Predicate Information
1 - filter("X"=42)'''
        result = parse_plan(sql)['rows'][1]
        self.assertEqual((result['estimate'], result['elapsed'], result['cost']), ('4', '', '20 (1)'))
        self.assertIsNone(result['ratio'])

    def test_flat(self):
        result = parse_plan('| Id | Operation |\n| 0 | SELECT |\n| 1 | VIEW |')
        self.assertTrue(result['flat'])
        self.assertEqual(result['rows'][1]['parent'], None)

    def test_adaptive(self):
        result = parse_plan(SAMPLE_A.replace('|*  2', '|-* 2'))
        self.assertEqual(result['scans'], 0)
        self.assertTrue(result['rows'][2]['inactive'])
        self.assertIsNone(result['rows'][2]['ratio'])

    def test_diff(self):
        report = plans(dict(a=SAMPLE_A,b=SAMPLE_B))
        self.assertEqual(report['b']['scans'], 2)
        self.assertEqual(len(report['changes']), 5)
        self.assertIn(dict(op='HASH JOIN', name='', a=0, b=1), report['changes'])
        self.assertNotIn('AUTHORS', str(report['changes']))

    def test_ids_not_used_for_matching(self):
        self.assertFalse(plans(dict(a=SAMPLE_A,b=SAMPLE_A.replace('|*  4','|* 14')))['changes'])

    def test_invalid(self):
        for sql in ['', 'select 1 from dual', SAMPLE_A+'\n'+SAMPLE_B,
                    SAMPLE_A.replace('|*  4','|*  3'), SAMPLE_A.replace('AUTHORS','A|B'),
                    'x'*1000001, None]:
            with self.assertRaises(ValueError):
                parse_plan(sql)
        with self.assertRaisesRegex(ValueError, 'Plan B'):
            plans(dict(a=SAMPLE_A,b='bad'))

    def test_no_copy_of_sql_text(self):
        sql = 'select private_text from test\n'+SAMPLE_A+'\nNotes\nprivate_text'
        self.assertNotIn('private_text', str(parse_plan(sql)))

    def test_expanded_stats(self):
        plan = parse_plan("""| Id | Operation | Starts | E Rows | A Rows | Disk Reads | Writes | A Time | Used-Mem | Used-Tmp |
| 0 | SELECT | 1 | 1 | 1 | 999 | 999 | 01:00:00 | | |
| 1 |  VIEW | 2 | 10 | 2 | 1K | 5 | 00:01:00,01 | 42K (0) | 2M |
| 2 |   VIEW | 20 | 0 | 30 | 600 | 9 | 00:00:59.99 | | |""")
        d = plan['diagnostics']
        self.assertEqual(d['metrics'], {'reads':[1,2], 'writes':[2,1], 'elapsed':[1,2]})
        self.assertEqual([x['direction'] for x in d['gaps']], ['Overestimate','Zero estimate with output'])
        self.assertEqual(d['repeats'][0]['per_parent'], 10)
        self.assertEqual(plan['rows'][2]['per_start'], 1.5)
        self.assertEqual(plan['rows'][1]['memory'], '42K (0)')
        self.assertEqual(plan['rows'][1]['temp'], '2M')

    def test_inactive_and_never_started(self):
        d = parse_plan("""| Id | Operation | Starts | E-Rows | A-Rows | Buffers |
| 0 | SELECT | 1 | | | |
|-1 |  VIEW | 20 | 1 | 50000 | 100K |
| 2 |  VIEW | 0 | 2 | 300 | 200K |""")['diagnostics']
        self.assertEqual(d, dict(actuals=False, metrics={}, repeats=[], gaps=[]))

    def test_derived_sample_statistics(self):
        p = parse_plan(SAMPLE_A)
        self.assertEqual(p['rows'][3]['per_start'], 20)
        self.assertEqual(p['diagnostics']['repeats'][0]['buffers_per_start'],120)
        self.assertEqual([x['per_parent'] for x in p['diagnostics']['repeats']], [40,1])
        self.assertEqual([x['id'] for x in p['diagnostics']['gaps']], [1,3,4])

    def test_no_counter_inference_from_cost(self):
        p = parse_plan('| Id | Operation | Cost | Time |\n| 0 | SELECT | 2 | 00:00:15 |\n| 1 |  VIEW | 4 | 00:00:03 |')
        self.assertFalse(p['diagnostics']['metrics'])
        self.assertFalse(p['diagnostics']['actuals'])
