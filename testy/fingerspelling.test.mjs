import {test} from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import {registerHooks} from 'node:module';
registerHooks({resolve(specifier,context,next){return specifier==='three'?{url:new URL('../moduly/alfabet/vendor/three.module.min.js',import.meta.url).href,shortCircuit:true}:next(specifier,context);}});
const original=globalThis.fetch;globalThis.fetch=(url,...args)=>typeof url==='object'&&url.protocol==='file:'?readFile(url).then(data=>new Response(data)):original(url,...args);
const {spellingClip}=await import('../moduly/szkielet/wspolne/fingerspelling.mjs');
const {sample,joints,bones,digits,sub,handViolation,restFrame}=await import('../moduly/szkielet/wspolne/core.mjs');
const {POZY}=await import('../moduly/alfabet/pozy.mjs');
test('alfabet na szkielecie: wszystkie 39 znaków, stałe kości, dłonie przed ciałem',async()=>{
 for(const letter of Object.keys(POZY)){
  const clip=await spellingClip(letter);
  assert.equal(clip.spelling.letters[0],letter);
  assert.deepEqual(clip.frames[0],restFrame(0));
  assert.equal(clip.frames.at(-1).boundary,'arms-down');
  for(let t=0;t<=clip.frames.at(-1).t;t+=1/60){
    const p=joints(sample(clip.frames,t));assert(handViolation(p)<.0001,letter+' '+t);
    for(const b of [...bones,...digits])assert(Math.abs(Math.hypot(...sub(p[b.id],p[b.parent]))-Math.hypot(...b.rest))<1e-7,letter);
  }
 }
});
test('nieznane słowo, powtórzenie, dwuznak i cyfra',async()=>{
 const clip=await spellingClip('Anna');assert.deepEqual(clip.spelling.letters,['A','N','N','A']);
 assert.equal(clip.spelling.letterAt(.4),'A');
 assert.deepEqual((await spellingClip('CZ')).spelling.letters,['CZ']);
 assert((await spellingClip('Q')).spelling.both);
 assert.deepEqual((await spellingClip('2')).spelling.letters,['D','W','A']);
});

test('literowanie ogranicza zgięcie nadgarstka i gwałtowne obroty także między klatkami',async()=>{
 const {dot,rotate}=await import('../moduly/szkielet/wspolne/core.mjs');
 const rad=180/Math.PI,clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x));
 const words=[...Object.keys(POZY),'PRZECZYTAM','ANNA','MATEUSZ','MNUAM','QX','AXQNB','XQA','MQUX','QAZB','AQA'];
 let maxBend=0,maxVelocity=0;
 for(const word of words){
  const clip=await spellingClip(word);let prev;
  for(let t=0;t<=clip.frames.at(-1).t;t+=1/60){
   const frame=sample(clip.frames,t);
   for(const side of ['R','L']){
    const q=frame.rotations['hand'+side];
    const bend=Math.acos(clamp(dot(rotate([0,1,0],q),frame.directions['wrist'+side]),-1,1))*rad;
    maxBend=Math.max(maxBend,bend);
    if(prev){const speed=2*Math.acos(clamp(Math.abs(dot(q,prev.rotations['hand'+side])),0,1))*rad*60;maxVelocity=Math.max(maxVelocity,speed);}
   }
   prev=frame;
  }
 }
 assert(maxBend<51,`zgięcie ${maxBend.toFixed(1)}°`);
 assert(maxVelocity<370,`prędkość ${maxVelocity.toFixed(1)}°/s`);
 console.log(`Maksymalne zgięcie ${maxBend.toFixed(1)}°, prędkość ${maxVelocity.toFixed(1)}°/s (39 znaków i sekwencje, 60 Hz).`);
});
