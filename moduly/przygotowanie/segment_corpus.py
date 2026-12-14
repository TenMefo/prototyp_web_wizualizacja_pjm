"""Find repeated signing movements within caption windows and ordered lesson labels."""
from dataclasses import dataclass
from functools import lru_cache
import math
from pathlib import Path
import re
import subprocess
import json

import numpy as np
from motion import observation_metrics
from subtitles import read_sidecar


@dataclass
class Segment:
    label: str
    start: float
    end: float
    cue: int
    variant: int
    label_source: str
    confidence: str
    caption_start: float | None = None
    caption_end: float | None = None


def activity_groups(times,metrics):
    activity=np.asarray([m["activity"] if m else 0. for m in metrics])
    z=activity>.35
    edges=np.flatnonzero(np.diff(np.r_[False,z,False]))
    groups=[]
    for a,b in zip(edges[::2],edges[1::2]):
        if groups and times[a]-times[groups[-1][1]-1]<.45:
            groups[-1]=(groups[-1][0],b)
        else:
            groups.append((a,b))
    return [(a,b) for a,b in groups if times[b-1]-times[a]>=.36]


def repeat_distance(first,second,metrics):
    def signature(group):
        a,b=group
        values=[m["feature"] for m in metrics[a:b] if m is not None]
        if len(values)<2:
            return None
        arr=np.asarray(values)
        old=np.linspace(0,1,len(arr));new=np.linspace(.08,.92,13)
        return np.stack([np.interp(new,old,arr[:,col]) for col in range(4)],axis=1)
    a,b=signature(first),signature(second)
    if a is None or b is None:
        return 2.
    return float(np.sqrt(np.mean((a-b)**2)))


def expand(group,times,lo,hi):
    a,b=group
    return max(lo,float(times[a]-.22)),min(hi,float(times[b-1]+.26))


def subtitle_segments(path,times,metrics,groups,duration):
    _,cues=read_sidecar(path.with_suffix(".pl.srt"),duration)
    segments=[]
    for index,c in enumerate(cues):
        prev=cues[index-1].end if index else 0.
        nxt=cues[index+1].start if index+1<len(cues) else duration
        lo=max(0.,c.start-.45,prev)
        hi=min(duration,c.end+.40,nxt)
        # A cue owns a motion whose midpoint falls inside its interval (or
        # whose time overlaps by a majority). Prevent cross-caption leakage.
        matches=[g for g in groups if c.start<=.5*(times[g[0]]+times[g[1]-1])<c.end]
        common=dict(label=c.label,cue=c.number,label_source="srt",caption_start=c.start,caption_end=c.end)
        if len(matches)==2:
            a,b=matches
            gap=times[b[0]]-times[a[1]-1]
            similarity=repeat_distance(a,b,metrics)
            lengths=[times[g[1]-1]-times[g[0]] for g in matches]
            if gap>=.45 and max(lengths)/max(.1,min(lengths))<3.5 and similarity<=.70:
                between=float((times[a[1]-1]+times[b[0]])/2)
                for repeat,g in enumerate(matches,1):
                    start,end=expand(g,times,lo if repeat==1 else between,between if repeat==1 else hi)
                    segments.append(Segment(start=start,end=end,variant=repeat,confidence="repeat-auto",**common))
                continue
        if matches:
            start,_=expand(matches[0],times,lo,hi);_,end=expand(matches[-1],times,lo,hi)
            if end-start<.3:
                start,end=c.start,c.end
            segments.append(Segment(start=start,end=end,variant=1,confidence="single-auto" if len(matches)==1 else "caption-whole",**common))
        else:
            segments.append(Segment(start=c.start,end=c.end,variant=1,confidence="no-activity",**common))
    return segments,len(cues)


def metadata_labels(path):
    response=subprocess.run(["ffprobe","-v","error","-show_entries","format_tags=DESCRIPTION","-of","json",str(path)],
                            capture_output=True,text=True,check=True,timeout=20)
    text=json.loads(response.stdout).get("format",{}).get("tags",{}).get("DESCRIPTION","")
    lines=[line.strip() for line in text.splitlines()]
    labels=[line for line in lines if 0<len(line)<=120 and "http" not in line.lower() and "Spodobała Ci się" not in line]
    # The supplied title in lesson 43 is visibly truncated in the source description.
    if "Lekcja 43 " in path.name:
        labels=["Karta dań" if label.casefold()=="karta da" else label for label in labels]
    return labels


def partition(groups,count,times,metrics,duration):
    """Align ordered source labels with detected chunks, favour two examples per label."""
    n=len(groups)
    if not count or n<count or n>count*4:
        return None
    if n==2*count:
        return [groups[i:i+2] for i in range(0,n,2)]
    expected=duration/count
    @lru_cache(None)
    def solve(index,left):
        if left==0:
            return (0.,()) if index==n else (math.inf,())
        best=(math.inf,())
        for size in range(1,5):
            end=index+size
            if end>n or not left-1<=n-end<=4*(left-1):
                continue
            chunk=groups[index:end]
            duration_est=times[chunk[-1][1]-1]-times[chunk[0][0]]
            cost=.95*abs(size-2)+.35*abs(math.log(max(.4,duration_est)/(max(.5,expected*.75))))
            if size==2:
                cost+=min(1.4,repeat_distance(*chunk,metrics))
            else:
                cost+=.25
            if end<n:
                pause=times[groups[end][0]]-times[groups[end-1][1]-1]
                cost-=min(.65,pause*.19)
            # Keep alignment from drifting very far from ordinal position.
            cost+=.18*abs((count-left+1)/count-times[chunk[-1][1]-1]/duration)
            future,boundaries=solve(end,left-1)
            if cost+future<best[0]:
                best=(cost+future,(size,*boundaries))
        return best
    value,sizes=solve(0,count)
    if not math.isfinite(value):
        return None
    out=[];index=0
    for size in sizes:
        out.append(groups[index:index+size]);index+=size
    return out


def untimed_segments(path,times,metrics,groups,duration):
    labels=metadata_labels(path)
    aligned=partition(groups,len(labels),times,metrics,duration)
    if aligned is None:
        return [Segment(f"Lekcja {path.name.split()[1]} - fragment {i}",*expand(g,times,0.,duration),i,1,
                        "unlabelled","unlabelled") for i,g in enumerate(groups,1)],len(labels),"unlabelled"
    exact=len(groups)==2*len(labels)
    segments=[]
    for index,(label,chunk) in enumerate(zip(labels,aligned),1):
        lo=0. if index==1 else (times[aligned[index-2][-1][1]-1]+times[chunk[0][0]])/2
        hi=duration if index==len(aligned) else (times[chunk[-1][1]-1]+times[aligned[index][0][0]])/2
        confidence="metadata-pairs" if exact else "metadata-estimated"
        if len(chunk)==2 and repeat_distance(*chunk,metrics)<=.85:
            mid=float((times[chunk[0][1]-1]+times[chunk[1][0]])/2)
            for repeat,g in enumerate(chunk,1):
                segments.append(Segment(label,*expand(g,times,float(lo) if repeat==1 else mid,mid if repeat==1 else float(hi)),
                                        index,repeat,"description",confidence))
        else:
            start,_=expand(chunk[0],times,float(lo),float(hi));_,end=expand(chunk[-1],times,float(lo),float(hi))
            segments.append(Segment(label,start,end,index,1,"description",confidence))
    return segments,len(labels),("ordered-pairs" if exact else "estimated")


def segment_recording(path,raw):
    samples=raw["samples"];duration=raw["duration"]
    times=np.asarray([f["t"] for f in samples])
    metrics=[observation_metrics(f) for f in samples]
    groups=activity_groups(times,metrics)
    if path.with_suffix(".pl.srt").is_file():
        segments,count=subtitle_segments(path,times,metrics,groups,duration)
        mode="srt"
    else:
        segments,count,mode=untimed_segments(path,times,metrics,groups,duration)
    return segments,{"labelCount":count,"activityGroups":len(groups),"segmentation":mode,"clipsPlanned":len(segments)}
