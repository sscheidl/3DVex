import io
import json
import math
import os
import queue
import re
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import serial
from PIL import Image, ImageOps, ImageTk
from serial.tools import list_ports

from sony import Camera, CameraError
from sony_usb import FORMATS, ISO_AUTO, UsbCamera, comparable


INFO = re.compile(r"TURNTABLE 2 STEPS=(\d+) GRID=(\d+) DIR=(CW|CCW)")
STATUS = re.compile(r"STATUS (IDLE|MOVING|SETTLING) STEPS=(-?\d+) INDEX=(-|\d+)")
MODES = ("Rasterlauf", "Nächste Position", "Halbschritte", "Umdrehungen", "Dauerlauf")
STATES = {"IDLE": "Bereit", "MOVING": "Fährt", "SETTLING": "Beruhigt sich"}
ERRORS = {
    "ERR ZERO": "Bitte den Teller an der Startmarke ausrichten und Null setzen.",
    "ERR BUSY": "Der Nano führt bereits eine Bewegung aus.",
    "ERR JOG": "Der Nano hat die Schrittzahl abgelehnt.",
    "ERR GRID": "Der Nano hat die Rastereinstellung abgelehnt.",
}
INK = "#172b39"
MUTED = "#496170"
PAPER = "#f3f7f9"
PHOTOS = Path.home() / "Pictures" / "Drehteller"
SETTINGS = Path(os.environ.get("APPDATA", Path.home())) / "Drehteller" / "einstellungen.json"
PREVIEW = (420, 280)
# Auswahllisten in Drittelstufen. Die Kamera übernimmt, was Objektiv und Modus zulassen.
ISO_VALUES = ("80", "100", "125", "160", "200", "250", "320", "400", "500", "640", "800", "1000", "1250",
              "1600", "2000", "2500", "3200", "4000", "5000", "6400", "8000", "10000", "12800")
APERTURES = ("1.8", "2", "2.2", "2.5", "2.8", "3.2", "3.5", "4", "4.5", "5", "5.6", "6.3", "7.1", "8", "9",
             "10", "11")
TIMES = ("30 s", "15 s", "8 s", "4 s", "2 s", "1 s", "1/2", "1/4", "1/8", "1/15", "1/20", "1/25", "1/30",
         "1/40", "1/50", "1/60", "1/80", "1/100", "1/125", "1/160", "1/200", "1/250", "1/320", "1/400",
         "1/500", "1/640", "1/800", "1/1000", "1/1250", "1/1600", "1/2000")


def exposure_text(name, raw):
    """Rohwert der Kamera als Text für das Auswahlfeld."""
    if raw is None:
        return ""
    if name == "iso":
        return "AUTO" if raw == ISO_AUTO else str(raw)
    if name == "blende":
        return f"{raw / 100:g}"
    numerator, denominator = raw >> 16, raw & 0xFFFF
    if not numerator or not denominator:
        return "BULB"
    if denominator > numerator and denominator % numerator == 0:
        return f"1/{denominator // numerator}"
    return f"{numerator / denominator:.2g} s" if denominator > numerator else f"{numerator / denominator:g} s"


def exposure_target(name, text):
    """Text des Auswahlfelds als Vergleichswert für UsbCamera.set_exposure."""
    if name == "iso":
        return float(text)
    if name == "blende":
        return float(text) * 100
    return float(text[2:]) if text.startswith("1/") else 1 / float(text.split()[0])


def write_safely(file, text):
    """Ersetzt die Datei erst, wenn der neue Inhalt vollständig geschrieben ist."""
    part = file.with_name(file.name + ".neu")
    part.write_text(text, encoding="utf-8")
    os.replace(part, file)


def load_preview(files):
    """Liefert ein verkleinertes Bild der Aufnahme oder None. RAW-Dateien enthalten ein JPEG."""
    for file in sorted(files, key=lambda name: not name.lower().endswith((".jpg", ".jpeg"))):
        try:
            source = file
            if not file.lower().endswith((".jpg", ".jpeg")):
                # Die RAW-Datei enthält vorn ein kleines und ein großes JPEG. Das größere gewinnt.
                with open(file, "rb") as raw:
                    data = raw.read(4_000_000)
                best, start = (0, None), data.find(b"\xff\xd8\xff")
                while start >= 0:
                    try:
                        with Image.open(io.BytesIO(data[start:])) as candidate:
                            best = max(best, (candidate.width, start))
                    except (OSError, ValueError):
                        pass
                    start = data.find(b"\xff\xd8\xff", start + 3)
                if best[1] is None:
                    continue
                source = io.BytesIO(data[best[1]:])
            with Image.open(source) as image:
                image.draft("RGB", (PREVIEW[0] * 2, PREVIEW[1] * 2))
                image = ImageOps.exif_transpose(image)
                image.thumbnail(PREVIEW)
                return image.convert("RGB")
        except (OSError, ValueError):
            continue
    return None
ACCENT = "#00776b"


class Drehteller:
    def __init__(self, root):
        self.root = root
        self.port = None
        self.port_names = {}
        self.rx = bytearray()
        self.info = None
        self.last_status = 0.0
        self.next_query = 0.0
        self.deadline = 0.0
        self.operation = None
        self.zero_config = None
        self.state = "IDLE"
        self.steps = 0
        self.index = None
        self.on_disconnected = None
        self.camera = None
        self.camera_busy = False
        self.camera_events = queue.Queue()
        self.photos = 0
        self.series = None      # Laufende Serie: Rasterpositionen, deren Foto schon gespeichert ist.
        self.shot_position = None
        self.closing = False
        self.settings = self.load_settings()
        self.folder = Path(self.settings["ordner"]) if self.settings.get("ordner") else PHOTOS
        self.scan_folder = None
        self.preview_image = None
        self.wanted = None

        self.selection = tk.StringVar()
        self.connection = tk.StringVar(value="Nicht verbunden")
        self.mode = tk.StringVar(value=MODES[0])
        self.direction = tk.StringVar(value="Im Uhrzeigersinn")
        self.reverse = tk.BooleanVar()
        self.positions = tk.StringVar(value="24")
        self.count = tk.StringVar(value="1")
        self.unit = tk.StringVar()
        self.camera_state = tk.StringVar(value="Kamera nicht verbunden")
        self.auto_shoot = tk.BooleanVar()
        saved_format = self.settings.get("format")
        self.format = tk.StringVar(value=saved_format if saved_format in FORMATS else "JPG")
        self.folder_text = tk.StringVar(value=str(self.folder))
        self.exposure = {name: tk.StringVar() for name in ("iso", "blende", "zeit")}
        self.message = tk.StringVar(value="COM-Port wählen und verbinden.")
        self.readout = tk.StringVar(value="Winkel und Rasterposition erscheinen nach dem Verbinden.")

        self.build()
        self.scan_ports()
        self.sync_controls()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(40, self.tick)

    def build(self):
        self.root.title("Drehteller-Steuerung")
        self.root.geometry("1010x790")
        self.root.minsize(1010, 790)
        self.root.configure(background=PAPER)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=PAPER)
        style.configure("TLabel", background=PAPER, foreground=INK, font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 20))
        style.configure("Status.TLabel", foreground=MUTED)
        style.configure("TCheckbutton", background=PAPER, foreground=INK, font=("Segoe UI", 10))
        style.configure("TLabelframe", background=PAPER, bordercolor="#c3d1d7")
        style.configure("TLabelframe.Label", background=PAPER, foreground=INK, font=("Segoe UI Semibold", 11))
        # Feste Breite, damit alle Schaltflächen gleich groß sind.
        style.configure("TButton", padding=(10, 5), font=("Segoe UI", 10), width=16, anchor="center")
        style.configure("Run.TButton", background=ACCENT, foreground="#ffffff")
        style.map("Run.TButton", background=[("disabled", "#e2e8eb"), ("active", "#005d55")],
                  foreground=[("disabled", MUTED)])
        style.configure("Stop.TButton", foreground="#942535")
        style.configure("TSizegrip", background=PAPER)

        page = ttk.Frame(self.root, padding=(20, 12, 20, 10))
        page.pack(expand=True, fill="both")
        ttk.Label(page, text="Drehteller-Steuerung", style="Title.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Label(page, textvariable=self.message, wraplength=900, padding=(0, 8, 0, 0)).pack(
            side="bottom", anchor="w")
        ttk.Separator(page).pack(side="bottom", fill="x", pady=(10, 0))
        body = ttk.Frame(page)
        body.pack(expand=True, fill="both")
        left = ttk.Frame(body)
        left.pack(side="left", anchor="n", padx=(0, 18))
        right = ttk.Frame(body)
        right.pack(side="left", expand=True, fill="both")

        # Beide Bereiche nutzen dasselbe Raster: drei gleich breite Spalten in Schaltflächenbreite.
        def section(title):
            frame = ttk.LabelFrame(left, text=title, padding=(14, 6, 14, 12))
            frame.pack(fill="x", pady=(0, 12))
            for column in range(3):
                frame.columnconfigure(column, uniform="spalte")
            return frame

        def cell(widget, row, column, span=1, sticky="ew"):
            widget.grid(row=row, column=column, columnspan=span, sticky=sticky, pady=4,
                        padx=(0, 0 if column + span == 3 else 6))
            return widget

        table = section("Drehteller")
        cell(ttk.Label(table, text="Anschluss"), 0, 0)
        self.ports = cell(ttk.Combobox(table, textvariable=self.selection, state="readonly"), 0, 1, 2)
        self.refresh = cell(ttk.Button(table, text="Ports suchen", command=self.scan_ports), 1, 0)
        self.connect_button = cell(ttk.Button(table, text="Verbinden", command=self.toggle_port), 1, 1)
        cell(ttk.Label(table, textvariable=self.connection, style="Status.TLabel"), 1, 2)
        cell(ttk.Label(table, text="Betriebsart"), 2, 0)
        cell(ttk.Combobox(table, values=MODES, textvariable=self.mode, state="readonly"), 2, 1, 2)
        cell(ttk.Label(table, text="Richtung"), 3, 0)
        cell(ttk.Combobox(table, values=("Im Uhrzeigersinn", "Gegen Uhrzeigersinn"), textvariable=self.direction,
                          state="readonly"), 3, 1, 2)
        cell(ttk.Checkbutton(table, text="Richtungszuordnung tauschen", variable=self.reverse), 4, 0, 3)
        cell(ttk.Label(table, text="Rasterpositionen"), 5, 0)
        self.grid_entry = cell(ttk.Spinbox(table, from_=2, to=360, textvariable=self.positions), 5, 1)
        cell(ttk.Label(table, textvariable=self.unit), 6, 0)
        self.count_entry = cell(ttk.Entry(table, textvariable=self.count), 6, 1)
        self.zero_button = cell(ttk.Button(table, text="Null setzen", command=self.zero), 7, 0)
        self.start_button = cell(ttk.Button(table, text="Start", style="Run.TButton", command=self.start), 7, 1)
        self.stop_button = cell(ttk.Button(table, text="Stopp", style="Stop.TButton", command=self.stop), 7, 2)

        camera = section("Kamera")
        self.camera_button = cell(ttk.Button(camera, text="Kamera verbinden", command=self.toggle_camera), 0, 0)
        self.focus_button = cell(ttk.Button(camera, text="Fokussieren", command=self.manual_focus), 0, 1)
        self.shot_button = cell(ttk.Button(camera, text="Auslösen", command=self.manual_shot), 0, 2)
        cell(ttk.Label(camera, textvariable=self.camera_state, style="Status.TLabel"), 1, 0, 3)
        self.exposure_boxes = {}
        for column, (name, label, values) in enumerate((("iso", "ISO", ISO_VALUES), ("blende", "Blende", APERTURES),
                                                        ("zeit", "Belichtungszeit", TIMES))):
            ttk.Label(camera, text=label).grid(row=2, column=column, sticky="w", pady=(4, 0))
            box = cell(ttk.Combobox(camera, values=values, textvariable=self.exposure[name], state="disabled"),
                       3, column)
            box.bind("<<ComboboxSelected>>", lambda _, name=name: self.apply_exposure(name))
            self.exposure_boxes[name] = box
        cell(ttk.Label(camera, text="Dateiformat"), 4, 0)
        self.format_box = cell(ttk.Combobox(camera, values=list(FORMATS), textvariable=self.format,
                                            state="readonly"), 4, 1)
        self.format_box.bind("<<ComboboxSelected>>", lambda _: self.apply_format())
        self.folder_button = cell(ttk.Button(camera, text="Zielordner …", command=self.choose_folder), 5, 0)
        cell(ttk.Label(camera, textvariable=self.folder_text, style="Status.TLabel", wraplength=290), 5, 1, 2)
        cell(ttk.Checkbutton(camera, text="Beim Rasterlauf an jeder Position auslösen",
                             variable=self.auto_shoot), 6, 0, 3)

        position = ttk.LabelFrame(right, text="Position", padding=(10, 4, 10, 8))
        position.pack(expand=True, fill="both", pady=(0, 12))
        self.dial = tk.Canvas(position, background=PAPER, highlightthickness=0, height=190, width=420)
        self.dial.pack(expand=True, fill="both")
        self.dial.bind("<Configure>", lambda _: self.draw())
        ttk.Label(position, textvariable=self.readout, style="Status.TLabel", wraplength=330).pack()
        photo = ttk.LabelFrame(right, text="Letztes Foto", padding=(10, 6, 10, 10))
        photo.pack(fill="x", pady=(0, 12))
        self.preview = tk.Label(photo, background="#e6eff1", foreground=MUTED, text="Noch kein Foto",
                                font=("Segoe UI", 10))
        self.preview.pack()
        self.preview.configure(width=60, height=16)  # Platzhalter in Zeichen, bis ein Bild da ist.

        ttk.Sizegrip(self.root).place(relx=1.0, rely=1.0, anchor="se")
        self.mode.trace_add("write", lambda *_: self.sync_controls())
        self.reverse.trace_add("write", lambda *_: self.draw())

    def scan_ports(self):
        if self.port is not None:
            return
        previous = self.port_names.get(self.selection.get())
        try:
            ports = sorted(list_ports.comports())
        except OSError as error:
            self.message.set(f"COM-Ports konnten nicht gelesen werden: {error}")
            return
        self.port_names = {f"{port.device} · {port.description}": port.device for port in ports}
        self.ports.configure(values=list(self.port_names))
        detected = [port.device for port in ports if (port.vid, port.pid) == (0x1A86, 0x7523)
                    or "CH340" in port.description.upper()]
        names = {device: name for name, device in self.port_names.items()}
        selected = previous if previous in names else detected[0] if len(detected) == 1 else None
        self.selection.set(names.get(selected, ""))
        if len(detected) > 1 and selected is None:
            self.message.set("Mehrere CH340-Geräte erkannt. Bitte den COM-Port auswählen.")
        elif not ports:
            self.message.set("Kein COM-Port gefunden. Nano per USB anschließen und erneut suchen.")
        elif len(detected) == 1 and selected == detected[0]:
            self.message.set(f"CH340 erkannt ({selected}). Klicke auf Verbinden.")

    def toggle_port(self):
        if self.port is not None:
            self.disconnect()
            return
        device = self.port_names.get(self.selection.get())
        if not device:
            self.message.set("Bitte einen COM-Port auswählen.")
            return
        try:
            self.port = serial.Serial(device, 115200, timeout=0, write_timeout=0.25)
        except (serial.SerialException, OSError) as error:
            self.message.set(f"{device} konnte nicht geöffnet werden: {error}")
            return
        now = time.monotonic()
        self.next_query = now + 1.5
        self.deadline = now + 5.0
        self.connection.set(f"{device} · Prüfe Nano …")
        self.message.set("Warte auf den Drehteller-Sketch.")
        self.sync_controls()

    def disconnect(self, after=None):
        if self.port is None or self.info is None:
            self.drop_port("Verbindung getrennt.")
            if after:
                after()
            return
        if self.on_disconnected is None:
            self.on_disconnected = after or (lambda: None)
            self.stop()
            self.root.after(750, self.finish_disconnect)

    def finish_disconnect(self):
        callback = self.on_disconnected
        if callback is not None:
            self.on_disconnected = None
            self.drop_port("Verbindung getrennt.")
            self.root.after_idle(callback)

    def drop_port(self, message):
        if self.port is not None:
            self.port.close()
        self.port = self.info = self.operation = self.zero_config = None
        self.last_status = 0.0
        self.rx.clear()
        self.index = None
        self.steps = 0
        self.state = "IDLE"
        self.connection.set("Nicht verbunden")
        self.message.set(message)
        self.readout.set("Winkel und Rasterposition erscheinen nach dem Verbinden.")
        self.sync_controls()
        self.draw()

    def run_camera(self, kind, work):
        self.camera_busy = True
        self.sync_controls()

        def job():
            try:
                self.camera_events.put((kind, work(), None))
            except CameraError as error:
                self.camera_events.put((kind, None, str(error)))
            except Exception as error:  # Der Thread darf die Bedienung nie blockiert zurücklassen.
                self.camera_events.put((kind, None, f"Unerwarteter Kamerafehler: {error}"))

        threading.Thread(target=job, daemon=True).start()

    def toggle_camera(self):
        if self.camera_busy or self.operation == "scan":
            return
        if self.camera is not None:
            if isinstance(self.camera, UsbCamera):
                self.camera.close()
            self.camera = None
            self.camera_state.set("Kamera nicht verbunden")
            self.message.set("Kamera getrennt.")
            self.show_exposure(dict.fromkeys(self.exposure))
            self.sync_controls()
            return

        chosen_format = self.format.get()

        def connect():
            usb_error = None
            try:  # USB zuerst, sonst das WLAN der Kamera.
                camera = UsbCamera.find()
                if camera is not None:
                    try:
                        camera.set_format(chosen_format)
                    except BaseException:
                        camera.close()  # Sonst belegt die offene Sitzung den nächsten Versuch.
                        raise
                    return camera, None
            except CameraError as error:
                usb_error = error
            try:
                camera = Camera.find()
            except CameraError:
                if usb_error is not None:
                    raise usb_error
                raise CameraError("Keine Kamera gefunden. Per USB an der Kamera „PC-Fernbedienung“ einstellen "
                                  "oder den PC mit dem WLAN der Kamera verbinden.")
            return camera, camera.prepare()

        self.camera_state.set("Suche Kamera …")
        self.run_camera("connect", connect)

    def load_settings(self):
        try:
            settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(settings, dict):
            return {}
        # Nur Werte vom erwarteten Typ übernehmen, für alles andere gelten die Vorgaben.
        return {key: value for key, value in settings.items()
                if key in ("ordner", "format") and isinstance(value, str) and value.strip()}

    def save_settings(self):
        try:
            SETTINGS.parent.mkdir(parents=True, exist_ok=True)
            write_safely(SETTINGS, json.dumps({"ordner": str(self.folder), "format": self.format.get()},
                                              ensure_ascii=False, indent=1))
        except OSError:
            pass  # Ohne gespeicherte Einstellungen gelten beim nächsten Start die Vorgaben.

    def choose_folder(self):
        start = self.folder if self.folder.is_dir() else Path.home()
        chosen = filedialog.askdirectory(parent=self.root, initialdir=str(start), title="Zielordner für Fotos")
        if chosen:
            self.folder = Path(chosen)
            self.folder_text.set(str(self.folder))
            self.scan_folder = self.series = None  # Eine unterbrochene Serie wird im neuen Ordner nicht fortgesetzt.
            self.save_settings()

    def apply_format(self):
        self.save_settings()
        if isinstance(self.camera, UsbCamera) and not self.camera_busy and self.operation != "scan":
            camera, name = self.camera, self.format.get()
            self.run_camera("format", lambda: camera.set_format(name))

    def apply_exposure(self, name):
        if not isinstance(self.camera, UsbCamera) or self.camera_busy or self.operation == "scan":
            return
        camera, text = self.camera, self.exposure[name].get()
        self.wanted = (name, text)
        self.message.set("Stelle die Kamera schrittweise ein …")
        self.run_camera("exposure", lambda: camera.set_exposure(name, exposure_target(name, text)))

    def show_exposure(self, values):
        for name, raw in values.items():
            self.exposure[name].set(exposure_text(name, raw))

    def table_resting(self):
        """Wahr, wenn kein Teller verbunden ist oder er steht und keine Fahrt läuft."""
        return self.info is None or (self.operation is None and self.state == "IDLE")

    def manual_shot(self):
        if self.camera is not None and not self.camera_busy and self.table_resting():
            self.message.set("Löse aus …")
            self.shoot(self.folder / time.strftime("Foto-%Y%m%d-%H%M%S"))

    def manual_focus(self):
        if self.camera is not None and not self.camera_busy and self.table_resting():
            self.message.set("Stelle scharf …")
            self.run_camera("focus", self.camera.focus)

    def shoot(self, target=None):
        self.shot_position = None
        if target is None:  # Aufnahme der Serie: Der Name nennt die Rasterposition.
            self.shot_position = self.index
            target = self.scan_folder / f"foto-{self.index + 1:03d}"
        camera = self.camera

        def work():
            files = camera.take_picture(target)
            return files, load_preview(files)

        self.run_camera("shot", work)

    def camera_event(self, kind, result, error):
        self.camera_busy = False
        if self.closing:
            if kind == "connect" and not error:
                self.camera = result[0]
            self.finish_close()
            return
        if error and isinstance(self.camera, UsbCamera) and self.camera.closed:
            self.camera = None  # Die Sitzung ist nach einem Hänger oder Abziehen verloren.
            self.camera_state.set("Kamera nicht verbunden")
            self.show_exposure(dict.fromkeys(self.exposure))
        if kind == "connect":
            if error:
                self.camera_state.set("Kamera nicht verbunden")
                self.message.set(error)
            else:
                self.camera, hint = result
                self.camera_state.set(f"Kamera: {self.camera.name}")
                self.message.set(hint or "Kamera verbunden. Mit Auslösen lässt sich ein Testfoto aufnehmen.")
                if isinstance(self.camera, UsbCamera):
                    self.run_camera("exposure", self.camera.exposure)
        elif kind == "exposure":
            wanted, self.wanted = self.wanted, None
            if error:
                self.message.set(error)
            else:
                self.show_exposure(result)
                if wanted and wanted[0] == "iso" and self.exposure["iso"].get() == "AUTO":
                    self.message.set("Die ISO-Automatik lässt sich per USB nicht verlassen. "
                                     "Bitte an der Kamera einen festen ISO-Wert wählen.")
                elif wanted and self.exposure[wanted[0]].get() != wanted[1]:
                    self.message.set(f"Die Kamera lässt {wanted[1]} hier nicht zu und steht auf "
                                     f"{self.exposure[wanted[0]].get() or 'unbekannt'}. Moduswahlrad auf M?")
                elif wanted:
                    self.message.set("Belichtung eingestellt.")
        elif kind == "format":
            self.message.set(error or f"Dateiformat {self.format.get()} eingestellt.")
        elif kind == "focus":
            self.message.set(error or "Scharfgestellt. Für eine Serie danach an der Kamera auf manuellen Fokus stellen.")
        elif error:
            if self.operation == "scan":
                self.operation = None
                self.message.set(f"Rasterlauf angehalten. {error} Start setzt an dieser Position fort.")
            else:
                self.message.set(error)
        else:
            files, image = result
            if image is not None:
                self.preview_image = ImageTk.PhotoImage(image)
                self.preview.configure(image=self.preview_image, text="", width=0, height=0)
            if self.series is not None and self.shot_position is not None:
                self.series.add(self.shot_position)  # Auch nach Stopp: Dieses Bild liegt schon im Ordner.
                self.photos = len(self.series)
            if self.operation == "scan":
                self.message.set(f"Foto {self.photos} aufgenommen.")
                self.send("NEXT")
            else:
                self.message.set(f"Foto gespeichert: {files[0]}" if files else "Foto aufgenommen.")
        self.sync_controls()

    def close(self):
        """Schließt erst, wenn der laufende Kameraauftrag beendet ist, spätestens nach 30 Sekunden."""
        if self.closing:
            return
        self.closing = True
        if self.operation == "scan":
            self.operation = None
        if self.camera_busy:
            self.message.set("Warte auf die Kamera, dann schließt das Fenster …")
            self.root.after(30000, self.finish_close)
        else:
            self.finish_close()

    def finish_close(self):
        if self.closing == "done":
            return
        self.closing = "done"
        camera, self.camera = self.camera, None
        if isinstance(camera, UsbCamera):
            camera.close()
            camera.thread.join(2.0)  # Die Kamera wird in ihrem eigenen Thread freigegeben.
        self.disconnect(self.root.destroy)

    def send(self, command):
        if self.port is None:
            return False
        try:
            self.port.write((command + "\n").encode("ascii"))
            return True
        except (serial.SerialException, OSError) as error:
            self.drop_port(f"Verbindung verloren: {error}")
            return False

    def selection_direction(self):
        clockwise = self.direction.get() == "Im Uhrzeigersinn"
        return "CW" if clockwise != self.reverse.get() else "CCW"

    def configuration(self):
        try:
            count = int(self.positions.get())
        except ValueError:
            count = 0
        if not 2 <= count <= 360:
            self.message.set("Bitte eine Rastergröße zwischen 2 und 360 eingeben.")
            return None
        return count, self.selection_direction()

    def zero(self):
        configuration = self.configuration()
        if configuration is None or not self.can_start():
            return
        self.zero_config = configuration
        self.series = self.scan_folder = None
        self.operation = "configure"
        self.message.set("Setze Nullpunkt an der aktuellen Position …")
        self.send(f"GRID {configuration[0]} {configuration[1]}")
        self.sync_controls()

    def start(self):
        if not self.can_start():
            return
        mode = self.mode.get()
        direction = self.selection_direction()
        if mode in MODES[:2]:
            configuration = self.configuration()
            if configuration is None:
                return
            if self.index is None or self.index >= configuration[0] or configuration != self.info[1:]:
                self.message.set("Bitte an der Startmarke Null setzen. Dabei werden Positionen und Richtung übernommen.")
                return
            if mode == MODES[0] and self.auto_shoot.get():
                if self.camera is None or self.camera_busy:
                    self.message.set("Bitte zuerst die Kamera verbinden oder die Auslösung abwählen.")
                    return
                if not self.send("STATUS"):  # Ohne Verbindung zum Teller kein Foto.
                    return
                self.operation = "scan"
                if self.series is None or self.scan_folder is None:
                    self.series = set()
                    self.scan_folder = self.folder / time.strftime("Scan-%Y%m%d-%H%M%S")
                self.photos = len(self.series)
                if self.index in self.series:  # Das Foto dieser Position gibt es schon: nur weiterfahren.
                    self.message.set("Rasterlauf fortgesetzt.")
                    self.send("NEXT")
                    self.sync_controls()
                else:
                    self.message.set("Rasterlauf mit Kamera gestartet.")
                    self.shoot()
                return
            operation, command = ("run", "RUN") if mode == MODES[0] else ("next", "NEXT")
        elif mode == "Dauerlauf":
            operation, command = "spin", f"SPIN {direction}"
        else:
            try:
                count = int(self.count.get())
            except ValueError:
                count = 0
            steps = count * self.info[0] if mode == "Umdrehungen" else count
            signed_steps = steps if direction == "CW" else -steps
            if steps <= 0 or steps > 2**31 - 1 or not -(2**31) <= self.steps + signed_steps < 2**31:
                self.message.set("Bitte eine gültige positive ganze Anzahl eingeben.")
                return
            operation, command = "jog", f"JOG {signed_steps}"
        self.operation = operation
        self.message.set("Fahrt gestartet.")
        self.send(command)
        self.sync_controls()

    def stop(self):
        if self.info is not None:
            self.operation = "stop"
            self.zero_config = None
            self.send("STOP")
            self.sync_controls()

    def can_start(self):
        return (self.info is not None and self.operation is None and self.state == "IDLE"
                and self.last_status > 0 and not self.camera_busy and not self.closing)

    def sync_controls(self):
        opened = self.port is not None
        self.ports.configure(state="disabled" if opened else "readonly")
        self.refresh.configure(state="disabled" if opened else "normal")
        self.connect_button.configure(text="Trennen" if opened else "Verbinden")
        for button in (self.zero_button, self.start_button):
            button.configure(state="normal" if self.can_start() else "disabled")
        self.stop_button.configure(state="normal" if self.info else "disabled")
        scanning = self.operation == "scan"
        self.camera_button.configure(text="Kamera trennen" if self.camera else "Kamera verbinden",
                                     state="disabled" if self.camera_busy or scanning else "normal")
        self.format_box.configure(state="disabled" if self.camera_busy or scanning
                                  or (self.camera and not isinstance(self.camera, UsbCamera)) else "readonly")
        self.folder_button.configure(state="disabled" if scanning else "normal")
        usable = isinstance(self.camera, UsbCamera) and not self.camera_busy and not scanning
        for box in self.exposure_boxes.values():
            box.configure(state="readonly" if usable else "disabled")
        for button in (self.focus_button, self.shot_button):
            button.configure(state="normal" if self.camera and not self.camera_busy and self.table_resting()
                             else "disabled")
        mode = self.mode.get()
        self.unit.set({"Halbschritte": "Anzahl Schritte", "Umdrehungen": "Anzahl Runden"}.get(mode, "Anzahl"))
        self.count_entry.configure(state="normal" if mode in MODES[2:4] else "disabled")

    def process_line(self, line):
        info = INFO.fullmatch(line)
        status = STATUS.fullmatch(line)
        if info:
            self.info = (int(info[1]), int(info[2]), info[3])
            if self.operation == "configure":
                if self.info[1:] != self.zero_config:
                    self.operation = None
                    self.message.set("Der Nano hat die Rastereinstellungen nicht übernommen.")
                else:
                    self.operation = "zero"
                    self.send("ZERO")
            elif self.last_status == 0:
                self.positions.set(str(self.info[1]))
                self.send("STATUS")
        elif status and self.info:
            previous = self.last_status
            self.last_status = time.monotonic()
            self.state, steps, index = status.groups()
            self.steps = int(steps)
            self.index = None if index == "-" else int(index)
            self.connection.set(f"{self.port.port} · {STATES[self.state]}")
            if previous == 0:
                self.message.set("Verbunden. Für einen Rasterlauf zuerst Null setzen.")
        elif line == "BOOT" and self.info:
            self.operation = self.info = self.zero_config = None
            self.last_status = 0
            self.deadline = time.monotonic() + 5
            self.message.set("Nano wurde neu gestartet. Prüfe Verbindung …")
        elif line.startswith("READY "):
            self.message.set(f"Position {line[6:]} erreicht.")
            if self.operation == "scan" and line[6:].isdigit():
                self.index = int(line[6:])  # Die Statusabfrage kann der Meldung hinterherhinken.
                self.shoot()
            elif self.operation in ("zero", "next"):
                self.operation = None
                self.send("STATUS")
        elif line in ("DONE", "JOG DONE", "STOPPED"):
            scanned = self.operation == "scan"
            self.operation = None
            self.state = "IDLE"
            self.index = None
            self.message.set({"DONE": "Rasterlauf abgeschlossen.", "JOG DONE": "Fahrt abgeschlossen.",
                              "STOPPED": "Motor gestoppt."}[line])
            if scanned and line == "DONE":
                saved = f" Ordner: {self.scan_folder}" if isinstance(self.camera, UsbCamera) else ""
                self.message.set(f"Rasterlauf abgeschlossen. {self.photos} Fotos aufgenommen.{saved}")
                self.series = self.scan_folder = None
            if line == "STOPPED" and self.on_disconnected is not None:
                self.finish_disconnect()
            else:
                self.send("STATUS")
        elif line.startswith("ERR ") and self.info is None:
            if line == "ERR COMMAND":
                self.drop_port("Der Nano braucht den aktuellen Drehteller-Sketch für die App.")
        elif line.startswith("ERR "):
            self.operation = None
            self.message.set(ERRORS.get(line, f"Nano meldet {line}."))
        self.sync_controls()
        self.draw()

    def tick(self):
        now = time.monotonic()
        while not self.camera_events.empty():
            self.camera_event(*self.camera_events.get())
        if self.port is not None:
            try:
                self.rx.extend(self.port.read(min(self.port.in_waiting, 1024)))
                while b"\n" in self.rx and self.port is not None:
                    line, _, self.rx = self.rx.partition(b"\n")
                    self.process_line(line.decode("ascii", errors="replace").strip())
                if len(self.rx) > 1024:
                    self.rx.clear()
            except (serial.SerialException, OSError) as error:
                self.drop_port(f"Verbindung verloren: {error}")
        if self.port is not None:
            if self.last_status == 0 and now >= self.deadline:
                self.drop_port("Keine passende Antwort. COM-Port und Drehteller-Sketch prüfen.")
            elif self.last_status and now - self.last_status > 2.5:
                self.send("STOP")
                self.drop_port("Der Nano antwortet nicht mehr.")
            elif now >= self.next_query:
                self.send("INFO" if self.info is None else "STATUS")
                self.next_query = now + 0.3
        self.root.after(40, self.tick)

    def draw(self):
        """Zeichnet den Teller in Schrägansicht: Sockel, Scheibe mit Rastermarken, Zeiger mit Stift."""
        canvas = self.dial
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        radius = max(30.0, min(width / 2 - 14, (height - 20) / 1.32))
        depth, thickness = radius * 0.42, radius * 0.13  # Halbachse der Ellipse und Scheibendicke
        center_x, center_y = width / 2, height / 2 - 1.2 * thickness

        def ellipse(size, drop=0.0, **options):
            canvas.create_oval(center_x - radius * size, center_y + drop - depth * size,
                               center_x + radius * size, center_y + drop + depth * size, **options)

        def cylinder(size, top, bottom, color):
            ellipse(size, bottom, fill=color, outline="")
            canvas.create_rectangle(center_x - radius * size, center_y + top, center_x + radius * size,
                                    center_y + bottom, fill=color, outline="")

        def point(angle, size, lift=0.0):
            return center_x + radius * size * math.sin(angle), center_y - depth * size * math.cos(angle) - lift

        ellipse(1.07, 2.7 * thickness, fill="#dde7ea", outline="")       # Schatten
        cylinder(0.74, thickness, 2.5 * thickness, "#22394a")            # Sockel
        ellipse(0.74, 2.5 * thickness, fill="", outline="#172b39")
        cylinder(1.0, 0, thickness, "#8ea8b2")                           # Rand der Scheibe
        canvas.create_arc(center_x - radius, center_y + thickness - depth, center_x + radius,
                          center_y + thickness + depth, start=180, extent=180, style="arc", outline="#6f8a95")
        ellipse(1.0, fill="#eef4f6", outline="#9db5bd", width=2)         # Oberseite
        ellipse(0.84, fill="#e4edf0", outline="#d0dde2")

        ticks = self.info[1] if self.info else 24
        if ticks <= 72:
            for tick in range(ticks):
                angle = math.tau * tick / ticks
                canvas.create_line(*point(angle, 0.86 if tick else 0.78), *point(angle, 0.98),
                                   fill=ACCENT if tick == 0 else MUTED, width=3 if tick == 0 else 1)
        if self.info:
            rotation = -self.steps if self.reverse.get() else self.steps
            degrees = (rotation % self.info[0]) * 360 / self.info[0]
            angle = math.radians(degrees)
            canvas.create_polygon(*point(angle + math.pi / 2, 0.06), *point(angle, 0.72),
                                  *point(angle - math.pi / 2, 0.06), fill=ACCENT, outline="")
            foot_x, foot_y = point(angle, 0.72)
            head = radius * 0.05
            canvas.create_oval(foot_x - head, foot_y - head * 0.42, foot_x + head, foot_y + head * 0.42,
                               fill="#c3d2d7", outline="")
            canvas.create_line(foot_x, foot_y, foot_x, foot_y - radius * 0.17, fill=INK, width=2)
            canvas.create_oval(foot_x - head, foot_y - radius * 0.17 - head, foot_x + head,
                               foot_y - radius * 0.17 + head, fill=ACCENT, outline="#005d55")
            position = "–" if self.index is None else f"{self.index % ticks} / {ticks}"
            self.readout.set(f"Winkel geschätzt: {degrees:.1f}°   ·   Raster: {position}")
        ellipse(0.07, fill=INK, outline="")                              # Nabe


def camera_test(folder):
    """Diagnose ohne Fenster: Drehteller.exe --kameratest <Ordner> schreibt kameratest.txt dorthin."""
    folder = Path(folder)
    lines = []
    try:
        camera = UsbCamera.find()
        lines.append(f"Kamera: {camera.name if camera else None}")
        if camera:
            camera.set_format("JPG")
            camera.focus()
            files = camera.take_picture(folder / "kameratest")
            image = load_preview(files)
            lines.append(f"Dateien: {files}")
            lines.append(f"Vorschau: {image.size if image else None}")
            camera.close()
    except Exception as error:
        lines.append(f"Fehler: {error!r}")
    (folder / "kameratest.txt").write_text("\n".join(lines), encoding="utf-8")


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--kameratest":
        camera_test(sys.argv[2])
        return
    root = tk.Tk()
    Drehteller(root)
    root.mainloop()


if __name__ == "__main__":
    main()
