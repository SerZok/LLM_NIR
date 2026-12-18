"""Cross-check every reference and publish a reproducible manifest before inference."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from extended_tasks import META, TASKS, CHECK
from study_check import DOMAIN
from verify_references import alternative


def sha(data):
    return hashlib.sha256(data).hexdigest()


def freeze(out):
    out.mkdir(parents=True,exist_ok=True)
    data = {}
    original = [alternative(a,b) for a,b in DOMAIN]
    for name,(text,ref) in TASKS.items():
        pairs = META[name]['pairs']
        if len(pairs)!=len(set(pairs)) or len(pairs)!=100:
            raise ValueError(name)
        values = []
        for i,(a,b) in enumerate(DOMAIN):
            v = ref(a,b)
            check = CHECK[name](a,b) if name in CHECK else original[i][name]
            if type(v)!=int or not -2**31<=v<2**31 or v!=check:
                raise ValueError((name,a,b,v,check))
            values.append(v)
        cases = [[a,b,ref(a,b)] for a,b in pairs]
        mutants = [lambda a,b:ref(b,a),lambda a,b:ref(abs(a),abs(b)),
                   lambda a,b:ref(a-1 if a==100 else a+1,b),lambda a,b:0]
        mutation = []
        for fn in mutants:
            if any(fn(a,b)!=y for a,b,y in cases):
                mutation.append('killed')
            elif any(fn(a,b)!=y for (a,b),y in zip(DOMAIN,values)):
                mutation.append('survived')
            else:
                mutation.append('equivalent')
        raw = struct.pack('<40401i',*values)
        (out/(name+'.bin')).write_bytes(raw)
        data[name] = dict(META[name],id=name,reference='extended_tasks.TASKS.'+name,
                          cases=cases,minimum=min(values),maximum=max(values),mutation=mutation,
                          control_sha256=sha(raw),open_sha256=sha(json.dumps(cases).encode()))
    doc = dict(contract='C++17 int solve(int a,int b), -100<=a,b<=100; signed int32',
               tasks=data,order_sha256=sha(str(DOMAIN).encode()))
    raw = json.dumps(doc,ensure_ascii=False,indent=2).encode()
    (out/'dataset.json').write_bytes(raw)
    print(sha(raw),len(data)*len(DOMAIN),'checked',flush=True)


if __name__=='__main__':
    freeze(Path(sys.argv[1]))

