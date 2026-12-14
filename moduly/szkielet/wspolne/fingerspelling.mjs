/** Retarget the existing alphabet timeline to the full-body rig. It is a
 * generated, temporary clip, not part of the recorded gesture corpus. */
import {neutral,restFrame,aimWrist,constrainFrame,norm,blend as blendPose,rotate,multiply,axisRotation,add,sub,scale,dot,cross} from './core.mjs';
const base=import.meta.url.startsWith('file:')?new URL('../../alfabet/',import.meta.url):new URL('/alfabet/',import.meta.url);
const numberWords=['ZERO','JEDEN','DWA','TRZY','CZTERY','PIĘĆ','SZEŚĆ','SIEDEM','OSIEM','DZIEWIĘĆ'];
let resources;
async function alphabet(){
  if(!resources)resources=Promise.all([import(new URL('literowanie.mjs',base)),import(new URL('model-dloni.mjs',base)),fetch(new URL('dlon.json',base)).then(r=>{if(!r.ok)throw Error('Brak danych alfabetu.');return r.json();})]);
  return resources;
}
function spellingInput(text){
  return text.normalize('NFC').toLocaleUpperCase('pl').replace(/\d/g,d=>' '+numberWords[Number(d)]+' ').replace(/[^\p{L}\p{M}\s-]/gu,' ').trim().replace(/\s+/g,' ');
}
const Y=[0,1,0],LIMIT_BEND=48*Math.PI/180,LIMIT_TURN=310*Math.PI/180,LIMIT_ARM=240*Math.PI/180;
const clamp=(x,lo,hi)=>Math.max(lo,Math.min(hi,x));
const inv=q=>[-q[0],-q[1],-q[2],q[3]];
const mirror=q=>[q[0],-q[1],-q[2],q[3]];
function slerp(a,b,t){
  let d=dot(a,b);if(d<0){b=scale(b,-1);d=-d;}
  d=clamp(d,0,1);
  if(d>.9995)return norm(add(scale(a,1-t),scale(b,t)));
  const angle=Math.acos(d),sin=Math.sin(angle);
  return norm(add(scale(a,Math.sin((1-t)*angle)/sin),scale(b,Math.sin(t*angle)/sin)));
}
function between(a,b){
  const d=clamp(dot(a,b),-1,1);
  if(d>1-1e-9)return [0,0,0,1];
  if(d<-1+1e-9)return axisRotation(norm(cross(a,Math.abs(a[0])<.8?[1,0,0]:[0,0,1])),Math.PI);
  return norm([...cross(a,b),1+d]);
}
/** The isolated alphabet permits freely spinning the hand in space. For a
 * connected avatar keep its upright front presentation and use a continuous
 * bounded palm twist (instead of crossing 180 degrees in M/N/U). Paired
 * signs retain more tilt so the two hand shapes can still meet. */
function naturalOrientation(shape,both,support){
  const raw=norm(shape.wrist.toArray()),front=norm(shape.frontWrist.toArray());
  const relative=multiply(inv(front),raw);
  const twist=2*Math.atan2(relative[1],relative[3]);
  const ergonomic=norm(multiply(front,axisRotation(Y,(65*Math.PI/180)*Math.sin(twist))));
  return slerp(ergonomic,raw,both*(support ? .68 : .38));
}
function limitBend(q,forearm){
  const handAxis=rotate(Y,q),d=clamp(dot(forearm,handAxis),-1,1);
  if(d>=Math.cos(LIMIT_BEND))return q;
  let tangent=sub(handAxis,scale(forearm,d));
  if(Math.hypot(...tangent)<1e-6)tangent=cross(forearm,Math.abs(forearm[0])<.8?[1,0,0]:[0,0,1]);
  const target=norm(add(scale(forearm,Math.cos(LIMIT_BEND)),scale(norm(tangent),Math.sin(LIMIT_BEND))));
  return norm(multiply(between(handAxis,target),q));
}
function stableFrame(frame,previous){
  // Smooth the world-space rotation, then enforce the actual forearm/wrist
  // relationship and front-side clearance. Recheck after IK correction.
  const dt=previous?Math.max(.001,frame.t-previous.t):1/30;
  if(previous)for(const side of ['R','L'])for(const joint of ['elbow','wrist']){
    const key=joint+side,old=previous.directions[key],goal=frame.directions[key];
    const a=Math.acos(clamp(dot(old,goal),-1,1));
    if(a>LIMIT_ARM*dt)frame.directions[key]=norm(rotate(old,slerp([0,0,0,1],between(old,goal),LIMIT_ARM*dt/a)));
  }
  for(let pass=0;pass<3;pass++){
    for(const side of ['R','L']){
      const key='hand'+side;let q=frame.rotations[key];
      if(pass===0&&previous){const old=previous.rotations[key],angle=2*Math.acos(clamp(Math.abs(dot(old,q)),0,1));
        if(angle>LIMIT_TURN*dt)q=slerp(old,q,LIMIT_TURN*dt/angle);}
      frame.rotations[key]=limitBend(q,frame.directions['wrist'+side]);
    }
    frame=constrainFrame(frame);
  }
  return frame;
}
function toRig(pose,t,data,directions){
  const frame=neutral(t),both=clamp(pose.twoHands??0,0,1);frame.spellingRig=1;
  function hand(side,shape,amount){
    if(!shape||amount<.001)return;
    const right=side==='R',sign=right?1:-1;
    const natural=naturalOrientation(shape,both,!right);
    frame.rotations['hand'+side]=right?natural:mirror(natural);
    const fingerValues=directions(data,shape);
    for(const [finger,dir] of Object.entries(fingerValues))frame.directions[finger+side]=right?dir:[-dir[0],dir[1],dir[2]];
    if(!right&&amount<1){const mixed=blendPose(neutral(t),frame,amount);for(const finger of Object.keys(fingerValues))frame.directions[finger+side]=mixed.directions[finger+side];}
    let offset=shape.offset??[0,0,0];
    // The hand-only renderer moves the unused support off-canvas. Attached
    // arms must instead come up from the actual rest pose, so remove the
    // offscreen component before blending the supporting arm's position.
    if(!right&&amount<.999){const offscreen=[12,-28,-2];offset=offset.map((n,i)=>clamp((n-(1-amount)*offscreen[i])/amount,[-14,-14,-4][i],[14,6,4][i]));}
    // Keep the signing hand at a comfortable chest/shoulder height. The
    // elbow is led by the hand axis rather than a fixed, independent pole.
    const x=right?-.155*(1-both):.155*(1-both),target=[x+sign*offset[0]*.012,1.38+(offset[1]+shape.lift)*.012,.245+.065*both+offset[2]*.012];
    if(!right){const rest=[.23,.83,.045];for(let i=0;i<3;i++)target[i]=rest[i]+(target[i]-rest[i])*(i===2?Math.sqrt(amount):amount);}
    const handAxis=rotate(Y,frame.rotations['hand'+side]);
    let pole=add(sub(target,scale(handAxis,.245)),[right?-.035:.035,-.025,-.035]);
    if(!right&&amount<1){const stable=[.36,1.10,.13],weight=amount*amount;pole=add(scale(stable,1-weight),scale(pole,weight));}
    aimWrist(frame,side,target,pole);
    if(!right&&amount<1){
      // Fold/unfold the supporting arm with the wrist following the actual
      // forearm. Blend twist around that axis instead of rotating the free
      // hand 180 degrees while the elbow is in a different position.
      const axis=frame.directions.wristL,restQ=neutral(t).rotations.handL,wanted=frame.rotations.handL;
      const align=q=>norm(multiply(between(rotate(Y,q),axis),q));
      const straight=slerp(align(restQ),align(wanted),amount);
      frame.rotations.handL=slerp(straight,wanted,amount*amount);
    }
  }
  hand('R',pose,1);hand('L',pose.support,both);
  return frame;
}
export async function spellingClip(text){
  const [{podzielTekst,przygotujSlowa},{fingerDirections},data]=await alphabet();
  const clean=spellingInput(text);
  if(!clean)throw Error('Brak znaków do przeliterowania.');
  // The normal alphabet supports a 60-character phrase; process longer
  // input as chunks, without discarding any character.
  const chunks=[];let part='';
  for(const word of clean.split(/\s+/)){
    if(part&&part.length+word.length+1>60){chunks.push(part);part='';}
    if(word.length>60){for(let i=0;i<word.length;i+=60)chunks.push(word.slice(i,i+60));}
    else part+=(part?' ':'')+word;
  }
  if(part)chunks.push(part);
  const paths=chunks.map(chunk=>przygotujSlowa(podzielTekst(chunk)));
  const ramp=.82,timeScale=1.25,frames=[restFrame(0)];let duration=0;
  const runs=paths.map(path=>{const start=duration;duration+=path.length/1000*timeScale;return {path,start,end:duration};});
  const at=local=>{let actual=Math.max(0,Math.min(duration,local-ramp));const run=runs.find(r=>actual<r.end)??runs.at(-1);return run.path.at((actual-run.start)*1000/timeScale);};
  const letterAt=local=>{let actual=Math.max(0,Math.min(duration,local-ramp));const run=runs.find(r=>actual<r.end)??runs.at(-1);return run.path.tokens[run.path.at((actual-run.start)*1000/timeScale).index].letter;};
  const push=frame=>frames.push(stableFrame(frame,frames.at(-1)));
  const ease=t=>t*t*(3-2*t);
  const first=toRig(at(ramp).frame,ramp,data,fingerDirections);
  const rampCount=Math.ceil(ramp*30);
  for(let i=1;i<rampCount;i++){
    const u=i/rampCount,frame=blendPose(frames[0],first,ease(u));frame.t=ramp*u;push(frame);
  }
  const count=Math.max(2,Math.ceil(duration*30));
  for(let i=0;i<=count;i++){const t=ramp+duration*i/count;push(toRig(at(t).frame,t,data,fingerDirections));}
  const end=restFrame(ramp+duration+ramp),last=frames.at(-1);
  for(let i=1;i<rampCount;i++){
    const u=i/rampCount,frame=blendPose(last,end,ease(u));frame.t=ramp+duration+ramp*u;push(frame);
  }
  // A two-handed letter can require a longer neutralisation than one hand.
  // Never snap the last quaternion to rest at the final boundary.
  let endTime=end.t;
  const needsSettle=(frame,dt)=>['L','R'].some(side=>{
    const q=Math.acos(clamp(Math.abs(dot(frame.rotations['hand'+side],end.rotations['hand'+side])),0,1))*2;
    return q>LIMIT_TURN*dt/1.5||['elbow','wrist'].some(joint=>Math.acos(clamp(dot(frame.directions[joint+side],end.directions[joint+side]),-1,1))>LIMIT_ARM*dt/1.5);
  });
  for(let i=0;i<30&&needsSettle(frames.at(-1),endTime-frames.at(-1).t);i++){
    const settled=neutral(endTime);settled.spellingRig=(frames.at(-1).spellingRig??0)*.5;
    push(settled);endTime+=1/30;
  }
  frames.push(restFrame(endTime));
  const letters=paths.flatMap(path=>path.tokens.map(token=>token.letter));
  return {word:text,frames,spelling:{text,letters,letterAt,both:letters.some(letter=>letter==='Q'||letter==='X')}};
}
