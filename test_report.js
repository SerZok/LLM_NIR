// Test report functions on a small in-memory DOM fixture. Run with node test_report.js path/to/index.html.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(process.argv[2], 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
const elements = {};
for (const id of ['q','seed','level','category','cohort','status','method','history','map','count']) {
  elements[id] = {value:''};
}
elements.seed.value = html.match(/id="seed"><option value="(\d+)"/)[1];
const rows = [...html.matchAll(/<tr data-task="(\w+)">([\s\S]*?)<\/tr>/g)].map(([,task,content])=>{
  const buttons = [...content.matchAll(/data-m="(\w+)"/g)].map(([,m])=>({style:{},dataset:{m}}));
  return {dataset:{task},buttons,querySelectorAll:()=>buttons};
});
elements.map.querySelectorAll = ()=>rows;
elements.history.scrollIntoView = ()=>{};
const context = {document:{getElementById:id=>elements[id],querySelectorAll:()=>Object.values(elements)}};
vm.runInNewContext(script,context,{timeout:10000});
assert.equal(rows.length,Number(process.argv[3]||100));
assert.ok(rows.every(row=>!row.hidden && row.buttons.length===6));
elements.q.value='rotate';
elements.q.oninput();
const rotate = rows.find(row=>row.dataset.task==='rotate');
assert.ok(!rotate.hidden);
assert.ok(rows.find(row=>row.dataset.task==='sum').hidden);
elements.q.value='';
elements.method.value='A';
elements.status.value='ok';
elements.status.oninput();
assert.ok(!rows.find(row=>row.dataset.task==='sum').hidden);
elements.status.value='';
elements.level.value='Сложный';
elements.level.oninput();
assert.ok(rows.find(row=>row.dataset.task==='sum').hidden);
assert.ok(!rotate.hidden);
rotate.buttons.at(-1).onclick();
assert.ok(elements.history.innerHTML.includes('Выбрана версия'));
assert.ok(elements.history.innerHTML.includes('Диагностика и затраты'));
elements.category.value='Арифметика';
elements.category.oninput();
assert.ok(rotate.hidden);
console.log('Filters and history OK:',rows.length);

