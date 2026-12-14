"""Prepare captured motion for a stable anatomical signing rig."""
from copy import deepcopy
from math import acos, pi
import numpy as np

from convert import RIG, neutral, unit
from geometry import constrain, finger_limits, hand_violation
from skeleton_preview import joints, rotate

SIDES=("L","R")
FINGERS=[f"{finger}{i}{side}" for side in SIDES for finger,*_ in RIG["fingers"] for i in range(1,4)]
BODY=["spine","chest","neck","head"]+["shoulder"+side for side in SIDES]
REST=neutral()
REST_POINTS=joints(REST)


def observation_metrics(frame):
    """Image-space activity unaffected by unstable monocular depth."""
    ob=frame.get("observation",{})
    pose=ob.get("pose")
    if not pose or min(pose[11][3],pose[12][3])<.38:
        return None
    p=np.asarray(pose)
    a=ob["aspect"]
    center=(p[11,:2]+p[12,:2])/2
    width=float(np.linalg.norm((p[11,:2]-p[12,:2])*[a,1]))
    if width<.06:
        return None
    result={"width":width,"center":center,"pose":p}
    feature=[]
    activity=0.
    for side,wrist in zip(SIDES,(15,16)):
        h=ob.get("hands",{}).get(side)
        point=np.asarray(h[0][:2]) if h is not None else p[wrist,:2]
        x,y=(point-center)*[a,1]/width
        available=h is not None or p[wrist,3]>=.32
        # A detected hand near the hips still contributes; invisible wrists
        # far beyond the bottom edge are characteristic of the neutral pose.
        level=max(0.,min(1.,(1.20-y)/.42)) if available and point[1]<1.04 else 0.
        if h is not None:
            level=max(level,.60)
        activity=max(activity,level)
        feature.extend([x,y] if available else [.65 if side=="L" else -.65,1.36])
        result[side]={"xy":[float(x),float(y)],"level":level,"observed":available,"hand":h is not None}
    result["feature"]=feature
    result["activity"]=activity
    return result


def continuous_track(times, observed, default, sigma, gap=.30, fade=.24, kind="vector"):
    """Interpolate short occlusions; ease long gaps into a declared rest value.

    Symmetric, time-based filtering suppresses jitter without delaying a sign.
    Observation flags remain unchanged outside this function.
    """
    base=np.asarray(default,dtype=float)
    output=np.repeat(base[None,:],len(times),axis=0)
    valid=np.array([value is not None for value in observed])
    ids=np.flatnonzero(valid)
    if not len(ids):
        return output
    values=np.array([observed[i] for i in ids],dtype=float)
    if kind=="quaternion":
        # q and -q encode the same rotation.
        for i in range(1,len(values)):
            if np.dot(values[i-1],values[i])<0:
                values[i]*=-1
    for column in range(values.shape[1]):
        output[:,column]=np.interp(times,times[ids],values[:,column])
    for i in np.flatnonzero(~valid):
        loc=np.searchsorted(ids,i)
        prev=ids[loc-1] if loc else None
        nxt=ids[loc] if loc<len(ids) else None
        if prev is not None and nxt is not None and times[nxt]-times[prev]<=gap:
            continue
        nearest=min((j for j in (prev,nxt) if j is not None),key=lambda j:abs(times[i]-times[j]),default=None)
        if nearest is None:
            output[i]=base
            continue
        q=values[np.searchsorted(ids,nearest)]
        target=base
        if kind=="quaternion" and np.dot(q,target)<0:
            target=-target
        u=np.clip(1-abs(times[i]-times[nearest])/fade,0,1)
        u=u*u*(3-2*u)
        output[i]=target*(1-u)+q*u
    # Isolated sign flips in monocular rotation, without smoothing true fast motion away.
    if kind in ("quaternion","direction"):
        output=normalize_rows(output,base)
        repaired=output.copy()
        for i in range(1,len(times)-1):
            a,b,c=output[i-1:i+2]
            if kind=="quaternion":
                if np.dot(a,c)<0:c=-c
                if np.dot(a,b)<0:b=-b
            if np.dot(a,c)>.91 and np.dot(a,b)<.75 and np.dot(b,c)<.75:
                repaired[i]=unit(a+c)
        output=repaired
    filtered=np.empty_like(output)
    for i,t in enumerate(times):
        begin=np.searchsorted(times,t-3*sigma)
        end=np.searchsorted(times,t+3*sigma,"right")
        local=output[begin:end].copy()
        weights=np.exp(-.5*((times[begin:end]-t)/sigma)**2)
        if kind=="quaternion":
            local[local@output[i]<0]*=-1
        filtered[i]=weights@local/weights.sum()
    if kind in ("quaternion","direction"):
        filtered=normalize_rows(filtered,base)
    return filtered


def normalize_rows(data,base):
    n=np.linalg.norm(data,axis=1)
    result=np.divide(data,np.maximum(n[:,None],1e-9))
    result[n<1e-8]=base
    return result


def measured_targets(frame,metric,calibration):
    """Retarget the visible X/Y positions plus a conservative Z estimate.

    Using the image plane anchors the hand relative to the signer's face and
    torso. MediaPipe world estimates provide depth only; joints never inherit
    noisy, frame-dependent bone lengths.
    """
    if metric is None:
        return {},{}
    ob=frame["observation"]
    p=metric["pose"];world=np.asarray(ob["world"])
    scale=.36/calibration
    center=metric["center"]
    aspect=ob["aspect"]
    depth_scale=.36/max(.18,float(np.linalg.norm(world[11,:3]-world[12,:3])))
    shoulder_depth=(world[11,2]+world[12,2])/2
    targets={};poles={}
    for side,wi,ei in (("L",15,13),("R",16,14)):
        m=metric[side]
        rawhand=ob.get("hands",{}).get(side)
        if m["observed"] and m["level"]>.08:
            xy=np.asarray(rawhand[0][:2]) if rawhand is not None else p[wi,:2]
            dx,dy=(xy-center)*[aspect,1]*scale
            depth=np.clip((world[wi,2]-shoulder_depth)*depth_scale*.47+.045,.045,.43)
            targets[side]=[float(dx),float(-dy),float(depth)]
        if p[ei,3]>=.35 and p[ei,1]<1.04:
            dx,dy=(p[ei,:2]-center)*[aspect,1]*scale
            depth=np.clip((world[ei,2]-shoulder_depth)*depth_scale*.55, -.11,.24)
            poles[side]=[float(dx),float(-dy),float(depth)]
    return targets,poles


def face_contact_adjustment(pose,measurement,metric,side,wrist_goal):
    """Preserve plausible face contact using the hand tip's image position.

    Monocular overlap is only evidence of proximity. Use a tapered, blended
    correction and keep the original observation to support manual checking.
    """
    if metric is None:
        return np.zeros(3)
    ob=measurement["observation"]
    hand=ob.get("hands",{}).get(side)
    if hand is None:
        return np.zeros(3)
    p=metric["pose"]
    if min(p[7,3],p[8,3])<.32:
        return np.zeros(3)
    scale=metric["width"];aspect=ob["aspect"]
    # Source landmarks and approximate corresponding points on the avatar.
    locations=[
        (p[0,:2],[0.,-.004,.081]),
        (p[2,:2],[.030,.024,.070]),(p[5,:2],[-.030,.024,.070]),
        (p[9,:2],[.026,-.040,.068]),(p[10,:2],[-.026,-.040,.068]),
        ((p[9,:2]+p[10,:2])/2+[0.,.045*scale],[0.,-.067,.055]),
        (p[7,:2]+[-.035*scale/aspect,-.10*scale],[.066,.047,.052]),
        (p[8,:2]+[.035*scale/aspect,-.10*scale],[-.066,.047,.052]),
    ]
    best=None
    for finger,index in (("index",8),("middle",12),("ring",16),("little",20)):
        tip=np.asarray(hand[index][:2])
        for point,anchor in locations:
            distance=float(np.linalg.norm((tip-point)*[aspect,1]))/scale
            if best is None or distance<best[0]:
                best=(distance,finger,anchor)
    if best is None or best[0]>=.16:
        return np.zeros(3)
    distance,finger,anchor=best
    pos=joints(pose)
    head=np.asarray(pos["head"])+rotate(anchor,pose["rotations"]["head"])
    offset=np.asarray(pos[finger+"3"+side])-pos["wrist"+side]
    delta=head-offset-wrist_goal
    # Keep the point only as close as warranted, especially if the recorded
    # hand is passing over the face in projection without touching it.
    weight=np.clip((.16-distance)/.10,0,1)
    weight=weight*weight*(3-2*weight)*.90
    distance3=float(np.linalg.norm(delta))
    if distance3>.22:
        delta*=.22/distance3
    return delta*weight


def prepare_motion(frames,measurements):
    """Return corrected keyframes and an audit of the automatic corrections."""
    if not frames:
        return frames,{}
    times=np.asarray([f["t"] for f in frames],dtype=float)
    metrics=[observation_metrics(m) for m in measurements]
    width=np.median([m["width"] for m in metrics if m is not None]) if any(m is not None for m in metrics) else .36
    targets=[];poles=[]
    for measurement,metric in zip(measurements,metrics):
        t,p=measured_targets(measurement,metric,width)
        targets.append(t);poles.append(p)
    fields={}
    for key in BODY+FINGERS:
        track=[]
        for m,metric in zip(measurements,metrics):
            value=m.get("directions",{}).get(key)
            # Most teaching videos omit the lower body. Upper torso remains
            # stable; preserve small measured shoulder rotations and head aim.
            if key in ("spine","chest"):
                value=unit([value[0]*.35, max(.85,value[1]), value[2]*.25]) if value is not None else None
            elif key.startswith("shoulder") and value is not None:
                sign=1 if key.endswith("L") else -1
                value=unit([sign*max(.75,abs(value[0])), np.clip(value[1],-.30,.20), np.clip(value[2],-.35,.35)])
            elif key=="head" and value is not None:
                value=unit([value[0]*.45,max(.75,value[1]),np.clip(value[2]*.35,-.22,.22)])
            track.append(value)
        sigma=.05 if key in FINGERS else .13
        fields[key]=continuous_track(times,track,REST["directions"][key],sigma,kind="direction")
    rotations={}
    for key in REST["rotations"]:
        observations=[r.get("rotations",{}).get(key) for r in measurements]
        rotations[key]=continuous_track(times,observations,REST["rotations"][key],.065 if key.startswith("hand") else .085,kind="quaternion")
    face_keys=sorted(set(REST["face"]).union(*(m.get("face",{}) for m in measurements)))
    expression_observations=[([m["face"].get(key,0.) for key in face_keys] if m.get("face") else None) for m in measurements]
    expressions=continuous_track(times,expression_observations,[0.]*len(face_keys),.045,fade=.18)
    wrist_tracks={};pole_tracks={}
    for side in SIDES:
        neutral_relative=lambda key: np.asarray(REST_POINTS[key+side])-REST_POINTS["chest"]
        wrist_tracks[side]=continuous_track(times,[t.get(side) for t in targets],neutral_relative("wrist"),.075,gap=.29,fade=.26)
        pole_tracks[side]=continuous_track(times,[p.get(side) for p in poles],neutral_relative("elbow"),.095,gap=.25,fade=.25)
    correction=[];violation_before=[];violation_after=[];contact_adjustments=[]
    output=[];goals=[];hints=[];contacts={side:[] for side in SIDES}
    for i,old in enumerate(frames):
        pose=deepcopy(old)
        pose["directions"]={**REST["directions"]}
        for key,track in fields.items():
            pose["directions"][key]=track[i].tolist()
        pose["rotations"]={key:track[i].tolist() for key,track in rotations.items()}
        pose["face"]={key:float(np.clip(value,0,1)) for key,value in zip(face_keys,expressions[i])}
        # Stable lower body when cropped, measured lower body only when all
        # segments are reliably visible. No speculative knee movement.
        for side in SIDES:
            if old["quality"].get("pose")=="measured":
                for part in ("hip","knee","ankle","heel","toe"):
                    k=part+side;pose["directions"][k]=old["directions"][k]
        finger_limits(pose["directions"])
        pos=joints(pose)
        chest=pos["chest"]
        goal={side:(np.asarray(chest)+wrist_tracks[side][i]).tolist() for side in SIDES}
        hint={side:(np.asarray(chest)+pole_tracks[side][i]).tolist() for side in SIDES}
        for side in SIDES:
            contacts[side].append(face_contact_adjustment(pose,measurements[i],metrics[i],side,np.asarray(goal[side])).tolist())
        goals.append(goal);hints.append(hint)
        output.append(pose)
    contacts={side:continuous_track(times,track,[0.,0.,0.],.07) for side,track in contacts.items()}
    for i,pose in enumerate(output):
        for side in SIDES:
            delta=contacts[side][i]
            goals[i][side]=(np.asarray(goals[i][side])+delta).tolist()
        contact_adjustments.append(max(float(np.linalg.norm(contacts[side][i])) for side in SIDES))
        # The old measurement may put the hand through the torso; report the
        # correction instead of conflating geometrical fit with PJM accuracy.
        violation_before.append(hand_violation(frames[i]))
        correction.append(constrain(pose,goals[i],hints[i]))
        violation_after.append(hand_violation(pose))
    active=[m for m in metrics if m is not None and m["activity"]>.35]
    active_indices=[i for i,m in enumerate(metrics) if m is not None and m["activity"]>.35]
    detected_active=sum(any(measurements[i]["quality"].get("hand"+s)=="measured" for s in SIDES) for i in active_indices)
    expected=sum(sum(m[s]["level"]>.35 for s in SIDES) for m in active)
    detected=sum(sum(m[s]["level"]>.35 and measurements[i]["quality"].get("hand"+s)=="measured" for s in SIDES)
                 for i,m in enumerate(metrics) if m is not None and m["activity"]>.35)
    return output,{
        "activeFrames":len(active),"frames":len(frames),"activeHandsMeasured":round(detected/max(1,expected),4),
        "activeFramesAtLeastOneHand":round(detected_active/max(1,len(active)),4),
        "bodyMeasured":round(sum(f["quality"].get("pose") in ("measured","partial") for f in frames)/len(frames),4),
        "faceMeasured":round(sum(f["quality"].get("face") in ("measured","partial") for f in frames)/len(frames),4),
        "frontViolationBefore":round(max(violation_before),6),
        "frontViolationAfter":round(max(violation_after),6),
        "maxWristCorrection":round(max(correction),5),
        "correctedFrames":sum(v>.002 for v in correction),
        "faceProximityAdjustedFrames":sum(v>.005 for v in contact_adjustments)
    }
