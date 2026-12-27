# LAN Student System Design · Antigravity handoff

Prepared 13 December 2026 UTC for Akshith1560/LAN-based-student-information-system-project-overview. Start here. The source archive contains the working project. The original Git base is 2e288600aa50997dc208dbd4badd41d955488031. Only README.md was tracked there. Use the M6 revision or a later revision containing this file. Physical installation is still pending.

## CampusOS update · 27 December 2026 UTC

CampusOS is this LAN project. Continue from `feature/campusos-lan-status`
for the footer connection panel. The separate starter is superseded. Keep
the existing Django app and local PostgreSQL. No Neon connection or second
server is required. The new /health alias preserves the starter's probe URL.
See [the project ledger](docs/PROJECT_LEDGER.md) for verification.
The older patch instructions below apply only to historical checkouts.

## Resume without losing work

1. Use a remote Linux cloud workspace with Docker. Do not install or run this project on the owner's laptop. Keep development synthetic and preserve the README. Avoid live records and external data services.
2. Prefer a fresh clone of the GitHub repository containing this handoff. Open its root in Antigravity and skip the patch if app.ts and ops/m6.sh are already present. For offline recovery, choose one alternative. Extract the supplied source ZIP into an empty cloud folder and open that folder in Antigravity, or use the patch in a clean checkout of the exact base. For the latter, confirm git status is clean and git rev-parse HEAD matches the base above. Run the following from that checkout with the patch in the parent directory.

```bash
git apply --check ../LAN-Student-System-M6.patch
git apply --index ../LAN-Student-System-M6.patch
git diff --cached --stat
```

3. Read AGENTS.md, CLOUD_DEVELOPMENT.md, docs/ARCHITECTURE_RECONCILIATION.md and docs/PROJECT_LEDGER.md. Treat old checkpoints as dated history. Use docs/API.md for implemented routes and docs/BLUEPRINT.md for the proposed design. The architecture reconciliation explains differences.
4. Confirm the remote machine has Docker with PostgreSQL 16 and Caddy image access, Bash, Python 3.12, uv, Node 24, npm, Chromium, pdftotext, GnuPG, OpenSSL, curl, flock and systemd-analyze. Tool and image downloads need network during setup. Source files exclude credentials, databases, dependency folders, compiled assets and Git metadata. Start from the project root in one Bash session.

```bash
set -euo pipefail
bash ops/dev.sh
source .env
source .venv/bin/activate
bash ops/m6.sh 2>&1 | tee ../m6-recheck.log
```

The first setup creates a dedicated development container, a volume and private .env, installs locked dependencies, compiles TypeScript, migrates and collects static files. Keep the file and volume together for subsequent starts. Do not upload .env. The test suite uses a separate PostgreSQL test database. Avoid concurrent runs against the same database. The HTTPS test needs loopback ports 9100 and 9443 free. A corrupt-archive rejection is intentional. Check the final exit status and success line.

For an interactive synthetic demo after verification, run python manage.py bootstrap once in an empty development database. Enter a private administrator password when prompted. Launch from the same cloud shell with the command below. Use the cloud's private preview for port 9100. Do not expose development mode to a school network.

```bash
gunicorn --no-control-socket --bind 127.0.0.1:9100 --workers 2 sis.wsgi:application
```

## What changed and when

|UTC date or interval|Work and method|
|---|---|
|12 Dec 2026, earlier ledger|Built the staff application and cloud environment in the existing checkout. Local identities, students, classes, enrollments, attendance, scores, reports and auditing use a Django API, PostgreSQL transactions and a TypeScript client. Added encrypted recovery tooling. See the early M6 ledger entries for the initial evidence.|
|13 Dec, earlier follow-ups|Added paging and retry checks, keyboard and duplicate-name support, 320–1440px layouts, native zoom, accessible controls for repeated records and terms, transfer date guidance and recorded-result preservation. Prior test count reached 62.|
|13 Dec, 15:02–15:04|Compared FR-06 with the code. Extended test_system.py to create the class, student and enrollment in the browser, save attendance and scores, read the report in a second context and verify the score after re-login. ops/drill.sh now compares eight model counts before restored login changes the audit history and times report reconciliation.|
|13 Dec, 15:04–15:06|Added the 20-teacher write workload, student-search timing samples, PDF text checks, ops_snapshot command and recovery tests. The initial workload expected an object but the batch API returns a list. Corrected the benchmark. Login reloads the document, so the browser timing sample measures search on the authenticated page.|
|13 Dec, from 15:06|Combined checks in ops/m6.sh. Documented architecture differences and remaining host obligations. Recorded the combined execution in M6-verification.log in the separate cloud delivery bundle.|

## Where to work next

- UI and keyboard flows live in app.ts, assets/site.css and templates/index.html. After edits run npx tsc and python manage.py collectstatic --noinput. Re-run the relevant Playwright test before the full suite.
- Django routing and transactions live in sis/views.py, sis/identity.py and sis/school.py. Database definitions are in sis/models.py and sis/migrations. For date conflicts, inspect shorten and enroll together. Keep prior enrollment and result rows intact.
- Re-run pytest -q test_system.py::test_two_browsers_without_external_requests for the offline-origin journey, pytest -q test_recovery.py for failure handling, bash ops/drill.sh for isolated recovery and pytest -s -q benchmark.py for laboratory targets.
- For operational acceptance, use docs/OPERATIONS.md. Review the privileged backup operator design with the school. Production is still pending. Confirm a dedicated encrypted volume, separate key custody, timer execution and recovery on isolated hardware. Verify the client journey on two real laptops without WAN, physical printing, screen-reader speech, local certificate trust, uptime and recovery targets. Record each result separately. Do not deploy or publish without instruction.

## Final cloud evidence · 15:06:32–15:08:31 UTC

[VERIFIED-EXECUTION] bash ops/m6.sh exited 0. Python 3.12.14, Django 5.2.20, Node 24.22.3, Chromium 156, PostgreSQL 16. All 63 ordinary tests and three separate benchmark tests passed. Read p95 was 39.40 ms. Class-save p95 was 92.66 ms for 50 rows. The final database count was 200,000 attendance records plus 5,000 attendance audit events. Valid restore through reconciliation took one second for a tiny separate synthetic fixture. The timer calendar resolved to 01:00 UTC daily. No system service was enabled.

[INSPECTED-ONLY] The GitHub README remains unchanged. The deployed design would use a TypeScript-driven shell instead of the proposed server-rendered forms. The backup operator has wider access than the planned read-only role. Deployment checks emit Django W005 and W021 for subdomain HSTS and preload, deliberately disabled for this private-host design. See docs/ARCHITECTURE_RECONCILIATION.md before changing scope.

[NOT RUN / BLOCKED] Production release, live school network, production recovery and manual accessibility remain open. M6-verification.log covers the functional run only. It does not represent a fresh independent security assessment or a hosted CI run.

## 14 December 2026 · v0.1.1

For multi-page student reports use the application's Print report button. Browser print shortcuts only print the visible page, which now carries a partial-results warning. The button fetches the complete enrollment through the existing report route before opening print. On connection failure, reconnect and retry. Above 1,000 assessments the server declines to generate a complete copy. This implementation limit prevents oversized responses and can be revisited with a streaming design. Normal report browsing is unchanged.

See app.ts, sis/school.py and docs/API.md. No migration or dependency change. After building assets, run pytest -q test_audit.py -k print_ with pdftotext available. The tests cover the browser print event, PDF contents, offline recovery and API limits.

Cloud verification passed 65 tests plus three benchmarks. GitHub Actions run 49219723110 passed 65 tests and the recovery drill. Its Node 20 deprecation warning prompted a workflow update to Node 24 compatible versions of checkout, setup-node and setup-uv. No runtime dependency changed.

## 14 December 2026 · Cloud release-readiness closures (`release-readiness/ci-and-audit-closures`)

[VERIFIED-EXECUTION] Hosted GitHub Actions run `49225898002` (commit `ef87623` on branch `release-readiness/ci-and-audit-closures`) passed all checks in `3m 2s` on `ubuntu-latest` with PostgreSQL 16, Python 3.12, Node 24, `poppler-utils` (`pdftotext`), Chromium, Caddy, and Gitleaks:
- `ops/check.sh`: Ruff lint & format (34 files), Prettier, `mypy` (26 files), `tsc`, Django checks, migration drift check, `collectstatic`, `npm audit` (0 vulnerabilities), `pip-audit` (0 vulnerabilities), and `pytest -q` (**69 passed in 74.21s**), adding payload (`413`/`415`/non-finite JSON/role-body `403`), two-browser remote session revocation & temporary-password expiry, `SIS_ZONE` DST/leap-day (`2024-02-29`, `2026-03-08`), and onboarding/validation-alert/print-mode accessibility checks.
- `ops/drill.sh`: Encrypted backup/restore reconciled in `1s`, corrupt archive rejected, and `ops/runtime.sql` (`current_database()`) verified on `sis_restore_drill` as `sis_runtime` (`healthz`, `readyz`, API login/report/logout, and denied `UPDATE`/`DELETE` on `sis_audit` and `DELETE` on `sis_student`).
- `ops/mutations.py` (3/3 detected), `benchmark.py` (**4 passed in 40.39s**: read p95 `15.60 ms`, login p95 `78.95 ms`, 200k-row save p95 `22.43 ms`, mixed read/write `read_p95=15.92 ms` and `write_p95=22.09 ms`, Chromium 375/1440px LCP `84`/`68 ms`), `ops/https_check.sh` (loopback Caddy TLS `200`/`401`/`403`), `ops/scan.sh` (Gitleaks `no leaks found`), `bash -n ops/*.sh`, `systemd-analyze` checks, and dependency license inventory (59 Python packages, 3 npm packages) all passed.

[NOT RUN / BLOCKED] Physical school-LAN acceptance (two real laptops with WAN disconnected, local DNS/CA trust), off-host `/mnt/sis-backup` media, separate offline GPG key custody, live `systemd` timer execution, physical printing, manual screen-reader evaluation, external CodeRabbit/Endor CLI review, and school policy/privacy sign-off remain open.

## 26 December 2026 · Integrated milestone build

Base cb35bb3 includes the merged release-readiness and runtime updates. The six milestones share one application and database. Run the cloud build from the root in a Bash shell with Docker available.

```bash
set -euo pipefail
bash ops/dev.sh
source .env
bash ops/m6.sh 2>&1 | tee ../milestones.log
```

ops/drill.sh now also runs ops/milestone_journey.py before backup and after restoring. Success requires matching complete report data and the same recorded write events under sis_runtime. See docs/OPERATIONS.md for the fixture boundaries. No production schema or client changes. Leave live LAN rollout pending hardware and operator acceptance.
