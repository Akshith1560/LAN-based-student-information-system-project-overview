#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -d /data/data/com.termux/files/usr ]]; then
  echo "This setup targets official Termux on Android. For other Linux systems, use the desktop package."
  exit 1
fi
echo "Initial setup requires internet and installs packages in Termux only."
pkg update
pkg install python python-pip clang
python -m venv .venv
DISABLE_SQLALCHEMY_CEXT=1 .venv/bin/python -m pip install -r requirements-portable.txt
.venv/bin/python portable_start.py --self-test
echo "Setup complete. Run: bash android/start.sh --local (phone only), or bash android/start.sh (approved isolated LAN)."
