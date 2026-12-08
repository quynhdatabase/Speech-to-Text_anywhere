@echo off
rem Build VoiceType for Windows into release\windows\:
rem   VoiceType\                          the program folder (portable)
rem   VoiceType-<version>-win64.zip       the portable folder, zipped
rem   VoiceType-<version>-Setup.exe       installer (needs Inno Setup 6)
rem Run on Windows; uses .venv if it exists.
setlocal
rem This script lives in packaging\windows\; the project folder is two levels up.
cd /d "%~dp0..\.."
set "ROOT=%CD%"
set "OUT=%ROOT%\release\windows"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

"%PY%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo PyInstaller is missing. Install it with:
    echo   "%PY%" -m pip install pyinstaller
    exit /b 1
)
for /f "delims=" %%v in ('"%PY%" packaging\version.py') do set "VERSION=%%v"
echo ==^> Building VoiceType %VERSION%

rem vosk and ctranslate2 ship native DLLs; faster_whisper ships the Silero
rem VAD model used by vad_filter. PyInstaller does not find these on its own.
"%PY%" -m PyInstaller --noconfirm --clean --windowed ^
    --name VoiceType ^
    --paths "%ROOT%\src" ^
    --distpath "%ROOT%\build\dist" ^
    --workpath "%ROOT%\build\pyinstaller" ^
    --specpath "%ROOT%\build" ^
    --icon "%ROOT%\src\voice_type\assets\app.ico" ^
    --add-data "%ROOT%\src\voice_type\assets;voice_type\assets" ^
    --collect-all vosk ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    "%ROOT%\packaging\launcher.py"
if errorlevel 1 (
    echo Build failed.
    exit /b 1
)

echo ==^> Copying the program to release\windows\VoiceType
robocopy "build\dist\VoiceType" "%OUT%\VoiceType" /MIR /NFL /NDL /NJH /NJS /NP >nul
if errorlevel 8 (
    echo Copy to release\windows failed.
    exit /b 1
)

echo ==^> Zipping the portable version
set "ZIP=%OUT%\VoiceType-%VERSION%-win64.zip"
if exist "%ZIP%" del "%ZIP%"
tar -a -c -f "%ZIP%" -C "%OUT%" VoiceType
if errorlevel 1 (
    echo Zipping failed.
    exit /b 1
)

echo ==^> Building the installer
set "ISCC="
for %%i in (ISCC.exe) do set "ISCC=%%~$PATH:i"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    echo Inno Setup 6 was not found, so no installer was built.
    echo Install it from https://jrsoftware.org/isdl.php or with:
    echo   winget install JRSoftware.InnoSetup
    goto done
)
"%ISCC%" /Q "/DAppVersion=%VERSION%" "/DRootDir=%ROOT%" "/DOutputDir=%OUT%" ^
    "%ROOT%\packaging\windows\VoiceType.iss"
if errorlevel 1 (
    echo Building the installer failed.
    exit /b 1
)

:done
echo.
echo Done. Output in release\windows\:
dir /b "%OUT%"
exit /b 0
