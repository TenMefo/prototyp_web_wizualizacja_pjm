/** LM Studio runs on loopback only. We use the local model, never a cloud API. */
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {homedir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {existsSync} from 'node:fs';
import {prepareRequest,fallbackPlan,lexicalPayload,resolveLexical,verificationPayload,groupExpressions,expandExpressionPlan} from './plan.mjs';
const exec=promisify(execFile);
const modelId='migaj-qwen3-4b',modelKey='qwen3-4b',modelRepo='Qwen/Qwen3-4B-GGUF';
const port=Number(process.env.MIGAJ_LLM_PORT??12346),origin=`http://127.0.0.1:${port}`;
const cli=process.env.MIGAJ_LMS||join(homedir(),'.lmstudio/bin/lms');
const file=fileURLToPath(new URL('./modele/Qwen3-4B-Q4_K_M.gguf',import.meta.url));
async function run(args,timeout=90000){return (await exec(cli,args,{timeout,maxBuffer:1024*1024})).stdout;}
async function modelReady(){
  try{const r=await fetch(origin+'/v1/models',{signal:AbortSignal.timeout(2500)});if(!r.ok)return false;return (await r.json()).data?.some(m=>m.id===modelId)??false;}catch{return false;}
}
let opening=null;
export async function ensureModel(){
  if(await modelReady())return;
  if(opening)return opening;
  opening=(async()=>{
    if(!existsSync(file))throw Error('Brak lokalnych wag Qwen3.');
    if(!existsSync(cli)&&!process.env.MIGAJ_LMS)throw Error('Brak LM Studio CLI.');
    const loaded=await run(['ps','--json']).catch(()=> '');
    if(!loaded.includes(modelId)){
      const available=await run(['ls','--json']).catch(()=> '');
      if(!available.toLowerCase().includes('qwen3-4b')){
        await run(['import',file,'--symbolic-link','--user-repo',modelRepo,'--yes']);
      }
      await run(['load',modelKey,'--identifier',modelId,'--context-length','12288','--gpu','max','--yes'],120000);
    }
    if(!await modelReady()){
      await run(['server','start','--port',String(port),'--bind','127.0.0.1']);
    }
    for(let i=0;i<20;i++){if(await modelReady())return;await new Promise(r=>setTimeout(r,300));}
    throw Error('Lokalny model nie odpowiada przez API.');
  })().finally(()=>{opening=null;});
  return opening;
}
async function complete(payload){
  const response=await fetch(origin+'/v1/chat/completions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(90000)});
  if(!response.ok)throw Error('Lokalne API zwróciło błąd '+response.status);
  const data=await response.json(),content=data.choices?.[0]?.message?.content;
  if(typeof content!=='string')throw Error('Brak wyniku modelu.');
  return JSON.parse(content.replace(/<think>[\s\S]*?<\/think>/g,'').replace(/^\s*```(?:json)?\s*|\s*```\s*$/g,'').trim());
}
export async function planText(payload){
  const request=groupExpressions(prepareRequest(payload));
  if(request.segments.length===1&&request.segments[0].exact)return {engine:'dictionary',steps:expandExpressionPlan(fallbackPlan(request),request)};
  try{
    await ensureModel();
    const raw=await complete(lexicalPayload(request,modelId));
    const {steps,uncertain}=resolveLexical(raw,request);
    if(uncertain.length){
      try{
        const verified=await complete(verificationPayload(request,uncertain,modelId));
        const accepted=new Set(Array.isArray(verified.accepted)?verified.accepted:[]);
        for(const option of uncertain)if(accepted.has(option.source))steps.find(step=>step.sources[0]===option.source).id=option.id;
      }catch(error){console.warn('Migaj: niepewne synonimy pominięto:',error.message);}
    }
    return {engine:'llm',model:'Qwen3 4B',steps:expandExpressionPlan(steps,request)};
  }catch(error){
    console.warn('Migaj: plan lokalny niedostępny, użyto słownika/literowania:',error.message);
    return {engine:'fallback',steps:expandExpressionPlan(fallbackPlan(request),request)};
  }
}
if(process.argv[1]&&fileURLToPath(import.meta.url)===resolve(process.argv[1])){
  ensureModel().then(()=>console.log('Migaj: lokalny Qwen3 gotowy.')).catch(error=>{console.error(error.message);process.exitCode=1;});
}
