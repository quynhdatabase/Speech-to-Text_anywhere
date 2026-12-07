@echo off
rem Build VoiceType.exe into release\win64\ with PyInstaller.
rem Run from a Windows machine; uses .venv if it exists.
setlocal
cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

"%PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller is missing. Install it with:
    echo   "%PY%" -m pip install pyinstaller
    exit /b 1
)

rem vosk and ctranslate2 ship native DLLs; faster_whisper ships the Silero
rem VAD model used by vad_filter. PyInstaller does not find these on its own.
"%PY%" -m PyInstaller --noconfirm --clean --windowed ^
    --name VoiceType ^
    --paths "%CD%\src" ^
    --distpath "%CD%\build\dist" ^
    --workpath "%CD%\build\pyinstaller" ^
    --specpath "%CD%\build" ^
    --icon "%CD%\src\voice_type\assets\app.ico" ^
    --add-data "%CD%\src\voice_type\assets;voice_type\assets" ^
    --collect-all vosk ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    "%CD%\run_voice_type.py"
if errorlevel 1 (
    echo Build failed.
    exit /b 1
)

rem Mirror the build into release\win64 (VoiceType.exe + _internal\).
robocopy "build\dist\VoiceType" "release\win64" /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo Copy to release\win64 failed.
    exit /b 1
)

echo.
echo Done: release\win64\VoiceType.exe
exit /b 0
