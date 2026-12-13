#!/usr/bin/env bash
set -euo pipefail
# Stream source only. Never mount the checkout, credentials or Docker socket into the scanner.
if [[ -e .git ]]; then
  git ls-files -co --exclude-standard -z | tar --null -T - -cf -
else
  tar --exclude-from=.gitignore --exclude=.git --exclude=.venv --exclude=node_modules \
      --exclude=staticfiles --exclude=__pycache__ --exclude=.hypothesis --exclude=.pytest_cache \
      --exclude=.ruff_cache --exclude=.mypy_cache --exclude=.env --exclude='.env.*' -cf - .
fi | docker run --rm -i --network none --entrypoint sh zricethezav/gitleaks:v8.24.3 \
    -c 'mkdir /scan && tar -xf - -C /scan && gitleaks dir /scan --redact --no-banner'
