import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path
from statistics import mean

import oracle
import sandbox
from artifacts import record

TASKS = [
    ('max','Return the larger of a and b.',max,'a>b?a:b','a<b?a:b'),
    ('distance','Return absolute difference of a and b.',lambda a,b:abs(a-b),'a>b?a-b:b-a','a-b'),
    ('sum','Return the sum of a and b.',lambda a,b:a+b,'a+b','a-b')
]


def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')


def run(root,args,name,task,kind,code=None,reference=None):
    start = time.monotonic()
    folder = root/name
    folder.mkdir()
    llm = oracle.Oracle(args.model,task,folder)
    steps = []
    error = ''
    status = 'oracle_error'
    try:
        if code is None:
            code = llm.code()
        (folder/'raw.cpp').write_text(code, encoding='utf8')
        cases = llm.tests(reference,getattr(args,'oracle','formula'))
        save(folder/'cases.json', cases)
        for i in range(args.fixes+1):
            attempt = folder/str(i)
            attempt.mkdir()
            (attempt/'source.cpp').write_text(code, encoding='utf8')
            result = sandbox.check(attempt,cases,kind=='broken_test')
            steps.append(result)
            record(root,attempt,result,task=name,model=args.model,attempt=i,
                   author=args.model if i or llm.calls and llm.calls[0]['kind']=='generate' else 'input',
                   oracle='reference' if reference else getattr(args,'oracle','formula'),planned=len(cases))
            save(attempt/'result.json',result)
            status = result['status']
            if status=='passed':
                (folder/'approved.cpp').write_text(code,encoding='utf8')
                break
            if (status not in ('failed','runtime_error','source_error','timeout')
                    or i==args.fixes or kind in ('hang','broken_test','compile')):
                break
            code = llm.code(code,result['detail'])
    except oracle.InvalidOracle as exc:
        status = 'oracle_error'
        error = str(exc)
    except Exception as exc:
        error = repr(exc)
        status = 'error'
    row = dict(name=name,kind=kind,task=task,model=args.model,
               first=steps[0]['status'] if steps else status,final=status,
               iterations=len(steps),llm_calls=len(llm.calls),
               fix_calls=sum(c['kind']=='fix' for c in llm.calls),
               llm_sec=round(sum(c['seconds'] for c in llm.calls),3),
               test_sec=round(sum(s['seconds'] for s in steps),3),
               total_sec=round(time.monotonic()-start,3),error=error)
    print(name,row['first'],'->',status,row['total_sec'],error,flush=True)
    return row


def summary(rows):
    initial = [r for r in rows if r['first'] in ('passed','failed','timeout','runtime_error','source_error','test_error')]
    built = [r for r in initial if r['first']!='source_error']
    defects = [r for r in initial if r['kind']=='defect' and r['first'] in ('passed','failed')]
    detected = sum(r['first']=='failed' for r in defects)
    def pct(n,d):
        return round(100*n/d,2) if d else None
    return dict(runs=len(rows), builds=len(initial),built=len(built),build_pct=pct(len(built),len(initial)),
                defects_checked=len(defects),detected=detected,accepted_defects=len(defects)-detected,
                detection_pct=pct(detected,len(defects)),false_accept_pct=pct(len(defects)-detected,len(defects)),
                recovered=sum(r['first']!='passed' and r['final']=='passed' for r in rows),
                mean_sec=round(mean(r['total_sec'] for r in rows),3),
                llm_calls=sum(r['llm_calls'] for r in rows),mean_calls=round(mean(r['llm_calls'] for r in rows),3),
                fixes=sum(r['fix_calls'] for r in rows))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--task')
    parser.add_argument('--oracle',choices=['formula','direct'],default='formula')
    parser.add_argument('--source',type=Path)
    parser.add_argument('--model',default='qwen2.5-coder:3b')
    parser.add_argument('--fixes',type=int,choices=range(5),default=2)
    args = parser.parse_args()
    if args.source and not args.task:
        parser.error('--source requires --task')
    root = Path('runs')/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    root.mkdir(parents=True)
    print(root,flush=True)
    model = next(m for m in oracle.api('tags')['models'] if m['name']==args.model)
    save(root/'config.json',dict(model=model,oracle=args.oracle,options=oracle.OPTIONS,image=sandbox.IMAGE,
                                 fixes=args.fixes,ollama=oracle.api('version')))
    jobs = []
    if args.task:
        jobs.append(('custom',args.task,'custom',args.source.read_text(encoding='utf-8-sig') if args.source else None,None))
    else:
        for name,task,ref,good,bad in TASKS:
            for kind,expr in [('correct',good),('defect',bad)]:
                jobs.append((name+'_'+kind,task,kind,'int solve(int a,int b){return '+expr+';}',ref))
        for kind,body in [('broken_test','return a+b;'),('hang','while(true){}'),('compile','return a+;')]:
            jobs.append((kind,TASKS[-1][1],kind,'int solve(int a,int b){'+body+'}',TASKS[-1][2]))
    rows = []
    for job in jobs:
        row = run(root,args,*job)
        rows.append(row)
        with (root/'metrics.csv').open('a',encoding='utf-8-sig',newline='') as f:
            writer = csv.DictWriter(f,row.keys(),delimiter=';')
            if len(rows)==1:
                writer.writeheader()
            writer.writerow(row)
        with (root/'metrics.jsonl').open('a',encoding='utf8') as f:
            print(json.dumps(row,ensure_ascii=False),file=f)
        save(root/'summary.json',summary(rows))
        if row['first'] in ('infra_error','error','sandbox_timeout'):
            raise SystemExit(2)
    if args.task:
        if rows[0]['final']!='passed':
            raise SystemExit(1)
        print((root/'custom/approved.cpp').read_text(encoding='utf8'))
    else:
        print(summary(rows))
        if any(r['final'] in ('error','infra_error','sandbox_timeout') for r in rows):
            raise SystemExit(2)


if __name__=='__main__':
    main()
