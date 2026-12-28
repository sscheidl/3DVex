"""Sony-Kamera per USB im Modus „PC-Fernbedienung“ auslösen und das Bild abholen.

Die Kamera bleibt am normalen Windows-Kameratreiber (WPD/MTP). Sonys herstellerspezifische
PTP-Befehle laufen über die Windows Portable Devices API (Paket comtypes). Erprobt mit
einer DSC-RX100M4. Alle COM-Objekte gehören einem eigenen Thread, die öffentlichen
Methoden blockieren und dürfen aus beliebigen Threads aufgerufen werden.
"""
import ctypes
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


def comparable(name, raw):
    """Macht einen Rohwert vergleichbar. Größer heißt immer: Schritt +1 führt dorthin."""
    if name == "zeit":  # Zähler und Nenner in je 16 Bit, kürzere Zeit ist ein Schritt nach oben.
        numerator, denominator = raw >> 16, raw & 0xFFFF
        return denominator / numerator if numerator else 0.0
    return float(raw)
# Dateiformat -> Werte der Kamera in der Reihenfolge der Versuche (Extra fein, sonst Fein).
FORMATS = {"JPG": (0x04, 0x03), "RAW": (0x10,), "RAW + JPG": (0x13,)}
BUFFERED_IMAGE = 0xFFFFC001
PTP_OK = 0x2001
SIZES = {1: "b", 2: "B", 3: "h", 4: "H", 5: "i", 6: "I", 7: "q", 8: "Q"}
# WPD-Befehle der Kategorie „MTP-Herstellererweiterung“.
NO_DATA, DATA_TO_READ, DATA_TO_WRITE, READ_DATA, WRITE_DATA, END_TRANSFER = 12, 13, 14, 15, 16, 17


def current_values(data):
    """Wertet die Antwort auf ALL_PROPERTIES aus: Eigenschaftscode -> aktueller Wert."""
    values, offset = {}, 8

    def read(kind):
        nonlocal offset
        if kind == 0xFFFF:
            offset += 1 + 2 * data[offset]
            return None
        number = struct.unpack_from("<" + SIZES[kind], data, offset)[0]
        offset += struct.calcsize(SIZES[kind])
        return number

    try:
        while offset + 6 <= len(data):
            code, kind = struct.unpack_from("<HH", data, offset)
            offset += 6
            if kind not in SIZES and kind != 0xFFFF:
                break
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
    except (struct.error, IndexError):
        pass
    return values


class UsbCamera:
    def __init__(self):
        self.name = "Sony-Kamera (USB)"
        self.jobs = queue.Queue()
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
        """Löst aus und speichert die Bilder als <target>.<Endung>. Liefert die Dateien."""
        return self._ask(lambda: self._take_picture(Path(target), timeout))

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
        return self._ask(lambda: self._set_exposure(name, target))

    def close(self):
        self.jobs.put(None)

    # Ab hier läuft alles im eigenen Thread.

    def _ask(self, work):
        if not self.thread.is_alive():
            raise CameraError("Die USB-Verbindung zur Kamera ist beendet.")
        answer = queue.Queue()
        self.jobs.put((work, answer))
        result, error = answer.get()
        if error is not None:
            raise error
        return result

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
            ("to_read", 1008), ("to_write", 1010), ("data", 1012))})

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

    def _read(self, opcode, *params):
        answer = self._start(DATA_TO_READ, opcode, params)
        context = answer.GetStringValue(self.keys["context"])
        size = answer.GetUnsignedLargeIntegerValue(self.keys["total"])
        data = b""
        if size:
            buffer = (c_ubyte * size)()

            def fill(request):
                request.SetStringValue(self.keys["context"], context)
                request.SetUnsignedIntegerValue(self.keys["to_read"], size)
                request.SetBufferValue(self.keys["data"], buffer, size)
            pointer, count = self._send(READ_DATA, fill).GetBufferValue(self.keys["data"])
            data = ctypes.string_at(pointer, count)
            ctypes.windll.ole32.CoTaskMemFree(pointer)
        self._finish(context, opcode)
        return data

    def _write(self, opcode, data, *params):
        context = self._start(DATA_TO_WRITE, opcode, params, len(data)).GetStringValue(self.keys["context"])
        buffer = (c_ubyte * len(data)).from_buffer_copy(data)

        def fill(request):
            request.SetStringValue(self.keys["context"], context)
            request.SetUnsignedIntegerValue(self.keys["to_write"], len(data))
            request.SetBufferValue(self.keys["data"], buffer, len(data))
        self._send(WRITE_DATA, fill)
        self._finish(context, opcode)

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
        time.sleep(0.8)  # Die Kamera braucht einen Moment, bis die Einstellung gilt.

    def _exposure(self):
        values = current_values(self._read(ALL_PROPERTIES))
        return {name: values.get(code) for name, code in EXPOSURE.items()}

    def _set_exposure(self, name, target):
        code = EXPOSURE[name]
        raw = self._exposure()[name]
        for _ in range(80):
            if raw is None or (name == "iso" and raw == ISO_AUTO):
                break
            distance = target - comparable(name, raw)
            if abs(distance) <= 1e-6 * max(1.0, abs(target)):
                break
            self._write(CONTROL, b"\x01" if distance > 0 else b"\xff", code)
            deadline = time.monotonic() + 2.0
            changed = raw
            while changed == raw and time.monotonic() < deadline:
                time.sleep(0.1)
                changed = self._exposure()[name]
            if changed == raw or changed is None:
                break  # Grenze erreicht oder die Kamera lässt den Wert in diesem Modus nicht zu.
            passed = (target - comparable(name, changed)) * distance < 0
            raw = changed
            if passed:
                break
        return self._exposure()

    def _pending(self):
        return (current_values(self._read(ALL_PROPERTIES)).get(PENDING) or 0) & 0x8000

    def _fetch(self, target, taken):
        info = self._read(GET_OBJECT_INFO, BUFFERED_IMAGE)
        name = info[53:53 + 2 * info[52]].decode("utf-16-le", "replace").rstrip("\0") if len(info) > 53 else ""
        suffix = Path(name).suffix.lower() or ".jpg"
        image = self._read(GET_OBJECT, BUFFERED_IMAGE)
        file = target.with_name(target.name + suffix)  # JPEG und RAW einer Aufnahme teilen sich den Namen.
        if str(file) in taken:
            file = target.with_name(f"{target.name}-{len(taken) + 1}{suffix}")
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(image)
        except OSError as error:
            raise CameraError(f"Bild konnte nicht gespeichert werden: {error}") from error
        return str(file)

    def _take_picture(self, target, timeout):
        leftovers = []
        while self._pending():  # Reste früherer Aufnahmen abholen, sonst blockiert die Kamera.
            leftovers.append(self._fetch(target.with_name(target.name + "-vorher"), leftovers))
        files = []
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
        while self._pending():
            files.append(self._fetch(target, files))
        return files
