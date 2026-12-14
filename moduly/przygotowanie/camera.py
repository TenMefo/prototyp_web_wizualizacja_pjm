"""Live landmark capture. The worker owns the camera and keeps only one preview image."""
from contextlib import ExitStack
from queue import Empty, Queue
from threading import Event, Lock, Thread
from time import monotonic

from convert import Detector, assemble

FPS = 15
MAX_SECONDS = 60
COUNTDOWN_SECONDS = 3


def open_capture(device):
    import cv2
    capture = cv2.VideoCapture(device)
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    return capture


class CameraSession:
    def __init__(self, device, mirror, capture_factory=open_capture):
        self.events = Queue()
        self.commands = Queue()
        self.closed = Event()
        self.preview_lock = Lock()
        self.preview = None
        self.worker = Thread(target=self._run, args=(device, mirror, capture_factory), daemon=True)
        self.worker.start()

    def start_take(self, word, countdown=COUNTDOWN_SECONDS):
        deadline = monotonic() + countdown
        self.commands.put(("start", (word, deadline)))
        return deadline

    def stop_take(self):
        self.commands.put(("stop", None))

    def close(self):
        self.closed.set()

    def take_preview(self):
        with self.preview_lock:
            result = self.preview
            self.preview = None
        return result

    def _run(self, device, mirror, capture_factory):
        try:
            import cv2
            with ExitStack() as stack:
                capture = capture_factory(device)
                stack.callback(capture.release)
                if not capture.isOpened():
                    raise RuntimeError("Nie można otworzyć kamery. Sprawdź numer kamery i uprawnienia systemowe.")
                detector = Detector(stack, video=True)
                self._read_frames(capture, detector, cv2, mirror)
        except Exception as exc:
            self.events.put(("error", str(exc)))
        finally:
            self.events.put(("closed", None))

    def _read_frames(self, capture, detector, cv2, mirror):
        launch = monotonic()
        last_timestamp = -1
        word = None
        countdown_until = None
        first_sample = None
        next_sample = 0
        next_preview = 0
        failures = 0
        ready = False
        entries, measurements = [], []

        def finish():
            nonlocal word, countdown_until, first_sample
            if word is None:
                return
            try:
                if len(measurements) < 2:
                    raise ValueError("Nagranie jest za krótkie. Zarejestruj co najmniej dwie klatki gestu.")
                clip = assemble(word, entries, measurements, mirror, source_type="local-camera")
                weak = sum(any(value != "measured" for value in item["quality"].values()) for item in measurements)
                self.events.put(("take", (clip, len(measurements), weak)))
            except ValueError as exc:
                self.events.put(("take_error", str(exc)))
            word = countdown_until = first_sample = None
            entries.clear()
            measurements.clear()

        try:
            while not self.closed.is_set():
                try:
                    while True:
                        command, value = self.commands.get_nowait()
                        if command == "start" and word is None:
                            word, countdown_until = value
                        elif command == "stop" and countdown_until is not None and first_sample is None:
                            word = countdown_until = None
                            self.events.put(("take_error", "Anulowano odliczanie."))
                        elif command == "stop":
                            finish()
                except Empty:
                    pass

                ok, frame = capture.read()
                timestamp = monotonic()
                if not ok or frame is None:
                    failures += 1
                    if failures >= 12:
                        raise RuntimeError("Kamera przestała dostarczać obraz. Sprawdź połączenie lub wybierz inne urządzenie.")
                    self.closed.wait(.05)
                    continue
                failures = 0
                can_record = word is not None and timestamp >= countdown_until
                publish_preview = timestamp >= next_preview
                if can_record or publish_preview:
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    if mirror:
                        rgb = cv2.flip(rgb, 1)
                if publish_preview:
                    h, w = rgb.shape[:2]
                    factor = min(1., 740/w, 410/h)
                    preview = cv2.resize(rgb, (max(1, round(w*factor)), max(1, round(h*factor))), interpolation=cv2.INTER_AREA)
                    with self.preview_lock:
                        self.preview = preview
                    next_preview = timestamp + 1/30
                    if not ready:
                        self.events.put(("ready", None))
                        ready = True
                if can_record and timestamp >= next_sample and not self.closed.is_set():
                    if first_sample is None:
                        first_sample = timestamp
                    t = timestamp - first_sample
                    if t >= MAX_SECONDS:
                        finish()
                        continue
                    next_sample = timestamp + 1/FPS
                    ms = max(last_timestamp + 1, round((timestamp-launch)*1000))
                    last_timestamp = ms
                    measurement = detector.measure_rgb(rgb, ms)
                    entries.append((None, t))
                    measurements.append(measurement)
                    self.events.put(("recording", (t, len(entries), measurement)))
        finally:
            if word is not None and measurements:
                finish()
