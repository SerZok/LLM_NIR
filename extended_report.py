"""Paired accounting, validation and standalone figures for the 100-task study."""
import json
import random
import statistics as stats
from collections import Counter
from pathlib import Path

import adaptive as ad
from early_stop import prefix
from study_report import read,chosen,correct,metrics,pct,write_csv,summarize
from extended_tasks import META,LEVELS,CATEGORIES

METHODS = {'A':0,'B':2,'C':2,'D':2,'D5':5,'E5':5}
GROUPS = ['Все','Пилот','Новые',*CATEGORIES,*LEVELS]


def method(m):
    return 'D' if m in ('D5','E5') else m


def score(v):
    r = v['open']
    if r['status'] in ('passed','failed'):
        return r['passed']
    if r['status'] not in ad.HINT:
        raise ValueError(r)
    return 0


def effect(a,r):
    if not correct(a) and correct(r):
        return 'fixed'
    delta = score(chosen(r))-score(chosen(a))
    return 'improved' if delta>0 else 'worse' if delta<0 or (correct(a) and not correct(r)) else 'same'


def ratio(value,den):
    return value/den if den and value is not None else None


def total(values):
    return sum(values) if values and None not in values else None


def observed(records,key):
    vals = [r[key] for r in records if r.get(key) is not None]
    return (sum(vals) if vals else None,len(vals))


def extended_metrics(data,m):
    budget = METHODS[m]
    # The pilot aggregator needs the canonical strategy ID to replay prefixes.
    rows = list(data.values())
    base = metrics({k:{'A':x['A'],method(m):x[m]} for k,x in data.items()},method(m),budget)
    arms = [r[m] for r in rows]
    outcomes = Counter(effect(r['A'],r[m]) for r in rows)
    checks = [r['control'] for r in arms]
    completed = [c for c in checks if c.get('hidden_failed') is not None]
    hidden_hits = sum(40301-c['hidden_failed'] for c in completed)
    history = [v for r in arms for v in r['history']]
    edits = [v for r in arms for v in r['history'][1:]]
    open_hits = sum(score(chosen(r)) for r in arms)
    gain = sum(score(chosen(r[m]))-score(chosen(r['A'])) for r in rows)
    base.update(open_hits=open_hits,open_total=100*len(rows),partial_pct=open_hits/len(rows),
                gain_partial_pp=gain/len(rows),measured=len(completed),
                hidden_hits=hidden_hits if completed else None,hidden_total=40301*len(completed),
                hidden_pct=pct(hidden_hits,40301*len(completed)),improved=outcomes['improved'],
                same=outcomes['same'],worse=outcomes['worse'],
                rejected_regressions=sum(v['regression'] for v in edits) if method(m)=='D' else 0,
                repair_tokens=total([v['tokens'] for v in edits]) if edits else 0,
                stopped=sum(r['stop'] in ('repeat','return','exhausted','stalled') for r in arms))
    for k in ('calls','tokens','edits','repair_tokens'):
        base[k+'_per_fix'] = ratio(base[k],base['fixed'])
    for group,records in [('',[v['open'] for v in history]),('control_',checks)]:
        for key in ('compile_s','execute_s','google_s','seconds'):
            if group and key=='google_s':
                continue
            base[group+key],base[group+key+'_n'] = observed(records,key)
    for i in range(6):
        paths = [r['history'][:i+1] for r in arms]
        selected = [h[ad.select(h,method(m))] for h in paths]
        base[f'partial_{i}'] = stats.mean(map(score,selected)) if i<=budget else None
        base[f'calls_{i}'] = sum(map(len,paths)) if i<=budget else None
        base.setdefault(f'open_{i}',None)
    return base


def validate(data,cfg):
    if list(data)!=cfg['tasks'] or not set(data)<=set(META):
        raise ValueError('Incomplete series')
    for name,t in data.items():
        if set(t)!=set(METHODS):
            raise ValueError(name)
        for m,row in t.items():
            h = row['history']
            if h[0]!=t['A']['history'][0] or len(h)>METHODS[m]+1 or row['selected']!=ad.select(h,method(m)):
                raise ValueError((name,m,'pair or budget'))
            for i,v in enumerate(h):
                r = v['open']
                if r['total']!=100 or ('passed' in r and
                    (len(ad.passed(v))!=r['passed'] or r['failed']+r['passed']!=100)):
                    raise ValueError((name,m,'test count'))
                copy = v.copy()
                ad.annotate(h[:i],copy)
                if copy!=v or i and v['base']!=ad.select(h[:i],method(m)):
                    raise ValueError((name,m,'history'))
            c = row['control']
            if c['total']!=40401 or ('mismatches' in c and not
                    0<=c['hidden_failed']<=c['mismatches']<=c['hidden_failed']+100):
                raise ValueError((name,m,'control'))
        for m,k in [('D',2),('E5',5)]:
            p = prefix(t['D5']['history'],k,m=='E5',t['D5']['stop'] if m=='E5' else 'budget')
            if any(t[m][key]!=p[key] for key in p):
                raise ValueError((name,m,'prefix'))


def sample(data,group):
    return {n:r for n,r in data.items() if group=='Все' or group in
            (META[n]['level'],META[n]['category'],META[n]['cohort'])}


def contrasts(series):
    rng = random.Random(901)
    result = []
    for group in GROUPS[:3]:
        names = list(sample(series[0]['results'],group))
        if not names:
            continue
        for l,r in [('C','D'),('D5','E5'),('A','D')]:
            pairs = [[(s['results'][n][l],s['results'][n][r]) for s in series] for n in names]
            losses = sum(any(correct(a) and not correct(b) for a,b in group_pairs) for group_pairs in pairs)
            for key,fn in [('pct',lambda a:100*correct(a)),('partial_pct',lambda a:score(chosen(a))),
                           ('calls',lambda a:len(a['history']))]:
                delta = [stats.mean(fn(b)-fn(a) for a,b in row) for row in pairs]
                dist = sorted(sum(rng.choices(delta,k=len(names)))/len(names) for _ in range(10000))
                result.append(dict(group=group,left=l,right=r,metric=key,n=len(names),
                                   delta=stats.mean(delta),low=dist[249],high=dist[9749],
                                   tasks_with_loss=losses if key=='pct' else None,
                                   upper_loss_pct=100*(1-.05**(1/len(names))) if key=='pct' and not losses else None))
    return result


def stop_summary(series):
    """Partition actual savings by the first condition that terminated E."""
    for run in series:
        seed = run['config']['options']['seed']
        for group in GROUPS[:3]:
            tasks = sample(run['results'],group)
            for why in sorted({t['E5']['stop'] for t in tasks.values()}):
                matched = [t for t in tasks.values() if t['E5']['stop']==why]
                saved = [v for t in matched for v in t['D5']['history'][len(t['E5']['history']):]]
                yield dict(seed=seed,group=group,reason=why,tasks=len(matched),
                           saved_calls=len(saved),saved_tokens=total([v['tokens'] for v in saved]) if saved else 0,
                           saved_seconds=round(sum(v['seconds'] for v in saved),3),
                           lost_full=sum(correct(t['D5']) and not correct(t['E5']) for t in matched),
                           lost_partial=sum(score(chosen(t['D5']))-score(chosen(t['E5'])) for t in matched))


def export_extended(roots,out):
    from extended_html import render
    out.mkdir(exist_ok=True,parents=True)
    series,rows,attempts,by_task = [],[],[],[]
    signature = None
    seen = set()
    for root in roots:
        cfg,data = read(root/'config.json'),read(root/'results.json')
        seed = cfg['options']['seed']
        key = (cfg['protocol'],cfg['model']['digest'],cfg['image'],cfg['tasks'],
               {k:v for k,v in cfg['options'].items() if k!='seed'})
        if seed in seen or signature is not None and key!=signature:
            raise ValueError('Mixed protocol or duplicate seed')
        seen.add(seed)
        signature = key
        validate(data,cfg)
        series.append(dict(config=cfg,results=data,wall=read(root/'wall.json')))
        for group in GROUPS:
            subset = sample(data,group)
            if subset:
                for m in METHODS:
                    rows.append(dict(seed=seed,method=m,group=group,**extended_metrics(subset,m)))
        for name,t in data.items():
            for m,row in t.items():
                meta = META[name]
                common = dict(seed=seed,task=name,method=m,category=meta['category'],
                              level=meta['level'],cohort=meta['cohort'])
                c = row['control']
                by_task.append(dict(common,selected=row['selected'],stop=row['stop'],correct=correct(row),
                                    effect=effect(t['A'],row),score=score(chosen(row)),
                                    control=c['status'],hidden_failed=c.get('hidden_failed')))
                for i,v in enumerate(row['history']):
                    o = v['open']
                    attempts.append(dict(common,iteration=i,label=v['label'],strategy=v['strategy'],
                        reason=v['reason'],base=v['base'],selected=i==row['selected'],
                        status=o['status'],passed=o.get('passed'),repeat=v['repeat'],sha=v['sha'],
                        regression=v['regression'],rejected=v['regression'] and method(m)=='D',
                        tokens=v['tokens'],llm_s=v['seconds'],compile_s=o.get('compile_s'),
                        execute_s=o.get('execute_s'),google_s=o.get('google_s'),cached=v.get('cached_from')))
    summary = [r for r in rows if r['group']=='Все']
    statistics = summarize([{k:v for k,v in r.items() if k!='group'} for r in summary],METHODS)
    paired = contrasts(series)
    stops = list(stop_summary(series))
    for key,items in [('summary',summary),('groups',rows),('statistics',statistics),
                      ('paired',paired),('attempts',attempts),('tasks',by_task),('stops',stops)]:
        write_csv(out/(key+'.csv'),items)
    package = dict(series=series,metrics=rows,paired=paired,statistics=statistics,stops=stops)
    (out/'study.json').write_text(json.dumps(package,ensure_ascii=False),encoding='utf8')
    render(out,package)

