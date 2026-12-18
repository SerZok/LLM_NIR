"""Audit observed calls against the public inputs and validate the exported statistics."""
import csv
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import adaptive as ad
from oracle import Oracle
from study import HEAD, MODEL, TASKS
from study_report import read, metrics, paired, summarize


def require(condition,where):
    if not condition:
        raise ValueError(where)


def verify_call(folder,name,m,h):
    v = h[-1]
    require(read(folder/'attempt.json')==v,folder)
    require((folder/'model.cpp').read_bytes()==v['code'].encode(),folder)
    call, = read(folder/'calls.json')
    if v['code']:
        require(json.loads(call['answer'])['code']==v['code'],folder)
    task = TASKS[name][0]
    if m in ('A','B'):
        task+=' The harness supplies these headers already:\n'+HEAD+'Use std:: for standard library names.'
    llm = Oracle(MODEL,task,None)
    if m in ('A','B'):
        with patch.object(llm,'ask',return_value={'code':'placeholder'}) as ask:
            if m=='A':
                llm.code()
            else:
                llm.code(h[-2]['code'],h[-2]['open'].get('detail',''))
            expected = ask.call_args.args[1]
    else:
        expected = ad.prompt(h[:-1],m,v['base'],v['strategy'])
    require(call['prompt']==llm.task+'\n'+expected,folder)
    result = v['open']
    if result['status'] in ('passed','failed'):
        tests = ET.parse(folder/'google/report.xml').findall('./testsuite/testcase')
        failures = [t.get('name') for t in tests if t.find('failure') is not None]
        require(len(tests)==24 and failures==result['failed_cases'] and
                result['passed']==24-len(failures),folder)


def verify(out,roots):
    exported = read(out/'study.json')
    series = exported['series']
    require(len(roots)==len(series),out)
    summaries = []
    calls = set()
    for root,run in zip(roots,series):
        cfg = run['config']
        require(cfg==read(root/'config.json') and run['results']==read(root/'results.json'),root)
        extension = 'parent' in cfg
        original = root.parent.parent/cfg['parent'] if extension else root
        current = root.parent if extension else root
        for name,arms in run['results'].items():
            for method,row in arms.items():
                h = row['history']
                for i,v in enumerate(h):
                    method_id = method if i else 'A'
                    folder = current/name/f'{method_id}{i}'
                    if not folder.exists() and extension:
                        method_id = 'C' if method_id.startswith('C_') else method_id
                        folder = original/name/f'{method_id}{i}'
                    verify_call(folder,name,method_id,h[:i+1])
                    calls.add(folder)
                    reconstructed = v.copy()
                    ad.annotate(h[:i],reconstructed)
                    require(reconstructed==v,folder)
                selected = h[row['selected']]
                path = Path(name)/('control-'+selected['sha'])/'result.json'
                control = read(current/path if (current/path).exists() else original/path)
                require(control==row['control'],path)
                if control['status']=='passed':
                    require(control['total']==40401 and control['mismatches']==0,path)
        methods = cfg['methods']
        summaries.extend(dict(seed=cfg['options']['seed'],method=m,
                              **metrics(run['results'],m,cfg['budget'])) for m in methods)
    require(exported['metrics']==summaries and exported['statistics']==summarize(summaries,methods)
            and exported['paired']==paired(series,methods),out)
    with (out/'summary.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f,delimiter=';'))
    require(rows==[{k:str(v) if v is not None else '' for k,v in r.items()} for r in summaries],out)
    print(out,len(series),'series,',len(calls),'distinct requests checked')


if __name__=='__main__':
    verify(Path(sys.argv[1]),list(map(Path,sys.argv[2:])))

