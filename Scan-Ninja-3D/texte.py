"""Texte der Oberfläche: Deutsch ist die Quelle, EN die englische Übersetzung.

tr("…") liefert den Text in der gewählten Sprache. Texte mit Platzhaltern werden erst
übersetzt und dann mit .format() gefüllt. Die Kameramodule melden Fehler auf Deutsch,
tr_error() übersetzt sie anhand der Muster in CAMERA_EN.
"""
import re

LANGUAGES = {"de": "Deutsch", "en": "English"}
language = "de"

EN = {
    # Kopfzeile, Optionen, Hilfe
    "Optionen": "Options",
    "Hilfe": "Help",
    "Sprache": "Language",
    "Farbschema": "Colour scheme",
    "Hell": "Light",
    "Dunkel": "Dark",
    "Schließen": "Close",
    "Einstellungen übernommen.": "Settings applied.",
    "Version {version}": "Version {version}",
    "Drehteller-Scanner für die Photogrammetrie": "Turntable scanner for photogrammetry",
    "Scan-Ninja 3D dreht ein Objekt auf einem motorisierten Drehteller Schritt für Schritt im Kreis und löst an "
    "jeder Rasterposition eine Sony-Kamera aus. Die Bilder landen direkt in einem Serienordner auf dem PC und "
    "lassen sich in eine Photogrammetrie-Software laden.":
        "Scan-Ninja 3D rotates an object step by step on a motorised turntable and triggers a Sony camera at "
        "every grid position. The pictures go straight into a series folder on the PC, ready for your "
        "photogrammetry software.",
    "Kurzanleitung": "Quick guide",
    "Nano per USB anschließen, den COM-Port wählen und „Verbinden“ klicken.":
        "Plug in the Nano via USB, choose its COM port and click “Connect”.",
    "Kamera per USB anschließen (an der Kamera: USB-Verbindung → PC-Fernbedienung) und „Kamera verbinden“ "
    "klicken. Ersatzweise den PC mit dem WLAN der Kamera verbinden.":
        "Plug in the camera via USB (on the camera: USB Connection → PC Remote) and click “Connect camera”. "
        "Alternatively join the camera's Wi-Fi with the PC.",
    "ISO, Blende und Belichtungszeit wählen (Moduswahlrad auf M), Dateiformat und Zielordner festlegen. "
    "„Auslösen“ nimmt ein Testfoto auf.":
        "Choose ISO, aperture and shutter speed (mode dial on M), then the file format and target folder. "
        "“Shoot” takes a test picture.",
    "Einmal „Fokussieren“ und danach an der Kamera auf manuellen Fokus stellen.":
        "Click “Focus” once, then switch the camera to manual focus.",
    "Zahl der Rasterpositionen eingeben (zum Beispiel 24), den Teller an der Startmarke ausrichten und "
    "„Null setzen“ wählen.":
        "Enter the number of grid positions (for example 24), align the table with the start mark and click "
        "“Set zero”.",
    "Betriebsart „Rasterlauf“ wählen und „Start“ klicken. Die App fotografiert, fährt weiter und wiederholt "
    "das bis zur vollen Umdrehung.":
        "Choose the “Grid run” mode and click “Start”. The app shoots, moves on and repeats until the turn "
        "is complete.",
    "„Stopp“ bricht jederzeit ab. Nach einem Kamerafehler setzt „Start“ an derselben Position fort.":
        "“Stop” aborts at any time. After a camera error “Start” resumes at the same position.",
    "Hinweis": "Notice",
    "Scan-Ninja 3D ist ein unabhängiges Open-Source-Projekt und steht in keiner Verbindung zu Sony. Sony, "
    "Arduino und Windows sind Marken ihrer jeweiligen Inhaber.":
        "Scan-Ninja 3D is an independent open-source project and is not affiliated with Sony. Sony, Arduino "
        "and Windows are trademarks of their respective owners.",
    "Entwickler": "Developer",
    "Quellcode": "Source code",
    "Lizenz": "Licence",
    "MIT-Lizenz": "MIT License",

    # Bereiche und Beschriftungen
    "Drehteller": "Turntable",
    "Kamera": "Camera",
    "Position": "Position",
    "Letztes Foto": "Last photo",
    "Noch kein Foto": "No photo yet",
    "Anschluss": "Port",
    "Ports suchen": "Scan ports",
    "Verbinden": "Connect",
    "Trennen": "Disconnect",
    "Betriebsart": "Mode",
    "Richtung": "Direction",
    "Richtungszuordnung tauschen": "Swap direction mapping",
    "Rasterpositionen": "Grid positions",
    "Null setzen": "Set zero",
    "Start": "Start",
    "Stopp": "Stop",
    "Kamera verbinden": "Connect camera",
    "Kamera trennen": "Disconnect camera",
    "Fokussieren": "Focus",
    "Auslösen": "Shoot",
    "ISO": "ISO",
    "Blende": "Aperture",
    "Belichtungszeit": "Shutter speed",
    "Dateiformat": "File format",
    "Zielordner …": "Target folder …",
    "Zielordner für Fotos": "Target folder for photos",
    "Beim Rasterlauf an jeder Position auslösen": "Shoot at every position during a grid run",
    "Nach dem Rasterlauf Masken erstellen": "Create masks after a grid run",
    "Masken für Ordner …": "Masks for folder …",
    "Ordner mit einer Fotoserie für Masken": "Folder with a photo series for masks",
    "Erstelle Masken …": "Creating masks …",
    "Erstelle Masken … {done} von {total}": "Creating masks … {done} of {total}",
    "{count} Masken erstellt. Ordner: {folder}": "{count} masks created. Folder: {folder}",
    "Masken konnten nicht erstellt werden: {error}": "The masks could not be created: {error}",
    "Im Ordner liegen keine JPG-Fotos. Masken entstehen nur aus JPG.":
        "The folder contains no JPG photos. Masks are only made from JPG.",
    "Für Masken sind mindestens 4 Fotos nötig oder ein Foto des leeren Tellers mit dem Namen leerbild.jpg.":
        "Masks need at least 4 photos, or a photo of the empty table named leerbild.jpg.",
    "Die Fotos unterscheiden sich kaum. Für ein Objekt, das aus jeder Richtung gleich aussieht, ein Foto des "
    "leeren Tellers als leerbild.jpg in den Ordner legen.":
        "The photos hardly differ. For an object that looks the same from every direction, put a photo of the "
        "empty table into the folder as leerbild.jpg.",
    "Die Fotos im Ordner sind unterschiedlich groß: {name}": "The photos in the folder differ in size: {name}",
    "Die Masken liegen als <Fotoname>.mask.png neben den Fotos. Sie entstehen automatisch nach einem "
    "Rasterlauf oder über „Masken für Ordner …“ für eine vorhandene Serie.":
        "The masks are saved next to the photos as <photo name>.mask.png. They are created automatically "
        "after a grid run, or with “Masks for folder …” for an existing series.",
    "Anzahl": "Count",
    "Anzahl Schritte": "Number of steps",
    "Anzahl Runden": "Number of turns",

    # Auswahlwerte
    "Rasterlauf": "Grid run",
    "Nächste Position": "Next position",
    "Halbschritte": "Half steps",
    "Umdrehungen": "Revolutions",
    "Dauerlauf": "Continuous",
    "Im Uhrzeigersinn": "Clockwise",
    "Gegen Uhrzeigersinn": "Counter-clockwise",
    "Bereit": "Ready",
    "Fährt": "Moving",
    "Beruhigt sich": "Settling",

    # Zustand
    "Nicht verbunden": "Not connected",
    "Kamera nicht verbunden": "Camera not connected",
    "Kamera: {name}": "Camera: {name}",
    "Suche Kamera …": "Searching for camera …",
    "{device} · Prüfe Nano …": "{device} · Checking Nano …",
    "Winkel und Rasterposition erscheinen nach dem Verbinden.":
        "Angle and grid position appear after connecting.",
    "Winkel geschätzt: {degrees:.1f}°   ·   Raster: {position}":
        "Estimated angle: {degrees:.1f}°   ·   Grid: {position}",

    # Meldungen zum Drehteller
    "COM-Port wählen und verbinden.": "Choose a COM port and connect.",
    "COM-Ports konnten nicht gelesen werden: {error}": "Could not read the COM ports: {error}",
    "Mehrere CH340-Geräte erkannt. Bitte den COM-Port auswählen.":
        "Several CH340 devices found. Please choose the COM port.",
    "Kein COM-Port gefunden. Nano per USB anschließen und erneut suchen.":
        "No COM port found. Plug in the Nano via USB and scan again.",
    "CH340 erkannt ({device}). Klicke auf Verbinden.": "CH340 found ({device}). Click Connect.",
    "Bitte einen COM-Port auswählen.": "Please choose a COM port.",
    "{device} konnte nicht geöffnet werden: {error}": "Could not open {device}: {error}",
    "Warte auf den Drehteller-Sketch.": "Waiting for the turntable sketch.",
    "Verbindung getrennt.": "Disconnected.",
    "Verbindung verloren: {error}": "Connection lost: {error}",
    "Bitte eine Rastergröße zwischen 2 und 360 eingeben.": "Please enter a grid size between 2 and 360.",
    "Setze Nullpunkt an der aktuellen Position …": "Setting zero at the current position …",
    "Bitte an der Startmarke Null setzen. Dabei werden Positionen und Richtung übernommen.":
        "Please set zero at the start mark. This also applies the positions and direction.",
    "Bitte zuerst die Kamera verbinden oder die Auslösung abwählen.":
        "Please connect the camera first or untick the shooting option.",
    "Rasterlauf fortgesetzt.": "Grid run resumed.",
    "Rasterlauf mit Kamera gestartet.": "Grid run with camera started.",
    "Bitte eine gültige positive ganze Anzahl eingeben.": "Please enter a valid positive whole number.",
    "Fahrt gestartet.": "Move started.",
    "Der Nano hat die Rastereinstellungen nicht übernommen.": "The Nano did not accept the grid settings.",
    "Verbunden. Für einen Rasterlauf zuerst Null setzen.": "Connected. Set zero before a grid run.",
    "Nano wurde neu gestartet. Prüfe Verbindung …": "The Nano restarted. Checking the connection …",
    "Position {position} erreicht.": "Position {position} reached.",
    "Rasterlauf abgeschlossen.": "Grid run finished.",
    "Fahrt abgeschlossen.": "Move finished.",
    "Motor gestoppt.": "Motor stopped.",
    "Rasterlauf abgeschlossen. {photos} Fotos aufgenommen.": "Grid run finished. {photos} photos taken.",
    " Ordner: {folder}": " Folder: {folder}",
    "Der Nano braucht den aktuellen Drehteller-Sketch für die App.":
        "The Nano needs the current turntable sketch for this app.",
    "Nano meldet {line}.": "The Nano reports {line}.",
    "Keine passende Antwort. COM-Port und Drehteller-Sketch prüfen.":
        "No matching answer. Check the COM port and the turntable sketch.",
    "Der Nano antwortet nicht mehr.": "The Nano no longer answers.",
    "Bitte den Teller an der Startmarke ausrichten und Null setzen.":
        "Please align the table with the start mark and set zero.",
    "Der Nano führt bereits eine Bewegung aus.": "The Nano is already moving.",
    "Der Nano hat die Schrittzahl abgelehnt.": "The Nano rejected the step count.",
    "Der Nano hat die Rastereinstellung abgelehnt.": "The Nano rejected the grid setting.",

    # Meldungen zur Kamera
    "Kamera getrennt.": "Camera disconnected.",
    "Unerwarteter Kamerafehler: {error}": "Unexpected camera error: {error}",
    "Keine Kamera gefunden. Per USB an der Kamera „PC-Fernbedienung“ einstellen "
    "oder den PC mit dem WLAN der Kamera verbinden.":
        "No camera found. Via USB select “PC Remote” on the camera, or join the camera's Wi-Fi with the PC.",
    "Kamera verbunden. Mit Auslösen lässt sich ein Testfoto aufnehmen.":
        "Camera connected. Use Shoot to take a test picture.",
    "Stelle die Kamera schrittweise ein …": "Adjusting the camera step by step …",
    "Löse aus …": "Shooting …",
    "Stelle scharf …": "Focusing …",
    "Die ISO-Automatik lässt sich per USB nicht verlassen. Bitte an der Kamera einen festen ISO-Wert wählen.":
        "Auto ISO cannot be left via USB. Please choose a fixed ISO value on the camera.",
    "Die Kamera lässt {wanted} hier nicht zu und steht auf {actual}. Moduswahlrad auf M?":
        "The camera does not allow {wanted} here and is set to {actual}. Mode dial on M?",
    "unbekannt": "unknown",
    "Belichtung eingestellt.": "Exposure set.",
    "Dateiformat {name} eingestellt.": "File format {name} set.",
    "Scharfgestellt. Für eine Serie danach an der Kamera auf manuellen Fokus stellen.":
        "Focused. For a series, now switch the camera to manual focus.",
    "Rasterlauf angehalten. {error} Start setzt an dieser Position fort.":
        "Grid run paused. {error} Start resumes at this position.",
    "Foto {photos} aufgenommen.": "Photo {photos} taken.",
    "Foto gespeichert: {file}": "Photo saved: {file}",
    "Foto aufgenommen.": "Photo taken.",
    "Warte auf die Kamera, dann schließt das Fenster …": "Waiting for the camera, then the window closes …",
}

# Fehlermeldungen aus sony.py und sony_usb.py. {} steht für einen beliebigen eingesetzten Wert.
CAMERA_EN = {
    "Keine Kamera gefunden. Ist der PC mit dem WLAN der Kamera verbunden und läuft dort die Fernsteuerung?":
        "No camera found. Is the PC connected to the camera's Wi-Fi and is remote control running there?",
    "Kamera antwortet mit HTTP {}.": "The camera answers with HTTP {}.",
    "Kamera nicht erreichbar ({}).": "Camera not reachable ({}).",
    "Unerwartete Antwort der Kamera.": "Unexpected answer from the camera.",
    "Kamera meldet „{}“ ({}) bei {}.": "The camera reports “{}” ({}) for {}.",
    "Die Kamera hat {} nicht bestätigt.": "The camera did not confirm {}.",
    "Die Kamera bietet gerade keine Fotoauslösung an. Bitte auf Fotomodus stellen.":
        "The camera currently offers no still shooting. Please switch it to photo mode.",
    "Die Kamera bietet das Fokussieren über WLAN gerade nicht an.":
        "The camera currently does not offer focusing over Wi-Fi.",
    "Die Kamera meldet einen unbekannten Datentyp ({}).": "The camera reports an unknown data type ({}).",
    "Die Kamera hat ihre Einstellungen unvollständig gemeldet.":
        "The camera reported its settings incompletely.",
    "Der Zielordner {} ist nicht beschreibbar: {}": "The target folder {} is not writable: {}",
    "Das Bild konnte nicht gespeichert werden: {}": "The picture could not be saved: {}",
    "Die USB-Verbindung zur Kamera ist beendet.": "The USB connection to the camera has ended.",
    "Die Kamera antwortet nicht. Kamera aus- und einschalten, dann neu verbinden.":
        "The camera does not answer. Switch it off and on, then reconnect.",
    "USB-Fehler der Kamera: {}": "Camera USB error: {}",
    "Die Kamera nimmt die USB-Fernsteuerung nicht an. An der Kamera unter USB-Verbindung „PC-Fernbedienung“ "
    "wählen. ({})":
        "The camera does not accept USB remote control. On the camera choose “PC Remote” under USB "
        "Connection. ({})",
    "Die Kamera bietet per USB keine Auslösung an. Bitte „PC-Fernbedienung“ wählen.":
        "The camera offers no shutter release via USB. Please choose “PC Remote”.",
    "Windows meldet Fehler {}. Ist die Kamera noch angeschlossen?":
        "Windows reports error {}. Is the camera still plugged in?",
    "Kamera lehnt Befehl {} ab (Antwort {}).": "The camera rejects command {} (response {}).",
    "Die Übertragung von der Kamera brach nach {} von {} Bytes ab.":
        "The transfer from the camera stopped after {} of {} bytes.",
    "Die Kamera hat nur {} von {} Bytes angenommen.": "The camera accepted only {} of {} bytes.",
    "Die Kamera meldet nicht, ob ein Bild bereitliegt.": "The camera does not report whether a picture is ready.",
    "Die Kamera liefert keine gültige Bildbeschreibung.": "The camera delivers no valid picture description.",
    "Die Kamera hat kein vollständiges Bild übertragen ({} von {} Bytes).":
        "The camera did not transfer a complete picture ({} of {} bytes).",
    "Die Kamera meldet dauerhaft wartende Bilder. Kamera aus- und einschalten.":
        "The camera keeps reporting waiting pictures. Switch it off and on.",
    "Die Kamera hat kein Bild geliefert. Konnte sie scharfstellen?":
        "The camera delivered no picture. Was it able to focus?",
    "Die Kamera hat das angekündigte Bild nicht übertragen.":
        "The camera did not transfer the announced picture.",
    "Die Kamera hat nur eines der beiden Bilder (RAW und JPG) geliefert. Gespeichert: {}":
        "The camera delivered only one of the two pictures (RAW and JPG). Saved: {}",
}
CAMERA_PATTERNS = [(re.compile(re.escape(german).replace(r"\{\}", "(.+)"), re.DOTALL), english)
                   for german, english in CAMERA_EN.items()]

MANUAL = (
    "Nano per USB anschließen, den COM-Port wählen und „Verbinden“ klicken.",
    "Kamera per USB anschließen (an der Kamera: USB-Verbindung → PC-Fernbedienung) und „Kamera verbinden“ "
    "klicken. Ersatzweise den PC mit dem WLAN der Kamera verbinden.",
    "ISO, Blende und Belichtungszeit wählen (Moduswahlrad auf M), Dateiformat und Zielordner festlegen. "
    "„Auslösen“ nimmt ein Testfoto auf.",
    "Einmal „Fokussieren“ und danach an der Kamera auf manuellen Fokus stellen.",
    "Zahl der Rasterpositionen eingeben (zum Beispiel 24), den Teller an der Startmarke ausrichten und "
    "„Null setzen“ wählen.",
    "Betriebsart „Rasterlauf“ wählen und „Start“ klicken. Die App fotografiert, fährt weiter und wiederholt "
    "das bis zur vollen Umdrehung.",
    "„Stopp“ bricht jederzeit ab. Nach einem Kamerafehler setzt „Start“ an derselben Position fort.",
    "Die Masken liegen als <Fotoname>.mask.png neben den Fotos. Sie entstehen automatisch nach einem "
    "Rasterlauf oder über „Masken für Ordner …“ für eine vorhandene Serie.",
)

NOTICE = ("Scan-Ninja 3D ist ein unabhängiges Open-Source-Projekt und steht in keiner Verbindung zu Sony. Sony, "
          "Arduino und Windows sind Marken ihrer jeweiligen Inhaber.")

MIT = """MIT License

Copyright (c) 2026 sscheidl

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated \
documentation files (the "Software"), to deal in the Software without restriction, including without limitation \
the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and \
to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of \
the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO \
THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE \
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF \
CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS \
IN THE SOFTWARE."""


def tr(text):
    return EN.get(text, text) if language == "en" else text


def tr_error(text):
    """Übersetzt eine Fehlermeldung der Kameramodule. Unbekannte Texte bleiben, wie sie sind."""
    if language != "en":
        return text
    for pattern, english in CAMERA_PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return english.format(*match.groups())
    return EN.get(text, text)
