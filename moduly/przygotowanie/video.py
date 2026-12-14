"""Local video decoding and extraction for a selected half-open time range."""
from contextlib import ExitStack
from math import isfinite
from pathlib import Path

from camera import FPS, MAX_SECONDS
from convert import Detector, assemble, validate_word


class VideoReader:
    def __init__(self, path):
        import cv2
        self.cv2=cv2
        self.capture=cv2.VideoCapture(str(path))
        try:
            self.fps=self.capture.get(cv2.CAP_PROP_FPS)
            self.count=self.capture.get(cv2.CAP_PROP_FRAME_COUNT)
            if not self.capture.isOpened() or not all(isfinite(x) and x>0 for x in (self.fps,self.count)):
                raise ValueError("Nie można odczytać obrazu lub czasu trwania tego filmu.")
            self.duration=self.count/self.fps
            self.previous=-1.
            self.current=None
            self.following=None
        except Exception:
            self.close()
            raise

    def close(self):
        self.capture.release()

    def seek(self, time):
        self.capture.set(self.cv2.CAP_PROP_POS_MSEC,max(0.,time)*1000)
        self.previous=-1.
        self.current=self.following=None

    def read(self):
        ok, frame=self.capture.read()
        if not ok:
            return None
        timestamp=self.capture.get(self.cv2.CAP_PROP_POS_MSEC)/1000
        index=self.capture.get(self.cv2.CAP_PROP_POS_FRAMES)-1
        if not isfinite(timestamp) or timestamp<0 or timestamp<=self.previous or (timestamp==0 and index>0):
            timestamp=max(index/self.fps,self.previous+1/self.fps,0.)
        self.previous=timestamp
        return timestamp,frame

    def frame_at(self,t):
        """Return the frame at or immediately before t for a source preview."""
        if self.current is None or t<self.current[0] or t-self.current[0]>.6:
            self.seek(t-.20)
            self.current=self.read()
            self.following=self.read()
        if self.current is None:
            return None
        while self.following is not None and self.following[0] <= t:
            self.current,self.following=self.following,self.read()
        return self.current[1]


def validate_range(start,end,duration,*,for_export=False):
    if not all(isfinite(t) for t in (start,end)) or not 0<=start<end<=duration+1e-6:
        raise ValueError("Ustaw początek i koniec fragmentu w granicach filmu.")
    if for_export and end-start>MAX_SECONDS:
        raise ValueError(f"Wybierz fragment do {MAX_SECONDS} s.")


def prepare_fragment(path, word, start, end, mirror=False, progress=lambda *_:None):
    validate_word(word)
    with ExitStack() as stack:
        reader=VideoReader(path)
        stack.callback(reader.close)
        validate_range(start,end,reader.duration,for_export=True)
        detector=Detector(stack,video=True)
        reader.seek(start-.25)
        entries,measurements,source_times=[],[],[]
        first=None
        last_timestamp=-1
        target=start
        while (item:=reader.read()) is not None:
            timestamp, frame=item
            if timestamp>=end:
                break
            if timestamp+1e-6<target:
                continue
            if first is None:
                first=timestamp
            cv2=reader.cv2
            rgb=cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)
            if mirror:
                rgb=cv2.flip(rgb,1)
            height,width=rgb.shape[:2]
            if max(height,width)>1600:
                factor=1600/max(height,width)
                rgb=cv2.resize(rgb,(max(1,round(width*factor)),max(1,round(height*factor))),interpolation=cv2.INTER_AREA)
            ms=max(last_timestamp+1,round((timestamp-first)*1000))
            last_timestamp=ms
            measurements.append(detector.measure_rgb(rgb,ms))
            entries.append((None,timestamp-first))
            source_times.append(timestamp)
            while target<=timestamp+1e-6:
                target+=1/FPS
            progress((timestamp-start)/(end-start))
        if len(measurements)<2:
            raise ValueError("Fragment zawiera za mało klatek. Zaznacz dłuższy odcinek.")
    clip=assemble(word,entries,measurements,mirror,source_type="local-video")
    clip["source"].update(file=Path(path).name,startSeconds=start,endSeconds=end)
    for frame,timestamp in zip(clip["frames"][1:-1],source_times):
        frame["sourceTime"]=timestamp
    return clip
