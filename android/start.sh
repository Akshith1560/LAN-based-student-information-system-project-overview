#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  echo "Run bash android/setup.sh first while online."
  exit 1
fi
echo "Synthetic records only. No public internet exposure."
exec .venv/bin/python portable_start.py --no-browser "$@"
