# Control software for the photogrammetry turntable

The first version positions the turntable on a uniform angular grid. It is operated via the serial monitor. A test run covers one complete revolution, and in single-step mode the Nano waits for the next command after each position.

## Starting point

- AZ-Delivery Nano V3 with ATmega328P and CH340. USB upload was verified with **Arduino Nano → ATmega328P (Old Bootloader)** on COM8.
- The [motor test](NanoMotorTest/NanoMotorTest.ino) contains the half-step sequence for the 28BYJ-48. Pins **D2, D3, D4 and D5** go to **IN1, IN2, IN3 and IN4** on the ULN2003. The [wiring diagram](NanoMotorTest/Schaltbild-Nano-ULN2003.svg) shows the variant with a separate motor power supply. A short motor rotation with USB power is documented in the [test log](Nano-Testprotokoll.md#short-motor-test-over-usb).
- The software counts the steps it has issued. A fixed pointer mark on the housing and a line on the platter are used for manual zeroing and for checking repeatability. Step loss has to be detected on the actual setup.

## Initial values

| Setting | Proposal for first commissioning |
| --- | --- |
| Grid | 24 positions per revolution, nominally 15° apart |
| Half steps per revolution | 4113 for the mounted platter, confirmed in the four-revolution test. |
| Time per half step | 5 ms for the first test with platter load |
| Settling time | 1000 ms after each move |
| Direction of rotation | Always approach the grid in the same direction so that gear backlash affects the positions as equally as possible. |

## Sequence and operation

After power-on, all four ULN2003 inputs are LOW. For a grid run, align the platter with the mark and set position 0 with `ZERO`. After each move the software switches the coils off and waits for the settling time. If the platter visibly shifts under load while doing so, holding with energised coils will be tested separately.

| Command | Behaviour |
| --- | --- |
| `JOG 100` | Issues 100 half steps in the grid direction. Used for aligning and calibrating. Clears the enable for the previous grid run. |
| `ZERO` | With the motor at standstill, sets the step counter and the grid index to zero. After the settling time the Nano reports `READY 0`. |
| `NEXT` | Moves to the next grid position. After the settling time, `READY 1` follows, for example. |
| `RUN` | Automatically moves to the remaining positions of the revolution with the same settling time. In this mode `READY` serves as a progress message. |
| `STOP` | Aborts the run and switches the coils off immediately, as soon as the command has been received and processed. Before the next grid run the platter is realigned and zeroed. |
| `STATUS` | Reports the state, the half steps issued since `ZERO`, and the last grid position reached, if valid. |

With 24 positions, points 0 to 23 are the working positions. The next move brings the platter back to the start mark and reports `DONE`.

Notes on operation:

- **Serial monitor.** Set 115200 baud and the line ending "Newline". Without a line ending no command is executed, not even `STOP`. Before switching on the motor supply, check that `STATUS` answers. Upper and lower case as well as leading and trailing spaces do not matter.
- **Approaching the mark.** Before `ZERO`, move the platter to the mark with `JOG` in the grid direction, finishing in small steps. `ZERO` does not compensate for gear backlash. After aligning by hand, the backlash ends up in the first move.
- **Check the mark after `READY 0`.** `ZERO` energises the motor for 5 ms and can move the platter by up to 0.35° in the process, especially directly after power-on. If the mark was approached with `JOG`, this jump normally does not occur.

## Implementation in the Arduino sketch

1. **Step output.** Take over the eight half-step patterns and the pin assignment from `NanoMotorTest.ino`. Service the motor and the commands continuously in `loop()`. Use `micros()` to check the time since the last step and issue at most one step per loop pass. Implement the settling pause by a time check as well. This keeps the Nano reachable for `STOP` and `STATUS` during a move or pause.
2. **Position calculation.** For grid index `k`, calculate the target position as `round(k × S / N)` in half steps. `S` is the calibrated number of half steps per platter revolution, `N` the number of positions. Calculate with 32-bit integers and move from the current step position to the target. With 4113 half steps and 24 positions this gives 15 moves of 171 and nine moves of 172 half steps. The last target value is exactly 4113.
3. **State and serial interface.** Distinguish between standstill, moving and settling. Enable a grid run only after `ZERO`. Reject movement commands during a move, answer invalid input with `ERR`, and limit the line buffer. A reset always starts at standstill and requires a new `ZERO`.

## Commissioning and acceptance

1. **Motor on the bench.** Using the existing motor test, observe a smooth quarter turn and return. Only then couple the platter.
2. **Measure steps per platter revolution.** With the platter mounted, align the mark, send `ZERO`, and move in the same direction over several complete revolutions. Add the final steps until the marks coincide with small `JOG` commands. Divide the total steps reported by `STATUS` by the number of revolutions and enter the rounded value as `S`.
3. **Check the grid under a typical load.** Run at least three complete 24-position revolutions. Log smooth movement, standstill at the positions, and the return to the start mark for each revolution. The first test target is a deviation of at most 1° at the start mark. Define the final limit after the build.
4. **Check operation.** Test `STOP` during a move and during the pause. `READY` should follow after every single move. `RUN` should stop with `DONE` after one revolution. After a reset the platter should stay still until the first valid movement command.
