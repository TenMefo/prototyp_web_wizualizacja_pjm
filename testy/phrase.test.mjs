import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const fetchOriginal=globalThis.fetch;
globalThis.fetch=(url,...args)=>typeof url==='object'&&url.protocol==='file:'?readFile(url).then(data=>new Response(data)):fetchOriginal(url,...args);
const {resolveSentence}=await import('../moduly/szkielet/wspolne/core.mjs');
const clips=[{word:'DZIEŃ DOBRY',id:'long'}, {word:'DZIEŃ',id:'short'}, {word:'DOBRY',id:'short2'}, {word:'CZEŚĆ',id:'hi'}, {word:'PJM',aliases:['polski język migowy'],id:'pjm'}];
test('całe zwroty, brakujące słowa oraz zakresy oryginalnego tekstu',()=>{
 const input='  Dzień dobry, nieznane! CZEŚĆ';
 const result=resolveSentence(input,clips);
 assert.deepEqual(result.map(x=>[input.slice(x.start,x.end),x.clip?.id??null]),[['Dzień dobry','long'],['nieznane',null],['CZEŚĆ','hi']]);
});
test('zwroty wielowyrazowe dopasowane przez alias i całe zdanie',()=>{
 const input='polski język migowy dzień dobry';
 assert.deepEqual(resolveSentence(input,clips).map(x=>[input.slice(x.start,x.end),x.clip.id]),[['polski język migowy','pjm'],['dzień dobry','long']]);
 const context=[{word:'A B',id:1},{word:'A',id:2},{word:'B C',id:3}];
 assert.deepEqual(resolveSentence('A B C',context).map(x=>x.clip.id),[2,3]);
});
