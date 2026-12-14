import {neutral,sample,restFrame,resolveSentence,library,storeClip,deleteClip,readClip,norm,axisRotation,getCatalog,loadLibraryClip,terms} from '../wspolne/core.mjs';
import {view} from '../wspolne/canvas.mjs';
import {bindAvatarMode,loadAvatar,getAvatar} from '../wspolne/avatar.mjs';
import {spellingClip} from '../wspolne/fingerspelling.mjs';
const $=id=>document.getElementById(id);
const viewport=view($('canvas')),profile=view($('sideCanvas'),'side');
let time=0,total=0,running=false,last=0;
let timeline=[],current=neutral(),active=-1,tokens=[],currentSpelling=null,planning=null,analyzed=null;
let catalog={clips:[],stats:{}},limit=45,request=0,expanded=false,catalogReady=false;
const styleTime=t=>t.toFixed(2).replace('.',',')+' s';
const normalized=s=>terms(s).join(' ');
function status(message,error=false){
  $('status').textContent=message;
  $('status').classList.toggle('error',error);
}
function records(){
  const local=library();const ids=new Set(local.map(c=>c.id));
  return [...local.map(clip=>({...clip,personal:true,score:2})),...catalog.clips.filter(c=>!ids.has(c.id))];
}
function qualityLabel(clip){
  if(clip.personal)return 'Zapis lokalny';
  if(clip.labelSource==='description')return 'Nazwa z opisu - czas oszacowany';
  if(clip.labelSource==='unlabelled')return 'Bez potwierdzonej nazwy';
  return clip.status==='prepared'?'Dobry pomiar techniczny':'Do korekty pomiaru';
}
const byQuality=(a,b)=>Number(!!b.personal)-Number(!!a.personal)||Number(b.status==='prepared')-Number(a.status==='prepared')||(b.score??0)-(a.score??0);
function preferredRecords(){
  const groups=new Map();
  for(const clip of records()){
    const key=normalized(clip.word);
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(clip);
  }
  return [...groups.values()].map(items=>{
    items.sort(byQuality);
    return {...items[0],aliases:[...new Set(items.flatMap(clip=>clip.aliases??[]))]};
  });
}
const planPhrase=()=>resolveSentence($('phrase').value,preferredRecords().sort(byQuality));
function syncPhraseScroll(){
  $('phraseMirror').scrollTop=$('phrase').scrollTop;
  $('phraseMirror').scrollLeft=$('phrase').scrollLeft;
}
function refreshPhrase(){
  const input=$('phrase').value,mirror=$('phraseMirror'),analysis=$('phraseAnalysis');
  mirror.replaceChildren();
  const resolved=analyzed?.text===input;
  const plan=resolved?analyzed.items:catalogReady?planPhrase():[];
  let end=0;
  for(const item of plan){
    mirror.append(document.createTextNode(input.slice(end,item.start)));
    const span=document.createElement('span');span.className=item.clip?(item.sourceText&&normalized(item.sourceText)!==normalized(item.label)?'phrase-substitute':'phrase-known'):'phrase-unknown';
    span.textContent=input.slice(item.start,item.end);
    mirror.append(span);end=item.end;
  }
  mirror.append(document.createTextNode(input.slice(end)+(input.endsWith('\n')?'\u200b':'')));
  // The mirror uses exactly the textarea's content width, even with a scrollbar.
  mirror.style.right=Math.max(0,$('phrase').offsetWidth-$('phrase').clientWidth-2)+'px';
  syncPhraseScroll();
  analysis.hidden=!input.trim();
  if(!input.trim())return;
  if(!catalogReady){analysis.textContent='Sprawdzanie dostępności gestów…';return;}
  if(!plan.length){analysis.textContent='Wpisz przynajmniej jedno słowo.';return;}
  const recognized=plan.filter(item=>item.clip).length,missing=plan.length-recognized;
  analysis.replaceChildren();
  const good=document.createElement('span');good.className='phrase-known';good.textContent='Rozpoznane: '+recognized;
  const bad=document.createElement('span');bad.className='phrase-unknown';bad.textContent='Brakujące: '+missing;
  analysis.append(good,document.createTextNode(' / '),bad);
  if(resolved){const changed=plan.filter(item=>item.clip&&normalized(item.sourceText)!==normalized(item.label)).length;bad.textContent='Literowanie: '+missing;if(changed){const substitute=document.createElement('span');substitute.className='phrase-substitute';substitute.textContent='Zamienniki: '+changed;analysis.append(document.createTextNode(' / '),substitute);}}
}
function clipActions(clip){
  const tools=document.createElement('div');tools.className='row';
  const play=document.createElement('button');play.textContent='Graj';play.setAttribute('aria-label','Odtwórz '+clip.word);
  play.onclick=()=>load([{label:clip.word,clip}]);
  const edit=document.createElement('a');edit.href='../edytor/?clip='+encodeURIComponent(clip.id);edit.textContent='Edytuj';
  tools.append(play,edit);
  if(clip.personal){
    const remove=document.createElement('button');remove.textContent='Usuń';
    remove.setAttribute('aria-label','Usuń '+clip.word+' z biblioteki');remove.onclick=()=>{deleteClip(clip.id);refresh();};
    tools.append(remove);
  }
  return tools;
}
function refresh(){
  $('library').replaceChildren();
  const query=normalized($('search').value),all=preferredRecords();
  const visible=Boolean(query)||expanded;
  $('library').hidden=!visible;
  $('showLibrary').textContent=expanded&&!query?'Ukryj listę gestów':'Wyświetl wszystkie dostępne gesty';
  $('showLibrary').setAttribute('aria-expanded',String(expanded&&!query));
  $('search').setAttribute('aria-expanded',String(Boolean(query)));
  $('more').hidden=true;
  const results=all.filter(clip=>!query||[clip.word,...(clip.aliases??[])].some(name=>normalized(name).includes(query)));
  const priority=clip=>normalized(clip.word)===query?0:normalized(clip.word).startsWith(query)?1:2;
  results.sort((a,b)=>priority(a)-priority(b)||(!query?Number(!!b.personal)-Number(!!a.personal):0)||a.word.localeCompare(b.word,'pl'));
  $('catalogInfo').textContent=catalogReady?'Liczba słów i wyrażeń: '+all.length:'Wczytywanie katalogu…';
  refreshPhrase();
  if(!visible)return;
  if(!results.length){
    const text=document.createElement('p');text.className='status';
    text.textContent=all.length?'Brak gestów pasujących do wyszukiwania.':'Dodaj gest przygotowany w Pythonie lub zapisany w edytorze.';
    $('library').append(text);
  }
  for(const clip of results.slice(0,limit)){
    const row=document.createElement('div');row.className='clip';
    const label=document.createElement('div');label.className='label';label.textContent=clip.word;
    row.append(label,clipActions(clip));
    $('library').append(row);
  }
  $('more').hidden=results.length<=limit;
}
async function refreshCatalog(){
  catalog=await getCatalog();catalogReady=true;refresh();
}
function drawPose(){
  const focus=currentSpelling?(currentSpelling.both?'signingHands':'signingR'):$('focus').value;
  const mode=currentSpelling&&getAvatar()?'model':$('avatarMode').value;
  $('views').dataset.focus=focus;$('views').dataset.mode=mode;
  viewport.draw(current,{focus,mode});
  if($('angle').value==='both')profile.draw(current,{focus,mode});
}
function showSubtitle(item,localTime){
  const subtitle=$('subtitle');subtitle.hidden=!item;
  if(!item){subtitle.replaceChildren();return;}
  const spelled=item.clip.spelling,main=spelled?(spelled.unsupported?'Brak znaku':`Literowanie: ${spelled.text}`):item.label;
  const detail=spelled?(spelled.unsupported?spelled.text:`Litera: ${spelled.letterAt(localTime)}`):item.sourceText&&normalized(item.sourceText)!==normalized(item.label)?'Tekst: '+item.sourceText:'';
  const signature=main+'\n'+detail;
  if(subtitle.dataset.signature!==signature||!subtitle.childNodes.length){
    subtitle.dataset.signature=signature;subtitle.replaceChildren();
    const text=document.createElement('strong');text.textContent=main;subtitle.append(text);
    if(detail){const sub=document.createElement('small');sub.textContent=detail;subtitle.append(sub);}
  }
}
function redraw(){
  if(!timeline.length){currentSpelling=null;showSubtitle(null);drawPose();return;}
  const index=timeline.findIndex(item=>time<item.end);
  const item=timeline[index===-1?timeline.length-1:index],localTime=time-item.start;
  current=sample(item.clip.frames,localTime);
  currentSpelling=item.clip.spelling&&!item.clip.spelling.unsupported?item.clip.spelling:null;
  drawPose();showSubtitle(item,localTime);
  $('seek').value=String(time);$('time').textContent=styleTime(time)+' / '+styleTime(total);
  if(active!==item.index){
    tokens[active]?.classList.remove('active');active=item.index;tokens[active]?.classList.add('active');
    $('now').textContent=item.clip.spelling?'Literowanie: '+item.label:item.label;
    const source=item.clip.source,q=item.clip.motionQuality;
    $('motionInfo').textContent=item.clip.spelling?
      (item.clip.spelling.unsupported?'Nieobsługiwany znak alfabetu.':(getAvatar()?'Alfabet palcowy - automatyczny kadr dłoni':'Alfabet palcowy - podgląd szkieletu, model 3D niedostępny')):source?.lesson?
      [qualityLabel({...item.clip,status:item.clip.qualityStatus,labelSource:source.labelSource}),
       'Lekcja '+source.lesson,'wariant '+source.variant,
       q?'Pomiar aktywnych dłoni '+Math.round(q.activeHandsMeasured*100)+'%':null,
       'Ocena PJM: robocza'].filter(Boolean).join(' - '):
      source?.file?'Źródło: '+source.file:'';
  }
}
function toggle(value){
  running=value;$('play').textContent=value?'Pauza':'Odtwórz';last=performance.now();
}
function cancelPlanning(){
  if(planning){planning.abort();planning=null;$('sequence').disabled=false;}
}
async function load(items,{keepPlanner=false}={}){
  cancelPlanning();if(!keepPlanner)$('plannerInfo').textContent='';
  const ownRequest=++request;
  toggle(false);time=0;total=0;timeline=[];active=-1;currentSpelling=null;current=neutral();
  $('play').disabled=true;$('motionInfo').textContent='';$('tokens').replaceChildren();showSubtitle(null);drawPose();
  tokens=items.map(item=>{
    const token=document.createElement('li');token.textContent=item.label;
    if(!item.clip){token.className='spelling';token.title='Literowanie alfabetem palcowym';}
    else if(item.sourceText&&normalized(item.sourceText)!==normalized(item.label)){token.className='substitute';token.title='Odpowiednik: '+item.sourceText;}
    $('tokens').append(token);return token;
  });
  if(!items.length){
    $('seek').max='0';$('seek').value='0';$('time').textContent='0,00 s';$('now').textContent='Podgląd szkieletu';redraw();
    status('Wpisz słowo lub zdanie.',true);return;
  }
  const needsSpelling=items.some(item=>!item.clip);status(needsSpelling?'Przygotowanie gestów i literowania…':'Wczytywanie animacji…');
  if(needsSpelling){
    try{await loadAvatar();}catch(error){console.warn('Model dla literowania:',error.message);}
    if(ownRequest!==request)return;
  }
  try{
    const tasks=new Map();
    for(const {clip} of items){if(clip&&!clip.frames&&!tasks.has(clip.id))tasks.set(clip.id,loadLibraryClip(clip.id));}
    const spellings=new Map();
    async function hydrate(item){
      if(item.clip)return {...item,clip:item.clip.frames?item.clip:await tasks.get(item.clip.id)};
      const text=item.sourceText??item.label;
      if(!spellings.has(text))spellings.set(text,spellingClip(text).catch(error=>{
        console.warn('Literowanie:',error.message);
        return {word:text,frames:[restFrame(0),restFrame(1.2)],spelling:{text,unsupported:true,letterAt:()=>''}};
      }));
      return {...item,clip:await spellings.get(text)};
    }
    const hydrated=await Promise.all(items.map(hydrate));
    if(ownRequest!==request)return;
    hydrated.forEach((item,index)=>{const start=total;total+=item.clip.frames.at(-1).t;timeline.push({...item,index,start,end:total});});
    $('play').disabled=false;$('seek').max=String(total);status('');redraw();toggle(true);
  }catch(error){if(ownRequest===request)status(error.message,true);}
}
async function planAndPlay(){
  cancelPlanning();
  const text=$('phrase').value,records=preferredRecords().sort(byQuality),exact=resolveSentence(text,records);
  if(!exact.length){load([]);return;}
  if(exact.length===1&&exact[0].clip){load(exact);return;}
  const controller=new AbortController();planning=controller;
  const id=++request;analyzed=null;refreshPhrase();toggle(false);$('sequence').disabled=true;$('plannerInfo').textContent='Analiza zdania przez lokalny model językowy…';status('');
  const segments=exact.map(item=>({text:text.slice(item.start,item.end),exact:item.clip?.id??null}));
  let result,items;
  try{
    const response=await fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,catalog:records.map(({id,word})=>({id,word})),segments}),signal:controller.signal});
    if(!response.ok)throw Error('Plan nie jest dostępny.');result=await response.json();
    const byId=new Map(records.map(c=>[c.id,c]));
    if(!Array.isArray(result.steps)||!result.steps.length)throw Error('Pusty plan.');
    const used=new Set();
    items=result.steps.map(step=>{
      if(!Array.isArray(step.sources)||!step.sources.length||step.sources.some(i=>!segments[i]||used.has(i)))throw Error('Nieprawidłowy fragment planu.');
      step.sources.forEach(i=>used.add(i));
      const sourceText=step.sources.map(i=>segments[i].text).join(' '),clip=step.id===null?null:byId.get(step.id);
      if(step.id!==null&&!clip)throw Error('Brak wybranego gestu.');
      return {label:clip?.word??sourceText,clip,sourceText,start:exact[step.sources[0]].start,end:exact[step.sources.at(-1)].end};
    });
    if(used.size!==segments.length)throw Error('Niekompletny plan.');
  }catch(error){
    if(controller.signal.aborted||id!==request)return;
    result={engine:'fallback'};items=exact.map(item=>({...item,sourceText:text.slice(item.start,item.end)}));
  }
  if(id!==request||controller.signal.aborted)return;
  planning=null;$('sequence').disabled=false;
  analyzed={text,items:items.slice().sort((a,b)=>a.start-b.start)};refreshPhrase();
  const substitutions=items.filter(item=>item.clip&&normalized(item.sourceText)!==normalized(item.label)).length,spelled=items.filter(item=>!item.clip).length;
  $('plannerInfo').textContent=(result.engine==='llm'?'Qwen3 - propozycja kolejności PJM (robocza)':result.engine==='dictionary'?'Dopasowanie słownikowe':'Tryb słownikowy - model niedostępny')+` / Zamienniki: ${substitutions} / Literowanie: ${spelled}`;
  load(items,{keepPlanner:true});
}
$('sequence').onclick=planAndPlay;
$('phrase').addEventListener('input',()=>{analyzed=null;if(planning){cancelPlanning();++request;status('');}$('plannerInfo').textContent='';refreshPhrase();});
$('phrase').addEventListener('scroll',syncPhraseScroll);
new ResizeObserver(refreshPhrase).observe($('phrase'));
$('phrase').addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){$('sequence').click();e.preventDefault();}});
$('play').onclick=()=>{if(!running&&time>=total){time=0;redraw();}toggle(!running);};
$('stop').onclick=()=>{toggle(false);time=0;redraw();};
$('seek').oninput=e=>{toggle(false);time=Number(e.target.value);redraw();};
$('angle').onchange=e=>{
  const angle=e.target.value;
  $('profile').hidden=angle!=='both';
  $('views').classList.toggle('single',angle!=='both');
  $('views').firstElementChild.querySelector('span').textContent={both:'Przód',front:'Przód',quarter:'3/4',side:'Bok'}[angle];
  viewport.setAngle(angle==='both'?'front':angle);drawPose();
};
$('focus').onchange=drawPose;
bindAvatarMode($('avatarMode'),$('avatarStatus'),drawPose);
$('search').addEventListener('input',()=>{expanded=false;limit=12;refresh();});
$('search').addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();$('search').value='';expanded=false;refresh();}
  if(e.key==='Enter'&&normalized($('search').value)){$('library').querySelector('.clip button')?.click();e.preventDefault();}
});
$('showLibrary').onclick=()=>{
  if(normalized($('search').value)){$('search').value='';expanded=true;}else expanded=!expanded;
  limit=45;refresh();
};
$('more').onclick=()=>{limit+=normalized($('search').value)?12:45;refresh();};
$('import').onchange=async e=>{
  const files=[...e.target.files];e.target.value='';const errors=[];let count=0;
  for(const file of files){
    try{storeClip(await readClip(file));count++;}catch(error){errors.push(file.name+' - '+error.message);}
  }
  refresh();
  status([count?'Zapisano w bibliotece: '+count+'.':'',...errors].filter(Boolean).join(' '),!!errors.length);
};
$('demo').onclick=()=>{
  const ready=restFrame(0),moving=neutral(.7),hold=neutral(1.35),end=restFrame(2);
  for(const f of [moving,hold]){
    f.directions.elbowR=norm([-.6,-.6,.4]);
    f.directions.wristR=norm([-.1,1,.26]);
    f.rotations.handR=axisRotation([0,0,1],-.32);
  }
  load([{label:'Próba techniczna',clip:{frames:[ready,moving,hold,end]}}]);
};
addEventListener('storage',refresh);
addEventListener('pageshow',refreshCatalog);
function tick(now){
  if(running){
    time=Math.min(total,time+Math.max(0,now-last)/1000*Number($('speed').value));
    last=now;redraw();if(time>=total)toggle(false);
  }
  requestAnimationFrame(tick);
}
refreshCatalog();redraw();requestAnimationFrame(tick);
