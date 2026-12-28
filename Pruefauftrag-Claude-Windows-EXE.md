# Auftrag für Claude – Windows-EXE der Drehteller-Steuerung

Erstelle im lokalen Projektordner **3D Scanner** eine portable Windows-EXE aus der bestehenden Drehteller-App. Die fertige Datei soll unter `DrehtellerApp\Drehteller.exe` liegen und sich auf Windows x64 per Doppelklick als Fenster starten lassen. Python, Tk und `pyserial` sollen in der EXE enthalten sein, damit auf dem Zielrechner keine separate Python-Installation nötig ist. Verwende beispielsweise PyInstaller.

## Lokale Eingabedateien

- [DrehtellerApp/drehteller.py](DrehtellerApp/drehteller.py) ist der Einstiegspunkt. Installiert sind auf dem Entwicklungsrechner Python 3.12.10, Tk 8.6 und `pyserial` 3.5.
- [DrehtellerApp/Start-Drehteller.cmd](DrehtellerApp/Start-Drehteller.cmd) startet die Python-Fassung.
- [DrehtellerApp/README.md](DrehtellerApp/README.md) beschreibt die Bedienung.
- [DrehtellerMotor/DrehtellerMotor.ino](DrehtellerMotor/DrehtellerMotor.ino) enthält die passende Nano-Firmware. Auf dem Nano läuft bereits Protokollversion 2 mit 4113 Halbschritten pro Umdrehung.

## Abnahme

1. EXE aus einem anderen Arbeitsverzeichnis starten. Das App-Fenster, die Bedienelemente und die Positionsgrafik sollen erscheinen.
2. **Ports suchen** prüfen. Ist der Projekt-Nano angeschlossen und der Port frei, soll die App den CH340 auf COM8 erkennen. Beim Verbindungstest ausschließlich Geräteinformation und Leerlauf abfragen.
3. Lege neben der EXE ein kleines, wiederverwendbares Build-Skript ab. Dokumentiere Build-Voraussetzungen, den genauen Aufruf und die tatsächlich bestandenen Prüfungen. Halte temporäre Build-Dateien im App-Unterordner und räume sie nach dem Build auf.

Der Auftrag betrifft die Paketierung der bestehenden Windows-App. Das Arduino-Projekt dient als Referenz für den Verbindungstest. Die Sony-Anbindung ist für eine spätere Erweiterung vorgesehen.
