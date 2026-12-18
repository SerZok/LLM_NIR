import hashlib

from oracle import PAIRS

ACTIONS = {
    'local':'Make a focused correction. Preserve working cases.',
    'diagnose':'Trace the failures and identify the root cause before rewriting.',
    'rethink':'Discard the failed approach. Derive a different algorithm.',
    'restart':'Start from scratch using the specification. Avoid all previous mistakes.',
    'rollback':'Work from the restored version below. Avoid losing working cases.',
}
HINT = {
    'source_error':'Fix compilation and match the exact signature.',
    'runtime_error':'Check invalid accesses, arithmetic and termination.',
    'undefined_behavior':'Remove undefined operations before computing the result.',
    'timeout':'Ensure progress and bounded running time.',
    'failed':'Trace actual versus expected values.',
    'invalid_response':'Supply complete valid source.',
}


def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def passed(v):
    r = v['open']
    if r['status'] not in ('passed','failed'):
        return set()
    return {f'Case{i:02}' for i in range(r.get('total',len(PAIRS)))}-set(r['failed_cases'])


def rank(v):
    s = v['open']['status']
    return (s not in ('source_error','invalid_response'),s in ('passed','failed'),len(passed(v)))


def regression(old,new):
    return rank(new)<rank(old) or bool(passed(old)-passed(new))


def annotate(history,v):
    code = v['code']
    v['sha'] = digest(code)
    # Only canonicalize physical CRLF line endings. Preserve raw strings and whitespace.
    v['normalized'] = digest(code.replace('\r\n','\n'))
    v['repeat'] = ''
    if code:
        for key in ('sha','normalized'):
            if any(x[key]==v[key] for x in history):
                v['repeat'] = 'exact' if key=='sha' else key
                break
    v['regression'] = bool(history and regression(history[v['base']],v))
    v['lost'] = sorted(passed(history[v['base']])-passed(v)) if history else []


def select(history,method):
    if method not in ('D','E','C_reg'):
        return len(history)-1
    best = 0
    for i,v in enumerate(history):
        if rank(v)>rank(history[best]) and not regression(history[best],v):
            best = i
    return best


def strategy(h,m):
    if m=='B':
        return 'standard','fixed'
    if m in ('C','C_reg','C_rep'):
        if m=='C_rep' and h[-1]['repeat']:
            return 'rethink','repeat'
        return 'refined','fixed'
    if m=='D' and h[-1]['repeat']:
        return ('restart' if h[-1]['strategy']=='rethink' else 'rethink'),'repeat'
    if m=='D' and h[-1]['regression']:
        return 'rollback','lost cases or lower rank'
    if len(h)>1 and rank(h[-1])<=rank(h[-2]):
        return ('restart' if len(h)>=3 else 'rethink'),'stalled'
    if h[-1]['open']['status']=='failed':
        return 'diagnose','wrong output'
    return 'local',h[-1]['open']['status']


def prompt(h,m,base,action):
    v = h[base]
    r = v['open']
    msg = '\n'.join(f'For ({a}, {b}) your code returns {x}, correct result is {y}.'
                    for a,b,y,x in r.get('examples',[])) or r.get('detail','')[:1600]
    old = v['code']
    if m!='D':
        text = (f'Broken solution:\n{old}\n{msg}\nTrace the failing inputs. Replace the algorithm. '
                'Never repeat the broken code. Use simple C++17 loops and arithmetic, no main, '
                'no markdown. Solve for every input.')
        if len(h)>1:
            text+=' Previous fix failed too. Use a different approach.'
        return text if action=='refined' else text+f' Attempt {len(h)}. '+ACTIONS[action]
    history = []
    for i,x in enumerate(h):
        result = x['open']
        history.append(f"{i} {x['strategy']} {result['status']} passed={result.get('passed','?')} "
                       f"{x['repeat']} lost={','.join(x['lost'][:3])}")
    return (f"Attempt {len(h)}, base {base}. Current C++:\n{old}\n"
            f"{r['status']}: {HINT[r['status']]} Passed {r.get('passed','?')}, "
            f"failed {r.get('failed','?')} of {r.get('total',len(PAIRS))}.\n{msg}\nHistory:\n"
            +'\n'.join(history)+'\n'+ACTIONS[action]+
            ' Never repeat a failed solution. Fix the cause for all inputs, no hardcoding. '
            'Return complete C++17, no main, no I/O, no markdown.')
