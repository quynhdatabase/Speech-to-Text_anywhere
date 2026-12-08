#!/usr/bin/env bash
# Cài VoiceType trên Ubuntu 22.04 / Linux Mint 21 trở lên (chạy từ mã nguồn).
#
#   bash scripts/install.sh
#
# Chạy bằng user thường; script chỉ gọi sudo khi thiếu gói hệ thống.
# Chạy lại nhiều lần cũng được.
set -euo pipefail
# Script nằm trong scripts/, thư mục dự án là thư mục cha.
cd "$(dirname "$(readlink -f "$0")")/.."
ROOT="$PWD"
VENV="$ROOT/.venv"

die() {
    echo "Lỗi: $*" >&2
    exit 1
}

[ "$(id -u)" -ne 0 ] || die "đừng chạy bằng sudo/root. Chạy: bash scripts/install.sh"
[ -f pyproject.toml ] || die "không thấy pyproject.toml. Giữ install.sh trong thư mục scripts/ của dự án."
command -v apt-get >/dev/null || die "script này chỉ hỗ trợ bản Linux dùng apt (Ubuntu, Mint, Debian)."

echo "==> 1/3 Kiểm tra gói hệ thống"
# build-essential, python3-dev: biên dịch evdev (pynput cần).
# libportaudio2: thu âm. libxcb-cursor0: giao diện Qt. xclip: dán văn bản.
PACKAGES=(python3 python3-venv python3-dev build-essential
          libportaudio2 libxcb-cursor0 xclip)
MISSING=()
for pkg in "${PACKAGES[@]}"; do
    status="$(dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null || true)"
    [[ "$status" == *"install ok installed"* ]] || MISSING+=("$pkg")
done
if [ "${#MISSING[@]}" -gt 0 ]; then
    echo "Cài thêm: ${MISSING[*]} (cần mật khẩu sudo)"
    sudo apt-get update || echo "Cảnh báo: apt-get update bị lỗi, vẫn thử cài." >&2
    sudo apt-get install -y "${MISSING[@]}"
else
    echo "Đã đủ."
fi

python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' \
    || die "cần Python 3.10 trở lên, máy đang có $(python3 --version)."

echo "==> 2/3 Tạo môi trường ảo .venv"
# Tạo lại nếu .venv chưa có hoặc bị hỏng (ví dụ copy từ máy khác).
if ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
    python3 -m venv --clear "$VENV"
fi

echo "==> 3/3 Cài thư viện Python (lần đầu tải vài trăm MB)"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install -e "$ROOT"
"$VENV/bin/python" -c 'import voice_type.app' \
    || die "cài xong nhưng không nạp được ứng dụng."

echo
echo "Cài xong. Chạy ứng dụng:"
printf '  bash %q\n' "$ROOT/scripts/run.sh"
if [ "${XDG_SESSION_TYPE:-}" = "wayland" ]; then
    echo
    echo "Chú ý: bạn đang dùng Wayland. Phím tắt và dán văn bản cần phiên Xorg."
fi
