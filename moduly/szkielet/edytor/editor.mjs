import {rig,newClip,library,validate,readClip,saveClip,storeClip,sample,joints,jointNames,editable,axes,
  axisRotation,multiply,degrees,norm,rotate,add,sub,scale,dot,cross,isRestBoundary,restFrame,MAX_FRAMES,
  loadLibraryClip,constrainFrame} from '../wspolne/core.mjs';
import {view} from '../wspolne/canvas.mjs';
import {bindAvatarMode} from '../wspolne/avatar.mjs';
const $=id=>document.getElementById(id);
const inputId=new URLSearchParams(location.search).get('clip');
let clip=newClip(),loadError='';
if(inputId){
  try{clip=structuredClone(await loadLibraryClip(inputId));}
  catch(error){loadError=error.message;}
}
let index=clip.frames.length>2?1:0,time=clip.frames[index].t,selected='wristR',preview=false,playing=false,previous=0,dirty=false,drag=null;
const undo=[],redo=[],views={front:view($('front')),side:view($('side'),'side')};
const jointIds=['pelvis',...editable.map(b=>b.id)];
const definitions=new Map(editable.map(b=>[b.id,b]));
const fields=['x','y','z'];
const qualityNames={measured:'pomiar',partial:'częściowy pomiar',missing:'brak pomiaru',estimated:'poza robocza',manual:'korekta ręczna',interpolated:'klatka pośrednia'};
const faceNames={jawOpen:'Otwarcie ust',eyeBlinkLeft:'Lewa powieka',eyeBlinkRight:'Prawa powieka',
  eyeWideLeft:'Otwarcie lewego oka',eyeWideRight:'Otwarcie prawego oka',eyeSquintLeft:'Mrużenie lewego oka',eyeSquintRight:'Mrużenie prawego oka',
  browInnerUp:'Wewnętrzne brwi',browOuterUpLeft:'Lewa brew',browOuterUpRight:'Prawa brew',browDownLeft:'Marszczenie lewej brwi',browDownRight:'Marszczenie prawej brwi',
  mouthSmileLeft:'Lewy kącik ust',mouthSmileRight:'Prawy kącik ust',mouthFrownLeft:'Lewy kącik w dół',mouthFrownRight:'Prawy kącik w dół',
  mouthPucker:'Ściągnięcie ust',mouthFunnel:'Zaokrąglenie ust',mouthPressLeft:'Lewy docisk ust',mouthPressRight:'Prawy docisk ust',
  mouthLeft:'Usta w lewo',mouthRight:'Usta w prawo',
  eyeLookInLeft:'Lewe oko do nosa',eyeLookOutLeft:'Lewe oko na zewnątrz',eyeLookInRight:'Prawe oko do nosa',eyeLookOutRight:'Prawe oko na zewnątrz',
  eyeLookUpLeft:'Lewe oko w górę',eyeLookUpRight:'Prawe oko w górę',eyeLookDownLeft:'Lewe oko w dół',eyeLookDownRight:'Prawe oko w dół'};
for(const id of jointIds)$('joint').add(new Option(jointNames.get(id),id));
for(const [id,title] of Object.entries(faceNames)){
  const label=document.createElement('label');label.textContent=title;
  const control=document.createElement('input');Object.assign(control,{id:'face-'+id,type:'range',min:0,max:1,step:.01});
  control.onchange=()=>edit(f=>{f.face[id]=Number(control.value);f.quality.face='manual';});
  label.append(control);$('face').append(label);
}
function report(text='',error=false){
  $('status').textContent=text;$('status').classList.toggle('error',error);
}
function snapshot(){return {clip:structuredClone(clip),index,time,preview,dirty};}
function remember(){
  undo.push(snapshot());if(undo.length>60)undo.shift();
  redo.length=0;dirty=true;clip.review='draft';
  clip.qualityStatus='manual';
}
function restore(from,to){
  if(!from.length)return;
  stop();to.push(snapshot());({clip,index,time,preview,dirty}=from.pop());report('');refresh();
}
function stop(){playing=false;$('play').textContent='Odtwórz';}
function drawnFrame(){return preview?sample(clip.frames,time):clip.frames[index];}
function poseLocked(){return preview||isRestBoundary(clip.frames[index]);}
function redraw(){
  const f=drawnFrame(),focus=$('focus').value,mode=$('avatarMode').value;
  Object.values(views).forEach(v=>v.draw(f,{focus,selected,mode}));
  $('seek').value=String(time);$('clock').textContent=time.toFixed(2).replace('.',',')+' s';
}
function refresh(){
  $('word').value=clip.word;$('joint').value=selected;
  $('sourceInfo').textContent=clip.source?.lesson?
    [clip.source.file,'Czas źródła: '+clip.source.startSeconds.toFixed(2)+'-'+clip.source.endSeconds.toFixed(2)+' s',
      clip.source.labelSource==='description'?'Czas na podstawie opisu, do weryfikacji':'Źródło nazwy: napisy',
      clip.motionQuality?'Aktywne dłonie: '+Math.round(clip.motionQuality.activeHandsMeasured*100)+'% pomiaru':null].filter(Boolean).join(' - '):
    clip.source?.file??'';
  $('seek').max=String(clip.frames.at(-1).t);
  $('frameTime').value=clip.frames[index].t;
  $('frameTime').disabled=index===0||preview;
  $('remove').disabled=poseLocked();
  $('undo').disabled=!undo.length;$('redo').disabled=!redo.length;
  $('add').disabled=clip.frames.length>=MAX_FRAMES;$('duplicate').disabled=clip.frames.length>=MAX_FRAMES;
  $('frames').replaceChildren();
  clip.frames.forEach((f,i)=>{
    const button=document.createElement('button');
    button.textContent=(isRestBoundary(f)?'Spoczynek':i+1)+' - '+f.t.toFixed(2).replace('.',',')+' s';
    button.setAttribute('aria-pressed',String(!preview&&i===index));button.title=f.image??'Klatka '+(i+1);
    button.onclick=()=>{stop();index=i;time=f.t;preview=false;refresh();};$('frames').append(button);
  });
  const f=drawnFrame(),point=joints(f)[selected];
  fields.forEach((name,i)=>{$(name).value=point[i].toFixed(3);$(name).disabled=poseLocked();});
  $('quality').textContent=preview?'Podgląd między klatkami. Dodaj klatkę, aby edytować.':
    isRestBoundary(f)?'Poza wspólna dla wszystkich gestów. Ręce opuszczone.':
    [f.image,...[['pose','Ciało'],['handL','Lewa dłoń'],['handR','Prawa dłoń'],['face','Twarz']].map(([key,title])=>title+' - '+(qualityNames[f.quality?.[key]]??'brak danych'))].filter(Boolean).join(' / ');
  rig.face.forEach(key=>{$('face-'+key).value=f.face[key]??0;$('face-'+key).disabled=poseLocked();});
  document.querySelectorAll('[data-rotate]').forEach(button=>button.disabled=poseLocked());
  redraw();
}
function edit(apply, timing=false){
  if(poseLocked()&&!timing){report('Wybierz klatkę ruchu, aby poprawić pozę.',true);return;}
  stop();remember();clip.frames[index].quality??={};apply(clip.frames[index]);
  if(!isRestBoundary(clip.frames[index]))clip.frames[index]=constrainFrame(clip.frames[index]);
  refresh();
}
function setPoint(frame,id,target){
  const pos=joints(frame);
  frame.quality??={};
  if(id==='pelvis'){frame.root=target.map(v=>Math.max(-10,Math.min(10,v)));frame.quality.pose='manual';return;}
  const bone=definitions.get(id),parent=pos[bone.parent];
  if(id.startsWith('wrist')){
    const side=id.at(-1),center=pos['shoulder'+side],elbow=pos['elbow'+side];
    const vector=sub(target,center),distance=Math.hypot(...vector);
    if(distance<1e-5)return;
    const axis=norm(vector),upper=Math.hypot(...definitions.get('elbow'+side).rest),lower=Math.hypot(...bone.rest);
    const reach=Math.max(Math.abs(upper-lower)+.0001,Math.min(upper+lower-.0001,distance));
    const offset=sub(elbow,center);
    let tangent=sub(offset,scale(axis,dot(offset,axis)));
    if(Math.hypot(...tangent)<1e-5)tangent=cross(axis,axes.find(a=>Math.abs(dot(a,axis))<.8));
    const along=(reach*reach+upper*upper-lower*lower)/(2*reach);
    const bend=add(scale(axis,along),scale(norm(tangent),Math.sqrt(Math.max(0,upper*upper-along*along))));
    frame.directions['elbow'+side]=norm(bend);
    frame.directions[id]=norm(sub(scale(axis,reach),bend));
  }else{
    let direction=sub(target,parent);
    if(Math.hypot(...direction)<1e-5)return;
    if(bone.side){
      const q=frame.rotations['hand'+bone.side];
      direction=rotate(direction,[-q[0],-q[1],-q[2],q[3]]);
    }
    frame.directions[id]=norm(direction);
  }
  frame.quality[bone.side?'hand'+bone.side:'pose']='manual';
}
for(const [name,v] of Object.entries(views)){
  const canvas=$(name);
  canvas.onpointerdown=e=>{
    if(e.button!==0)return;
    const rect=canvas.getBoundingClientRect();
    const id=v.pick(e.clientX-rect.left,e.clientY-rect.top,jointIds,selected);
    if(!id)return;
    stop();selected=id;
    if(poseLocked()){refresh();report(preview?'Dodaj klatkę w tym momencie, aby przesunąć staw.':'Poza spoczynkowa jest wspólna dla wszystkich gestów.');return;}
    const f=clip.frames[index];
    drag={id,pointer:e.pointerId,x:e.clientX,y:e.clientY,point:joints(f)[id].slice(),factor:v.layout().factor,moved:false};
    canvas.setPointerCapture(e.pointerId);refresh();
  };
  canvas.onpointermove=e=>{
    if(drag?.pointer!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(!drag.moved&&Math.hypot(dx,dy)<2)return;
    if(!drag.moved){remember();drag.moved=true;}
    const target=drag.point.slice();
    target[name==='front'?0:2]+=dx/drag.factor;target[1]-=dy/drag.factor;
    setPoint(clip.frames[index],drag.id,target);
    clip.frames[index]=constrainFrame(clip.frames[index]);redraw();
  };
  const end=e=>{if(drag?.pointer===e.pointerId){drag=null;refresh();}};
  canvas.onpointerup=end;canvas.onpointercancel=end;canvas.onlostpointercapture=end;
}
$('joint').onchange=e=>{selected=e.target.value;refresh();};
$('focus').onchange=()=>{
  const focus=$('focus').value;
  if(jointIds.includes(focus))selected=focus;
  refresh();
};
fields.forEach((name,i)=>$(name).onchange=e=>{
  const value=e.target.valueAsNumber;
  if(Number.isFinite(value))edit(f=>{const target=joints(f)[selected].slice();target[i]=value;setPoint(f,selected,target);});
  else refresh();
});
document.querySelectorAll('[data-rotate]').forEach(button=>button.onclick=()=>{
  const [axis,sign]=button.dataset.rotate.split(',').map(Number),part=$('part').value;
  edit(f=>{
    f.rotations[part]=norm(multiply(axisRotation(axes[axis],degrees(5*sign)),f.rotations[part]));
    f.quality??={};f.quality[part==='head'?'face':part]='manual';
  });
});
$('word').onchange=e=>{if(clip.word!==e.target.value.trim()){remember();clip.word=e.target.value.trim();refresh();}};
$('frameTime').onchange=e=>{
  const t=e.target.valueAsNumber,frames=clip.frames;
  if(!Number.isFinite(t)||t<=frames[index-1].t||t>(frames[index+1]?.t??120)||t===frames[index+1]?.t){
    report('Czas musi mieścić się między sąsiednimi klatkami (maks. 120 s).',true);refresh();return;
  }
  edit(f=>{f.t=t;time=t;},true);report('');
};
function atTime(t){
  time=t;const i=clip.frames.findIndex(frame=>Math.abs(frame.t-t)<1e-6);
  preview=i===-1;if(!preview)index=i;
}
$('seek').oninput=e=>{stop();atTime(Number(e.target.value));refresh();};
$('add').onclick=()=>{
  if(clip.frames.length>=MAX_FRAMES)return;
  if(clip.frames.some(f=>Math.abs(f.t-time)<.00001)){report('W tym momencie jest już klatka. Przesuń znacznik czasu albo powiel klatkę na końcu.');return;}
  const frame=structuredClone(drawnFrame());
  frame.t=time;delete frame.image;
  frame.quality=Object.fromEntries(['pose','handL','handR','face'].map(key=>[key,'interpolated']));
  stop();remember();clip.frames.push(frame);clip.frames.sort((a,b)=>a.t-b.t);atTime(time);report('Dodano klatkę.');refresh();
};
$('duplicate').onclick=()=>{
  if(clip.frames.length>=MAX_FRAMES)return;
  const end=clip.frames.at(-1).t;
  if(end>=120){report('Oś czasu kończy się na 120 s.',true);return;}
  const frame=structuredClone(drawnFrame());
  const before=clip.frames.at(-2).t;
  frame.t=Math.min(end,before+.2);
  delete frame.image;delete frame.boundary;delete frame.unmeasuredBones;
  stop();remember();
  clip.frames.splice(-1,1,frame,restFrame(Math.min(120,end+.2)));
  atTime(frame.t);refresh();
};
$('remove').onclick=()=>{
  if(poseLocked())return;
  stop();remember();clip.frames.splice(index,1);
  index=Math.max(0,index-1);atTime(clip.frames[index].t);refresh();
};
$('undo').onclick=()=>restore(undo,redo);$('redo').onclick=()=>restore(redo,undo);
function replace(value){
  stop();clip=value;index=clip.frames.length>2?1:0;time=clip.frames[index].t;preview=false;dirty=false;undo.length=redo.length=0;refresh();
}
function allowReplace(){return !dirty||confirm('Porzucić niezapisane zmiany?');}
$('new').onclick=()=>{if(allowReplace()){replace(newClip());report('');}};
$('import').onchange=async e=>{
  const file=e.target.files[0];e.target.value='';
  if(!file||!allowReplace())return;
  try{replace(await readClip(file));report('Wczytano '+file.name+'.');}catch(error){report(error.message,true);}
};
$('download').onclick=()=>{try{saveClip(clip);dirty=false;report('Wyeksportowano animację.');}catch(error){report(error.message,true);}};
$('save').onclick=()=>{try{storeClip(validate(clip));dirty=false;report('Zapisano. Gest jest dostępny w odtwarzaczu.');}catch(error){report(error.message,true);}};
$('play').onclick=()=>{
  if(playing){stop();atTime(time);refresh();return;}
  if(time>=clip.frames.at(-1).t)time=0;
  playing=true;preview=true;previous=performance.now();$('play').textContent='Pauza';
};
function tick(now){
  if(playing){
    const end=clip.frames.at(-1).t;
    time=Math.min(end,time+(now-previous)/1000);previous=now;redraw();
    if(time>=end){stop();atTime(end);refresh();}
  }
  requestAnimationFrame(tick);
}
addEventListener('keydown',e=>{
  if((e.metaKey||e.ctrlKey)&&e.key.toLowerCase()==='z'&&!['INPUT','TEXTAREA'].includes(e.target.tagName)){
    e.preventDefault();(e.shiftKey?$('redo'):$('undo')).click();
  }
});
addEventListener('beforeunload',event=>{
  if(dirty){event.preventDefault();event.returnValue='';}
});
bindAvatarMode($('avatarMode'),$('avatarStatus'),redraw);
refresh();if(loadError)report(loadError,true);requestAnimationFrame(tick);
