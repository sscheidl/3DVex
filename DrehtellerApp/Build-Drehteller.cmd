@echo off
rem Baut die portable Drehteller.exe (Python, Tk, pyserial, comtypes und Pillow eingebettet).
rem Voraussetzungen: Python 3 x64 mit Tk im PATH, dazu pyserial, comtypes, pillow und pyinstaller.
rem Alle Zwischendateien liegen in .build und werden am Ende entfernt.
setlocal
cd /d "%~dp0"

python -c "import PyInstaller, serial, comtypes, PIL, tkinter" 2>nul
if errorlevel 1 (
    echo Voraussetzungen fehlen. Bitte ausfuehren: python -m pip install pyserial comtypes pillow pyinstaller
    goto :fail
)

if exist .build rmdir /s /q .build
set "PYINSTALLER_CONFIG_DIR=%~dp0.build\config"

python -B -m PyInstaller --noconfirm --clean --onefile --windowed --name Drehteller ^
    --exclude-module numpy --exclude-module requests ^
    --distpath .build\dist --workpath .build\work --specpath .build drehteller.py
if errorlevel 1 goto :fail

move /y .build\dist\Drehteller.exe Drehteller.exe >nul
if errorlevel 1 (
    echo Drehteller.exe konnte nicht ersetzt werden. Laeuft die App noch?
    goto :fail
)

rmdir /s /q .build
echo Fertig: %~dp0Drehteller.exe
exit /b 0

:fail
if exist .build rmdir /s /q .build
echo Build fehlgeschlagen.
exit /b 1
