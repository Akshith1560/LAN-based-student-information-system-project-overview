# LAN Student System Design · 2026-12-12

## Historical M6 continuation checkpoint · see final cloud entry below

[INSPECTED-ONLY] Previous run verified core workflows M1–M5, 13 tests, local TLS and a synthetic restore. Remaining work includes scheduled backup automation, integrity and failure checks, restored report comparison, independent browser sessions without WAN, and physical school rollout. No live school records authorized.

Phase B approved. Existing repository retained. Owner requested autonomous full milestones, concrete evidence and use of available prior preferences. No separate memory service consulted. Original commit 2e288600aa50997dc208dbd4badd41d955488031. Changes local to work.

|Requirement|State and evidence|
|---|---|
|FR-01 M1|Tested · bootstrap, login, forced change, expiry, suspension, revocation, rate limits and CSRF|
|FR-02 M2|Tested · registration, duplicates, history, archival and concurrent writes|
|FR-03 M3|Tested · roster isolation, enrollment, transfers, closure and stale replay|
|FR-04 M4|Tested · batch rollback, stale version, reload persistence|
|FR-05 M5|Tested · scoring, maximum bound, zero and report view. Print output not physically inspected|
|FR-06 M6|In progress · audit read, backup and isolated data comparison demonstrated. Physical WAN-off two-client trial and host scheduling outstanding|
|NFR-01–03|Availability, recovery time, latency, workload and growth targets unmeasured|
|NFR-04–05|Partial · six browser widths, automated attendance accessibility and authorization checks. Manual accessibility and school privacy review outstanding|

## Evidence

[VERIFIED-EXECUTION] bash ops/check.sh · frozen installs, Ruff and Prettier checks, strict TypeScript build, Django checks and migration drift, static collection and pytest. 13 passed, 0 failed, 0 skipped. npm audit and pip-audit reported no known vulnerabilities. Gitleaks reported no leaks on Git-visible files. Local browser used Chromium. GitHub-hosted CI has not run.

[VERIFIED-EXECUTION] Fresh migrations and two seed_demo invocations on sis_demo. Bash backup and restore scripts with disposable GPG key into sis_restore_demo. Both queries returned DEMO01|present|85.25. Database runtime privilege checks denied audit UPDATE and allowed score INSERT. Local Gunicorn and Caddy with trusted test CA returned 200 for healthz, readyz and app.js, 401 for anonymous me. Production Django check warns about HSTS subdomains and preload, intentionally disabled on private LAN.

## Review record

|Pass|Finding or scope|Outcome|
|---|---|---|
|1 Completeness|Physical rollout and scheduled jobs|Open, see OPERATIONS.md|
|2 Rules|P2 stale transfer emitted 422|Check version first, regression 409|
|3 Concurrency|Parallel student correction|One 200 and one 409 under PostgreSQL|
|4 Access|Scope, expiry, assignment and self-suspension rules|Tests cover denial and revocation, full route matrix pending|
|5 Inputs|Decimal limits, CSRF, field allowlists, command boundaries|Regression checks and inspection|
|6 Privacy|PII-free metrics, Git-visible secrets, audit grants|Redacted scan and grants checked|
|7 Database|Overlap exclusion, result checks, transactional batch|Fresh migration and rollback exercised, query plans at scale pending|
|8 Client performance|Directory and audit previously accumulated all pages|Paged controls added. Subsequent reviews also paged class, staff and enrollment lists|
|9 UX|Browser registration through report|Desktop and mobile widths checked on selected screens. Full state matrix open|
|10 Accessibility|P2 ambiguous teacher selector|Explicit accessible label fixed, browser retested. Manual review pending|
|11 Operations|Read-only Gunicorn control socket directory|Disable optional control socket. Health and readiness tested|
|12 Hygiene|Code formatting and strict client types|Local checks passed. Python static type analysis and mutation testing outstanding|

[INSPECTED-ONLY] Implementation inventory in README.md, docs/API.md and docs/OPERATIONS.md. Schema in sis/migrations/0001_initial.py and 0002_integrity.py. Config names SIS_SECRET, SIS_HOST, SIS_ZONE, SIS_LOCAL, PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE, BACKUP_DIR, RECIPIENT, DB_CONTAINER, RESTORE_DB. No secret values in documentation.

[NOT RUN / BLOCKED] No physical school clients, production hostname, managed trust store, off-host backup medium or permission for real records available. Follow docs/OPERATIONS.md before live use. No third-party integrations, native apps, deployment or GitHub publication authorized by the implementation brief.

## M6 recovery and two-client review

Scope includes ops/backup.sh, ops/restore.sh, ops/backup_status.py, ops/systemd, ops/drill.sh, test_recovery.py, test_system.py, CI and operations documentation. No new schema or production secrets. GNUPGHOME selects the operator keyring.

|Pass|Evidence and outcome|
|---|---|
|1 Requirements|[INSPECTED-ONLY] FR-06 mapped to restore, audit, scheduling and physical checks. Host acceptance open.|
|2 Domain rules|[VERIFIED-EXECUTION] Freshness tests include 24h, stale, empty, future and symlink cases.|
|3 Concurrency|[VERIFIED-EXECUTION] Competing backup rejected by flock. Publication never overwrites an existing archive.|
|4 Authorization|[VERIFIED-EXECUTION] Separate staff browser contexts, one logout leaves the other active. Root-only backup ownership remains a deployment requirement.|
|5 Inputs|[VERIFIED-EXECUTION] P1 restore started before decryption was checked. Now verifies ciphertext before createdb. Truncated input rejected and the same database name reused successfully.|
|6 Privacy|[VERIFIED-EXECUTION] Restored DB has no active sessions or throttle rows. Audit survived.|
|7 Database|[VERIFIED-EXECUTION] Clean PostgreSQL migrations, repeatable demo seed and comparison of API responses before and after restoration.|
|8 Client performance|[INSPECTED-ONLY] No new runtime client assets or network dependencies. Load targets unmeasured.|
|9 UI|[VERIFIED-EXECUTION] Two Chromium contexts with non-local page requests denied, mobile attendance and desktop report refresh.|
|10 Accessibility|[VERIFIED-EXECUTION] Print navigation hidden and PDF produced. P3 test restored screen mode after printing. Manual screen reader and physical print checks remain.|
|11 Operations|[VERIFIED-EXECUTION] Timer calendar and user-mode unit syntax checked. [NOT RUN / BLOCKED] System-mode verification lacks /run/systemd permission. No service enabled.|
|12 Hygiene|[INSPECTED-ONLY] Recovery tests use disposable resources. No change to student workflows or credentials. External CodeRabbit CLI returned not_authenticated.|

[NOT RUN / BLOCKED] FR-06 remains open until the host operator validates the off-host volume, key custody, service schedule, physical two-laptop WAN-off journey and recovery targets in docs/OPERATIONS.md. The two browser contexts share a cloud machine.

## Recheck after the 17-test M6 run

See docs/AUDIT.md for findings and all chapter applicability decisions. New migration 0003_query_indexes adds six indexes. Python type checks now run in ops/check.sh. ops/verify.sh also runs the isolated drill, secret scan, mutation checks, read benchmark, HTTPS and unit syntax checks. No new production credentials. Physical school rollout, off-host restore and broader NFR acceptance remain open. Use the captured run output for current counts.

## 2026-12-13 · Defensive audit, no new features

Scope remains the original GitHub LAN README and one school per database. Cloud-only changes cover session logout, host and configuration validation, readiness, assignment guards, search input types, draft protection, and bulk grade/attendance persistence with per-record audit events. No schema changes. Initial regression failures and the review map are in docs/SECURITY_REVIEW.md. Run bash ops/verify.sh after sourcing the cloud environment. Physical devices, real data, external authentication and school infrastructure remain outside this run.

## 2026-12-13 · Pagination and recovery follow-up

[VERIFIED-EXECUTION] The initial large-list regression observed three student requests for 52 enrollments. After the fix, one request supplies the profile and first history page. Selector paging keeps the current choice and unsaved form values. The API returns class closure on each enrollment. Verification includes a 375 px browser, saving a teacher from a later page, filtered and true empty states, invalid input, offline draft preservation and one successful registration after reconnecting. Transfer choices reflect the visible page of history. No migration or new external dependency. Physical and manual acceptance gaps in SECURITY_REVIEW.md remain.

## 2026-12-13 · Keyboard and duplicate-name follow-up

[VERIFIED-EXECUTION] The original attendance controls had no accessible description to distinguish two identical names. app.ts now links both attendance and score controls to visible admission identifiers. Chromium checks cover skip navigation, focus after unchanged submissions and saves, error focus, 375 px light and 1440 px dark attendance views, score entry, and database attribution for both students. Physical assistive technology and complete WCAG certification remain outside this cloud run.

## 2026-12-13 · Staff screen accessibility follow-up

[VERIFIED-EXECUTION] test_staff_screen_accessibility in test_audit.py exercises 15 role and screen combinations in both color schemes at 375 and 1440 CSS pixels. It checks axe violations, page overflow, visible form-control and button dimensions, browser errors and unexpected HTTP responses. Expanded staff, enrollment and class forms are included. No application behavior changed. Manual assistive technology checks and school hardware acceptance remain open.

## Narrow screen reflow

[INSPECTED-ONLY] Prior coverage included 375 and 1440 CSS pixels. Remaining check for NFR-04 covers the same screens at 320 CSS pixels and around the mobile layout breakpoint.

[VERIFIED-EXECUTION] The focused Chromium test passed in 9.69 seconds. All 15 screen states passed at 320, 375, 680, 681 and 1440 CSS pixels in light and dark themes. Failure reports now include the width. This checks document overflow and control sizes alongside axe. It does not establish manual zoom, screen reader or hardware acceptance.

## Browser zoom follow-up

[INSPECTED-ONLY] The prior viewport tests cover reflow. Native browser zoom during staff navigation needs separate verification.

[VERIFIED-EXECUTION] Both test_native_zoom cases passed in 5.16 seconds using temporary Chromium profiles. At 200% and 400%, the test verifies device pixel ratio, 640 and 320 CSS pixel widths respectively, and no document overflow across sign-in, the student list, a student record and sign-out. The first extension-based harness timed out waiting for its worker and was removed. These automated checks leave manual zoom, screen reader and physical LAN acceptance open.

## Registrar record selection

[INSPECTED-ONLY] Attendance and scores have admission descriptions. Verify that registrar record buttons identify students with identical names.

[VERIFIED-EXECUTION] test_registrar_record_descriptions failed with an empty accessible description. After linking each Open record button to the visible name and admission number, the focused test passed in 2.61s. It verifies both descriptions and opens 099 with Enter. Manual speech output remains unverified.

## Repeated report and score actions

[INSPECTED-ONLY] Registrar selection is covered. Check report and score selection with multiple rows and keyboard activation.

[VERIFIED-EXECUTION] Both test_row_actions cases reproduced empty descriptions. app.ts now shares rowAction across record, report and score buttons. The first rerun showed the existing decimal display (10.00 points). After correcting the test expectation, both cases passed in 4.47s, including Enter activation for Science and the earlier Blue enrollment. Manual speech verification remains open.

## Class controls

[INSPECTED-ONLY] Row actions are covered. Check repeated class names across terms for registrar and teacher controls.

[VERIFIED-EXECUTION] Attendance and Manage class had empty descriptions in Chromium. After linking class controls to the heading and teacher/date line, both test_class_controls cases passed in 4.58s. At 375px, Enter loads the earlier Blue term's roster or attendance and the test checks the corresponding response and heading. The registrar test waits for the initial Students view before navigation. Manual speech and physical LAN checks remain open.

## Enrollment term selection

[INSPECTED-ONLY] Class options already display term dates. Verify persisted selection and the repeated end-date controls in enrollment history.

[VERIFIED-EXECUTION] test_same_name_enrollment_terms reproduced an empty End enrollment description. The shared describeControls helper links the disclosure, date field and submit button to the visible class and dates. The focused test passed in 3.49s at 375px. It creates a future enrollment through the UI, shortens it with Enter and checks both terms in PostgreSQL. Manual speech and physical LAN acceptance remain open.

## Transfer recovery

[INSPECTED-ONLY] API transfer coverage exists. Verify mobile source selection, correction after an invalid transfer date and persisted boundaries.

[VERIFIED-EXECUTION] Invalid transfer dates returned a generic 422. The source selector now displays both dates and the response explains the valid interval, same-class selection or a one-day source. Three focused tests passed in 3.89s. The 375px browser test checks alert focus, retained selections, unchanged history via the API, and both PostgreSQL periods after correction. An initial in-browser ORM assertion triggered Django's async guard, so the test reads the API during browser activity and queries PostgreSQL after closing Playwright.

## Recorded attendance and score boundaries

[INSPECTED-ONLY] Transfer retry after invalid input is covered. Verify conflict messages, retained records and correction when recorded work limits a date change.

[VERIFIED-EXECUTION] Four new cases reproduced the generic 409 message. The existing rejection preserved data. shorten now reports the latest recorded date and distinguishes editing an end date, starting a transfer and enrolling separately after the last day. Five focused tests passed in 7.91s including both date orderings and 375px retry with either attendance or a score. No schema change.

## 2026-12-13 15:02 UTC · M6 reconciliation start

[INSPECTED-ONLY] Previous evidence covers 62 tests, loopback reads and a synthetic recovery. Remaining cloud work includes two-client registration through marks, comparing restored counts, recovery timing, class-save workload and final verification. Physical host acceptance stays separate.

## 2026-12-13 15:08:31 UTC · Final M6 cloud checkpoint

[VERIFIED-EXECUTION] bash ops/m6.sh exited 0. See M6-verification.log and ANTIGRAVITY_HANDOFF.md for reproduction. This entry supersedes earlier progress counts.

|Check|Result|
|---|---|
|Dependencies and static checks|uv lock, npm inventory, Ruff, Prettier and mypy on 26 files passed|
|Build and database|TypeScript emitted, Django checks passed, all three migrations applied, no drift, static collection passed|
|Functional and browser|63 passed in 67.87s. Includes local-origin registrar/teacher workflow, score after sign-in, print PDF text with zero and ungraded, operator snapshot and freshness failures|
|Recovery|Disposable encrypted backup current, corrupt input rejected, eight counts and report matched, ephemeral sessions and counters excluded. Restore through comparison 1s on one synthetic student|
|Load|Three benchmark tests passed in 31.47s. Separate paced runs at 10/s, 20 accounts, 100 requests each. Read p95 39.40 ms. Save p95 92.66 ms with 50 rows per save. Test-client login p95 106.80 ms. 200,000 attendance rows and 5,000 attendance audit events checked|
|Browser lab|375 and 1440px student directory LCP 116 ms each, shift sums 0.0753 and 0.0230, longest reported events 16 ms, search feedback frame 10.7 and 11 ms|
|Transport|Loopback TLS health, readiness and JS 200, anonymous profile 401, tokenless login 403. Private host W005 and W021 remain|
|Scheduling|Shell syntax, user-mode unit verification and daily 01:00 UTC timer expression passed. No job enabled|

[INSPECTED-ONLY] docs/ARCHITECTURE_RECONCILIATION.md records plan differences, workload limits and operational decisions. Only the cloud functional scope passed. [NOT RUN / BLOCKED] FR-06 physical acceptance, off-host recovery, privileged operator review, field performance and manual accessibility remain open. No publication or live rollout.

## 2026-12-13 · v0.1.1 report printing

[INSPECTED-ONLY] M6 verified a short PDF. The print button currently calls window.print on a paginated view. Verify completeness from a later results page.

[VERIFIED-EXECUTION] 2026-12-14. The original print action saw 50 of 106 assessments on page two. Two regression tests passed after the fix. Chromium recorded 106 rows at beforeprint, and PDF text contained every numbered assessment once, 105 ungraded results and a zero. Offline generation stopped before printing and succeeded after reconnecting. API boundary cases covered invalid parameters and 1,000 versus 1,001 assessments. The cap bounds memory use. Physical printing remains open.

## 2026-12-14 · Cloud CI parity, runtime role & audit closures

[VERIFIED-EXECUTION] Hosted GitHub Actions run `49225898002` (commit `ef87623` on branch `release-readiness/ci-and-audit-closures`, `3m 2s`) verified the updated `.github/workflows/check.yml`, `ops/runtime.sql`, `ops/drill.sh`, `test_audit.py`, `benchmark.py`, and `docs/OPERATIONS.md`:

|Check|Result|
|---|---|
|Static, audit & build|`ops/check.sh` passed with `poppler-utils` (`pdftotext`) installed: Ruff lint/format (34 files), Prettier, `mypy` (26 files), `tsc`, Django check, migrations check, `collectstatic`, `npm audit` (0 high+), `pip-audit` (0 known)|
|Functional & browser tests|69 passed in `74.21s` (`test_audit.py` adds HTTP `413`/`415`/non-finite JSON/role-body `403`, two-browser remote session revocation + temporary expiry, `America/New_York` DST/leap-day `2024-02-29` & `2026-03-08`, and forced-password-change / validation-alert / print-mode accessibility checks)|
|Recovery & `sis_runtime`|`ops/drill.sh` passed (`1s` restore reconciliation, corrupt copy rejected, 8 table counts & report matched); `ops/runtime.sql` applied on `sis_restore_drill` as `sis_runtime` with API `200`/`204` verified and `UPDATE sis_audit`, `DELETE FROM sis_audit`, `DELETE FROM sis_student` denied|
|Mutations, TLS & scan|`ops/mutations.py` 3/3 detected; `ops/https_check.sh` returned `200` (`/healthz`, `/readyz`, `/assets/app.js`), `401` (`/api/v1/me`), `403` (`/api/v1/login`); Gitleaks `no leaks found` (~569.80 KB); `bash -n ops/*.sh` and `systemd-analyze` passed|
|Benchmarks|`benchmark.py` 4 passed in `40.39s`: read p95 `15.60 ms`, login p95 `78.95 ms`, 200k-row save p95 `22.43 ms`, mixed 50-read/50-save load (`10/s`) `read_p95=15.92 ms` and `write_p95=22.09 ms`, Chromium `375`/`1440`px LCP `84`/`68 ms`|
|License inventory|59 Python packages in `.venv` (`Django` BSD-3-Clause, `argon2-cffi`/`gunicorn`/`whitenoise` MIT, `psycopg`/`psycopg-binary` LGPL-3.0-only, dev-only `hypothesis`/`certifi`/`pathspec` MPL-2.0 & `text-unidecode` Artistic) and 3 npm dev packages (`typescript` Apache-2.0, `prettier` MIT, `axe-core` MPL-2.0)|

[NOT RUN / BLOCKED] Physical two-laptop WAN-off LAN trial, real off-host `/mnt/sis-backup` media, separate key custody, live `systemd` timer execution, physical print/screen-reader accessibility, and school authorization remain open per `docs/OPERATIONS.md`.

## Integrated M1–M6 build · 2026-12-26

[INSPECTED-ONLY] Base cb35bb3 includes merged PRs 7, 8 and 10. The six features exist. Remaining integration check follows synthetic records created through the staff API into the restored database and verifies the report and audit history under sis_runtime. Physical acceptance remains separate.

[VERIFIED-EXECUTION] The isolated integration drill restored the original seeded scenario and the API-created scenario. Exact report and audit-write comparisons passed with sis_runtime. Standalone restore through reconciliation took 7s on synthetic data. This is a cloud functional check. Host recovery objectives and manual acceptance remain open.

## 2026-12-26 · CampusOS full application UI redesign

[VERIFIED-EXECUTION] Branch `design/alphabet-design-system` safely stashed its staged PR #10 leftovers before merging fetched `origin/main` (`ca43d7e`, which includes the Playwright `Page.printToPDF` fix `cb35bb3`). No merge to `main` and no force-push. The complete staff shell and workflow styling now covers responsive navigation, page headers, surfaces/cards, record rows, forms, feedback, reports, dark/forced-color/reduced-motion modes and accessible confirmation dialogs. CampusOS identity and same-origin/LAN data behavior remain; no dependency or paid asset/service was added.

|Check|Result|
|---|---|
|TypeScript and formatting|`npx tsc` passed; Prettier check passed for `app.ts`, `assets/site.css` and `tsconfig.json`; Ruff check and format check passed (38 files).|
|Django and static assets|`manage.py check` passed with no issues; migration check reported no changes and warned that PostgreSQL history could not be checked; `collectstatic --noinput` passed. A rendered `GET /` smoke returned 200 with CSP and CampusOS shell.|
|Browser/UI|Local Chromium sign-in smoke passed 10 width/theme combinations (320, 375, 680, 681, 1440 px; light and dark): axe 0 violations, no horizontal overflow, no control below 44 px and no external requests.|
|Tests|`test_ops_and_identity_hardening.py`: 4 passed. Combined `test_audit.py test_ops_and_identity_hardening.py test_system.py`: 18 passed, 50 database-setup errors because no PostgreSQL service is available. Full `pytest -q` stopped at collection because Windows Python lacks POSIX `fcntl` required by `test_recovery.py`.|
|Other checks|Mypy 2.4.1 exited with an internal `NewSemanalDjangoPlugin` error. `ops/check.sh`/`ops/scan.sh` full cloud workflow remains unverified here; this Windows environment has no PostgreSQL or Docker and must not install tooling outside the cloud workspace.|

[NOT RUN / BLOCKED] Full PostgreSQL-backed/browser regression suite, recovery suite, mypy and container-backed secret scan must be rerun in the approved Linux cloud workspace before release. This is exact local evidence, not a release sign-off.

## 2026-12-26 · GitHub accessibility and layout-stability follow-up

[VERIFIED-EXECUTION] GitHub Actions run `51979589755` on `11f2e8a` completed static checks and then reported `70 passed, 3 failed`: the staff-screen and keyboard accessibility tests found axe color-contrast violations while color-scheme changes animated control backgrounds; nav/disclosure hit targets were 42 px. No assertions were changed. Removing background-color transitions and setting nav/disclosure minimums to 44 px eliminated the color violations in subsequent runs.

[VERIFIED-EXECUTION] Run `51985721822` on `1782502` reported `72 passed, 1 failed`; its remaining screen test measured nav buttons at `43.99999…` px against the unchanged `<44` assertion. Raising nav targets to 46 px fixed the rounding boundary. Run `51986210323` on `7fd6c2f` passed the 73 functional/browser tests, then failed the later browser lab benchmark: `test_browser_timing` measured LCP 76 ms but CLS `0.2522459` at 375 px (limit 0.1). The authenticated startup banner briefly appeared and disappeared while `me` and the role landing screen loaded.

[VERIFIED-EXECUTION] Run `51987259391` on `a1a838e` confirmed the startup CLS repair; its only remaining failure was an expanded `<summary>` at `43.99994` px against the unchanged 44 px target assertion. Disclosure targets are now 46 px. The final follow-up suppresses only the transient “Working…” notice during initial boot (the connecting state and error alert remain), and reserves the authenticated nav/content shell to prevent footer movement during role-page hydration. Local TypeScript, Prettier, Ruff, Django check and `test_ops_and_identity_hardening.py` passed; browser checks reported axe 0 violations and no targets below 44 px across 130 synthetic screen/viewport/theme combinations, with 0 startup layout shifts for admin, registrar and teacher.

[VERIFIED-EXECUTION] Final redesign head `7fe13ec40a677805854b15e0a821236d85a0944d` passed both GitHub Actions triggers: push run `51987777452` and PR run `51987781291`. The complete Linux/PostgreSQL `ops/check.sh` run reported 73 passed in 94.68s; the later verification phase passed all 4 benchmark tests in 43.99s, mutation checks, restore/runtime-grant verification, loopback TLS, secret scan (`no leaks found`) and host unit checks. Chromium timing samples: 375 px LCP 148 ms, CLS 0, longest event 16 ms, feedback 8.1 ms; 1440 px LCP 144 ms, CLS 0, longest event 40 ms, feedback 9.1 ms.

## 2026-12-26 · Recovery, identity and Android/LAN diagnostic hardening

[INSPECTED-ONLY] Review found no Android-host connectivity runbook in this checkout. Existing `restore.sh` verified GPG decryption before database creation but did not validate the decrypted PostgreSQL custom archive first; a valid encrypted non-archive could leave an empty restore database. Existing session coverage did not assert the complete linked-account/reset/password-change/logout/suspension lifecycle across multiple sessions.

[VERIFIED-EXECUTION] `test_ops_and_identity_hardening.py`: 4 passed. Ruff check on `test_recovery.py`, `test_system.py` and `test_audit.py` passed; `py_compile` passed for changed Python tests and touched Python modules; Django `check` reported no issues; `git diff --check` passed. Four new recovery-script regression functions passed under WSL with synthetic payloads and fake GPG/Docker process boundaries: encrypted-output publication and private mode; non-archive rejection before `createdb`; newly created DB cleanup after restore failure; successful preflight/restore/reconciliation ordering. These shims do not validate actual GPG cryptography or PostgreSQL restoration. New PostgreSQL-backed identity and anonymous-probe regression cases are present but could not execute here.

[NOT RUN / BLOCKED] `pytest -q` stopped at collection because Windows Python has no `fcntl`; `test_audit.py` reported 8 passed and 35 setup errors because PostgreSQL is unreachable on localhost:5432. Docker is not installed/available, and the installed WSL Debian image has neither Django/pytest nor Docker. No packages were installed. Full PostgreSQL-backed suites, the real encrypted backup/restore drill, Django migrations/build checks, and actual Android-to-laptop connectivity remain unverified; follow `docs/OPERATIONS.md` on the supported Linux test host and physical devices.

## 2026-12-27 · CampusOS LAN connection panel

[INSPECTED-ONLY] The LAN application already owns the CampusOS interface.
Reused its Django liveness and readiness views and added a /health alias.
The footer check operates outside record forms, omits cookies and cancels
superseded work. Its manual default avoids polling when unused. No model,
assignment permission, audit-write or deployment topology changes.

[VERIFIED-EXECUTION] TypeScript compilation, Prettier, Ruff, mypy (28 files)
and a redacted Gitleaks scan passed. Added a narrow Chromium test for keyboard
access, connection failures, manual recovery, timed checks and retained input.
The standard PostgreSQL image exceeded temporary local disk capacity.

[VERIFIED-EXECUTION] Local development used PostgreSQL 16 Alpine after a
disk-capacity error with the larger image. Applied migrations and collected
static assets. Two seed_demo runs on sis_demo produced one synthetic student.
Gunicorn returned OK from /health, /healthz and /readyz. Three targeted
PostgreSQL and Chromium checks passed, including 360 px layout, omitted cookies,
database failure, unreachable host, timed recovery and preserving typed input.

[VERIFIED-EXECUTION] Code revision 9b019e8 passed
[school checks](https://github.com/Akshith1560/LAN-based-student-information-system-project-overview/actions/runs/52151448486)
on PostgreSQL 16. All 82 tests and four benchmark checks passed. The restore
drill, three mutation detections, loopback TLS, dependency audits, secret scan
and systemd checks passed. No migrations or dependency updates were needed.

[NOT RUN] Physical phone and school Wi-Fi checks. The readiness probe confirms
schema reachability only. It does not confirm a prior save or test write access.
