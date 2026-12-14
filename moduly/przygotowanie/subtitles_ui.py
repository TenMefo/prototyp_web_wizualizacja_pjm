"""Review caption-based cuts before preparing independent gesture files."""
from dataclasses import replace
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from convert import validate_word
from subtitles import export_cues, read_sidecar, read_track, tracks
from video import validate_range


class CaptionPanel:
    def __init__(self,video):
        self.video=video
        self.path=video.path
        self.duration=video.reader.duration
        self.window=tk.Toplevel(video.frame)
        self.window.title("Gesty z napisów")
        self.window.geometry("870x515")
        self.window.minsize(720,440)
        self.window.protocol("WM_DELETE_WINDOW",self.window.withdraw)
        self.events=Queue()
        self.rows=[]
        self.form_index=None
        self.tracks=[]
        self.track=None
        self.busy=False
        self.exporting=False
        self.status=tk.StringVar(value="Wybierz napisy osadzone w filmie albo osobny plik SRT.")
        self.name=tk.StringVar()
        self.start=tk.StringVar()
        self.end=tk.StringVar()
        panel=ttk.Frame(self.window,padding=14)
        panel.pack(fill="both",expand=True)
        ttk.Label(panel,text="Fragmenty i nazwy gestów",font=("TkDefaultFont",17,"bold")).pack(anchor="w")
        source=ttk.Frame(panel)
        source.pack(fill="x",pady=8)
        self.scan=ttk.Button(source,text="Znajdź w filmie",command=self.scan_tracks)
        self.scan.pack(side="left",padx=(0,7))
        self.chooser=ttk.Combobox(source,state="disabled")
        self.chooser.pack(side="left",fill="x",expand=True,padx=(0,7))
        self.chooser.bind("<<ComboboxSelected>>",lambda _:self.select_track())
        self.sidecar=ttk.Button(source,text="Otwórz SRT…",command=self.open_sidecar)
        self.sidecar.pack(side="left")

        area=ttk.Frame(panel)
        area.pack(fill="both",expand=True)
        self.list=ttk.Treeview(area,columns=("name","start","end","use"),show="headings",selectmode="browse",height=6)
        for key,label,width in (("name","Nazwa gestu",350),("start","Od [s]",85),("end","Do [s]",85),("use","Eksport",64)):
            self.list.heading(key,text=label)
            self.list.column(key,width=width,stretch=key=="name")
        scroll=ttk.Scrollbar(area,orient="vertical",command=self.list.yview)
        scroll.pack(side="right",fill="y")
        self.list.configure(yscrollcommand=scroll.set)
        self.list.pack(fill="both",expand=True)
        self.list.bind("<<TreeviewSelect>>",lambda _:self.edit_selection())
        self.list.bind("<Double-1>",lambda _:self.show_in_video())

        properties=ttk.Frame(panel)
        properties.pack(fill="x",pady=(8,5))
        self.inputs=[]
        for label,variable,width in (("Nazwa",self.name,24),("Od [s]",self.start,8),("Do [s]",self.end,8)):
            ttk.Label(properties,text=label).pack(side="left",padx=(0,4))
            entry=ttk.Entry(properties,textvariable=variable,width=width)
            entry.pack(side="left",padx=(0,8),fill="x" if variable is self.name else None,expand=variable is self.name)
            entry.bind("<Return>",lambda _:self.apply())
            self.inputs.append(entry)
        self.apply_button=ttk.Button(properties,text="Zastosuj",command=self.apply)
        self.apply_button.pack(side="left")
        controls=ttk.Frame(panel)
        controls.pack(fill="x",pady=6)
        self.show_button=ttk.Button(controls,text="Pokaż w filmie",command=self.show_in_video)
        self.split_button=ttk.Button(controls,text="Podziel w pozycji kursora",command=self.split)
        self.skip_button=ttk.Button(controls,text="Pomiń / uwzględnij",command=self.toggle)
        self.export_button=ttk.Button(controls,text="Eksportuj gesty do JSON…",command=self.export)
        for button in (self.show_button,self.split_button,self.skip_button,self.export_button):
            button.pack(side="left",padx=(0,5))
        ttk.Label(panel,textvariable=self.status,wraplength=790).pack(anchor="w",pady=(4,0))
        self.update_buttons()
        self.window.after(60,self.poll)
        if self.path.suffix.lower()==".mkv":
            self.scan_tracks()

    def update_buttons(self):
        index=self.selection()
        for button in [self.scan,self.sidecar]:
            button.configure(state="disabled" if self.busy else "normal")
        self.chooser.configure(state="readonly" if self.tracks and not self.busy else "disabled")
        for widget in [*self.inputs,self.apply_button,self.show_button,self.split_button,self.skip_button]:
            widget.configure(state="normal" if index is not None and not self.busy else "disabled")
        self.export_button.configure(state="normal" if any(include for _,include in self.rows) and not self.busy else "disabled")

    def selection(self):
        choices=self.list.selection()
        return int(choices[0]) if choices else None

    def refresh(self,index=0):
        self.list.delete(*self.list.get_children())
        for i,(cue,include) in enumerate(self.rows):
            self.list.insert("","end",iid=str(i),values=(cue.label,f"{cue.start:.3f}",f"{cue.end:.3f}","Tak" if include else "Pomiń"))
        if self.rows:
            self.list.selection_set(str(min(index,len(self.rows)-1)))
            self.list.see(self.list.selection()[0])
        self.edit_selection()

    def edit_selection(self):
        index=self.selection()
        self.form_index=index
        if index is not None:
            cue,_=self.rows[index]
            self.name.set(cue.label)
            self.start.set(f"{cue.start:.3f}")
            self.end.set(f"{cue.end:.3f}")
        else:
            for field in (self.name,self.start,self.end):
                field.set("")
        self.update_buttons()

    def apply(self):
        index=self.selection()
        if index is None or self.busy:
            return False
        if self.form_index!=index:
            self.edit_selection()
        cue,include=self.rows[index]
        try:
            label=self.name.get().strip()
            validate_word(label)
            start_text,end_text=self.start.get().replace(",","."),self.end.get().replace(",",".")
            start=cue.start if start_text==f"{cue.start:.3f}" else float(start_text)
            end=cue.end if end_text==f"{cue.end:.3f}" else float(end_text)
            if abs(end-self.duration)<.00051:
                end=self.duration
            validate_range(start,end,self.duration)
        except ValueError as exc:
            self.status.set(f"Sprawdź nazwę i czasy fragmentu. {exc}")
            return False
        self.rows[index]=(replace(cue,start=start,end=end,label=label),include)
        self.refresh(index)
        return True

    def show_in_video(self):
        if self.video.running:
            self.status.set("Poczekaj na zakończenie przygotowania animacji.")
            return
        if not self.apply():
            return
        cue,_=self.rows[self.selection()]
        self.video.present_cue(cue)
        self.window.withdraw()

    def split(self):
        if not self.apply():
            return
        index=self.selection()
        cue,include=self.rows[index]
        cursor=self.video.cursor
        if not cue.start+.001<cursor<cue.end-.001:
            self.status.set("Pokaż fragment w filmie, ustaw kursor pomiędzy jego granicami i wróć do tej listy.")
            return
        self.rows[index:index+1]=[(replace(cue,end=cursor),include),(replace(cue,start=cursor),include)]
        self.refresh(index+1)
        self.status.set("Podzielono na dwa fragmenty. Zmień nazwy, jeśli przedstawiają różne gesty.")

    def toggle(self):
        if not self.apply():
            return
        index=self.selection()
        cue,include=self.rows[index]
        self.rows[index]=(cue,not include)
        self.refresh(index)

    def start_job(self,kind,fn):
        self.busy=True
        self.update_buttons()
        def work():
            try:
                self.events.put((kind,fn()))
            except Exception as exc:
                self.events.put(("error",str(exc)))
        Thread(target=work,daemon=True).start()

    def scan_tracks(self):
        if self.busy:
            return
        self.status.set("Szukam osadzonych napisów…")
        self.start_job("tracks",lambda:tracks(self.path))

    def select_track(self):
        index=self.chooser.current()
        if self.busy or index<0:
            return
        track=self.tracks[index]
        self.status.set("Czytam nazwy i czasy z wybranej ścieżki…")
        self.start_job("cues",lambda:(track,read_track(self.path,track,self.duration)))

    def open_sidecar(self):
        path=filedialog.askopenfilename(parent=self.window,filetypes=[("Napisy SRT","*.srt"),("Wszystkie pliki","*")])
        if path:
            self.status.set("Odczytuję plik SRT…")
            self.start_job("cues",lambda:read_sidecar(path,self.duration))

    def export(self):
        if self.busy or self.video.running:
            self.status.set("Poczekaj na zakończenie przygotowania animacji.")
            return
        if self.selection() is not None and not self.apply():
            return
        cues=sorted((cue for cue,include in self.rows if include),key=lambda cue:cue.start)
        if not cues or self.track is None:
            return
        dest=filedialog.askdirectory(parent=self.window,title="Wybierz folder na pliki JSON")
        if not dest:
            return
        mirror=self.video.mirror.get()
        self.video.pause_previews()
        self.video.running=self.exporting=True
        self.video.update_widgets()
        self.status.set("Przygotowuję eksport…")
        def progress(i,total,label):
            self.events.put(("progress",f"Gest {i}/{total} - {label}"))
        self.start_job("export",lambda:export_cues(self.path,self.track,cues,dest,mirror,progress))

    def poll(self):
        try:
            while True:
                kind,result=self.events.get_nowait()
                if kind=="progress":
                    self.status.set(result)
                    continue
                self.busy=False
                if self.exporting:
                    self.video.running=self.exporting=False
                    self.video.update_widgets()
                if kind=="tracks":
                    self.tracks,pictures=result
                    self.chooser.configure(values=[track.label for track in self.tracks])
                    if self.tracks:
                        self.chooser.current(0)
                        self.select_track()
                    else:
                        self.status.set("Brak osadzonych napisów tekstowych. "+("Napisy obrazkowe wymagają pliku SRT. " if pictures else "")+"Możesz otworzyć osobny SRT.")
                elif kind=="cues":
                    self.track,cues=result
                    self.rows=[(cue,True) for cue in cues]
                    self.refresh()
                    self.status.set(f"Wczytano fragmenty: {len(cues)} - {self.track.label}. Każdy uwzględniony wiersz da osobny JSON."
                                    if cues else "W tej ścieżce nie znaleziono tekstu w zakresie filmu.")
                elif kind=="export":
                    folder,saved,failed=result
                    summary=f"Zapisano {len(saved)} plików JSON w {folder}."
                    if failed:
                        summary+=f" Błędy: {len(failed)}. Szczegóły w pliku bledy.txt."
                    self.status.set(summary)
                    self.video.message.set(summary)
                else:
                    self.status.set(result)
                self.update_buttons()
        except Empty:
            pass
        self.window.after(60,self.poll)
