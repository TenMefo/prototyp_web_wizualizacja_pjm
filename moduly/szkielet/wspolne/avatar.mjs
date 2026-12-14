/** Local example VRM. Positions come from the same corrected rig used by the
 * editor. The mesh is retargeted for preview; source motion/JSON is untouched. */
let loaded=null,pending=null;
export const getAvatar=()=>loaded;
export function loadAvatar(){
  if(loaded)return Promise.resolve(loaded);
  if(!pending)pending=createAvatar().then(a=>loaded=a).catch(err=>{pending=null;throw err;});
  return pending;
}

export function bindAvatarMode(select,status,redraw){
  let request=0;
  select.addEventListener('change',async()=>{
    const id=++request;
    if(select.value==='skeleton'){status.textContent='';redraw();return;}
    if(!loaded)status.textContent='Wczytywanie lokalnego modelu postaci 3D…';
    redraw();
    try{
      await loadAvatar();
      if(id!==request)return;
      status.textContent='Model przykładowy VRoid - retargeting na szkielet';
      redraw();
    }catch(err){
      if(id!==request)return;
      console.warn('Podgląd postaci:',err);
      select.value='skeleton';status.textContent='Nie udało się uruchomić modelu 3D. Sprawdź obsługę WebGL.';redraw();
    }
  });
  const initial=new URLSearchParams(location.search).get('model');
  if(initial==='overlay'||initial==='model'){select.value=initial;queueMicrotask(()=>select.dispatchEvent(new Event('change')));}
}

async function createAvatar(){
  const {THREE:T,GLTFLoader,VRMLoaderPlugin,VRMUtils}=await import('./vendor/vrm.mjs');
  const loader=new GLTFLoader();loader.register(parser=>new VRMLoaderPlugin(parser));
  const gltf=await loader.loadAsync(new URL('../modele/HairSample_Male.vrm',import.meta.url).href);
  const vrm=gltf.userData.vrm;if(!vrm)throw Error('Brak szkieletu humanoidalnego w VRM.');
  VRMUtils.rotateVRM0(vrm);vrm.humanoid.autoUpdateHumanBones=false;
  const scene=new T.Scene();scene.add(vrm.scene);
  scene.add(new T.HemisphereLight(0xffffff,0xb9b1c5,1.55));
  const light=new T.DirectionalLight(0xfff5ec,1.65);light.position.set(-3,4,6);scene.add(light);
  const fill=new T.DirectionalLight(0xe2e5ff,.65);fill.position.set(3,2,-4);scene.add(fill);
  const renderer=new T.WebGLRenderer({alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'low-power'});
  renderer.setPixelRatio(1);renderer.setClearColor(0,0);renderer.outputColorSpace=T.SRGBColorSpace;
  renderer.toneMapping=T.NoToneMapping;
  const camera=new T.OrthographicCamera(-1,1,1,-1,.01,30);
  const v=a=>new T.Vector3(...a), q=a=>new T.Quaternion(...a).normalize();
  const vec=(x,y,z)=>new T.Vector3(x,y,z),I=()=>new T.Quaternion();
  const bones=new Map();
  const list=['hips','spine','chest','upperChest','neck','head','leftEye','rightEye'];
  const sideNames={L:'left',R:'right'};
  const fingers=['thumb','index','middle','ring','little'];
  for(const side of Object.values(sideNames)){
    for(const name of ['Shoulder','UpperArm','LowerArm','Hand','UpperLeg','LowerLeg','Foot','Toes'])list.push(side+name);
    for(const f of fingers){const name=f[0].toUpperCase()+f.slice(1);for(const segment of f==='thumb'?['Metacarpal','Proximal','Distal']:['Proximal','Intermediate','Distal'])list.push(side+name+segment);}
  }
  vrm.scene.updateMatrixWorld(true);
  for(const name of list){
    const node=vrm.humanoid.getRawBoneNode(name);if(!node)continue;
    bones.set(name,{node,pos:node.getWorldPosition(vec(0,0,0)),rot:node.getWorldQuaternion(I()),local:node.position.clone(),localRot:node.quaternion.clone()});
  }
  const B=name=>bones.get(name);
  const between=(a,b,t)=>a.clone().lerp(b,t);
  const difference=(a,b)=>b.clone().sub(a);
  function basedOn(x,y){
    y=y.clone().normalize();x=x.clone().addScaledVector(y,-x.dot(y)).normalize();
    if(x.lengthSq()<.5)x=vec(1,0,0).addScaledVector(y,-y.x).normalize();
    const z=x.clone().cross(y).normalize();x=y.clone().cross(z).normalize();
    return I().setFromRotationMatrix(new T.Matrix4().makeBasis(x,y,z));
  }
  const torsoRest=basedOn(difference(B('rightUpperArm').pos,B('leftUpperArm').pos),difference(B('hips').pos,B('neck').pos));
  const handRest={};
  const fn=(side,f,index)=>side+f[0].toUpperCase()+f.slice(1)+(f==='thumb'?['Metacarpal','Proximal','Distal'][index]:['Proximal','Intermediate','Distal'][index]);
  for(const [s,side] of Object.entries(sideNames)){
    const index=B(fn(side,'index',0)).pos,little=B(fn(side,'little',0)).pos;
    handRest[s]=basedOn(difference(index,little).multiplyScalar(s==='L'?1:-1),difference(B(side+'Hand').pos,B(fn(side,'middle',0)).pos));
  }
  function put(name,pos,orientation){
    const b=B(name);if(!b)return;
    const node=b.node;node.parent.updateWorldMatrix(true,false);
    node.position.copy(node.parent.worldToLocal(pos.clone()));
    node.quaternion.copy(node.parent.getWorldQuaternion(I()).invert().multiply(orientation));
    node.updateWorldMatrix(false,true);
  }
  function orient(name,child,origin,end,parentDelta=I(),restDirection){
    const bone=B(name);if(!bone)return null;
    const from=restDirection?.clone()??(B(child)?difference(bone.pos,B(child).pos):null);
    if(!from||from.lengthSq()<1e-9){const rot=parentDelta.clone().multiply(bone.rot);put(name,origin,rot);return parentDelta;}
    const to=difference(origin,end);if(to.lengthSq()<1e-9)return parentDelta;
    const now=from.normalize().applyQuaternion(parentDelta),delta=I().setFromUnitVectors(now,to.normalize()).multiply(parentDelta);
    put(name,origin,delta.clone().multiply(bone.rot));return delta;
  }
  const expressionNames={
    blinkLeft:f=>f.eyeBlinkLeft,blinkRight:f=>f.eyeBlinkRight,
    aa:f=>f.jawOpen,oh:f=>Math.max(f.mouthFunnel??0,f.mouthPucker??0)*.8,
    happy:f=>((f.mouthSmileLeft??0)+(f.mouthSmileRight??0))*.5,
    sad:f=>((f.mouthFrownLeft??0)+(f.mouthFrownRight??0))*.5,
    surprised:f=>Math.max(f.eyeWideLeft??0,f.eyeWideRight??0,(f.browInnerUp??0)*.7)
  };
  let lastSignature="";
  function pose(frame,points){
    const signature=JSON.stringify([frame.root,frame.directions,frame.rotations,frame.face,frame.spellingRig,frame.rotationRig]);
    if(signature===lastSignature)return;lastSignature=signature;
    const p=Object.fromEntries(Object.entries(points).map(([name,position])=>[name,v(position)]));
    const bodyQ=basedOn(difference(p.shoulderR,p.shoulderL),difference(p.pelvis,p.neck)).multiply(torsoRest.clone().invert());
    const up=difference(p.pelvis,p.neck).normalize();
    const spine=between(p.pelvis,p.spine,.76),chest=between(p.spine,p.chest,.56),neck=p.neck.clone().addScaledVector(up,-.035);
    const headQ=q(frame.rotations.head),head=p.head.clone().add(vec(0,-.075,0).applyQuaternion(headQ));
    put('hips',p.pelvis,bodyQ.clone().multiply(B('hips').rot));
    orient('spine','chest',spine,chest,bodyQ);
    put('chest',chest,bodyQ.clone().multiply(B('chest').rot));
    if(B('upperChest'))put('upperChest',between(chest,neck,.55),bodyQ.clone().multiply(B('upperChest').rot));
    orient('neck','head',neck,head,bodyQ);
    put('head',head,headQ.clone().multiply(B('head').rot));
    for(const [s,side] of Object.entries(sideNames)){
      const shoulder=p['shoulder'+s],elbow=p['elbow'+s],wrist=p['wrist'+s];
      // Preserve the sample model's clavicle offset from the upper arm.
      // This keeps the hoodie/shoulder weights close to their bind geometry.
      const collar=B(side+'Shoulder')?shoulder.clone().add(difference(B(side+'UpperArm').pos,B(side+'Shoulder').pos).applyQuaternion(bodyQ)):between(chest,shoulder,.35);
      let delta=orient(side+'Shoulder',side+'UpperArm',collar,shoulder,bodyQ)??bodyQ;
      delta=orient(side+'UpperArm',side+'LowerArm',shoulder,elbow,delta)??delta;
      delta=orient(side+'LowerArm',side+'Hand',elbow,wrist,delta)??delta;
      const handDelta=q(frame.rotations['hand'+s]).multiply(handRest[s].clone().invert());
      const twistWeight=Math.max(frame.spellingRig??0,frame.rotationRig??0);
      if(twistWeight>0&&B(side+'LowerArm')){
        // Pronacja/supinacja zachodzi w przedramieniu, nie wyłącznie w stawie
        // nadgarstka. Rozłóż obrót w literowaniu i skorygowanych gestach.
        const axis=difference(elbow,wrist).normalize();
        const relative=handDelta.clone().multiply(delta.clone().invert()).normalize();
        const projected=relative.x*axis.x+relative.y*axis.y+relative.z*axis.z;
        let angle=2*Math.atan2(projected,relative.w);angle=Math.atan2(Math.sin(angle),Math.cos(angle));
        const distributed=I().setFromAxisAngle(axis,(1.12*Math.sin(angle))*Math.min(1,twistWeight));
        put(side+'LowerArm',elbow,distributed.multiply(delta.clone()).multiply(B(side+'LowerArm').rot));
      }
      put(side+'Hand',wrist,handDelta.clone().multiply(B(side+'Hand').rot));
      for(const f of fingers){
        let fDelta=handDelta;
        for(let i=0;i<3;i++){
          const name=fn(side,f,i),next=fn(side,f,i+1),here=p[f+i+s],end=p[f+(i+1)+s];
          if(!B(name))continue;
          // The terminal bone has no standardized child; use the last measured
          // model segment as its reference, then aim at the tracked fingertip.
          const lastDir=i===2?difference(B(fn(side,f,1)).pos,B(name).pos):null;
          fDelta=orient(name,next,here,end,fDelta,lastDir)??fDelta;
        }
      }
      const hip=p['hip'+s],knee=p['knee'+s],ankle=p['ankle'+s],toe=p['toe'+s];
      let leg=orient(side+'UpperLeg',side+'LowerLeg',hip,knee,bodyQ)??bodyQ;
      leg=orient(side+'LowerLeg',side+'Foot',knee,ankle,leg)??leg;
      const foot=orient(side+'Foot',side+'Toes',ankle,toe,leg)??leg;
      if(B(side+'Toes'))put(side+'Toes',toe,foot.clone().multiply(B(side+'Toes').rot));
    }
    const expressions=vrm.expressionManager;
    if(expressions){for(const [name,read] of Object.entries(expressionNames))if(expressions.getExpression(name))expressions.setValue(name,Math.max(0,Math.min(1,read(frame.face??{})||0)));}
    // No physics integration between measurements. Animations use captured geometry,
    // not an independent humanoid animation mixer. Only morph expression weights are updated.
    expressions?.update();vrm.scene.updateMatrixWorld(true);
  }
  function render(ctx,frame,points,layout,angle,ratio){
    pose(frame,points);
    const {w,h,target,factor}=layout;
    const yaw=angle==='side'?Math.PI/2:angle==='quarter'?Math.PI/5:0;
    const halfW=w/(2*factor),halfH=h/(2*factor),center=v(target);
    camera.left=-halfW;camera.right=halfW;camera.top=halfH;camera.bottom=-halfH;
    camera.position.copy(center).add(vec(-Math.sin(yaw)*5,0,Math.cos(yaw)*5));camera.lookAt(center);camera.updateProjectionMatrix();
    const width=Math.max(1,Math.round(w*Math.min(ratio,1.5))),height=Math.max(1,Math.round(h*Math.min(ratio,1.5)));
    if(renderer.domElement.width!==width||renderer.domElement.height!==height)renderer.setSize(width,height,false);
    renderer.render(scene,camera);ctx.drawImage(renderer.domElement,0,0,w,h);
  }
  return {render};
}
