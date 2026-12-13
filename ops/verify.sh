#!/usr/bin/env bash
set -euo pipefail
export SIS_LOCAL=1
bash ops/check.sh
source .venv/bin/activate
python manage.py showmigrations
bash ops/drill.sh
bash ops/scan.sh
python ops/mutations.py
pytest -s -q benchmark.py
bash ops/https_check.sh
for script in ops/*.sh; do bash -n "$script"; done
XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_RUNTIME_DIR
systemd-analyze --user --recursive-errors=no verify ops/systemd/*
if [[ -d "$XDG_RUNTIME_DIR/systemd" ]]; then rmdir "$XDG_RUNTIME_DIR/systemd"; fi
rmdir "$XDG_RUNTIME_DIR"
systemd-analyze calendar '*-*-* 01:00:00 UTC'
echo 'Local verification finished'
