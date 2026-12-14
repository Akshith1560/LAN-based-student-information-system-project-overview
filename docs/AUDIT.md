# Recheck and applicability register

## Findings before the recheck

The earlier 13-test summary described a prior snapshot. The subsequent M6 run had 17 tests. No source file containing an unfinished function body, skipped pytest case, mock returning business data or unfinished UI button was identified by the source scan and inspection. Empty __init__.py files mark packages. The bootstrap test supplies terminal input to exercise real password hashing and persistence.

|Finding|Change or limitation|
|---|---|
|Python type analysis omitted from ops/check.sh|Django-aware mypy checks bodies across the project. Corrected 11 diagnostics in identity, school and browser tests. This is not strict annotation coverage.|
|Staff ID reads could silently list all staff|Unknown item GET now returns 404. Tested with an administrator.|
|Noncanonical date strings and repeated fields accepted|Enforce date format, reject duplicate JSON and query keys, nonfinite constants and an undocumented GET. Regression tests added.|
|Directory, assessment and class screens collected every page|Bound those views to cursor pages. The follow-up review also paged enrollment history and class and teacher choices.|
|Missing proposed compound and prefix indexes|Concurrent migration 0003. Django PostgreSQL app registered for the expression index. Verify index selection with benchmark.py.|
|Session change could trigger dirty-tab navigation confirmation|Clear stale UI and dirty state before reloading. Added connection failure guidance and a reload control for clean pages.|
|Incomplete browser coverage of staff activation|Administrator creation of a staff account, forced change, logout and subsequent login tested in Chromium.|
|Missing benchmark, property, mutation and repeatable TLS runs|benchmark.py, Hypothesis round trips, isolated mutation checks and ops/https_check.sh integrated through ops/verify.sh.|

## Chapter coverage and remaining limitations

- 0 laws 1–12. Implementation and evidence reviewed for end-to-end scope, live grounding, verification, root causes, authorization, traceability, vertical slices, simplicity, recovery, observability, accessibility and regression resistance. No universal completion claim. 1–2 ledger and tools recorded in PROJECT_LEDGER.md and CAPABILITIES.md. CodeRabbit unavailable without authentication. No separate authenticated Endor or database connector was present.
- 3–4. BLUEPRINT.md remains the approved design. API.md describes the actual client-rendered shell, common modules and route differences. No parallel form-POST backend. Staff, registrar and teacher are the only roles.
- 5–6. Responsive checks and one automated accessibility scan are partial. Full 12-state coverage, focus, screen readers, real devices, visual baselines, deep-linkable navigation, comprehensive response schemas and field-specific server errors are outstanding. Native browser controls provide required-field feedback. No private draft persistence across reloads.
- 7–9. PostgreSQL constraints, session guards, transactions, request limits, CSRF and audit tested on selected paths. Full route-by-role, failure and malformed-input combinations are not exhaustively proven. API and schema drift checks cover selected contracts. Single school only. Retention and legal review remain with the school.
- 10. Local search applies. Payments, AI, real-time channels, native apps, public SDKs and outbound notifications are outside approved scope.
- 11–13. See review register below and raw run. No claim of independent third-party review, every mutation or all possible failure cases.
- 14–16. Local metrics and readiness are implemented. No live alert delivery, production SLO history or remote CI run. The read benchmark uses a Django test server, 1,000 synthetic students, 20 sessions and 100 requests. Class-write p95, 200k attendance rows, web vitals and real LAN saturation remain unmeasured. Host runbook replaces separate setup checklist. Deployment uses native Gunicorn and Caddy plus Docker PostgreSQL, without a separate app image or Compose stack.
- 17–22. Existing checkout, complete source files, exact checks, persistent ledger, error diagnosis and scoped regression tests. Review after each future milestone. Previous summaries are historical, not proof of later builds.
- 23–25. Private LAN with no public SEO, email, webhooks, imports, multi-tenancy or SSO. Backup drill uses a local volume and test keys. Real off-host storage, scheduled execution, key recovery and RPO/RTO remain unverified.
- 26–27. Report PDF generation exercised. Physical print pagination, multilingual UI and DST boundaries need further review. No file uploads, FX, recurrence or collaboration editor.
- 28–29. Locked installs, static checks, secret scan, viewport tests and selected contract assertions. No repository hooks, full navigation crawl, service-fault campaign or generated OpenAPI reconciliation.
- 30–32. Staff onboarding, expiry, multi-client isolation and conflicting edits covered in part. No offline data replication, service worker, replica coordination or large connection-pool requirement. Stale deploy recovery, all lock orderings and visibility after remote revocation need further testing.
- 33–39. Dependency vulnerability checks performed. Transitive license review and extended profiling are pending. Developer API keys, streaming, AI, commerce, booking, warehouse, Kubernetes, multi-region hosting and experimentation are outside this project.
- 40–41. Deterministic property tests and three isolated mutations cover selected invariants only. No external target testing. Original brief and approval retained. Physical installation and live data require separate host access and school authorization.

## Twelve review passes for this revision

|Pass|Result and evidence|
|---|---|
|1 Acceptance|[INSPECTED-ONLY] FR-01 through FR-06 reconciled above. Host acceptance open.|
|2 Invariants|[VERIFIED-EXECUTION] P2 compact date input corrected, score decimal round trips and archival conflicts exercised.|
|3 Concurrency|[VERIFIED-EXECUTION] Two-client optimistic conflict and concurrent backup exclusion covered.|
|4 Identity|[VERIFIED-EXECUTION] P2 incorrect staff item read fixed. Added activation journey.|
|5 Validation|[VERIFIED-EXECUTION] Duplicate keys, malformed roster and cursor cases exercised.|
|6 Privacy|[VERIFIED-EXECUTION] Git-visible scan, audit preservation and exclusion of sessions from restored database.|
|7 Database|[VERIFIED-EXECUTION] Added missing indexes and verified name prefix plan.|
|8 Client performance|[INSPECTED-ONLY] Paged directory screens. Remaining selector usage documented.|
|9 UI|[VERIFIED-EXECUTION] Desktop and mobile workflows tested. No exhaustive 12-state claim.|
|10 Accessibility|[VERIFIED-EXECUTION] Attendance axe run and overflow checks. Manual verification pending.|
|11 Recovery|[VERIFIED-EXECUTION] Real encrypted archive drill, restore comparison and negative archive case.|
|12 Hygiene|[VERIFIED-EXECUTION] Python and TypeScript checks, formatter, lint and mutation checks.|

## Release-readiness follow-up · 2026-12-14 (run `49225898002`)

- **Hosted CI parity**: `.github/workflows/check.yml` now installs `poppler-utils` (`pdftotext`) and runs `ops/check.sh`, `ops/drill.sh`, `ops/mutations.py`, `benchmark.py`, `ops/https_check.sh` (after `manage.py migrate`), `ops/scan.sh`, `bash -n ops/*.sh`, `systemd-analyze` unit/calendar checks, and a transitive Python/npm license printout (`49225898002`, `success`).
- **Least-privilege DB grants**: `ops/runtime.sql` uses `current_database()` instead of hardcoding `sis`, and `ops/drill.sh` verifies `sis_runtime` end-to-end against `sis_restore_drill` (`healthz`, `readyz`, login/report/logout, and denied `UPDATE`/`DELETE` on `sis_audit` and `DELETE` on `sis_student`).
- **Closed test gaps**: Added `test_http_payload_and_role_body_guards` (`413`, `415`, `NaN`/`Infinity`, role-denied valid payloads), `test_remote_revocation_and_temporary_expiry` (active Chromium session revocation + temporary expiry), `test_timezone_dst_and_leap_day_boundaries` - **Closed test gaps**: Added `test_http_payload_and_role_body_guards` (`413`, `415`, `NaN`/`Infinity`, role-denied valid payloads), `test_remote_revocation_and_temporary_expiry` (active Chromium session revocation + temporary expiry), `test_timezone_dst_and_leap_day_boundaries` (`America/New_York` `2024-02-29` & `2026-03-08`), `test_onboarding_error_and_print_accessibility`, and `test_mixed_read_write_target` (`69` tests + `4` benchmarks passing).`test_onboarding_error_and_print_accessibility`, and `test_mixed_read_write_target` (`69` tests + `4` benchmarks passing).
- **Transitive license inventory**: Verified 59 Python distributions in `.venv` (`Django`/`asgiref`/`pycparser` BSD-3-Clause, `argon2-cffi`/`gunicorn`/`whitenoise` MIT, `cffi` MIT-0, `sqlparse` BSD, `packaging` Apache-2.0 OR BSD-2-Clause, `psycopg`/`psycopg-binary` LGPL-3.0-only, plus dev/test-only Apache-2.0, MIT, BSD, PSF-2.0/PSFL, MPL-2.0, and `text-unidecode` Artistic) and 3 npm dev dependencies (`typescript` Apache-2.0, `prettier` MIT, `axe-core` MPL-2.0); no dev-only packages ship in client runtime bundles.
- **Backup operator boundary**: `docs/OPERATIONS.md` explicitly records that `ops/backup.sh` invokes `pg_dump -U postgres` inside `DB_CONTAINER` and requires Docker access to remain restricted to the root-owned backup service pending school sign-off.
- **Still open outside cloud**: Physical LAN two-laptop trial without WAN, off-host backup storage and key custody, live `systemd` timer execution, physical print/screen-reader evaluation, external CodeRabbit/Endor review (unauthenticated), and school privacy/retention approval.
