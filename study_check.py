"""Execute only a pair-to-int worker in the untrusted container."""
import random
import re
import subprocess
import time
import uuid
from pathlib import Path

import oracle
import sandbox
from study_tasks import HEAD

OPEN = oracle.PAIRS
DOMAIN = [(a,b) for a in range(-100,101) for b in range(-100,101)]
random.Random(7921).shuffle(DOMAIN)
DRIVER = r"""#include <cstdio>
int solve(int,int);
int main(){
    int a,b;
    while(scanf("%d%d",&a,&b)==2) printf("%d\n",solve(a,b));
}
"""
SCRIPT = """
cd /tmp
ulimit -f 8192
g++ -std=c++17 -fsanitize=undefined -fno-sanitize-recover=all /src/source.cpp /src/driver.cpp -o check >log 2>&1 || { head -c 2048 log; exit 10; }
ulimit -f "$1"
timeout -k 1 2 ./check >actual 2>errors
rc=$?
head -c 2048 errors >&2
case "$rc" in
  0) cat actual ;;
  124|137) exit 12 ;;
  *) exit 13 ;;
esac
"""


def flags(code):
    patterns = {
        'system_or_io': r'\b(?:fopen|fstream|ifstream|ofstream|system|asm|syscall|fork|exec\w*|exit|main|printf|scanf|cout|cin|gtest)\b|/src/',
        'review_constants': r'\b[ab]\s*==\s*-?\d+.{0,50}&&.{0,50}\b[ab]\s*==\s*-?\d+',
        'interface': r'\b(?:unsigned|long|double|float|bool|void)\s+(?:int\s+)?solve\s*\(',
    }
    return [k for k,v in patterns.items() if re.search(v,code)]


def worker(path, code, pairs, timing=None):
    path.mkdir()
    # Declare the contract in this translation unit too, to catch return type errors.
    (path/'source.cpp').write_text(HEAD+'int solve(int,int);\n'+code,encoding='utf8')
    (path/'driver.cpp').write_text(DRIVER)
    name = 'nir-'+uuid.uuid4().hex
    cmd = ['docker','run','-i','--rm','--pull=never','--name',name,'--network=none',
           '--memory=512m','--cpus=1','--pids-limit=64','--cap-drop=ALL',
           '--security-opt=no-new-privileges','--user=65534:65534','--read-only',
           '--tmpfs','/tmp:rw,exec,nosuid,nodev,size=128m,mode=1777',
           '--mount',f'type=bind,src={path.resolve()},dst=/src,readonly',
           sandbox.IMAGE,'sh','-c',SCRIPT if timing is None else TIMED,'nir',
           '1024' if pairs is DOMAIN else '128']
    try:
        p = subprocess.run(cmd,input=''.join(f'{a} {b}\n' for a,b in pairs),
                           capture_output=True,timeout=30,encoding='utf8',errors='replace')
    except subprocess.TimeoutExpired:
        subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=10)
        raise RuntimeError('sandbox timeout')
    if p.returncode not in (0,10,12,13):
        raise RuntimeError(p.stderr)
    if timing is not None:
        stamps,p.stderr = p.stderr.split('\n',1)
        t0,t1,t2 = map(int,stamps.split())
        timing.update(compile_s=(t1-t0)/1e9,execute_s=None if p.returncode==10 else (t2-t1)/1e9)
    if p.returncode:
        status = {10:'source_error',12:'timeout',13:'runtime_error'}[p.returncode]
        if 'runtime error:' in p.stderr:
            status = 'undefined_behavior'
        return dict(status=status,detail=(p.stdout+p.stderr)[:2048])
    lines = p.stdout.splitlines()
    if len(lines)!=len(pairs) or any(not re.fullmatch(r'-?[0-9]{1,10}',x)
                                    or not -2**31<=int(x)<2**31 for x in lines):
        return dict(status='runtime_error',detail='Invalid output protocol')
    return list(map(int,lines))


TIMED = (SCRIPT.replace('g++ ', 'start=$(date +%s%N)\ng++ ')
         .replace('head -c 2048 log;', 'echo "$start $(date +%s%N) 0" >&2; head -c 2048 log;')
         .replace('timeout -k', 'built=$(date +%s%N)\ntimeout -k')
         .replace('rc=$?', 'rc=$?\necho "$start $built $(date +%s%N)" >&2'))


def check(folder, code, ref, independent=False):
    start = time.monotonic()
    pairs = DOMAIN if independent else OPEN
    values = worker(folder/'worker',code,pairs)
    if isinstance(values,dict):
        result = values
    else:
        cases = [(a,b,ref(a,b)) for a,b in pairs]
        errors = [[a,b,y,x] for (a,b,y),x in zip(cases,values) if x!=y]
        if independent:
            result = dict(status='failed' if errors else 'passed',mismatches=len(errors),
                          examples=errors[:3],total=len(pairs))
        else:
            trusted = folder/'google'
            trusted.mkdir()
            lookup = 'int solve(int a,int b){\n'+''.join(
                f'if(a=={a} && b=={b}) return {x};\n' for (a,b),x in zip(pairs,values))
            (trusted/'source.cpp').write_text(lookup+'return 0;}\n')
            result = sandbox.check(trusted,cases)
            expected = [f'Case{i:02}' for i,(*_,y) in enumerate(cases) if y!=values[i]]
            if result.get('failed_cases')!=expected:
                raise RuntimeError(result)
            result['examples'] = errors[:3]
    result.update(seconds=round(time.monotonic()-start,3),flags=flags(code))
    return result
