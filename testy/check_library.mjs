import fs from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
const fetchOriginal=globalThis.fetch;
globalThis.fetch=(url,...args)=>typeof url==='object'&&url.protocol==='file:'?fs.readFile(url).then(data=>new Response(data)):fetchOriginal(url,...args);
const {validate,rawJoints,joints,handViolation,bones,digits,sample,sub,restFrame,dot,rotate,norm}=await import('../moduly/szkielet/wspolne/core.mjs');
const {activeLibrary}=await import('../skrypty/active-library.mjs');
const folder=fileURLToPath(activeLibrary);
const index=JSON.parse(await fs.readFile(path.join(folder,'index.json'),'utf8'));
const counters={clips:0,keyframes:0,interpolated:0,errors:[],maxBoneError:0,maxHandViolationKeyframe:0,maxHandViolationInterpolated:0,
  maxWristSpeed:0,rapidWristClips:0,speedOutliers:[],rotation:{maxBend:0,maxSpeed:0,clipsOver85:0,clipsOver600:0,outliers:[]}};
const ids=new Set();
for(const record of index.clips){
  try{
    const clip=validate(JSON.parse(await fs.readFile(path.join(folder,record.id+'.json'),'utf8')));
    if(ids.has(clip.id))throw Error('Duplikat identyfikatora');
    ids.add(clip.id);
    const frames=clip.frames;
    if(frames[0].boundary!=='arms-down'||frames.at(-1).boundary!=='arms-down')throw Error('Brak klatek spoczynkowych');
    const rest=rawJoints(restFrame(0));
    for(const f of [frames[0],frames.at(-1)]){
      const p=rawJoints(f);
      if(Object.keys(rest).some(key=>Math.hypot(...sub(p[key],rest[key]))>1e-6))throw Error('Nieidentyczne granice gestu');
    }
    function check(p,key){
      let worst=0;
      for(const b of [...bones,...digits])
        worst=Math.max(worst,Math.abs(Math.hypot(...sub(p[b.id],p[b.parent]))-Math.hypot(...b.rest)));
      counters.maxBoneError=Math.max(counters.maxBoneError,worst);
      const violation=handViolation(p);
      counters[key]=Math.max(counters[key],violation);
      if(worst>2e-6)throw Error('Zmienna długość kości: '+worst);
      if(violation>0.0001)throw Error('Dłoń w tułowiu / za płaszczyzną: '+violation);
    }
    let lastSource=-1;
    for(const f of frames){
      check(rawJoints(f),'maxHandViolationKeyframe');counters.keyframes++;
      if(f.sourceTime!==undefined){
        if(f.sourceTime<clip.source.startSeconds-1e-6||f.sourceTime>=clip.source.endSeconds+1e-6||f.sourceTime<=lastSource)
          throw Error('Czas źródłowy poza zakresem');
        lastSource=f.sourceTime;
      }
    }
    let previous=null,previousPose=null,localSpeed=0,tPrior=0,bend=0,angularSpeed=0;
    const angle=(d)=>Math.acos(Math.max(-1,Math.min(1,d)))*180/Math.PI;
    for(let t=0;t<frames.at(-1).t+1e-9;t+=1/60){
      const pose=sample(frames,t),p=joints(pose);
      for(const side of ['L','R']){
        const q=norm(pose.rotations['hand'+side]);
        bend=Math.max(bend,angle(dot(rotate([0,1,0],q),norm(sub(p['wrist'+side],p['elbow'+side])))));
        if(previousPose)angularSpeed=Math.max(angularSpeed,2*angle(Math.abs(dot(q,norm(previousPose.rotations['hand'+side]))))/(t-tPrior));
      }
      check(p,'maxHandViolationInterpolated');counters.interpolated++;
      if(previous){
        for(const side of ['L','R'])localSpeed=Math.max(localSpeed,Math.hypot(...sub(p['wrist'+side],previous['wrist'+side]))/(t-tPrior));
      }
      previous=p;previousPose=pose;tPrior=t;
    }
    const rot=counters.rotation;rot.maxBend=Math.max(rot.maxBend,bend);rot.maxSpeed=Math.max(rot.maxSpeed,angularSpeed);
    if(bend>85)rot.clipsOver85++;if(angularSpeed>600)rot.clipsOver600++;
    if(bend>85||angularSpeed>600)rot.outliers.push({id:clip.id,word:clip.word,bend,angularSpeed});
    counters.maxWristSpeed=Math.max(counters.maxWristSpeed,localSpeed);
    if(localSpeed>5){counters.rapidWristClips++;counters.speedOutliers.push({id:clip.id,word:clip.word,speed:localSpeed});}
    counters.clips++;
  }catch(error){counters.errors.push({id:record.id,error:error.message});}
}
counters.speedOutliers.sort((a,b)=>b.speed-a.speed);
const report=fileURLToPath(new URL('../dane/kontrola-biblioteki.json',import.meta.url));
await fs.writeFile(report,JSON.stringify(counters,null,2));
console.log(JSON.stringify({...counters,speedOutliers:counters.speedOutliers.slice(0,12),rotation:{...counters.rotation,outliers:counters.rotation.outliers.slice(0,15)}},null,2));
const correctionActive=index.processing==='full-body-rotation-v3';
process.exitCode=counters.errors.length||(correctionActive&&(counters.rotation.clipsOver85||counters.rotation.clipsOver600))?1:0;
