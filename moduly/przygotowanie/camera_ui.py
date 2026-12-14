"""Camera tab. Tk only receives display images and landmark summaries from the worker."""
from pathlib import Path
from math import ceil
from queue import Empty
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from camera import CameraSession, MAX_SECONDS
from convert import validate_word, write_clip
from skeleton_preview import SkeletonPreview


class CameraTab:
    def __init__(self, parent):
        self.frame = ttk.Frame(parent, padding=14)
        self.session = None
        self.clip = None
        self.photo = None
        self.state = "off"
        self.countdown = 0.
        self.word = tk.StringVar()
        self.device = tk.StringVar(value="0")
        self.mirror = tk.BooleanVar()
        self.message = tk.StringVar(value="Włącz kamerę i ustaw kadr tak, aby było widać opuszczone ręce.")
        self.tracking = tk.StringVar()
        title = ttk.Label(self.frame, text="Nagrywanie gestu na żywo", font=("TkDefaultFont", 20, "bold"))
        title.pack(anchor="w", pady=(0, 10))
        row = ttk.Frame(self.frame)
        row.pack(fill="x")
        ttk.Label(row, text="Słowo lub zwrot").pack(side="left")
        ttk.Entry(row, textvariable=self.word).pack(side="left", fill="x", expand=True, padx=8)
        ttk.Label(row, text="Nr kamery").pack(side="left")
        self.device_entry = ttk.Spinbox(row, from_=0, to=15, width=4, textvariable=self.device)
        self.device_entry.pack(side="left", padx=8)
        self.mirror_check = ttk.Checkbutton(row,text="Odwróć lustrzane wejście",variable=self.mirror)
        self.mirror_check.pack(side="left")
        screens = ttk.Frame(self.frame)
        screens.pack(fill="both",expand=True,pady=10)
        screens.rowconfigure(0,weight=1)
        screens.columnconfigure(0,weight=3)
        screens.columnconfigure(1,weight=2)
        video = ttk.LabelFrame(screens,text="Kamera",padding=5)
        video.grid(row=0,column=0,sticky="nsew",padx=(0,8))
        video.pack_propagate(False)
        self.view = ttk.Label(video,text="Podgląd kamery",anchor="center")
        self.view.pack(fill="both",expand=True)
        self.counter = tk.Label(video,background="#33234c",foreground="white",font=("TkDefaultFont",42,"bold"),
                                padx=24,pady=8,anchor="center")
        rig = ttk.LabelFrame(screens,text="Szkielet",padding=5)
        rig.grid(row=0,column=1,sticky="nsew")
        self.skeleton = SkeletonPreview(rig)
        self.skeleton.pack(fill="both",expand=True)
        controls = ttk.Frame(self.frame)
        controls.pack(fill="x", pady=(0, 9))
        self.camera_button = ttk.Button(controls, text="Włącz kamerę", command=self.toggle_camera)
        self.record_button = ttk.Button(controls, text="Nagraj gest", command=self.record)
        self.save_button = ttk.Button(controls, text="Zapisz JSON…", command=self.save)
        self.rig_button = ttk.Button(controls,text="Odtwórz szkielet",command=lambda:self.skeleton.play(self.clip))
        for button in (self.camera_button,self.record_button,self.rig_button,self.save_button):
            button.pack(side="left",padx=(0,8))
        ttk.Label(self.frame,textvariable=self.message,wraplength=700).pack(anchor="w")
        ttk.Label(self.frame,textvariable=self.tracking,wraplength=700).pack(anchor="w")
        self.buttons()
        self.frame.after(32,self.poll)

    def buttons(self):
        off = self.state == "off"
        active = self.state in ("countdown","recording")
        self.camera_button.configure(text="Włącz kamerę" if off else "Wyłącz kamerę",
                                     state="disabled" if self.state == "closing" else "normal")
        self.record_button.configure(text="Zatrzymaj" if active else "Nagraj gest",
                                      state="normal" if self.state in ("ready","countdown","recording") else "disabled")
        self.save_button.configure(state="normal" if self.clip is not None and self.state in ("off","ready") else "disabled")
        self.rig_button.configure(state=self.save_button.cget("state"))
        self.device_entry.configure(state="normal" if off else "disabled")
        self.mirror_check.configure(state="normal" if off else "disabled")

    def toggle_camera(self):
        if self.session is not None:
            self.shutdown()
            return
        try:
            device = int(self.device.get())
            if not 0 <= device <= 15:
                raise ValueError
        except ValueError:
            self.message.set("Podaj numer kamery od 0 do 15.")
            return
        self.session = CameraSession(device,self.mirror.get())
        self.state = "opening"
        self.message.set("Uruchamiam kamerę…")
        self.tracking.set("")
        self.buttons()

    def shutdown(self):
        self.skeleton.stop()
        self.counter.place_forget()
        if self.session is not None and self.state != "closing":
            self.state = "closing"
            self.message.set("Wyłączam kamerę…")
            self.session.close()
            self.buttons()

    def record(self):
        if self.state in ("countdown","recording"):
            self.session.stop_take()
            self.state = "finishing"
            self.counter.place_forget()
            self.message.set("Przygotowuję zapis klatek…")
            self.buttons()
            return
        if self.state != "ready":
            return
        word = self.word.get().strip()
        try:
            validate_word(word)
        except ValueError as exc:
            self.message.set(str(exc))
            return
        if self.clip is not None and not messagebox.askyesno("Nowe nagranie","Zastąpić poprzednie niezapisane ujęcie?",parent=self.frame):
            return
        self.skeleton.stop()
        self.countdown = self.session.start_take(word)
        self.state = "countdown"
        self.show_countdown()
        self.tracking.set("")
        self.buttons()

    def save(self):
        if self.clip is None:
            return
        path = filedialog.asksaveasfilename(parent=self.frame,defaultextension=".json",
                                          initialfile=self.clip["id"]+".json",filetypes=[("Animacja JSON","*.json")])
        if path:
            try:
                write_clip(self.clip,Path(path))
            except (OSError,ValueError) as exc:
                self.message.set(str(exc))
                return
            self.clip = None
            self.message.set("Zapisano "+Path(path).name+". Otwórz plik w edytorze lub odtwarzaczu.")
            self.buttons()

    def show_countdown(self):
        seconds = max(0,ceil(self.countdown-monotonic()))
        self.counter.configure(text=str(seconds) if seconds else "Start")
        self.counter.place(relx=.5,rely=.5,anchor="center")
        self.message.set(f"Start za {seconds} s - opuść ręce i stań spokojnie." if seconds else "Rozpoczynam nagrywanie…")

    def poll(self):
        session = self.session
        if session is not None:
            preview = session.take_preview()
            if preview is not None and self.state != "closing":
                from PIL import Image, ImageTk
                image = Image.fromarray(preview)
                image.thumbnail((max(1,self.view.winfo_width()),max(1,self.view.winfo_height())))
                self.photo = ImageTk.PhotoImage(image)
                self.view.configure(image=self.photo,text="")
            try:
                while True:
                    kind, value = session.events.get_nowait()
                    self.event(kind,value)
            except Empty:
                pass
        if self.state == "countdown":
            self.show_countdown()
        self.frame.after(32,self.poll)

    def event(self,kind,value):
        if kind == "ready" and self.state == "opening":
            self.state = "ready"
            self.message.set("Kamera gotowa. Wpisz nazwę i wybierz „Nagraj gest”.")
        elif kind == "recording" and self.state in ("countdown","recording"):
            self.state = "recording"
            self.counter.place_forget()
            t, frames, measurement = value
            self.skeleton.live(measurement)
            self.message.set(f"Nagrywanie - {t:.1f} / {MAX_SECONDS} s - {frames} klatek. Po geście opuść ręce.")
            labels = {"pose":"Ciało","handL":"Lewa dłoń","handR":"Prawa dłoń","face":"Twarz"}
            marks = {"measured":"pomiar","partial":"częściowy","missing":"brak"}
            self.tracking.set(" - ".join(f"{labels[key]}: {marks.get(state,state)}" for key,state in measurement["quality"].items()))
        elif kind == "take":
            self.clip, frames, weak = value
            self.skeleton.draw(self.clip["frames"][0])
            if self.state != "closing":
                self.state = "ready"
            self.message.set(f"Gotowe: {frames} klatek z kamery, w tym {weak} z niepełnym pomiarem. Zapisz JSON.")
        elif kind in ("error","take_error"):
            self.counter.place_forget()
            if kind == "take_error" and self.state != "closing":
                self.state = "ready"
            self.message.set(value)
        elif kind == "closed":
            self.session = None
            self.state = "off"
            self.photo = None
            self.counter.place_forget()
            self.view.configure(image="",text="Podgląd kamery")
            self.tracking.set("")
            if self.clip is not None:
                self.message.set("Kamera wyłączona. Nagranie jest gotowe do zapisania.")
            elif self.message.get()=="Wyłączam kamerę…":
                self.message.set("Kamera wyłączona.")
        self.buttons()
