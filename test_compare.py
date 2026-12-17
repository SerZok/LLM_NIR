import unittest
from report import summarize
from compare import TASKS


class ComparisonTests(unittest.TestCase):
    def test_denominators(self):
        rows = [dict(raw=x, checked=y, cases=4, wrong_labels=1,fixes=1,calls=3,
                     raw_sec=1,extra_sec=4) for x,y in [
                         ('passed','blocked'),('failed','passed'),
                         ('source_error','blocked'),('failed','failed')]]
        result = summarize(rows)
        self.assertEqual(result['raw_success_pct'],25)
        self.assertEqual(result['checked_success_pct'],25)
        self.assertEqual(result['checked_precision_pct'],50)
        self.assertEqual(result['rescued'],1)
        self.assertEqual(result['lost'],1)
        self.assertEqual(result['mean_checked_sec'],5)
        rows[1]['checked']=rows[3]['checked']='blocked'
        self.assertIsNone(summarize(rows)['checked_precision_pct'])

    def test_edges(self):
        for name,a,b,y in [('even',-3,-1,1),('mod',-5,-3,1),('floor',3,-2,-2),
                           ('lcm',0,0,0),('gcd',-6,9,3),('circle',23,0,1),
                           ('bits',-1,0,8),('median',-5,-2,-2),('square',-4,4,1),
                           ('range_sum',3,-2,3),('sum',-100,100,0),('distance',100,-100,200)]:
            self.assertEqual(TASKS[name][1](a,b),y,name)
