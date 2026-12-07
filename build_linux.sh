#!/usr/bin/env bash
# Build VoiceType for Linux into release/linux/ with PyInstaller.
#
# Run it on Ubuntu 22.04 (a real machine or WSL). The result needs a glibc at
# least as new as the build machine's, so building on 22.04 makes it run on
# 22.04 and newer.
#
# Build packages (once):
#   sudo apt install python3-venv libportaudio2 libxcb-cursor0
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"

# The virtualenv and PyInstaller work files live on the Linux file system,
# which is much faster than a Windows drive mounted in WSL.
WORK="${VOICETYPE_BUILD_DIR:-$HOME/.cache/voicetype-build}"
VENV="$WORK/venv"
OUT="$ROOT/release/linux"

PORTAUDIO="$(ldconfig -p | awk '/libportaudio\.so\.2 /{print $NF; exit}')"
if [ -z "$PORTAUDIO" ]; then
    echo "libportaudio2 is missing. Install it with: sudo apt install libportaudio2" >&2
    exit 1
fi

if [ ! -x "$VENV/bin/python" ]; then
    python3 -m venv "$VENV"
fi
PY="$VENV/bin/python"
"$PY" -m pip install --quiet --upgrade pip

# Install the dependencies listed in pyproject.toml, without installing the
# package itself (that would write build files into the source tree).
mapfile -t DEPS < <("$PY" - "$ROOT/pyproject.toml" <<'PYEOF'
import re
import sys

text = open(sys.argv[1], encoding="utf-8").read()
block = re.search(r"^dependencies = \[(.*?)^\]", text, re.S | re.M).group(1)
print("\n".join(re.findall(r'"([^"]+)"', block)))
PYEOF
)
"$PY" -m pip install --quiet "${DEPS[@]}" pyinstaller

# vosk and ctranslate2 ship native libraries; faster_whisper ships the Silero
# VAD model. pynput picks its X11 backend at run time, so name it here.
# PortAudio is a system library on Linux; bundle it so users need not install it.
"$PY" -m PyInstaller --noconfirm --clean --windowed \
    --name VoiceType \
    --paths "$ROOT/src" \
    --distpath "$WORK/dist" \
    --workpath "$WORK/pyinstaller" \
    --specpath "$WORK" \
    --add-data "$ROOT/src/voice_type/assets:voice_type/assets" \
    --add-binary "$PORTAUDIO:." \
    --runtime-hook "$ROOT/packaging/pyi_rth_bundled_libs.py" \
    --hidden-import pynput.keyboard._xorg \
    --hidden-import pynput.mouse._xorg \
    --collect-all vosk \
    --collect-all faster_whisper \
    --collect-all ctranslate2 \
    "$ROOT/run_voice_type.py"

# Replace release/linux with the new build (VoiceType + _internal/).
rm -rf "$OUT"
mkdir -p "$OUT"
cp -a "$WORK/dist/VoiceType/." "$OUT/"

echo
echo "Done: release/linux/VoiceType"
