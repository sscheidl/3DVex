# Prüfbericht Motorsteuerung Drehteller

## Urteil

**Der Aufbau ist bereit für den Tischtest, einen Blocker im Code gibt es nicht.** Schrittfolge, Positionsrechnung, Zeitsteuerung und Zustände entsprechen dem Plan. Vor dem Einschalten musst du nur noch die Motorspannung am Aufdruck bestätigen (5 V oder 12 V).

Vor dem Hauptsketch empfehle ich eine kleine Korrektur: `STOP` wirkt nur in exakter Schreibweise. Für den Lasttest zählen vor allem das Nullsetzen und die Kalibrierung. Mit dem Startwert 4096 ist bei vielen 28BYJ-48 ein Fehler von rund 1,8° pro Runde zu erwarten, ganz ohne Schrittverlust.

## 1. Vor dem Tischtest beheben

**1.1 `STOP` wird bei kleinen Abweichungen nicht erkannt**
- **Stelle:** [DrehtellerMotor.ino:171](DrehtellerMotor/DrehtellerMotor.ino:171) und [Zeile 203–225](DrehtellerMotor/DrehtellerMotor.ino:203)
- **Auslöser:** `stop`, `Stop` oder `STOP` mit Leerzeichen davor oder dahinter, während der Motor fährt.
- **Auswirkung:** Die Antwort ist `ERR BUSY`, und der Motor fährt weiter.
- **Korrektur:** in `readSerial()` Großschreibung erzwingen und Leerzeichen am Rand entfernen:

```cpp
      } else {
        while (commandLength > 0 && commandLine[commandLength - 1] == ' ') {
          --commandLength;
        }
        if (commandLength > 0) {
          commandLine[commandLength] = '\0';
          handleCommand(commandLine);
        }
      }
// ... und beim Einlesen:
    } else if (!discardLine && (commandLength > 0 || character != ' ')) {
      commandLine[commandLength++] = toupper(character);
```

**1.2 Ohne Zeilenende reagiert der Sketch auf nichts**
- **Stelle:** [DrehtellerMotor.ino:207](DrehtellerMotor/DrehtellerMotor.ino:207), im Plan nicht erwähnt
- **Auslöser:** Der serielle Monitor steht auf „Kein Zeilenende“.
- **Auswirkung:** `STOP` bleibt wirkungslos. Der Rest bleibt im Puffer und verdirbt auch den nächsten Befehl; in der Simulation wirkte erst das dritte `STOP`.
- **Korrektur:** im Plan „115200 Baud, Zeilenende: Neue Zeile“ ergänzen. Vor jedem Test muss `STATUS` antworten, bevor die Motorversorgung eingeschaltet wird.

**1.3 Der Tischtest-Sketch fährt von selbst los**
- **Stelle:** [NanoMotorTest.ino:36–47](NanoMotorTest/NanoMotorTest.ino:36)
- **Auslöser:** Einschalten, Reset oder Öffnen des seriellen Monitors.
- **Auswirkung:** Der Motor startet nach etwa 1 s und pendelt endlos. Anhalten geht nur über die Motorversorgung.
- **Korrektur:** im Plan vermerken: nur ohne Teller verwenden, vor dem Ankoppeln den Hauptsketch laden.

## 2. Vor dem Lasttest klären

**2.1 4096 passt vermutlich nicht zum Getriebe**
- **Stelle:** [DrehtellerMotor.ino:17](DrehtellerMotor/DrehtellerMotor.ino:17), [Plan Zeile 16](Motorsteuerung-Plan.md:16)
- **Auslöser:** Viele 28BYJ-48 sind mit etwa 63,684:1 statt 64:1 übersetzt. Das ergibt rund **4076** Halbschritte pro Umdrehung.
- **Auswirkung:** Mit 4096 fährt der Teller etwa 1,8° pro Runde zu weit und verfehlt das 1°-Ziel. Das sieht leicht wie Schrittverlust aus.
- **Korrektur:** erst kalibrieren, dann die Abnahme fahren. Bei fünf Runden trennt beide Varianten ein gut sichtbarer Unterschied von etwa 9°.

**2.2 Die Nullposition ist mechanisch nicht eindeutig**
- **Stelle:** `ZERO` in [DrehtellerMotor.ino:184–188](DrehtellerMotor/DrehtellerMotor.ino:184), [Plan Zeile 23](Motorsteuerung-Plan.md:23)
- **Auslöser:** Teller von Hand ausrichten und direkt nach dem Einschalten `ZERO` senden.
- **Auswirkung:**
  - `ZERO` bestromt den Motor nicht. Beim ersten Schritt springt der Rotor um bis zu ±4 Halbschritte (0,35°) auf die Startphase.
  - Zusätzlich steckt das Getriebespiel ganz in der ersten Fahrt. Es kann deutlich größer sein und muss gemessen werden.
- **Korrektur ohne Code:** die Marke immer mit `JOG` in Rasterrichtung anfahren, zuletzt in kleinen Schritten, dann `ZERO`. Das behebt beides.
- **Ergänzung im Code:** in Zeile 188 `startSettling();` durch `startMove(0, 0);` ersetzen. Das beseitigt nur den Rotorsprung.

**2.3 `READY` und `DONE` bestätigen keine echte Bewegung**
- **Stelle:** [DrehtellerMotor.ino:74–93](DrehtellerMotor/DrehtellerMotor.ino:74)
- **Auslöser:** Motornetzteil aus, Stecker lose oder Teller blockiert.
- **Auswirkung:** Der Sketch meldet trotzdem eine vollständige Runde.
- **Korrektur:** im Plan festhalten: „`READY` heißt: Schritte ausgegeben und Pause abgelaufen.“ Die Startmarke nach jeder Runde prüfen.

**2.4 Der Ablauf für drei Runden fehlt**
- **Stelle:** [DrehtellerMotor.ino:192](DrehtellerMotor/DrehtellerMotor.ino:192), [Plan Zeile 46](Motorsteuerung-Plan.md:46)
- **Auslöser:** `RUN` nach `DONE` ergibt `ERR ZERO`.
- **Auswirkung:** Wer vor dem neuen `ZERO` nachjustiert, löscht die Abweichung, die er messen will.
- **Korrektur:** im Plan ergänzen: zwischen den Runden nur `ZERO`, nicht nachjustieren.

**2.5 Abgeschaltete Spulen unter Last**
- **Stelle:** [DrehtellerMotor.ino:52–56](DrehtellerMotor/DrehtellerMotor.ino:52)
- **Auslöser:** außermittige Last oder Berührung in der Pause.
- **Auswirkung:** Der Teller kann sich im Getriebespiel bewegen. Verdreht sich der Rotor um mehr als 4 Halbschritte, rastet er versetzt ein, typisch um 8 Halbschritte (0,7°).
- **Korrektur:** erst messen (Abnahme, Schritt 4). Die Spulen nur bei sichtbarer Bewegung in der Pause bestromt lassen, denn das erwärmt den Motor.

## 3. Optional verbessern

| Thema | Stelle | Auslöser und Auswirkung | Kleinste Korrektur |
| --- | --- | --- | --- |
| Missverständlicher Fehler | [Zeile 193](DrehtellerMotor/DrehtellerMotor.ino:193) | `NEXT` ohne Nullung meldet `ERR ZERO`; das klingt, als sei `ZERO` fehlgeschlagen | `ERR NEED ZERO` |
| Fehlende Quittung | [Zeile 184–197](DrehtellerMotor/DrehtellerMotor.ino:184) | Nach `ZERO` kommt 1 s, nach `NEXT`/`RUN` etwa 1,9 s keine Antwort; nur `JOG` quittiert | `OK ZERO`, `OK NEXT`, `OK RUN` |
| `INDEX` in der Pause | [Zeile 128](DrehtellerMotor/DrehtellerMotor.ino:128) | Nach der Fahrt zu Position 1 steht dort noch `STEPS=171 INDEX=0`; laut Plan korrekt, aber leicht falsch zu lesen | Im Plan erklären oder `TARGET=` ergänzen |
| Sehr große `JOG`-Werte | [Zeile 160](DrehtellerMotor/DrehtellerMotor.ino:160) | `JOG 4294967295` wird angenommen; ein Tippfehler fährt bis `STOP` | Auf z. B. 10 Umdrehungen begrenzen |
| Befehle im Block | [Zeile 179](DrehtellerMotor/DrehtellerMotor.ino:179) | `ZERO` und `NEXT` direkt hintereinander: `NEXT` wird mit `ERR BUSY` verworfen | Im Plan: auf `READY` warten |

Weiteren Umbau empfehle ich für diese Phase nicht.

## Antworten zu den Prüffragen

- **Reset:** Das Öffnen des seriellen Monitors startet den Nano normalerweise neu. Die Position ist dann verloren; Befehle erst nach `BOOT` senden.
- **Letzter Rasterschritt:** Er meldet `DONE`, danach zeigt `STATUS` `INDEX=24`. Das ist wieder die Startmarke.
- **Rechnung 4096/24:** 16 Fahrten mit 171 und 8 mit 170 Halbschritten ergeben genau 4096. Rundungsfehler summieren sich nicht. Ein gerundeter Wert `S` kostet höchstens 0,044° pro Runde.
- **Schritttakt:** Verspätete Schritte werden nicht nachgeholt, zu kurze Intervalle entstehen also nicht. Das erste und das letzte Intervall sind vollständig.
- **Verdrahtung:** Sketch, Plan und Schaltbild stimmen überein, auch bei der gemeinsamen Masse. Plus des Motornetzteils gehört nur an den ULN2003, nicht an den 5-V-Pin des Nano.
- **Versorgung (typische Werte):** Der 5-V-Motor zieht etwa 0,2 A. Ein 5-V-Netzteil ab 0,5 A reicht, 1 A gibt Reserve.
- **Geschwindigkeit:** 5 ms ergeben etwa 20 s pro Umdrehung und sind ein vorsichtiger Startwert. 1 s Beruhigung ist plausibel, aber erst mit Last zu beurteilen.

## Ausgeführte Tests

Die Projektdateien sind unverändert.

| Test | Ergebnis |
| --- | --- |
| AVR-Build beider Sketche (Core 1.8.8, avr-gcc 7.3.0, `-Wall -Wextra`) | Keine Warnungen. Hauptsketch: 5108 Byte Flash, 311 Byte statischer RAM |
| 24 × `NEXT` und ganze `RUN`-Runde | Alle Ziele exakt, Runde 44,6 s, Intervalle 5,008–5,020 ms |
| `STOP` in Fahrt und Pause | Spulen in Fahrt nach 0,5 ms aus, danach kein `READY` |
| 8 × `STATUS` und `STOP` als Block | `STOP` nach 12,6 ms, längstes Intervall 5,6 ms |
| Dauerflut mit `STATUS` | Intervalle bis 7,5 ms, Zeichen gehen verloren, auch `STOP`. Nur für spätere PC-Skripte relevant |
| Überlauf von `micros()` und `millis()` | Bestanden |
| Positionsformel, rund 20 Mio. Ziele mit anderen Einstellungen | Kein Fehler, Abweichung höchstens 0,5 Halbschritte |
| Korrekturen 1.1 und 2.2 an einer Kopie | Wirken wie beschrieben, 52 Byte mehr Flash |

**Grenzen:** Die Simulation lief auf dem PC mit angenommenen Laufzeiten, nicht auf einem AVR. Getriebewert und Stromaufnahme sind typische Angaben. Drehmoment, Spiel, Erwärmung und Schrittverluste zeigt erst der Aufbau.

## Ablauf am Tisch (ohne Teller)

1. Aufdruck des Motors prüfen und stromlos nach Schaltbild verdrahten.
2. `NanoMotorTest` laden, dann die Motorversorgung einschalten. **Bestanden:** gleichmäßige Vierteldrehung hin und zurück, alle vier LEDs am Treiber aktiv. Brummt der Motor nur, die Reihenfolge IN1–IN4 prüfen.
3. Motorversorgung aus, Hauptsketch laden, Monitor auf 115200 Baud und „Neue Zeile“ stellen. **Bestanden:** `BOOT` erscheint, `STATUS` antwortet, `NEXT` wird abgewiesen.
4. Motorversorgung ein. **Bestanden:** Der Motor bleibt stehen.
5. `JOG 100`, `ZERO`, `NEXT` senden. **Bestanden:** `JOG DONE`, `READY 0`, `READY 1`, jeweils mit sichtbarer Bewegung bei `JOG` und `NEXT`.
6. `RUN` senden und je einmal in Fahrt und Pause mit `STOP` abbrechen. **Bestanden:** sofortiger Halt, danach verlangt `NEXT` ein neues `ZERO`.

## Abnahme am montierten Teller

1. **Nullen:** Marke mit `JOG` in Rasterrichtung anfahren, dann `ZERO`.
2. **Kalibrieren:** `JOG 20300` (knapp fünf Runden, etwa 100 s), dann mit kleinen `JOG` bis zur Marke. `STEPS` durch 5 teilen. Zweimal messen; die Ergebnisse sollten höchstens etwa 5 Halbschritte auseinanderliegen. Wert eintragen und neu laden. Bei einer Übersetzung zwischen Motor und Teller die `JOG`-Werte anpassen.
3. **Drei Runden mit typischer Last:** nullen, dann dreimal `RUN` bis `DONE`, dazwischen nur `ZERO`. **Bestanden:** Abweichung an der Startmarke jeweils höchstens 1°. Wächst sie gleichmäßig, stimmt eher `S` nicht; springt sie, sind es eher Schrittverluste.
4. **Pause beobachten:** Last außermittig auflegen. **Bestanden:** keine sichtbare Bewegung nach dem Abschalten der Spulen.
5. **Reset während der Fahrt:** **Bestanden:** Der Teller stoppt, `BOOT` erscheint, und er steht bis zum nächsten gültigen Bewegungsbefehl.