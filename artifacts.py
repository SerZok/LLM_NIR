"""One record per C++ attempt, with both sources embedded in JSONL."""
import csv
import json
from pathlib import Path


def record(root, folder, result, **metadata):
    files = {'source':folder/'source.cpp','tests':folder/'tests.cpp','xml':folder/'report.xml'}
    row = dict(metadata,status=result['status'],seconds=result['seconds'],
               passed=result.get('passed'),failed=result.get('failed'),
               **{k:p.relative_to(root).as_posix() if p.exists() else '' for k,p in files.items()})
    with (root/'attempts.csv').open('a',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,row.keys(),delimiter=';')
        if not f.tell():
            writer.writeheader()
        writer.writerow(row)
    data = dict(row,source_cpp=files['source'].read_text(encoding='utf8'),
                tests_cpp=files['tests'].read_text(encoding='utf8'),result=result)
    with (root/'attempts.jsonl').open('a',encoding='utf8') as f:
        print(json.dumps(data,ensure_ascii=False),file=f)
    return row
