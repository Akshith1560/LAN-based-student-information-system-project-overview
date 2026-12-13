# LAN Student System Design

Read docs/PROJECT_LEDGER.md, docs/BLUEPRINT.md and docs/API.md. Phase B approved. Use the existing checkout. Run bash ops/dev.sh, source .env and source .venv/bin/activate. Build with npx tsc and python manage.py collectstatic --noinput. Run bash ops/check.sh and bash ops/scan.sh. Serve locally with gunicorn --no-control-socket --bind 127.0.0.1:9100 --workers 2 sis.wsgi:application.

Use the approved scope and complete each slice through schema, authorization, UI, tests, review and live checks. Inspect real dependencies and read back edits. No stubs, silent failures or weakened tests. Preserve unrelated edits. Use synthetic data. Never send records to third parties. Scope queries by current assignment, use transactions and audit writes.

Before closing a milestone reconcile the brief and requirements. Review completeness, invariants, races, access, input, privacy, SQL, client performance, UI states, accessibility, failures and architecture separately. Rank P0–P3, fix P0/P1 and practical P2, then retest. After final edits check dependencies, static analysis, migrations and seed, production build, tests, security, live HTTP/DB and browser behavior. Record exact evidence and gaps in the ledger. Revisit architecture every three milestones.

Follow the GitHub main README for scope. Keep all development, dependencies, builds and testing in the cloud workspace. Do not install or download anything on the owner’s laptop. See CLOUD_DEVELOPMENT.md for cloud-only commands.
