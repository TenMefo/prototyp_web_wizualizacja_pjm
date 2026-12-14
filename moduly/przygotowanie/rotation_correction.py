"""Second pass on established full-body clips. Preserve hand shape and palm
roll where the observation is plausible; repair rotations relative to the
forearm rather than forcing a camera-facing hand. No source measurements are
changed. The ceilings are conservative prototype QA thresholds, not norms PJM.
"""
from copy import deepcopy
from bisect import bisect_left
from math import acos, cos, sin, hypot, pi, degrees, radians
import numpy as np
from convert import RIG, unit
from skeleton_preview import joints, rotate, add, scale, dot, cross, slerp, interpolate
from geometry import constrain, hand_violation, finger_limits, sub

VERSION='full-body-rotation-v3'
SIDES=('L','R')
Y=[0.,1.,0.];IDENTITY=[0.,0.,0.,1.]
BEND_MEASURED=72.;BEND_ESTIMATED=50.
WRIST_RATE=500.;ARM_RATE=450.;HEAD_RATE=220.;FINGER_RATE=1000.
FINGERS=[f'{finger}{i}' for finger,*_ in RIG['fingers'] for i in range(1,4)]
BODY=[k for k,*_ in RIG['body']]+[k+s for s in SIDES for k,*_ in RIG['paired']]

def clamp(x,lo,hi):return max(lo,min(hi,x))
def vector_angle(a,b):return degrees(acos(clamp(dot(a,b),-1.,1.)))
def qangle(a,b):return degrees(2*acos(clamp(abs(dot(a,b)),0.,1.)))
def qinv(q):return [-q[0],-q[1],-q[2],q[3]]
def qmul(a,b):
    u,v=a[:3],b[:3]
    return add(add(scale(v,a[3]),scale(u,b[3])),cross(u,v))+[a[3]*b[3]-dot(u,v)]
def qnorm(q):return unit(q) or IDENTITY.copy()
def qbetween(a,b):
    c=clamp(dot(a,b),-1.,1.)
    if c>.9999999:return IDENTITY.copy()
    if c<-.9999999:
        axis=unit(cross(a,[1.,0.,0.] if abs(a[0])<.8 else [0.,0.,1.]))
        return axis+[0.]
    return qnorm(cross(a,b)+[1+c])
def qslerp(a,b,t):return qnorm(slerp(a,b,clamp(t,0.,1.),True))
def limit_swing(q,axis,limit):
    """Nearest hand axis inside a cone. The correction is a minimal swing;
    rotation around the hand axis is not replaced with a generic pose."""
    direction=rotate(Y,q);alignment=clamp(dot(direction,axis),-1.,1.);rad=radians(limit)
    if alignment>=cos(rad)-1e-10:return q
    tangent=unit(sub(direction,scale(axis,alignment)))
    if tangent is None:tangent=unit(cross(axis,[1.,0.,0.] if abs(axis[0])<.8 else [0.,0.,1.]))
    target=unit(add(scale(axis,cos(rad)),scale(tangent,sin(rad))))
    return qnorm(qmul(qbetween(direction,target),q))

def measured(frame,side):return frame.get('quality',{}).get('hand'+side)=='measured'
def rotation_metrics(frames):
    """Keyframe measures; boundary interpolation has an extra 1.5 rate factor."""
    if len(frames)<2:return {k:0. for k in ('wristBend','wristSpeed','armSpeed','headSpeed','fingerSpeed','bendOutliers','speedOutliers')}
    t=np.array([f['t'] for f in frames]);dt=np.diff(t)
    factor=np.array([1.5 if a.get('boundary') or b.get('boundary') else 1. for a,b in zip(frames,frames[1:])]);rate=factor/np.maximum(dt,1e-6)
    result={'wristBend':0.,'wristSpeed':0.,'headSpeed':0.,'armSpeed':0.,'fingerSpeed':0.,'bendOutliers':0,'speedOutliers':0}
    for side in SIDES:
        q=np.asarray([f['rotations']['hand'+side] for f in frames]);q=q/np.maximum(1e-10,np.linalg.norm(q,axis=1,keepdims=True));u=q[:,:3];w=q[:,3,None];y=np.repeat([[0.,1.,0.]],len(frames),axis=0)
        axis=y+2*(w*np.cross(u,y)+np.cross(u,np.cross(u,y)))
        fore=np.asarray([f['directions']['wrist'+side] for f in frames]);fore=fore/np.maximum(1e-10,np.linalg.norm(fore,axis=1,keepdims=True))
        bend=np.degrees(np.arccos(np.clip(np.sum(axis*fore,axis=1),-1,1)))
        speed=np.degrees(2*np.arccos(np.clip(np.abs(np.sum(q[1:]*q[:-1],axis=1)),0,1)))*rate
        result['wristBend']=max(result['wristBend'],float(bend.max()));result['wristSpeed']=max(result['wristSpeed'],float(speed.max()))
        result['bendOutliers']+=int(sum(bend>85));result['speedOutliers']+=int(sum(speed>600))
    q=np.asarray([f['rotations']['head'] for f in frames]);q=q/np.maximum(1e-10,np.linalg.norm(q,axis=1,keepdims=True));result['headSpeed']=float((np.degrees(2*np.arccos(np.clip(np.abs(np.sum(q[1:]*q[:-1],axis=1)),0,1)))*rate).max())
    for name,keys in (('armSpeed',BODY),('fingerSpeed',[k+s for s in SIDES for k in FINGERS])):
        v=np.asarray([[f['directions'][k] for k in keys] for f in frames]);v=v/np.maximum(1e-10,np.linalg.norm(v,axis=2,keepdims=True))
        result[name]=float((np.degrees(np.arccos(np.clip(np.sum(v[1:]*v[:-1],axis=2),-1,1)))*rate[:,None]).max())
    return {k:round(v,4) for k,v in result.items()}

def forearm_reference(frames,side):
    axis=[unit(f['directions']['wrist'+side]) or Y for f in frames]
    rest=qnorm(frames[0]['rotations']['hand'+side])
    ref=[qnorm(qmul(qbetween(rotate(Y,rest),axis[0]),rest))]
    # Parallel transport: no arbitrary camera-angle reset, and no singular
    # roll when the arm passes from horizontal to vertical.
    for a,b in zip(axis,axis[1:]):ref.append(qnorm(qmul(qbetween(a,b),ref[-1])))
    return ref

def corrected_track(frames,side,times):
    key='hand'+side;ref=forearm_reference(frames,side)
    observed=[measured(f,side) for f in frames]
    relative=[qnorm(qmul(qinv(frame_ref),qnorm(f['rotations'][key]))) for f,frame_ref in zip(frames,ref)]
    anchors=[i for i,v in enumerate(observed) if v]
    # Preserve reliably measured orientation; reconstruct unmeasured spans
    # in forearm-local space rather than flipping to a fixed world quaternion.
    result=[limit_swing(q,Y,BEND_MEASURED if flag else BEND_ESTIMATED) for q,flag in zip(relative,observed)]
    for i in range(1,len(frames)-1):
        if observed[i]:continue
        j=bisect_left(anchors,i);a=anchors[j-1] if j else None;b=anchors[j] if j<len(anchors) else None
        if a is not None and b is not None and times[b]-times[a]<=.38:
            result[i]=qslerp(result[a],result[b],(times[i]-times[a])/(times[b]-times[a]))
        else:
            near=min((k for k in (a,b) if k is not None),key=lambda k:abs(times[k]-times[i]),default=None)
            if near is None:result[i]=IDENTITY.copy()
            else:
                w=clamp(1-abs(times[i]-times[near])/.34,0.,1.);w=w*w*(3-2*w)
                result[i]=qslerp(IDENTITY,result[near],w)
    # Repair isolated out-and-back orientation flips. Actual sustained
    # changes of direction are not reversed simply because they are large.
    repaired=result[:]
    for i in range(1,len(frames)-1):
        if times[i+1]-times[i-1]>.32:continue
        a,b,c=result[i-1:i+2]
        if qangle(a,c)<46 and min(qangle(a,b),qangle(b,c))>62:
            repaired[i]=qslerp(a,c,(times[i]-times[i-1])/(times[i+1]-times[i-1]))
    result=repaired
    # Signal-dependent smoothing only around conspicuously rapid transitions.
    # The last timing pass slows residual large changes rather than destroying
    # a legitimate measured palm roll.
    for _ in range(2):
        world=[qnorm(qmul(r,q)) for r,q in zip(ref,result)];strength=[0.]*len(frames)
        for i in range(1,len(frames)):
            if frames[i-1].get('boundary') or frames[i].get('boundary'):continue
            speed=qangle(world[i-1],world[i])/max(.001,times[i]-times[i-1]);limit=520. if observed[i] and observed[i-1] else 380.
            if speed>limit:
                for j in (i-1,i):strength[j]=max(strength[j],clamp((speed-limit)/max(speed,1),0.,.9)*(.5 if observed[j] else .75))
        smoothed=result[:]
        for i in range(1,len(frames)-1):
            if strength[i]<.01:continue
            a,b=result[i-1],result[i+1];target=qslerp(a,b,(times[i]-times[i-1])/(times[i+1]-times[i-1]))
            smoothed[i]=qslerp(result[i],target,strength[i])
        result=smoothed
    return [qnorm(qmul(r,limit_swing(q,Y,BEND_MEASURED if flag else BEND_ESTIMATED))) for r,q,flag in zip(ref,result,observed)]

def smooth_finger_outliers(frames,times):
    # Local finger directions, not world orientation. Do not globally blur
    # hand shapes: only smooth isolated rotations above an explicit QA rate.
    names=[k+s for s in SIDES for k in FINGERS];v=np.array([[f['directions'][k] for k in names] for f in frames]);fixed=v.copy();changed=set()
    dt=np.maximum(.001,np.diff(times));speeds=np.degrees(np.arccos(np.clip(np.sum(v[1:]*v[:-1],axis=2),-1,1)))/dt[:,None]
    for i in range(1,len(frames)-1):
        bad=np.flatnonzero((speeds[i-1]>950)&(speeds[i]>950))
        for j in bad:
            a,b,c=v[i-1,j],v[i,j],v[i+1,j]
            near=vector_angle(a,c)
            if near>58 or min(vector_angle(a,b),vector_angle(b,c))<42:continue
            fixed[i,j]=slerp(a.tolist(),c.tolist(),float((times[i]-times[i-1])/(times[i+1]-times[i-1])))
            changed.add(i)
    for i in changed:
        for j,key in enumerate(names):frames[i]['directions'][key]=fixed[i,j].tolist()
        finger_limits(frames[i]['directions'])
    return len(changed)

def repair_arms(frames,original,times):
    count=0;targets=[joints(f) for f in original]
    for i in range(1,len(frames)-1):
        f=frames[i];p=targets[i];prev=joints(frames[i-1]);nextp=targets[i+1];goals={s:p['wrist'+s] for s in SIDES};poles={s:p['elbow'+s] for s in SIDES};modified=False
        for s in SIDES:
            k='elbow'+s;j='wrist'+s
            delta=max(vector_angle(f['directions'][k],frames[i-1]['directions'][k]),vector_angle(f['directions'][j],frames[i-1]['directions'][j]))
            speed=delta/max(.001,times[i]-times[i-1])
            # A small wrist movement accompanied by a very large pole change
            # is likely the other IK solution, not the signer's movement.
            if speed>620 and hypot(*sub(p[j],prev[j]))<.055:
                poles[s]=prev[k] if hypot(*sub(nextp[k],prev[k]))>.12 else scale(add(prev[k],nextp[k]),.5)
                modified=True
        if modified:
            constrain(f,goals,poles);count+=1
    return count

def enforce_clearance(frames):
    count=0
    for f in frames[1:-1]:
        for _ in range(4):
            for side in SIDES:
                k='hand'+side
                f['rotations'][k]=limit_swing(qnorm(f['rotations'][k]),unit(f['directions']['wrist'+side]) or Y,BEND_MEASURED if measured(f,side) else BEND_ESTIMATED)
            if hand_violation(f)<=.000001:break
            constrain(f);count+=1
    return count

def refine_interpolation(frames):
    """Insert synthetic in-betweens only where independently interpolated
    arm direction and hand quaternion produce a large mid-interval bend.
    Original measured poses and timestamps stay intact."""
    result=[frames[0]];inserted=0
    for a,b in zip(frames,frames[1:]):
        bad=False
        for side in SIDES:
            key='hand'+side;w='wrist'+side
            q0,q1=a['rotations'][key],b['rotations'][key]
            d0,d1=a['directions'][w],b['directions'][w]
            endpoints=max(vector_angle(rotate(Y,q0),d0),vector_angle(rotate(Y,q1),d1))
            if endpoints+.5*(qangle(q0,q1)+vector_angle(d0,d1))<78:continue
            for u in (.25,.5,.75):
                if vector_angle(rotate(Y,qslerp(q0,q1,u)),slerp(d0,d1,u))>78:
                    bad=True;break
            if bad:break
        if bad and not (a.get('boundary') or b.get('boundary')):
            for u in (.25,.5,.75):
                t=a['t']+u*(b['t']-a['t'])
                f=interpolate(a,b,t)
                f.update(t=t,rotationRig=1,synthetic='rotation-inbetween',quality={**(a if u<.5 else b)['quality']})
                for _ in range(6):
                    for side in SIDES:
                        key='hand'+side
                        f['rotations'][key]=limit_swing(qnorm(f['rotations'][key]),unit(f['directions']['wrist'+side]) or Y,BEND_MEASURED if measured(f,side) else BEND_ESTIMATED)
                    if hand_violation(f)<.000001:break
                    constrain(f)
                f["quality"]={k:"interpolated" for k in f["quality"]}
                result.append(f);inserted+=1
        result.append(b)
    return result,inserted

def relax_timing(frames,original_times):
    # Keep measured sourceTime metadata unchanged. Only
    # stretch intervals that would otherwise be abrupt in the visualised rig.
    t=original_times[0];max_extra=0.
    for i in range(1,len(frames)):
        a,b=frames[i-1:i+1];source_dt=original_times[i]-original_times[i-1];factor=1.5 if a.get('boundary') or b.get('boundary') else 1.
        wrist=max(qangle(a['rotations']['hand'+s],b['rotations']['hand'+s]) for s in SIDES)
        head=qangle(a['rotations']['head'],b['rotations']['head'])
        arm=max(vector_angle(a['directions'][k],b['directions'][k]) for k in BODY)
        finger=max(vector_angle(a['directions'][k+s],b['directions'][k+s]) for s in SIDES for k in FINGERS)
        dt=max(source_dt,factor*wrist/WRIST_RATE,factor*arm/ARM_RATE,factor*head/HEAD_RATE,factor*finger/FINGER_RATE)
        t+=dt;frames[i]['t']=t;max_extra=max(max_extra,dt-source_dt)
    return t-original_times[-1],max_extra

def correct_clip(clip):
    before=clip['frames'];frames=deepcopy(before);times=[f['t'] for f in before];baseline=rotation_metrics(before)
    for side in SIDES:
        track=corrected_track(before,side,times)
        for i in range(1,len(frames)-1):frames[i]['rotations']['hand'+side]=track[i]
    finger_count=smooth_finger_outliers(frames,times)
    arms=repair_arms(frames,before,times)
    clearance=enforce_clearance(frames)
    max_change=0.;meaningful=0;large_measured=0
    for old,f in zip(before[1:-1],frames[1:-1]):
        f['rotationRig']=1
        change=max(qangle(old['rotations']['hand'+side],f['rotations']['hand'+side]) for side in SIDES)
        max_change=max(max_change,change);meaningful+=change>8.
        if any(measured(old,s) and qangle(old['rotations']['hand'+s],f['rotations']['hand'+s])>32 for s in SIDES):large_measured+=1
    frames,inserted=refine_interpolation(frames)
    extra,max_extra=relax_timing(frames,[f["t"] for f in frames]);after=rotation_metrics(frames)
    audit={'version':VERSION,'before':baseline,'after':after,'changedHandFrames':meaningful,'largeMeasuredCorrections':large_measured,'maxRotationChange':round(max_change,2),'syntheticInbetweens':inserted,'fingerSpikeFrames':finger_count,'armPoleFrames':arms,'clearanceAdjustments':clearance,'addedSeconds':round(extra,4),'largestIntervalExtension':round(max_extra,4),'needsVisualReview':bool(large_measured or arms or after['wristBend']>80)}
    return {**clip,'frames':frames,'rotationCorrection':audit,'processing':VERSION}
