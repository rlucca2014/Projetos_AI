const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(require('path').join(__dirname,'..','frontend','app.js'),'utf8');
const context=vm.createContext({});vm.runInContext(source.slice(source.indexOf('function operationMatches'),source.indexOf('function Reports')),context);
const stays=[{id:1,name:'Atual',start:'2026-12-11T08:00',end:'2026-12-12T10:00',status:'present'},{id:2,name:'Saida',start:'2026-12-10T08:00',end:'2026-12-11T10:00',status:'departed'},{id:3,name:'OutroMes',start:'2026-11-30T10:00',end:'2026-12-02T10:00',status:'departed'},{id:4,name:'OutroAno',start:'2025-12-11T10:00',end:'2025-12-12T10:00',status:'departed'}];
assert.deepEqual(stays.filter(s=>context.operationMatches(s,'present','2026-12-11')).map(s=>s.id),[1]);
assert.deepEqual(stays.filter(s=>context.operationMatches(s,'arrivals','2026-12-11')).map(s=>s.id),[1]);
assert.deepEqual(stays.filter(s=>context.operationMatches(s,'departures','2026-12-11')).map(s=>s.id),[2]);
for(const [mode,value,field,ids] of [['year','2026','start',[1,2,3]],['month','2026-12','start',[1,2]],['day','2026-12-11','start',[1]],['month','2026-12','end',[1,2,3]]])assert.deepEqual(stays.filter(s=>context.financeMatches(s,context.financeBounds(mode,value),field)).map(s=>s.id),ids);
assert.equal(context.financeBounds('month','2024-02').to,'2024-02-29');assert.equal(context.financeBounds('month','2026-02').to,'2026-02-28');assert.equal(context.financeBounds('month','').invalid,true);
console.log('OK: filtros operacionais e periodos diario/mensal/anual, referencia de entrada/saida e ano bissexto');

const scoped=[{id:11,owner:'Ana',dog_id:1},{id:12,owner:'Ana',dog_id:2},{id:13,owner:'Bruno',dog_id:3}];
assert.deepEqual(scoped.filter(s=>context.stayMatches(s,'Ana','','')).map(s=>s.id),[11,12]);
assert.deepEqual(scoped.filter(s=>context.stayMatches(s,'Ana','1','11')).map(s=>s.id),[11]);
assert.deepEqual(scoped.filter(s=>context.stayMatches(s,'Bruno','1','11')).map(s=>s.id),[]);
console.log('OK: filtros combinados por tutor, cao e estadia');

const balances=[{id:2,start:'2026-12-11T06:00',due_cents:7000},{id:1,start:'2026-12-10T06:00',due_cents:7000}];
const allocations=n=>JSON.parse(JSON.stringify(context.allocatePayment(balances,n)));
assert.deepEqual(allocations(14000),[{stay_id:1,amount:'70.00'},{stay_id:2,amount:'70.00'}]);
assert.deepEqual(allocations(9000),[{stay_id:1,amount:'70.00'},{stay_id:2,amount:'20.00'}]);
assert.deepEqual(allocations(1),[{stay_id:1,amount:'0.01'}]);
for(const invalid of [0,-1,14001,NaN,1.1])assert.throws(()=>context.allocatePayment(balances,invalid));
console.log('OK: recebimento unico total/parcial, ordem cronologica, centavos e limites');
