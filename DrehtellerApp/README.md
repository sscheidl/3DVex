# Drehteller-Steuerung für Windows

Starte `Drehteller.exe` per Doppelklick. Die EXE ist portabel (Windows x64) und enthält Python, Tk, `pyserial`, `comtypes` und `pillow`. Auf dem Zielrechner ist nur der CH340-Treiber für den Nano nötig. Der erste Start dauert einige Sekunden, weil sich die EXE in einen temporären Ordner entpackt.

Alternativ startet [Start-Drehteller.cmd](Start-Drehteller.cmd) die Python-Fassung. Sie benötigt Python 3 mit Tk, `pyserial`, `comtypes` und `pillow` (`python -m pip install pyserial comtypes pillow`).

## Bedienung

1. Nano per USB anschließen, den COM-Port auswählen und **Verbinden** klicken. **Ports suchen** aktualisiert die Liste. Bei genau einem CH340 wird dessen Port vorausgewählt. Die App prüft beim Verbinden, ob der passende [Drehteller-Sketch](../DrehtellerMotor/DrehtellerMotor.ino) antwortet.
2. Betriebsart und Richtung wählen. Falls die tatsächliche Drehrichtung am Teller vertauscht ist, **Richtungszuordnung tauschen** aktivieren.
3. Für **Rasterlauf** oder **Nächste Position** die gewünschte Zahl der Rasterpositionen zwischen 2 und 360 eingeben. Den Teller an der Startmarke ausrichten und **Null setzen** wählen. Dabei übernimmt der Nano auch die Rastergröße und Richtung. Nach einem Richtungs- oder Rasterwechsel für den nächsten Rasterlauf erneut nullen.
4. **Start** löst die gewählte Fahrt aus. **Halbschritte** und **Umdrehungen** verwenden die eingegebene ganze Anzahl. Eine Umdrehung entspricht dem erprobten Wert von 4113 Halbschritten. Der **Dauerlauf** dreht bis **Stopp**. Der Nano beendet einen Dauerlauf auch, wenn er rund 1,8 Sekunden lang keine Statusanfrage erhält.
5. **Stopp** bricht die Fahrt ab und schaltet die Spulen ab. Für einen neuen Rasterlauf danach an der Startmarke erneut nullen. Die Positionsanzeige berechnet den Winkel aus den ausgegebenen Schritten. Der Aufbau hat keinen Positionssensor.

Der serielle Monitor und die App nutzen denselben COM-Port. Schließe den seriellen Monitor vor dem Verbinden mit der App. Für einen Firmware-Upload in der Arduino IDE zuerst die App trennen und als Prozessor **ATmega328P (Old Bootloader)** auswählen.

## Kamera (Sony RX100 IV)

Die App steuert die Kamera wahlweise per USB oder über das WLAN der Kamera. **Kamera verbinden** sucht zuerst per USB und danach im WLAN. Der Nano bleibt in beiden Fällen per USB verbunden.

### Per USB (empfohlen)

1. An der Kamera **MENU → Einstellungen → USB-Verbindung → PC-Fernbedienung** wählen und die Kamera per USB anschließen. Windows meldet sie als `DSC-RX100M4` an, ein eigener Treiber ist nicht nötig.
2. In der App **Kamera verbinden** klicken. Die Statuszeile zeigt `Kamera: DSC-RX100M4 (USB)`.
3. **Fokussieren** hält den Auslöser 1,5 Sekunden halb gedrückt. **Auslösen** nimmt ein Testfoto auf.

Die Kamera übergibt jedes Bild direkt an den PC. Die App speichert Einzelfotos als `Foto-<Datum>-<Zeit>` und Serien in einem Unterordner `Scan-<Datum>-<Zeit>` als `foto-001` und folgende.

- **Zielordner …** legt fest, wohin die Bilder kommen. Vorgabe ist `Bilder\Drehteller`.
- **Dateiformat** stellt die Kamera auf JPG (extra fein), RAW oder RAW + JPG. Bei RAW + JPG liegen `.jpg` und `.arw` mit gleichem Namen nebeneinander.
- **ISO**, **Blende** und **Belichtungszeit** zeigen die Werte der Kamera und verstellen sie. Dafür muss das Moduswahlrad auf **M** stehen (bei A und S ist jeweils nur ein Teil verstellbar). Die Kamera nimmt per USB nur Einzelschritte an, die App schaltet deshalb schrittweise bis zum gewählten Wert. Das dauert rund 0,8 Sekunden je Drittelstufe. Lässt das Objektiv einen Wert nicht zu, bleibt die Kamera an der Grenze stehen und die App zeigt den erreichten Wert.
- Der Bereich **Letztes Foto** zeigt das zuletzt aufgenommene Foto, bei RAW das in der Datei eingebettete Vorschaubild.

Zielordner und Dateiformat merkt sich die App in `%APPDATA%\Drehteller\einstellungen.json`.

### Über WLAN

1. An der Kamera die Fernsteuerung starten: **MENU → Applikation → Smart-Fernbedienung eingebettet** (bei manchen Firmwareständen **Strg mit Smartphone**). Die Kamera zeigt dann WLAN-Name (`DIRECT-…:DSC-RX100M4`) und Passwort an.
2. Den PC mit diesem WLAN verbinden. Das Internet ist in dieser Zeit über WLAN nicht erreichbar.
3. In der App **Kamera verbinden** klicken. Die App sucht die Kamera per SSDP und probiert sonst die üblichen Adressen `192.168.122.1:8080` und `10.0.0.1:10000`. Die Fotos bleiben hier auf der Speicherkarte. Zielordner, Dateiformat und Vorschau wirken nur per USB.

### Aufnahmeserie

1. **Beim Rasterlauf an jeder Position auslösen** anhaken, Null setzen und **Start** wählen.
2. Die App fotografiert an der Startposition, fährt mit `NEXT` zur nächsten Position, wartet auf `READY` (der Nano beruhigt vorher 1 Sekunde) und löst erneut aus. Bei 24 Positionen entstehen 24 Fotos, danach steht der Teller wieder an der Startmarke.
3. Meldet die Kamera einen Fehler, hält der Lauf an der aktuellen Position an. **Start** setzt dort fort. **Stopp** bricht ab.

Vor jedem Foto drückt die App den Auslöser halb. Mit Autofokus stellt die Kamera also an jeder Position neu scharf. Für gleichmäßige Serien einmal fokussieren und dann an der Kamera manuellen Fokus, feste Belichtung und festen Weißabgleich einstellen.

Zur Diagnose ohne Fenster schreibt `Drehteller.exe --kameratest <Ordner>` ein Testfoto und die Datei `kameratest.txt` in den angegebenen Ordner.

Der USB-Teil liegt in [sony_usb.py](sony_usb.py) und braucht das Paket `comtypes`. Die Vorschau braucht `pillow`. Der USB-Teil schickt Sonys PTP-Befehle über die Windows-Schnittstelle für tragbare Geräte. Der WLAN-Teil liegt in [sony.py](sony.py) und nutzt nur die Standardbibliothek.

## EXE bauen

Voraussetzungen auf dem Build-Rechner: Windows x64, Python 3 x64 mit Tk im `PATH`, dazu `pyserial`, `comtypes`, `pillow` und `pyinstaller` (`python -m pip install pyserial comtypes pillow pyinstaller`). Gebaut wurde mit Python 3.12.10, Tk 8.6, pyserial 3.5, comtypes 1.5.1 und PyInstaller 6.19.0.

Aufruf per Doppelklick auf [Build-Drehteller.cmd](Build-Drehteller.cmd) oder aus einem beliebigen Verzeichnis:

```powershell
& "DrehtellerApp\Build-Drehteller.cmd"
```

Das Skript erzeugt aus `drehteller.py` eine einzelne Fenster-EXE (`--onefile --windowed`) und legt sie als `Drehteller.exe` neben das Skript. Zwischendateien und der PyInstaller-Cache liegen während des Builds in `DrehtellerApp\.build` und werden am Ende gelöscht, auch bei einem Fehler. Vor dem Build die laufende App schließen, sonst lässt sich die EXE nicht ersetzen.

### Prüfungen am 28.12.2026

- **Build:** Skript lief ohne Fehler durch, `Drehteller.exe` hat rund 11,5 MB, `.build` ist danach entfernt.
- **Start aus fremdem Verzeichnis:** EXE mit einem Arbeitsverzeichnis außerhalb des Projekts gestartet. Fenster „Drehteller-Steuerung“ erscheint mit Portauswahl, allen Bedienelementen und der Positionsgrafik (per Fenster-Screenshot kontrolliert).
- **Port-Erkennung:** Ohne Nano bleibt die Auswahl leer (nur zwei Bluetooth-Ports vorhanden). Mit angeschlossenem Nano wählt die EXE `COM8 · USB-SERIAL CH340 (COM8)` vor und meldet „CH340 erkannt (COM8). Klicke auf Verbinden.“ Geprüft wurde die Suche beim Programmstart. Sie nutzt dieselbe Funktion wie **Ports suchen**.
- **Verbindungstest:** Die EXE hat sich mit COM8 verbunden und „COM8 · Bereit“ sowie „Verbunden. Für einen Rasterlauf zuerst Null setzen.“ angezeigt. Der Nano hat also `INFO` (Protokoll 2) und `STATUS IDLE` beantwortet. Es wurden nur diese beiden Abfragen gesendet. Der Testprozess wurde danach beendet statt getrennt, damit kein `STOP` gesendet wird.
- **Nicht geprüft:** Fahrbefehle, Null setzen und der Start auf einem zweiten Rechner ohne Python.

### Prüfungen der Kamera-Anbindung am 28.12.2026

Geprüft wurde ohne Kamera und ohne Motorfahrt, gegen eine simulierte Kamera (lokaler HTTP-Server nach API-Referenz v2.40) und eine Nano-Attrappe:

- **Kamera-Modul:** `startRecMode` wird bei Bedarf aufgerufen, `actTakePicture` wird bei „Camera Not Ready“ (40401) wiederholt und wechselt bei „Still Capturing Not Finished“ (40403) auf `awaitTakePicture`. Eine nicht erreichbare Kamera ergibt eine Fehlermeldung statt eines Absturzes. Die SSDP-Suche läuft auf diesem PC ohne Fehler und findet ohne Kamera nichts.
- **Ablauf in der App:** Kamera verbinden, manuelles Foto, Rasterlauf mit 6 Positionen ergibt 6 Fotos und 6 `NEXT`. Ein Kamerafehler nach dem dritten Foto hält den Lauf an, **Start** setzt ihn fort. Ohne Null wird der Start abgelehnt.
- **EXE:** Neu gebaut (rund 12,1 MB), Fenster mit Kamera-Bedienung, einheitlich breiten Schaltflächen und Größengriff per Screenshot kontrolliert.
- **Nicht geprüft:** der WLAN-Weg mit der echten RX100 IV. Offen sind dort die Erkennung im Kamera-WLAN und der genaue Menüname der Fernsteuerung.

### Prüfungen der USB-Anbindung am 28.12.2026

Geprüft mit der echten DSC-RX100M4 per USB im Modus „PC-Fernbedienung“, Kamera auf RAW+JPEG:

- **Kamera:** Sie meldet die Sony-Befehle 9201, 9202, 9205, 9207 und 9209. Anmeldung, Auslösen und Abholen des Bildes funktionieren. Ein Foto dauert samt Übertragung von JPEG und RAW rund 3 Sekunden.
- **App mit Nano-Attrappe:** Verbinden, Einzelfoto und Rasterlauf mit 3 Positionen ergaben 3 JPEG und 3 RAW im Serienordner. **Fokussieren** lief ohne Fehler durch.
- **Dateiformat:** JPG, RAW und RAW + JPG an der Kamera umgeschaltet, jeweils kamen die passenden Dateien an.
- **EXE:** Neu gebaut (rund 19,5 MB). In einer früheren Fassung per Mausklick **Kamera verbinden** und **Auslösen** geprüft. Die aktuelle Fassung hat `--kameratest` bestanden: Kamera gefunden, fokussiert, JPG gespeichert, Vorschau erzeugt. Fenster mit Formatwahl, Zielordner und Vorschaufeld per Screenshot kontrolliert.
- **Belichtung:** Im M-Modus ISO 160 → 400 → 125, Blende 2.5 → 5.6 → 2.5 und Zeit 1/25 → 1/100 → 1/8 → 1/25 schrittweise eingestellt und zurückgelesen. Blende 1.8 endete beim eingestellten Zoom an der Objektivgrenze 2.5. In der App das ISO-Feld auf 200 und zurück auf 125 gestellt.
- **Oberfläche:** Bereiche Drehteller, Kamera, Position (Schrägansicht des Tellers) und Letztes Foto mit Beispieldaten per Screenshot kontrolliert.
- **Nicht geprüft:** die Ordnerauswahl per Dialog, ein Rasterlauf mit echtem Motor und Kamera zusammen, lange Belichtungszeiten und ob die Kamera zusätzlich auf die Speicherkarte schreibt.

### Korrekturen nach dem Codex-Prüfbericht am 28.12.2026

Alle zehn Befunde aus `Codex-Pruefbericht-Kamera.md` sind bearbeitet. Geprüft wurde mit `python -B tests.py` (15 Tests mit Kamera- und Nano-Attrappen, alle bestanden). Die Kamera war dabei nicht angeschlossen.

- **Bilder bleiben erhalten:** Vorhandene Dateien werden nie ersetzt, ein doppelter Name bekommt eine Nummer. Jedes Bild wird erst vollständig in eine Hilfsdatei geschrieben. Der Zielordner wird vor dem Auslösen auf Schreibbarkeit geprüft.
- **Kein Foto ohne Bild:** Unvollständige Übertragungen, leere oder unbekannte Bilddaten, unverständliche Kamera-Antworten und ein fehlendes zweites Bild bei RAW + JPG sind Fehler und halten die Serie an. Über WLAN zählt nur eine bestätigte Aufnahme.
- **Serie fortsetzen:** Die App merkt sich, welche Rasterpositionen schon fotografiert sind. Nach einem abgelehnten Fahrbefehl fährt **Start** nur weiter. Der Dateiname nennt die Rasterposition (`foto-004` ist Position 4), gezählt werden nur gespeicherte Fotos. **Null setzen** und ein neuer Zielordner beginnen eine neue Serie.
- **Keine Hänger:** Jeder Kameraaufruf hat eine Zeitgrenze. Antwortet die Kamera nicht, meldet die App das und trennt die Kamera. Beim Schließen wartet das Fenster bis zu 30 Sekunden auf die laufende Aufnahme.
- **Aufnahme und Fahrt:** **Auslösen** und **Fokussieren** sind gesperrt, solange der Teller fährt. Während einer Aufnahme startet keine Fahrt, **Stopp** bleibt erreichbar.
- **Einstellungen:** Eine Einstellungsdatei mit falschen Werten verhindert den Start nicht mehr.
- **EXE:** Neu gebaut (rund 19,5 MB), Start und Fenster geprüft.
- **Nicht geprüft:** alles an der echten Kamera. Offen ist vor allem, ob die Größenangabe der Kamera zum übertragenen Bild passt und ob sich ISO AUTO per USB verlassen lässt. Vor der nächsten Serie deshalb ein Einzelfoto und einen kurzen Rasterlauf mit Kamera testen.

## Nächster Test mit Sony RX100 IV

Für die Bildkontrolle reicht die vorhandene Vorschau **Letztes Foto**. Als Nächstes steht eine kurze automatische Aufnahmeserie mit der Sony per USB und dem montierten Drehteller an. Dabei prüfen, ob pro Rasterposition genau eine Aufnahme im Serienordner ankommt.
