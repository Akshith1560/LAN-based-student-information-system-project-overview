#!/usr/bin/env bash
set -euo pipefail
export SIS_LOCAL=1
uv sync --frozen
source .venv/bin/activate
npm ci
ruff check .
ruff format --check .
npx prettier --check app.ts assets/site.css tsconfig.json
mypy sis ops manage.py benchmark.py test_*.py
npx tsc --listEmittedFiles
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput
pytest -q
npm audit --audit-level=high
pip-audit --local --cache-dir "${TMPDIR:-/tmp}/sis-audit"
