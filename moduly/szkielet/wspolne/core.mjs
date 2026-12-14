export const rig = await fetch(new URL('./szkielet.json', import.meta.url)).then(response => {
  if (!response.ok) throw Error('Brak definicji szkieletu.');
  return response.json();
});
export const add = (a,b) => a.map((v,i)=>v+b[i]);
export const sub = (a,b) => a.map((v,i)=>v-b[i]);
export const scale = (a,k) => a.map(v=>v*k);
export const dot = (a,b) => a.reduce((s,v,i)=>s+v*b[i],0);
export const cross = (a,b) => [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
export const norm = a => scale(a,1/(Math.hypot(...a)||1));
const clamp = (x,lo,hi) => Math.max(lo,Math.min(x,hi));
export const sides = ['L','R'];
export const degrees = value => value*Math.PI/180;
export const identity = [0,0,0,1];
const restHand = [1,0,0,0];
export const axes = [[1,0,0],[0,1,0],[0,0,1]];
export function rotate(v,q) {
  const u=q.slice(0,3);
  return add(v,scale(add(scale(cross(u,v),q[3]),cross(u,cross(u,v))),2));
}
export function multiply(a,b) {
  const u=a.slice(0,3),v=b.slice(0,3);
  return [...add(add(scale(v,a[3]),scale(u,b[3])),cross(u,v)),a[3]*b[3]-dot(u,v)];
}
export const axisRotation = (axis,angle) => [...scale(norm(axis),Math.sin(angle/2)),Math.cos(angle/2)];

export const bones = rig.body.map(([id,parent,rest,label])=>({id,parent,rest,label}));
export const digits = [];
for(const side of sides){
  const sign=side==='L'?1:-1, name=side==='L'?'L':'P';
  for(const [id,parent,rest,label] of rig.paired){
    const paired=rig.paired.some(([key])=>key===parent);
    bones.push({id:id+side,parent:paired?parent+side:parent,rest:[rest[0]*sign,...rest.slice(1)],label:label+' '+name});
  }
  for(const [finger,base,lengths,label] of rig.fingers){
    let parent='wrist'+side;
    digits.push({id:finger+'0'+side,parent,rest:[base[0]*sign,...base.slice(1)],label:label+' '+name+' - nasada',side,anchor:true});
    parent=finger+'0'+side;
    for(const [index,length] of lengths.entries()){
      const id=finger+(index+1)+side;
      const direction=norm(finger==='thumb'?[-.65*sign,.68,.34]:[base[0]*1.3,.99,.1+index*.13]);
      digits.push({id,parent,rest:scale(direction,length),label:label+' '+name+' - '+(index+1),side});
      parent=id;
    }
  }
}
export const editable = [...bones,...digits.filter(b=>!b.anchor)];
export const jointNames = new Map([['pelvis','Miednica'],...bones.map(b=>[b.id,b.label]),...digits.map(b=>[b.id,b.label])]);
export function neutral(t=0) {
  return {t,root:[0,.925,0],directions:Object.fromEntries(editable.map(b=>[b.id,norm(b.rest)])),
    rotations:{head:identity.slice(),handL:restHand.slice(),handR:restHand.slice()},
    face:Object.fromEntries(rig.face.map(key=>[key,0])),quality:{pose:'estimated',handL:'estimated',handR:'estimated',face:'estimated'}};
}
export const restFrame = t => ({...neutral(t),boundary:'arms-down'});
export const isRestBoundary = frame => frame.boundary==='arms-down';
export const MAX_FRAMES = 1002;
export function rawJoints(frame) {
  const result={pelvis:frame.root};
  for(const b of bones)result[b.id]=add(result[b.parent],scale(frame.directions[b.id],Math.hypot(...b.rest)));
  for(const b of digits){
    const local=b.anchor?b.rest:scale(frame.directions[b.id],Math.hypot(...b.rest));
    result[b.id]=add(result[b.parent],rotate(local,frame.rotations['hand'+b.side]));
  }
  return result;
}

const armLength = key=>Math.hypot(...editable.find(b=>b.id===key+'L').rest);
const upper=armLength('elbow'),lower=armLength('wrist'),reach=upper+lower-.001;
const handNames=Object.fromEntries(sides.map(side=>[side,['wrist'+side,...digits.filter(b=>b.side===side).map(b=>b.id)]]));
export function frontSurface(points,x,y){
  const chest=points.chest,pelvis=points.pelvis,head=points.head;
  let z=chest[2]+.012;
  if(y>=pelvis[1]-.025&&y<=chest[1]+.025){
    const f=clamp((y-pelvis[1])/Math.max(.001,chest[1]-pelvis[1]),0,1);
    const cx=pelvis[0]+(chest[0]-pelvis[0])*f,cz=pelvis[2]+(chest[2]-pelvis[2])*f;
    const lateral=(x-cx)/(.145+.045*f);
    if(Math.abs(lateral)<1)z=Math.max(z,cz+.115*Math.sqrt(1-lateral*lateral)+.012);
  }
  const radial=((x-head[0])/.087)**2+((y-head[1])/.10)**2;
  if(radial<1)z=Math.max(z,head[2]+.080*Math.sqrt(1-radial)+.005);
  return z;
}
export function handViolation(points){
  return Math.max(0,...sides.flatMap(side=>handNames[side].map(id=>{
    const [x,y,z]=points[id];return frontSurface(points,x,y)-z;
  })));
}
function fitWrist(shoulder,target,minZ){
  const d=sub(target,shoulder);
  d[2]=clamp(Math.max(d[2],minZ-shoulder[2]),-reach+.00001,reach-.00001);
  const horizontal=Math.hypot(d[0],d[1]),maximum=Math.sqrt(Math.max(0,reach*reach-d[2]*d[2]));
  if(horizontal>maximum){d[0]*=maximum/horizontal;d[1]*=maximum/horizontal;}
  const minReach=Math.abs(upper-lower)+.001;
  if(Math.hypot(...d)<minReach){d[0]=0;d[1]=-Math.sqrt(Math.max(0,minReach*minReach-d[2]*d[2]));}
  return add(shoulder,d);
}
function fitElbow(shoulder,wrist,pole,side,points){
  const vector=sub(wrist,shoulder),distance=Math.hypot(...vector),axis=norm(vector);
  const along=(upper*upper-lower*lower+distance*distance)/(2*distance);
  const height=Math.sqrt(Math.max(0,upper*upper-along*along));
  function project(v){return sub(v,scale(axis,dot(v,axis)));}
  let tangent=project(sub(pole,shoulder));
  if(Math.hypot(...tangent)<1e-7)tangent=project([side==='L'?1:-1,-.6,.1]);
  if(Math.hypot(...tangent)<1e-7)tangent=cross(axis,axes.find(a=>Math.abs(dot(a,axis))<.8));
  tangent=norm(tangent);
  const other=cross(axis,tangent),center=add(shoulder,scale(axis,along));
  function candidate(a){
    const elbow=add(center,scale(add(scale(tangent,Math.cos(a)),scale(other,Math.sin(a))),height));
    let violations=0;
    for(const f of [0,.33,.67]){
      const p=add(scale(elbow,1-f),scale(wrist,f));
      if(Math.abs(p[0]-points.chest[0])<.18&&p[1]>points.pelvis[1]&&p[1]<points.chest[1])
        violations+=Math.max(0,frontSurface(points,p[0],p[1])-p[2]);
    }
    return {score:violations*20+Math.abs(a)*.05,elbow};
  }
  let best=candidate(0);
  if(best.score>1e-6){
    for(let k=-5;k<=6;k++){
      const next=candidate(k*Math.PI/6);
      if(next.score<best.score)best=next;
    }
  }
  return best.elbow;
}
/** Fixed-length arm retargeting for authored gestures such as fingerspelling. */
export function aimWrist(frame,side,target,pole){
  const points=rawJoints(frame),shoulder=points['shoulder'+side];
  const wrist=fitWrist(shoulder,target,points.chest[2]+.012);
  const elbow=fitElbow(shoulder,wrist,pole,side,points);
  frame.directions['elbow'+side]=norm(sub(elbow,shoulder));
  frame.directions['wrist'+side]=norm(sub(wrist,elbow));
  return frame;
}
export function constrainFrame(frame){
  const pts=rawJoints(frame);
  if(handViolation(pts)<.00001)return frame;
  const directions={...frame.directions};
  for(const side of sides){
    const original=pts['wrist'+side],shoulder=pts['shoulder'+side];
    const offsets=handNames[side].map(id=>sub(pts[id],original));
    let wrist=fitWrist(shoulder,original,pts.chest[2]+.012-Math.min(...offsets.map(p=>p[2])));
    for(let i=0;i<4;i++){
      const needed=Math.max(...offsets.map(p=>frontSurface(pts,wrist[0]+p[0],wrist[1]+p[1])-p[2]));
      if(wrist[2]>=needed-1e-7)break;
      wrist=fitWrist(shoulder,wrist,needed+.002);
    }
    if(offsets.some(p=>wrist[2]+p[2]<frontSurface(pts,wrist[0]+p[0],wrist[1]+p[1])-1e-7)){
      const required=Math.max(...offsets.map(p=>frontSurface(pts,wrist[0]+p[0],wrist[1]+p[1])-p[2]));
      wrist=fitWrist(shoulder,[shoulder[0],shoulder[1]-.1,shoulder[2]+reach*.9],required+.008);
    }
    const elbow=fitElbow(shoulder,wrist,pts['elbow'+side],side,pts);
    directions['elbow'+side]=norm(sub(elbow,shoulder));
    directions['wrist'+side]=norm(sub(wrist,elbow));
  }
  return {...frame,directions};
}
export function joints(frame){return rawJoints(constrainFrame(frame));}

function spherical(a,b,t,quaternion=false){
  let d=clamp(dot(a,b),-1,1);
  if(quaternion&&d<0){b=scale(b,-1);d=-d;}
  if(d>.9995)return norm(add(scale(a,1-t),scale(b,t)));
  // The linear interpolation of opposite unit vectors is zero at its midpoint.
  let tangent=sub(b,scale(a,d));
  if(Math.hypot(...tangent)<1e-8)tangent=cross(a,axes.find(axis=>Math.abs(dot(a,axis))<.8));
  const angle=Math.acos(d)*t;
  return norm(add(scale(a,Math.cos(angle)),scale(norm(tangent),Math.sin(angle))));
}
export function blend(a,b,t){
  return {
    t:a.t+(b.t-a.t)*t,root:add(scale(a.root,1-t),scale(b.root,t)),
    directions:Object.fromEntries(editable.map(({id})=>[id,spherical(a.directions[id],b.directions[id],t)])),
    rotations:Object.fromEntries(['head','handL','handR'].map(id=>[id,spherical(a.rotations[id],b.rotations[id],t,true)])),
    face:Object.fromEntries([...new Set([...Object.keys(a.face),...Object.keys(b.face)])].map(id=>[id,(a.face[id]??0)*(1-t)+(b.face[id]??0)*t])),
    quality:t<.5?a.quality:b.quality,
    ...((a.spellingRig||b.spellingRig)?{spellingRig:(a.spellingRig??0)*(1-t)+(b.spellingRig??0)*t}:{}),
    ...((a.rotationRig||b.rotationRig)?{rotationRig:(a.rotationRig??0)*(1-t)+(b.rotationRig??0)*t}:{})
  };
}
export function sample(frames,t){
  if(t<=frames[0].t)return constrainFrame(frames[0]);
  if(t>=frames.at(-1).t)return constrainFrame(frames.at(-1));
  let lo=0,hi=frames.length-1;
  while(hi-lo>1){const mid=(lo+hi)>>1;if(frames[mid].t<=t)lo=mid;else hi=mid;}
  if(t===frames[lo].t)return constrainFrame(frames[lo]);
  const a=frames[lo],b=frames[hi];
  const u=(t-a.t)/(b.t-a.t);
  return constrainFrame(blend(a,b,isRestBoundary(a)||isRestBoundary(b)?u*u*(3-2*u):u));
}
function vector(value,n,unit=false){
  return Array.isArray(value)&&value.length===n&&value.every(Number.isFinite)&&
    (unit?Math.abs(Math.hypot(...value)-1)<1e-4:value.every(x=>Math.abs(x)<=10));
}
export const terms = value => value.toLocaleLowerCase('pl').normalize('NFC').match(/[\p{L}\p{M}\p{N}]+/gu)??[];
export function validate(data){
  if(!data||data.schema!=='migaj-keyframes'||data.version!==1||data.rig!==rig.id||
    typeof data.id!=='string'||!/^[a-z0-9][a-z0-9-]{0,79}$/.test(data.id)||
    typeof data.word!=='string'||!terms(data.word).length||data.word.length>120||
    !Array.isArray(data.frames)||!data.frames.length||data.frames.length>MAX_FRAMES)throw Error('Nieprawidłowy format animacji.');
  for(const [i,f] of data.frames.entries()){
    if(!f||!Number.isFinite(f.t)||f.t<0||f.t>120||(i===0?f.t!==0:f.t<=data.frames[i-1].t))
      throw Error('Klatki muszą mieć rosnący czas od 0 do 120 s.');
    if(!vector(f.root,3)||!editable.every(b=>vector(f.directions?.[b.id],3,true))||
      !['head','handL','handR'].every(id=>vector(f.rotations?.[id],4,true))||
      !f.face||Array.isArray(f.face)||typeof f.face!=='object'||
      Object.values(f.face).some(v=>!Number.isFinite(v)||v<0||v>1))throw Error('Nieprawidłowa poza w klatce '+(i+1)+'.');
  }
  return data;
}
export function withRestBoundaries(clip){
  const frames=clip.frames;
  if(frames.length>=2&&isRestBoundary(frames[0])&&isRestBoundary(frames.at(-1)))
    return {...clip,frames:[restFrame(0),...frames.slice(1,-1),restFrame(frames.at(-1).t)]};
  if(frames.length>MAX_FRAMES-2)throw Error('Brak miejsca na dwie klatki spoczynkowe.');
  const ramp=rig.restTransitionSeconds,end=frames.at(-1).t;
  const factor=end?Math.min(1,(120-2*ramp)/end):1;
  const shifted=frames.map(({boundary,...frame})=>({...frame,t:ramp+frame.t*factor}));
  return {...clip,frames:[restFrame(0),...shifted,restFrame(Math.min(120,shifted.at(-1).t+ramp))]};
}
export function newClip(word='Nowy gest'){
  return {schema:'migaj-keyframes',version:1,rig:rig.id,id:'gest-'+crypto.randomUUID(),word,review:'draft',
    frames:[restFrame(0),neutral(.5),restFrame(1)]};
}
export function resolveSentence(input,clips){
  const dictionary=clips.flatMap(clip=>[clip.word,...(clip.aliases??[])].map(word=>({clip,words:terms(word)}))).sort((a,b)=>b.words.length-a.words.length);
  // Zachowujemy indeksy oryginalnego tekstu, aby podkreślenia i odtwarzanie
  // używały dokładnie tego samego planu, także dla zwrotów wielowyrazowych.
  const spans=Array.from(input.matchAll(/[\p{L}\p{M}\p{N}]+/gu),m=>({word:m[0].toLocaleLowerCase('pl').normalize('NFC'),start:m.index,end:m.index+m[0].length}));
  const words=spans.map(s=>s.word),plan=Array(words.length+1);
  plan[words.length]={missing:0,count:0,sequence:[]};
  for(let i=words.length-1;i>=0;i--){
    const tail=plan[i+1];
    let best={missing:tail.missing+1,count:tail.count+1,sequence:[{label:words[i],clip:null,start:spans[i].start,end:spans[i].end},...tail.sequence]};
    for(const item of dictionary){
      if(!item.words.length||!item.words.every((word,j)=>word===words[i+j]))continue;
      const remainder=plan[i+item.words.length],count=remainder.count+1;
      if(remainder.missing<best.missing||(remainder.missing===best.missing&&count<best.count))
        best={missing:remainder.missing,count,sequence:[{label:item.clip.word,clip:item.clip,start:spans[i].start,end:spans[i+item.words.length-1].end},...remainder.sequence]};
    }
    plan[i]=best;
  }
  return plan[0].sequence;
}
const libraryKey='migaj-szkielet-library-v1';
export function library(){
  try{return (JSON.parse(localStorage.getItem(libraryKey))??[]).flatMap(clip=>{
    try{return [withRestBoundaries(validate(clip))];}catch{return [];}
  });}catch{return [];}
}
export function storeClip(clip){
  clip=withRestBoundaries(validate(clip));
  clip={...clip,frames:clip.frames.map(constrainFrame)};
  const list=library().filter(item=>item.id!==clip.id);
  localStorage.setItem(libraryKey,JSON.stringify([...list,clip]));
}
export function deleteClip(id){
  localStorage.setItem(libraryKey,JSON.stringify(library().filter(clip=>clip.id!==id)));
}
export async function readClip(file){
  if(file.size>15*1024*1024)throw Error('Plik przekracza 15 MB.');
  return withRestBoundaries(validate(JSON.parse(await file.text())));
}
export function saveClip(data){
  data=withRestBoundaries(validate(data));
  data={...data,frames:data.frames.map(constrainFrame)};
  const uri=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=uri;link.download=data.id+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(uri),1000);
}
export async function getCatalog(){
  try{
    const response=await fetch('/biblioteka/index.json',{cache:'no-store'});
    if(!response.ok)return {clips:[],stats:{}};
    const data=await response.json();
    return data.version===1&&Array.isArray(data.clips)?data:{clips:[],stats:{}};
  }catch{return {clips:[],stats:{}};}
}
export async function loadLibraryClip(id){
  const saved=library().find(clip=>clip.id===id);
  if(saved)return saved;
  if(!/^[a-z0-9][a-z0-9-]{0,79}$/.test(id))throw Error('Nieprawidłowy identyfikator.');
  const response=await fetch('/biblioteka/'+id+'.json',{cache:'no-store'});
  if(!response.ok)throw Error('Plik animacji jest niedostępny.');
  return withRestBoundaries(validate(await response.json()));
}
