# Review report: turntable motor control

## Verdict

**The setup is ready for the bench test; there is no blocker in the code.** Step sequence, position calculation, timing and states match the plan. Before switching on, you only need to confirm the motor voltage from the label (5 V or 12 V).

Before using the main sketch I recommend one small fix: `STOP` only works when spelled exactly. For the load test, zeroing and calibration matter most. With the initial value of 4096, many 28BYJ-48 motors will show an error of around 1.8° per revolution, without any step loss at all.

## 1. Fix before the bench test

**1.1 `STOP` is not recognised with small deviations**
- **Location:** [DrehtellerMotor.ino:171](DrehtellerMotor/DrehtellerMotor.ino:171) and [lines 203–225](DrehtellerMotor/DrehtellerMotor.ino:203)
- **Trigger:** `stop`, `Stop`, or `STOP` with a leading or trailing space, while the motor is moving.
- **Effect:** The reply is `ERR BUSY`, and the motor keeps moving.
- **Fix:** in `readSerial()`, force upper case and strip spaces at the edges:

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
// ... and when reading:
    } else if (!discardLine && (commandLength > 0 || character != ' ')) {
      commandLine[commandLength++] = toupper(character);
```

**1.2 Without a line ending the sketch reacts to nothing**
- **Location:** [DrehtellerMotor.ino:207](DrehtellerMotor/DrehtellerMotor.ino:207), not mentioned in the plan
- **Trigger:** The serial monitor is set to "No line ending".
- **Effect:** `STOP` has no effect. The rest stays in the buffer and also corrupts the next command; in the simulation only the third `STOP` took effect.
- **Fix:** add "115200 baud, line ending: Newline" to the plan. Before every test, `STATUS` must answer before the motor supply is switched on.

**1.3 The bench-test sketch starts moving on its own**
- **Location:** [NanoMotorTest.ino:36–47](NanoMotorTest/NanoMotorTest.ino:36)
- **Trigger:** Power-on, reset, or opening the serial monitor.
- **Effect:** The motor starts after about 1 s and swings back and forth endlessly. It can only be stopped via the motor supply.
- **Fix:** note in the plan: use only without the platter, and load the main sketch before coupling the platter.

## 2. Clarify before the load test

**2.1 4096 probably does not match the gearbox**
- **Location:** [DrehtellerMotor.ino:17](DrehtellerMotor/DrehtellerMotor.ino:17), [plan line 16](Motorsteuerung-Plan.md:16)
- **Trigger:** Many 28BYJ-48 motors are geared at about 63.684:1 instead of 64:1. That gives roughly **4076** half steps per revolution.
- **Effect:** With 4096 the platter travels about 1.8° too far per revolution and misses the 1° target. This easily looks like step loss.
- **Fix:** calibrate first, then run the acceptance test. Over five revolutions the two variants are separated by a clearly visible difference of about 9°.

**2.2 The zero position is not mechanically unambiguous**
- **Location:** `ZERO` in [DrehtellerMotor.ino:184–188](DrehtellerMotor/DrehtellerMotor.ino:184), [plan line 23](Motorsteuerung-Plan.md:23)
- **Trigger:** Align the platter by hand and send `ZERO` directly after power-on.
- **Effect:**
  - `ZERO` does not energise the motor. On the first step the rotor jumps by up to ±4 half steps (0.35°) to the start phase.
  - In addition, the entire gear backlash ends up in the first move. It can be considerably larger and has to be measured.
- **Fix without code:** always approach the mark with `JOG` in the grid direction, finishing in small steps, then `ZERO`. This solves both.
- **Addition in code:** in line 188, replace `startSettling();` with `startMove(0, 0);`. This only removes the rotor jump.

**2.3 `READY` and `DONE` do not confirm real movement**
- **Location:** [DrehtellerMotor.ino:74–93](DrehtellerMotor/DrehtellerMotor.ino:74)
- **Trigger:** Motor power supply off, connector loose, or platter blocked.
- **Effect:** The sketch still reports a complete revolution.
- **Fix:** state in the plan: "`READY` means: steps issued and pause elapsed." Check the start mark after every revolution.

**2.4 The procedure for three revolutions is missing**
- **Location:** [DrehtellerMotor.ino:192](DrehtellerMotor/DrehtellerMotor.ino:192), [plan line 46](Motorsteuerung-Plan.md:46)
- **Trigger:** `RUN` after `DONE` yields `ERR ZERO`.
- **Effect:** Anyone who readjusts before the new `ZERO` erases the deviation they want to measure.
- **Fix:** add to the plan: between revolutions only `ZERO`, no readjusting.

**2.5 De-energised coils under load**
- **Location:** [DrehtellerMotor.ino:52–56](DrehtellerMotor/DrehtellerMotor.ino:52)
- **Trigger:** off-centre load or touching the platter during the pause.
- **Effect:** The platter can move within the gear backlash. If the rotor is twisted by more than 4 half steps, it locks in offset, typically by 8 half steps (0.7°).
- **Fix:** measure first (acceptance, step 4). Keep the coils energised during the pause only if movement is visible, because this heats the motor.

## 3. Optional improvements

| Topic | Location | Trigger and effect | Smallest fix |
| --- | --- | --- | --- |
| Misleading error | [line 193](DrehtellerMotor/DrehtellerMotor.ino:193) | `NEXT` without zeroing reports `ERR ZERO`; that sounds as if `ZERO` had failed | `ERR NEED ZERO` |
| Missing acknowledgement | [lines 184–197](DrehtellerMotor/DrehtellerMotor.ino:184) | After `ZERO` there is no reply for 1 s, after `NEXT`/`RUN` for about 1.9 s; only `JOG` acknowledges | `OK ZERO`, `OK NEXT`, `OK RUN` |
| `INDEX` during the pause | [line 128](DrehtellerMotor/DrehtellerMotor.ino:128) | After the move to position 1 it still shows `STEPS=171 INDEX=0`; correct according to the plan, but easy to misread | Explain in the plan or add `TARGET=` |
| Very large `JOG` values | [line 160](DrehtellerMotor/DrehtellerMotor.ino:160) | `JOG 4294967295` is accepted; a typo runs until `STOP` | Limit to e.g. 10 revolutions |
| Commands sent as a block | [line 179](DrehtellerMotor/DrehtellerMotor.ino:179) | `ZERO` and `NEXT` in direct succession: `NEXT` is discarded with `ERR BUSY` | In the plan: wait for `READY` |

I do not recommend any further rework for this phase.

## Answers to the review questions

- **Reset:** Opening the serial monitor normally restarts the Nano. The position is then lost; send commands only after `BOOT`.
- **Last grid step:** It reports `DONE`, after which `STATUS` shows `INDEX=24`. That is the start mark again.
- **Calculation 4096/24:** 16 moves of 171 and 8 moves of 170 half steps add up to exactly 4096. Rounding errors do not accumulate. A rounded value `S` costs at most 0.044° per revolution.
- **Step timing:** Late steps are not made up, so intervals that are too short do not occur. The first and the last interval are complete.
- **Wiring:** Sketch, plan and wiring diagram agree, including the common ground. The positive of the motor power supply belongs only on the ULN2003, not on the Nano's 5 V pin.
- **Supply (typical values):** The 5 V motor draws about 0.2 A. A 5 V supply of 0.5 A or more is sufficient; 1 A gives headroom.
- **Speed:** 5 ms gives about 20 s per revolution and is a cautious starting value. 1 s of settling is plausible, but can only be judged under load.

## Tests performed

The project files are unchanged.

| Test | Result |
| --- | --- |
| AVR build of both sketches (core 1.8.8, avr-gcc 7.3.0, `-Wall -Wextra`) | No warnings. Main sketch: 5108 bytes flash, 311 bytes static RAM |
| 24 × `NEXT` and a full `RUN` revolution | All targets exact, revolution 44.6 s, intervals 5.008–5.020 ms |
| `STOP` during move and pause | Coils off 0.5 ms into a move, no `READY` afterwards |
| 8 × `STATUS` and `STOP` as a block | `STOP` after 12.6 ms, longest interval 5.6 ms |
| Continuous flood of `STATUS` | Intervals up to 7.5 ms, characters are lost, including `STOP`. Only relevant for later PC scripts |
| Overflow of `micros()` and `millis()` | Passed |
| Position formula, about 20 million targets with other settings | No error, deviation at most 0.5 half steps |
| Fixes 1.1 and 2.2 on a copy | Work as described, 52 bytes more flash |

**Limits:** The simulation ran on the PC with assumed execution times, not on an AVR. Gear ratio and current draw are typical figures. Torque, backlash, heating and step loss will only show on the actual setup.

## Procedure on the bench (without platter)

1. Check the motor label and wire everything up, unpowered, according to the wiring diagram.
2. Load `NanoMotorTest`, then switch on the motor supply. **Passed:** smooth quarter turn there and back, all four LEDs on the driver active. If the motor only hums, check the order of IN1–IN4.
3. Motor supply off, load the main sketch, set the monitor to 115200 baud and "Newline". **Passed:** `BOOT` appears, `STATUS` answers, `NEXT` is rejected.
4. Motor supply on. **Passed:** The motor stays still.
5. Send `JOG 100`, `ZERO`, `NEXT`. **Passed:** `JOG DONE`, `READY 0`, `READY 1`, each with visible movement for `JOG` and `NEXT`.
6. Send `RUN` and abort with `STOP` once during a move and once during a pause. **Passed:** immediate halt, after which `NEXT` requires a new `ZERO`.

## Acceptance on the mounted platter

1. **Zeroing:** approach the mark with `JOG` in the grid direction, then `ZERO`.
2. **Calibration:** `JOG 20300` (just under five revolutions, about 100 s), then small `JOG` moves up to the mark. Divide `STEPS` by 5. Measure twice; the results should differ by no more than about 5 half steps. Enter the value and upload again. If there is a gear ratio between motor and platter, adjust the `JOG` values.
3. **Three revolutions with a typical load:** zero, then `RUN` three times until `DONE`, with only `ZERO` in between. **Passed:** deviation at the start mark at most 1° each time. If it grows evenly, `S` is more likely wrong; if it jumps, step loss is more likely.
4. **Observe the pause:** place the load off-centre. **Passed:** no visible movement after the coils are switched off.
5. **Reset during a move:** **Passed:** The platter stops, `BOOT` appears, and it stays still until the next valid movement command.
