@echo off
rem Install VoiceType from source into .venv (Windows, Python 3.10+).
rem Safe to run again: it reuses .venv and updates the packages.
setlocal
rem This script lives in scripts\; the project folder is its parent.
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo ==^> 1/2 Creating virtual environment .venv
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo Python 3.10 or later is required: https://www.python.org/downloads/
        pause
        exit /b 1
    )
)

echo ==^> 2/2 Installing Python packages (the first time downloads a few hundred MB)
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -e .
if errorlevel 1 (
    echo Installation failed.
    pause
    exit /b 1
)

echo.
echo Done. Start VoiceType with scripts\run.bat
exit /b 0
