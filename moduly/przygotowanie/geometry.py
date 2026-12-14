"""Fixed-length arm IK and a front-side envelope for signing space."""
from math import acos, atan2, cos, hypot, pi, sin, sqrt

from convert import RIG, neutral, unit
from skeleton_preview import BONES, DIGITS, add, cross, dot, joints, rotate, scale

LENGTH={name:length for name,_,length in BONES}
UPPER=LENGTH["elbowL"]
LOWER=LENGTH["wristL"]
REACH=UPPER+LOWER-.001
MIN_REACH=abs(UPPER-LOWER)+.001
# Measurements are in metres; keep the entire hand in the signing half-space.
FRONT=.012
TORSO_RADIUS=.115
HEAD_RADIUS=.080
DIGITS_BY_SIDE={s:[item for item in DIGITS if item[-1]==s] for s in ("L","R")}
AXES=([1.,0.,0.],[0.,1.,0.],[0.,0.,1.])


def sub(a,b):return [x-y for x,y in zip(a,b)]
def clamp(x,lo,hi):return min(hi,max(lo,x))


def cylinder_surface(points,x,y):
    chest,pelvis,head=points["chest"],points["pelvis"],points["head"]
    result=chest[2]+FRONT
    if pelvis[1]-.025<=y<=chest[1]+.025:
        fraction=clamp((y-pelvis[1])/max(.001,chest[1]-pelvis[1]),0.,1.)
        cx=pelvis[0]+(chest[0]-pelvis[0])*fraction
        cz=pelvis[2]+(chest[2]-pelvis[2])*fraction
        radius=.145+.045*fraction
        lateral=(x-cx)/radius
        if abs(lateral)<1:
            result=max(result,cz+TORSO_RADIUS*sqrt(1-lateral*lateral)+.012)
    head_radial=((x-head[0])/.087)**2+((y-head[1])/.10)**2
    if head_radial<1:
        result=max(result,head[2]+HEAD_RADIUS*sqrt(1-head_radial)+.005)
    return result


def fit_wrist(s,target,min_z):
    """Closest direction to target while remaining in front and within reach."""
    d=sub(target,s)
    dz=clamp(max(d[2],min_z-s[2]),-REACH+.00001,REACH-.00001)
    xy=hypot(d[0],d[1])
    max_xy=sqrt(max(0.,REACH**2-dz**2))
    if xy>max_xy:
        d[0]*=max_xy/xy
        d[1]*=max_xy/xy
    d[2]=dz
    if hypot(*d)<MIN_REACH:
        d[1]=-sqrt(max(0.,MIN_REACH**2-d[2]**2))
        d[0]=0.
    return add(s,d)


def elbow_ik(s,w,pole,side,points):
    direction=unit(sub(w,s))
    distance=hypot(*sub(w,s))
    along=(UPPER*UPPER-LOWER*LOWER+distance*distance)/(2*distance)
    height=sqrt(max(0,UPPER*UPPER-along*along))
    source=sub(pole,s)
    tangent=unit(sub(source,scale(direction,dot(source,direction))))
    if tangent is None:
        source=[1 if side=="L" else -1,-.6,.10]
        tangent=unit(sub(source,scale(direction,dot(source,direction))))
    if tangent is None:
        tangent=unit(cross(direction,next(a for a in AXES if abs(dot(a,direction))<.8)))
    other=cross(direction,tangent)
    center=add(s,scale(direction,along))
    def candidate(a):
        bend=add(scale(tangent,cos(a)),scale(other,sin(a)))
        e=add(center,scale(bend,height))
        violations=0.
        # Upper arm attaches to shoulder; check the free forearm, not the shoulder joint.
        for f in (0.,.33,.67):
            p=add(scale(e,1-f),scale(w,f))
            if abs(p[0]-points["chest"][0])<.18 and points["pelvis"][1]<p[1]<points["chest"][1]:
                violations+=max(0.,cylinder_surface(points,p[0],p[1])-p[2])
        return violations*20+abs(a)*.05,e
    best=candidate(0.)
    if best[0]>1e-6:
        best=min([best,*[candidate(k*pi/6) for k in range(-5,7) if k]],key=lambda c:c[0])
    return best[1]


def constrain(frame, targets=None, poles=None):
    """Mutate directions, preserving bone lengths and hand orientation.

    Targets may come from image-plane retargeting. With no targets, project the
    currently represented pose. Three-dimensional depth remains an estimate.
    """
    pts=joints(frame)
    max_correction=0.
    for side in ("L","R"):
        s=pts["shoulder"+side]
        original=(targets or {}).get(side,pts["wrist"+side])
        pole=(poles or {}).get(side,pts["elbow"+side])
        offsets=[sub(pts[name],pts["wrist"+side]) for name,_,_,_ in DIGITS_BY_SIDE[side]]
        offsets.append([0.,0.,0.])
        w=fit_wrist(s,original,pts["chest"][2]+FRONT-min(p[2] for p in offsets))
        # Fixed hand geometry: translate the wrist far enough forward for all
        # fingers and palm bases. Iterate because reach limits change X/Y.
        for _ in range(4):
            needed=max(cylinder_surface(pts,w[0]+p[0],w[1]+p[1])-p[2] for p in offsets)
            if w[2]>=needed-1e-7:
                break
            w=fit_wrist(s,w,needed+.002)
        # Unreachable extreme shoulder/hand poses: move wrist near shoulder
        # projection while retaining clearance, instead of elongating the arm.
        if any(w[2]+p[2]<cylinder_surface(pts,w[0]+p[0],w[1]+p[1])-1e-7 for p in offsets):
            required=max(cylinder_surface(pts,w[0]+p[0],w[1]+p[1])-p[2] for p in offsets)
            w=fit_wrist(s,[s[0],s[1]-.1,s[2]+REACH*.9],required+.008)
        e=elbow_ik(s,w,pole,side,pts)
        frame["directions"]["elbow"+side]=unit(sub(e,s))
        frame["directions"]["wrist"+side]=unit(sub(w,e))
        max_correction=max(max_correction,hypot(*sub(w,original)))
    return max_correction


def hand_violation(frame):
    pts=joints(frame)
    violations=[]
    for side in ("L","R"):
        for name in ["wrist"+side,*[item[0] for item in DIGITS_BY_SIDE[side]]]:
            x,y,z=pts[name]
            violations.append(max(0.,cylinder_surface(pts,x,y)-z))
    return max(violations,default=0.)


def finger_limits(directions):
    """Clamp improbable PIP/DIP hyperextension or sharp side-to-side changes."""
    def angles(d):
        return atan2(d[0],hypot(d[1],d[2])),atan2(d[2],d[1])
    def vector(spread,flex):
        return [sin(spread),cos(spread)*cos(flex),cos(spread)*sin(flex)]
    rad=pi/180
    for side in ("L","R"):
        for finger,_,_,_ in RIG["fingers"]:
            last=None
            for j in range(1,4):
                key=f"{finger}{j}{side}"
                d=directions[key]
                if finger=="thumb":
                    if last is not None and dot(d,last)<cos(110*rad):
                        tangent=unit(sub(d,scale(last,dot(d,last))))
                        if tangent is None:
                            tangent=unit(cross(last,next(a for a in AXES if abs(dot(a,last))<.8)))
                        d=add(scale(last,cos(110*rad)),scale(tangent,sin(110*rad)))
                    last=d
                    directions[key]=d
                    continue
                spread,flex=angles(d)
                if last is None:
                    spread=clamp(spread,-42*rad,42*rad)
                    flex=clamp(flex,-25*rad,115*rad)
                else:
                    old_spread,old_flex=last
                    difference=(flex-old_flex+pi)%(2*pi)-pi
                    flex=old_flex+clamp(difference,-15*rad,(105 if j==2 else 85)*rad)
                    spread=clamp(spread,old_spread-17*rad,old_spread+17*rad)
                directions[key]=vector(spread,flex)
                last=(spread,flex)
