# VoiceType

VoiceType is a background desktop app that transcribes Vietnamese speech offline
and pastes each completed sentence into the currently focused text field.

# Run

```powershell
cd Speech-to-Text_anywhere
python -m pip install -e .
python .\run_voice_type.py
```

On Windows, you can also double-click `run.bat` to start the desktop app.
Chọn nguồn đầu vào.


Ghi chú khỉ tra chấn chỉnh. Ghi chú khi chạy chương trình. 
Trước khi chị chương trình sẽ đào loát mua đồ để nhận diện tiếng nói. 
Do đó nếu không tìm thấy mộ đồ tiếng nói nó sẽ đổ lỗi. 
Nếu muốn duyệt chạy bản quân đồ khi phải chép mua đồ tiếng nói vào trong thư mục tin từ nộ. 

## Features

- Windows, macOS and Linux desktop UI with a system-tray menu.
- Streaming Vietnamese speech recognition using the Vosk `vosk-model-vn-0.4`
  model (Apache-2.0).
- Optional Faster-Whisper `small` recognition for higher accuracy. The default
  mode remains Vosk; Whisper models run on CPU with 8-bit quantization.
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
  is remembered.
- Close the window to keep the app in the system tray.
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
- Audio is processed locally and is not saved or sent to a server.

The model is approximately 78 MB and is downloaded only after clicking
**Tải mô hình tiếng Việt**. The first run therefore needs an Internet
connection; subsequent recognition works offline.

## Run from source

Python 3.10 or later is required. Install the project and run it:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e .
voice-type
```

On macOS:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
voice-type
```

Choose a microphone, download the model, then click **Bắt đầu nghe**. Speak
into the selected microphone; after a pause, the finalized sentence is pasted
into the focused application. The paste operation uses the system clipboard so
Vietnamese accents are preserved; the clipboard will contain the last
recognized sentence.

## macOS permissions

Allow microphone access when prompted. macOS may also require granting
**Accessibility** and **Input Monitoring** to the terminal or packaged app for
the global hotkey and paste simulation to work. The app reports an insertion error if the
paste operation is denied. No text can be inserted into secure fields or apps
that block simulated input.

## Linux (Ubuntu 22.04)

The Linux build lives in `release/linux/`. Copy the whole folder (the
`VoiceType` program and its `_internal/` folder) and run:

```sh
./VoiceType
```

It runs on Ubuntu 22.04 and newer. Requirements on the user's machine:

- Log in with an **Ubuntu on Xorg** session (choose it on the login screen).
  Under Wayland the global hotkey and the paste simulation do not reach other
  applications.
- Install a clipboard tool for pasting text: `sudo apt install xclip`.
- The tray icon needs the AppIndicator extension, which Ubuntu enables by
  default.
- GPU mode needs the NVIDIA driver plus CUDA 12 cuBLAS and cuDNN 9 libraries;
  otherwise the app runs on the CPU.

To rebuild it, run on Ubuntu 22.04 (a real machine or WSL):

```sh
sudo apt install python3-venv libportaudio2 libxcb-cursor0
bash build_linux.sh
```

## Development

Run the focused tests:

```sh
python -m pip install pytest
python -m pytest
```

Build a distributable on each target operating system (Windows and macOS
packaging must be performed on that OS):

```sh
python -m pip install pyinstaller
pyinstaller --noconfirm --windowed --name VoiceType run_voice_type.py
```

The speech model is not bundled into the application; users download it from
the app on first use.
