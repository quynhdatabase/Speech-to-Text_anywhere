# VoiceType

VoiceType is a background desktop app that transcribes Vietnamese speech offline
and pastes each completed sentence into the currently focused text field.

## Install

Ready-made packages are built into `release/` (see
[Build the packages](#build-the-packages)). Python is not needed to run them.

### Windows 10/11 (64-bit)

| File in `release\windows\` | How to use it |
|---|---|
| `VoiceType-<version>-Setup.exe` (recommended) | Run it and follow the wizard. It installs for the current user without admin rights, adds a Start menu entry, and can add a desktop icon and start VoiceType when you sign in. Remove it from **Settings → Apps**. |
| `VoiceType-<version>-win64.zip` (portable) | Extract it anywhere and run `VoiceType\VoiceType.exe`. Delete the folder to remove it. |

### Ubuntu 22.04 and newer, Linux Mint 21 and newer (64-bit)

| File in `release/linux/` | How to use it |
|---|---|
| `voicetype_<version>_amd64.deb` (recommended) | `sudo apt install ./voicetype_<version>_amd64.deb`, then start **VoiceType** from the app menu or run `voicetype`. Remove it with `sudo apt remove voicetype`. |
| `VoiceType-<version>-linux-x86_64.tar.gz` (portable) | `tar -xzf VoiceType-<version>-linux-x86_64.tar.gz`, then run `VoiceType/VoiceType`. For pasting, also run `sudo apt install xclip`. |

On Linux, log in with an **Xorg** session (for example "Ubuntu on Xorg" on the
login screen). Under Wayland the global hotkey and pasting do not reach other
applications. The tray icon needs AppIndicator support, which Ubuntu and Mint
have by default.

### First run

1. Choose the microphone and the model, then click **Tải mô hình tiếng Việt**.
   The model is downloaded once (Internet needed only for this step).
2. Click **Bắt đầu nghe** (or press F8) and speak. After a pause, the sentence
   is pasted into the application that has the focus.

Uninstalling keeps the downloaded models and settings; see
[Where models and settings are stored](#where-models-and-settings-are-stored)
to delete them.

## Features

- Windows, macOS and Linux desktop UI with a system-tray menu. Choose whether
  closing the window hides it to the tray or quits the app.
- Streaming Vietnamese speech recognition using the Vosk `vosk-model-vn-0.4`
  model (Apache-2.0).
- Optional Faster-Whisper `small` recognition for higher accuracy. The default
  mode remains Vosk. Whisper models run on the CPU with 8-bit quantization, or
  on an NVIDIA GPU with 16-bit floats (see **Xử lý trên** below).
- Optional [PhoWhisper](https://github.com/VinAIResearch/PhoWhisper) `small`
  (~480 MB) and `medium` (~1.5 GB) models from VinAI (BSD-3-Clause), fine-tuned
  for Vietnamese and usually the most accurate choice. VinAI publishes PyTorch
  weights only, so the app downloads community CTranslate2 conversions
  (`mad1999/pho-whisper-small-ct2`, `mad1999/pho-whisper-medium-ct2`) pinned to
  a fixed commit. Medium is about three times slower than small on CPU.
- Captures at the selected microphone's default sample rate and resamples to the
  16 kHz rate required by the speech model.
- A sentence is inserted after 3 seconds of detected silence. The pause duration
  can be changed in the app.
- A global hotkey (F8 by default) toggles listening from any app. In
  **Phím tắt bật/tắt nghe**, untick **Bật** to turn it off, or click the box and
  press a new key or combination (for example Ctrl+Alt+Space). F1–F24, Insert,
  Pause, Scroll Lock and Print Screen work alone; other keys need Ctrl, Alt or
  Win so typing them does not toggle listening. The change applies at once and
  is remembered. Each press shows a small popup in the bottom-right corner of
  the screen (**Bắt đầu nghe** or **Đã dừng nghe**) that fades out after
  3 seconds. It does not take the focus, so text still goes to the app you
  were typing in.
- **Khi đóng cửa sổ** chooses what the window's close button does: **Thu về
  khay hệ thống** (default) keeps the app running in the system tray, **Thoát
  hẳn ứng dụng** quits it.
- The **Luôn nổi trên cửa sổ khác** option keeps the main window above other
  windows and remembers the choice.
- The **Hiện câu đã nhận dạng ở khay hệ thống** option (on by default) shows
  each inserted sentence as a system-tray notification. Turn it off to keep the
  text out of notifications; the choice is remembered.
- **Xử lý trên** chooses where Whisper/PhoWhisper models run: **Tự động**
  (the GPU if one is found, else the CPU), **CPU**, or each NVIDIA GPU that is
  found, listed by name. On a GPU, PhoWhisper small transcribes about 10× faster
  than on the CPU. The GPU needs an NVIDIA driver plus the CUDA 12 cuBLAS and
  cuDNN 9 libraries on `PATH`. If they are missing, the app warns you and falls
  back to the CPU. Vosk always runs on the CPU.
- **Thư mục mô hình** shows where models are stored and lets you move them to
  another folder (see
  [Where models and settings are stored](#where-models-and-settings-are-stored)).
- The window, tray and the built program share the same app icon.
- Every option is saved in `settings.json` and restored the next time the app
  starts (see below for its location).
- Audio is processed locally and is not saved or sent to a server.

No model ships with the app. The selected model (the Vosk download is about
78 MB) is downloaded only after clicking **Tải mô hình tiếng Việt**, so the
first use of each model needs an Internet connection; after that, recognition
works offline.

## Where models and settings are stored

By default, downloaded models are kept in the user's data folder, not next to
the app, so rebuilding or replacing the app does not delete them and they are
not downloaded again:

| OS | Models | Settings (`settings.json`) |
|---|---|---|
| Windows | `%LOCALAPPDATA%\VoiceType\models\` | `%LOCALAPPDATA%\VoiceType\` |
| Linux | `~/.local/share/VoiceType/models/` | `~/.config/VoiceType/` |
| macOS | `~/Library/Application Support/VoiceType/models/` | `~/Library/Application Support/VoiceType/` |

Each model has its own subfolder:

| Subfolder | Model | Size on disk |
|---|---|---|
| `vosk-model-vn-0.4` | Vosk (default) | ~170 MB |
| `faster-whisper-small` | Faster-Whisper small | ~460 MB |
| `phowhisper-small` | PhoWhisper small | ~460 MB |
| `phowhisper-medium` | PhoWhisper medium | ~1.5 GB |

**Thư mục mô hình** in the app shows the folder in use. **Mở** opens it,
**Đổi…** picks another folder (for example on a drive with more space) and
**Mặc định** goes back to the folder above. When the folder changes, the app
offers to move the models already downloaded; models you do not move stay in
the old folder and must be downloaded again. The chosen folder is saved in
`settings.json` as `models_dir`.

To free disk space, delete a model's subfolder; the app offers to download it
again the next time that model is selected. To use the app on a machine without
Internet access, copy these subfolders into the same location on that machine.


## Run from source

Python 3.10 or later is required. The scripts create a `.venv` folder in the
project and install the dependencies into it; run them again to update.

| OS | Install | Run |
|---|---|---|
| Windows | `scripts\install.bat` | `scripts\run.bat` |
| Ubuntu / Mint | `bash scripts/install.sh` | `bash scripts/run.sh` |

`scripts/install.sh` also installs the system packages it needs with `sudo apt`
(PortAudio, Qt's xcb library, `xclip` and build tools). By hand, on any OS:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
python -m pip install -e .
python -m voice_type          # or: voice-type
```

The paste operation uses the system clipboard so Vietnamese accents are
preserved; the clipboard will contain the last recognized sentence.

## macOS permissions

Allow microphone access when prompted. macOS may also require granting
**Accessibility** and **Input Monitoring** to the terminal or packaged app for
the global hotkey and paste simulation to work. The app reports an insertion
error if the paste operation is denied. No text can be inserted into secure
fields or apps that block simulated input.

## Build the packages

PyInstaller cannot build for another OS, so build each package on its own OS.
The version in the file names comes from `version` in `pyproject.toml`.

**Windows**, from the project folder (uses `.venv` if present; needs
`pip install pyinstaller` and, for the Setup.exe,
[Inno Setup 6](https://jrsoftware.org/isdl.php), e.g.
`winget install JRSoftware.InnoSetup`):

```powershell
packaging\windows\build.bat
```

Without Inno Setup the script still builds the program folder and the zip, and
says that it skipped the installer.

**Linux**, on Ubuntu 22.04 (a real machine or WSL), so the result runs on
22.04 and newer:

```sh
sudo apt install python3-venv libportaudio2 libxcb-cursor0
bash packaging/linux/build.sh
```

| Output | Contents |
|---|---|
| `release/windows/VoiceType/` | Windows program folder (`VoiceType.exe` + `_internal\`) |
| `release/windows/VoiceType-<version>-win64.zip` | Portable Windows version |
| `release/windows/VoiceType-<version>-Setup.exe` | Windows installer |
| `release/linux/VoiceType/` | Linux program folder (`VoiceType` + `_internal/`) |
| `release/linux/VoiceType-<version>-linux-x86_64.tar.gz` | Portable Linux version |
| `release/linux/voicetype_<version>_amd64.deb` | Ubuntu/Debian package: installs to `/opt/voicetype`, adds the `voicetype` command and an app-menu entry |

On macOS, run
`pyinstaller --noconfirm --windowed --name VoiceType --paths src packaging/launcher.py`.
The speech models are never bundled; users download them from the app.

## Project layout

```text
src/voice_type/          the application (Python package)
  assets/                app icon (app.ico, app.png)
tests/                   automated tests (pytest)
scripts/                 install and run from source
  install.bat, run.bat   Windows
  install.sh, run.sh     Ubuntu / Mint
packaging/               build the distributable packages
  launcher.py            entry point that PyInstaller freezes
  version.py             reads the version from pyproject.toml
  pyi_rth_bundled_libs.py  lets the Linux build find its bundled PortAudio
  windows/build.bat      builds release/windows/ (program, zip, Setup.exe)
  windows/VoiceType.iss  Inno Setup installer script
  linux/build.sh         builds release/linux/ (program, tar.gz, .deb)
  linux/voicetype.desktop  app-menu entry for the .deb
release/                 build output (not in git)
pyproject.toml           package metadata, dependencies and version
```

## Development

Run the tests:

```sh
python -m pip install pytest
python -m pytest
```