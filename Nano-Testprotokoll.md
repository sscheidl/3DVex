# Commissioning the AZ-Delivery Nano V3

**Result.** The Nano can be programmed over USB. AVRDUDE fully verified the flash contents written. On the board, the recurring double blink of the built-in LED "L" (D13) was observed.

| Check | Result |
| --- | --- |
| USB detection under Windows | `USB-SERIAL CH340 (COM8)`, status "Started", USB ID `1A86:7523` |
| Serial access | In the Codex sandbox, PowerShell reported "Access to the path 'COM8' is denied". Outside the sandbox COM8 could be opened. The port was free during the successful upload. |
| Upload with the default profile `ATmega328P` | No synchronisation with the bootloader at 115200 baud (`resp=0x00`) |
| Upload with `ATmega328P (Old Bootloader)` | Successful at 57600 baud. AVRDUDE reported the device signature `1E 95 0F` and verified all 968 bytes written. |
| Sketch execution | LED "L" blinks briefly twice and repeats the pattern after a pause of about 1.55 seconds. Confirmed on the board. |

## Settings for the turntable

- Board **Arduino Nano**, processor **ATmega328P (Old Bootloader)**, upload via the CH340 port currently shown in Windows. In this test that was **COM8**. [Arduino help on processor selection](https://support.arduino.cc/hc/en-us/articles/4401874304274-Select-the-right-processor-for-Arduino-Nano)
- The [blink sketch](NanoBlink/NanoBlink.ino) was compiled with Arduino AVR Boards 1.8.8 and uploaded with AVRDUDE 8.0-arduino.1 via the existing bootloader. Fuse bits, bootloader and USBasp were left untouched.
- Still open are the check of the remaining pins and their solder joints, the calibration and load test on the turntable, and the synchronisation with the Sony RX100 IV.

## Short motor test over USB

The `DrehtellerMotor` sketch was uploaded on COM8. With the ULN2003 powered from the `5V` pin of the USB-powered Nano, the controller reported `JOG DONE` and then `IDLE` after each `JOG 256`. It was confirmed on the setup that the motor shaft turns a little and then stops again.

With the same supply, `JOG 4096` also ran to completion. The Nano reported `JOG DONE` and then `IDLE`. By observation, the shaft turned approximately once. Without a mark, the exact return to the starting position remained open.

## Motor test with the printed platter

With the light printed platter and still 5 V via the USB-powered Nano, `JOG 12288` ran to completion. The Nano remained reachable via COM8 during the roughly 62 seconds and confirmed all 12,288 half steps issued as well as the subsequent idle state. By observation, the platter turned continuously and evenly, with a slightly perceptible step structure. The exact return to the start position and the repeatability of the angular grid remain to be measured.

## Calibration run over four revolutions

With the printed platter and USB power, `JOG 16452` ran to completion, corresponding to four revolutions of 4113 half steps each. The Nano remained reachable via COM8 and reported `JOG DONE` and `IDLE` at the end. The platter started about 2 mm before the mark and ended almost exactly aligned with it. The observed change was therefore about 2 mm over four revolutions, on average about 0.5 mm per revolution in the direction of travel. With an estimated 3 mm of mechanical play in each direction, the accuracy was confirmed as sufficient for the application. The sketch now uses 4113 half steps per revolution. The upload on COM8 is verified, and `STATUS` confirmed the idle state. The repeatability at the individual grid positions remains to be checked.

## Grid run and Windows app

In the grid run with 24 positions, the Nano reported `READY 0` to `READY 23` and `DONE` at a total of 4113 half steps. The platter then stood about 1–2 mm past the start mark.

The sketch extended for the [Windows app](Scan-Ninja-3D/README.md) was uploaded on COM8 and verified in flash. The app detected COM8 automatically and read protocol version, 4113 half steps, 24 default positions and idle state from the real Nano. Direction changes, grid sizes, continuous run with connection monitoring, and stop were checked in simulation. The movement test via the app on the mounted platter is still pending.
