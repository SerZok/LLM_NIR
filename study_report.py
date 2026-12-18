"""Offline export of complete paired studies."""
import argparse
import csv
import difflib
import json
import random
import statistics
from itertools import combinations, product
from html import escape
from pathlib import Path

from adaptive import regression, select


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def chosen(row):
    return row['history'][row['selected']]


def correct(row):
    return chosen(row)['open']['status']=='passed' and row['control']['status']=='passed'


def pct(n,d):
    return round(100*n/d,4) if d else None


def metrics(data,m,budget):
    rows = [t[m] for t in data.values()]
    n = len(rows)
    before = sum(correct(t['A']) for t in data.values())
    after = sum(map(correct,rows))
    wins = [t[m] for t in data.values() if not correct(t['A']) and correct(t[m])]
    initial = [r['history'][0] for r in rows]
    edits = [v for r in rows for v in r['history'][1:]]
    versions = initial+edits
    repeats = sum(bool(v['repeat']) for v in edits)
    statuses = [v['open']['status'] for v in versions]
    tokens = [v['tokens'] for v in versions]
    curve = {}
    for i in range(budget+1):
        prefixes = [r['history'][:i+1] for r in rows]
        curve[f'open_{i}'] = sum(h[select(h,m)]['open']['status']=='passed' for h in prefixes)
    return dict(tasks=n,correct=after,pct=pct(after,n),fixed=len(wins),
                fixed_pct=pct(len(wins),n-before),gain_pp=pct(after-before,n),
                compile= statuses.count('source_error'),
                runtime=sum(s in ('runtime_error','undefined_behavior','timeout') for s in statuses),
                timeout=statuses.count('timeout'),ub=statuses.count('undefined_behavior'),
                invalid=statuses.count('invalid_response'),logic=statuses.count('failed'),
                repeats=repeats,exact=sum(v['repeat']=='exact' for v in edits),
                repeat_pct=pct(repeats,len(edits)),regressions=sum(v['regression'] for v in edits),
                final_regressions=sum(regression(r['history'][0],chosen(r)) for r in rows),
                calls=len(versions),edits=len(edits),
                attempts_per_win=statistics.mean(len(r['history'])-1 for r in wins) if wins else None,
                generation_s=round(sum(v['seconds'] for v in initial),3),
                correction_s=round(sum(v['seconds'] for v in edits),3),
                rejected=curve[f'open_{budget}']-after,
                tokens=sum(tokens) if None not in tokens else None,**curve)


def write_csv(path,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,list(rows[0]),delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows,methods):
    out = []
    for m in methods:
        for key in list(rows[0])[2:]:
            nums = [r[key] for r in rows if r['method']==m and r[key] is not None]
            if nums:
                out.append(dict(method=m,metric=key,n=len(nums),mean=statistics.mean(nums),
                                sd=statistics.stdev(nums) if len(nums)>1 else None,
                                min=min(nums),max=max(nums)))
    return out


def paired(series,methods):
    """Keep all repetitions of a task together, including in the bootstrap."""
    rng = random.Random(901)
    tasks = list(series[0]['results'])
    rows = []
    for left,right in combinations(methods,2):
        differences = [sum(int(correct(run['results'][t][right]))-
                           int(correct(run['results'][t][left])) for run in series)
                       for t in tasks]
        scale = 100/(len(series)*len(tasks))
        observed = sum(differences)
        nonzero = [x for x in differences if x]
        p = None
        if 0<len(nonzero)<=16:
            extreme = sum(abs(sum(sign*x for sign,x in zip(signs,nonzero)))>=abs(observed)
                          for signs in product([-1,1],repeat=len(nonzero)))
            p = extreme/2**len(nonzero)
        samples = sorted(sum(rng.choices(differences,k=len(tasks))) for _ in range(10000))
        rows.append(dict(left=left,right=right,delta_pp=scale*observed,
                         tasks_positive=sum(x>0 for x in differences),
                         tasks_negative=sum(x<0 for x in differences),
                         lower_pp=scale*samples[249],upper_pp=scale*samples[9749],
                         sign_flip_p=p))
    return rows


def pre(data):
    return '<pre>'+escape(data if isinstance(data,str) else json.dumps(
        data,ensure_ascii=False,indent=2))+'</pre>'


def html(config,data,rows):
    parts = ['''<!doctype html><html lang="ru"><meta charset="utf-8">
<title>LLM_NIR · Парное сравнение</title>
<style>body{font:16px system-ui;margin:4% auto;max-width:1120px;padding:1em;color:#142942}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:1em}
article,details{min-width:0;background:#f2f6fa;padding:.7em;margin:.4em 0}
summary{cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:13px}
td,th{padding:.3em;text-align:right}meter{width:55%}h2{border-top:2px solid #198878}
</style><h1>Проверка решений C++17</h1>
<p>A — исходный код · B — стандартная диагностика · C — уточнённая · D — адаптивная</p>''']
    parts.append('<details><summary>Окружение и параметры</summary>'+pre(config)+'</details>')
    parts.append('<table><tr><th>Метрика</th>'+''.join('<th>'+r['method']+'</th>' for r in rows))
    for k in list(rows[0])[2:]:
        parts.append('<tr><td>'+k+'</td>'+''.join(f"<td>{r[k] if r[k]!=None else '—'}</td>" for r in rows))
    parts.append('</table><section>')
    charts = dict(pct='Корректность, %',repeats='Повторы',regressions='Регрессии',
                  calls='Запросы',correction_s='Корректировка, с',tokens='Токены')
    for key,label in charts.items():
        maximum = 100 if key=='pct' else max(1,*[r[key] or 0 for r in rows])
        parts.append('<article><b>'+label+'</b>')
        for r in rows:
            x = r[key]
            parts.append(f"<p>{r['method']} <meter max='{maximum}' value='{x or 0}'></meter> {x}</p>")
        parts.append('</article>')
    parts.append('</section><h2>Открытые тесты по итерациям</h2>')
    for r in rows:
        parts.append('<p>'+r['method']+' · '+' → '.join(str(r[k]) for k in r if k.startswith('open_'))+'</p>')
    for name,arms in data.items():
        parts.append(f'<h2 id="{name}">{name}</h2><p>'+escape(config['tasks'][name])+'</p><section>')
        for m,r in arms.items():
            parts.append(f"<article><h3>{m} · {'успех' if correct(r) else 'не принято'}</h3>")
            for i,v in enumerate(r['history']):
                test = v['open']
                parts.append(f"<h4>№{i} {'✓ выбор' if i==r['selected'] else ''} · <b>{test['status']}</b></h4>")
                parts.append(f"{v['strategy']} · {v['reason']} · {test.get('passed','—')}/24 "+v['repeat']+
                             (' · регрессия' if v['regression'] else '')+pre(v['code']))
                if i:
                    base = r['history'][v['base']]['code']
                    diff = difflib.unified_diff(base.splitlines(),v['code'].splitlines(),lineterm='')
                    parts.append('<details><summary>Изменения от №'+str(v['base'])+'</summary>'+
                                 pre('\n'.join(diff))+'</details>')
                parts.append('<details><summary>GoogleTest и журнал</summary>'+
                             pre({k:x for k,x in v.items() if k!='code'})+'</details>')
            parts.append('<b>Контроль · '+r['stop']+'</b>'+pre(r['control'])+'</article>')
        parts.append('</section>')
    return ''.join(parts)+'</html>'


def export(roots,out):
    if 'protocol' in read(roots[0]/'config.json'):
        from extended_report import export_extended
        return export_extended(roots,out)
    out.mkdir(parents=True,exist_ok=True)
    results,attempts,series = [],[],[]
    signature = None
    for root in roots:
        cfg,data = read(root/'config.json'),read(root/'results.json')
        methods,budget = cfg['methods'],cfg['budget']
        seed = cfg['options']['seed']
        key = (cfg['model']['digest'],cfg['tasks'],cfg['pairs'],cfg['control_hash'],methods,budget,
               {k:v for k,v in cfg['options'].items() if k!='seed'},cfg['image'])
        if signature is not None and signature!=key:
            raise ValueError('Different protocols')
        signature = key
        if set(data)!=set(cfg['tasks']) or any(r['seed']==seed for r in results):
            raise ValueError('Incomplete series or duplicate seed')
        for name,arms in data.items():
            if set(arms)!=set(methods):
                raise ValueError(name)
            for m,row in arms.items():
                h = row['history']
                if h[0]!=arms['A']['history'][0] or len(h)>budget+1 or row['selected']!=select(h,m):
                    raise ValueError((name,m))
                for i,v in enumerate(h):
                    attempts.append(dict(seed=seed,task=name,method=m,iteration=i,sha=v['sha'],
                        strategy=v['strategy'],status=v['open']['status'],passed=v['open'].get('passed'),
                        repeat=v['repeat'],regression=v['regression'],seconds=v['seconds'],tokens=v['tokens'],
                        selected=i==row['selected'],control=row['control']['status'] if i==row['selected'] else ''))
        rows = [dict(seed=seed,method=m,**metrics(data,m,budget)) for m in methods]
        results.extend(rows)
        series.append(dict(config=cfg,results=data))
        (out/f'comparison-{seed}.html').write_text(html(cfg,data,rows),encoding='utf8')
    stats = summarize(results,methods)
    index = ['<!doctype html><html lang="ru"><meta charset="utf-8"><title>LLM_NIR</title>',
             '<style>body{font:16px system-ui;max-width:980px;margin:3em auto;color:#142942}'
             'td,th{padding:.4em;text-align:right}tr:nth-child(even){background:#eff5fa}</style>',
             '<h1>Парные серии LLM_NIR</h1>',
             '<p>По ссылкам доступны графики, код, сравнение версий и независимая проверка.</p>']
    for run in series:
        seed = run['config']['options']['seed']
        index.append(f'<a href="comparison-{seed}.html">Seed {seed}</a> &nbsp; ')
    index.append('<h2>Сводка по запускам</h2><table><tr><th>Метод</th><th>Показатель</th>'
                 '<th>N</th><th>Среднее</th><th>Ст. откл.</th><th>Мин.</th><th>Макс.</th>')
    for r in stats:
        index.append('<tr>'+''.join('<td>'+('—' if x is None else str(round(x,4))
                     if isinstance(x,float) else str(x))+'</td>' for x in r.values()))
    (out/'index.html').write_text(''.join(index)+'</table></html>',encoding='utf8')
    contrasts = paired(series,methods)
    for name,rows in [('summary',results),('statistics',stats),('attempts',attempts),
                      ('paired',contrasts)]:
        write_csv(out/(name+'.csv'),rows)
    (out/'study.json').write_text(json.dumps(dict(metrics=results,statistics=stats,paired=contrasts,series=series),
                                            ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('roots',nargs='+',type=Path)
    args = parser.parse_args()
    export(args.roots,args.out)

