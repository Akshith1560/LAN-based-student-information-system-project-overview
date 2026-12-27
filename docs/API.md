# Staff web API

The original route table is in [the blueprint](BLUEPRINT.md#transport-contract). The implemented UI uses the root Django template, a strict TypeScript client and same-origin JSON. There are no parallel HTML form endpoints. See sis/views.py for routing, sis/core.py for DTO validation and signed cursors, sis/identity.py for sessions and staff and sis/school.py for school transactions. PostgreSQL migrations define the deployed schema. Tables have a sis_ prefix. The custom session stores a token digest, seen time and absolute expiry. Staff temporary_until determines whether a password change is due.

GET / sets a CSRF cookie and renders the matching hidden form token. Send that token as X-CSRFToken for JSON POST requests. Refresh the shell after login because the token rotates. Only the shell, sign-in and health endpoints work anonymously. GET /api/v1/me returns the current profile. All following paths are relative to /api/v1. Send IDs, versions and decimals as strings. GET filters are query parameters. Read nextCursor from pagination and supply it as after. Default page size 50, maximum 100.

|Method and path|Input and result|
|---|---|
|POST login, logout, password|username/password → profile, empty object → 204, current/new → 204 and revoked sessions|
|GET staff, teachers, audit|Admin profiles, registrar teacher choices, admin audit newest first with optional action filter|
|POST staff, staff/{id}|username, role and temporaryPassword create a profile. For updates supply version and one of role, suspend true or temporaryPassword.|
|GET students or POST students/search|Optional admission, namePrefix and archived string true/false → paged directory|
|POST students, students/{id}|name and admission create. version plus name or archived boolean edits.|
|GET students/{id}, students/{id}/report|Profile with paged enrollment history. Each period includes the class closed flag, allowing status checks without loading unrelated class pages. Report requires enrollment and returns period, counts and paged assessments with nullable points.|
|GET classes, classes/{id}/roster|Optional closed string true/false → classes. Roster requires day → members.|
|POST classes, classes/{id}|label, teacher, starts, ends create. version plus teacher or close true edits.|
|POST classes/{id}/enrollments, enrollments/{id}|student, starts, ends and optional prior object containing id and version for a transfer. End with version and ends.|
|GET or POST classes/{id}/assessments|Read list or create with title, day, maximum.|
|GET or POST classes/{id}/attendance, assessments/{id}/scores|Attendance needs day. GET returns paged members. POST takes rows with enrollment, version, status or points and reason on correction. Returns saved rows.|

Dates use YYYY-MM-DD. Attendance accepts present, absent, late or excused. Correction reason codes are correction, review or excused. Example attendance write for a previously unmarked student on a synthetic roster

```json
{"day":"2025-01-01","rows":[{"enrollment":"1","version":"0","status":"present"}]}
```

Errors contain success=false and an error object with code, message and requestId. Reload on 409 before reapplying edits. Wait for Retry-After on 429. Login limits are 5 per normalized account and 20 per IP per minute. Authenticated reads allow 120 per user, writes 30, reports and password changes share 5. A 600 per IP ceiling also applies outside login and logout. Authenticated sign-out remains available when normal quotas are exhausted. CSRF and session validation still apply. Liveness and readiness bypass app rate limits. Restrict network access at the host.

The design proposed separate feature directories, SSR forms, and additional indexes and test layers. The current implementation groups workflows in modules with common models, a client-rendered shell, an ORM and PostgreSQL constraints and triggers. No third-party data services are enabled.

## Complete reports in v0.1.1

GET students/{id}/report with enrollment and print=1 returns all assessments for that enrollment in ID order. The response retains the usual data, period, student, counts and pagination fields with hasMore false. Omit after and limit in print mode. Invalid combinations and reports exceeding 1,000 assessments return 422 without partial data. Regular browsing stays paginated. A print request counts toward the existing report quota.

### CampusOS connection checks

GET /health is a compatibility alias for /healthz. Both return only
`{"status":"ok"}` when the Django process responds. GET /readyz additionally
checks database connectivity and the expected tables. It returns HTTP 503
with `{"status":"unavailable"}` on a database error. Neither result confirms
whether an earlier save succeeded.

The footer checks these two stages on demand, without cookies or cached
responses. The combined deadline is eight seconds. Optional intervals start
after the preceding check finishes. Closing the panel or hiding the tab
cancels outstanding work. No records, credentials or draft values are sent.
