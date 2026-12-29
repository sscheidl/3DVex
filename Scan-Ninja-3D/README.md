# Scan-Ninja 3D for Windows

Start `Scan-Ninja-3D.exe` with a double click. The EXE is portable (Windows x64) and contains Python, Tk, `pyserial`, `comtypes`, `pillow` and `numpy`. The target PC only needs the CH340 driver for the Nano. The first start takes a few seconds because the EXE unpacks itself into a temporary folder.

Alternatively [Start-Scan-Ninja.cmd](Start-Scan-Ninja.cmd) starts the Python version. It needs Python 3 with Tk, `pyserial`, `comtypes`, `pillow` and `numpy` (`python -m pip install pyserial comtypes pillow numpy`).

## Options and help

The header has two buttons:

- **Options** switches the language (Deutsch, English) and the colour scheme (light, dark). Both apply immediately and are remembered.
- **Help** shows the version, a short description, a quick guide, the developer with a link to the repository and the MIT licence. The logo at the top is `assets/hero.png`. As long as that file is missing, the app icon is shown instead.

The labels below are the English ones. The German interface is the default.

## Usage

1. Plug in the Nano via USB, choose the COM port and click **Connect**. **Scan ports** refreshes the list. If there is exactly one CH340, its port is preselected. When connecting, the app checks that the matching [turntable sketch](../DrehtellerMotor/DrehtellerMotor.ino) answers.
2. Choose mode and direction. If the actual direction of the table is reversed, tick **Swap direction mapping**.
3. For **Grid run** or **Next position** enter the number of grid positions between 2 and 360. Align the table with the start mark and click **Set zero**. This also sends grid size and direction to the Nano. After changing direction or grid, zero again before the next grid run.
4. **Start** runs the chosen move. **Half steps** and **Revolutions** use the whole number entered. One revolution equals the measured value of 4113 half steps. **Continuous** turns until **Stop**. The Nano also ends a continuous run if it receives no status request for about 1.8 seconds.
5. **Stop** aborts the move and switches the coils off. For a new grid run, zero again at the start mark. The position display computes the angle from the steps sent. The build has no position sensor.

The serial monitor and the app use the same COM port. Close the serial monitor before connecting with the app. For a firmware upload in the Arduino IDE disconnect the app first and select **ATmega328P (Old Bootloader)** as the processor.

## Camera (Sony RX100 IV)

The app controls the camera either via USB or over the camera's Wi-Fi. **Connect camera** looks for USB first and then for Wi-Fi. The Nano stays connected via USB in both cases.

### Via USB (recommended)

1. On the camera choose **MENU → Setup → USB Connection → PC Remote** and plug the camera in via USB. Windows registers it as `DSC-RX100M4`. No extra driver is needed.
2. Click **Connect camera** in the app. The status line shows `Camera: DSC-RX100M4 (USB)`.
3. **Focus** half-presses the shutter button for 1.5 seconds. **Shoot** takes a test picture.

The camera hands every picture straight to the PC. The app saves single photos as `Foto-<date>-<time>` and series in a subfolder `Scan-<date>-<time>` as `foto-001` and so on.

- **Target folder …** sets where the pictures go. The default is `Pictures\Drehteller`.
- **File format** sets the camera to JPG (extra fine), RAW or RAW + JPG. With RAW + JPG a `.jpg` and an `.arw` with the same name lie next to each other.
- **ISO**, **Aperture** and **Shutter speed** show the camera's values and change them. The mode dial has to be on **M** for this (in A and S only part of them can be changed). Via USB the camera only accepts single steps, so the app steps towards the chosen value. That takes about 0.8 seconds per third of a stop. If the lens does not allow a value, the camera stops at the limit and the app shows the value reached.
- The **Last photo** area shows the most recent picture, for RAW the preview embedded in the file.

The app stores target folder, file format, language, colour scheme and the mask option in `%APPDATA%\Drehteller\einstellungen.json`.

### Over Wi-Fi

1. Start remote control on the camera: **MENU → Application → Smart Remote Embedded** (on some firmware versions **Ctrl with Smartphone**). The camera then shows the Wi-Fi name (`DIRECT-…:DSC-RX100M4`) and the password.
2. Connect the PC to this Wi-Fi. The internet is not reachable over Wi-Fi during that time.
3. Click **Connect camera** in the app. The app looks for the camera via SSDP and otherwise tries the usual addresses `192.168.122.1:8080` and `10.0.0.1:10000`. Here the photos stay on the memory card. Target folder, file format and preview only work via USB.

### Shooting a series

1. **Shoot at every position during a grid run** is ticked by default. Set zero and click **Start**.
2. The app shoots at the start position, moves to the next position with `NEXT`, waits for `READY` (the Nano lets the table settle for 1 second first) and shoots again. With 24 positions you get 24 photos, and afterwards the table is back at the start mark.
3. If the camera reports an error, the run pauses at the current position. **Start** resumes there. **Stop** aborts.

Before each photo the app half-presses the shutter button. With autofocus the camera therefore refocuses at every position. For even series focus once and then set manual focus, fixed exposure and fixed white balance on the camera.

### Masks for photogrammetry

Photogrammetry software needs a mask per photo that separates the object from table and background. The app creates these masks itself, without AI, because camera and background stand still and only the object turns:

1. All photos of a series are combined into a median picture. Where single photos differ from it, something moves. That is the zone of the object.
2. This zone is filled row by row from the background to its left and right. The result is a picture of the empty table.
3. Everything that differs from the empty table belongs to the object. Spots that are only a little darker but have the same colour count as shadow.

The mask is saved next to the photo as `<photo name>.mask.png` (for example `foto-001.jpg.mask.png`): object white, everything else black, same size as the photo. Existing masks with that name are replaced.

- **Create masks after a grid run** is ticked by default and starts the calculation when a series via USB is complete. It runs in the background and takes about 1.3 seconds per 17-megapixel photo.
- **Masks for folder …** creates the masks for an existing series folder.
- `Scan-Ninja-3D.exe --masken <folder>` does the same without a window.

Conditions and limits:

- Masks are only made from JPG. Use JPG or RAW + JPG.
- Camera, lighting and exposure must not change during the series. Use manual exposure and fixed white balance.
- An object that looks the same from every direction (a plain vase) shows no movement. For such objects take a photo of the empty table with the same settings and put it into the series folder as `leerbild.jpg`. It then replaces steps 1 and 2.
- An object in the colour of the table or background cannot be separated where they touch. A background that contrasts with the object helps.

For diagnosis without a window, `Scan-Ninja-3D.exe --kameratest <folder>` writes a test photo and the file `kameratest.txt` into the given folder.

## Files

| File | Contents |
| --- | --- |
| [drehteller.py](drehteller.py) | The app: window, turntable control, series logic, options and help |
| [texte.py](texte.py) | Interface texts. German is the source, the English translation sits next to it |
| [sony_usb.py](sony_usb.py) | Camera via USB. Sends Sony's PTP commands through the Windows interface for portable devices, needs `comtypes` |
| [sony.py](sony.py) | Camera over Wi-Fi, standard library only |
| [masken.py](masken.py) | Masks for a photo series, needs `numpy` |
| [icon.py](icon.py) | Draws the app icon into `assets/` (`python -B icon.py`) |
| [tests.py](tests.py) | Tests with mock camera and mock Nano (`python -B tests.py`) |

The version number is `VERSION` in `drehteller.py`.

## Building the EXE

Requirements on the build PC: Windows x64, Python 3 x64 with Tk in `PATH`, plus `pyserial`, `comtypes`, `pillow`, `numpy` and `pyinstaller` (`python -m pip install pyserial comtypes pillow numpy pyinstaller`). Built with Python 3.12.10, Tk 8.6, pyserial 3.5, comtypes 1.5.1, Pillow 12.3.0, numpy 2.0.2 and PyInstaller 6.19.0.

Run it with a double click on [Build-Scan-Ninja.cmd](Build-Scan-Ninja.cmd) or from any directory:

```powershell
& "Scan-Ninja-3D\Build-Scan-Ninja.cmd"
```

The script turns `drehteller.py` into a single windowed EXE (`--onefile --windowed`) with the app icon and the `assets` folder embedded, and puts it next to the script as `Scan-Ninja-3D.exe`. Intermediate files and the PyInstaller cache live in `Scan-Ninja-3D\.build` during the build and are deleted at the end, also after an error. Close the running app before building, otherwise the EXE cannot be replaced.

## Checks

### Version 0.3.0 on 2026-12-29 (masks)

- **Real series:** 24 photos of a small blue figure on the white turntable (5472 × 3080). The masks were compared with a set of good reference masks for the same photos: 96 % overlap on average, 94 % at worst. The table is excluded in all 24 masks. The differences are a rim of one to two pixels and one spot where the reference had a hole in the figure. The automatic masks of the photogrammetry software had included the table in every photo.
- **Time:** 31 seconds for the 24 photos.
- **Tests:** 19 tests, all passed. The three new ones use painted series: object in front of table, backdrop fold and shadow, an object that looks the same from every side with and without `leerbild.jpg`, an empty folder, and the background job in the app.
- **Not checked:** masks straight after a grid run with the real camera, other objects (pale, glossy, transparent), and whether the photogrammetry software gets a better model from these masks.

### Version 0.2.0 on 2026-12-29

Checked without Nano and without camera:

- **Tests:** `python -B tests.py`, 16 tests with mock camera and mock Nano, all passed. The new test switches to English and the dark scheme, runs a grid run with English labels and checks that the choice is saved and loaded.
- **Window:** Main window in light/German and dark/English, the options window and the help window in both languages checked by screenshot.
- **Not checked:** everything on the real turntable and the real camera with this version.

### Earlier checks on 2026-12-28

The app was still called "Drehteller-Steuerung" and the EXE `Drehteller.exe`.

- **Build and start:** The EXE started from a directory outside the project and showed the window with port selection, all controls and the position graphic.
- **Port detection:** Without a Nano the selection stays empty. With the Nano plugged in the EXE preselected `COM8 · USB-SERIAL CH340 (COM8)`.
- **Connection test:** The EXE connected to COM8 and showed "COM8 · Bereit". The Nano answered `INFO` (protocol 2) and `STATUS IDLE`.
- **Wi-Fi module against a simulated camera** (local HTTP server following API reference v2.40): `startRecMode` is called when needed, `actTakePicture` is repeated on "Camera Not Ready" (40401) and switches to `awaitTakePicture` on "Still Capturing Not Finished" (40403). An unreachable camera gives an error message instead of a crash.
- **USB with the real DSC-RX100M4** in "PC Remote" mode: login, shutter release and fetching the picture work. A photo including the transfer of JPEG and RAW takes about 3 seconds. JPG, RAW and RAW + JPG were switched on the camera and the matching files arrived. In M mode ISO 160 → 400 → 125, aperture 2.5 → 5.6 → 2.5 and shutter speed 1/25 → 1/100 → 1/8 → 1/25 were set step by step and read back. Aperture 1.8 ended at the lens limit of 2.5 at the zoom in use.
- **App with a mock Nano:** connecting, a single photo and a grid run with 3 positions gave 3 JPEG and 3 RAW in the series folder.
- **Never checked so far:** move commands from the EXE with the real motor and camera together, the folder dialog, long shutter speeds, the Wi-Fi path with the real RX100 IV, whether the camera also writes to the memory card, and starting on a second PC without Python.

### Fixes after the Codex review on 2026-12-28

All ten findings from `Codex-Pruefbericht-Kamera.md` were addressed and tested with mock devices. The camera was not connected.

- **Pictures are kept:** Existing files are never replaced. A duplicate name gets a number. Every picture is first written completely into a helper file. The target folder is checked for write access before shooting.
- **No photo without a picture:** Incomplete transfers, empty or unknown picture data, unintelligible camera answers and a missing second picture with RAW + JPG are errors and pause the series. Over Wi-Fi only a confirmed shot counts.
- **Resuming a series:** The app remembers which grid positions have already been photographed. After a rejected move command **Start** only moves on. The file name gives the grid position (`foto-004` is position 4), and only saved photos are counted. **Set zero** and a new target folder start a new series.
- **No hangs:** Every camera call has a time limit. If the camera does not answer, the app says so and disconnects the camera. When closing, the window waits up to 30 seconds for the running shot.
- **Shooting and moving:** **Shoot** and **Focus** are locked while the table moves. No move starts during a shot, **Stop** stays available.
- **Settings:** A settings file with wrong values no longer prevents the start.
- **Still open on the real camera:** whether the size reported by the camera matches the transferred picture and whether ISO AUTO can be left via USB. So before the next series test a single photo and a short grid run with the camera.

## Next test with the Sony RX100 IV

The existing **Last photo** preview is enough for checking pictures. Next up is a short automatic series with the Sony via USB and the mounted turntable. Check that exactly one shot per grid position arrives in the series folder.

## Trademarks

Scan-Ninja 3D is an independent open-source project and is not affiliated with Sony. Sony, Arduino and Windows are trademarks of their respective owners.
