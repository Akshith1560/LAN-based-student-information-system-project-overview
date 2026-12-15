# Cloud defensive review · 2026-12-13

Scope is the current source checkout, synthetic PostgreSQL test databases, Chromium and loopback HTTPS. Earlier review entries are historical. Locations below refer to the revised files.

|Severity|Finding and evidence before fixes|Revised source and test|
|---|---|---|
|P0|No confirmed critical defect in the exercised paths|No claim of exhaustive assurance|
|P1|Shared-device logout returned 429 after ordinary writes, leaving the authenticated session live|sis/views.py:133 and sis/identity.py:117–121. Reserve logout from application quotas. test_audit.py:74 checks 204 and deletion.|
|P2|Unconfigured host returned 200|sis/observability.py:13 invokes host validation on every request. test_audit.py:84.|
|P2|Wildcard hostname, weak signing secret, ambiguous mode and invalid timezone passed initial configuration|sis/settings.py:9–33, test_audit.py:318. Validate before serving.|
|P2|Missing score table still returned ready 200|sis/views.py:209–219, test_audit.py:88. Probe all application tables and return 503 on database errors. This checks presence, not every constraint.|
|P2|Switching forms dropped unsaved attendance without confirmation|app.ts:179–202 and test_audit.py:132. Guard changes across forms. Login also notifies sibling tabs at app.ts:241.|
|P2|30 new attendance entries produced 83 application SQL statements|sis/school.py:219–285. Bulk writes under existing locks, one event per record. test_audit.py:98,253,272 cover statement ceiling, stale correction and race. PostgreSQL triggers still perform row-level checks.|
|P2|Incorrectly typed empty filters silently selected the default directory|sis/school.py:56–60, test_audit.py:328. Require text filters before selection.|
|P3|Role denial for an enrollment write was 404 instead of the expected 403|sis/school.py:328–341. Role checks now precede class lookup. No unauthorized write was observed.|
|P3 fixed|Class and teacher dropdowns and enrollment history previously fetched all pages|app.ts:285–328,480–568,606–681 and sis/school.py:46. test_audit.py:342 verifies bounded requests and preserved edits.|
|P3 open|Private host excludes HSTS subdomains and preload|sis/settings.py security settings. Review only if deploying a managed domain.|

## Review map

1. Acceptance. docs/API.md lists the method contract. sis/views.py routes the two shell URLs, two probes and the JSON dispatcher. test_audit.py:159–222 covers denied role and anonymous combinations. No webhooks exist. One school per database means no logical tenant switching or shared-database tenant test.
2. Logic. Student archive and history, inclusive membership dates, assessment maximums, missing versus zero and closed-class rules are in sis/school.py:53–191,288–371. Role lifecycle and forced change are in sis/identity.py:39–173.
3. Concurrency. Examine version checks, ordered enrollment locks, shared transactions, conflict rollback, audit coupling and database exclusion constraints. Concurrent student and class edits are tested. Not every lock interleaving has been simulated.
4. Access. Teacher scope derives from the active assignment. Report lookup starts from the selected student's enrollments. test_audit.py:223–252 covers reassignment, second teacher and mismatched enrollment. Access is checked on requests, not continuously on an already displayed page.
5. Inputs. sis/core.py and sis/views.py validate scalar fields, strict payload keys, duplicate keys, size limits and cursors. CSRF, session and role checks are independent. UI inputs alone are never authoritative.
6. Privacy. Session digests, Argon2, cookie flags, audit metadata, local logging, backup exclusion and secret checks reviewed. Runtime settings are SIS_SECRET, SIS_HOST, SIS_LOCAL, SIS_ZONE and PostgreSQL PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD. DB_CONTAINER, RECIPIENT, BACKUP_DIR, RESTORE_DB and GNUPGHOME are operator settings. The host operator controls proxy isolation, DB grants, secret strength, storage and trust roots.
7. Queries. Identity, counters, enrollment history, student reports, classes, roster, assessment, score and audit paths use ORM filters. Read views use joins and batched lookup dictionaries. Bootstrap and advisory locks, health probes and migration triggers use fixed SQL. See sis/migrations and ops/runtime.sql. Benchmark checks one directory query plan, not every plan.
8. Frontend. No new dependency or UI feature. Search and report pagination, pending control protection and list accumulation reviewed.
9. UI. app.ts:235,252,343,380–381,431,442,486,524,556,626,668,685,731,758 cover login, password, staff, directory, enrollment, classes, gradebook and register forms. Tested representative populated, empty, pending, dirty and success workflows. The app acknowledges saves after commit. No optimistic grade writes. test_audit.py:418 covers empty archive, filtered results, invalid input, offline preservation and successful resubmission. Other partial failures, disabled explanations and state combinations are not exhaustively verified.
10. Accessibility. Chromium layout tests cover selected screens at 320–1440 px. Attendance axe and report print checks are automated. Manual keyboard, assistive technology and full WCAG conformance remain open.
11. Operations. Verify liveness, readiness, TLS, backup restore, migrations and session exclusion. Physical WAN-off clients, scheduled off-host backups and host trust remain unverified.
12. Hygiene. Ruff, Prettier, TypeScript, mypy, dependency audits, Gitleaks and mutation checks run via ops/verify.sh. CodeRabbit CLI reported not_authenticated. No Endor CLI available. No external review or production testing claimed.

### Keyboard and roster follow-up

P2 fixed in app.ts:740–760. Identically named students shared indistinguishable control labels. The visible admission number now supplies the accessible description for each status and score control. test_keyboard_same_name_roster in test_audit.py checks keyboard navigation, accessible descriptions, focus, layout, axe results and persistence to the intended enrollment. test_registrar_recovery also checks focus for validation and connectivity errors. Automated Chromium checks do not establish full screen reader compatibility.

### Automated staff accessibility matrix

test_audit.py:539 exercises the sign-in screen, staff accounts, activity log, password change, directory, archive, student details, report, registrar classes, roster, teacher classes, closed classes, attendance, assessment list and scores. Each state is scanned in both light and dark themes at 375 and 1440 CSS pixels. The test checks visible buttons, summaries, inputs and selects against the project target of 44 by 44 CSS pixels. It checks page overflow, axe violations and browser errors. This covers selected synthetic data and expanded forms in Chromium. It does not certify manual WCAG conformance or every error state.

### Cloud CI parity, runtime role & boundary follow-up (2026-12-14)

Verified in hosted GitHub Actions run `49225898002` (`ef87623` on `release-readiness/ci-and-audit-closures`, `69` tests + `4` benchmarks):
- `ops/runtime.sql` dynamically grants `CONNECT` to `current_database()`, and `ops/drill.sh` exercises `sis_runtime` on `sis_restore_drill` while confirming `UPDATE sis_audit`, `DELETE FROM sis_audit`, and `DELETE FROM sis_student` raise `ProgrammingError`.
- `test_audit.py` now covers `413` oversized body, `415` content type, `NaN`/`Infinity` JSON constants, role-denied valid bodies (`403`), two-browser remote session revocation on password reset, temporary-password expiry, `America/New_York` DST/leap-day date gating, and forced-password-change / validation-alert / `@media print` accessibility checks.
- Physical LAN trust, off-host encrypted storage, offline GPG key custody, live `systemd` timers, manual assistive technology testing, and external authenticated CodeRabbit/Endor scans remain open.
