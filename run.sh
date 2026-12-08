#!/usr/bin/env bash
# Chạy VoiceType từ mã nguồn. Cài trước bằng: bash install.sh
#
#   bash run.sh
set -euo pipefail
ROOT="$(dirname "$(readlink -f "$0")")"
PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
    echo "Lỗi: chưa cài đặt. Chạy trước: bash \"$ROOT/install.sh\"" >&2
    exit 1
fi

exec "$PY" "$ROOT/run_voice_type.py" "$@"
