# LAN Student System Design · Phase A and B proposal

[INSPECTED-ONLY] The owner supplied the project name. The original README specifies LAN topology and web delivery. Everything below is proposed for approval. No live student data.

## A · Outcome and acceptance matrix

A registrar enters a student once. A teacher on another laptop sees the correct roster on refresh, saves attendance and marks, and can verify the result after signing in again, even with internet disconnected. A disconnected LAN client cannot commit.

|ID|Journey and exit condition|Slice|
|---|---|---|
|FR-01|Host operator bootstraps the first admin locally. Admin provisions named staff, changes roles, resets access in person and suspends accounts. Login, password change and logout revoke obsolete sessions.|M1|
|FR-02|Registrar creates, finds, corrects and archives a student. Duplicate admission numbers and stale edits leave stored data intact.|M2|
|FR-03|Registrar opens a dated class, assigns a teacher, enrolls or transfers students and closes the class. Refresh on a second client shows only its assigned roster.|M3|
|FR-04|Assigned teacher saves daily attendance, corrects it with a reason and sees missing entries distinctly from absence. One invalid row rolls back the batch.|M4|
|FR-05|Teacher records assessments and scores. Registrar prints a student report showing attendance totals and per-assessment scores, with missing marks distinct from zero.|M5|
|FR-06|Admin inspects audit history. Operator restores a backup on an isolated host and reconciles counts and sample reports. Two LAN clients complete the journey without WAN.|M6|

### Permissions and recovery

Anonymous visitors see login and minimal health only. An authenticated account pending password change can change it or log out only. Admin manages accounts and reads audit metadata. Registrar manages students, classes and enrollments and reads reports. Teacher reads minimal assigned rosters and assessments, writes attendance and scores only for assigned open classes. Roles are exclusive. No implicit admin access to grades. No student, guardian, public signup, support impersonation, API client, webhook or superadmin access. Host operator is a privileged infrastructure trust boundary with local bootstrap and recovery duties. Scheduled backup identity can read the DB and write encrypted backups only.

Onboarding uses an in-person temporary password with forced change. Lost access requires identity verification by admin, reset and immediate session invalidation. Last-admin recovery requires authorized host access. Offboarding reassigns classes and revokes sessions before departure. End enrollments before archival. Historical reports persist. Registrar routes correction, export and deletion requests through school authorization and retention review. No automatic hard deletion. Resolve legal basis, jurisdiction, retention and backup expiry before real data.

### Proposed targets, measured later

- NFR-01. 99.5% during staffed hours. Recovery point ≤24 h and restore ≤2 h with encrypted daily off-host backups, separate recovery key and monthly restore drill. A single laptop remains a failure point.
- NFR-02. At 20 active clients and 10 requests/s on LAN, ordinary read p95 ≤300 ms, class save p95 ≤1 s, interaction feedback ≤100 ms. Measure login separately. LCP ≤2.5 s, INP ≤200 ms, CLS ≤0.1.
- NFR-03. Baseline 1,000 students × 200 days = 200k daily rows/year, allow 2 GB/year initially. At 10× and 100× model 2M/20M rows, 200/2,000 clients, 100/1,000 requests/s and 20/200 GB per year. Benchmark before expansion. Existing host, no recurring SaaS budget assumed.
- NFR-04. WCAG 2.2 AA, keyboard and mobile browser parity. English first, Unicode names.
- NFR-05. No external student-data flows, no private browser cache or PII in operational logs. Verify denied actions leave records unchanged. No compliance certification assumed.

### STRIDE and acceptance probes

|Risk at boundary|Control and evidence required|
|---|---|
|Spoofed staff or LAN host|Trusted host certificate, Argon2id, rotating Secure HttpOnly SameSite cookies, 15 min idle and 8 h absolute expiry. Check revoked sessions fail.|
|Tampered roster or stale form|CSRF, strict fields, transactional version checks. Concurrent edits yield one winner and visible conflict.|
|Repudiated change|Append-only audit written with change, separate DB privileges and protected off-host copies. Match request ID, actor, target and reason code.|
|Information disclosure|Assignment filters, minimal projections, escaped output, no-store, restrictive CSP and no framing. Compare two teachers' visible data and logs.|
|Denial of service|Request, pagination, batch, connection and query caps. Check overload returns bounded errors and recovers.|
|Privilege elevation|Check active role and assignment on every request inside write transaction. Revoke sessions on role change. Verify lost assignment denies even an open tab.|

### Boundary test catalogue

- Preserve admission leading zeros. Normalize Unicode NFC and trim. Reject blank, overlong, control or multiline labels. Test accents, emoji, RTL, literal search metacharacters, case collisions and markup as text.
- Exact decimals only. Reject negative, excess precision and above-maximum scores. Zero is valid. Missing is ungraded. No currency, tax or FX in scope.
- Server clock and school IANA zone determine today. Test leap days, month end, DST, midnight and client clock skew. Use calendar dates inclusive, no future attendance.
- Test 0, 1, 50, 51 and 100 records, invalid cursors and inserts during paging. Use stable IDs and restart after filter change.
- Double submit, stale tabs, revocation, dropped reply, slow or reversed reads, timeout and mid-batch failure require re-read, explicit retry or conflict. Keep drafts in tab memory only until logout or expiry. Never silently overwrite.
- Refuse uploads and unsupported content types, including empty, spoofed, oversized, interrupted or path-like files. No bulk import, media, external callbacks or payment retries.
- Reject duplicate accounts, concurrent last-admin removal, assignment to suspended teachers, overlapping enrollments and edits of closed records. Preserve historical references.

## B · Architecture and decisions

    Staff browsers (laptop, phone) → trusted LAN HTTPS → Caddy on host
      → loopback Gunicorn / Django → session + CSRF + rate checks
      → application services → domain policies ← ORM adapters → private PostgreSQL
      → HTML or JSON response after commit
    Host timer → encrypted DB backup → removable off-host storage
    Local health and scrubbed metrics ← app and DB

ADR 1. For a single host use Python 3.12, Django templates, forms, ORM and small strict TypeScript enhancements. Server rendering avoids SPA synchronization and a second deployment. Full page navigation costs a round trip. Use shared handlers for form and JSON representations. Server owns data, URL holds non-sensitive filters, memory holds drafts. Cancel stale reads and broadcast logout.

ADR 2. PostgreSQL over SQLite for concurrent class writes, exclusion constraints and transactional locks. Extra service to maintain. One database per school with private socket and least privilege. Indexed exact/prefix search, no vector store. DB-backed sessions and rate counters. No shared response cache, broker, CDN, object store or external APIs. Bundle all assets locally.

ADR 3. Local accounts over cloud identity for WAN independence. Requires supervised recovery. Use a managed LAN hostname, trusted local CA, firewall limited to staff network and host disk encryption. Linux host assumed. Payments, email, AI, SSO, native apps, fees, imports, guardian portal and multi-school support require separate scope and privacy decisions.

### Planned tree and dependencies

    AGENTS.md, README.md, MANUAL_SETUP_CHECKLIST.md
    manage.py, pyproject.toml, uv.lock, package.json, package-lock.json
    config/                 settings, routes, WSGI, startup checks
    sis/
      identity/             staff, sessions, limits
      registry/             student, class and enrollment
      attendance/           daily marks
      assessment/           assessments and scores
      reporting/            read-only projections and print
      audit/                event recording and inspection
      shared/               errors, clock, pagination, transaction support
    templates/              shells, primitives and feature pages
    assets/{styles,ts,icons}/ local source assets
    tests/{unit,integration,contract,browser,load}/
    ops/{host,backup,ci}/    service, restore and validation scripts
    .github/workflows/      CI
    docs/                   ledger, capabilities, blueprint, API, architecture, operations

Each feature owns transport, application, domain, infrastructure and migrations directories. Transport parses and maps responses. Application owns authorization, units of work and domain calls. Pure domain depends on no framework. Infrastructure implements repository ports. Reporting reads scoped projections. No direct cross-feature writes.

### Proposed relational model

Application tables below. Each has id bigint identity PK. All columns required except ?. Ref = bigint FK ON DELETE RESTRICT unless specified. Index all FKs and unique keys. V = version bigint positive default 1 incremented on change. T = timestamptz UTC, D = date, S(n) = varchar(n) trimmed nonblank. State lists are checked enums. Framework migration metadata is outside this domain model.

|Table|Columns besides id|Additional rules and indexes|
|---|---|---|
|staff|username S(64), password_hash S(255), role admin/registrar/teacher, active bool, must_change bool, temporary_until T?, V|unique lower(username), temporary expiry required iff forced change, index(role,active)|
|session|digest bytea unique, staff Ref staff CASCADE, issued T, seen T, expires T|32-byte token digest, issued ≤ seen ≤ expires, index expires|
|rate_bucket|scope_hash bytea, window_start T, hits int|unique(scope_hash,window_start), hits ≥0, index window_start|
|student|admission S(32), name S(150), archived bool, V|uppercase ASCII admission unique, index(archived,lower(name),id) with prefix operator class|
|class_group|label S(80), starts D, ends D, teacher Ref staff, closed bool, V|unique(label,starts), starts ≤ ends, index(teacher,closed,id)|
|enrollment|student Ref student, class_id Ref class_group, starts D, ends D, V|inclusive bounds within class, starts ≤ ends, GiST exclusion on equal student and overlapping daterange via btree_gist, index(class_id,starts,id)|
|attendance|enrollment Ref enrollment, day D, status present/absent/late/excused, V|unique(enrollment,day), day in enrollment|
|assessment|class_id Ref class_group, title S(100), day D, maximum numeric(7,2), V|unique(class_id,day,title), maximum >0 and finite, day within class|
|score|assessment Ref assessment, enrollment Ref enrollment, points numeric(7,2), V|unique(assessment,enrollment), finite 0..maximum, same class and enrolled on assessment day|
|audit_event|actor Ref staff?, action S(64), entity S(40), target bigint?, reason S(32)?, request_id uuid, occurred T|system or failed login may lack actor, index(request_id), index(entity,target,occurred), index(occurred,id), no update/delete grants|

Session cookie holds a random opaque key. CSRF uses a separate protected cookie and submitted token. Purge expired sessions and counters on schedule. Cross-table rules use transaction locks and constraint triggers. Lock staff, class, student, enrollment, assessment then dependent rows in ascending ID order. Reject interval edits that invalidate history.

Staff forced-change → active → suspended → forced-change on reset/reactivation. Role change revokes sessions. Never remove last active admin or suspend a teacher with open assignments. Student active ↔ archived only without current or future enrollment on archive. Class open → closed after end date, terminal. Enrollment scheduled → current → ended by date. Transfer shortens old period to day before new start and inserts new period atomically. No retroactive orphaning. Attendance and scores missing → recorded → corrected with reason. Closed classes freeze records. Assessment definition immutable after creation. All unspecified state changes forbidden.

### Transport contract

Same-origin /api/v1 prefix except probes. HTML pages use the corresponding GET paths without prefix and shared services, with POST forms returning 303 on success. Login page GET /login supplies CSRF. Root redirects to role home. JSON reads 200, creates 201, commands 204 unless a result is named. DTOs use table fields excluding secrets, session data and internal staff flags except must_change. IDs and decimals serialized as strings. Dates ISO. Lists return {data,pagination:{nextCursor,hasMore}}. L = optional signed after cursor and limit 1..100 default 50 sorted by id. V required for existing mutations. Batches ≤100 distinct rows with expected version 0 for creation. Never accept unknown keys.

A admin, R registrar, T assigned teacher, U active staff, P public. Per minute tiers H 60/IP, F 5/account and 20/IP, Q 120/user, W 30/user, X 5/user. All writes require CSRF. Reads safe. Creates use listed natural uniqueness or exclusion constraints, duplicates return 409. Versioned updates reject repeats with 409. After ambiguous failure reread before retry. Login rotates, logout revokes, password changes invalidate sessions. No automatic mutation retries.

|Method and route|Access/tier|Input → output|
|---|---|---|
|GET /healthz, /readyz outside prefix|P H|none → status only, readiness checks DB|
|POST /login|P F|username,password → role,must_change and cookie|
|POST /logout|U W|none → revoke current session|
|POST /password|U F|current,new → revoke all|
|GET /staff|A Q|L → staff list|
|POST /staff|A W|username,role,temporaryPassword → staff|
|POST /staff/{id}|A W|V and one of role, suspend, reset with temporaryPassword → staff|
|GET /students|R Q|L,archived → students|
|POST /students/search|R Q|L,namePrefix or admission → students, read only|
|POST /students|R W|admission,name → student|
|GET /students/{id}|R Q|none → student and enrollment history paged by L|
|POST /students/{id}|R W|V,name or archived → student|
|GET /classes|R,T Q|L,closed → scoped classes|
|POST /classes|R W|label,starts,ends,teacher → class|
|POST /classes/{id}|R W|V,teacher or close → class|
|GET /classes/{id}/roster|R,T Q|day,L → enrollment id,V,admission,name|
|POST /classes/{id}/enrollments|R W|student,starts,ends,optional prior enrollment id and V for transfer → enrollment|
|POST /enrollments/{id}|R W|V,ends → enrollment|
|GET /classes/{id}/attendance|T Q|day,L → roster with nullable status,V|
|POST /classes/{id}/attendance|T W|day,rows[enrollment,status,V,reason?] → saved rows|
|GET /classes/{id}/assessments|T Q|L → assessments|
|POST /classes/{id}/assessments|T W|title,day,maximum → assessment|
|GET /assessments/{id}/scores|T Q|L → roster with nullable points,V|
|POST /assessments/{id}/scores|T W|rows[enrollment,points,V,reason?] → saved rows|
|GET /students/{id}/report|R X|enrollment,L → name,admission,class,period,status counts,paged assessments with maximum and nullable points, printable HTML per page|
|GET /audit|A Q|L,optional action → audit events|

Registrar selects teachers via a minimal active-teacher selector on the classes page and GET /teachers (R Q, L → id and username only). First admin created by local interactive command only. Do not log names, query values or credentials. Error body {success:false,error:{code,message,details?,requestId}}. Common errors 400 malformed, 401 login required or invalid credentials, 403 forbidden/CSRF, 404 absent or outside assignment, 409 stale/duplicate/invalid transition, 413 too large, 415 unsupported type, 422 field errors, 429 throttled with Retry-After, 500 unexpected, 503 unavailable.

### Design system and verification plan

Light canvas #F5F7FA, white surfaces, ink #142338, accent #174EA6. Dark canvas #101722, surface #1C2838, text #F4F7FB, accent #9DC4FF. Define semantic status, border, focus and hover tokens centrally and measure AA contrast before approval. System font 16/24 body, 24/30 headings, tabular numerals, 4/8 px spacing, 8 px radius, 44 px targets. Respect reduced motion and forced colors.

Role landing pages lead to staff, student finder or today's classes. Laptop sidebar and table become drawer and labeled cards on phones. Native fields, buttons, date inputs, pagination, breadcrumb, confirmation dialog, alerts and print layout share keyboard focus and live announcements. Test skeleton, populated, empty, no matches, partial, pending, optimistic local selection with rollback, validation, network failure, offline draft, locked and confirmed states. Show “Saved” only after commit. Check 320, 375, 768, 1024, 1280 and 1440 px, keyboard, screen reader, print and overflow.

### Delivery and risk register

Every FR row defines a vertical milestone and acceptance test. Each includes migration, UI, service, real PostgreSQL integration, permissions, rollback, browser persistence and the review and gate checklist in AGENTS.md. M1 proves trusted HTTPS, login, denial after revocation and health probes. M2 tests duplicate races. M3 tests two concurrent transfers. M4 tests dropped replies. M5 checks zero versus missing on print. M6 repeats the full workflow on physical laptops, exercises backup recovery and delivers setup, release and rollback instructions.

Proposed CI runs frozen installs, Ruff, strict typing, dependency and secret checks, fresh migrations, repeatable synthetic seeds, pytest, Hypothesis, browser component and E2E tests with Playwright and axe, production asset build and smoke checks. Benchmark with Locust. Capture sanitized request latency, errors, DB saturation, disk and backup age locally. Release versioned artifacts after backup, use compatible expand/contract migrations and roll back application on failed readiness. Restore only after isolating writes and reconciling data.

|Top failure|Mitigation and release evidence|
|---|---|
|Host sleeps or fails|Disable sleep during service, verify restart and timed restore|
|Clients cannot resolve or trust host|Reserved address, local DNS and CA trust check on both laptops|
|Student records exposed|Scoped queries, private logs, no external telemetry, denial matrix|
|Concurrent edits lost|Version checks, atomic writes and two-client race test|
|School policy mismatch|Approve grading, attendance, retention and roles before live rollout|
