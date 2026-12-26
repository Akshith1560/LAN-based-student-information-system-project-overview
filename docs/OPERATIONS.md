# Host and recovery checklist

## Before connecting real clients

1. Confirm school authorization, jurisdiction, retention, correction and deletion procedures, grading and attendance policy. Start with synthetic data. Avoid student data in screenshots, tickets and logs.
2. Prepare a patched Linux host with encrypted storage, stable power, sleep disabled during school hours and reserved LAN addressing. Configure local DNS for the school hostname. Limit inbound TCP 443 to staff devices. Never expose PostgreSQL or Gunicorn to the LAN.
3. Install locked dependencies and build assets as in CLOUD_DEVELOPMENT.md. Production uses a separate PostgreSQL 16 database named sis. Configure PGHOST, PGPORT, PGDATABASE, PGUSER and PGPASSWORD through a protected service environment. Use a dedicated migration owner authorized for btree_gist. Run migrations, then bootstrap once. Create a separate non-owner login sis_runtime with a strong password in PostgreSQL and apply `ops/runtime.sql` as owner (it grants `CONNECT` to `current_database()`, so the same script works for both `sis` and a restored `sis_restore_*` database). Switch the web service to that login. Keep migration and backup access separate.
4. Set SIS_SECRET to a private random value generated with openssl rand -hex 40, SIS_HOST to the fully qualified hostname or IPv4 address without scheme or port, SIS_ZONE to the school IANA time zone and unset SIS_LOCAL. Store secrets outside the checkout. Run python manage.py check --deploy. Public HSTS preload and subdomain coverage are intentionally off for the private host.
5. Run the CLOUD_DEVELOPMENT.md Gunicorn command under an unprivileged service manager with automatic restart. Configure Caddy with ops/Caddyfile and the same SIS_HOST. Only Caddy may forward trusted scheme and IP headers to the loopback backend. Protect the local CA key. Distribute only the verified CA certificate through school-managed trust settings. Never disable TLS checks.
6. On two physical client laptops confirm HTTPS trust, healthz and readyz, sign in as different staff, create a synthetic record, refresh the other client, check assignment boundaries, test conflicting edits and reload. Repeat with WAN disconnected. Confirm print layout, keyboard and assistive technology. Record timings before accepting performance or availability targets.

## Android-host / laptop-client connectivity diagnostics

First identify the intended topology. The supported application host in this repository is a Linux machine running PostgreSQL, Gunicorn and Caddy; Android hotspot/tethering can provide the private LAN. An Android phone running the application itself (for example through Termux) is not a validated or supported production host here. The checks below diagnose network reachability only and do not establish deployment support.

1. On Android, enable the private hotspot and confirm the laptop is listed as connected. Turn off VPNs and client/guest isolation for the test. Read the phone/hotspot address from Android network settings; do not assume every Android version uses the phone as the client's default gateway.
2. On the laptop, inspect `ipconfig` and compare its Wi-Fi address/subnet with the Android hotspot details. In PowerShell set `$HostIp` to the intended application host's LAN address and `$HostName` to the certificate hostname, then run `Test-NetConnection $HostIp -Port 443`. A failed TCP check points to routing, isolation, firewall or listener configuration—not credentials.
3. Check application responses without sending student or staff data: `curl.exe --fail --show-error --max-time 5 "https://$HostName/healthz"` and the same request for `/readyz`. Expect `{"status":"ok"}` from both. A `401` from `/api/v1/me` is evidence that HTTPS reached the app without authenticating; never use `-k` to bypass certificate validation. If DNS is the only failure, compare a one-off `curl.exe --resolve "${HostName}:443:${HostIp}" "https://${HostName}/healthz"` with the normal hostname request.
4. Interpret failures in layers: timeout/refused means address, client isolation, firewall or listener; certificate/name errors mean CA trust or hostname mismatch; HTTP `503` at `/readyz` means the app is reachable but its database schema is unavailable. Compare the same probes on the host itself, then retry from the laptop. Record only endpoint, status, time and synthetic test outcome.

Physical Android-to-laptop reachability, hotspot isolation behavior, CA installation and offline operation must be checked on the actual devices before rollout. Do not create real student accounts during diagnostics.

## Backup and restore

The provided scripts use Docker PostgreSQL and GnuPG. On the backup host configure DB_CONTAINER (default sis-postgres), PGDATABASE (default sis), BACKUP_DIR on encrypted off-host media and RECIPIENT as the verified, trusted 40-hex public key fingerprint. Keep the private key separately. Docker access is privileged. Limit the scripts to the operator and avoid granting Docker access to the web service. The supplied dump command runs `pg_dump -U postgres` inside `DB_CONTAINER`; because this grants container-level PostgreSQL access rather than a narrower read-only role, keep Docker access restricted to the root-owned backup service.

Schedule bash ops/backup.sh daily with the host scheduler. Monitor exit code, disk space and backup age. No automatic deletion policy is installed. Archive expiry requires authorization. Sessions and rate buckets are excluded from dumps. Preserve protected deployment configuration, CA and recovery keys separately.

Run a monthly drill on an isolated recovery host with the decryption key. Use a fresh database name each time.

```bash
RESTORE_DB=sis_restore_drill01 bash ops/restore.sh "$BACKUP_FILE"
```

Check the restore exit code, student, attendance and score counts, sample reports, audit history and access boundaries. Reapply runtime grants (`psql -U postgres -d "$RESTORE_DB" -v ON_ERROR_STOP=1 -f ops/runtime.sql`) and revalidate account status before any cutover. Record elapsed recovery time. Target ≤24 h data loss and ≤2 h restoration remain unproven.

## Updates and triage

Back up first, preserve the old release and record migration state. Run locked checks, apply compatible migrations, collect assets and restart. Verify readiness and login. On failure restore the prior code and assets only if schema-compatible. For incompatible changes isolate writes, restore separately and reconcile any newer changes before switching. Never overwrite the active database during drills.

For downtime check host power and DNS, certificate trust, proxy and worker status, database readiness, then free disk and recent backups. Inspect local request IDs, response codes and durations. Restrict log retention. Investigate repeated login failures in the activity log. Revoke compromised accounts from a separate admin session. Maintain two administrators to avoid lockout.

## Scheduled M6 workflow

Use a Linux systemd host with Docker, GnuPG, Bash, flock and a dedicated, restricted, hard-link-capable encrypted filesystem mounted at /mnt/sis-backup. The operator must verify the mount identity and prevent untrusted writers. Keep /opt/sis and the backup scripts root-owned and read-only to the web process. The backup service needs Docker privileges. Never run a modifiable developer checkout as a privileged service.

Place the approved scripts under /opt/sis/ops and install ops/systemd/sis-backup.service and ops/systemd/sis-backup.timer under /etc/systemd/system. Provision /etc/sis/backup.env mode 0600 with RECIPIENT (verified public key fingerprint), GNUPGHOME (operator keyring with trusted public key only), DB_CONTAINER and PGDATABASE=sis. No shell export prefixes. The service forces BACKUP_DIR to /mnt/sis-backup and refuses an absent mount. From the host operator account after configuration run

```bash
systemd-analyze verify /etc/systemd/system/sis-backup.{service,timer}
systemctl daemon-reload
systemctl start sis-backup.service
systemctl status sis-backup.service
BACKUP_DIR=/mnt/sis-backup python3 /opt/sis/ops/backup_status.py
systemctl enable --now sis-backup.timer
systemctl list-timers sis-backup.timer
```

The schedule is 01:00 UTC with persistent catch-up. Inspect journalctl -u sis-backup.service after failures. Connect the status command to local operator monitoring. A nonzero exit signals missing, stale (>24h), future-dated or inaccessible output. File freshness cannot establish decryptability or authenticity. Check media, permissions, disk space, GPG trust and the container before retrying. Overlapping backups fail immediately. Publication uses a hard link after the encrypted output is flushed. Restore needs temporary space for a private copy of the ciphertext and reads it twice. Only restore trusted operator-controlled archives. Encryption alone does not authenticate their origin.

Run bash ops/drill.sh from a configured development shell to test recovery without school records. It creates a disposable loopback PostgreSQL container, generates a test key, applies migrations and seeds twice, records the API report, backs up, rejects a corrupt copy and compares the recovered report. It checks audit preservation, session exclusion, and `sis_runtime` least-privilege grants/denials on `$RESTORE_DB`. The container and key directory are discarded on exit. This drill cannot certify the actual host, school key, storage medium or service schedule.

## Cloud acceptance and operator snapshot

In an isolated cloud checkout, run bash ops/dev.sh, source .env and run bash ops/m6.sh. Use a development database with permission to create a temporary test database. The recovery drill creates a separate disposable container. The benchmark inserts synthetic rows only into pytest's database. The script requires pdftotext and checks systemd syntax in user mode without enabling jobs. Use the separate ops/verify.sh for the broader repository workflow. Keep evidence outside the source tree.

With the application environment loaded and BACKUP_DIR pointing at the mounted backup directory, run python manage.py ops_snapshot from an authorized operator shell. It reports database size, cluster client count and maximum connections, free space on that directory's filesystem and backup freshness. It fails on inaccessible or non-current output. It does not confirm the mount identity, decrypt a backup or send alerts. Check the mount separately. The cloud drill runs this against temporary storage. The recovery timer measures valid restore through table and report reconciliation, excluding infrastructure preparation and key retrieval.

## Integrated milestone drill

Run bash ops/m6.sh from the repository root after bash ops/dev.sh and source .env in the cloud. For recovery alone, activate .venv and run bash ops/drill.sh. Use the isolated containers created by the scripts. Never run ops/milestone_journey.py against an existing school database.

The drill keeps the original seed and adds a separate synthetic administrator fixture. With Django's CSRF-enforcing client the administrator creates a registrar and teacher. Both change temporary passwords. The registrar creates the student, class and enrollment. The teacher records late attendance and a zero score. The registrar requests the complete report and the administrator reads the audit history. The operator backs up the data and restores it into a separate database. A fresh connection using sis_runtime compares the report and write audit entries with the originals. The comparison runs before temporary files and containers are discarded. A failure exits nonzero. The timing includes role setup and reconciliation, excluding backup creation and key retrieval.
