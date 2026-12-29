@echo off
rem Builds the portable Scan-Ninja-3D.exe (Python, Tk, pyserial, comtypes, Pillow and numpy embedded).
rem Requirements: Python 3 x64 with Tk in PATH, plus pyserial, comtypes, pillow, numpy and pyinstaller.
rem All intermediate files live in .build and are removed at the end.
setlocal
cd /d "%~dp0"

python -c "import PyInstaller, serial, comtypes, PIL, numpy, tkinter" 2>nul
if errorlevel 1 (
    echo Requirements missing. Please run: python -m pip install pyserial comtypes pillow numpy pyinstaller
    goto :fail
)

if exist .build rmdir /s /q .build
set "PYINSTALLER_CONFIG_DIR=%~dp0.build\config"

python -B -m PyInstaller --noconfirm --clean --onefile --windowed --name Scan-Ninja-3D ^
    --icon "%~dp0assets\scan-ninja.ico" --add-data "%~dp0assets;assets" ^
    --exclude-module requests ^
    --distpath .build\dist --workpath .build\work --specpath .build drehteller.py
if errorlevel 1 goto :fail

move /y .build\dist\Scan-Ninja-3D.exe Scan-Ninja-3D.exe >nul
if errorlevel 1 (
    echo Scan-Ninja-3D.exe could not be replaced. Is the app still running?
    goto :fail
)

rmdir /s /q .build
echo Done: %~dp0Scan-Ninja-3D.exe
exit /b 0

:fail
if exist .build rmdir /s /q .build
echo Build failed.
exit /b 1
