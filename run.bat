@echo off
setlocal
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" ".\run_voice_type.py"
) else (
    python ".\run_voice_type.py"
)

if errorlevel 1 (
    echo.
    echo VoiceType could not start. Install dependencies with:
    echo   python -m pip install -e .
    pause
    exit /b 1
)
