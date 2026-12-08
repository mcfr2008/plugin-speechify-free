#!/usr/bin/env bash
# Everything needed to try the voices on this machine: installs what is missing, downloads the required voice models,
# and opens the page. No login and no settings needed.
set -euo pipefail
cd "$(dirname "$0")"

python="${PYTHON:-python3.12}"
if [ ! -x .venv/bin/python ]; then
  command -v "$python" > /dev/null || { echo "ต้องมี Python 3.12 ก่อน (ไม่พบคำสั่ง $python)"; exit 1; }
  echo "กำลังเตรียมโปรแกรม (ครั้งแรกเท่านั้น)"
  "$python" -m venv .venv
fi
# Installs again only when pyproject.toml has changed since the last time.
if [ ! -f .venv/installed ] || [ pyproject.toml -nt .venv/installed ]; then
  echo "กำลังติดตั้งส่วนประกอบ"
  .venv/bin/python -m pip install -q --disable-pip-version-check -e .
  touch .venv/installed
fi
echo "กำลังตรวจไฟล์เสียง (ครั้งแรกจะดาวน์โหลดไฟล์ที่จำเป็น)"
.venv/bin/python -m speech_api.models
exec .venv/bin/python -W ignore -m speech_api.trial "$@"
