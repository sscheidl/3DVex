# Inbetriebnahme des AZ-Delivery Nano V3

**Ergebnis.** Der Nano lässt sich über USB programmieren. AVRDUDE hat den geschriebenen Flash-Inhalt vollständig verifiziert. Am Board wurde das wiederkehrende Doppelblinken der eingebauten LED „L“ (D13) beobachtet.

| Prüfung | Ergebnis |
| --- | --- |
| USB-Erkennung unter Windows | `USB-SERIAL CH340 (COM8)`, Status „Gestartet“, USB-ID `1A86:7523` |
| Serieller Zugriff | In der Codex-Sandbox meldete PowerShell „Access to the path 'COM8' is denied“. Außerhalb der Sandbox ließ sich COM8 öffnen. Beim erfolgreichen Upload war der Port frei. |
| Upload mit Standardprofil `ATmega328P` | Bei 115200 Baud keine Synchronisierung mit dem Bootloader (`resp=0x00`) |
| Upload mit `ATmega328P (Old Bootloader)` | Bei 57600 Baud erfolgreich. AVRDUDE meldete die Gerätesignatur `1E 95 0F` und verifizierte alle 968 geschriebenen Bytes. |
| Sketch-Ausführung | LED „L“ blinkt zweimal kurz und wiederholt das Muster nach rund 1,55 Sekunden Pause. Am Board bestätigt. |

## Einstellungen für den Drehteller

- Board **Arduino Nano**, Prozessor **ATmega328P (Old Bootloader)**, Upload über den aktuell in Windows angezeigten CH340-Port. Bei diesem Test war das **COM8**. [Arduino-Hilfe zur Prozessorauswahl](https://support.arduino.cc/hc/en-us/articles/4401874304274-Select-the-right-processor-for-Arduino-Nano)
- Der [Blink-Sketch](NanoBlink/NanoBlink.ino) wurde mit Arduino AVR Boards 1.8.8 kompiliert und mit AVRDUDE 8.0-arduino.1 über den vorhandenen Bootloader geladen. Fuse-Bits, Bootloader und USBasp blieben unangetastet.
- Offen sind die Prüfung der weiteren Pins und ihrer Lötstellen, die Kalibrierung und der Lasttest am Drehteller sowie die Synchronisierung mit der Sony RX100 IV.

## Kurzer Motortest über USB

Der Sketch `DrehtellerMotor` wurde auf COM8 geladen. Bei der Versorgung des ULN2003 über den `5V`-Pin des USB-versorgten Nano meldete die Steuerung nach `JOG 256` jeweils `JOG DONE` und anschließend `IDLE`. Am Aufbau wurde bestätigt, dass sich die Motorwelle ein Stück dreht und wieder stehen bleibt.

Mit derselben Versorgung lief auch `JOG 4096` vollständig durch. Der Nano meldete `JOG DONE` und anschließend `IDLE`. Die Welle drehte sich nach Beobachtung ungefähr einmal. Ohne Markierung blieb die genaue Rückkehr zur Ausgangsposition offen.

## Motortest mit gedrucktem Teller

Mit dem leichten gedruckten Teller und weiterhin 5 V über den USB-versorgten Nano lief `JOG 12288` durch. Der Nano blieb während der rund 62 Sekunden über COM8 erreichbar und bestätigte alle 12.288 ausgegebenen Halbschritte sowie den anschließenden Leerlauf. Der Teller drehte sich nach Beobachtung durchgängig und gleichmäßig, mit leicht spürbarer Schrittstruktur. Die genaue Rückkehr zur Startposition und die Wiederholgenauigkeit des Winkelrasters bleiben zu messen.

## Kalibrierfahrt über vier Umdrehungen

Mit dem gedruckten Teller und USB-Versorgung lief `JOG 16452` durch, entsprechend vier Umdrehungen mit je 4113 Halbschritten. Der Nano blieb über COM8 erreichbar und meldete am Ende `JOG DONE` und `IDLE`. Der Teller startete etwa 2 mm vor der Marke und endete nahezu deckungsgleich mit ihr. Damit betrug die beobachtete Änderung rund 2 mm über vier Umdrehungen, im Mittel rund 0,5 mm pro Runde in Fahrtrichtung. Die Genauigkeit bei geschätzt 3 mm mechanischem Spiel je Richtung wurde für den Anwendungsfall als ausreichend bestätigt. Der Sketch verwendet jetzt 4113 Halbschritte pro Umdrehung. Der Upload auf COM8 ist verifiziert, und `STATUS` bestätigte den Leerlauf. Die Wiederholgenauigkeit an den einzelnen Rasterpositionen bleibt zu prüfen.

## Rasterlauf und Windows-App

Beim Rasterlauf mit 24 Positionen meldete der Nano `READY 0` bis `READY 23` und `DONE` bei insgesamt 4113 Halbschritten. Der Teller stand anschließend etwa 1–2 mm hinter der Startmarke.

Der für die [Windows-App](DrehtellerApp/README.md) erweiterte Sketch wurde auf COM8 geladen und im Flash verifiziert. Die App erkannte COM8 automatisch und las am echten Nano Protokollversion, 4113 Halbschritte, 24 Standardpositionen und Leerlauf aus. Richtungswechsel, Rastergrößen, Dauerlauf mit Verbindungsüberwachung und Stopp wurden in der Simulation geprüft. Die Fahrprüfung über die App am montierten Teller steht aus.
