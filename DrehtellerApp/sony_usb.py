"""Sony-Kamera per USB im Modus „PC-Fernbedienung“ auslösen und das Bild abholen.

Die Kamera bleibt am normalen Windows-Kameratreiber (WPD/MTP). Sonys herstellerspezifische
PTP-Befehle laufen über die Windows Portable Devices API (Paket comtypes). Erprobt mit
einer DSC-RX100M4. Alle COM-Objekte gehören einem eigenen Thread, die öffentlichen
Methoden blockieren und dürfen aus beliebigen Threads aufgerufen werden.
"""
import ctypes
import glob
import os
import queue
import struct
import sys
import threading
import time
from ctypes import byref, c_ubyte
from pathlib import Path

from sony import CameraError

SONY_USB = "vid_054c"
SDIO_CONNECT, EXT_DEVICE_INFO, CONTROL, ALL_PROPERTIES = 0x9201, 0x9202, 0x9207, 0x9209
GET_OBJECT_INFO, GET_OBJECT = 0x1008, 0x1009
HALF_PRESS, SHUTTER, PENDING = 0xD2C1, 0xD2C2, 0xD215
SETTING, QUALITY = 0x9205, 0x5004
# Belichtungswerte. Die Kamera verstellt sie nur in Einzelschritten (+1 oder -1).
EXPOSURE = {"iso": 0xD21E, "blende": 0x5007, "zeit": 0xD20D}
ISO_AUTO = 0xFFFFFF
# Dateiformat -> Werte der Kamera in der Reihenfolge der Versuche (Extra fein, sonst Fein).
FORMATS = {"JPG": (0x04, 0x03), "RAW": (0x10,), "RAW + JPG": (0x13,)}
BUFFERED_IMAGE = 0xFFFFC001
PTP_OK = 0x2001
SIZES = {1: "b", 2: "B", 3: "h", 4: "H", 5: "i", 6: "I", 7: "q", 8: "Q"}
# Erkennung des Bildtyps am Dateianfang: JPEG und Sony-RAW (TIFF, Intel-Bytefolge).
IMAGE_TYPES = ((b"\xff\xd8\xff", ".jpg"), (b"II*\x00", ".arw"))
MAX_OBJECTS = 4  # Mehr Bilder liefert eine Aufnahme nie, die Grenze beendet jede Abholschleife.
# WPD-Befehle der Kategorie „MTP-Herstellererweiterung“.
NO_DATA, DATA_TO_READ, DATA_TO_WRITE, READ_DATA, WRITE_DATA, END_TRANSFER = 12, 13, 14, 15, 16, 17


def comparable(name, raw):
    """Macht einen Rohwert vergleichbar. Größer heißt immer: Schritt +1 führt dorthin."""
    if name == "zeit":  # Zähler und Nenner in je 16 Bit, kürzere Zeit ist ein Schritt nach oben.
        numerator, denominator = raw >> 16, raw & 0xFFFF
        return denominator / numerator if numerator else 0.0
    return float(raw)


def current_values(data):
    """Wertet die Antwort auf ALL_PROPERTIES aus: Eigenschaftscode -> aktueller Wert.

    Eine abgeschnittene oder unverständliche Antwort ist ein CameraError, damit ein
    fehlender Eintrag nie wie „kein Bild vorhanden“ aussieht.
    """
    values, offset = {}, 8

    def read(kind):
        nonlocal offset
        if kind == 0xFFFF:
            offset += 1 + 2 * data[offset]
            if offset > len(data):
                raise IndexError(offset)
            return None
        number = struct.unpack_from("<" + SIZES[kind], data, offset)[0]
        offset += struct.calcsize(SIZES[kind])
        return number

    try:
        while offset + 6 <= len(data):
            code, kind = struct.unpack_from("<HH", data, offset)
            offset += 6
            if kind not in SIZES and kind != 0xFFFF:
                raise CameraError(f"Die Kamera meldet einen unbekannten Datentyp ({kind:04X}).")
            read(kind)
            values[code] = read(kind)
            form = data[offset]
            offset += 1
            if form == 1:
                for _ in range(3):
                    read(kind)
            elif form == 2:
                count = struct.unpack_from("<H", data, offset)[0]
                offset += 2
                for _ in range(count):
                    read(kind)
    except (struct.error, IndexError) as error:
        raise CameraError("Die Kamera hat ihre Einstellungen unvollständig gemeldet.") from error
    return values


def free_stem(target):
    """Liefert einen Dateistamm neben target, zu dem es noch keine Datei gibt."""
    candidate, number = target, 1
    while any(candidate.parent.glob(glob.escape(candidate.name) + ".*")):
        number += 1
        candidate = target.with_name(f"{target.name}-{number}")
    return candidate


def check_folder(folder):
    """Legt den Zielordner an und prüft vor dem Auslösen, ob er beschreibbar ist."""
    probe = folder / f".schreibtest-{os.getpid()}"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe.write_bytes(b"")
        probe.unlink()
    except OSError as error:
        raise CameraError(f"Der Zielordner {folder} ist nicht beschreibbar: {error}") from error


def save_image(file, image):
    """Schreibt erst in eine Hilfsdatei und benennt dann um. Vorhandene Dateien bleiben unberührt."""
    part = file.with_name(file.name + ".part")
    try:
        part.write_bytes(image)
        number = 1
        while True:
            try:
                os.rename(part, file)  # Scheitert unter Windows, wenn es die Datei schon gibt.
                return str(file)
            except FileExistsError:
                number += 1
                file = file.with_name(f"{file.stem.rsplit('~', 1)[0]}~{number}{file.suffix}")
    except OSError as error:
        try:
            part.unlink(missing_ok=True)
        except OSError:
            pass
        raise CameraError(f"Das Bild konnte nicht gespeichert werden: {error}") from error


class UsbCamera:
    def __init__(self):
        self.name = "Sony-Kamera (USB)"
        self.format_name = None
        self.jobs = queue.Queue()
        self.lock = threading.Lock()
        self.closed = False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    @classmethod
    def find(cls):
        """Liefert eine angemeldete Kamera, None ohne Sony-Gerät am USB, sonst CameraError."""
        camera = cls()
        try:
            found = camera._ask(camera._open)
        except BaseException:
            camera.close()
            raise
        if not found:
            camera.close()
            return None
        return camera

    def take_picture(self, target, timeout=30.0):
        """Löst aus und speichert die Bilder als <target>.<Endung>. Liefert die Dateien.

        Vorhandene Dateien werden nie ersetzt, der Name bekommt dann eine Nummer.
        """
        return self._ask(lambda: self._take_picture(Path(target), timeout), timeout + 90)

    def focus(self, hold=1.5):
        """Hält den Auslöser kurz halb gedrückt, damit die Kamera scharfstellt."""
        return self._ask(lambda: self._focus(hold))

    def set_format(self, name):
        """Stellt das Dateiformat der Kamera ein: einer der Schlüssel von FORMATS."""
        return self._ask(lambda: self._set_format(name))

    def exposure(self):
        """Liefert die Rohwerte von ISO, Blende und Zeit, None für nicht gemeldete Werte."""
        return self._ask(self._exposure)

    def set_exposure(self, name, target):
        """Verstellt schrittweise, bis comparable(name, Wert) das Ziel erreicht. Liefert exposure()."""
        return self._ask(lambda: self._set_exposure(name, target), 220)

    def close(self):
        """Beendet den Thread nach dem laufenden Auftrag. Weitere Aufrufe scheitern sofort."""
        with self.lock:
            if not self.closed:
                self.closed = True
                self.jobs.put(None)

    def _ask(self, work, timeout=60.0):
        answer = queue.Queue()
        with self.lock:  # Gemeinsam mit close(): Hinter dem Ende-Signal landet kein Auftrag mehr.
            if self.closed or not self.thread.is_alive():
                raise CameraError("Die USB-Verbindung zur Kamera ist beendet.")
            self.jobs.put((work, answer))
        try:
            result, error = answer.get(timeout=timeout)
        except queue.Empty:
            self.close()  # Ein hängender Treiberaufruf lässt sich nicht abbrechen, die Sitzung ist verloren.
            raise CameraError("Die Kamera antwortet nicht. Kamera aus- und einschalten, dann neu verbinden.") from None
        if error is not None:
            raise error
        return result

    # Ab hier läuft alles im eigenen Thread.

    def _run(self):
        sys.coinit_flags = 0  # Mehrfädiges COM, bevor comtypes es beim Import einrichtet.
        import comtypes
        comtypes.CoInitializeEx(0)
        try:
            while True:
                job = self.jobs.get()
                if job is None:
                    break
                work, answer = job
                try:
                    answer.put((work(), None))
                except CameraError as error:
                    answer.put((None, error))
                except Exception as error:  # COM- und Gerätefehler als verständliche Meldung.
                    answer.put((None, CameraError(f"USB-Fehler der Kamera: {error}")))
        finally:
            with self.lock:
                self.closed = True
            while True:  # Wer noch wartet, bekommt eine Antwort statt eines Hängers.
                try:
                    job = self.jobs.get_nowait()
                except queue.Empty:
                    break
                if job is not None:
                    job[1].put((None, CameraError("Die USB-Verbindung zur Kamera ist beendet.")))
            self.device = self.api = self.types = None
            comtypes.CoUninitialize()

    def _open(self):
        import comtypes
        import comtypes.client as client
        client.GetModule("portabledeviceapi.dll")
        client.GetModule("portabledevicetypes.dll")
        from comtypes.gen import PortableDeviceApiLib as api
        from comtypes.gen import PortableDeviceTypesLib as types
        self.api, self.types, self.create = api, types, client.CreateObject
        guid = comtypes.GUID
        common, mtp = guid("{F0422A9C-5DC8-4440-B5BD-5DF28835658A}"), guid("{4D545058-1A2E-4106-A357-771E0819FC56}")
        self.mtp = mtp
        self.keys = {name: self._key(common, number)
                     for name, number in (("category", 1001), ("command", 1002), ("hresult", 1003))}
        self.keys.update({name: self._key(mtp, number) for name, number in (
            ("opcode", 1001), ("params", 1002), ("response", 1003), ("context", 1006), ("total", 1007),
            ("to_read", 1008), ("to_write", 1010), ("written", 1011), ("data", 1012))})

        manager = client.CreateObject(api.PortableDeviceManager, interface=api.IPortableDeviceManager)
        count = ctypes.c_ulong(0)
        devices, friendly = manager._IPortableDeviceManager__com_GetDevices, manager._IPortableDeviceManager__com_GetDeviceFriendlyName
        devices(None, byref(count))  # Rohaufrufe, weil comtypes die Feldparameter nicht abbildet.
        if not count.value:
            return False
        paths = (ctypes.c_wchar_p * count.value)()
        devices(paths, byref(count))
        path = next((p for p in paths[:count.value] if p and SONY_USB in p.lower()), None)
        if path is None:
            return False
        length = ctypes.c_ulong(0)
        try:
            friendly(path, None, byref(length))
            text = ctypes.create_unicode_buffer(length.value)
            friendly(path, ctypes.cast(text, ctypes.POINTER(ctypes.c_ushort)), byref(length))
            self.name = f"{text.value} (USB)"
        except Exception:
            pass

        self.device = client.CreateObject(api.PortableDeviceFTM, interface=api.IPortableDevice)
        info = self._values()
        info.SetStringValue(self._key(guid("{204D9F0C-2292-4080-9F42-40664E70F859}"), 2), "Drehteller")
        self.device.Open(path, info)
        try:
            for step in (1, 2):
                self._read(SDIO_CONNECT, step, 0, 0)
            self._read(EXT_DEVICE_INFO, 0xC8)
            self._read(SDIO_CONNECT, 3, 0, 0)
            properties = current_values(self._read(ALL_PROPERTIES))
        except CameraError as error:
            raise CameraError("Die Kamera nimmt die USB-Fernsteuerung nicht an. An der Kamera unter "
                              f"USB-Verbindung „PC-Fernbedienung“ wählen. ({error})") from error
        if SHUTTER not in properties:
            raise CameraError("Die Kamera bietet per USB keine Auslösung an. Bitte „PC-Fernbedienung“ wählen.")
        return True

    def _key(self, fmtid, pid):
        key = self.api._tagpropertykey()
        key.fmtid, key.pid = fmtid, pid
        return ctypes.pointer(key)

    def _values(self):
        return self.create(self.types.PortableDeviceValues, interface=self.api.IPortableDeviceValues)

    def _send(self, command, fill):
        request = self._values()
        request.SetGuidValue(self.keys["category"], self.mtp)
        request.SetUnsignedIntegerValue(self.keys["command"], command)
        fill(request)
        answer = self.device.SendCommand(0, request)
        code = answer.GetErrorValue(self.keys["hresult"])
        if code < 0:
            raise CameraError(f"Windows meldet Fehler 0x{code & 0xFFFFFFFF:08X}. Ist die Kamera noch angeschlossen?")
        return answer

    def _start(self, command, opcode, params, size=None):
        def fill(request):
            collection = self.create(self.types.PortableDevicePropVariantCollection,
                                     interface=self.api.IPortableDevicePropVariantCollection)
            for number in params:
                variant = self.api.tag_inner_PROPVARIANT()
                raw = (c_ubyte * ctypes.sizeof(variant)).from_buffer(variant)
                struct.pack_into("<HHHHI", raw, 0, 19, 0, 0, 0, number)  # VT_UI4
                collection.Add(byref(variant))
            request.SetUnsignedIntegerValue(self.keys["opcode"], opcode)
            request.SetIPortableDevicePropVariantCollectionValue(self.keys["params"], collection)
            if size is not None:
                request.SetUnsignedLargeIntegerValue(self.keys["total"], size)
        return self._send(command, fill)

    def _finish(self, context, opcode):
        answer = self._send(END_TRANSFER, lambda request: request.SetStringValue(self.keys["context"], context))
        code = answer.GetUnsignedIntegerValue(self.keys["response"])
        if code != PTP_OK:
            raise CameraError(f"Kamera lehnt Befehl {opcode:04X} ab (Antwort {code:04X}).")

    def _transfer(self, context, opcode, work):
        """Führt die Datenphase aus und schließt den Übertragungskontext auch im Fehlerfall."""
        try:
            result = work()
        except BaseException:
            try:
                self._finish(context, opcode)
            except Exception:
                pass  # Der ursprüngliche Fehler ist der wichtige.
            raise
        self._finish(context, opcode)
        return result

    def _read_chunk(self, context, wanted):
        buffer = (c_ubyte * wanted)()

        def fill(request):
            request.SetStringValue(self.keys["context"], context)
            request.SetUnsignedIntegerValue(self.keys["to_read"], wanted)
            request.SetBufferValue(self.keys["data"], buffer, wanted)
        pointer, count = self._send(READ_DATA, fill).GetBufferValue(self.keys["data"])
        try:
            return ctypes.string_at(pointer, count)
        finally:
            ctypes.windll.ole32.CoTaskMemFree(pointer)

    def _write_chunk(self, context, data):
        buffer = (c_ubyte * len(data)).from_buffer_copy(data)

        def fill(request):
            request.SetStringValue(self.keys["context"], context)
            request.SetUnsignedIntegerValue(self.keys["to_write"], len(data))
            request.SetBufferValue(self.keys["data"], buffer, len(data))
        answer = self._send(WRITE_DATA, fill)
        try:
            return answer.GetUnsignedIntegerValue(self.keys["written"])
        except Exception:
            return len(data)  # Der Treiber meldet die Zahl nicht, sein Erfolg genügt dann.

    def _read(self, opcode, *params):
        answer = self._start(DATA_TO_READ, opcode, params)
        context = answer.GetStringValue(self.keys["context"])
        size = answer.GetUnsignedLargeIntegerValue(self.keys["total"])

        def work():
            parts, received = [], 0
            while received < size:  # Der Treiber darf weniger liefern als verlangt.
                chunk = self._read_chunk(context, size - received)[:size - received]
                if not chunk:
                    raise CameraError(f"Die Übertragung von der Kamera brach nach {received} von {size} Bytes ab.")
                parts.append(chunk)
                received += len(chunk)
            return b"".join(parts)
        return self._transfer(context, opcode, work)

    def _write(self, opcode, data, *params):
        context = self._start(DATA_TO_WRITE, opcode, params, len(data)).GetStringValue(self.keys["context"])

        def work():
            written = self._write_chunk(context, data)
            if written != len(data):
                raise CameraError(f"Die Kamera hat nur {written} von {len(data)} Bytes angenommen.")
        self._transfer(context, opcode, work)

    def _properties(self):
        return current_values(self._read(ALL_PROPERTIES))

    def _press(self, control, down):
        self._write(CONTROL, struct.pack("<H", 2 if down else 1), control)

    def _focus(self, hold):
        self._press(HALF_PRESS, True)
        try:
            time.sleep(hold)
        finally:
            self._press(HALF_PRESS, False)

    def _set_format(self, name):
        for number, value in enumerate(FORMATS[name]):
            try:
                self._write(SETTING, struct.pack("<B", value), QUALITY)
                break
            except CameraError:
                if number == len(FORMATS[name]) - 1:
                    raise
        self.format_name = name
        time.sleep(0.8)  # Die Kamera braucht einen Moment, bis die Einstellung gilt.

    def _exposure(self):
        values = self._properties()
        return {name: values.get(code) for name, code in EXPOSURE.items()}

    def _set_exposure(self, name, target):
        code = EXPOSURE[name]
        raw = self._exposure()[name]
        for _ in range(80):
            if raw is None:
                break
            # Versuch: Aus ISO AUTO einen Schritt nach oben. Ändert sich nichts, endet die Schleife unten.
            distance = target - (0.0 if name == "iso" and raw == ISO_AUTO else comparable(name, raw))
            if abs(distance) <= 1e-6 * max(1.0, abs(target)):
                break
            self._write(CONTROL, b"\x01" if distance > 0 else b"\xff", code)
            deadline = time.monotonic() + 2.0
            changed = raw
            while changed == raw and time.monotonic() < deadline:
                time.sleep(0.1)
                changed = self._exposure()[name]
            if changed == raw or changed is None or (name == "iso" and changed == ISO_AUTO):
                break  # Grenze erreicht oder die Kamera lässt den Wert in diesem Modus nicht zu.
            passed = (target - comparable(name, changed)) * distance < 0
            raw = changed
            if passed:
                break
        return self._exposure()

    def _pending(self):
        values = self._properties()
        if PENDING not in values:
            raise CameraError("Die Kamera meldet nicht, ob ein Bild bereitliegt.")
        return bool(values[PENDING] & 0x8000)

    def _fetch(self, target, taken):
        info = self._read(GET_OBJECT_INFO, BUFFERED_IMAGE)
        if len(info) < 12:
            raise CameraError("Die Kamera liefert keine gültige Bildbeschreibung.")
        size = struct.unpack_from("<I", info, 8)[0]
        image = self._read(GET_OBJECT, BUFFERED_IMAGE)
        suffix = next((ending for start, ending in IMAGE_TYPES if image.startswith(start)), None)
        if suffix is None or len(image) < size:  # Die Objektinfo nennt die Größe, 0 heißt unbekannt.
            raise CameraError(f"Die Kamera hat kein vollständiges Bild übertragen ({len(image)} von {size} Bytes).")
        file = target.with_name(target.name + suffix)  # JPEG und RAW einer Aufnahme teilen sich den Namen.
        return save_image(file, image)

    def _take_picture(self, target, timeout):
        check_folder(target.parent)
        leftovers = []
        while self._pending():  # Reste früherer Aufnahmen abholen, sonst blockiert die Kamera.
            if len(leftovers) >= MAX_OBJECTS:
                raise CameraError("Die Kamera meldet dauerhaft wartende Bilder. Kamera aus- und einschalten.")
            leftovers.append(self._fetch(free_stem(target.with_name(target.name + "-vorher")), leftovers))
        target = free_stem(target)
        self._press(HALF_PRESS, True)
        try:
            time.sleep(0.5)
            self._press(SHUTTER, True)
            time.sleep(0.3)
            self._press(SHUTTER, False)
        finally:
            self._press(HALF_PRESS, False)
        deadline = time.monotonic() + timeout
        while not self._pending():
            if time.monotonic() >= deadline:
                raise CameraError("Die Kamera hat kein Bild geliefert. Konnte sie scharfstellen?")
            time.sleep(0.2)
        expected = 2 if self.format_name == "RAW + JPG" else 1
        files, patience = [], time.monotonic() + 8.0
        while len(files) < MAX_OBJECTS:
            if self._pending():
                files.append(self._fetch(target, files))
                patience = time.monotonic() + 8.0
            elif len(files) >= expected or time.monotonic() >= patience:
                break
            else:
                time.sleep(0.2)  # Das zweite Bild von RAW + JPG folgt mit kurzem Abstand.
        if not files:
            raise CameraError("Die Kamera hat das angekündigte Bild nicht übertragen.")
        if len(files) < expected:
            raise CameraError("Die Kamera hat nur eines der beiden Bilder (RAW und JPG) geliefert. "
                              f"Gespeichert: {files[0]}")
        return files
