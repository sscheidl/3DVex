# Drehteller-Scanner

Ein motorisierter Drehteller für die Photogrammetrie, der eine Sony RX100 IV an jeder Rasterposition auslöst. Ein Arduino Nano dreht den Teller mit einem 28BYJ-48-Schrittmotor, eine Windows-App steuert Teller und Kamera und holt die Bilder per USB auf den PC.

Stand: früher Prototyp. Der Ablauf funktioniert am Schreibtisch. Die Befunde einer unabhängigen Prüfung ([Codex-Pruefbericht-Kamera.md](Codex-Pruefbericht-Kamera.md)) sind eingearbeitet und mit Attrappen getestet, der Test an der echten Kamera steht noch aus.

## Idee

1. Objekt auf den Teller stellen, Teller an der Startmarke nullen.
2. Die App fotografiert, fährt zur nächsten Position, wartet bis der Teller ruhig steht und fotografiert erneut. Bei 24 Positionen entstehen 24 Fotos im Abstand von 15°.
3. Die Kamera hängt per USB im Modus „PC-Fernbedienung“ am PC. Jedes Bild landet direkt in einem Serienordner und kann in eine Photogrammetrie-Software geladen werden.

## Aufbau

| Teil | Beschreibung |
| --- | --- |
| Drehteller | 3D-gedruckter Teller mit 28BYJ-48 und ULN2003-Treiber |
| Steuerung | AZ-Delivery Nano V3 (ATmega328P, CH340), D2 bis D5 an IN1 bis IN4 |
| Kamera | Sony DSC-RX100M4 per USB, ersatzweise über das WLAN der Kamera |
| PC | Windows 10 oder 11, x64 |

## Inhalt

| Ordner oder Datei | Inhalt |
| --- | --- |
| [DrehtellerApp/](DrehtellerApp/) | Windows-App in Python mit Tk. Bedienung, Build der EXE und bestandene Prüfungen stehen in der [README](DrehtellerApp/README.md). |
| [DrehtellerMotor/](DrehtellerMotor/) | Firmware des Nano mit seriellem Protokoll (Version 2, 115200 Baud) |
| [NanoMotorTest/](NanoMotorTest/) | Tischtest für den Motor und Schaltbild Nano–ULN2003 |
| [NanoBlink/](NanoBlink/) | Blink-Sketch für die erste Inbetriebnahme des Nano |
| [Motorsteuerung-Plan.md](Motorsteuerung-Plan.md) | Sollverhalten, Befehle, Kalibrierung und Abnahme der Motorsteuerung |
| [Nano-Testprotokoll.md](Nano-Testprotokoll.md) | Inbetriebnahme, Kalibrierfahrt (4113 Halbschritte pro Umdrehung) und Rasterlauf |
| `Pruefauftrag-*.md`, `*-Pruefbericht-*.md` | Prüfaufträge an KI-Assistenten und deren Berichte |

Die fertige `Drehteller.exe` liegt unter [Releases](../../releases). Sie enthält Python und alle Bibliotheken.

## Kamera per USB

Die RX100 IV bietet per USB keinen Standardbefehl zum Auslösen. Die App schickt deshalb Sonys herstellerspezifische PTP-Befehle über die Windows-Schnittstelle für tragbare Geräte. Ein eigener Treiber ist nicht nötig. An der Kamera gemessen:

- Auslösen und Fokussieren über die Befehle 9207 mit den Eigenschaften D2C1 und D2C2.
- Das Bild wird als Objekt 0xFFFFC001 abgeholt, bei RAW + JPG zwei Objekte nacheinander.
- Das Dateiformat lässt sich direkt setzen. ISO, Blende und Belichtungszeit lassen sich im Modus M nur in Einzelschritten verstellen.

Die Einzelheiten stehen in [DrehtellerApp/sony_usb.py](DrehtellerApp/sony_usb.py).

## Quellen

Fremde Unterlagen liegen nicht im Repository.

- Bausatz und Idee des Tellers: [Arduino Drehteller mit gedruckten Teilen, Roboter-Bausatz.de](https://www.roboter-bausatz.de/c/projekte/arduino-elektronik/arduino-drehteller-mit-gedruckten-teilen/)
- Druckmodell: [Simple Programmable Turntable for 3D Scanning (Photogrammetry), Thingiverse 4093452](https://www.thingiverse.com/thing:4093452)
- WLAN-Steuerung: Sony Camera Remote API beta, API-Referenz v2.40
- Beispiele zur Camera Remote API: [diederikfeilzer/SONY-DSC-RX100-remote-control](https://github.com/diederikfeilzer/SONY-DSC-RX100-remote-control) und das Python-Paket `sonypy`
- Die Befehlsfolge für die USB-Fernsteuerung orientiert sich am Sony-Teil von libgphoto2 und wurde an der Kamera nachgemessen.
