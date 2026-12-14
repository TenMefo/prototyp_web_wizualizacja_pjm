"""Extract MKV text captions as timed, independently editable gesture candidates."""
from collections import Counter
from dataclasses import dataclass
from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp
import unicodedata

from convert import validate_word, write_clip
from video import prepare_fragment

TEXT_CODECS = {"subrip","srt","ass","ssa","webvtt","mov_text","text"}
CLOCK = r"\d{2,}:\d{2}:\d{2}[,.]\d{3}"
CUE_TIME = re.compile(rf"^({CLOCK})\s+-->\s+({CLOCK})(?:\s+.*)?$")
STYLE = re.compile(r"</?(?:font|i|b|u|s)(?:\s+[^>]*)?>|\{\\[^}]*\}",re.IGNORECASE)


@dataclass(frozen=True)
class Track:
    index: int | None
    codec: str
    language: str
    title: str
    offset: float
    file: str | None = None

    @property
    def label(self):
        if self.file is not None:
            return self.file
        return " - ".join(filter(None,(f"Ścieżka {self.index}",self.language,self.title,self.codec)))


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    label: str
    original: str
    number: int


def binary(name):
    command=shutil.which(name)
    if command:
        return command
    for folder in ("/opt/homebrew/bin","/usr/local/bin"):
        command=Path(folder)/name
        if command.is_file():
            return str(command)
    raise ValueError(f"Brakuje {name}. Odczyt osadzonych napisów wymaga FFmpeg.")


def run_tool(name,args):
    try:
        result=subprocess.run([binary(name),*args],capture_output=True,encoding="utf-8",errors="replace",
                              timeout=45,check=True)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Odczyt napisów trwał zbyt długo.") from exc
    except subprocess.CalledProcessError as exc:
        reason=next(iter(exc.stderr.strip().splitlines()),"Nieznany błąd.")
        raise ValueError("Nie udało się odczytać napisów. "+reason) from exc
    return result.stdout


def tracks(path):
    source=Path(path).resolve()
    if not source.is_file():
        raise ValueError("Wybierz lokalny plik filmu.")
    payload=json.loads(run_tool("ffprobe",["-v","error","-show_streams","-of","json","-i",str(source)]))
    streams=payload.get("streams",[])
    video=next((item for item in streams if item.get("codec_type")=="video"
                and not item.get("disposition",{}).get("attached_pic")),{})
    offset=float(video.get("start_time") or 0) if video.get("start_time")!="N/A" else 0.
    result=[]
    image_tracks=0
    for item in streams:
        if item.get("codec_type")!="subtitle":
            continue
        codec=item.get("codec_name","")
        if codec not in TEXT_CODECS:
            image_tracks+=1
            continue
        tags={key.lower():value for key,value in item.get("tags",{}).items()}
        result.append(Track(item["index"],codec,tags.get("language",""),tags.get("title",""),offset))
    # Prefer the Polish track when the container identifies one.
    result.sort(key=lambda t:(t.language.lower() not in ("pol","pl","pl-pol","pl-pl"),t.index))
    return result,image_tracks


def seconds(clock):
    hours,minutes,tail=clock.replace(",",".").split(":")
    return int(hours)*3600+int(minutes)*60+float(tail)


def parse_srt(text,offset=0.,duration=None):
    cues=[]
    blocks=re.split(r"\n[ \t]*\n",text.lstrip("\ufeff").replace("\r\n","\n").replace("\r","\n").strip())
    for number,block in enumerate(blocks,1):
        lines=block.splitlines()
        index=1 if lines and lines[0].strip().isdigit() else 0
        if index>=len(lines) or not (match:=CUE_TIME.fullmatch(lines[index].strip())):
            continue
        start=max(0.,round(seconds(match[1])-offset,6))
        end=round(seconds(match[2])-offset,6)
        if duration is not None:
            end=min(end,duration)
        label=" ".join(unescape(STYLE.sub(""," ".join(lines[index+1:]))).split())
        if start<end and any(c.isalnum() for c in label):
            cues.append(Cue(start,end,label,label,number))
    return sorted(cues,key=lambda cue:cue.start)


def read_track(path,track,duration):
    srt=run_tool("ffmpeg",["-nostdin","-v","error","-copyts","-i",str(Path(path).resolve()),
                           "-map",f"0:{track.index}","-c:s","srt","-f","srt","pipe:1"])
    return parse_srt(srt,track.offset,duration)


def read_sidecar(path,duration):
    source=Path(path)
    content=source.read_bytes()
    if content.startswith((b"\xff\xfe",b"\xfe\xff")):
        text=content.decode("utf-16")
    else:
        try:
            text=content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text=content.decode("cp1250")
    return Track(None,"subrip","","",0.,source.name),parse_srt(text,duration=duration)


def slug(label):
    normalized=unicodedata.normalize("NFKD",label.casefold().replace("ł","l"))
    text=normalized.encode("ascii","ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+","-",text).strip("-")[:55].rstrip("-") or "gest"


def export_cues(path,track,cues,parent,mirror=False,progress=lambda *_:None):
    """Keep one draft per cue. Repeat labels do not imply identical motions."""
    if not cues:
        raise ValueError("Zaznacz co najmniej jeden fragment do eksportu.")
    folder=Path(mkdtemp(prefix=slug(Path(path).stem)+"-gesty-",dir=parent))
    failures=[]
    saved=[]
    repetitions=Counter()
    for i,cue in enumerate(cues,1):
        key=" ".join(unicodedata.normalize("NFC",cue.label.casefold()).split())
        repetitions[key]+=1
        occurrence=repetitions[key]
        progress(i,len(cues),cue.label)
        try:
            validate_word(cue.label)
            clip=prepare_fragment(path,cue.label,cue.start,cue.end,mirror)
            subtitle={
                "streamIndex":track.index,
                "language":track.language,
                "cue":cue.number,
                "text":cue.original,
                "occurrence":occurrence
            }
            if track.file is not None:
                subtitle.pop("streamIndex")
                subtitle["file"]=track.file
            clip["source"]["subtitle"]=subtitle
            filename=folder/f"{i:03d}-{slug(cue.label)}-{occurrence:02d}.json"
            write_clip(clip,filename)
            saved.append(filename)
        except (ValueError,RuntimeError,ImportError,OSError) as exc:
            failures.append(f"{i:03d} - {cue.label} [{cue.start:.3f}-{cue.end:.3f} s] - {exc}")
    if failures:
        (folder/"bledy.txt").write_text("\n".join(failures)+"\n",encoding="utf-8")
    return folder,saved,failures
