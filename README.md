# CampusOS — LAN-Based Student Information System

An offline-first student information system with a central host, Ethernet switch and browser clients. Phase 1 is a working foundation, not a claim of production readiness. Public repository: never commit student data, passwords, database dumps or private keys.

## Implemented
- Flask web application, SQLAlchemy models and MySQL driver
- Host-only admin login and writes (direct loopback connection); client accounts read only their linked record
- Student CRUD, search, attendance/marks summary fields, audit events
- Password hashing, CSRF protection, request validation, no-store responses, local CSS
- Health endpoint and automated SQLite tests

## Windows development and LAN demonstration
Use Python 3.12+, MySQL Server and Workbench. Create an empty MySQL schema named campusos and a dedicated local MySQL account with permissions on that schema (not root). Bind MySQL to loopback. URL-encode special characters in the database password. From PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
$env:CAMPUS_SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
$env:CAMPUS_DATABASE_URL = "mysql+pymysql://campus_user:REPLACE_PASSWORD@127.0.0.1/campusos?charset=utf8mb4"
$env:CAMPUS_DEMO_HTTP = "1"
flask --app app:create_app init-db
flask --app app:create_app create-user admin --role admin
waitress-serve --listen=0.0.0.0:8000 --call app:create_app
```

Use a **synthetic dataset only** for this HTTP demonstration. Admin accesses http://127.0.0.1:8000 on the host and adds a sample student. In a second terminal with the same database settings, create a linked client account:
```powershell
flask --app app:create_app create-user student1 --role client --roll SAMPLE001
```
Use a switch and assign same-subnet IPs (e.g. host 192.168.1.100/24, clients .101 and .102). No gateway is needed on an isolated switch. Restrict Windows Firewall inbound TCP 8000 to the private Ethernet subnet; do not expose MySQL or the application to the internet. Clients visit http://192.168.1.100:8000. Do not use the LAN address for admin login; use loopback. No external web assets are needed after installing dependencies.

## Security limitations and next phases
HTTP demo is not suitable for personal information; real deployment requires trusted local TLS, login throttling, tested migration/backup procedures, and institution authorization. Do not put a reverse proxy in front of this single listener: it could make remote requests appear local. A production TLS design must use separate admin and client listeners or a rigorously validated trusted-proxy policy. Keep debug disabled. Store a stable random secret securely outside Git. Rotate credentials if leaked.
Summary attendance and marks are not full subject-wise tables yet. Audit records are not tamper-proof. UI is a lightweight Apple-inspired foundation, not genuine optical Liquid Glass. No AI, live sync, network discovery, or automated backups have been implemented yet.

## Tests
```powershell
python -m pytest -q
```
Tests use in-memory SQLite; MySQL integration and physical LAN tests are separate acceptance steps. Use the included GitHub Actions workflow for automated regression checks.

## Roadmap
1. MySQL integration tests and schema migrations; normalize attendance, marks and subjects.
2. Local TLS and split admin/client listeners, login rate limiting, audit review, backup and restore drills.
3. Real-time read-only dashboard refresh, reports and accessible premium UI.
4. Optional local AI with allowlisted read-only functions and human-reviewed analytics.
5. Offline installation bundle, deployment documentation and multi-client acceptance testing.

## Cloud deployment (Railway)
See [Cloud guide](docs/CLOUD.md). Cloud mode deliberately replaces physical host-only administration with role-checked, explicitly enabled HTTPS admin access; LAN mode is still the default. The cloud demonstration needs internet access and must use synthetic data. Do not treat cloud mode as a production student-record system without an institutional security review, MFA, persistent distributed rate limiting and backup validation.

## USB-portable Windows evaluation kit
Download the **CampusOS-Windows-x64-Portable** artifact from a successful **Build portable Windows LAN kit** GitHub Actions run. The artifact bundles Python and dependencies and uses a centralized SQLite demo database; no system installation or internet is needed once extracted. See [portable evaluation guide](docs/PORTABLE.md). Cloud and full local MySQL modes remain separate.

## Universal Device Portable Server Edition
See [Universal device guide](docs/UNIVERSAL.md). The existing Windows x64 kit remains available; new GitHub Actions builds target Linux x64/ARM64, macOS Intel/Apple Silicon and Windows ARM64. Android has a Termux setup and source archive (first-time online installation; actual Android testing pending). iOS/iPadOS are browser clients only. Each desktop package is platform-specific, not one executable for all systems.

## V1.1 Intelligent Universal Server
Client dashboards automatically refresh authorized records every three seconds. Host Control centre offers local connection QR codes, uptime, recently active client account counts and SQLite snapshots. Portable startup makes a snapshot immediately and every 30 minutes; stop the server before restoring a trusted backup. See the universal guide for commands and data-preserving upgrades. No native APK, mDNS discovery, optical Liquid Glass or offline LLM is included in this increment.

V1.1.1: prioritizes physical LAN interfaces on Windows and provides one selectable client QR. See the [physical acceptance report](docs/acceptance/V1.1.md) for user-reported results and the outstanding QR retest.

## V1.2 Intelligent Network Discovery
Local mDNS/DNS-SD, stable suffixed hostname, periodic network detection, dynamic QR selection, network diagnostics and automatic client retry. Direct-IP fallback and host-only admin are preserved. See [universal guide](docs/UNIVERSAL.md). Physical multicast and client reconnection testing are separate acceptance requirements.

## V2.0 release candidate
Integrated responsive Apple-inspired interface (web approximation, not native Liquid Glass), subject records, announcements, analytics, scoped CSV/print reports, offline deterministic assistant with optional localhost model, client account administration, audit history and desktop encrypted backup vault. Native Android is an experimental separate APK build; Termux remains supported. See [V2 guide](docs/V2.md) for upgrade, limitations and one combined acceptance run.
