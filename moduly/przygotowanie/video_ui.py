"""A local film, trim handles and playback of the exported skeleton."""
from math import nextafter
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, ttk

from convert import neutral, validate_word, write_clip
from skeleton_preview import SkeletonPreview
from subtitles_ui import CaptionPanel
from video import VideoReader, prepare_fragment, validate_range


class TrimBar(tk.Canvas):
    def __init__(self,parent,change):
        super().__init__(parent,height=42,background="#f3eff9",highlightthickness=0,takefocus=True)
        self.change=change
        self.duration=self.start=self.end=self.cursor=0.
        self.handle=None
        self.bind("<Configure>",lambda _:self.draw())
        self.bind("<Button-1>",self.press)
        self.bind("<B1-Motion>",self.drag)
        self.bind("<ButtonRelease-1>",lambda _:setattr(self,"handle",None))
        self.bind("<Left>",lambda _:self.change("cursor",self.cursor-.04))
        self.bind("<Right>",lambda _:self.change("cursor",self.cursor+.04))

    def width(self):
        return max(1,self.winfo_width()-32)

    def x(self,time):
        return 16+self.width()*time/(self.duration or 1)

    def draw(self):
        self.delete("all")
        self.create_line(16,19,16+self.width(),19,fill="#beabd7",width=4,capstyle="round")
        if not self.duration:
            return
        a,b,c=self.x(self.start),self.x(self.end),self.x(self.cursor)
        self.create_line(a,19,b,19,fill="#7250ad",width=6)
        for x in (a,b):
            self.create_rectangle(x-5,10,x+5,28,fill="#533780",outline="")
        self.create_line(c,6,c,31,fill="#a34c29",width=2)
        self.create_polygon(c-4,33,c+4,33,c,38,fill="#a34c29",outline="")

    def press(self,event):
        if not self.duration:
            return
        self.focus_set()
        handles=("start","end")
        nearest=min(handles,key=lambda name:abs(event.x-self.x(getattr(self,name))))
        hit=abs(event.x-self.x(getattr(self,nearest)))<10 and event.y<29
        self.handle=nearest if hit else "cursor"
        self.drag(event)

    def drag(self,event):
        if self.handle is not None:
            self.change(self.handle,(event.x-16)/self.width()*self.duration)


class VideoTab:
    def __init__(self,parent):
        self.frame=ttk.Frame(parent,padding=14)
        self.reader=None
        self.path=None
        self.photo=None
        self.play_timer=None
        self.running=False
        self.clip=None
        self.saved=False
        self.caption_panel=None
        self.pending=Queue()
        self.start,self.end,self.cursor=0.,0.,0.
        self.word=tk.StringVar()
        self.mirror=tk.BooleanVar()
        self.start_text=tk.StringVar(value="0,000")
        self.end_text=tk.StringVar(value="0,000")
        self.file_text=tk.StringVar(value="Wybierz lokalny film.")
        self.message=tk.StringVar()
        self.time_text=tk.StringVar()
        self.widgets=[]

        ttk.Label(self.frame,text="Animacja z wybranego fragmentu",font=("TkDefaultFont",20,"bold")).pack(anchor="w")
        file_row=ttk.Frame(self.frame)
        file_row.pack(fill="x",pady=(8,5))
        self.open_button=ttk.Button(file_row,text="Otwórz film…",command=self.open_file)
        self.open_button.pack(side="left",padx=(0,8))
        self.captions_button=ttk.Button(file_row,text="Gesty z napisów…",command=self.open_captions)
        self.captions_button.pack(side="left",padx=(0,8))
        ttk.Label(file_row,textvariable=self.file_text).pack(side="left")
        word_row=ttk.Frame(self.frame)
        word_row.pack(fill="x",pady=(0,6))
        ttk.Label(word_row,text="Słowo lub zwrot").pack(side="left")
        ttk.Entry(word_row,textvariable=self.word).pack(side="left",fill="x",expand=True,padx=8)
        ttk.Checkbutton(word_row,text="Odwróć lustrzane wejście",variable=self.mirror).pack(side="left")

        screens=ttk.Frame(self.frame)
        screens.pack(fill="both",expand=True)
        screens.rowconfigure(0,weight=1)
        screens.columnconfigure(0,weight=3)
        screens.columnconfigure(1,weight=2)
        movie=ttk.LabelFrame(screens,text="Film źródłowy",padding=5)
        movie.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        movie.pack_propagate(False)
        self.video=ttk.Label(movie,text="Podgląd filmu",anchor="center")
        self.video.pack(fill="both",expand=True)
        self.video.bind("<Configure>",lambda _:self.resize_source())
        rig=ttk.LabelFrame(screens,text="Podgląd animacji szkieletu",padding=5)
        rig.grid(row=0,column=1,sticky="nsew")
        self.skeleton=SkeletonPreview(rig)
        self.skeleton.pack(fill="both",expand=True)

        self.trim=TrimBar(self.frame,self.change)
        self.trim.pack(fill="x",pady=(8,0))
        settings=ttk.Frame(self.frame)
        settings.pack(fill="x",pady=(1,5))
        for name,label,var in (("start","Początek [s]",self.start_text),("end","Koniec [s]",self.end_text)):
            ttk.Label(settings,text=label).pack(side="left",padx=(0,4))
            entry=ttk.Entry(settings,width=8,textvariable=var)
            entry.pack(side="left",padx=(0,5))
            entry.bind("<Return>",lambda _:self.apply_entries(True))
            self.widgets.append(entry)
            self.button(settings,"Ustaw tutaj",lambda key=name:self.change(key,self.cursor)).pack(side="left",padx=(0,10))
        ttk.Label(settings,textvariable=self.time_text).pack(side="left")

        controls=ttk.Frame(self.frame)
        controls.pack(fill="x",pady=(2,7))
        self.play_button=self.button(controls,"Odtwórz fragment",self.toggle_play)
        self.play_button.pack(side="left",padx=(0,7))
        self.preview_button=ttk.Button(controls,text="Odtwórz szkielet",command=self.play_rig)
        self.preview_button.pack(side="left",padx=(0,7))
        self.prepare_button=self.button(controls,"Przygotuj szkielet",self.prepare)
        self.prepare_button.pack(side="left",padx=(0,7))
        self.export_button=ttk.Button(controls,text="Zapisz JSON…",command=self.export)
        self.export_button.pack(side="left")
        ttk.Label(self.frame,textvariable=self.message,wraplength=725).pack(anchor="w")
        self.update_widgets()
        self.frame.after(60,self.poll)

    def button(self,parent,text,command):
        button=ttk.Button(parent,text=text,command=command)
        self.widgets.append(button)
        return button

    def update_widgets(self):
        enabled=self.reader is not None and not self.running
        for widget in self.widgets:
            widget.configure(state="normal" if enabled else "disabled")
        self.open_button.configure(state="disabled" if self.running else "normal")
        caption_busy=self.caption_panel is not None and self.caption_panel.exporting
        self.captions_button.configure(state="normal" if enabled or caption_busy else "disabled")
        self.preview_button.configure(state="normal" if self.clip is not None and not self.running else "disabled")
        self.export_button.configure(state=self.preview_button.cget("state"))

    def open_file(self):
        path=filedialog.askopenfilename(parent=self.frame,filetypes=[
            ("Filmy","*.mp4 *.mov *.m4v *.avi *.mkv *.webm *.mpg *.mpeg"),("Wszystkie pliki","*")])
        if path:
            self.load(path)

    def load(self,path):
        try:
            reader=VideoReader(path)
            initial=reader.frame_at(0)
            if initial is None:
                reader.close()
                raise ValueError("Nie można odczytać pierwszej klatki filmu.")
        except (ValueError,OSError) as exc:
            self.message.set(str(exc))
            return
        self.pause()
        if self.caption_panel is not None:
            self.caption_panel.window.destroy()
            self.caption_panel=None
        if self.reader is not None:
            self.reader.close()
        self.reader=reader
        self.path=Path(path)
        self.start,self.end,self.cursor=0.,min(reader.duration,60.),0.
        self.invalidate_rig()
        self.file_text.set(f"{self.path.name} - {reader.duration:.2f} s")
        self.message.set("Przeciągnij znaczniki zakresu lub wpisz czasy. Podgląd filmu odtwarza obraz bez dźwięku.")
        self.refresh()
        self.draw_source(initial)
        self.update_widgets()

    def open_captions(self):
        if self.reader is None:
            return
        self.pause_previews()
        if self.caption_panel is None:
            self.caption_panel=CaptionPanel(self)
        else:
            self.caption_panel.window.deiconify()
            self.caption_panel.window.lift()

    def present_cue(self,cue):
        self.pause_previews()
        self.word.set(cue.label)
        self.start,self.end=cue.start,cue.end
        self.invalidate_rig()
        self.refresh()
        self.show(self.start)

    def invalidate_rig(self):
        self.clip=None
        self.saved=False
        self.skeleton.stop()
        self.skeleton.draw(neutral())
        self.update_widgets()

    def refresh(self,sync_entries=True):
        if sync_entries:
            self.start_text.set(f"{self.start:.3f}".replace(".",","))
            self.end_text.set(f"{self.end:.3f}".replace(".",","))
        self.trim.duration=self.reader.duration
        self.trim.start,self.trim.end,self.trim.cursor=self.start,self.end,self.cursor
        self.trim.draw()
        self.time_text.set(f"{self.cursor:.2f} s - fragment {self.end-self.start:.2f} s".replace(".",","))

    def draw_source(self,bgr):
        if bgr is None:
            return
        from PIL import Image, ImageTk
        image=Image.fromarray(self.reader.cv2.cvtColor(bgr,self.reader.cv2.COLOR_BGR2RGB))
        width,height=self.video.winfo_width(),self.video.winfo_height()
        image.thumbnail((max(width,1),max(height,1)))
        self.photo=ImageTk.PhotoImage(image)
        self.video.configure(image=self.photo,text="")

    def resize_source(self):
        if self.reader is not None and self.video.winfo_width()>5 and self.video.winfo_height()>5:
            self.draw_source(self.reader.frame_at(self.cursor))

    def show(self,t):
        self.cursor=max(0.,min(t,self.reader.duration))
        self.draw_source(self.reader.frame_at(self.cursor))
        self.refresh(False)

    def change(self,key,t):
        if self.reader is None or self.running:
            return
        self.pause()
        self.skeleton.stop()
        if key=="start":
            self.start=round(max(0.,min(t,self.end-.001)),3)
        elif key=="end":
            self.end=min(self.reader.duration,round(max(self.start+.001,t),3))
        if key!="cursor":
            self.invalidate_rig()
            t=getattr(self,key)
            self.refresh()
        self.show(t)

    def apply_entries(self,show_range=False):
        try:
            start,end=(float(var.get().replace(",",".")) for var in (self.start_text,self.end_text))
        except ValueError:
            self.message.set("Wpisz czasy początku i końca w sekundach.")
            return False
        try:
            # The displayed endpoint is rounded to milliseconds.
            if abs(end-self.reader.duration)<.00051:
                end=self.reader.duration
            validate_range(start,end,self.reader.duration)
        except ValueError as exc:
            self.message.set(str(exc))
            return False
        if abs(start-self.start)>.0005 or abs(end-self.end)>.0005:
            self.pause()
            self.start,self.end=start,end
            self.invalidate_rig()
        self.refresh()
        if show_range:
            self.show(self.start)
        return True

    def toggle_play(self):
        if self.play_timer is not None:
            self.pause()
            return
        if not self.apply_entries():
            return
        self.skeleton.stop()
        self.play_button.configure(text="Pauza")
        began=monotonic()
        def step():
            now=self.start+monotonic()-began
            if now>=self.end:
                self.show(nextafter(self.end,self.start))
                self.pause()
                return
            self.show(now)
            self.play_timer=self.frame.after(33,step)
        step()

    def pause(self):
        if self.play_timer is not None:
            self.frame.after_cancel(self.play_timer)
            self.play_timer=None
        self.play_button.configure(text="Odtwórz fragment")

    def play_rig(self):
        if self.clip is not None:
            self.pause()
            first,last=self.clip["frames"][1],self.clip["frames"][-2]
            def sync_source(t):
                time=min(max(t,first["t"]),last["t"])
                self.show(first["sourceTime"]+time-first["t"])
            self.skeleton.play(self.clip,sync_source)

    def pause_previews(self):
        self.pause()
        self.skeleton.stop()

    def prepare(self):
        if not self.apply_entries():
            return
        word=self.word.get().strip()
        try:
            validate_word(word)
            validate_range(self.start,self.end,self.reader.duration,for_export=True)
        except ValueError as exc:
            self.message.set(str(exc))
            return
        self.submit(word)

    def export(self):
        if self.clip is None:
            return
        dest=filedialog.asksaveasfilename(parent=self.frame,defaultextension=".json",
                                          initialfile=self.clip["id"]+".json",filetypes=[("Animacja JSON","*.json")])
        if dest:
            try:
                write_clip(self.clip,dest)
            except (OSError,ValueError) as exc:
                self.message.set(str(exc))
                return
            self.saved=True
            self.message.set(f"Zapisano {Path(dest).name}. Otwórz plik w edytorze lub odtwarzaczu.")

    def submit(self,word):
        self.pause_previews()
        self.running=True
        self.invalidate_rig()
        self.message.set("Odczytuję wybrany fragment…")
        args=(self.path,word,self.start,self.end,self.mirror.get())
        Thread(target=self.worker,args=args,daemon=True).start()

    def worker(self,*args):
        try:
            result=prepare_fragment(*args,progress=lambda ratio:self.pending.put(("progress",ratio)))
            self.pending.put(("done",result))
        except Exception as exc:
            self.pending.put(("error",str(exc)))

    def poll(self):
        try:
            while True:
                kind,value=self.pending.get_nowait()
                if kind=="progress":
                    self.message.set(f"Przygotowanie klatek: {value:.0%}")
                else:
                    self.running=False
                    if kind=="done":
                        self.clip=value
                        count=len(value["frames"])-2
                        self.message.set(f"Gotowe: {count} klatek filmu. Odtwórz szkielet, a potem zapisz JSON.")
                        self.skeleton.draw(value["frames"][0])
                    else:
                        self.message.set("Błąd: "+value)
                    self.update_widgets()
        except Empty:
            pass
        self.frame.after(60,self.poll)

    def close(self):
        self.pause_previews()
        if self.reader is not None:
            self.reader.close()
