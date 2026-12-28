# Prüfauftrag für Claude – Motorsteuerung des Photogrammetrie-Drehtellers

Prüfe den Code und die bisherige Umsetzung im Projektordner **3D Scanner**. Ziel ist eine belastbare erste Version, die den Drehteller nach manuellem Nullsetzen an wiederholbare Winkelpositionen fährt. Liefere einen Prüfbericht auf Deutsch und schlage konkrete, möglichst kleine Verbesserungen vor. Arbeite lesend am Projekt. Beschreibe Änderungsvorschläge im Bericht und beschränke eigene Ausführungstests auf lokale Builds und Simulationen. Die Kameraanbindung folgt in einem späteren Projektabschnitt.

## Dateien

| Datei | Inhalt |
| --- | --- |
| [DrehtellerMotor/DrehtellerMotor.ino](DrehtellerMotor/DrehtellerMotor.ino) | Hauptsketch mit serieller Bedienung, Schrittausgabe und Positionsraster |
| [Motorsteuerung-Plan.md](Motorsteuerung-Plan.md) | Sollverhalten, Parametervorschläge, Kalibrierung und Abnahme |
| [NanoMotorTest/NanoMotorTest.ino](NanoMotorTest/NanoMotorTest.ino) | Separater Tischtest mit Vierteldrehung und Rückfahrt |
| [Schaltbild-Nano-ULN2003.png](Schaltbild-Nano-ULN2003.png) | Verdrahtung mit USB am Nano und separater Versorgung des 5-V-Motors |
| [Nano-Testprotokoll.md](Nano-Testprotokoll.md) | Bestätigter USB-Upload und sichtbares Doppelblinken |

## Aktueller Stand

- Hardware ist ein AZ-Delivery Nano V3 mit ATmega328P und CH340, ein ULN2003-Modul und ein 28BYJ-48. D2 bis D5 führen in dieser Reihenfolge auf IN1 bis IN4. Das Schaltbild zeigt die gemeinsame Masse von Nano, Treiber und Motornetzteil. Die zur Motorvariante passende Versorgung ist vor dem Motortest am Aufdruck zu bestätigen.
- Der Blink-Sketch wurde auf COM8 mit **Arduino Nano → ATmega328P (Old Bootloader)** bei 57.600 Baud geladen und am Board beobachtet. Die serielle Bedienung des Hauptsketches verwendet 115.200 Baud.
- Der Hauptsketch wurde für den ATmega328P kompiliert. Ein temporärer Host-Test mit simulierten Arduino-Pins, Uhr und serieller Schnittstelle prüfte unter anderem die Halbschrittfolge, `JOG`, `NEXT`, eine volle `RUN`-Runde, `STOP` während Fahrt und Beruhigung sowie Timerüberläufe. Die reale Motordrehung und die Wiederholgenauigkeit unter Last stehen als Hardwaretests aus.
- Die Startwerte sind 24 Rasterpositionen, 4096 Halbschritte pro Umdrehung, 5 ms pro Halbschritt und 1 s Beruhigungszeit. Die Halbschrittzahl pro Umdrehung wird am montierten Teller kalibriert.

## Prüffragen

1. **Befehle und Zustände.** Vergleiche `ZERO`, `JOG`, `NEXT`, `RUN`, `STOP` und `STATUS` mit dem Plan. Prüfe Kaltstart und USB-Reset, Bedienung während der Bewegung und Pause, den letzten Rasterschritt, das Verhalten nach einem Abbruch sowie ungültige, lange und aufeinanderfolgende Eingaben. Beurteile insbesondere, wann `READY`, `DONE` und `STATUS` eine Position melden und ob diese Meldungen für Bediener eindeutig sind.
2. **Schrittausgabe und Zeitverhalten.** Prüfe die Halbschrittfolge, das erste und letzte Schrittintervall, die nicht blockierende Zeitsteuerung und den Timerüberlauf auf dem AVR. Prüfe, wie sich volle serielle Puffer und viele Befehle auf Schritttakt und Reaktionszeit von `STOP` auswirken können.
3. **Positionsrechnung und Kalibrierung.** Prüfe die Ganzzahlrechnung und Grenzfälle bei veränderten Einstellungen. Rechne für 24 Positionen und 4096 Halbschritte eine Runde nach. Prüfe, ob die Kalibrierung mit `JOG` und `STATUS` verständlich und reproduzierbar ist, und wie sich Getriebespiel, Schrittverluste sowie das Abschalten der Spulen auf die Wiederholgenauigkeit auswirken können.
4. **Verdrahtung und Inbetriebnahme.** Vergleiche Pinbelegung und Masseführung zwischen Sketch, Plan und Schaltbild. Bewerte die praktische Eignung von Startgeschwindigkeit, Beruhigungszeit und Versorgung für den Tischtest und für den Test mit Tellerlast. Formuliere kurze Abnahmetests mit beobachtbaren Ergebnissen.
5. **Wartbarkeit.** Schlage nur Änderungen vor, die einen konkreten Nutzen für Bedienung, Zuverlässigkeit, Tests oder Verständlichkeit haben. Berücksichtige die Ressourcen des Nano und den Umfang dieser Projektphase.

## Erwarteter Bericht

- Beginne mit einem kurzen Urteil zur Bereitschaft für den Tischtest und benenne gegebenenfalls den wichtigsten Blocker.
- Sortiere Befunde nach **vor dem Tischtest beheben**, **vor dem Lasttest klären** und **optional verbessern**. Gib zu jedem Befund Datei und Zeile oder Funktion, einen konkreten Auslöser, die Auswirkung und die kleinste sinnvolle Korrektur an.
- Führe ausgeführte Builds oder Tests mit Ergebnis auf. Kennzeichne Annahmen und Punkte, die sich erst am Aufbau prüfen lassen.
- Schließe mit einem kompakten Ablauf für den ersten Test am Tisch und die anschließende Abnahme am montierten Drehteller.
