import {bones,digits,joints,rotate,add,sub} from './core.mjs';
import {getAvatar} from './avatar.mjs';
export const colors={L:'#7250ad',R:'#a34c29',center:'#233b48'};
export function view(canvas,angle='front'){
  let points={},last=null,selected=null,focus='body',mode='skeleton';
  const context=canvas.getContext('2d');
  function layout(){
    const w=canvas.clientWidth,h=canvas.clientHeight;
    const average=values=>values[0].map((_,i)=>values.reduce((sum,p)=>sum+p[i],0)/values.length);
    const handCenter=side=>average([points['wrist'+side],points['middle1'+side],points['middle3'+side]]);
    const target=focus==='signingR'?handCenter('R'):focus==='signingHands'?average([handCenter('R'),handCenter('L')]):focus==='body'?[0,.90,0]:focus==='upper'?[0,1.34,.10]:points[focus]??[0,1.3,0];
    const factor=Math.min(h/(focus==='body'?2.08:focus==='upper'?1.16:focus==='head'?.53:focus==='signingHands'?.65:.44),
      w/(focus==='body'?1.82:focus==='upper'?1.34:focus==='signingHands'?.70:.44));
    return {w,h,target,factor};
  }
  function project(p){
    const {w,h,target,factor}=layout();
    const yaw=angle==='side'?Math.PI/2:angle==='quarter'?Math.PI/5:0;
    const horizontal=(p[0]-target[0])*Math.cos(yaw)+(p[2]-target[2])*Math.sin(yaw);
    return [w/2+horizontal*factor,h/2-(p[1]-target[1])*factor];
  }
  const stroke=(a,b,color,width)=>{
    context.beginPath();context.moveTo(...a);context.lineTo(...b);
    context.strokeStyle=color;context.lineWidth=width;context.lineCap='round';context.stroke();
  };
  const circle=(p,r,color)=>{
    context.beginPath();context.arc(...p,r,0,Math.PI*2);context.fillStyle=color;context.fill();
  };
  const polygon=(vertices,fill,border)=>{
    context.beginPath();vertices.forEach((p,i)=>i?context.lineTo(...p):context.moveTo(...p));
    context.closePath();context.fillStyle=fill;context.fill();
    context.strokeStyle=border;context.lineWidth=1.5;context.stroke();
  };
  function draw(frame,options={}){
    last=frame;selected=options.selected??selected;focus=options.focus??focus;mode=options.mode??mode;
    points=joints(frame);
    const viewport=layout(),{w,h,factor}=viewport, ratio=Math.min(window.devicePixelRatio||1,2);
    if(w===0||h===0)return;
    if(canvas.width!==Math.round(w*ratio)||canvas.height!==Math.round(h*ratio)){
      canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
    }
    context.setTransform(ratio,0,0,ratio,0,0);context.globalAlpha=1;context.clearRect(0,0,w,h);
    context.fillStyle='#eae4f3';context.fillRect(0,0,w,h);
    const avatar=mode!=='skeleton'?getAvatar():null;
    const hasModel=Boolean(avatar);
    if(!hasModel||mode==='overlay'){
      for(let x=w/2%24;x<w;x+=24)stroke([x,0],[x,h],'#e2d9ee',1);
      for(let y=h/2%24;y<h;y+=24)stroke([0,y],[w,y],'#e2d9ee',1);
    }
    if(avatar){
      avatar.render(context,frame,points,viewport,angle,ratio);
      if(mode==='model'){
        if(selected&&points[selected]){circle(project(points[selected]),7,'#644ba4');circle(project(points[selected]),3,'#fff');}
        return;
      }
      context.globalAlpha=.8;
    }
    if(focus==='body'){
      const ground=project([0,0,0])[1];stroke([0,ground],[w,ground],'#cdbdde',1.5);
    }
    // A light body envelope makes contact and forward depth visually readable.
    const chest=points.chest,pelvis=points.pelvis;
    if(!hasModel&&(focus==='body'||focus==='upper')){
      const bodyOutline=angle==='side'?[
        [chest[0],chest[1]+.045,chest[2]-.075],[chest[0],chest[1]+.015,chest[2]+.105],
        [pelvis[0],pelvis[1]-.035,pelvis[2]+.075],[pelvis[0],pelvis[1]-.035,pelvis[2]-.065]
      ]:[
        add(points.shoulderR,[-.025,.05,0]),add(points.shoulderL,[.025,.05,0]),
        add(points.hipL,[.04,-.035,0]),add(points.hipR,[-.04,-.035,0])
      ];
      polygon(bodyOutline.map(project),'#e4daf0a6','#bca6d4');
      if(angle==='side'){
        const a=project([chest[0],chest[1]+.25,chest[2]+.012]),b=project([chest[0],pelvis[1]-.12,chest[2]+.012]);
        context.setLineDash([4,5]);stroke(a,b,'#ac95c9',1);context.setLineDash([]);
      }
    }
    for(const side of ['L','R']){
      const outline=['wrist','thumb0','index0','middle0','ring0','little0'].map(name=>project(points[name+side]));
      if(!hasModel)polygon(outline,side==='L'?'#c6b0e7':'#efd0bc',colors[side]);
    }
    const items=[...bones,...digits];
    if(angle==='side')items.sort((a,b)=>points[a.id][0]-points[b.id][0]);
    for(const b of items){
      const color=colors[b.id.at(-1)]||colors.center;
      const isDigit=!!b.side;
      stroke(project(points[b.parent]),project(points[b.id]),color,isDigit?(focus==='body'?2:focus==='upper'?3:4):5.5);
    }
    for(const side of ['L','R']){
      const color=colors[side];
      for(const [a,b] of [['thumb','index'],['index','middle'],['middle','ring'],['ring','little']])
        stroke(project(points[a+'0'+side]),project(points[b+'0'+side]),color,focus==='body'?2:4);
    }
    if(!hasModel){
    const head=points.head,q=frame.rotations.head,hp=project(head);
    circle(hp,.076*factor,'#e6dcf2');
    context.strokeStyle=colors.center;context.lineWidth=2;context.stroke();
    const facePoint=(x,y,z)=>project(add(head,rotate([x,y,z],q)));
    const facing=rotate([0,0,1],q);
    if(facing[angle==='front'?2:0]>-.35){
      for(const [s,k] of [[-1,'Right'],[1,'Left']]){
        const value=name=>frame.face[name]??0;
        const blinking=Math.max(value('eyeBlink'+k),value('eyeSquint'+k)*.7);
        const eye=facePoint(.027*s,.014,.07);
        if(blinking>.55)stroke([eye[0]-2,eye[1]],[eye[0]+2,eye[1]],colors.center,1.5);
        else{
          const width=Math.max(1.3,.010*factor),height=Math.max(.9,.007*factor*(1-blinking+.45*value('eyeWide'+k)));
          context.beginPath();context.ellipse(eye[0],eye[1],width,height,0,0,2*Math.PI);context.fillStyle='#fff';context.fill();
          const gx=s*.008*(value('eyeLookOut'+k)-value('eyeLookIn'+k)),gy=.008*(value('eyeLookUp'+k)-value('eyeLookDown'+k));
          circle(facePoint(.027*s+gx,.014+gy,.076),Math.max(1.1,.0058*factor),colors.center);
        }
        const brow=value('browOuterUp'+k)+value('browInnerUp')*.6-value('browDown'+k);
        stroke(facePoint(.027*s-.011,.036+.014*brow,.063),facePoint(.027*s+.011,.036+.014*brow,.063),colors.center,1.5);
      }
      const f=frame.face,value=k=>f[k]??0,shift=.012*(value('mouthLeft')-value('mouthRight'));
      const half=.021*(1-.46*Math.max(value('mouthPucker'),value('mouthFunnel')));
      const left=facePoint(shift-half,-.029+.013*(value('mouthSmileRight')-value('mouthFrownRight')),.067);
      const right=facePoint(shift+half,-.029+.013*(value('mouthSmileLeft')-value('mouthFrownLeft')),.067);
      const open=Math.max(0.,value('jawOpen')+.3*value('mouthFunnel')-.2*Math.max(value('mouthPressLeft'),value('mouthPressRight')));
      const lower=facePoint(shift,-.031-.025*open,.073);
      if(open>.16)polygon([left,facePoint(shift,-.029,.074),right,lower],colors.center,colors.center);
      else{stroke(left,lower,colors.center,2);stroke(lower,right,colors.center,2);}
    }
    }
    for(const [id,p] of Object.entries(points)){
      const radius=id===selected?7:digits.some(b=>b.id===id)?2.4:4;
      if(id===selected)circle(project(p),11,'#fac98c');
      circle(project(p),radius,id===selected?'#992d15':colors[id.at(-1)]||colors.center);
    }
    context.globalAlpha=1;
  }
  const observer=new ResizeObserver(()=>{if(last)draw(last);});observer.observe(canvas);
  function pick(x,y,allowed,preferred){
    const ranked=allowed.map(id=>({id,distance:Math.hypot(...sub([x,y],project(points[id])))}))
      .filter(item=>item.distance<15).sort((a,b)=>a.distance-b.distance);
    return ranked.find(item=>item.id===preferred&&item.distance<=ranked[0].distance+3)?.id??ranked[0]?.id;
  }
  return {draw,pick,setAngle:value=>{angle=value;},layout};
}
