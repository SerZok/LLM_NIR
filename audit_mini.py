"""Read-only reconstruction of the archived mini study."""
import sys
from pathlib import Path

from study_report import read
from study_tasks import TASKS, HEAD
from oracle import PAIRS


def audit(root):
    cfg = read(root/'config.json')
    if cfg['tasks']!={k:v[0] for k,v in TASKS.items()} or cfg['head']!=HEAD:
        raise ValueError('Different task set')
    for m in 'ABC':
        solved = repeats = edits = 0
        for name,(_,ref) in TASKS.items():
            first = root/name/'0'
            if read(first.parent/'cases.json')!=[[a,b,ref(a,b)] for a,b in PAIRS]:
                raise ValueError(name)
            folder = root/'examples'/name if m=='C' else root/name
            paths = [first]
            if m!='A':
                paths.extend(p for p in (folder/'1',folder/'2') if p.exists())
            codes,scores = [],[]
            for p in paths:
                code = (p/'model.cpp').read_text(encoding='utf8')
                repeats += code in codes
                codes.append(code)
                result = read(p/'result.json')
                scores.append(result.get('passed'))
                if result['status']=='passed':
                    full = p/'full'
                    expected = (full/'expected.txt').read_text().split()
                    domain = range(-100,101)
                    if expected!=[str(ref(a,b)) for a in domain for b in domain]:
                        raise ValueError(p)
                    result = read(full/'result.json')
            edits += len(paths)-1
            solved += result['status']=='passed'
            if len(paths)>1:
                print(m,name,scores,result['status'])
        print(m,solved,'of',len(TASKS),'repeats',repeats,'of',edits)


if __name__=='__main__':
    audit(Path(sys.argv[1]))

