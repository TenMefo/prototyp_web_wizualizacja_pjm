"""Migaj desktop tool for one word at a time."""
from pathlib import Path
import queue
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from convert import convert, validate_input
from camera_ui import CameraTab
from video_ui import VideoTab


class Studio:
    def __init__(self, root):
        self.root = root
        self.entries = []
        self.pending = queue.Queue()
        self.running = False
        self.thumbnail = None
        self.word = tk.StringVar()
        self.step = tk.StringVar(value="0,20")
        self.mark = tk.StringVar()
        self.mirror = tk.BooleanVar()
        self.status = tk.StringVar(value="Dodaj obrazy przedstawiające kolejne pozy jednego gestu.")
        root.title("Migaj / Przygotowanie gestów")
        root.geometry("1000x660")
        root.minsize(760, 520)
        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True)
        page = ttk.Frame(notebook, padding=18)
        self.camera = CameraTab(notebook)
        self.video = VideoTab(notebook)
        notebook.add(page, text="Stopklatki")
        notebook.add(self.camera.frame, text="Kamera")
        notebook.add(self.video.frame, text="Fragment filmu")
        def tab_changed(_):
            selection=notebook.select()
            if selection!=str(self.camera.frame):
                self.camera.shutdown()
            if selection!=str(self.video.frame):
                self.video.pause_previews()
        notebook.bind("<<NotebookTabChanged>>",tab_changed)
        ttk.Label(page, text="Przygotowanie gestu ze stopklatek", font=("TkDefaultFont", 20, "bold")).pack(anchor="w")
        top = ttk.Frame(page)
        top.pack(fill="x", pady=(14, 8))
        ttk.Label(top, text="Słowo lub zwrot").pack(side="left")
        ttk.Entry(top, textvariable=self.word).pack(side="left", fill="x", expand=True, padx=10)
        ttk.Checkbutton(top, text="Odwróć lustrzane wejście", variable=self.mirror).pack(side="right")
        toolbar = ttk.Frame(page)
        toolbar.pack(fill="x", pady=(0, 9))
        buttons = [("Dodaj obrazy…", self.add_images), ("W górę", lambda: self.move(-1)),
                   ("W dół", lambda: self.move(1)), ("Usuń z listy", self.remove)]
        self.widgets = []
        for title, command in buttons:
            button = ttk.Button(toolbar, text=title, command=command)
            button.pack(side="left", padx=(0, 6))
            self.widgets.append(button)
        content = ttk.Panedwindow(page, orient="horizontal")
        content.pack(fill="both", expand=True)
        table_panel, preview_panel = ttk.Frame(content), ttk.Frame(content)
        content.add(table_panel, weight=3)
        content.add(preview_panel, weight=2)
        self.table = ttk.Treeview(table_panel, columns=("time","file"), show="headings", selectmode="browse")
        self.table.heading("time", text="Czas [s]")
        self.table.heading("file", text="Stopklatka")
        self.table.column("time", width=85, stretch=False)
        self.table.column("file", width=280)
        scrollbar = ttk.Scrollbar(table_panel, orient="vertical", command=self.table.yview)
        scrollbar.pack(side="right", fill="y")
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(fill="both", expand=True)
        self.table.bind("<<TreeviewSelect>>", lambda _: self.preview())
        self.image = ttk.Label(preview_panel, text="Podgląd wybranego obrazu", anchor="center")
        self.image.pack(fill="both", expand=True, padx=6)
        timing = ttk.Frame(page)
        timing.pack(fill="x", pady=12)
        for label, variable, action, callback in [
            ("Czas klatki [s]", self.mark, "Ustaw czas", self.set_time),
            ("Odstęp [s]", self.step, "Ustaw równe odstępy", self.even_times),
        ]:
            ttk.Label(timing, text=label).pack(side="left", padx=(0,5))
            ttk.Entry(timing, textvariable=variable, width=7).pack(side="left", padx=(0,5))
            button = ttk.Button(timing, text=action, command=callback)
            button.pack(side="left", padx=(0,14))
            self.widgets.append(button)
        self.export = ttk.Button(page, text="Przygotuj i zapisz JSON…", command=self.start)
        self.export.pack(anchor="w")
        self.widgets.append(self.export)
        self.progress = ttk.Progressbar(page, mode="determinate")
        self.progress.pack(fill="x", pady=8)
        ttk.Label(page, textvariable=self.status, wraplength=680).pack(anchor="w")
        root.after(100, self.poll)

    def index(self):
        choice = self.table.selection()
        return int(choice[0]) if choice else None

    def refresh(self, selected=0):
        self.table.delete(*self.table.get_children())
        for i,(path,t) in enumerate(self.entries):
            self.table.insert("", "end", iid=str(i), values=(f"{t:.3f}".replace(".",","), path.name))
        if self.entries:
            item = str(min(selected,len(self.entries)-1))
            self.table.selection_set(item)
            self.table.see(item)
        self.preview()

    def preview(self):
        selected = self.index()
        if selected is None or selected >= len(self.entries):
            self.image.configure(text="Podgląd wybranego obrazu", image="")
            self.mark.set("")
            return
        path, t = self.entries[selected]
        self.mark.set(f"{t:.3f}".replace(".",","))
        try:
            from PIL import Image, ImageOps, ImageTk
            with Image.open(path) as source:
                image = ImageOps.exif_transpose(source)
                image.thumbnail((410,360))
                self.thumbnail = ImageTk.PhotoImage(image)
            self.image.configure(image=self.thumbnail,text="")
        except (OSError, ImportError):
            self.image.configure(text=path.name,image="")

    def add_images(self):
        files = filedialog.askopenfilenames(filetypes=[("Obrazy", "*.png *.jpg *.jpeg *.webp *.bmp *.tiff *.tif"),("Wszystkie", "*")])
        if not files:
            return

        def natural(path):
            return [int(part) if part.isdigit() else part.casefold() for part in re.split(r"(\d+)",Path(path).name)]

        begin = len(self.entries)
        try:
            step = self.read_time(self.step)
            if step <= 0:
                raise ValueError("Odstęp musi być większy od zera.")
        except ValueError as exc:
            self.status.set(str(exc))
            return
        for path in sorted(files,key=natural):
            t = self.entries[-1][1]+step if self.entries else 0
            self.entries.append((Path(path),t))
        self.refresh(begin)

    def move(self, delta):
        i = self.index()
        if i is None or not 0 <= i+delta < len(self.entries):
            return
        j = i+delta
        a, t = self.entries[i]
        b, s = self.entries[j]
        self.entries[i], self.entries[j] = (b,t), (a,s)
        self.refresh(j)

    def remove(self):
        i = self.index()
        if i is None:
            return
        self.entries.pop(i)
        if i==0 and self.entries:
            start=self.entries[0][1]
            self.entries=[(p,t-start) for p,t in self.entries]
        self.refresh(i)

    @staticmethod
    def read_time(variable):
        try:
            value = float(variable.get().replace(",","."))
        except ValueError as exc:
            raise ValueError("Wpisz czas w sekundach.") from exc
        if not 0 <= value <= 120:
            raise ValueError("Czas musi mieścić się w zakresie 0-120 s.")
        return value

    def set_time(self):
        i = self.index()
        if i is None:
            return
        try:
            value=self.read_time(self.mark)
            if i==0 and value!=0 or i>0 and value<=self.entries[i-1][1] or i+1<len(self.entries) and value>=self.entries[i+1][1]:
                raise ValueError("Pierwsza klatka zaczyna się w 0 s. Pozostałe czasy muszą rosnąć.")
            self.entries[i]=(self.entries[i][0],value)
            self.refresh(i)
        except ValueError as exc:
            self.status.set(str(exc))

    def even_times(self):
        try:
            step=self.read_time(self.step)
            if step<=0 or (len(self.entries)-1)*step>120:
                raise ValueError("Wybierz dodatni odstęp tak, aby animacja trwała najwyżej 120 s.")
            self.entries=[(p,i*step) for i,(p,_) in enumerate(self.entries)]
            self.refresh(self.index() or 0)
        except ValueError as exc:
            self.status.set(str(exc))

    def start(self):
        word=self.word.get().strip()
        entries=list(self.entries)
        try:
            validate_input(word,entries)
        except ValueError as exc:
            self.status.set(str(exc))
            return
        output=filedialog.asksaveasfilename(defaultextension=".json",initialfile=f"{word}.json",filetypes=[("Animacja JSON","*.json")])
        if output:
            self.submit(word,entries,output,self.mirror.get())

    def submit(self, word, entries, output, mirror):
        if self.running:
            return
        self.running=True
        for widget in self.widgets:
            widget.state(["disabled"])
        self.progress.configure(value=0,maximum=len(entries))
        self.status.set("Uruchamiam rozpoznawanie stopklatek…")
        threading.Thread(target=self.worker,args=(word,entries,output,mirror),daemon=True).start()

    def worker(self, word, entries, output, mirror):
        try:
            result = convert(word,entries,output,mirror,lambda i,n:self.pending.put(("progress",(i,n))))
            weak = sum(any(v!="measured" for v in f["quality"].values()) for f in result["frames"] if not f.get("boundary"))
            self.pending.put(("done",f"Zapisano {Path(output).name}. Klatki z niepełnym pomiarem: {weak}/{len(entries)}. Dodano pozę spoczynkową na początku i końcu."))
        except Exception as exc:
            self.pending.put(("error",str(exc)))

    def poll(self):
        try:
            while True:
                kind, value = self.pending.get_nowait()
                if kind=="progress":
                    i,n=value
                    self.progress.configure(value=i)
                    self.status.set(f"Przetworzono {i} z {n} stopklatek.")
                else:
                    self.running=False
                    for widget in self.widgets:
                        widget.state(["!disabled"])
                    self.status.set(value if kind=="done" else "Błąd: "+value)
        except queue.Empty:
            pass
        self.root.after(100,self.poll)


def main():
    root=tk.Tk()
    app=Studio(root)
    def close():
        has_work = (app.running or app.camera.clip is not None or app.camera.state in ("countdown","recording","finishing")
                    or app.video.running or app.video.clip is not None and not app.video.saved)
        if has_work and not messagebox.askyesno("Zakończyć?", "Trwa przetwarzanie lub jest niezapisane nagranie. Zamknąć program?"):
            return
        app.camera.shutdown()
        app.video.close()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    root.mainloop()


if __name__=="__main__":
    main()
