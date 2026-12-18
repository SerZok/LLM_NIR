"""Audit extended raw evidence locally or straight from a ZIP, without model access."""
import argparse
import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile,Path as ZipPath

import adaptive as ad
from extended_report import METHODS, GROUPS, sample, validate, extended_metrics, read
from extended_study import fingerprint, MODEL
from extended_tasks import TASKS, META
from study import HEAD
from oracle import Oracle


def require(condition,path):
    if not condition:
        raise ValueError(str(path))


def expected_prompt(name,h,m,v):
    task = TASKS[name][0]
    if m in 'AB':
        task += ' The harness supplies these headers already:\n'+HEAD+'Use std:: for standard library names.'
    llm = Oracle(MODEL,task,None)
    if m in 'AB':
        with patch.object(llm,'ask',return_value={'code':'placeholder'}) as ask:
            if m=='A':
                llm.code()
            else:
                llm.code(h[-1]['code'],h[-1]['open'].get('detail',''))
            text = ask.call_args.args[1]
    else:
        text = ad.prompt(h,m,v['base'],v['strategy'])
    return llm.task+'\n'+text


def check_run(root,run):
    cfg,data = run['config'],run['results']
    validate(data,cfg)
    require(read(root/'config.json')==cfg,root)
    require(read(root/'results.json')==data,root)
    require(read(root/'wall.json')==run['wall'],root)
    checked = set()
    for name,t in data.items():
        folder = root/name
        observed = {}
        for arm in t.values():
            for i,v in enumerate(arm['history']):
                label = v['label']
                p = folder/label
                if label in observed:
                    require(v==observed[label],p)
                    continue
                m = label[0]
                h = arm['history'][:i]
                require(label==m+str(i) and v==read(p/'attempt.json'),p)
                require(v['code'].encode()==(p/'model.cpp').read_bytes(),p)
                call, = read(p/'calls.json')
                require(call['prompt']==expected_prompt(name,h,m,v),p)
                require(call['seconds']==v['seconds'] and call.get('completion_tokens')==v['tokens'],p)
                if v['code']:
                    require(json.loads(call['answer'])['code']==v['code'],p)
                result = v['open']
                if 'cached_from' in v:
                    original = observed[v['cached_from']]
                    require(original['code']==v['code'] and original['open']==result,p)
                elif 'passed' in result:
                    tests = ET.fromstring((p/'google'/'report.xml').read_bytes()).findall('./testsuite/testcase')
                    failed = [x.get('name') for x in tests if x.find('failure') is not None]
                    require(len(tests)==100 and failed==result['failed_cases'],p)
                    for a,b,y,x in result['examples']:
                        require((a,b) in META[name]['pairs'] and y==TASKS[name][1](a,b) and x!=y,p)
                observed[label] = v
                checked.add((name,label))
            key = arm['history'][arm['selected']]['sha']
            require(arm['control']==read(folder/('control-'+key)/'result.json'),folder)
    return len(checked)


def verify(report,raw):
    pkg = read(report/'study.json')
    protocol = fingerprint(Path('results/extended'))
    counts = []
    summaries = []
    for run in pkg['series']:
        cfg = run['config']
        seed = cfg['options']['seed']
        require(cfg['protocol']==protocol,seed)
        counts.append(check_run(raw/str(seed),run))
        for group in GROUPS:
            data = sample(run['results'],group)
            if data:
                for m in METHODS:
                    row = extended_metrics(data,m)
                    require(sum(row[k] for k in ('fixed','improved','same','worse'))==len(data),m)
                    summaries.append(dict(seed=seed,method=m,group=group,**row))
    require(pkg['metrics']==summaries,report)
    for name in ['groups','summary']:
        with (report/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
            csvrows = list(csv.DictReader(f,delimiter=';'))
        expected = [{k:str(v) if v is not None else '' for k,v in r.items()}
                    for r in summaries if name=='groups' or r['group']=='Все']
        require(csvrows==expected,name)
    for path in (report/'svg').glob('*.svg'):
        ET.parse(path)
    print('Verified',counts,'requests per seed,',len(summaries),'metric rows')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('report',type=Path)
    parser.add_argument('raw',type=Path)
    args = parser.parse_args()
    if args.raw.is_file():
        with ZipFile(args.raw) as archive:
            verify(args.report,ZipPath(archive))
    else:
        verify(args.report,args.raw)

