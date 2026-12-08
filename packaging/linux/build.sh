#!/usr/bin/env bash
# Build VoiceType for Linux into release/linux/:
#   VoiceType/                              the program folder (portable)
#   VoiceType-<version>-linux-x86_64.tar.gz the portable folder, packed
#   voicetype_<version>_amd64.deb           installer package for Ubuntu/Debian
#
# Run it on Ubuntu 22.04 (a real machine or WSL). The result needs a glibc at
# least as new as the build machine's, so building on 22.04 makes it run on
# 22.04 and newer.
#
# Build packages (once):
#   sudo apt install python3-venv libportaudio2 libxcb-cursor0
set -euo pipefail
# This script lives in packaging/linux/; the project folder is two levels up.
cd "$(dirname "$(readlink -f "$0")")/../.."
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
VERSION="$("$PY" "$ROOT/packaging/version.py")"
echo "==> Building VoiceType $VERSION"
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
    "$ROOT/packaging/launcher.py"
DIST="$WORK/dist/VoiceType"

echo "==> Copying the program to release/linux/VoiceType"
rm -rf "$OUT"
mkdir -p "$OUT/VoiceType"
cp -a "$DIST/." "$OUT/VoiceType/"

echo "==> Packing the portable version"
# Packed from the Linux file system so file permissions are kept.
tar -czf "$OUT/VoiceType-$VERSION-linux-x86_64.tar.gz" -C "$WORK/dist" VoiceType

echo "==> Building the .deb package"
# Layout: program in /opt/voicetype, "voicetype" command in /usr/bin,
# menu entry and icon in /usr/share.
STAGE="$WORK/deb/voicetype_${VERSION}_amd64"
rm -rf "$STAGE"
mkdir -p "$STAGE/DEBIAN" "$STAGE/opt" "$STAGE/usr/bin" \
    "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor/256x256/apps"
cp -a "$DIST" "$STAGE/opt/voicetype"
ln -s /opt/voicetype/VoiceType "$STAGE/usr/bin/voicetype"
install -m 644 "$ROOT/packaging/linux/voicetype.desktop" "$STAGE/usr/share/applications/"
install -m 644 "$ROOT/src/voice_type/assets/app.png" \
    "$STAGE/usr/share/icons/hicolor/256x256/apps/voicetype.png"
chmod -R u=rwX,go=rX "$STAGE/opt/voicetype"
chmod 755 "$STAGE/opt/voicetype/VoiceType"

INSTALLED_SIZE="$(du -sk --exclude=DEBIAN "$STAGE" | cut -f1)"
cat > "$STAGE/DEBIAN/control" <<EOF
Package: voicetype
Version: $VERSION
Architecture: amd64
Maintainer: VoiceType
Installed-Size: $INSTALLED_SIZE
Depends: xclip | xsel
Section: utils
Priority: optional
Description: Vietnamese offline speech-to-text for any app
 VoiceType listens to the microphone, recognizes Vietnamese speech offline
 (Vosk, Whisper or PhoWhisper) and pastes each sentence into the focused
 text field. Start it from the app menu or with the "voicetype" command.
EOF
# Refresh the menu and icon caches after install and removal.
for script in postinst postrm; do
    cat > "$STAGE/DEBIAN/$script" <<'EOF'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
EOF
    chmod 755 "$STAGE/DEBIAN/$script"
done
dpkg-deb --root-owner-group -Zxz --build "$STAGE" "$OUT/voicetype_${VERSION}_amd64.deb" >/dev/null

echo
echo "Done. Output in release/linux/:"
ls -1 "$OUT"
