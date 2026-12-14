"""Build a browsable, reproducible local gesture library from captured lessons."""
from collections import Counter
from dataclasses import asdict
import argparse
from bisect import bisect_left
import gzip
import hashlib
import json
from pathlib import Path
import re
import time

from convert import assemble
from corpus import DATA, RECORDINGS, RAW, lesson_number, raw_path
from segment_corpus import segment_recording
from subtitles import slug

LIB=DATA/"biblioteka"
REPORTS=DATA/"raporty-lekcji"
VERSION="fixed-rig-front-contact-v2"


def write(path,payload,pretty=False):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,indent=2 if pretty else None,
                              separators=None if pretty else (",",":")),encoding="utf-8")
    tmp.replace(path)


def compact(value):
    if isinstance(value,float):
        return round(value,7)
    if isinstance(value,list):
        return [compact(v) for v in value]
    if isinstance(value,dict):
        return {k:compact(v) for k,v in value.items()}
    return value


def aliases(label):
    return [part.strip() for part in label.split("/") if part.strip()] if "/" in label else []


def rank(quality,segment):
    capture = quality["activeHandsMeasured"]
    valid = quality["bodyMeasured"]
    score=round(.7*capture+.17*valid+.13*quality["faceMeasured"],4)
    if segment.label_source=="description":
        score-=.14 if segment.confidence=="metadata-pairs" else .24
    if segment.confidence=="no-activity" or segment.label_source=="unlabelled":
        score-=.45
    if quality["frontViolationAfter"]>.00005:
        score-=.4
    return max(0.,round(score,4))


def build_one(video):
    number=lesson_number(video)
    source=raw_path(number)
    reportfile=REPORTS/f"{number:02d}.json"
    if reportfile.exists():
        old=json.loads(reportfile.read_text())
        if old.get("version")==VERSION and old.get("rawMtime")==source.stat().st_mtime_ns and all((LIB/(c["id"]+".json")).is_file() for c in old["clips"]):
            return old
    started=time.monotonic()
    with gzip.open(source,"rt",encoding="utf-8") as f:
        raw=json.load(f)
    segments,summary=segment_recording(video,raw)
    digest=hashlib.sha256(video.read_bytes()).hexdigest()
    times=[f["t"] for f in raw["samples"]]
    clips=[];failures=[]
    for seg in segments:
        clip_id=f"l{number:02d}-{seg.cue:03d}-{seg.variant:02d}-{slug(seg.label)}"
        begin=bisect_left(times,seg.start)
        end=bisect_left(times,seg.end)
        ms=raw["samples"][begin:end]
        try:
            if len(ms)<2:
                raise ValueError("Za mało próbek")
            start=ms[0]["t"]
            clip=assemble(seg.label,[(None,m["t"]-start) for m in ms],ms,source_type="local-corpus")
            clip["id"]=clip_id
            clip["aliases"]=aliases(seg.label)
            clip["source"].update(file=video.name,sha256=digest,lesson=number,artist="Migam",
                                  url="https://www.youtube.com/watch?v="+re.search(r"\[([^\]]+)\]",video.name)[1],
                                  startSeconds=seg.start,endSeconds=seg.end,captionStart=seg.caption_start,captionEnd=seg.caption_end,
                                  cue=seg.cue,variant=seg.variant,labelSource=seg.label_source,segmentation=seg.confidence,
                                  rights={"basis":"user-attested private permission from recording owners","usage":"noncommercial-local-prototype","redistribution":"not-confirmed"})
            for f,m in zip(clip["frames"][1:-1],ms):
                f["sourceTime"]=m["t"]
            q=clip["motionQuality"]
            score=rank(q,seg)
            recommended=score>=.78 and q["activeFrames"]>5 and q["frontViolationAfter"]<=.00005 and seg.label_source=="srt"
            clip["qualityStatus"]="prepared" if recommended else "needs-review"
            write(LIB/(clip_id+".json"),compact(clip))
            clips.append({"id":clip_id,"word":seg.label,"aliases":clip["aliases"],"lesson":number,"lessonTitle":video.stem.split(" [")[0],
                          "variant":seg.variant,"duration":round(clip["frames"][-1]["t"],3),"quality":q,
                          "score":score,"status":clip["qualityStatus"],"labelSource":seg.label_source,
                          "segmentation":seg.confidence,"review":"draft"})
        except (ValueError,RuntimeError,TypeError,OverflowError) as exc:
            failures.append({**asdict(seg),"error":str(exc)})
    report={"lesson":number,"file":video.name,"version":VERSION,"rawMtime":source.stat().st_mtime_ns,
            "samples":len(times),**summary,"clips":clips,"failures":failures,
            "seconds":round(time.monotonic()-started,1)}
    write(reportfile,report,pretty=True)
    return report


def rebuild_index():
    reports=[json.loads(p.read_text()) for p in sorted(REPORTS.glob("*.json"))]
    clips=[clip for report in reports for clip in report["clips"]]
    clips.sort(key=lambda clip:(-clip["score"],clip["word"].casefold(),clip["id"]))
    stats={"lessons":len(reports),"clips":len(clips),"names":len({c["word"].casefold() for c in clips}),
           "prepared":sum(c["status"]=="prepared" for c in clips),"needsReview":sum(c["status"]=="needs-review" for c in clips),
           "srtClips":sum(c["labelSource"]=="srt" for c in clips),
           "descriptionClips":sum(c["labelSource"]=="description" for c in clips),
           "sourceSamples":sum(report["samples"] for report in reports),
           "failedSegments":sum(len(report["failures"]) for report in reports),
           "frontViolations":sum(c["quality"]["frontViolationAfter"]>.00005 for c in clips)}
    write(LIB/"index.json",{"version":1,"processing":VERSION,"stats":stats,"clips":clips})
    return stats


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    LIB.mkdir(parents=True,exist_ok=True);REPORTS.mkdir(parents=True,exist_ok=True)
    videos=sorted(RECORDINGS.glob("*.mkv"),key=lesson_number)
    pending=videos[:]
    print("BUDOWA BIBLIOTEKI",len(pending),flush=True)
    while pending:
        available=[p for p in pending if raw_path(lesson_number(p)).exists()]
        for video in available:
            report=build_one(video)
            pending.remove(video)
            stats=rebuild_index()
            print("OK lekcja",report["lesson"],"klipy",len(report["clips"]),"błędy",len(report["failures"]),"s",report["seconds"],"razem",stats["clips"],flush=True)
        if not pending or not args.watch or (DATA/"capture-failures.json").exists() and not available:
            break
        if not available:
            time.sleep(3)
    stats=rebuild_index()
    print("GOTOWE",json.dumps(stats,ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
