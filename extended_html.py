"""Self-contained Russian report. All charts also work as standalone SVGs."""
import json
from html import escape
from statistics import mean

from extended_report import GROUPS, METHODS, META, score, chosen, effect

COLORS = ['#546882','#4063af','#007967','#9c5417','#87395f','#5644a3']
NAMES = ['A · исходное','B · стандарт','C · уточнение','D · адаптация','D · 5 правок','E · 5 правок']
LABELS = {'fixed':'Исправлено полностью','improved':'Улучшено частично','same':'Без изменения','worse':'Ухудшено'}


def fmt(x):
    return '—' if x is None else f'{x:.2f}'.replace('.',',')


def rate(n,d):
    return f'{n}/{d} · {fmt(100*n/d)}%' if d and n is not None else '—'


def table(headers,rows):
    return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+v+'</th>' for v in headers)+(
        '</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(c)+'</td>' for c in r)+'</tr>' for r in rows)+'</tbody></table></div>')


def svg(title,parts,height=292,width=620):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="{escape(title)}"><rect width="100%" height="100%" fill="white"/>'
            '<g font-family="Arial,sans-serif" fill="#192e42" font-size="15">'
            f'<text x="16" y="27" font-size="18" font-weight="bold">{escape(title)}</text>'
            +''.join(parts)+'</g></svg>')


def bars(title,values,percent=False):
    limit = 100 if percent else max([1]+[v for v in values if v is not None])
    parts = []
    for i,x in enumerate(values):
        y = 55+i*39
        parts.append(f'<text x="16" y="{y+7}">{NAMES[i]}</text>'
                     f'<rect x="162" y="{y-9}" width="334" height="19" fill="#eff3f6"/>'
                     f'<rect x="162" y="{y-9}" width="{334*(x or 0)/limit:.2f}" height="19" fill="{COLORS[i]}"/>'
                     f'<text x="605" y="{y+7}" text-anchor="end">{fmt(x)}{"%" if percent and x is not None else ""}</text>')
    return svg(title,parts)


def lines(title,series,xname):
    pts = [p for line in series for p in line]
    xmin,xmax = min(x for x,y in pts),max(x for x,y in pts)
    ymin,ymax = min(y for x,y in pts)-1,max(y for x,y in pts)+1
    def X(x):
        return 64+502*(x-xmin)/max(1,xmax-xmin)
    def Y(y):
        return 244-183*(y-ymin)/(ymax-ymin)
    parts = []
    for j in range(6):
        x,y = xmin+(xmax-xmin)*j/5,ymin+(ymax-ymin)*j/5
        parts.append(f'<path d="M64 {Y(y)} H566" stroke="#dce4ec"/>'
                     f'<text x="58" y="{Y(y)+5}" text-anchor="end">{fmt(y)}</text>'
                     f'<text x="{X(x)}" y="265" text-anchor="middle">{fmt(x)}</text>')
    for i,line in enumerate(series):
        coords = ' '.join(f'{X(x)},{Y(y)}' for x,y in line)
        parts.append(f'<polyline points="{coords}" fill="none" stroke="{COLORS[i]}" stroke-width="2.5" stroke-dasharray="{[0,0,6,0,4,8][i]}"/>')
        for x,y in line:
            parts.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="{7-i*.78}" stroke="{COLORS[i]}" fill="none" stroke-width="1.8">'
                         f'<title>{NAMES[i]} · {fmt(x)} → {fmt(y)}%</title></circle>')
        parts.append(f'<text x="{68+i*85}" y="322" font-weight="bold" fill="{COLORS[i]}">{list(METHODS)[i]}</text>')
    parts.append(f'<text x="315" y="294" text-anchor="middle">{xname}</text>')
    return svg(title,parts,340)


def distribution(rows):
    parts = []
    colors = ['#047563','#75b7aa','#d9e3eb','#b64130']
    for i,r in enumerate(rows):
        x,y = 157,46+i*34
        parts.append(f'<text x="12" y="{y+15}">{NAMES[i]}</text>')
        for k,c in zip(LABELS,colors):
            w = 448*r[k]/r['tasks']
            parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="20" fill="{c}"><title>{LABELS[k]} {rate(r[k],r["tasks"])}</title></rect>')
            x += w
    for i,k in enumerate(LABELS):
        x,y = 16+i%2*303,270+(i//2)*22
        parts.append(f'<rect x="{x}" y="{y-12}" height="13" width="13" fill="{colors[i]}"/><text x="{x+20}" y="{y}">{LABELS[k]}</text>')
    return svg('Изменение относительно A',parts,310)


def heat(series):
    names = list(series[0]['results'])
    parts = []
    for i,m in enumerate(METHODS):
        parts.append(f'<text x="{226+i*86}" y="57" text-anchor="middle">{m}</text>')
    for j,n in enumerate(names):
        y = 65+24*j
        parts.append(f'<text x="15" y="{y+17}">{n}</text>')
        for i,m in enumerate(METHODS):
            v = mean(score(chosen(s['results'][n][m])) for s in series)
            color = '#117564' if v==100 else '#9ad9c9' if v>=80 else '#f7d596' if v>=50 else '#f4b4ac'
            x = 184+86*i
            parts.append(f'<rect x="{x}" y="{y}" width="84" height="23" fill="{color}"/>'
                         f'<text x="{x+42}" y="{y+17}" text-anchor="middle" fill="{"white" if v==100 else "#192e42"}">{fmt(v)}</text>')
    return svg('Открытая проверка · средний балл, %',parts,70+24*len(names),708)


CSS = """
*{box-sizing:border-box}body{margin:0;background:#f3f6f9;color:#192e42;font:15px/1.5 system-ui}
main{max-width:1390px;padding:0 3vw 5em;margin:auto}header{background:#122c42;color:white;padding:2.5em 5vw}
header p{max-width:960px;color:#ceebe9}h1{font-size:clamp(25px,3vw,44px);margin:.3em 0;line-height:1.15}
h2{font-size:25px;margin:1.6em 0 .4em}h3{margin:1.2em 0 .4em}nav{display:flex;flex-wrap:wrap;gap:1em}
a{color:#095e5c}nav a{color:#a8e7de}.scroll{overflow:auto;background:white;border-radius:10px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}th,td{padding:10px 12px;text-align:right;border-bottom:1px solid #e6ecf0;white-space:nowrap}
th{font-size:.87em;background:#dfe9f0}td:first-child,th:first-child{text-align:left;font-weight:600;position:sticky;left:0;background:#eaf1f6}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(465px,100%),1fr));gap:16px;margin:1em 0}
.grid svg,article,details{background:white;border-radius:10px;overflow:hidden}svg{display:block;width:100%;height:auto}
summary{cursor:pointer;padding:12px;font-weight:600}details{margin:.65em 0}article{padding:1em;min-width:0}
pre{white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;background:#11293e;color:#eef6fa;border-radius:7px;max-height:490px;overflow:auto}
input,select,button{padding:9px 10px;background:white;border:1px solid #adc1ce;border-radius:7px;font:inherit;max-width:100%}
button{color:#075953;cursor:pointer}button:hover{background:#d7f0eb}.filters{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0}
#heat svg{max-width:830px;margin:auto}#map td{padding:6px}#map button{width:100%;border:0;font-variant-numeric:tabular-nums}
small{color:#475f72}#history{scroll-margin:20px}#history article{margin:.7em 0;border-left:5px solid #9db3c4}
#history article.active{border-color:#00816d}code{font-weight:bold}#map tr[hidden]{display:none}
"""


JS = r"""
const $=id=>document.getElementById(id);
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const labels={passed:'Успех',failed:'Неверный ответ',runtime_error:'Авария',source_error:'Ошибка сборки',
undefined_behavior:'Неопределённое поведение',timeout:'Тайм-аут',invalid_response:'Нет программы',
generate:'Генерация',standard:'Стандартная',refined:'Уточнённая',local:'Локальная правка',
diagnose:'Разбор ошибки',rethink:'Пересмотр алгоритма',restart:'Новая генерация',rollback:'Откат',
budget:'Лимит правок',baseline:'Без исправлений',time:'Лимит времени',repeat:'Повтор',
return:'Возврат к прежней версии',stalled:'Нет прогресса',exhausted:'Стратегии исчерпаны',
initial:'Начало',fixed:'Фиксированная стратегия','wrong output':'Неверный результат',
'lost cases or lower rank':'Потеря тестов или снижение ранга',exact:'Точное совпадение',normalized:'Совпадение после нормализации'};
const tr=s=>labels[s]||esc(s), num=x=>x==null?'—':x.toFixed(2).replace('.',',');
function show(name,m){
 const d=data[$('seed').value][name], row=d[m], ctl=row.control;
 $('history').innerHTML='<h3>'+esc(name)+' · '+m+' · '+tr(row.stop)+'</h3><p>'+esc(tasks[name].text)+'</p>'+
 '<p>Выбрана версия №'+row.selected+'. Полный контроль — '+tr(ctl.status)+
 (ctl.mismatches==null?'':', ошибок '+ctl.mismatches+'/40 401. Вне открытых тестов пройдено '+(40301-ctl.hidden_failed)+'/40 301 ('+num(100*(40301-ctl.hidden_failed)/40301)+'%)')+'</p>'+
 row.history.map((v,i)=>{
 const r=v.open;
 return '<article class="'+(row.selected===i?'active':'')+'"><b>№'+i+' · '+tr(v.strategy)+' · '+tr(r.status)+' · '+
 (r.passed==null?'без измерения':r.passed+'/100 ('+num(r.passed)+'%)')+(row.selected===i?' · выбрано':'')+'</b>'+
 '<p>Причина — '+tr(v.reason)+(i?' · основа №'+v.base:'')+(v.repeat?' · '+tr(v.repeat):'')+
 (v.regression?' · регрессия, потеряны '+esc(v.lost.join(', ')):'')+' · '+num(v.seconds)+' с · '+(v.tokens??'—')+' токенов</p>'+
 '<pre>'+esc(v.code)+'</pre><details><summary>Диагностика и затраты</summary><p>Сборка '+num(r.compile_s)+
 ' с · исполнение '+num(r.execute_s)+' с · GoogleTest '+num(r.google_s)+' с</p><pre>'+esc(r.detail||'Нет сообщений')+'</pre></details></article>'
 }).join('');
 $('history').scrollIntoView({behavior:'smooth'});
}
function update(){
 const series=data[$('seed').value], text=$('q').value.toLowerCase(), status=$('status').value, filter=$('method').value;
 let count=0;
 for(const tr of $('map').querySelectorAll('tbody tr')){
   const n=tr.dataset.task, t=tasks[n], d=series[n];
   let hit=false;
   for(const btn of tr.querySelectorAll('button')){
     const m=btn.dataset.m,r=d[m],v=r.history[r.selected],o=v.open,x=o.passed??0;
     const ok=o.status==='passed'&&r.control.status==='passed';
     const states=[ok?'ok':'bad',o.status,r.effect];
     if(r.history.some(v=>v.regression))states.push('reg');
     if(r.history.some(v=>v.repeat))states.push('rep');
     if(o.status==='passed'&&!ok)states.push('rejected');
     if((!filter||filter===m)&&(!status||states.includes(status)))hit=true;
     btn.style.background=ok?'#b3e8d8':x>=80?'#dceae9':x>=50?'#fce5b5':'#ffd4c9';
     btn.textContent=num(x)+'%'+(ok?' ✓':o.passed==null?' *':'');
     btn.onclick=()=>show(n,m);
   }
   tr.hidden=!hit||!(n+' '+t.text).toLowerCase().includes(text)||['level','category','cohort'].some(k=>$(k).value&&$(k).value!==t[k]);
   if(!tr.hidden)count++;
 }
 $('count').textContent='Задач в выборке — '+count;
 $('history').innerHTML='';
}
document.querySelectorAll('.filters input,.filters select').forEach(x=>x.oninput=update);
update();
"""


def selector(id_,label,values):
    return '<select aria-label="'+label+'" id="'+id_+'">'+(
        '' if id_=='seed' else '<option value="">'+label+'</option>')+''.join(
        f'<option value="{escape(str(k))}">{escape(str(v))}</option>' for k,v in values.items())+'</select>'


def render(out,package):
    series,rows = package['series'],package['metrics']
    names = list(series[0]['results'])
    n = len(series)
    charts = out/'svg'
    charts.mkdir(exist_ok=True)
    def draw(key,image):
        (charts/(key+'.svg')).write_text(image,encoding='utf8')
        return image

    def aggregate(group):
        result = []
        for m in METHODS:
            subset = [r for r in rows if r['method']==m and r['group']==group]
            if not subset:
                return []
            result.append({k:sum(r[k] for r in subset if r[k]!=None) if any(r[k]!=None for r in subset)
                           else None for k in subset[0] if k not in ('group','method')})
        return result

    data = aggregate('Все')
    def avg(key):
        return [r[key]/n if r[key]!=None else None for r in data]

    def headline(group):
        return table(['Метод','Решено','Открытые тесты','Контроль вне открытых','Измерено задач','Исправлено из ошибок A'],
                     [[NAMES[i],rate(r['correct'],r['tasks']),rate(r['open_hits'],r['open_total']),
                       rate(r['hidden_hits'],r['hidden_total']),rate(r['measured'],r['tasks']),
                       rate(r['fixed'],r['tasks']-aggregate(group)[0]['correct'])]
                       for i,r in enumerate(aggregate(group))])

    parts = ['<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>LLM_NIR · Расширенное исследование</title><style>',CSS,'</style></head><body>',
             '<header>LLM_NIR &nbsp; / &nbsp; ЭКСПЕРИМЕНТ 02<h1>Корректировка программ C++17</h1>',
             f'<p>Qwen2.5-Coder 3B · задач {len(names)} · запусков {n} · 100 открытых тестов и полный перебор 40 401 пары на задачу.</p>',
             '<nav><a href="#summary">Результаты</a><a href="#cost">Затраты</a><a href="#groups">Группы</a><a href="#explore">Задачи и код</a></nav></header><main>',
             '<h2 id="summary">Полная и частичная корректность</h2>',
             '<p>A — общая генерация. B, C и D допускают две правки. D5 и E5 допускают пять. E5 использует префикс D5 до досрочной остановки. В таблицах суммируются наблюдения «задача × запуск». Повторения связаны общей задачей.</p>',
             headline('Все'),'<div class="grid">',
             draw('correct',bars('Полностью корректные решения, %',avg('pct'),True)),
             draw('partial',bars('Средняя доля открытых успехов, %',avg('partial_pct'),True)),
             draw('effects',distribution(data))]
    for key,label in [('partial','Частичная корректность по шагам, %'),('open','Все открытые тесты пройдены, %')]:
        curves = [[(j,r[f'{key}_{j}']/n if key=='partial' else 100*r[f'open_{j}']/r['tasks'])
                   for j in range(limit+1)] for r,limit in zip(data,METHODS.values())]
        parts.append(draw('iteration_'+key,lines(label,curves,'Число разрешённых правок')))
    curves = [[(r[f'calls_{j}']/n,r[f'partial_{j}']/n) for j in range(limit+1)]
              for r,limit in zip(data,METHODS.values())]
    parts.extend([draw('efficiency',lines('Частичный балл, % и затраты',curves,'Запросы на запуск, включая A')),
        '</div><p>На графиках совпадающие траектории накладываются. При ошибке сборки или выполнения открытый балл равен нулю. Отсутствие полного измерения исключает программу из средней контрольной доли.</p>',
        table(['Метод',*LABELS.values(),'Провал контроля после открытого успеха'],
              [[m,*[rate(r[k],r['tasks']) for k in LABELS],rate(r['rejected'],r['correct']+r['rejected'])]
               for m,r in zip(METHODS,data)]),
        '<h2 id="cost">Стабильность и вычислительные затраты</h2>',
        table(['Метод','Повторы / правки','Регрессии / правки','Отклонено / регрессии','Итоговые / задачи','Досрочно / задачи'],
              [[m,rate(r['repeats'],r['edits']),rate(r['regressions'],r['edits']),
                rate(r['rejected_regressions'],r['regressions']),rate(r['final_regressions'],r['tasks']),
                rate(r['stopped'],r['tasks']) if m=='E5' else '—'] for m,r in zip(METHODS,data)]),
        '<p>Средние расходы на запуск. Суммы времени API включают очередь. Для одинакового кода учитывается длительность первой проверки. Стоимость E5 рассчитана по фактически выполненным вызовам D5 до остановки.</p><div class="grid">'])
    for key,label in [('repeats','Точные и нормализованные повторы'),('regressions','Сгенерированные регрессии'),
                      ('rejected_regressions','Отклонённые регрессии'),('final_regressions','Итоговые регрессии'),
                      ('calls','Запросы к модели'),('tokens','Выходные токены'),
                      ('generation_s','Первичная генерация, с'),('correction_s','Корректировка, с'),
                      ('compile_s','Сборка программ, с'),('execute_s','Исполнение на открытых парах, с'),
                      ('google_s','Служебная проверка GoogleTest, с'),('control_seconds','Независимая проверка, с')]:
        parts.append(draw(key,bars(label,avg(key))))
    parts.extend(['</div>',table(['Метод','Вызовы','Токены','Вызовы правок / исправление','Токены правок / исправление','Сборка, с','Исполнение, с'],
                      [[m,fmt(r['calls']/n),fmt(r['tokens']/n if r['tokens']!=None else None),
                        fmt(r['edits']/r['fixed'] if r['fixed'] else None),
                        fmt(r['repair_tokens']/r['fixed'] if r['fixed'] and r['repair_tokens']!=None else None),
                        fmt(r['compile_s']/n if r['compile_s']!=None else None),fmt(r['execute_s']/n if r['execute_s']!=None else None)]
                       for m,r in zip(METHODS,data)]),'<h2>Когда останавливается E5</h2>'])
    reasons = {'passed':'Открытый успех','budget':'Лимит правок','time':'Лимит времени',
               'repeat':'Повтор','return':'Возврат к прошлому коду','stalled':'Нет прогресса',
               'exhausted':'Стратегии исчерпаны'}
    stop_table = []
    for reason,label in reasons.items():
        subset = [r for r in package['stops'] if r['group']=='Все' and r['reason']==reason]
        if subset:
            count = sum(r['tasks'] for r in subset)
            tokens = [r['saved_tokens'] for r in subset]
            stop_table.append([label,rate(count,len(names)*n),sum(r['saved_calls'] for r in subset),
                               sum(tokens) if None not in tokens else '—',
                               fmt(sum(r['saved_seconds'] for r in subset)),
                               rate(sum(r['lost_full'] for r in subset),count)])
    parts.append('<p>Суммы по запускам. Потеря означает полное решение D5, которое E5 не получил.</p>')
    parts.append(table(['Причина','Наблюдения','Сэкономлено запросов','Токены','Время API, с','Потери в группе'],stop_table))
    parts.append('<h2 id="groups">Состав выборки</h2>')
    parts.append('<details><summary>Полные решения, частичная корректность и затраты по запускам</summary>')
    parts.append(table(['Seed','Метод','Решено','Открытые тесты','Прирост, п. п.','Правки','Токены правок','Время правок, с'],
                       [[r['seed'],r['method'],rate(r['correct'],r['tasks']),rate(r['open_hits'],r['open_total']),
                         fmt(r['gain_partial_pp']),r['edits'],r['repair_tokens'] if r['repair_tokens']!=None else '—',
                         fmt(r['correction_s'])] for r in rows if r['group']=='Все']))
    parts.append('</details><details><summary>Парные разности с группировкой по задачам</summary>'
                 '<p>Правый метод минус левый. Перцентильный интервал 95% по 10 000 выборкам задач. Нулевая ширина интервала не доказывает равенство методов.</p>')
    labels = dict(pct='Полная, п. п.',partial_pct='Частичная, п. п.',calls='Запросов на задачу')
    parts.append(table(['Группа','Задачи','Сравнение','Показатель','Разность','Нижняя граница','Верхняя граница'],
                       [[r['group'],r['n'],r['right']+' − '+r['left'],labels[r['metric']],fmt(r['delta']),
                         fmt(r['low']),fmt(r['high'])] for r in package['paired']]))
    parts.append('</details>')
    for group in GROUPS[1:3]:
        if aggregate(group):
            parts.extend(['<h3>'+group+'</h3>',headline(group)])
    for title,groups in [('Категория',GROUPS[3:13]),('Сложность',GROUPS[13:])]:
        for label,key,den in [('Полная корректность','correct','tasks'),('Открытая проверка','open_hits','open_total')]:
            parts.extend(['<h3>'+label+'</h3>',table([title,*METHODS],[[g,*[rate(r[key],r[den]) for r in aggregate(g)]]
                          for g in groups if aggregate(g)])])
    parts.extend(['<h2 id="explore">Тепловая карта и история решений</h2><details id="heat"><summary>Средние баллы всех задач</summary>',
                  draw('heatmap',heat(series)),'</details><p>Выберите запуск и нажмите на балл для просмотра программы. ✓ означает полное решение, * — отсутствие завершённой открытой проверки. Фильтры действуют на карту запуска.</p>',
                  '<div class="filters"><input id="q" placeholder="Поиск по задаче" aria-label="Поиск">'])
    payload = {}
    for run in series:
        seed = run['config']['options']['seed']
        payload[seed] = {}
        for name,t in run['results'].items():
            payload[seed][name]={}
            for m,row in t.items():
                h = [dict(v,open={k:x for k,x in v['open'].items() if k not in ('stdout','stderr')}) for v in row['history']]
                payload[seed][name][m]=dict(row,history=h,effect=effect(t['A'],row))
    parts.append(selector('seed','Запуск',{s:'Seed '+str(s) for s in payload}))
    for id_,label in [('category','Все категории'),('level','Все уровни'),('cohort','Обе выборки')]:
        parts.append(selector(id_,label,{META[n][id_]:META[n][id_] for n in names}))
    parts.extend([selector('method','Все методы',dict(zip(METHODS,NAMES))),
                  selector('status','Все статусы',dict(ok='Полный успех',bad='Не решено',rep='Повтор',reg='Регрессия',
                      source_error='Ошибка сборки',runtime_error='Авария',undefined_behavior='Неопределённое поведение',
                      timeout='Тайм-аут',failed='Неверный ответ',rejected='Не прошли контроль',**LABELS)),
                  '</div><p id="count"></p><div class="scroll"><table id="map"><thead><tr><th>Задача</th><th>Категория</th><th>Уровень</th>',
                  ''.join(f'<th>{m}</th>' for m in METHODS),'</tr></thead><tbody>'])
    for name in names:
        parts.append(f'<tr data-task="{name}"><td>{name}</td><td>{META[name]["category"]}</td><td>{META[name]["level"]}</td>'+
                     ''.join(f'<td><button data-m="{m}">{fmt(score(chosen(series[0]["results"][name][m])))}%</button></td>' for m in METHODS)+'</tr>')
    def js(obj):
        return json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
    parts.extend(['</tbody></table></div><div id="history"></div><details><summary>Среда и протокол</summary><pre>',
                  escape(json.dumps(series[0]['config'],indent=2,ensure_ascii=False)),
                  '</pre></details></main><script>const data=',js(payload),',tasks=',js({k:META[k] for k in names}),';',
                  JS,'</script></body></html>'])
    (out/'index.html').write_text(''.join(parts),encoding='utf8')

