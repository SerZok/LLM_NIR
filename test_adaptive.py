import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import adaptive as ad
from study import repair
import study_check as sc
from study_report import metrics, summarize, paired


def version(h,code,failed=(),status='failed'):
    v = dict(code=code,strategy='local',base=0,
             open=dict(status=status,failed_cases=list(failed),passed=24-len(failed)))
    ad.annotate(h,v)
    return v


class AdaptiveTests(unittest.TestCase):
    @patch('study_check.subprocess.run')
    def test_worker_protocol(self,run):
        examples = [(10,'','source_error'),(12,'','timeout'),(13,'','runtime_error'),
                    (13,'runtime error: bad shift','undefined_behavior'),(0,'','runtime_error')]
        for rc,err,status in examples:
            with TemporaryDirectory() as tmp:
                run.return_value = SimpleNamespace(returncode=rc,stdout='',stderr=err)
                result = sc.worker(Path(tmp)/'worker','code',[(1,2)])
                self.assertEqual(result['status'],status)
                self.assertEqual(run.call_args.kwargs['input'],'1 2\n')
                self.assertEqual({p.name for p in (Path(tmp)/'worker').iterdir()},
                                 {'driver.cpp','source.cpp'})

    def test_paired_unit_is_task(self):
        def result(status):
            return dict(history=[version([], 'a',status=status)],selected=0,
                        control=dict(status=status))
        task = dict(A=result('failed'),D=result('passed'))
        run = dict(results={'one':task,'two':task})
        row = paired([run]*5,['A','D'])[0]
        self.assertEqual(row['tasks_positive'],2)
        self.assertEqual(row['sign_flip_p'],0.5)

    def test_metrics_and_control(self):
        first = version([], 'old',['Case00'])
        new = version([first],'new',status='passed')
        for v in (first,new):
            v.update(seconds=1,tokens=5)
        a = dict(history=[first],selected=0,control=dict(status='failed'))
        d = dict(history=[first,new],selected=1,control=dict(status='passed'))
        data = {'task':dict(A=a,D=d)}
        ok = metrics(data,'D',2)
        self.assertEqual((ok['fixed'],ok['gain_pp'],ok['calls'],ok['tokens']),(1,100,2,10))
        d['control']['status'] = 'failed'
        bad = metrics(data,'D',2)
        self.assertEqual((bad['correct'],bad['rejected'],bad['fixed_pct']),(0,1,0))
        rows = [dict(seed=i,method='D',**r) for i,r in enumerate([ok,bad])]
        stats = {r['metric']:r for r in summarize(rows,['D'])}
        self.assertEqual(stats['pct']['mean'],50)
        self.assertAlmostEqual(stats['pct']['sd'],50*2**0.5)

    def test_ablation(self):
        h = [version([], 'a',['Case00'])]
        h.append(version(h,'a',['Case00']))
        self.assertEqual(ad.strategy(h,'C_rep')[0],'rethink')
        self.assertEqual(ad.strategy(h,'C_reg')[0],'refined')
        self.assertEqual(ad.strategy(h,'C_strategy')[1],'stalled')
        self.assertEqual(ad.select(h,'C_rep'),1)
        self.assertEqual(ad.select(h,'C_reg'),0)

    def test_hash(self):
        h = [version([], '"a b"\n')]
        self.assertEqual(version(h,'"a b"\n')['repeat'],'exact')
        self.assertEqual(version(h,'"a b"\r\n')['repeat'],'normalized')
        self.assertFalse(version(h,'"ab"\n')['repeat'])

    def test_regression(self):
        h = [version([], 'a',['Case00','Case01'])]
        h.append(version(h,'b',['Case02']))
        self.assertTrue(h[-1]['regression'])
        self.assertEqual(ad.select(h,'D'),0)
        self.assertEqual(ad.strategy(h,'D')[0],'rollback')
        h.append(version(h,'c',['Case01']))
        self.assertEqual(ad.select(h,'D'),2)

    def test_budget(self):
        initial = version([], 'a',['Case00'])
        row = repair(initial,'D',2,lambda h: version(h,'a',['Case00']))
        self.assertEqual(len(row['history']),3)
        self.assertEqual(ad.strategy(row['history'],'D')[0],'rethink')
        self.assertEqual(repair(initial,'D',2,None,0)['stop'],'time')

    def test_classification_and_separation(self):
        for status in ad.HINT:
            h = [version([], 'code',status=status)]
            h[0]['control'] = dict(detail='SECRET')
            text = ad.prompt(h,'D',0,ad.strategy(h,'D')[0])
            self.assertIn(status,text)
            self.assertNotIn('SECRET',text)
        self.assertEqual(len(set(sc.DOMAIN)-set(sc.OPEN)),40377)
        self.assertFalse(sc.flags('if (b == 0) return 0;'))
        self.assertIn('system_or_io',sc.flags('fopen("/src/tests.cpp","r");'))

