# Security Policy

## Supported Branches

| Branch | Security Support |
| --- | --- |
| `main` | Active LAN SIS baseline |

## Reporting a Vulnerability

Please **do not** open public GitHub issues for security vulnerabilities, student-data exposure risks, or authentication/RBAC bypasses.

Report vulnerabilities privately via GitHub Security Advisories (`Security` -> `Advisories` -> `Report a vulnerability`) on `Akshith1560/LAN-based-student-information-system-project-overview`.

## Student Data & LAN Security Invariants

- **LAN-Scoped Hosting & TLS**: `SIS_HOST` and `SIS_ZONE` are validated at startup; non-local mode (`SIS_LOCAL=0`) enforces HTTPS redirect, HSTS, and secure/HttpOnly CSRF cookies.
- **Credential & Secret Hygiene**: Passwords use `Argon2PasswordHasher`, `SIS_SECRET` enforces a minimum 50-character high-entropy key, and `ops/scan.sh` checks against accidental secret commits.
- **Database & Recovery Safety**: PostgreSQL enforces `statement_timeout=5000ms` and `lock_timeout=2000ms`, least-privilege runtime grants (`ops/runtime.sql`), and GPG-encrypted backups verified via `ops/drill.sh`.
