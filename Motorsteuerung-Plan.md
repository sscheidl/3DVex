# Steuersoftware für den Photogrammetrie-Drehteller

Die erste Version positioniert den Drehteller an einem gleichmäßigen Winkelraster. Die Bedienung läuft über den seriellen Monitor. Ein Testlauf fährt eine komplette Runde ab, und im Einzelschritt wartet der Nano nach jeder Position auf den nächsten Befehl.

## Ausgangsbasis

- AZ-Delivery Nano V3 mit ATmega328P und CH340. Der USB-Upload wurde mit **Arduino Nano → ATmega328P (Old Bootloader)** auf COM8 verifiziert.
- Der [Motortest](NanoMotorTest/NanoMotorTest.ino) enthält die Halbschrittfolge für den 28BYJ-48. Die Pins **D2, D3, D4 und D5** führen zu **IN1, IN2, IN3 und IN4** am ULN2003. Das [Schaltbild](Schaltbild-Nano-ULN2003.png) zeigt die Variante mit separatem Motornetzteil. Eine kurze Motordrehung mit USB-Versorgung ist im [Testprotokoll](Nano-Testprotokoll.md#kurzer-motortest-über-usb) dokumentiert.
- Die Software zählt ausgegebene Schritte. Eine feste Zeigermarke am Gehäuse und ein Strich am Teller dienen zum manuellen Nullsetzen und zum Prüfen der Wiederholbarkeit. Schrittverluste müssen am Aufbau erkannt werden.

## Startwerte

| Einstellung | Vorschlag für die erste Inbetriebnahme |
| --- | --- |
| Raster | 24 Positionen pro Runde, nominell 15° Abstand |
| Halbschritte pro Umdrehung | 4113 für den montierten Teller, bestätigt im Vier-Runden-Test. |
| Zeit pro Halbschritt | 5 ms für den ersten Test mit Tellerlast |
| Beruhigungszeit | 1000 ms nach jeder Fahrt |
| Drehrichtung | Das Raster immer in derselben Richtung anfahren, damit das Getriebespiel bei den Positionen möglichst gleich wirkt. |

## Ablauf und Bedienung

Nach dem Einschalten stehen alle vier ULN2003-Eingänge auf LOW. Für einen Rasterlauf richtet man den Teller an der Markierung aus und setzt Position 0 mit `ZERO`. Nach jeder Fahrt schaltet die Software die Spulen ab und wartet die Beruhigungszeit ab. Wenn sich der Teller dabei unter Last sichtbar verschiebt, wird das Halten mit bestromten Spulen gesondert geprüft.

| Befehl | Verhalten |
| --- | --- |
| `JOG 100` | Gibt 100 Halbschritte in Rasterrichtung aus. Dient zum Ausrichten und Kalibrieren. Löscht die Freigabe für den bisherigen Rasterlauf. |
| `ZERO` | Setzt bei stehendem Motor den Schrittzähler und den Rasterindex auf null. Nach der Beruhigungszeit meldet der Nano `READY 0`. |
| `NEXT` | Fährt die nächste Rasterposition an. Nach der Beruhigungszeit folgt beispielsweise `READY 1`. |
| `RUN` | Fährt die verbleibenden Positionen der Runde automatisch mit derselben Beruhigungszeit an. `READY` dient in diesem Modus als Fortschrittsmeldung. |
| `STOP` | Bricht den Lauf ab und schaltet die Spulen sofort ab, sobald der Befehl empfangen und verarbeitet ist. Vor dem nächsten Rasterlauf wird neu ausgerichtet und genullt. |
| `STATUS` | Meldet den Zustand, die seit `ZERO` ausgegebenen Halbschritte und die letzte erreichte Rasterposition, sofern gültig. |

Bei 24 Positionen sind die Punkte 0 bis 23 die Arbeitspositionen. Die nächste Fahrt bringt den Teller zur Startmarkierung zurück und meldet `DONE`.

Hinweise zur Bedienung:

- **Serieller Monitor.** 115200 Baud und Zeilenende „Neue Zeile“ einstellen. Ohne Zeilenende wird kein Befehl ausgeführt, auch `STOP` nicht. Vor dem Einschalten der Motorversorgung prüfen, ob `STATUS` antwortet. Groß- und Kleinschreibung sowie Leerzeichen am Rand spielen keine Rolle.
- **Marke anfahren.** Den Teller vor `ZERO` mit `JOG` in Rasterrichtung an die Marke fahren, zuletzt in kleinen Schritten. `ZERO` gleicht das Getriebespiel nicht aus. Nach dem Ausrichten von Hand steckt es in der ersten Fahrt.
- **Marke nach `READY 0` prüfen.** `ZERO` bestromt den Motor für 5 ms und kann den Teller dabei um bis zu 0,35° bewegen, vor allem direkt nach dem Einschalten. Wurde die Marke mit `JOG` angefahren, bleibt dieser Sprung normalerweise aus.

## Umsetzung im Arduino-Sketch

1. **Schrittausgabe.** Die acht Halbschrittmuster und die Pinbelegung aus `NanoMotorTest.ino` übernehmen. Motor und Befehle in `loop()` fortlaufend bedienen. Mit `micros()` die Zeit seit dem letzten Schritt prüfen und je Schleifendurchlauf höchstens einen Schritt ausgeben. Die Beruhigungspause ebenfalls per Zeitprüfung abbilden. So bleibt der Nano während einer Fahrt oder Pause für `STOP` und `STATUS` erreichbar.
2. **Positionsrechnung.** Für Rasterindex `k` die Zielposition als `round(k × S / N)` in Halbschritten berechnen. `S` ist die kalibrierte Halbschrittzahl pro Tellerumdrehung, `N` die Anzahl der Positionen. Mit 32-Bit-Ganzzahlen rechnen und von der aktuellen Schrittposition bis zum Ziel fahren. Bei 4113 Halbschritten und 24 Positionen ergeben sich 15 Fahrten mit 171 und neun Fahrten mit 172 Halbschritten. Der letzte Zielwert ist genau 4113.
3. **Zustand und serielle Schnittstelle.** Stillstand, Fahrt und Beruhigung unterscheiden. Einen Rasterlauf erst nach `ZERO` freigeben. Bewegungsbefehle während einer Fahrt zurückweisen, fehlerhafte Eingaben mit `ERR` beantworten und den Zeilenpuffer begrenzen. Ein Reset startet stets im Stillstand und erfordert ein neues `ZERO`.

## Inbetriebnahme und Abnahme

1. **Motor auf dem Tisch.** Mit dem bestehenden Motortest eine gleichmäßige Vierteldrehung und Rückfahrt beobachten. Erst danach den Teller ankoppeln.
2. **Schritte pro Tellerumdrehung messen.** Bei montiertem Teller die Markierung ausrichten, `ZERO` senden und in derselben Richtung über mehrere vollständige Umdrehungen fahren. Die letzten Schritte bis zur Deckung der Markierungen mit kleinen `JOG`-Befehlen ergänzen. Die mit `STATUS` gemeldeten Gesamtschritte durch die Zahl der Umdrehungen teilen und den gerundeten Wert als `S` eintragen.
3. **Raster unter typischer Last prüfen.** Mindestens drei vollständige 24er-Runden abfahren. Gleichmäßige Bewegung, Stillstand an den Positionen und die Rückkehr zur Startmarke je Runde protokollieren. Als erstes Prüfziel dient eine Abweichung von höchstens 1° an der Startmarke. Den endgültigen Grenzwert nach dem Aufbau festlegen.
4. **Bedienung prüfen.** `STOP` während der Fahrt und während der Pause testen. Nach jeder Einzelfahrt soll `READY` folgen. `RUN` soll nach einer Runde mit `DONE` stehen bleiben. Nach einem Reset soll der Teller bis zum ersten gültigen Bewegungsbefehl stillstehen.
