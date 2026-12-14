import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createMigajServer} from '../serwer.mjs';

test('wspólny serwer: moduły, bezpieczne ścieżki prywatnych danych',async()=>{
  const server=createMigajServer();await new Promise((resolve,reject)=>server.listen(0,'127.0.0.1',resolve).on('error',reject));
  try{
    const base='http://127.0.0.1:'+server.address().port;
    for(const route of ['/','/odtwarzacz/','/edytor/','/alfabet/','/przygotowanie/','/alfabet/dlon.json','/alfabet/vendor/three.module.min.js','/wspolne/szkielet.json']){
      const response=await fetch(base+route);assert.equal(response.status,200,route);await response.arrayBuffer();
    }
    for(const route of ['/dane/zrodla/Migaj/','/dane/pomiary/01.json.gz','/dane/migracja.json','/.git/config','/moduly/przygotowanie/app.py','/alfabet/referencje/','/biblioteka/../package.json','/moduly/llm/modele/Qwen3-4B-Q4_K_M.gguf']){
      const response=await fetch(base+route);assert.equal(response.status,404,route);await response.text();
    }
    assert.equal((await fetch(base+'/alfabet/',{method:'POST'})).status,405);
    for(const route of ['/wspolne/theme.css','/wspolne/avatar.mjs','/wspolne/fingerspelling.mjs','/wspolne/vendor/vrm.mjs','/modele/HairSample_Male.vrm']){
      const response=await fetch(base+route,{method:'HEAD'});assert.equal(response.status,200,route);
    }
    const payload={text:'Cześć',catalog:[{word:'CZEŚĆ',id:'hi'}],segments:[{text:'Cześć',exact:'hi'}]};
    const request={method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)};
    const exact=await fetch(base+'/api/plan',request);assert.equal(exact.status,200);assert.deepEqual(await exact.json(),{engine:'dictionary',steps:[{sources:[0],id:'hi'}]});
    const phrase={text:'boli głowa',catalog:[{word:'BÓL',id:'bol'},{word:'GŁOWA',id:'glowa'},{word:'BÓL GŁOWY',id:'bol-glowy'}],segments:[{text:'boli',exact:null},{text:'głowa',exact:'glowa'}]};
    const grouped=await fetch(base+'/api/plan',{...request,body:JSON.stringify(phrase)});
    assert.deepEqual(await grouped.json(),{engine:'dictionary',steps:[{sources:[0,1],id:'bol-glowy'}]});
    const cross=await fetch(base+'/api/plan',{...request,headers:{...request.headers,Origin:'https://example.com'}});assert.equal(cross.status,403);
    const health=await (await fetch(base+'/health')).json();assert.equal(health.project,'migaj-repo');
  }finally{await new Promise(resolve=>server.close(resolve));}
});
