> Cloud workspace only. Run all development, setup, builds and verification on the cloud computer. Do not install software on the owner’s laptop. The LAN host and clients are simulated during cloud testing.

# LAN Student System Design

One host laptop serves staff browsers over a school LAN. Internet access is needed for initial tooling and updates. The running app uses local assets, accounts and PostgreSQL.

| Role | Workflow |
|---|---|
| Administrator | Create staff accounts, issue temporary passwords, change roles, suspend access and inspect activity |
| Registrar | Maintain student records, create classes, enroll and transfer students, print reports |
| Teacher | Record daily attendance and assessment scores for assigned classes |

## Development inside the cloud workspace

Use Linux, Bash, Docker, Python 3.12, uv, Node 24 with npm, OpenSSL and Chromium. Run from the repository root. Use only synthetic data until school approval and the [deployment checklist](docs/OPERATIONS.md) are complete.

```bash
bash ops/dev.sh
source .env
source .venv/bin/activate
python manage.py bootstrap
gunicorn --no-control-socket --bind 127.0.0.1:9100 --workers 2 sis.wsgi:application
```

Open the local host on port 9100 over HTTP. Bootstrap runs once against an empty database and prompts privately. Subsequent starts skip bootstrap. The script creates a private development .env and starts a dedicated PostgreSQL container on a dynamically assigned loopback port. The generated DB_CONTAINER and PGPORT are retained in .env. Earlier checkouts continue to use sis-postgres. Keep the container and its data volume. Never use these development credentials or SIS_LOCAL=1 for LAN access.

Sign in as admin and create a registrar and teacher. Share temporary passwords privately in person. Each must change their password within 24 hours. Have the registrar create a class, register a student and enroll them for today's date. Sign in as the teacher, record attendance, then add an assessment and save a score. The registrar can open the report from enrollment history.

## Development checks

After sourcing .env, run `bash ops/check.sh` for frozen dependency installs, formatting, lint, TypeScript compilation, migration drift, static assets, database and browser tests, and dependency audits. The database user needs test database creation privileges. If system Chromium is absent, install the Playwright Chromium runtime before testing. Run `bash ops/scan.sh` for a redacted scan of Git-visible files. After client changes run `npx tsc && python manage.py collectstatic --noinput`, then restart the web process.

## Project documents

- [Current state and review](docs/PROJECT_LEDGER.md)
- [Architecture and proposed requirements](docs/BLUEPRINT.md)
- [Implemented API and deviations](docs/API.md)
- [Host deployment, backup and recovery](docs/OPERATIONS.md)
- [Development capabilities](docs/CAPABILITIES.md)
- [Engineering workflow](AGENTS.md)

### Recovery verification

From the activated development environment, run `bash ops/drill.sh` to verify encrypted backup and restore with synthetic data. See [scheduled backup and monitoring](docs/OPERATIONS.md#scheduled-m6-workflow) for school host setup and the remaining physical checks.

### Reproduce the audit

Run `bash ops/dev.sh`, `source .env`, then `bash ops/verify.sh` on a dedicated Linux development host. Stop any existing development web server first. The checks use free loopback ports 9100 and 9443, Docker with host networking, GnuPG, OpenSSL, curl, systemd-analyze, GNU coreutils, Python, uv, npm and Chromium. Supply the local dev settings only. The script runs checks against synthetic test data and starts short-lived services. It never enables production units. See [audit findings](docs/AUDIT.md) for scope.

The build generates assets/app.js from app.ts using the locked compiler. The source distribution excludes generated files, databases and secrets. Use `bash ops/dev.sh` to recreate dependencies and assets before starting.
