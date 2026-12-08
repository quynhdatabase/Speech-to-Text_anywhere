#!/usr/bin/env bash
# Chạy VoiceType từ mã nguồn. Cài trước bằng: bash scripts/install.sh
#
#   bash scripts/run.sh
set -euo pipefail
# Script nằm trong scripts/, thư mục dự án là thư mục cha.
ROOT="$(dirname "$(dirname "$(readlink -f "$0")")")"
PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
    echo "Lỗi: chưa cài đặt. Chạy trước: bash \"$ROOT/scripts/install.sh\"" >&2
    exit 1
fi

exec "$PY" -m voice_type "$@"
