# Architecture reconciliation · 13 December 2026

Read alongside the original proposal in BLUEPRINT.md and the execution record in PROJECT_LEDGER.md. The GitHub README defines one LAN host and two or more browser laptops. Cloud testing leaves school deployment open.

## System as built [INSPECTED-ONLY]

Browser → Caddy on the LAN with a private CA → loopback Gunicorn on 9100 → Django 5.2 application → PostgreSQL 16. The browser receives a Django HTML shell, local CSS and compiled TypeScript. Staff use one same-origin application. No third-party student-data service is required. The only deployment exercised here is a cloud simulation with synthetic data.

|Plan|Implementation and change from proposal|Consequence|
|---|---|---|
|ADR 1, rendering|templates/index.html, app.ts and assets/site.css implement DOM forms and JSON navigation. Server-rendered forms, full-page routes and URL-backed filters were proposed. The deployed palette is green with light and dark themes.|JavaScript is required. Refresh returns to the role landing screen. Unsaved drafts live in memory. No parallel HTML submission path.|
|ADR 1, organization|One Django project. sis/views.py dispatches requests, identity.py manages staff, school.py handles school transactions, core.py validates data. docs/API.md describes the implemented endpoints.|Change DTOs, UI and tests together. Batch writes return a list. Paged reads return an object with data and pagination.|
|ADR 2, storage|Ten domain models in sis/models.py. Three migrations implement relational storage, overlap exclusions, cross-table checks and indexes. Development PostgreSQL runs in Docker on loopback TCP. Session uses seen and expires, counters use a key and minute, student prefix index uses uppercase.|Use the migrations as the schema authority. Expired rows are cleaned during login. A private database socket and independent scheduled cleanup were proposed.|
|ADR 3, operations|Local staff accounts, Caddy configuration and one database per school. ops/runtime.sql is for a separate runtime login. The backup script invokes the container operator via Docker.|The backup operator has broader privileges than the proposed read-only identity. Review this difference before rollout. Keep the web service separate. No school deployment, off-host volume or trust provisioning was performed.|
|Delivery|pytest, Chromium, axe, synthetic HTTP load in benchmark.py and a shell recovery drill. The GitHub workflow runs a subset. Locust and automated release rollback were proposed. Rollback remains an operator procedure in OPERATIONS.md.|Record the exact artifact and backup before any host change. A cloud check does not prove CI ran remotely.|

## Requirements and evidence

|Requirement|Cloud check|Remaining acceptance|
|---|---|---|
|FR-01–03|Staff workflows, registrar directory, enrollment, transfers and two-browser refresh in test_system.py and test_audit.py|School roles, retention and identity procedures|
|FR-04–05|Attendance and marks saved, teacher signs back in, registrar refreshes and generates PDF. Separate print test checks zero and ungraded text.|Physical print and assistive technology|
|FR-06|Admin activity view, two isolated browser contexts limited to application-origin requests, disposable encrypted backup and restore, eight table counts and report equality|Two laptops on actual LAN with WAN disconnected, real storage, key custody, scheduler and recovery sign-off|
|NFR-01|Freshness checks, corrupted archive rejection, timed synthetic restore, systemd syntax and calendar|99.5% staffed-hours uptime, 24-hour recovery point and two-hour recovery at school scale require host evidence|
|NFR-02–03|Separate paced loopback read and write workloads, 20 accounts each, 10 scheduled requests/s. 1,000 students and 200,000 final attendance rows for writes. Login timings use Django test client. Browser samples on Students and Search.|Production latency and growth, mixed traffic and field Web Vitals remain unproven. The browser measures LCP, layout shift sum excluding recent input, longest reported interaction event and time from submit to the next animation frame after the progress message. These are lab samples.|
|NFR-04–05|Automated keyboard, zoom, axe and local-only request checks. No live student data used.|Manual WCAG evaluation, school privacy review, log retention, data lifecycle and operator approval|

The cloud run covers selected acceptance paths. It does not certify every proposed design detail or give permission to process school records.
