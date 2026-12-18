"""Run one pre-registered 100-task study, preserving raw evidence."""
import argparse
import json
import platform
import struct
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import adaptive as ad
import oracle
import sandbox
import study_check as sc
from early_stop import prefix
from extended_tasks import TASKS, META
from freeze_extended import sha
from study import generate, command, save, repair, MODEL

PROTOCOL = ['extended_tasks.py','study_tasks.py','compare.py','oracle.py','study.py',
            'study_check.py','adaptive.py','early_stop.py','extended_study.py','sandbox.py',
            'freeze_extended.py','docs/METRICS.md','docs/EARLY_STOP_ALGORITHM.md',
            'docs/EXTENDED_EXPERIMENT_METHOD.md','docs/TASK_DATASET.md']


def fingerprint(dataset):
    return dict(files={p:sha(Path(p).read_text(encoding='utf8').encode()) for p in PROTOCOL},
                dataset=sha((dataset/'dataset.json').read_bytes()))


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def assess(folder,code,name,control=None):
    if not code:
        return dict(status='invalid_response',detail='Invalid response',total=100 if control is None else 40401)
    start = time.monotonic()
    pairs = META[name]['pairs'] if control is None else sc.DOMAIN
    info = dict(total=len(pairs),flags=sc.flags(code))
    values = sc.worker(folder/'worker',code,pairs,info)
    if isinstance(values,dict):
        result = values
    elif control is not None:
        errors = [(p,x,y) for p,x,y in zip(pairs,values,control) if x!=y]
        public = set(META[name]['pairs'])
        result = dict(status='failed' if errors else 'passed',mismatches=len(errors),
                      hidden_failed=sum(p not in public for p,x,y in errors),
                      examples=errors[:3])
    else:
        cases = [(a,b,TASKS[name][1](a,b)) for a,b in pairs]
        bad = [i for i,(_,_,y) in enumerate(cases) if y!=values[i]]
        trusted = folder/'google'
        trusted.mkdir()
        lookup = 'int solve(int a,int b){\n'+''.join(
            f'if(a=={a} && b=={b}) return {x};\n' for (a,b),x in zip(pairs,values))
        (trusted/'source.cpp').write_text(lookup+'return 0;}\n')
        result = sandbox.check(trusted,cases)
        if result.get('failed_cases')!=[f'Case{i:02}' for i in bad]:
            raise RuntimeError((folder,result))
        result['examples'] = [[*cases[i],values[i]] for i in bad[:3]]
        info['google_s'] = result['seconds']
    result.update(info,seconds=round(time.monotonic()-start,4))
    return result


def run_task(root,name,dataset,manifest):
    folder = root/name
    folder.mkdir(exist_ok=True)
    cache = {}

    def step(h,m):
        label = f'{m}{len(h)}'
        path = folder/label
        if (path/'attempt.json').exists():
            v = read(path/'attempt.json')
        else:
            if path.exists():
                raise RuntimeError(f'Incomplete attempt at {path}, preserve and inspect')
            v = generate(path,TASKS[name][0],h,m)
            v['label'] = label
            key = ad.digest(v['code'])
            if key in cache:
                v['cached_from'],v['open'] = cache[key]
            else:
                v['open'] = assess(path,v['code'],name)
            ad.annotate(h,v)
            save(path/'attempt.json',v)
        cache.setdefault(v['sha'],(label,v['open']))
        return v

    a = step([],'A')
    arms = {'A':dict(history=[a],selected=0,stop='baseline')}
    for method in 'BCD':
        budget = 5 if method=='D' else 2
        arms[method] = repair(a,method,budget,lambda h:step(h,method))
    d = arms['D']
    arms['D5'] = d
    arms['D'] = prefix(d['history'],2)
    arms['E5'] = prefix(d['history'],5,True,d['stop'])
    save(folder/'selection.json',arms)
    raw = (dataset/(name+'.bin')).read_bytes()
    if sha(raw)!=manifest['tasks'][name]['control_sha256']:
        raise ValueError(name)
    control = struct.unpack('<40401i',raw)
    for row in arms.values():
        v = row['history'][row['selected']]
        path = folder/('control-'+v['sha'])
        if not (path/'result.json').exists():
            path.mkdir()
            save(path/'result.json',assess(path,v['code'],name,control))
        row['control'] = read(path/'result.json')
    save(folder/'results.json',arms)
    print(name,' '.join(f"{m}:{r['history'][r['selected']]['open'].get('passed','-')}/{len(r['history'])-1}"
                       for m,r in arms.items()),flush=True)
    return name,arms


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset',type=Path,default=Path('runs/verified100'))
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--seeds',type=int,nargs='+',default=[42])
    parser.add_argument('--smoke',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    manifest = read(args.dataset/'dataset.json')
    frozen = fingerprint(args.dataset)
    if frozen!=read(Path('results/extended/protocol.json')) or manifest['order_sha256']!=sha(str(sc.DOMAIN).encode()):
        raise ValueError('Protocol mismatch')
    names = ['sum','mod','rotate','partitions'] if args.smoke else list(TASKS)
    for seed in args.seeds:
        start = time.monotonic()
        root = args.out/str(seed)
        root.mkdir(parents=True,exist_ok=args.resume)
        oracle.OPTIONS['seed'] = seed
        meta = dict(date=datetime.now().astimezone().isoformat(),command=sys.argv,
                    model=next(x for x in oracle.api('tags')['models'] if x['name']==MODEL),
                    options=oracle.OPTIONS,ollama=oracle.api('version'),os=platform.platform(),
                    python=sys.version,git=command('git','rev-parse','HEAD'),
                    image=command('docker','image','inspect','--format','{{.Id}}',sandbox.IMAGE),
                    docker=command('docker','version','--format','{{.Server.Version}}'),
                    tasks=names,protocol=frozen)
        if (root/'config.json').exists():
            old = read(root/'config.json')
            for key in ('model','options','image','protocol','tasks'):
                if old[key]!=meta[key]:
                    raise ValueError(key)
            if (root/'results.json').exists():
                continue
        else:
            save(root/'config.json',meta)
        print(root,meta['date'],flush=True)
        with ThreadPoolExecutor(5) as pool:
            rows = dict(pool.map(lambda n:run_task(root,n,args.dataset,manifest),names))
        save(root/'results.json',rows)
        elapsed = time.monotonic()-start
        save(root/'wall.json',dict(seconds=elapsed,resumed=args.resume))
        print('Complete',seed,elapsed,flush=True)


if __name__=='__main__':
    main()

