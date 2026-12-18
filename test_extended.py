import unittest
from collections import Counter

import adaptive as ad
from early_stop import prefix,reason
from extended_tasks import TASKS,META
from study_tasks import TASKS as PILOT


def make(h,code,score,action):
    v = dict(code=code,strategy=action,base=ad.select(h,'D') if h else 0,
             open=dict(status='failed',total=100,passed=score,failed=100-score,
                       failed_cases=[f'Case{i:02}' for i in range(score,100)]))
    ad.annotate(h,v)
    h.append(v)


class ExtendedTests(unittest.TestCase):
    def test_dataset(self):
        self.assertEqual(len(TASKS),100)
        self.assertEqual(len(set(x[0] for x in TASKS.values())),100)
        self.assertEqual(sorted(Counter(t['category'] for t in META.values()).values()),[10]*10)
        for k in PILOT:
            self.assertEqual(TASKS[k],PILOT[k])
        for t in META.values():
            self.assertEqual(len(set(t['pairs'])),100)
            self.assertTrue(all(-100<=x<=100 for p in t['pairs'] for x in p))

    def test_repetition(self):
        h = []
        make(h,'x',98,'generate')
        make(h,'x',98,'diagnose')
        self.assertIsNone(reason(h))
        make(h,'x',98,'rethink')
        self.assertEqual(reason(h),'repeat')
        make(h,'y',99,'restart')
        self.assertEqual(prefix(h,5,True)['selected'],0)
        self.assertEqual(prefix(h,5)['selected'],3)
        self.assertEqual(len(ad.passed(h[-1])),99)
        self.assertIn('of 100',ad.prompt(h,'D',3,'diagnose'))
        self.assertIsNone(reason(h))

    def test_stalled(self):
        h = []
        for i,s in enumerate(['generate','diagnose','rethink','rollback']):
            make(h,str(i),70-i,s)
        self.assertEqual(reason(h),'stalled')
        self.assertTrue(h[-1]['regression'])
        h.pop()
        make(h,'new',70,'restart')
        self.assertEqual(reason(h),'exhausted')


class AccountingTests(unittest.TestCase):
    def test_selected_measurement(self):
        from extended_report import extended_metrics
        h = []
        make(h,'start',80,'generate')
        make(h,'bad',75,'diagnose')
        make(h,'better',95,'rollback')
        for v in h:
            v.update(tokens=100,seconds=2)
        a = dict(history=h[:1],selected=0,control=dict(status='runtime_error'),stop='baseline')
        d = dict(history=h,selected=2,control=dict(status='failed',hidden_failed=1),stop='budget')
        data = dict(test=dict(A=a,D=d))
        m = extended_metrics(data,'D')
        self.assertEqual((m['improved'],m['gain_partial_pp'],m['rejected_regressions']),(1,15,1))
        self.assertEqual((m['final_regressions'],m['regressions']),(0,1))
        self.assertIsNone(m['tokens_per_fix'])
        self.assertEqual(m['hidden_hits'],40300)
        self.assertEqual(m['partial_1'],80)
        self.assertIsNone(extended_metrics(data,'A')['hidden_pct'])

    def test_two_stop_causes(self):
        h = []
        for c,strategy in zip('aaba',['generate','diagnose','rethink','restart']):
            make(h,c,20,strategy)
        self.assertEqual(reason(h),'return')
        h = []
        for c,strategy in zip('abb',['generate','diagnose','rethink']):
            make(h,c,20,strategy)
        self.assertIsNone(reason(h))

