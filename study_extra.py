"""Extend a frozen paired run using only its public trajectories."""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import adaptive as ad
import oracle
import study_check as sc
from study import TASKS, attempt, repair, save
from study_report import read, export

EXTRA = ['C_rep','C_reg','C_strategy']


def extend(source,out,name):
    folder = out/name
    folder.mkdir()
    original = read(source/name/'selection.json')
    initial = original['A']['history'][0]
    histories = {}
    for m in list('ABCD')+EXTRA:
        def step(h):
            # Reuse an observed response only for an identical prompt prefix.
            old = original.get(m,original['C'])['history']
            i = len(h)
            if i<len(old) and h==old[:i] and ad.select(h,m)==old[i]['base'] and (
                    m in original or ad.strategy(h,m)[0]=='refined'):
                return old[i]
            return attempt(folder/f'{m}{i}',name,h,m)
        budget = 0 if m=='A' else 2 if m in EXTRA else 5
        row = repair(initial,m,budget,step)
        if row['stop']=='time':
            raise RuntimeError('Incomplete extension')
        histories[m] = row['history']
    by_budget = {}
    for b in (1,2,3,5):
        rows = {}
        for m,h in histories.items():
            if b!=2 and m in EXTRA:
                continue
            prefix = h[:b+1]
            rows[m] = dict(history=prefix,selected=ad.select(prefix,m),
                           stop='passed' if prefix[-1]['open']['status']=='passed' else 'budget')
        by_budget[b] = rows
    save(folder/'selection.json',by_budget)
    verified = {}
    for rows in by_budget.values():
        for row in rows.values():
            v = row['history'][row['selected']]
            key = v['sha']
            if key not in verified:
                prior = source/name/('control-'+key)/'result.json'
                if prior.exists():
                    verified[key] = read(prior)
                else:
                    path = folder/('control-'+key)
                    path.mkdir()
                    verified[key] = sc.check(path,v['code'],TASKS[name][1],True) if v['code'] else dict(status='invalid_response')
                    save(path/'result.json',verified[key])
            row['control'] = verified[key]
    save(folder/'results.json',by_budget)
    return name,by_budget


def main(source,out):
    config = read(source/'config.json')
    if config['budget']!=2 or config['methods']!=list('ABCD') or list(config['tasks'])!=list(TASKS):
        raise ValueError('Expected full two-edit study')
    if config['model']['digest']!=next(x['digest'] for x in oracle.api('tags')['models']
                                       if x['name']==config['model']['name']):
        raise ValueError('Model changed')
    oracle.OPTIONS.update(config['options'])
    out.mkdir(parents=True)
    config.update(extension=datetime.now().astimezone().isoformat(),parent=source.name,
                  extension_command=sys.argv)
    with ThreadPoolExecutor(4) as pool:
        data = dict(pool.map(lambda n: extend(source,out,n),TASKS))
    for b in (1,2,3,5):
        path = out/str(b)
        path.mkdir()
        rows = {n:x[b] for n,x in data.items()}
        save(path/'config.json',dict(config,budget=b,methods=list(rows['sum'])))
        save(path/'results.json',rows)
        export([path],path/'report')


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))

