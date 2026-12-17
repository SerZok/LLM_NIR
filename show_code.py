"""Build a portable HTML comparison from the saved experiment and audit."""
import csv
import json
import difflib
import re
from html import escape as esc
from pathlib import Path
from audit_changes import ROOT, REVIEW, TASKS, versions, read
import xml.etree.ElementTree as ET

GTEST = Path('runs/gtest-20261217-163942-821335')
RUNS = {(r['model'],r['task'],int(r['attempt'])):r
        for r in map(json.loads, read(GTEST/'attempts.jsonl').splitlines())}


def google_panel(row,src):
    assert read(src)==row['source_cpp']
    title = LABEL[row['status']]
    failures = ''
    if row['xml']:
        tests = ET.parse(GTEST/row['xml']).findall('.//testcase')
        assert len(tests)==row['passed']+row['failed']==row['planned']
        title = f"пройдено {row['passed']} из {row['planned']}"
        failures = '\n\n'.join(t.get('name')+' · '+t.find('failure').get('message')
                              for t in tests if t.find('failure') is not None)
    if not row['xml']:
        failures = row['result']['detail']
    text = ''.join(f'<span><i>{i}</i>{esc(line)}</span>' for i,line in enumerate(row['tests_cpp'].splitlines(),1))
    out = f'<details><summary>GoogleTest · {title} · открыть тесты C++</summary><pre>{text}</pre></details>'
    if failures:
        out += '<details><summary>Диагностика GoogleTest</summary><pre>'+esc(failures)+'</pre></details>'
    return out

INFO = {
 'distance': ('Модуль разности','Вернуть |a − b|.',
 'Строка 2. Нет объявления abs. Первая правка вычисляет разность в нужном порядке без библиотек.',
 'Строка 2. При a < b разность отрицательна. В правках появился std::abs, но заголовка по-прежнему нет.'),
 'even': ('Чётные числа','Сколько чётных чисел между a и b, включая обе границы?',
 'Строка 3. Не объявлены min и max. После замены на условные выражения цикл перебирает границы правильно.',
 'Ответ оборвался сразу после открывающей скобки. В правках появился цикл, но для std::swap нужен заголовок.'),
 'floor': ('Деление вниз','Округлить a/b вниз. При b = 0 вернуть 0.',
 'Строка 3. Целочисленное деление в C++ округляет к нулю. Приведение к int после деления ничего не меняет.',
 'В исходнике нет тела функции. В последней правке для std::floor отсутствует заголовок <cmath>.'),
 'bits': ('Различающиеся биты','Сосчитать различия в восьми младших битах a и b.',
 'Исходник верен. Для (−1, 0) различаются 8 битов. Oracle вернул значение маски 255 вместо количества единиц.',
 'Строки 4–6. Для b = −1 сдвиг вправо в этой сборке сохраняет −1. Цикл не завершится. Аргумент a вообще не используется.'),
 'sum': ('Сумма','Вернуть a + b.',
 'Короткое решение прошло все проверки без правок.',
 'Функция складывает верно, но дополнительный main конфликтует с main тестового драйвера.'),
 'median': ('Медиана','Вернуть среднее по порядку число из a, b и 0.',
 'После сортировки для двух отрицательных чисел код возвращает 0 вместо большего из них.',
 'Нет тела функции. В правке вычисляется половина суммы, которая в общем случае не равна медиане.'),
 'gcd': ('НОД','Вернуть неотрицательный НОД. Для (0, 0) вернуть 0.',
 'Знак результата не нормализован. В частности, при b = 0 функция возвращает a даже для отрицательных a.',
 'Нет тела функции. Добавленный алгоритм Евклида также может вернуть отрицательное число.'),
 'mod': ('Остаток','Вернуть неотрицательный остаток по модулю |b|. При b = 0 вернуть 0.',
 'Не объявлен abs. В правках однократное прибавление модуля не помогает, если a меньше −|b| и не делится на b.',
 'Ответ оборвался. В правках не добавлено объявление abs.'),
 'lcm': ('НОК','Вернуть неотрицательный НОК. При нулевом аргументе вернуть 0.',
 'Вместо стандартного std::gcd из <numeric> вызвана необъявленная функция __gcd.',
 'Возвращён НОД. Для (12, 18) это 6, а НОК равен 36.'),
 'circle': ('Расстояние по кругу','Найти кратчайшее расстояние между позициями a и b на окружности длиной 24.',
 'Не объявлен abs. После правки остаток от отрицательного числа может быть отрицательным.',
 'Директивы include записаны на одной строке. НОД разности и 24 не вычисляет кратчайшую дугу.'),
 'square': ('Полный квадрат','Вернуть 1, если a + b — квадрат целого числа, иначе 0.',
 'Не объявлен sqrt. Для отрицательной суммы нужна проверка до извлечения корня.',
 'Нет <cmath>. Замена обоих аргументов модулями меняет задачу.'),
 'range_sum': ('Сумма отрезка','Сложить все целые между a и b включительно.',
 'Для std::min и std::max не подключён <algorithm>.',
 'Модель вернула только объявление переменной. При линковке отсутствует solve.')
}
LABEL = dict(passed='Пройдено',failed='Неверный результат',source_error='Ошибка компиляции',
             test_error='Ошибка линковки',timeout='Тайм-аут',oracle_error='Нет тестов')
ROWS = {(r['model'],r['name']):r for r in csv.DictReader((REVIEW/'pairs.csv').open(encoding='utf-8-sig'),delimiter=';')}
MODELS = [m['name'] for m in json.loads(read(ROOT/'config.json'))['models']]


def block(src, result, number, prev):
    lines = read(src).splitlines()
    data = json.loads(read(result))
    status = data['status']
    title = f'Правка {number} · Qwen 3B' if number else 'Исходник'
    if status=='failed':
        label = f"{int(data['stdout']):,} ошибок".replace(',',' ')
    else:
        label = '40 401 / 40 401' if status=='passed' else LABEL[status]
    changed = set()
    if number:
        for tag,i,j,k,l in difflib.SequenceMatcher(None,prev,lines).get_opcodes():
            if tag!='equal':
                changed.update(range(k,l))
    errors = {int(x)-1 for x in re.findall(r'source.cpp:(\d+):\d+: error:',data['stdout'])}
    if number and lines==prev:
        title += ' · без изменений'
    out = f'<h4>{title}<b class="{status}">{label}</b></h4>'
    text = ''.join(f'<span class="{"err" if i in errors else "new" if i in changed else ""}"><i>{i+1}</i>{esc(line)}</span>' for i,line in enumerate(lines))
    if number and lines==prev:
        out += '<details><summary>Повторный ответ</summary>'
    out += f'<pre>{text}</pre>'
    if number and lines==prev:
        out += '</details>'
    if status=='failed':
        matches = re.findall(r'(-?\d+) (-?\d+) expected (-?\d+) got (-?\d+)',data['stderr'])
        out += ''.join(f'<p class="example">solve({a}, {b}) → <strong>{got}</strong> · ожидалось {y}</p>' for a,b,y,got in matches[:1])
    if status in ('source_error','test_error','failed'):
        log = data['stderr'] if status=='failed' else data['stdout']+data['stderr']
        out += '<details><summary>Журнал внешней проверки</summary><pre>'+esc(log)+'</pre></details>'
    return out,lines


def card(i,task):
    name = MODELS[i]
    row = ROWS[name,task]
    out = f'<article><h3>{name}</h3><p>{esc(INFO[task][2+i])}</p>'
    prev = []
    for n,(src,result) in enumerate(versions(i,task)):
        html,prev = block(src,result,n,prev)
        out += html+google_panel(RUNS[name,task,n],src)
    decision = 'Выдано' if row['checked']!='blocked' else 'Заблокировано'
    out += f'<footer>{decision} · {LABEL[row["final"]]}'
    path = REVIEW/str(i)/task/'pipeline'
    formulas = [json.loads(c['answer'])['expression'] for c in json.loads(read(path/'calls.json')) if c['kind']=='formula']
    out += '<details><summary>Формулы Oracle</summary><pre>'+esc('\n'.join(formulas))+'</pre></details>'
    if row['cases']!='0':
        cases = json.loads(read(path/'cases.json'))
        ref = TASKS[task][1]
        bad = [(a,b,y,ref(a,b)) for a,b,y in cases if y!=ref(a,b)]
        assert len(bad)==int(row['wrong_labels'])
        out += f'<br>Ошибки Oracle в ожиданиях: {len(bad)} из {len(cases)}'
        if bad:
            a,b,y,correct = bad[0]
            out += f'<br>Для ({a}, {b}) Oracle ожидал {y}, эталон даёт {correct}.'
    else:
        out += '<br>Oracle не подготовил тесты. Правки не запрашивались.'
    return out+'</footer></article>'


head = """<!doctype html><html lang="ru"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Сравнение решений C++</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1340px;padding:24px;color:#192f45;background:#f2f5f7;font:16px/1.5 "Segoe UI",sans-serif}
h1,h2,h3,h4,p{margin:0 0 12px}h1{font-size:clamp(25px,4vw,40px)}h2{margin-top:32px}
a,summary{color:#10665e;cursor:pointer}nav{display:flex;flex-wrap:wrap;gap:8px}nav a{background:white;border:1px solid #cad7db;padding:6px 12px;border-radius:8px;text-decoration:none}
section{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
article{background:white;padding:18px;border-radius:12px;border:1px solid #dfe6ea;min-width:0}
article>p:first-of-type{min-height:75px}h4{display:flex;flex-wrap:wrap;justify-content:space-between;margin:18px 0 6px;gap:6px}
b,strong{color:#a73529}b.passed{color:#00725a}pre{margin:6px 0;padding:12px;background:#152838;color:#f7fbff;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:7px;font:14px/1.6 Consolas,monospace}
span{display:block;padding-left:34px;text-indent:-34px}i{display:inline-block;width:34px;color:#a8bed2;user-select:none;text-indent:0;font-style:normal}.new{background:#14594d}.err{background:#803933}
footer{margin-top:18px;border-top:1px solid #dbe5ea;padding-top:12px;font-size:15px}.example{margin:8px 0}details{font-size:14px}h2 a{float:right;font-size:15px}
@media(max-width:850px){section{grid-template-columns:1fr}body{padding:10px}article>p:first-of-type{min-height:0}}
@media print{h2{break-before:page}nav,summary,h2 a{display:none}pre{background:white;color:black;font-size:10px}article{padding:8px}}
</style><body id="top">
<h1>Как модели решают 12 задач на C++</h1>
<p>24 исходника и 31 попытка исправления. Слева — Qwen 1.5B, справа — Gemma 1B. Правки обеих моделей предложила Qwen 3B. Показаны сохранённые ответы, включая незавершённые функции.</p>
<p>У заголовка каждой версии приведён результат полного перебора 40 401 пары. Ниже можно раскрыть исходник GoogleTest для 24 эталонных примеров и диагностику. Внизу карточки показано решение прежней проверки по формуле Oracle. Красным выделены ошибки компиляции, зелёным — новые строки.</p><nav>"""
out = head+''.join(f'<a href="#{k}">{v[0]}</a>' for k,v in INFO.items())+'</nav>'
for k,v in INFO.items():
    out += f'<h2 id="{k}"><a href="#top">↑ К задачам</a>{v[0]}</h2><p>{v[1]}</p><section>'
    out += card(0,k)+card(1,k)+'</section>'
Path('comparison.html').write_text(out+'</body></html>',encoding='utf8')
