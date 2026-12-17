"""Run saved C++ answers and all fixes on the same reference GoogleTest cases."""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

import sandbox
from artifacts import record
from audit_changes import ROOT, REVIEW, TASKS, versions, read
from oracle import PAIRS
from tester import save


def main():
    models = [m['name'] for m in json.loads(read(ROOT/'config.json'))['models']]
    reviewer = json.loads(read(REVIEW/'config.json'))['reviewer']['name']
    root = Path('runs')/datetime.now().strftime('gtest-%Y%m%d-%H%M%S-%f')
    root.mkdir()
    print(root,flush=True)
    save(root/'config.json',dict(image=sandbox.IMAGE,source=str(REVIEW),models=models,
             reviewer=reviewer,inputs=PAIRS,expectations='reference',tasks={k:t for k,(t,_) in TASKS.items()}))
    rows = []
    for i,model in enumerate(models):
        for task,(_,ref) in TASKS.items():
            cases = [[a,b,ref(a,b)] for a,b in PAIRS]
            for n,(src,baseline) in enumerate(versions(i,task)):
                folder = root/str(i)/task/str(n)
                folder.mkdir(parents=True)
                (folder/'source.cpp').write_bytes(src.read_bytes())
                result = sandbox.check(folder,cases)
                prior = json.loads(read(baseline))['status']
                row = record(root,folder,result,task=task,model=model,attempt=n,
                             author=reviewer if n else model,oracle='reference',
                             planned=len(cases),exhaustive=prior)
                rows.append(row)
                print(i,task,n,row['status'],flush=True)
                if row['status'] in ('infra_error','sandbox_timeout'):
                    raise RuntimeError(result)
    summary = dict(versions=len(rows),statuses=Counter(r['status'] for r in rows),
                   passed=sum(r['passed'] or 0 for r in rows),failed=sum(r['failed'] or 0 for r in rows),
                   missed=[r['source'] for r in rows if r['status']=='passed' and r['exhaustive']!='passed'])
    save(root/'summary.json',summary)
    print(summary)


if __name__=='__main__':
    main()
