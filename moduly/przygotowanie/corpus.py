"""Resumable local analysis of the recordings in Migaj."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
import argparse
import gzip
import json
from pathlib import Path
import re
import sys
from time import monotonic

from convert import Detector, ROOT
from video import VideoReader

RECORDINGS=ROOT/"dane/zrodla/Migaj"
DATA=ROOT/"dane"
RAW=DATA/"pomiary"
SAMPLE_FPS=15
CAPTURE_VERSION=2


def lesson_number(path):
    return int(re.search(r"Lekcja (\d+)",path.name).group(1))


def raw_path(lesson):
    return RAW/f"{lesson:02d}.json.gz"


def capture(path):
    import cv2
    cv2.setNumThreads(1)
    number=lesson_number(path)
    dest=raw_path(number)
    if dest.exists():
        try:
            with gzip.open(dest,"rt",encoding="utf-8") as f:
                header=json.load(f)
            if header["captureVersion"]==CAPTURE_VERSION and header["file"]==path.name and header["bytes"]==path.stat().st_size:
                return number,len(header["samples"]),0
        except (OSError,ValueError,KeyError):
            pass
    started=monotonic()
    with ExitStack() as stack:
        reader=VideoReader(path)
        stack.callback(reader.close)
        detector=Detector(stack,video=True)
        samples=[]
        target=0.
        previous=-1
        while (item:=reader.read()) is not None:
            t,frame=item
            if t+1e-6<target:
                continue
            while target<=t+1e-6:
                target+=1/SAMPLE_FPS
            rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
            actual=max(previous+1,round(t*1000))
            previous=actual
            measurement=detector.measure_rgb(rgb,actual)
            samples.append({"t":round(t,6),**measurement})
        if len(samples)<2:
            raise ValueError("Za mało klatek")
        result={"captureVersion":CAPTURE_VERSION,"lesson":number,"file":path.name,"bytes":path.stat().st_size,
                "fps":SAMPLE_FPS,"duration":reader.duration,"samples":samples}
    tmp=dest.with_suffix(".tmp")
    with gzip.open(tmp,"wt",encoding="utf-8",compresslevel=3) as f:
        json.dump(result,f,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    tmp.replace(dest)
    return number,len(samples),round(monotonic()-started,1)


def run_capture(workers):
    RAW.mkdir(parents=True,exist_ok=True)
    videos=sorted(RECORDINGS.glob("*.mkv"),key=lesson_number)
    failures={}
    print("START",len(videos),"lekcji, procesy:",workers,flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        tasks={pool.submit(capture,path):path for path in videos}
        for task in as_completed(tasks):
            path=tasks[task]
            try:
                print("OK",*task.result(),flush=True)
            except Exception as exc:
                failures[path.name]=str(exc)
                print("BŁĄD",path.name,str(exc),flush=True)
    print("ZAKOŃCZONO POMIAR. Błędy:",len(failures),flush=True)
    (DATA/"capture-failures.json").write_text(json.dumps(failures,ensure_ascii=False,indent=2),encoding="utf-8")
    return not failures


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=4)
    args=parser.parse_args()
    raise SystemExit(0 if run_capture(args.workers) else 1)
