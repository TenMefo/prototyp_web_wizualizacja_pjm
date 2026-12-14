import {test} from 'node:test';import assert from 'node:assert/strict';
import {prepareRequest,resolveLexical,fallbackPlan,lexicalPayload} from '../moduly/llm/plan.mjs';
const catalog=[{id:'greeting',word:'DZIEŃ DOBRY'},{id:'hello',word:'CZEŚĆ'},{id:'no',word:'NIE'},{id:'read',word:'CZYTAĆ'},{id:'book',word:'KSIĄŻKA'},{id:'coffee',word:'Kawa'},{id:'like',word:'LUBIĆ'},{id:'other',word:'CZYSTY'}];
const req=(text,segments)=>prepareRequest({text,catalog,segments});
const part=(text,exact=null)=>({text,exact});
test('znane i nieznane fragmenty mają bezpieczne, pełne pokrycie',()=>{
 const r=req('siema, nie Mateusz', [part('siema'),part('nie','no'),part('Mateusz')]);
 assert.deepEqual(fallbackPlan(r),[{sources:[0],id:'greeting'},{sources:[1],id:'no'},{sources:[2],id:null}]);
 const raw={steps:[{source:2,alternatives:['CZEŚĆ']},{source:1,alternatives:['XYZ']},{source:3,alternatives:['CZYTAĆ']}]};
 assert.deepEqual(resolveLexical(raw,r).steps,[{sources:[1],id:'no'},{sources:[0],id:'greeting'},{sources:[2],id:null}]);
 const bad={steps:[{source:2,alternatives:['CZEŚĆ']},{source:2,alternatives:['NIE']},{source:99,alternatives:['CZEŚĆ']}]};
 assert.deepEqual(resolveLexical(bad,r).steps,fallbackPlan(r));
 assert.equal(lexicalPayload(r,'test').response_format.type,'json_schema');
});
test('polska fleksja i prosta rama czasu w propozycji kolejności PJM',()=>{
 const r=req('czytam książkę jutro',[part('czytam'),part('książkę'),part('jutro')]);
 const raw={steps:[{source:1,alternatives:['czytać','czysty']},{source:2,alternatives:['książka']},{source:3,alternatives:[]}]};
 assert.deepEqual(resolveLexical(raw,r).steps,[{sources:[2],id:null},{sources:[0],id:'read'},{sources:[1],id:'book'}]);
 const c=req('lubię kawę',[part('lubię'),part('kawę')]);
 assert.deepEqual(resolveLexical({steps:[{source:1,alternatives:['lubić']},{source:2,alternatives:['kawę']}]},c).steps,[{sources:[0],id:'like'},{sources:[1],id:'coffee'}]);
});
test('nie można wymyślić gestu ani bez weryfikacji podstawić luźnego skojarzenia',()=>{
 const r=req('nie 5 xyzabc', [part('nie'),part('5'),part('xyzabc')]);
 const raw={steps:[{source:1,alternatives:['czytać']},{source:2,alternatives:['kawa']},{source:3,alternatives:['CZYSTY','nieistniejący']}]};
 const result=resolveLexical(raw,r);assert(result.steps.every(s=>s.id===null));
 assert.deepEqual(result.uncertain,[{source:2,text:'xyzabc',word:'CZYSTY',id:'other'}]);
});

test('odmiana czasownika dokonanego i bezpieczny zamiennik aspektowy',()=>{
 const r=req('przeczytam książkę',[part('przeczytam'),part('książkę')]);
 const raw={steps:[{source:1,alternatives:['przeczytać']},{source:2,alternatives:['książka']}]};
 assert.deepEqual(resolveLexical(raw,r).steps,[{sources:[0],id:'read'},{sources:[1],id:'book'}]);
 assert.equal(fallbackPlan(r)[0].id,'read');
 const withExact=prepareRequest({text:'przeczytałem',catalog:[...catalog,{id:'read-complete',word:'PRZECZYTAĆ'}],segments:[part('przeczytałem')]});
 assert.equal(resolveLexical({steps:[{source:1,alternatives:['czytać']}]},withExact).steps[0].id,'read-complete');
 const unrelated=req('odczytam',[part('odczytam')]);
 assert.equal(fallbackPlan(unrelated)[0].id,null);
 assert(lexicalPayload(r,'test').messages[1].content.includes('CZYTAĆ'));
});

test('zamiennik całego wyrażenia ma pierwszeństwo przed pojedynczymi słowami',async()=>{
 const {groupExpressions,expandExpressionPlan}=await import('../moduly/llm/plan.mjs');
 const c=[...catalog,{id:'ache',word:'BÓL'},{id:'head',word:'GŁOWA'},{id:'headache',word:'BÓL GŁOWY'}];
 const r=groupExpressions(prepareRequest({text:'boli głowa',catalog:c,segments:[part('boli'),part('głowa','head')]}));
 assert.equal(r.segments.length,1);assert.equal(r.segments[0].exact,11);
 assert.deepEqual(expandExpressionPlan(fallbackPlan(r),r),[{sources:[0,1],id:'headache'}]);
 const r2=groupExpressions(prepareRequest({text:'mam ból głowy',catalog:c,segments:[part('mam'),part('ból głowy','headache')]}));
 assert.deepEqual(expandExpressionPlan(fallbackPlan(r2),r2),[{sources:[0,1],id:'headache'}]);
});
