"""Paired comparison of raw generation and the regular, unassisted MVP."""
import argparse
import csv
import json
import math
from datetime import datetime
from pathlib import Path

import oracle
import sandbox
import tester
from report import report

TASKS = {
    'sum': ('Return a+b.', lambda a,b:a+b),
    'distance': ('Return the absolute difference of a and b.', lambda a,b:abs(a-b)),
    'median': ('Return the median of the three integers a, b and 0.', lambda a,b:sorted([a,b,0])[1]),
    'gcd': ('Return the nonnegative greatest common divisor of a and b. Return 0 for (0,0).',math.gcd),
    'floor': ('Return floor(a/b), rounding toward negative infinity. Return 0 if b=0.',lambda a,b:a//b if b else 0),
    'mod': ('Return the nonnegative remainder of a modulo abs(b). Return 0 if b=0.',lambda a,b:a%abs(b) if b else 0),
    'even': ('Count even integers in the closed interval from min(a,b) to max(a,b).',lambda a,b:max(a,b)//2-(min(a,b)-1)//2),
    'lcm': ('Return the nonnegative least common multiple of a and b, zero if either is zero.',math.lcm),
    'circle': ('Return shortest distance in unit steps on a circle of circumference 24 between positions a and b. Positions wrap modulo 24.',lambda a,b:min((a-b)%24,(b-a)%24)),
    'square': ('Return 1 if a+b is a perfect square of an integer (including zero), else 0.',lambda a,b:int(a+b>=0 and math.isqrt(a+b)**2==a+b)),
    'bits': ('Return the number of differing bits between the low 8 bits of a and b in twos complement.',lambda a,b:((a^b)&255).bit_count()),
    'range_sum': ('Return the sum of all integers from min(a,b) through max(a,b), inclusive.',lambda a,b:(a+b)*(abs(a-b)+1)//2)
}


def judge(folder, code, ref):
    folder.mkdir()
    (folder/'source.cpp').write_text(code,encoding='utf8')
    domain = range(-100,101)
    (folder/'expected.txt').write_text(' '.join(str(ref(a,b)) for a in domain for b in domain),encoding='ascii')
    result = sandbox.check(folder,[],exhaustive=True)
    tester.save(folder/'result.json',result)
    if result['status'] in ('infra_error','sandbox_timeout'):
        raise RuntimeError(result)
    return result['status']


def pair(root, args, name, task, ref):
    folder = root/name
    folder.mkdir()
    llm = oracle.Oracle(args.model,task,folder)
    try:
        code = llm.code()
    except (ValueError, KeyError) as exc:
        return dict(model=args.model,name=name,raw='empty',checked='blocked',gate='no_code',
                    final='no_code',raw_sec=llm.calls[0]['seconds'],extra_sec=0,calls=1,fixes=0,
                    cases=0,wrong_labels=0,error=str(exc))
    (folder/'raw.cpp').write_text(code,encoding='utf8')
    return evaluate(folder,args,task,ref,code,args.model,llm.calls[0]['seconds'])


def evaluate(folder,args,task,ref,code,generator,raw_sec,raw=None):
    row = tester.run(folder,args,'pipeline',task,'custom',code)
    if row['final'] in ('infra_error','sandbox_timeout'):
        raise RuntimeError(row)
    path = folder/'pipeline'
    cases = json.loads((path/'cases.json').read_text()) if (path/'cases.json').exists() else []
    if raw is None:
        raw = judge(folder/'baseline',code,ref)
    checked = 'blocked'
    if row['final']=='passed':
        approved = (path/'approved.cpp').read_text(encoding='utf8')
        checked = judge(folder/'verified',approved,ref)
    return dict(model=generator,name=folder.name,raw=raw,checked=checked,gate=row['first'],
                final=row['final'],raw_sec=raw_sec,extra_sec=row['total_sec'],
                calls=1+row['llm_calls'],fixes=row['fix_calls'],cases=len(cases),
                wrong_labels=sum(ref(a,b)!=y for a,b,y in cases),error=row['error'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--oracle',choices=['formula','direct'],default='formula')
    parser.add_argument('--models',nargs='+',default=['qwen2.5-coder:1.5b','gemma3:1b'])
    parser.add_argument('--fixes',type=int,choices=range(5),default=2)
    args = parser.parse_args()
    root = Path('runs')/datetime.now().strftime('paired-%Y%m%d-%H%M%S-%f')
    root.mkdir(parents=True)
    print(root,flush=True)
    models = {m['name']:m for m in oracle.api('tags')['models']}
    tester.save(root/'config.json',dict(models=[models[m] for m in args.models],
                ollama=oracle.api('version'),image=sandbox.IMAGE,options=oracle.OPTIONS,
                oracle=args.oracle,judge_image=sandbox.BASE_IMAGE,
                fixes=args.fixes,tasks={k:v[0] for k,v in TASKS.items()}))
    with (root/'pairs.csv').open('w',newline='',encoding='utf-8-sig') as f:
        writer = None
        for i,args.model in enumerate(args.models):
            group = root/str(i)
            group.mkdir()
            for name,(task,ref) in TASKS.items():
                print(args.model,name,flush=True)
                row = pair(group,args,name,task,ref)
                if writer is None:
                    writer = csv.DictWriter(f,row.keys(),delimiter=';')
                    writer.writeheader()
                writer.writerow(row)
                f.flush()
                print(row['raw'],row['checked'],flush=True)
    print(report(root))


if __name__=='__main__':
    main()
