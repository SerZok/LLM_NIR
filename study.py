"""Paired feedback study, one directory per seed."""
import argparse
import json
import platform
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import adaptive as ad
import oracle
import study_check as sc
from study_tasks import HEAD, MODEL, TASKS

SCHEMA = dict(type='object',properties={'code':dict(type='string')},required=['code'])


def save(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')


def generate(folder,task,h,m):
    folder.mkdir()
    base = ad.select(h,m) if h else 0
    action,reason = ad.strategy(h,m) if h else ('generate','initial')
    if m in ('A','B'):
        task+=' The harness supplies these headers already:\n'+HEAD+'Use std:: for standard library names.'
    llm = oracle.Oracle(MODEL,task,folder)
    try:
        if not h:
            code = llm.code()
        elif m=='B':
            code = llm.code(h[base]['code'],h[base]['open'].get('detail',''))
        else:
            code = llm.ask('fix',ad.prompt(h,m,base,action),SCHEMA)['code']
        if not isinstance(code,str) or not code.strip():
            code = ''
    except (ValueError,KeyError,TypeError):
        code = ''
    (folder/'model.cpp').write_bytes(code.encode())
    call = llm.calls[0]
    return dict(code=code,base=base,strategy=action,reason=reason,
                seconds=call['seconds'],tokens=call.get('completion_tokens'))


def attempt(folder,name,h,m):
    task,ref = TASKS[name]
    v = generate(folder,task,h,m)
    v['open'] = (sc.check(folder,v['code'],ref) if v['code'] else
                 dict(status='invalid_response',detail='Invalid response'))
    ad.annotate(h,v)
    save(folder/'attempt.json',v)
    print(name,m,len(h),v['open']['status'],v['open'].get('passed'),v['repeat'],flush=True)
    return v


def repair(initial,m,budget,step,limit=600):
    h = [initial]
    end = time.monotonic()+limit
    while True:
        if h[-1]['open']['status']=='passed':
            stop = 'passed'
        elif len(h)>budget:
            stop = 'budget'
        elif time.monotonic()>=end:
            stop = 'time'
        elif not ad.strategy(h,m)[0]:
            stop = 'no_strategy'
        else:
            h.append(step(h))
            continue
        return dict(history=h,selected=ad.select(h,m),stop=stop)


def task_run(root,name,methods,budget):
    folder = root/name
    folder.mkdir()
    initial = attempt(folder/'A0',name,[],'A')
    rows = {}
    for m in methods:
        rows[m] = repair(initial,m,0 if m=='A' else budget,
                         lambda h: attempt(folder/f'{m}{len(h)}',name,h,m))
    save(folder/'selection.json',rows)
    # No independent result exists until all arms have frozen their choices.
    verified = {}
    for m,row in rows.items():
        v = row['history'][row['selected']]
        if v['sha'] not in verified:
            path = folder/('control-'+v['sha'])
            path.mkdir()
            result = (sc.check(path,v['code'],TASKS[name][1],True) if v['code']
                      else dict(status='invalid_response'))
            save(path/'result.json',result)
            verified[v['sha']] = result
        row['control'] = verified[v['sha']]
    save(folder/'results.json',rows)
    return name,rows


def command(*args):
    return subprocess.check_output(args,encoding='utf8',errors='replace').strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seeds',type=int,nargs='+',default=[42,43,44])
    parser.add_argument('--budget',type=int,choices=[1,2,3,5],default=2)
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--ablation',action='store_true')
    args = parser.parse_args()
    names = ['sum','mod'] if args.smoke else list(TASKS)
    methods = list('ABCD')+(['C_rep','C_reg','C_strategy'] if args.ablation else [])
    for seed in args.seeds:
        oracle.OPTIONS['seed'] = seed
        root = Path('runs')/datetime.now().strftime(
            ('smoke' if args.smoke else 'study')+f'-{seed}-%Y%m%d-%H%M%S-%f')
        root.mkdir(parents=True)
        print(root,flush=True)
        meta = dict(date=datetime.now().astimezone().isoformat(),command=sys.argv,
                    model=next(x for x in oracle.api('tags')['models'] if x['name']==MODEL),
                    options=oracle.OPTIONS,ollama=oracle.api('version'),os=platform.platform(),
                    python=sys.version,git=command('git','rev-parse','HEAD'),
                    files={p.name:ad.digest(p.read_text(encoding='utf8')) for p in Path('.').glob('*.py')},
                    image=command('docker','image','inspect','--format','{{.Id}}',sc.sandbox.IMAGE),
                    docker=command('docker','version','--format','{{.Server.Version}}'),
                    tasks={n:TASKS[n][0] for n in names},methods=methods,budget=args.budget,
                    pairs=sc.OPEN,control_hash=ad.digest(str(sc.DOMAIN)))
        save(root/'config.json',meta)
        with ThreadPoolExecutor(4) as pool:
            rows = dict(pool.map(lambda n: task_run(root,n,methods,args.budget),names))
        save(root/'results.json',rows)
        print('Complete',root,flush=True)


if __name__=='__main__':
    main()
