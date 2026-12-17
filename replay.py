"""Apply another reviewer to an existing series without regenerating inputs."""
import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

import compare
import oracle
import tester
import sandbox
from report import report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--oracle',choices=['formula','direct'],default='formula')
    parser.add_argument('source',type=Path)
    parser.add_argument('--model',default='qwen2.5-coder:3b')
    args = parser.parse_args()
    config = json.loads((args.source/'config.json').read_text(encoding='utf8'))
    args.fixes = config['fixes']
    assert config['tasks']=={k:v[0] for k,v in compare.TASKS.items()}
    models = [m['name'] for m in config['models']]
    with (args.source/'pairs.csv').open(encoding='utf-8-sig',newline='') as f:
        rows = list(csv.DictReader(f,delimiter=';'))
    if len(rows)!=len(models)*len(compare.TASKS):
        raise SystemExit('Incomplete baseline')
    root = args.source/('review-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
    root.mkdir()
    print(root,flush=True)
    config['reviewer'] = next(m for m in oracle.api('tags')['models'] if m['name']==args.model)
    config['oracle'] = args.oracle
    config.update(image=sandbox.IMAGE,judge_image=sandbox.BASE_IMAGE)
    tester.save(root/'config.json',config)
    with (root/'pairs.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,rows[0].keys(),delimiter=';')
        writer.writeheader()
        for row in rows:
            name = row['name']
            print(row['model'],name,flush=True)
            if row['raw']!='empty':
                rel = Path(str(models.index(row['model'])))/name
                folder = root/rel
                folder.mkdir(parents=True)
                code = (args.source/rel/'raw.cpp').read_text(encoding='utf8')
                task,ref = compare.TASKS[name]
                row = compare.evaluate(folder,args,task,ref,code,row['model'],row['raw_sec'],row['raw'])
            writer.writerow(row)
            f.flush()
    print(report(root))


if __name__=='__main__':
    main()
