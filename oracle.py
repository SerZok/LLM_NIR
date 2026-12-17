import json
import time
import urllib.request
from formula import calculate

PAIRS = [(0,0),(1,0),(0,-1),(1,1),(-1,-1),(-1,0),(1,-1),
         (-100,100),(100,-100),(-100,-100),(100,100),(-100,3),
         (7,-3),(-7,-3),(3,7),(7,3),(-5,2),(2,-5),(12,18),
         (23,0),(24,1),(4,5),(-8,-3),(99,2)]
FORMULA_PROMPT = """Derive a single Python integer expression in a,b for this specification.
Return expression only in the expression field, no assignment or function definition.
Allowed: integer literals, + - * // % **2 & | ^, comparisons, X if condition else Y,
min, max, abs, gcd, lcm, isqrt, bit_count, int. No imports, no loops.
Use only operations required by the task. The result must be defined on every input."""


class InvalidOracle(ValueError):
    pass

BASE = 'http://127.0.0.1:11434/api/'
OPTIONS = dict(temperature=0, seed=42, num_predict=1024, num_ctx=4096)
CONTRACT = 'C++17, external int solve(int a, int b), inputs in [-100,100], integer result. '


def api(route, data=None):
    body = None if data is None else json.dumps(data).encode()
    req = urllib.request.Request(BASE+route, body, {'Content-Type':'application/json'})
    with urllib.request.urlopen(req, timeout=180) as response:
        return json.load(response)


class Oracle:
    def __init__(self, model, task, folder):
        self.model = model
        self.task = CONTRACT + task
        self.folder = folder
        self.calls = []

    def ask(self, kind, prompt, schema):
        start = time.monotonic()
        entry = dict(kind=kind, prompt=prompt if kind=='formula' else self.task+'\n'+prompt)
        self.calls.append(entry)
        try:
            r = api('generate',dict(model=self.model, prompt=entry['prompt'], stream=False,
                                    options=OPTIONS, format=schema))
            entry.update(answer=r['response'], prompt_tokens=r.get('prompt_eval_count'),
                         completion_tokens=r.get('eval_count'))
            return json.loads(r['response'])
        finally:
            entry['seconds'] = round(time.monotonic()-start,3)
            (self.folder/'calls.json').write_text(json.dumps(self.calls,ensure_ascii=False,indent=2),encoding='utf8')

    def code(self, old='', diagnostic=''):
        prompt = 'Return complete C++ source including needed headers, no Markdown, no main, no I/O.'
        if old:
            prompt += f'\nFix this implementation for the whole specification:\n{old}\nDiagnostic: {diagnostic}'
            if 'not declared' in diagnostic or 'not a member of' in diagnostic:
                prompt += ('\nCompiler error. Rewrite using only built-in arithmetic, comparisons '
                           'and conditional operators. Do not call undeclared functions.')
        obj = self.ask('fix' if old else 'generate',prompt,dict(type='object',
                        properties=dict(code=dict(type='string')),required=['code']))
        if not obj['code'].strip():
            raise ValueError('Empty code')
        return obj['code']

    def tests(self, reference=None, mode='formula'):
        if mode=='direct':
            return self.direct_tests(reference)
        if reference is not None:
            return [[a,b,reference(a,b)] for a,b in PAIRS]
        schema = dict(type='object',properties=dict(expression=dict(type='string')),
                      required=['expression'])
        retry = (FORMULA_PROMPT + '\nUse Python syntax. Division must use //, never /. '
                'Use the available built-in functions directly. Inputs a,b are integers from -100 to 100.\n'
                'Task: ' + self.task.removeprefix(CONTRACT))
        prompt = self.task+'\n'+FORMULA_PROMPT+'\nTask: '+self.task
        for _ in range(2):
            try:
                answer = self.ask('formula',prompt,schema)
                return calculate(answer['expression'],PAIRS)
            except (ArithmeticError,SyntaxError,KeyError,TypeError,ValueError) as exc:
                prompt = retry + f'\nPrevious response failed: {exc}. Correct the expression.'
        raise InvalidOracle('No valid formula after two attempts')

    def direct_tests(self, reference=None):
        triple = dict(type='array',items=dict(type='integer'),minItems=3,maxItems=3)
        schema = dict(type='object',properties=dict(cases=dict(type='array',items=triple,
                      minItems=5,maxItems=8)),required=['cases'])
        for _ in range(2):
            try:
                rows = self.ask('tests','Design 6 distinct tests [a,b,expected]. Include zero, equal, negative, positive, both argument orders and boundaries.',schema)['cases']
                valid = {}
                for a,b,y in rows:
                    if all(type(x) is int for x in (a,b,y)) and max(abs(a),abs(b))<=100:
                        valid[a,b] = reference(a,b) if reference else y
                if len(valid)>=3:
                    return [[a,b,y] for (a,b),y in valid.items()]
            except (ValueError,TypeError,KeyError):
                continue
        raise InvalidOracle('Invalid generated tests')
