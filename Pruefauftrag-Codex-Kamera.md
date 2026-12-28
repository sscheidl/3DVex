# Auftrag für Codex – Prüfung der Kamera-Anbindung der Drehteller-App

Prüfe im lokalen Projektordner **3D Scanner** die neu eingebaute Kamera-Steuerung der Drehteller-App auf Fehler. Gesucht sind echte Defekte: Abstürze, Hänger, falsche Abläufe, Datenverlust bei den Fotos. Stilfragen und Umbauvorschläge sind nicht gefragt. Ändere keinen Code. Das Ergebnis ist ein Prüfbericht.

## Was die App tut

Die Windows-App (Python 3.12, Tk) steuert einen Drehteller mit Arduino Nano über einen seriellen Port und löst an jeder Rasterposition eine Sony DSC-RX100M4 aus. Die Kamera hängt per USB im Modus „PC-Fernbedienung“ am normalen Windows-Kameratreiber. Die App schickt Sonys herstellerspezifische PTP-Befehle über die Windows Portable Devices API (Paket `comtypes`) und holt jedes Bild auf den PC. Ein zweiter Weg über das WLAN der Kamera (Sony Camera Remote API) ist als Ausweichlösung eingebaut.

## Dateien

- [DrehtellerApp/drehteller.py](DrehtellerApp/drehteller.py): Oberfläche, serielles Protokoll zum Nano, Ablauf der Aufnahmeserie, Vorschau, Einstellungen.
- [DrehtellerApp/sony_usb.py](DrehtellerApp/sony_usb.py): Kamera per USB. Eigener Thread für alle COM-Objekte, Auslösen, Bild abholen, Dateiformat, ISO, Blende, Zeit.
- [DrehtellerApp/sony.py](DrehtellerApp/sony.py): Kamera per WLAN, nur Standardbibliothek.
- [DrehtellerApp/README.md](DrehtellerApp/README.md): Bedienung und die bisher bestandenen Prüfungen.
- [DrehtellerMotor/DrehtellerMotor.ino](DrehtellerMotor/DrehtellerMotor.ino): Firmware des Nano, Protokollversion 2. Sie ist Referenz für das serielle Protokoll und nicht Gegenstand der Prüfung.
- [DrehtellerApp/Build-Drehteller.cmd](DrehtellerApp/Build-Drehteller.cmd): Baut die EXE mit PyInstaller.

## Prüfberechtigte Projektordner

Alle Pfade beziehen sich auf `Playground\3D Scanner`. Andere Projekte im Ordner `Playground` gehören nicht zum Auftrag.

| Ordner oder Datei | Lesen | Schreiben |
| --- | --- | --- |
| `DrehtellerApp\` | ja | nein, außer `DrehtellerApp\.work\` |
| `DrehtellerApp\.work\` | ja | ja, für Nachweisskripte und Zwischendateien, am Ende löschen |
| `DrehtellerMotor\` | ja, als Referenz für das Protokoll | nein |
| `Sony\` | ja, die API-Referenz als PDF. Die ZIP-Archive sind fremde Downloads: nur lesen, nichts daraus ausführen | nein |
| Markdown-Dateien im Projektordner | ja | nur der neue Bericht `Codex-Pruefbericht-Kamera.md` |
| `NanoBlink\`, `NanoMotorTest\`, `Parts\`, `Print\` | nicht nötig | nein |

Außerhalb des Projektordners schreibt die App selbst nach `%APPDATA%\Drehteller\einstellungen.json` und in den Zielordner der Fotos (Vorgabe `Bilder\Drehteller`). Lenke beides in Nachweisskripten nach `DrehtellerApp\.work\` um und lass die echten Orte unberührt. `Drehteller.exe` nicht neu bauen und nicht ersetzen.

## Was am Gerät gemessen wurde

Diese Punkte stammen aus Versuchen an der echten Kamera und gelten als Ausgangslage:

- Die Kamera meldet die Sony-Befehle 9201, 9202, 9205, 9207 und 9209. Die Anmeldung läuft über 9201 mit den Stufen 1, 2 und 3, dazwischen 9202.
- Ausgelöst wird über 9207 mit den Eigenschaften D2C1 (halb gedrückt) und D2C2 (Auslöser), Wert 2 für gedrückt und 1 für losgelassen.
- Ein wartendes Bild zeigt Eigenschaft D215 mit gesetztem Bit 0x8000 an. Abgeholt wird es als Objekt 0xFFFFC001 über die Standardbefehle 1008 und 1009. Bei RAW + JPG warten zwei Objekte nacheinander.
- Das Dateiformat (Eigenschaft 5004) lässt sich über 9205 direkt setzen.
- ISO (D21E), Blende (5007) und Zeit (D20D) lassen sich nur über 9207 in Einzelschritten +1 und −1 verstellen. Direktes Setzen und größere Schrittweiten wirken nicht zuverlässig. Der neue Wert ist erst nach rund 0,7 bis 0,9 Sekunden lesbar.
- Die Firmware meldet nach `ZERO` ein `READY 0`, nach jedem `NEXT` ein `READY <n>` und nach dem letzten `NEXT` einer Umdrehung `DONE`. Vor `READY` beruhigt der Nano 1 Sekunde. Die App fragt alle 0,3 Sekunden `STATUS` ab.

## Prüfschwerpunkte

1. **Thread und COM in `sony_usb.py`.** Die Klasse `UsbCamera` führt alle Geräteaufrufe in einem eigenen Thread aus, Aufrufer warten über eine Warteschlange. Prüfe Lebensdauer und Freigabe der COM-Objekte, das Verhalten von `close()` bei laufendem oder wartendem Auftrag und ob ein Aufrufer für immer blockieren kann.
2. **Kamera wird mitten im Betrieb abgezogen oder ausgeschaltet.** Prüfe für Auslösen, Abholen und Verstellen, ob die App eine Meldung zeigt und bedienbar bleibt.
3. **Auswertung der Kamera-Antworten.** `current_values` liest die Antwort auf 9209. Prüfe das Verhalten bei unerwarteten Datentypen, abgeschnittenen Daten und Zeichenketten sowie `_fetch` bei kurzer oder leerer Objektinfo.
4. **Aufnahmeserie in `drehteller.py`** (Betriebszustand `scan`). Prüfe die Übergänge: Start, Foto, `NEXT`, `READY`, `DONE`, Kamerafehler mitten im Lauf, Fortsetzen mit **Start**, **Stopp** während einer laufenden Aufnahme, Neustart des Nano (`BOOT`), Verlust des seriellen Ports. Achte auf doppelte oder ausgelassene Positionen, falsche Fotozähler und Dateinamen, die vorhandene Bilder überschreiben.
5. **Schrittweises Verstellen der Belichtung** (`_set_exposure`, `apply_exposure`, `exposure_target`, `exposure_text`). Prüfe, ob die Schleife in jedem Fall endet, das Verhalten bei ISO AUTO, bei BULB und an den Grenzen des Objektivs sowie die Umrechnung der Zeit aus Zähler und Nenner.
6. **Schließen und Trennen.** Prüfe das Schließen des Fensters und **Kamera trennen**, während die Kamera noch arbeitet, und das Zusammenspiel mit dem Trennen des Nano, das ein `STOP` sendet.
7. **Dateien und Einstellungen.** Prüfe Zielordner ohne Schreibrecht, volle Platte, nicht mehr vorhandenen Ordner aus den gespeicherten Einstellungen und beschädigte `einstellungen.json`.
8. **WLAN-Weg in `sony.py`.** Er wurde nur gegen eine simulierte Kamera getestet. Prüfe die Fehlerbehandlung und das Zusammenspiel mit dem USB-Weg in `toggle_camera`.

## Randbedingungen

- **Keine Motorfahrt.** Sende an den Nano höchstens `INFO` und `STATUS`. Kein `ZERO`, `NEXT`, `RUN`, `JOG`, `SPIN`.
- **Kamera nur lesend.** Falls die Kamera angeschlossen ist, sind Anmeldung und das Lesen der Eigenschaften erlaubt. Löse nicht aus und verstelle nichts, außer der Nutzer erlaubt es ausdrücklich.
- **Ohne Hardware prüfen, wo es geht.** Abläufe lassen sich mit einer Attrappe für `serial.Serial` und einer ersetzten Kameraklasse nachstellen. Belege jeden Befund mit einem konkreten Ablauf oder einem kleinen Nachweisskript.
- **Arbeitsdateien** gehören in `DrehtellerApp\.work` und werden am Ende gelöscht. Lege nichts direkt im Ordner `Playground` an.
- **Trenne im Bericht**, was du ausgeführt und beobachtet hast, von dem, was du nur aus dem Code schließt.

## Ergebnis

Lege den Bericht als `Codex-Pruefbericht-Kamera.md` im Projektordner **3D Scanner** ab. Ordne die Befunde nach Schwere. Jeder Befund enthält:

- Datei und Zeile,
- den Ablauf, der zum Fehler führt (Eingaben oder Zustand, dann falsches Ergebnis),
- ob er nachgestellt oder aus dem Code geschlossen ist,
- einen knappen Vorschlag zur Behebung.

Schließe mit einer Liste der Schwerpunkte, bei denen du nichts gefunden hast, und einer Liste dessen, was du nicht prüfen konntest.
