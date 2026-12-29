@echo off
cd /d "%~dp0"
python -B drehteller.py
if errorlevel 1 pause
