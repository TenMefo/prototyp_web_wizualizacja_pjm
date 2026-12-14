"""Local Tk/film/rig smoke test; no physical camera access."""
import faulthandler
faulthandler.dump_traceback_later(15,exit=True)
import gzip
import json
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'moduly/przygotowanie'))
from app import Studio
from subtitles import read_sidecar
from geometry import hand_violation

print("Tk start",flush=True)
root=tk.Tk();root.withdraw()
app=Studio(root)
print("Studio",flush=True)
try:
    notebook=next(w for w in root.winfo_children() if isinstance(w,ttk.Notebook))
    assert [notebook.tab(t,'text') for t in notebook.tabs()]==['Stopklatki','Kamera','Fragment filmu']
    root.deiconify();notebook.select(app.video.frame);root.update_idletasks(); print("Video tab",flush=True)
    video=next((ROOT/'dane/zrodla/Migaj').glob('Lekcja 1 *.mkv'))
    app.video.load(video);root.update_idletasks();print("Loaded MKV",flush=True)
    assert app.video.reader and app.video.photo
    _,cues=read_sidecar(video.with_suffix('.pl.srt'),app.video.reader.duration)
    assert cues and cues[0].label.casefold()=='cześć'
    app.video.present_cue(cues[0]);root.update_idletasks();print("Cue",flush=True)
    assert app.video.start==cues[0].start and app.video.end==cues[0].end
    app.video.toggle_play();root.update_idletasks();app.video.pause();print("Source playback",flush=True)
    clip=json.loads((ROOT/'dane/biblioteka/l01-001-02-czesc.json').read_text())
    app.video.clip=clip;app.video.play_rig()
    for _ in range(6):root.update();time.sleep(.04)
    print("Rig played",flush=True)
    assert app.video.skeleton.find_all() and hand_violation(app.video.skeleton.pose)<.0001
    app.video.pause_previews()
    notebook.select(app.camera.frame);root.update_idletasks();print("Camera tab",flush=True)
    with gzip.open(ROOT/'dane/pomiary/01.json.gz','rt') as f:
        data=json.load(f)
    sample=next(m for m in data['samples'] if m.get('directions') and m.get('rotations'))
    app.camera.skeleton.live(sample);root.update()
    assert app.camera.skeleton.find_all()
    assert hand_violation(app.camera.skeleton.pose)<.0001
    app.camera.countdown=time.monotonic()+2.8;app.camera.show_countdown();root.update()
    assert app.camera.counter.cget('text')=='3'
    print('Okno Python: 3 tryby, MKV, SRT, wycinek, podgląd filmu i szkieletu, symulowany pomiar kamery, odliczanie 3: OK')
finally:
    app.camera.shutdown();app.video.close();root.destroy()
