"""Check changed versions independently without modifying the original experiment."""
from pathlib import Path
import json
from compare import TASKS, judge

ROOT = Path('runs/paired-20261217-161154-796769')
REVIEW = ROOT/'review-20261217-162300'
AUDIT = REVIEW/'audit'


def read(path):
    return path.read_text(encoding='utf8')


def versions(model, task):
    key = Path(str(model))/task
    base = ROOT/key
    yield base/'raw.cpp',base/'baseline/result.json'
    for src in sorted((REVIEW/key/'pipeline').glob('[12]/source.cpp')):
        yield src,AUDIT/key/src.parent.name/'result.json'


if __name__=='__main__':
    for model in range(2):
        for task,(_,ref) in TASKS.items():
            for src,result in versions(model,task):
                if not result.exists():
                    result.parent.parent.mkdir(parents=True,exist_ok=True)
                    print(model,task,src.parent.name,judge(result.parent,read(src),ref),flush=True)
                if json.loads(read(result))['status'] in ('infra_error','sandbox_timeout'):
                    raise RuntimeError(result)
