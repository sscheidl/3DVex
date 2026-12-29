"""Tests ohne Geräte: Kamera und Nano sind Attrappen. Aufruf: python -B tests.py

Die Tests stellen die Befunde aus Codex-Pruefbericht-Kamera.md nach. Arbeitsdateien liegen
in .work neben dieser Datei und werden am Ende gelöscht.
"""
import http.server
import json
import shutil
import struct
import sys
import threading
import time
import tkinter as tk
import traceback
from pathlib import Path

from PIL import Image, ImageDraw

import drehteller
import masken
import sony
import sony_usb
from sony import CameraError

WORK = Path(__file__).resolve().parent / ".work" / "tests"
JPEG = b"\xff\xd8\xff\xe0" + b"J" * 60
RAW = b"II*\x00" + b"R" * 60


def fails(work, text=""):
    try:
        work()
    except CameraError as error:
        assert text in str(error), error
        return str(error)
    raise AssertionError("CameraError erwartet")


def properties(pending):
    """Antwort auf ALL_PROPERTIES mit dem Eintrag für wartende Bilder (D215, UINT16)."""
    return bytes(8) + struct.pack("<HHBB", sony_usb.PENDING, 4, 0, 0) + struct.pack("<HHB", 0, pending, 0)


class Answer:
    def __init__(self, size):
        self.size = size

    def GetStringValue(self, key):
        return "kontext"

    def GetUnsignedLargeIntegerValue(self, key):
        return self.size


class FakeUsb(sony_usb.UsbCamera):
    """UsbCamera, deren Treiberaufrufe durch eine Attrappe ersetzt sind."""

    def __init__(self, images=(), cut=None, always_pending=False, vanish=False):
        self.images = list(images)   # Bilder, die nach dem Auslösen bereitliegen
        self.ready = []
        self.cut = cut               # Liefert beim Bildabruf nur so viele Bytes
        self.always_pending, self.vanish = always_pending, vanish
        self.written, self.finished, self.stream = [], 0, b""
        self.keys = {name: name for name in ("context", "total")}
        super().__init__()

    def _start(self, command, opcode, params, size=None):
        if command == sony_usb.DATA_TO_WRITE:
            self.pending_write = (opcode, params)
            return Answer(size)
        if opcode == sony_usb.ALL_PROPERTIES:
            waiting = bool(self.ready) or self.always_pending
            if self.vanish and self.ready:
                self.ready = []      # Bild einmal angekündigt, bei der nächsten Abfrage weg
            self.stream = properties(0x8000 if waiting else 0)
        elif opcode == sony_usb.GET_OBJECT_INFO:
            image = self.ready[0] if self.ready else b""
            self.stream = bytes(8) + struct.pack("<I", len(image)) + bytes(60)
        elif opcode == sony_usb.GET_OBJECT:
            self.stream = self.ready.pop(0) if self.ready else b""
            announced = len(self.stream)
            if self.cut is not None:
                self.stream = self.stream[:self.cut]
            return Answer(announced)
        return Answer(len(self.stream))

    def _read_chunk(self, context, wanted):
        chunk, self.stream = self.stream[:3_000], self.stream[3_000:]  # Der Treiber liefert in Teilen.
        return chunk

    def _write_chunk(self, context, data):
        opcode, params = self.pending_write
        self.written.append((opcode, params, data))
        if params == (sony_usb.SHUTTER,) and data == struct.pack("<H", 2):
            self.ready = list(self.images)
        return len(data)

    def _finish(self, context, opcode):
        self.finished += 1


class FakeNano:
    """Serielle Schnittstelle, die wie der Drehteller-Sketch antwortet, aber sofort."""
    reject_next = 0
    state = "IDLE"

    def __init__(self, device, *args, **options):
        FakeNano.last = self
        self.port, self.out, self.sent = device, bytearray(), []
        self.grid, self.direction, self.index, self.steps = 24, "CW", None, 0

    in_waiting = property(lambda self: len(self.out))

    def read(self, count):
        data, self.out = bytes(self.out[:count]), self.out[count:]
        return data

    def say(self, line):
        self.out += (line + "\n").encode("ascii")

    def write(self, data):
        command = data.decode("ascii").strip()
        self.sent.append(command)
        if command == "INFO":
            self.say(f"TURNTABLE 2 STEPS=4113 GRID={self.grid} DIR={self.direction}")
        elif command == "STATUS":
            index = "-" if self.index is None else self.index
            self.say(f"STATUS {self.state} STEPS={self.steps} INDEX={index}")
        elif command.startswith("GRID "):
            _, grid, self.direction = command.split()
            self.grid, self.index = int(grid), None
            self.say(f"TURNTABLE 2 STEPS=4113 GRID={self.grid} DIR={self.direction}")
        elif command == "ZERO":
            self.index = self.steps = 0
            self.say("READY 0")
        elif command == "NEXT":
            if self.index is None:
                self.say("ERR ZERO")
            elif FakeNano.reject_next:
                FakeNano.reject_next -= 1
                self.say("ERR BUSY")
            else:
                self.index += 1
                if self.index == self.grid:
                    self.index = None
                    self.say("DONE")
                else:
                    self.say(f"READY {self.index}")
        elif command == "STOP":
            self.index = None
            self.say("STOPPED")
        elif command.startswith("JOG "):
            self.say("JOG DONE")

    def close(self):
        pass


class FakeCamera:
    """Kamera der App-Tests. Schreibt je Aufnahme eine kleine Datei."""
    name = "Attrappe"

    def __init__(self):
        self.targets, self.hold, self.closed = [], threading.Event(), False
        self.hold.set()

    def take_picture(self, target):
        self.hold.wait(10)
        self.targets.append(Path(target).name)
        Path(target).parent.mkdir(parents=True, exist_ok=True)
        file = Path(target).with_suffix(".jpg")
        file.write_bytes(JPEG)
        return [str(file)]

    def focus(self):
        pass


def pump(root, condition, seconds=8.0, text="Bedingung"):
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, f"Zeit abgelaufen: {text}"
        root.update()
        time.sleep(0.01)


def app_with_nano(grid=3):
    """Startet die App mit Attrappen-Nano und setzt den Nullpunkt."""
    drehteller.SETTINGS = WORK / "einstellungen.json"
    drehteller.serial.Serial = FakeNano
    drehteller.list_ports.comports = lambda: []
    FakeNano.reject_next, FakeNano.state = 0, "IDLE"
    root = tk.Tk()
    app = drehteller.Drehteller(root)
    app.folder = WORK / f"fotos-{time.monotonic_ns()}"
    app.port_names = {"Attrappe": "COMX"}
    app.selection.set("Attrappe")
    app.toggle_port()
    pump(root, lambda: app.last_status > 0, text="Verbindung")
    app.positions.set(str(grid))
    app.zero()
    pump(root, lambda: app.index == 0 and app.operation is None and app.can_start(), text="Nullpunkt")
    app.camera = FakeCamera()
    app.auto_shoot.set(True)
    return root, app, FakeNano.last


# ---- USB-Modul ----

def test_eigenschaften_unvollstaendig():
    good = properties(0x8000)
    assert sony_usb.current_values(good)[sony_usb.PENDING] == 0x8000
    fails(lambda: sony_usb.current_values(good[:-2]), "unvollständig")
    fails(lambda: sony_usb.current_values(bytes(8) + struct.pack("<HHBB", 0x5001, 0x4002, 0, 0) + good[8:]),
          "unbekannten Datentyp")


def test_aufnahme_in_teilen_und_ohne_ueberschreiben():
    folder = WORK / "usb1"
    folder.mkdir(parents=True)
    (folder / "foto-002.jpg").write_bytes(b"alt")
    camera = FakeUsb(images=[JPEG * 200])  # 12.800 Bytes kommen in mehreren Teilen
    files = camera.take_picture(folder / "foto-002")
    camera.close()
    assert [Path(file).name for file in files] == ["foto-002-2.jpg"], files
    assert Path(files[0]).read_bytes() == JPEG * 200
    assert (folder / "foto-002.jpg").read_bytes() == b"alt"
    assert not list(folder.glob("*.part")) and not list(folder.glob(".schreibtest*"))


def test_raw_und_jpg_teilen_den_namen():
    camera = FakeUsb(images=[JPEG, RAW])
    camera.format_name = "RAW + JPG"
    files = camera.take_picture(WORK / "usb2" / "foto-001")
    assert sorted(Path(file).name for file in files) == ["foto-001.arw", "foto-001.jpg"], files
    camera.images = [JPEG]  # Das RAW-Bild bleibt aus
    fails(lambda: camera.take_picture(WORK / "usb2" / "foto-002", timeout=1), "nur eines")
    camera.close()


def test_teiluebertragung_und_leeres_bild():
    folder = WORK / "usb3"
    camera = FakeUsb(images=[JPEG], cut=3)
    fails(lambda: camera.take_picture(folder / "a"), "brach nach 3 von 64")
    assert camera.finished and not list(folder.glob("a*")), "Kontext beendet, keine Datei"
    camera.close()
    camera = FakeUsb(images=[b""])
    fails(lambda: camera.take_picture(folder / "b"), "kein vollständiges Bild")
    camera.close()
    camera = FakeUsb(images=[b"kein Bild, aber Daten"])
    fails(lambda: camera.take_picture(folder / "c"), "kein vollständiges Bild")
    camera.close()
    assert not [file for file in folder.iterdir()], list(folder.iterdir())


def test_bild_verschwindet_oder_bleibt_haengen():
    camera = FakeUsb(images=[JPEG], vanish=True)
    fails(lambda: camera.take_picture(WORK / "usb4" / "a", timeout=1), "nicht übertragen")
    camera.close()
    camera = FakeUsb(always_pending=True)
    fails(lambda: camera.take_picture(WORK / "usb4" / "b", timeout=0), "")
    assert not any(params == (sony_usb.SHUTTER,) for _, params, _ in camera.written), "nicht ausgelöst"
    camera.close()


def test_schreibfehler_laesst_altes_bild_unberuehrt():
    folder = WORK / "usb5"
    folder.mkdir(parents=True)
    (folder / "foto.jpg").write_bytes(b"alt")
    original = Path.write_bytes

    def full_disk(self, data):
        if self.suffix == ".part":
            original(self, data[:2])
            raise OSError(28, "Platte voll")
        return original(self, data)
    Path.write_bytes = full_disk
    try:
        camera = FakeUsb(images=[JPEG])
        fails(lambda: camera.take_picture(folder / "foto"), "nicht gespeichert")
        camera.close()
    finally:
        Path.write_bytes = original
    assert sorted(file.name for file in folder.iterdir()) == ["foto.jpg"]
    assert (folder / "foto.jpg").read_bytes() == b"alt"


def test_schliessen_laesst_niemanden_haengen():
    camera = FakeUsb()
    started, release, outcome = threading.Event(), threading.Event(), []

    def slow():
        started.set()
        release.wait(5)
    first = threading.Thread(target=lambda: camera._ask(slow))
    first.start()
    started.wait(2)

    def late():
        try:
            camera._ask(lambda: 1)
            outcome.append("angenommen")
        except CameraError:
            outcome.append("Fehler")
    camera.close()
    second = threading.Thread(target=late)
    second.start()
    release.set()
    second.join(3)
    first.join(3)
    assert outcome == ["Fehler"] and not second.is_alive(), outcome

    camera = FakeUsb()
    begin = time.monotonic()
    fails(lambda: camera._ask(lambda: time.sleep(1.5), timeout=0.3), "antwortet nicht")
    assert time.monotonic() - begin < 1.0 and camera.closed


def test_iso_auto_endet_ohne_dauerschleife():
    camera = FakeUsb()
    camera._exposure = lambda: {"iso": sony_usb.ISO_AUTO, "blende": 280, "zeit": 0x00010019}
    begin = time.monotonic()
    assert camera.set_exposure("iso", 400.0)["iso"] == sony_usb.ISO_AUTO
    assert time.monotonic() - begin < 4 and len(camera.written) == 1, camera.written
    camera.close()


# ---- WLAN-Modul ----

def test_wlan_antwort_ohne_ergebnis():
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"id": 1}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        camera = sony.Camera(f"http://127.0.0.1:{server.server_port}/sony/camera")
        fails(lambda: camera.take_picture(timeout=0), "nicht bestätigt")
    finally:
        server.shutdown()


# ---- App ----

def test_anzeige_und_einstellungen():
    assert drehteller.exposure_text("zeit", (5 << 16) | 13) == "0.38 s"
    assert drehteller.exposure_text("zeit", (1 << 16) | 25) == "1/25"
    assert drehteller.exposure_text("zeit", (13 << 16) | 10) == "1.3 s"
    drehteller.SETTINGS = WORK / "einstellungen-kaputt.json"
    drehteller.list_ports.comports = lambda: []
    for content in ('{"ordner": 42}', '{"format": []}', '{"ordner": "", "format": "TIFF"}', "[1]", "{kaputt"):
        drehteller.SETTINGS.write_text(content, encoding="utf-8")
        root = tk.Tk()
        app = drehteller.Drehteller(root)
        assert app.folder == drehteller.PHOTOS and app.format.get() == "JPG", content
        root.destroy()
    drehteller.SETTINGS.write_text("{}", encoding="utf-8")
    root = tk.Tk()
    app = drehteller.Drehteller(root)
    app.folder = WORK / "ziel"
    app.save_settings()
    root.destroy()
    assert json.loads(drehteller.SETTINGS.read_text(encoding="utf-8"))["ordner"] == str(WORK / "ziel")
    assert not list(WORK.glob("*.neu"))


def test_rasterlauf_und_wiederholung_nach_abgelehntem_next():
    root, app, nano = app_with_nano(3)
    app.start()
    pump(root, lambda: app.message.get().startswith("Rasterlauf abgeschlossen"), text="Rasterlauf")
    assert app.camera.targets == ["foto-001", "foto-002", "foto-003"], app.camera.targets
    assert nano.sent.count("NEXT") == 3 and "3 Fotos" in app.message.get(), app.message.get()

    app.zero()
    pump(root, lambda: app.index == 0 and app.can_start(), text="Nullpunkt 2")
    app.camera.targets.clear()
    FakeNano.reject_next = 1  # Das NEXT nach dem ersten Foto wird abgelehnt
    app.start()
    pump(root, lambda: app.operation is None and len(app.camera.targets) == 1 and app.can_start(), text="Abbruch")
    assert "bereits eine Bewegung" in app.message.get(), app.message.get()
    app.start()               # darf Position 0 nicht noch einmal fotografieren
    pump(root, lambda: app.message.get().startswith("Rasterlauf abgeschlossen"), text="Fortsetzung")
    assert app.camera.targets == ["foto-001", "foto-002", "foto-003"], app.camera.targets
    assert "3 Fotos" in app.message.get()
    root.destroy()


def test_teillauf_zaehlt_nur_eigene_fotos():
    root, app, nano = app_with_nano(5)
    app.auto_shoot.set(False)
    app.mode.set("Nächste Position")
    for position in (1, 2, 3):
        app.start()
        pump(root, lambda: app.index == position and app.can_start(), text=f"Schritt {position}")
    app.mode.set("Rasterlauf")
    app.auto_shoot.set(True)
    app.start()
    pump(root, lambda: app.message.get().startswith("Rasterlauf abgeschlossen"), text="Teillauf")
    assert app.camera.targets == ["foto-004", "foto-005"], app.camera.targets
    assert "2 Fotos" in app.message.get(), app.message.get()
    root.destroy()


def test_aufnahme_und_fahrt_sperren_sich():
    root, app, nano = app_with_nano(3)
    app.auto_shoot.set(False)
    app.camera.hold.clear()   # Die Aufnahme dauert an
    app.manual_shot()
    assert app.camera_busy and not app.can_start()
    before = list(nano.sent)
    app.mode.set("Halbschritte")
    app.count.set("100")
    app.start()
    app.zero()
    assert not [c for c in nano.sent[len(before):] if c.startswith(("JOG", "GRID", "ZERO"))], nano.sent
    assert str(app.stop_button["state"]) == "normal"
    app.camera.hold.set()
    pump(root, lambda: not app.camera_busy, text="Aufnahme fertig")

    FakeNano.state = "MOVING"
    pump(root, lambda: app.state == "MOVING", text="Fahrt")
    shots = len(app.camera.targets)
    app.manual_shot()
    app.manual_focus()
    assert not app.camera_busy and len(app.camera.targets) == shots
    assert str(app.shot_button["state"]) == "disabled"
    root.destroy()


def test_fenster_wartet_auf_die_kamera():
    root, app, nano = app_with_nano(3)
    closed = []
    root.destroy_really, root.destroy = root.destroy, lambda: closed.append(True)
    app.camera.hold.clear()
    app.start()
    assert app.camera_busy
    app.close()
    for _ in range(30):
        root.update()
        time.sleep(0.01)
    assert not closed and "Warte auf die Kamera" in app.message.get()
    app.camera.hold.set()
    pump(root, lambda: closed, text="Schließen")
    assert "NEXT" not in nano.sent and nano.sent.count("STOP") == 1, nano.sent
    root.destroy_really()


def test_formatfehler_schliesst_usb_sitzung():
    root, app, nano = app_with_nano(3)
    app.camera = None

    class Broken:
        closed = False

        def set_format(self, name):
            raise CameraError("Format abgelehnt")

        def close(self):
            Broken.closed = True
    drehteller.UsbCamera.find, original = classmethod(lambda cls: Broken()), drehteller.UsbCamera.find
    drehteller.Camera.find, wlan = classmethod(lambda cls: fails(lambda: (_ for _ in ()).throw(CameraError("x"))) and
                                               (_ for _ in ()).throw(CameraError("kein WLAN"))), drehteller.Camera.find
    try:
        app.toggle_camera()
        pump(root, lambda: not app.camera_busy, text="Verbindungsversuch")
    finally:
        drehteller.UsbCamera.find, drehteller.Camera.find = original, wlan
    assert Broken.closed and app.camera is None and "Format abgelehnt" in app.message.get(), app.message.get()
    root.destroy()


def test_sprache_und_farbschema_umschalten():
    root, app, nano = app_with_nano(3)
    assert app.auto_shoot.get() and app.mode.get() == "Rasterlauf"
    app.set_options("en", "dunkel")
    assert app.mode.get() == "Grid run" and app.direction.get() == "Clockwise", app.mode.get()
    assert app.connection.get() == "COMX · Ready" and str(app.connect_button["text"]) == "Disconnect"
    assert str(app.dial["background"]) == drehteller.THEMES["dunkel"]["paper"]
    saved = json.loads(drehteller.SETTINGS.read_text(encoding="utf-8"))
    assert (saved["sprache"], saved["design"]) == ("en", "dunkel"), saved
    app.show_options()
    app.show_help()
    root.update()
    app.auto_shoot.set(True)
    app.start()               # Der Rasterlauf funktioniert auch mit englischer Anzeige.
    pump(root, lambda: app.message.get().startswith("Grid run finished"), text="Grid run")
    assert app.camera.targets == ["foto-001", "foto-002", "foto-003"] and "3 photos" in app.message.get()
    english = drehteller.tr_error("Die Übertragung von der Kamera brach nach 3 von 64 Bytes ab.")
    assert english == "The transfer from the camera stopped after 3 of 64 bytes.", english
    root.destroy()
    root = tk.Tk()            # Der nächste Start übernimmt die gespeicherte Wahl.
    app = drehteller.Drehteller(root)
    assert drehteller.texte.language == "en" and app.theme == "dunkel" and app.mode.get() == "Grid run"
    app.set_options("de", "hell")
    assert app.mode.get() == "Rasterlauf" and drehteller.tr_error("x") == "x"
    root.destroy()
    drehteller.SETTINGS.unlink()


# ---- Masken ----

def scene(folder, name, width=None, angle=0):
    """Malt Hintergrund, Teller und (mit width) ein Objekt, das je nach Drehung anders breit ist."""
    image = Image.new("RGB", (1400, 800), (225, 226, 232))
    pen = ImageDraw.Draw(image)
    pen.rectangle((0, 560, 1400, 800), fill=(150, 120, 70))             # Tischplatte
    pen.ellipse((400, 480, 1000, 700), fill=(240, 240, 235))            # Drehteller
    pen.line((0, 300, 1400, 280), fill=(205, 206, 212), width=3)        # Falte im Hintergrund
    truth = Image.new("L", image.size, 0)
    if width:
        for canvas, fill in ((pen, (70, 90, 200)), (ImageDraw.Draw(truth), 255)):
            canvas.ellipse((700 - width, 300, 700 + width, 600), fill=fill)
            canvas.ellipse((700 + angle - 30, 230, 700 + angle + 30, 330), fill=fill)
        pen.ellipse((700 - width, 585, 700 + width + 40, 615), fill=(205, 205, 200))  # Schatten auf dem Teller
        pen.ellipse((700 - width, 300, 700 + width, 598), fill=(70, 90, 200))
    folder.mkdir(parents=True, exist_ok=True)
    image.save(folder / name, quality=92)
    return truth


def overlap(mask_file, truth):
    with Image.open(mask_file) as image:
        assert image.size == truth.size and image.mode == "L", (image.size, image.mode)
        pairs = list(zip(image.tobytes(), truth.tobytes()))
        both = sum(1 for a, b in pairs if a > 127 and b > 127)
        either = sum(1 for a, b in pairs if a > 127 or b > 127)
    return both / either


def test_masken_aus_der_serie():
    folder = WORK / "masken1"
    truths = [scene(folder, f"foto-{number + 1:03d}.jpg", 60 + 12 * (number % 5), 25 * (number % 4) - 40)
              for number in range(8)]
    steps = []
    written = masken.create_masks(folder, lambda done, total: steps.append((done, total)))
    assert [file.name for file in written] == [f"foto-{n:03d}.jpg.mask.png" for n in range(1, 9)], written
    assert steps[-1] == (8, 8) and len(steps) == 8
    scores = [overlap(file, truth) for file, truth in zip(written, truths)]
    assert min(scores) > 0.93, scores   # Teller, Tischplatte und Schatten gehören nicht zur Maske.


def test_masken_mit_leerbild_und_fehler():
    folder = WORK / "masken2"
    truths = [scene(folder, f"foto-{number + 1:03d}.jpg", 80) for number in range(4)]  # sieht immer gleich aus
    try:
        masken.create_masks(folder)
        raise AssertionError("MaskError erwartet")
    except masken.MaskError as error:
        assert "leerbild.jpg" in str(error), error
    scene(folder, "leerbild.jpg")
    written = masken.create_masks(folder)
    assert len(written) == 4 and min(overlap(file, truth) for file, truth in zip(written, truths)) > 0.93
    for empty in (WORK / "masken3",):
        empty.mkdir()
        try:
            masken.create_masks(empty)
            raise AssertionError("MaskError erwartet")
        except masken.MaskError as error:
            assert "keine JPG" in str(error), error


def test_app_erstellt_masken_im_hintergrund():
    folder = WORK / "masken4"
    for number in range(6):
        scene(folder, f"foto-{number + 1:03d}.jpg", 60 + 15 * (number % 4), 30 * (number % 3) - 30)
    root, app, nano = app_with_nano(3)
    assert app.auto_masks.get()
    app.make_masks(folder)
    assert app.mask_busy and str(app.mask_button["state"]) == "disabled"
    pump(root, lambda: not app.mask_busy, seconds=60, text="Masken")
    assert app.message.get().startswith("6 Masken erstellt"), app.message.get()
    assert len(list(folder.glob("*.mask.png"))) == 6 and str(app.mask_button["state"]) == "normal"
    app.make_masks(WORK / "gibt-es-nicht")
    pump(root, lambda: not app.mask_busy, text="Maskenfehler")
    assert "Masken konnten nicht erstellt werden" in app.message.get(), app.message.get()
    app.auto_masks.set(False)
    assert json.loads(drehteller.SETTINGS.read_text(encoding="utf-8"))["masken"] == "nein"
    root.destroy()
    drehteller.SETTINGS.unlink()


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    WORK.mkdir(parents=True)
    tests = [(name, work) for name, work in globals().items() if name.startswith("test_")]
    failed = 0
    try:
        for name, work in tests:
            try:
                work()
                print(f"bestanden  {name}")
            except Exception:
                failed += 1
                print(f"FEHLER     {name}")
                traceback.print_exc()
    finally:
        shutil.rmtree(WORK, ignore_errors=True)
        if not any(WORK.parent.iterdir()):
            WORK.parent.rmdir()
    print(f"{len(tests) - failed} von {len(tests)} Tests bestanden")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
