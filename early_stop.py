"""Online stopping rule and causal prefix replay of method D."""
import adaptive as ad


def reason(h):
    if len(h)<3:
        return None
    best = ad.select(h,'D')
    stale = h[best+1:]
    if len(stale)<2:
        return None
    used = {v['strategy'] for v in stale}
    if not used.intersection({'rethink','restart'}) or len(used)<2:
        return None
    if stale[-1]['repeat'] and not any(v['repeat'] for v in stale[:-1]):
        return None  # Try the alternative after the first repeat.
    if stale[-1]['repeat']:
        if stale[-1]['normalized']!=stale[-2]['normalized']:
            return 'return'
        return 'repeat'
    if {'rethink','restart'}<=used and ad.strategy(h,'D')[0] in used:
        return 'exhausted'
    if len(stale)>=3:
        return 'stalled'
    return None


def prefix(h,budget,early=False,stop='budget'):
    seen = []
    for v in h[:budget+1]:
        seen.append(v)
        if v['open']['status']=='passed':
            stop='passed'
            break
        if early and len(seen)<=budget and (why:=reason(seen)):
            stop=why
            break
    return dict(history=seen,selected=ad.select(seen,'D'),stop=stop)


if __name__=='__main__':
    import json
    from pathlib import Path
    from collections import Counter
    rows = json.loads(Path('results/budget-5/study.json').read_text(encoding='utf8'))['series'][0]['results']
    for early in (False,True):
        arms = [prefix(t['D']['history'],5,early) for t in rows.values()]
        print('E' if early else 'D',sum(len(r['history'])-1 for r in arms),
              Counter(r['stop'] for r in arms),sum(r['selected']!=t['D']['selected']
              for r,t in zip(arms,rows.values())),'changes of selected version')

