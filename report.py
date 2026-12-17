"""Regenerate aggregate metrics from one paired experiment."""
import csv
import json
import sys
from pathlib import Path


def summarize(rows):
    n = len(rows)
    def pct(a,b):
        return round(100*a/b,2) if b else None
    def total(key):
        return sum(int(r[key]) for r in rows)
    def avg(key):
        return sum(float(r[key]) for r in rows)/n
    before = sum(r['raw']=='passed' for r in rows)
    after = sum(r['checked']=='passed' for r in rows)
    delivered = sum(r['checked']!='blocked' for r in rows)
    wins = sum(r['raw']!='passed' and r['checked']=='passed' for r in rows)
    losses = sum(r['raw']=='passed' and r['checked']!='passed' for r in rows)
    wrong = sum(r['raw'] not in ('passed','empty') for r in rows)
    return dict(tasks=n,raw_correct=before,checked_correct=after,
                raw_success_pct=pct(before,n),checked_success_pct=pct(after,n),
                delta_pp=pct(after-before,n),rescued=wins,lost=losses,
                raw_wrong=wrong,checked_wrong=delivered-after,
                blocked=n-delivered,delivered=delivered,coverage_pct=pct(delivered,n),
                raw_precision_pct=pct(before,before+wrong),checked_precision_pct=pct(after,delivered),
                tests=total('cases'),wrong_labels=total('wrong_labels'),
                wrong_label_pct=pct(total('wrong_labels'),total('cases')),
                fixes=total('fixes'),calls=total('calls'),
                mean_raw_sec=round(avg('raw_sec'),3),
                mean_checked_sec=round(avg('raw_sec')+avg('extra_sec'),3))


def report(root):
    with (root/'pairs.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f,delimiter=';'))
    config = json.loads((root/'config.json').read_text(encoding='utf8'))
    if len(rows)!=len(config['models'])*len(config['tasks']):
        raise ValueError('Incomplete series')
    result = {m['name']:summarize([r for r in rows if r['model']==m['name']])
              for m in config['models']}
    result['all'] = summarize(rows)
    with (root/'summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,['model',*result['all']],delimiter=';')
        writer.writeheader()
        for model,data in result.items():
            writer.writerow(dict(model=model,**data))
    (root/'summary.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    return result


if __name__=='__main__':
    print(report(Path(sys.argv[1])))
