#!/usr/bin/env bash
# Functional acceptance on the synthetic cloud workspace prepared by ops/dev.sh.
set -euo pipefail
export PGDATABASE=${PGDATABASE:-sis}
[[ "${SIS_LOCAL:-}" == 1 && "${PGHOST:-}" == 127.0.0.1 && "${PGDATABASE:-}" == sis ]]
source .venv/bin/activate
command -v pdftotext
date -u
uv lock --check
npm ls --depth=0
ruff check .
ruff format --check .
npx prettier --check app.ts assets/site.css tsconfig.json
mypy sis ops manage.py benchmark.py test_*.py
npx tsc --listEmittedFiles
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py collectstatic --noinput
pytest -q
bash ops/drill.sh
pytest -s -q benchmark.py
bash ops/https_check.sh
for script in ops/*.sh; do bash -n "$script"; done
(
  XDG_RUNTIME_DIR=$(mktemp -d)
  export XDG_RUNTIME_DIR
  trap 'rmdir "$XDG_RUNTIME_DIR/systemd" "$XDG_RUNTIME_DIR" 2>/dev/null || true' EXIT
  systemd-analyze --user --recursive-errors=no verify ops/systemd/*
)
schedule=$(sed -n 's/^OnCalendar=//p' ops/systemd/sis-backup.timer)
[[ "$schedule" == '*-*-* 01:00:00 UTC' ]]
systemd-analyze calendar "$schedule"
date -u
echo 'M6 cloud functional checks passed'
