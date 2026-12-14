"""Tk preview of the same fixed-length rig used by the web editor."""
from bisect import bisect_right
from math import acos, cos, hypot, sin
from time import monotonic
import tkinter as tk

from convert import RIG, neutral, unit

COLORS = {"L": "#7250ad", "R": "#a34c29"}
INK = "#263e48"
BONES = [(name, parent, hypot(*rest)) for name, parent, rest, _ in RIG["body"]]
DIGITS = []
paired = {name for name, *_ in RIG["paired"]}
for side, sign in (("L", 1), ("R", -1)):
    for name, parent, rest, _ in RIG["paired"]:
        BONES.append((name+side, parent+side if parent in paired else parent, hypot(*rest)))
    for finger, base, lengths, _ in RIG["fingers"]:
        DIGITS.append((finger+"0"+side, "wrist"+side, [base[0]*sign, *base[1:]], side))
        for index, length in enumerate(lengths):
            DIGITS.append((f"{finger}{index+1}{side}", f"{finger}{index}{side}", length, side))


def add(a,b):
    return [x+y for x,y in zip(a,b)]


def scale(v,factor):
    return [x*factor for x in v]


def dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def rotate(v,q):
    u=q[:3]
    uv=cross(u,v)
    return add(v,scale(add(scale(uv,q[3]),cross(u,uv)),2))


def slerp(a,b,t, quaternion=False):
    cosine=max(-1,min(1,dot(a,b)))
    if quaternion and cosine<0:
        b=scale(b,-1)
        cosine=-cosine
    if cosine>.9995:
        return unit(add(scale(a,1-t),scale(b,t))) or a
    tangent=unit(add(b,scale(a,-cosine)))
    if tangent is None:
        tangent=unit(cross(a,[1,0,0] if abs(a[0])<.8 else [0,1,0]))
    angle=acos(cosine)*t
    return add(scale(a,cos(angle)),scale(tangent,sin(angle)))


def joints(frame):
    points={"pelvis":frame["root"]}
    for name,parent,length in BONES:
        points[name]=add(points[parent],scale(frame["directions"][name],length))
    for name,parent,offset,side in DIGITS:
        local=offset if isinstance(offset,list) else scale(frame["directions"][name],offset)
        points[name]=add(points[parent],rotate(local,frame["rotations"]["hand"+side]))
    return points


def interpolate(a,b,t):
    amount=(t-a["t"])/(b["t"]-a["t"])
    if a.get("boundary") or b.get("boundary"):
        amount=amount*amount*(3-2*amount)
    return {
        "root":add(scale(a["root"],1-amount),scale(b["root"],amount)),
        "directions":{key:slerp(value,b["directions"][key],amount) for key,value in a["directions"].items()},
        "rotations":{key:slerp(value,b["rotations"][key],amount,True) for key,value in a["rotations"].items()},
        "face":{key: a["face"].get(key,0)*(1-amount)+b["face"].get(key,0)*amount for key in RIG["face"]},
    }


class SkeletonPreview(tk.Canvas):
    def __init__(self,parent):
        super().__init__(parent,background="#f3eff9",highlightthickness=0,width=220,height=210)
        self.pose=neutral()
        self.timer=None
        self.bind("<Configure>",lambda _:self.draw(self.pose))

    def stop(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer=None

    def live(self,measurement):
        pose=neutral()
        for field in ("directions","rotations","face"):
            pose[field].update(measurement[field])
        from geometry import constrain,finger_limits
        from motion import observation_metrics, measured_targets
        metric=observation_metrics(measurement)
        finger_limits(pose["directions"])
        if metric is None:
            constrain(pose)
        else:
            targets,poles=measured_targets(measurement,metric,metric["width"])
            chest=joints(pose)["chest"]
            constrain(pose,{k:add(v,chest) for k,v in targets.items()},{k:add(v,chest) for k,v in poles.items()})
        self.draw(pose)

    def play(self,clip,on_time=None):
        self.stop()
        frames=clip["frames"]
        times=[frame["t"] for frame in frames]
        began=monotonic()
        def step():
            now=monotonic()-began
            if now>=times[-1]:
                self.timer=None
                self.draw(frames[-1])
                if on_time is not None:
                    on_time(times[-1])
                return
            index=min(len(frames)-2,bisect_right(times,now)-1)
            self.draw(interpolate(frames[index],frames[index+1],now))
            if on_time is not None:
                on_time(now)
            self.timer=self.after(33,step)
        step()

    def draw(self,pose):
        # Playback interpolation can briefly move a finger behind the body
        # even when the two neighbouring keyframes are both safe.
        from geometry import constrain,hand_violation
        if hand_violation(pose)>.00001:
            from copy import deepcopy
            pose=deepcopy(pose)
            constrain(pose)
        self.pose=pose
        self.delete("all")
        width,height=self.winfo_width(),self.winfo_height()
        if width<5 or height<5:
            return
        factor=min(width/1.82,height/2.06)
        def project(p):
            x,y,_=p
            return width/2+x*factor,height/2-(y-.9)*factor
        floor=project([0,0,0])[1]
        self.create_line(0,floor,width,floor,fill="#d5c6e7")
        points=joints(pose)
        for name,parent,*_ in BONES+DIGITS:
            a,b=project(points[parent]),project(points[name])
            color=COLORS.get(name[-1],INK)
            finger=name[:-1][-1:].isdigit()
            self.create_line(*a,*b,fill=color,width=2 if finger else 4,capstyle="round")
            radius=1.5 if finger else 2.6
            self.create_oval(b[0]-radius,b[1]-radius,b[0]+radius,b[1]+radius,fill=color,outline="")
        head=points["head"]
        x,y=project(head)
        size=.076*factor
        self.create_oval(x-size,y-size,x+size,y+size,fill="#e6dcf2",outline=INK,width=1.6)
        face=pose["face"]
        def feature(px,py,pz):
            return project(add(head,rotate([px,py,pz],pose["rotations"]["head"])))
        for sign,side in ((-1,"Right"),(1,"Left")):
            ex,ey=feature(sign*.027,.014,.07)
            if face.get("eyeBlink"+side,0)>.55:
                self.create_line(ex-2,ey,ex+2,ey,fill=INK,width=1.5)
            else:
                self.create_oval(ex-1.6,ey-1.6,ex+1.6,ey+1.6,fill=INK,outline="")
        self.create_line(*feature(-.021,-.029,.067),*feature(0,-.031-.026*face.get("jawOpen",0),.073),
                         *feature(.021,-.029,.067),fill=INK,width=1.5)
