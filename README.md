# Scan-Ninja 3D

A motorised turntable for photogrammetry that triggers a Sony RX100 IV at every grid position. An Arduino Nano turns the table with a 28BYJ-48 stepper motor. The Windows app **Scan-Ninja 3D** controls table and camera and pulls the pictures onto the PC via USB.

Status: early prototype. The workflow works on the desk. The findings of an independent review ([Codex-Pruefbericht-Kamera.md](Codex-Pruefbericht-Kamera.md)) are incorporated and tested with mock devices. The test with the real camera is still pending.

## Idea

1. Put the object on the table and zero the table at the start mark.
2. The app takes a picture, moves to the next position, waits until the table has settled and shoots again. With 24 positions you get 24 photos, 15° apart.
3. The camera is connected to the PC via USB in "PC Remote" mode. Every picture goes straight into a series folder and can be loaded into photogrammetry software.

## Setup

| Part | Description |
| --- | --- |
| Turntable | 3D-printed table with a 28BYJ-48 and a ULN2003 driver |
| Controller | AZ-Delivery Nano V3 (ATmega328P, CH340), D2 to D5 on IN1 to IN4 |
| Camera | Sony DSC-RX100M4 via USB, alternatively over the camera's Wi-Fi |
| PC | Windows 10 or 11, x64 |

## Contents

| Folder or file | Contents |
| --- | --- |
| [Scan-Ninja-3D/](Scan-Ninja-3D/) | Windows app in Python with Tk. Usage, building the EXE and the checks it passed are in its [README](Scan-Ninja-3D/README.md). |
| [DrehtellerMotor/](DrehtellerMotor/) | Firmware of the Nano with its serial protocol (version 2, 115200 baud) |
| [NanoMotorTest/](NanoMotorTest/) | Bench test for the motor and the Nano–ULN2003 wiring diagram |
| [NanoBlink/](NanoBlink/) | Blink sketch for the first start-up of the Nano |
| [Motorsteuerung-Plan.md](Motorsteuerung-Plan.md) | Target behaviour, commands, calibration and acceptance of the motor control |
| [Nano-Testprotokoll.md](Nano-Testprotokoll.md) | Start-up, calibration run (4113 half steps per revolution) and grid run |
| `Pruefauftrag-*.md`, `*-Pruefbericht-*.md` | Review briefs for AI assistants and their reports |

The ready-made `Scan-Ninja-3D.exe` is available under [Releases](../../releases). It contains Python and all libraries.

## Camera via USB

The RX100 IV offers no standard command for releasing the shutter via USB. The app therefore sends Sony's vendor-specific PTP commands through the Windows interface for portable devices. No extra driver is needed. Measured on the camera:

- Shutter release and focusing use command 9207 with the properties D2C1 and D2C2.
- The picture is fetched as object 0xFFFFC001. With RAW + JPG there are two objects, one after the other.
- The file format can be set directly. ISO, aperture and shutter speed can only be changed in single steps in M mode.

The details are in [Scan-Ninja-3D/sony_usb.py](Scan-Ninja-3D/sony_usb.py).

## Sources

Third-party material is not part of the repository.

- Kit and idea of the table: [Arduino Drehteller mit gedruckten Teilen, Roboter-Bausatz.de](https://www.roboter-bausatz.de/c/projekte/arduino-elektronik/arduino-drehteller-mit-gedruckten-teilen/)
- Print model: [Simple Programmable Turntable for 3D Scanning (Photogrammetry), Thingiverse 4093452](https://www.thingiverse.com/thing:4093452)
- Wi-Fi control: Sony Camera Remote API beta, API reference v2.40
- Examples for the Camera Remote API: [diederikfeilzer/SONY-DSC-RX100-remote-control](https://github.com/diederikfeilzer/SONY-DSC-RX100-remote-control) and the Python package `sonypy`
- The command sequence for USB remote control follows the Sony part of libgphoto2 and was verified by measurements on the camera.

## Licence and trademarks

The code is released under the [MIT License](LICENSE).

Scan-Ninja 3D is an independent open-source project and is not affiliated with, endorsed by or supported by Sony. Sony, Arduino and Windows are trademarks of their respective owners and are named here only to describe compatibility. The USB control relies on vendor-specific commands that Sony does not document for this camera. It was tested with a single DSC-RX100M4, so use it at your own risk.
