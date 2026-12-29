# Task for Claude – Windows EXE of the turntable controller

> Note on names: this task was written when the app folder was called `DrehtellerApp` and the EXE `Drehteller.exe`. Paths and links below use the current names (`Scan-Ninja-3D`, `Scan-Ninja-3D.exe`, `Start-Scan-Ninja.cmd`).

In the local project folder **3D Scanner**, create a portable Windows EXE from the existing turntable app. The finished file should be located at `Scan-Ninja-3D\Scan-Ninja-3D.exe` and start as a window on Windows x64 with a double click. Python, Tk and `pyserial` should be included in the EXE so that no separate Python installation is needed on the target machine. Use PyInstaller, for example.

## Local input files

- [Scan-Ninja-3D/drehteller.py](Scan-Ninja-3D/drehteller.py) is the entry point. Installed on the development machine are Python 3.12.10, Tk 8.6 and `pyserial` 3.5.
- [Scan-Ninja-3D/Start-Scan-Ninja.cmd](Scan-Ninja-3D/Start-Scan-Ninja.cmd) starts the Python version.
- [Scan-Ninja-3D/README.md](Scan-Ninja-3D/README.md) describes how to operate the app.
- [DrehtellerMotor/DrehtellerMotor.ino](DrehtellerMotor/DrehtellerMotor.ino) contains the matching Nano firmware. The Nano is already running protocol version 2 with 4113 half steps per revolution.

## Acceptance

1. Start the EXE from a different working directory. The app window, the controls and the position graphic should appear.
2. Check **Scan ports**. If the project Nano is connected and the port is free, the app should detect the CH340 on COM8. During the connection test, query only device information and idle state.
3. Place a small, reusable build script next to the EXE. Document the build prerequisites, the exact invocation and the checks that were actually passed. Keep temporary build files in the app subfolder and clean them up after the build.

The task concerns the packaging of the existing Windows app. The Arduino project serves as a reference for the connection test. The Sony integration is planned as a later extension.
