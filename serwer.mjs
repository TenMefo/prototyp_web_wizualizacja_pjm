import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {extname,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {planText} from './moduly/llm/runtime.mjs';
import {activeLibrary as library} from './skrypty/active-library.mjs';

const root = new URL('./', import.meta.url);
const skeleton = new URL('moduly/szkielet/',root);
const alphabet = new URL('moduly/alfabet/',root);
const sources = new Map([
  ...['index.html','odtwarzacz/index.html','odtwarzacz/player.mjs','edytor/index.html','edytor/editor.mjs',
      'wspolne/core.mjs','wspolne/canvas.mjs','wspolne/style.css','wspolne/theme.css','wspolne/szkielet.json','wspolne/avatar.mjs','wspolne/fingerspelling.mjs','wspolne/vendor/vrm.mjs','modele/HairSample_Male.vrm'].map(p=>[p,new URL(p,skeleton)]),
  ...['index.html','styl.css','aplikacja.mjs','silnik.mjs','pozy.mjs','choreografia.mjs','literowanie.mjs','model-dloni.mjs','dlon.json',
      'vendor/three.module.min.js','vendor/three.core.min.js','vendor/OutlineEffect.js','vendor/LICENSE'].map(p=>['alfabet/'+p,new URL(p,alphabet)]),
  ['przygotowanie/index.html',new URL('moduly/przygotowanie/index.html',root)]
]);
const redirects = new Map([['/odtwarzacz','/odtwarzacz/'],['/edytor','/edytor/'],['/alfabet','/alfabet/'],
  ['/przygotowanie','/przygotowanie/'],['/szkielet','/odtwarzacz/'],['/szkielet/','/odtwarzacz/'],
  ['/Silnik_animacji','/alfabet/'],['/Silnik_animacji/','/alfabet/']]);
const mime = {'.html':'text/html','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.json':'application/json','.vrm':'model/gltf-binary'};
const headers = {'Cache-Control':'no-cache','X-Content-Type-Options':'nosniff'};

export function createMigajServer(){
  return createServer(async(req,res)=>{
    const send=(status,type,body)=>{res.writeHead(status,{...headers,'Content-Type':type+'; charset=utf-8'});res.end(req.method==='HEAD'?undefined:body);};
    try{
      const pathname=new URL(req.url,'http://127.0.0.1').pathname;
      // This endpoint only accepts JSON from the local web application. No input
      // is sent to any remote service; the planner talks to loopback LM Studio.
      if(pathname==='/api/plan'&&req.method==='POST'){
        const origin=req.headers.origin;
        if(origin && origin!==`http://${req.headers.host}`){send(403,'application/json',JSON.stringify({error:'Niedozwolone źródło.'}));return;}
        if(!req.headers['content-type']?.startsWith('application/json')){send(415,'application/json',JSON.stringify({error:'Wymagany JSON.'}));return;}
        let length=0;const chunks=[];
        for await(const chunk of req){length+=chunk.length;if(length>256*1024){send(413,'application/json',JSON.stringify({error:'Dane są za duże.'}));return;}chunks.push(chunk);}
        try{const value=await planText(JSON.parse(Buffer.concat(chunks).toString('utf8')));send(200,'application/json',JSON.stringify(value));}catch{send(400,'application/json',JSON.stringify({error:'Nieprawidłowy plan wejściowy.'}));}return;
      }
      if(!['GET','HEAD'].includes(req.method)){res.writeHead(405,{...headers,Allow:'GET, HEAD'}).end();return;}
      if(pathname==='/health'){send(200,'application/json',JSON.stringify({project:'migaj-repo',status:'ok'}));return;}
      if(redirects.has(pathname)){res.writeHead(302,{...headers,Location:redirects.get(pathname)}).end();return;}
      let route=pathname.slice(1);if(!route||route.endsWith('/'))route+='index.html';
      let file=sources.get(route);
      if(!file && /^biblioteka\/(index|l[0-9]{2}-[0-9]{3}-[0-9]{2}-[a-z0-9-]+)\.json$/.test(route)){
        file=new URL(route.slice('biblioteka/'.length),library);
      }
      if(!file){send(404,'text/plain','Brak pliku.');return;}
      send(200,mime[extname(file.pathname)]??'text/plain',await readFile(file));
    }catch(error){send(error.code==='ENOENT'?404:500,'text/plain','Błąd odczytu.');}
  });
}
if(process.argv[1] && fileURLToPath(import.meta.url)===resolve(process.argv[1])){
  const server=createMigajServer();
  server.on('error',error=>{console.error(error.message);process.exitCode=1;});
  server.listen(Number(process.env.PORT??5180),'127.0.0.1',()=>{
    const base='http://127.0.0.1:'+server.address().port;
    console.log(`Migaj / Repo → ${base}/\n  Gesty: ${base}/odtwarzacz/\n  Edytor: ${base}/edytor/\n  Alfabet: ${base}/alfabet/`);
  });
}
