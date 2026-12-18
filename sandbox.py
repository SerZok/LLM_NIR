import subprocess
import time
import uuid
import xml.etree.ElementTree as ET

IMAGE = "nir-gtest:14.2"
BASE_IMAGE = "gcc:14.2.0"
SCRIPT = """
cd /tmp
ulimit -f 8192
compile() {
    g++ -std=c++17 "$@" >log 2>&1 || { head -c 2048 log; exit "$stage"; }
}
stage=10
compile -c /src/source.cpp -o source.o
stage=11
if [ "$1" = gtest ]; then
    compile /src/tests.cpp source.o -lgtest -pthread -o check
    set -- --gtest_output=xml:/tmp/report.xml --gtest_brief=1 --gtest_color=no
else
    compile /src/tests.cpp source.o -o check
    set --
fi
ulimit -f 128
timeout -k 1 2 ./check "$@" >actual 2>errors
rc=$?
head -c 2048 actual
head -c 2048 errors >&2
if [ -f report.xml ] && [ "$#" -gt 0 ]; then
    echo
    echo NIR_GTEST_XML
    head -c 65536 report.xml
    if [ "$rc" = 1 ]; then exit 14; fi
fi
case "$rc" in
  0) exit 0 ;;
  124|137) exit 12 ;;
  *) echo "program exit $rc" >&2; exit 13 ;;
esac
"""


def google_tests(cases):
    if not cases:
        raise ValueError('Empty GoogleTest suite')
    source = ['#include <gtest/gtest.h>', 'int solve(int, int);', '',
              'int main(int argc, char **argv) {',
              '    ::testing::InitGoogleTest(&argc, argv);',
              '    return RUN_ALL_TESTS();', '}', '']
    for i,(a,b,y) in enumerate(cases):
        if not all(type(v) is int and -2**31 <= v < 2**31 for v in (a,b,y)):
            raise ValueError('Tests require signed 32-bit integers')
        source.extend([f'TEST(Solve, Case{i:02}) {{',
                       f'    EXPECT_EQ({y}, solve({a}, {b}));','}', ''])
    return '\n'.join(source)


def google_result(folder, cases, output, rc):
    log,_,xml = output.partition('\nNIR_GTEST_XML\n')
    try:
        root = ET.fromstring(xml)
        tests = root.findall('./testsuite/testcase')
        names = {f'Case{i:02}' for i in range(len(cases))}
        if (len(tests)!=len(cases) or {t.get('name') for t in tests}!=names
                or any(t.get('result')!='completed' for t in tests)):
            raise ValueError('Incomplete suite')
        failed = [t.get('name') for t in tests if t.find('failure') is not None]
        if bool(failed)!=(rc==14):
            raise ValueError('Unexpected exit status')
    except (ET.ParseError,ValueError) as exc:
        return dict(status='runtime_error',detail=f'Invalid GoogleTest report: {exc}',stdout=log)
    (folder/'report.xml').write_text(xml,encoding='utf8')
    return dict(status='failed' if failed else 'passed',detail=log,stdout=log,
                passed=len(tests)-len(failed),failed=len(failed),failed_cases=failed)


def check(folder, cases, broken=False, *, exhaustive=False):
    start = time.monotonic()
    driver = '' if exhaustive else google_tests(cases)
    if exhaustive:
        driver = """#include <iostream>
#include <fstream>
int solve(int,int);
int main(){
    std::ifstream ref("/src/expected.txt");
    int expected, errors=0;
    for(int a=-100;a<=100;a++) for(int b=-100;b<=100;b++){
        if(!(ref>>expected)) return 3;
        int actual=solve(a,b);
        if(actual!=expected && ++errors<=3)
            std::cerr<<a<<" "<<b<<" expected "<<expected<<" got "<<actual<<"\\n";
    }
    std::cout<<errors<<std::endl;
}
"""
    (folder/'tests.cpp').write_text('invalid syntax!' if broken else driver, encoding='utf8')
    name = 'nir-' + uuid.uuid4().hex
    cmd = ['docker','run','--rm','--pull=never','--name',name,'--network=none',
           '--memory=512m','--cpus=1','--pids-limit=64','--cap-drop=ALL',
           '--security-opt=no-new-privileges','--user=65534:65534','--read-only',
           '--tmpfs','/tmp:rw,exec,nosuid,nodev,size=128m,mode=1777',
           '--mount',f'type=bind,src={folder.resolve()},dst=/src,readonly',
           BASE_IMAGE if exhaustive else IMAGE,'sh','-c',
           SCRIPT.replace('head -c 65536','head -c 131072') if len(cases)>24 else SCRIPT,'nir',
           'exhaustive' if exhaustive else 'gtest']
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=30, encoding='utf8', errors='replace')
    except subprocess.TimeoutExpired:
        subprocess.run(['docker','rm','-f',name], capture_output=True, timeout=10)
        return dict(status='sandbox_timeout', exit_code=None, seconds=time.monotonic()-start)
    status = {10:'source_error',11:'test_error',12:'timeout',13:'runtime_error'}.get(p.returncode,'infra_error')
    detail = (p.stdout + p.stderr)[:2500]
    if not exhaustive and p.returncode in (0,14):
        return dict(google_result(folder,cases,p.stdout,p.returncode),exit_code=p.returncode,
                    stderr=p.stderr,seconds=round(time.monotonic()-start,3))
    if p.returncode == 0:
        actual = p.stdout.splitlines()
        expected = ['0'] if exhaustive else [str(y) for _,_,y in cases]
        status = 'passed' if actual == expected else 'failed'
        detail = f'cases [a,b,expected]: {cases}; actual lines: {actual}'[:2500]
        if exhaustive:
            detail = f'Mismatch count: {p.stdout.strip()}\n{p.stderr}'
    return dict(status=status, exit_code=p.returncode, detail=detail,
                stdout=p.stdout, stderr=p.stderr, seconds=round(time.monotonic()-start,3))
