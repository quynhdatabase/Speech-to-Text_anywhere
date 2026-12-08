@echo off
rem Run VoiceType from source. Install first with scripts\install.bat.
setlocal
rem This script lives in scripts\; the project folder is its parent.
cd /d "%~dp0.."

if not exist ".venv\Scripts\pythonw.exe" (
    echo VoiceType is not installed yet. Run scripts\install.bat first.
    pause
    exit /b 1
)

rem pythonw starts the app without a console window.
start "" ".venv\Scripts\pythonw.exe" -m voice_type
exit /b 0
