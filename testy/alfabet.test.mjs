import {test} from 'node:test';
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
// Browser uses an import map for the vendored Three.js; map the same dependency in Node tests.
registerHooks({resolve(specifier,context,next){
  return specifier==='three'?{url:new URL('../moduly/alfabet/vendor/three.module.min.js',import.meta.url).href,shortCircuit:true}:next(specifier,context);
}});
const {POZY}=await import('../moduly/alfabet/pozy.mjs');
const {podzielTekst,przygotujSlowa,czyZnakWRuchu}=await import('../moduly/alfabet/literowanie.mjs');

test('39 pozycji alfabetu i polskie znaki',()=>{
  assert.equal(Object.keys(POZY).length,39);
  assert.deepEqual(podzielTekst('Łucja'),[['Ł','U','C','J','A']]);
  assert.throws(()=>podzielTekst('Łucja,'));
});
test('dwuznaki, przerwy i powtórzenia',()=>{
  assert.deepEqual(podzielTekst('Cześć - RZ SZ CH'),[['CZ','E','Ś','Ć'],['RZ'],['SZ'],['CH']]);
  assert.deepEqual(podzielTekst('Anna'),[['A','N','N','A']]);
  assert.throws(()=>podzielTekst('A1'));
  assert.throws(()=>podzielTekst(''));
});
test('wszystkie pozy i przejścia mają skończone wartości',()=>{
  const letters=Object.keys(POZY),timeline=przygotujSlowa([letters]);
  assert.equal(timeline.tokens.length,39);assert(timeline.length>0);
  for(let i=0;i<letters.length;i++){
    assert(timeline.ends[i]>timeline.starts[i]);
    for(const time of [timeline.starts[i],(timeline.starts[i]+timeline.ends[i])/2,timeline.ends[i]-.001]){
      const {frame,index}=timeline.at(time);assert.equal(index,i);assert(frame.wrist.toArray().every(Number.isFinite));
      assert(frame.offset.every(Number.isFinite));assert(frame.focusOffset.every(Number.isFinite));
    }
  }
  assert(czyZnakWRuchu('Ł'));assert(!czyZnakWRuchu('A'));
});

test('pionowa dłoń w widoku z przodu; pełna orientacja znaku pozostaje zachowana',async()=>{
  const {makeTransition}=await import('../moduly/alfabet/silnik.mjs');
  const {Vector3}=await import('../moduly/alfabet/vendor/three.module.min.js');
  for(const from of Object.values(POZY))for(const to of Object.values(POZY)){
    for(const t of [0,.25,.5,.75,1]){
      const frame=makeTransition(from,to)(t);
      assert(Math.abs(new Vector3(0,1,0).applyQuaternion(frame.frontWrist).x)<1e-8);
    }
  }
  const n=makeTransition(POZY.N,POZY.N)(0);
  assert(n.wrist.angleTo(n.frontWrist)>1);
});
test('czytelne, płynne odróżnienie dwóch N w słowie ANNA',()=>{
  const timeline=przygotujSlowa(podzielTekst('Anna'));
  const start=timeline.ends[1],end=timeline.starts[2];
  const at=p=>timeline.at(start+(end-start)*p).frame;
  assert(end-start===320);
  assert(Math.abs(at(.3).offset[0])>.8 && Math.abs(at(.7).offset[0])>.8);
  assert(at(.3).offset[0]*at(.7).offset[0]<0);
  assert(Math.abs(at(0).offset[0])<1e-8&& Math.abs(at(1).offset[0])<1e-8);
});
