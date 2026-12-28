"""Sony Camera Remote API (JSON über HTTP im WLAN der Kamera), nur Standardbibliothek.

Grundlage: Sony Camera Remote API beta, API-Referenz v2.40. Alle Aufrufe blockieren
und gehören deshalb in einen eigenen Thread.
"""
import json
import re
import socket
import time
import urllib.error
import urllib.request

SSDP_ADDRESS = ("239.255.255.250", 1900)
SSDP_REQUEST = ("M-SEARCH * HTTP/1.1\r\n"
                "HOST: 239.255.255.250:1900\r\n"
                'MAN: "ssdp:discover"\r\n'
                "MX: 1\r\n"
                "ST: urn:schemas-sony-com:service:ScalarWebAPI:1\r\n\r\n").encode("ascii")
# Übliche Adressen, falls die Kamera auf die Suche nicht antwortet.
FALLBACK_ENDPOINTS = ("http://192.168.122.1:8080/sony/camera", "http://10.0.0.1:10000/sony/camera")
SERVICE = re.compile(r"<av:X_ScalarWebAPI_ServiceType>\s*camera\s*</av:X_ScalarWebAPI_ServiceType>\s*"
                     r"<av:X_ScalarWebAPI_ActionList_URL>\s*([^<\s]+)\s*</av:X_ScalarWebAPI_ActionList_URL>")
NAME = re.compile(r"<friendlyName>\s*([^<]+?)\s*</friendlyName>")
NOT_READY = 40401
STILL_CAPTURING = 40403
# Ohne Proxy: Die Kamera ist nur direkt in ihrem eigenen WLAN erreichbar.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class CameraError(Exception):
    def __init__(self, message, code=None):
        super().__init__(message)
        self.code = code


def local_addresses():
    try:
        found = {info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}
    except OSError:
        found = set()
    return sorted(address for address in found if not address.startswith("127.")) or [""]


def search(timeout=3.0):
    """Sucht per SSDP auf allen Netzwerkkarten und liefert die Adressen der Gerätebeschreibungen."""
    sockets = []
    for address in local_addresses():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            sock.bind((address, 0))
            sock.settimeout(0.2)
            for _ in range(2):
                sock.sendto(SSDP_REQUEST, SSDP_ADDRESS)
            sockets.append(sock)
        except OSError:
            sock.close()
    locations = []
    deadline = time.monotonic() + timeout
    try:
        while sockets and not locations and time.monotonic() < deadline:
            for sock in sockets:
                try:
                    answer = sock.recv(2048).decode("ascii", errors="replace")
                except OSError:
                    continue
                match = re.search(r"^LOCATION:\s*(\S+)", answer, re.IGNORECASE | re.MULTILINE)
                if match and match[1] not in locations:
                    locations.append(match[1])
    finally:
        for sock in sockets:
            sock.close()
    return locations


class Camera:
    def __init__(self, endpoint, name="Sony-Kamera"):
        self.endpoint = endpoint
        self.name = name
        self.apis = []

    @classmethod
    def find(cls):
        """Liefert eine erreichbare Kamera oder löst CameraError aus."""
        for location in search():
            try:
                with OPENER.open(location, timeout=4) as response:
                    description = response.read().decode("utf-8", errors="replace")
            except (OSError, ValueError):
                continue
            service = SERVICE.search(description)
            if service:
                name = NAME.search(description)
                return cls(service[1].rstrip("/") + "/camera", name[1] if name else "Sony-Kamera")
        for endpoint in FALLBACK_ENDPOINTS:
            camera = cls(endpoint)
            try:
                camera.call("getVersions", timeout=1.5)
            except CameraError:
                continue
            return camera
        raise CameraError("Keine Kamera gefunden. Ist der PC mit dem WLAN der Kamera verbunden "
                          "und läuft dort die Fernsteuerung?")

    def call(self, method, *params, timeout=8.0):
        body = json.dumps({"method": method, "params": list(params), "id": 1, "version": "1.0"}).encode("ascii")
        request = urllib.request.Request(self.endpoint, body, {"Content-Type": "application/json"})
        try:
            with OPENER.open(request, timeout=timeout) as response:
                answer = json.loads(response.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as error:
            raise CameraError(f"Kamera antwortet mit HTTP {error.code}.", error.code) from error
        except (OSError, ValueError) as error:
            raise CameraError(f"Kamera nicht erreichbar ({error}).") from error
        if not isinstance(answer, dict):
            raise CameraError("Unerwartete Antwort der Kamera.")
        error = answer.get("error")
        if error:
            code = error[0] if isinstance(error, list) and error else None
            text = error[1] if isinstance(error, list) and len(error) > 1 else error
            raise CameraError(f"Kamera meldet „{text}“ ({code}) bei {method}.", code)
        if "result" not in answer and "results" not in answer:
            raise CameraError(f"Die Kamera hat {method} nicht bestätigt.")
        result = answer.get("result", answer.get("results"))
        return result if isinstance(result, list) else [result]

    def refresh_apis(self):
        result = self.call("getAvailableApiList")
        self.apis = list(result[0]) if result and isinstance(result[0], list) else []
        return self.apis

    def prepare(self):
        """Schaltet die Aufnahmefunktionen frei und liefert einen Hinweistext oder None."""
        if "startRecMode" in self.refresh_apis() and "actTakePicture" not in self.apis:
            self.call("startRecMode")
            deadline = time.monotonic() + 10
            while "actTakePicture" not in self.refresh_apis() and time.monotonic() < deadline:
                time.sleep(0.5)
        if "actTakePicture" in self.apis:
            return None
        if "setShootMode" in self.apis:
            try:
                self.call("setShootMode", "still")
                if "actTakePicture" in self.refresh_apis():
                    return None
            except CameraError:
                pass
        return "Die Kamera bietet gerade keine Fotoauslösung an. Bitte auf Fotomodus stellen."

    def status(self):
        """Liefert den Kamerazustand, zum Beispiel IDLE, oder None."""
        for entry in self.call("getEvent", False):
            if isinstance(entry, dict) and entry.get("type") == "cameraStatus":
                return entry.get("cameraStatus")
        return None

    def focus(self, hold=1.5):
        """Hält den Auslöser kurz halb gedrückt, damit die Kamera scharfstellt."""
        if "actHalfPressShutter" not in self.refresh_apis():
            raise CameraError("Die Kamera bietet das Fokussieren über WLAN gerade nicht an.")
        self.call("actHalfPressShutter")
        try:
            time.sleep(hold)
        finally:
            self.call("cancelHalfPressShutter")

    def take_picture(self, target=None, timeout=90.0):
        """Löst aus und wartet auf das Ende der Aufnahme. Das Bild bleibt auf der Speicherkarte,
        target wird nicht benutzt. Liefert deshalb keine Dateien."""
        deadline = time.monotonic() + timeout
        method = "actTakePicture"
        while True:
            try:
                self.call(method, timeout=45)
                return []
            except CameraError as error:
                if time.monotonic() >= deadline:
                    raise
                if error.code == STILL_CAPTURING:
                    method = "awaitTakePicture"
                elif error.code == NOT_READY and method == "actTakePicture":
                    time.sleep(0.5)
                else:
                    raise
