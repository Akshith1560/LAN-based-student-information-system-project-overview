# CampusOS cloud demonstration
1. Create a separate private Railway project, add a MySQL template with persistent volume, and connect the app service to branch campusos/phase-1-foundation.
2. Use the Dockerfile. Set CAMPUS_MODE=cloud, CAMPUS_CLOUD_ADMIN=1 (only if you want remote admin access), CAMPUS_DATABASE_URL to the private MySQL connection reference (e.g. ${{MySQL.MYSQL_URL}}), and CAMPUS_SECRET_KEY to a securely generated stable random secret of at least 32 characters. Never set CAMPUS_DEMO_HTTP in cloud mode. Do not expose a database TCP proxy. Use the private network only.
3. Configure healthcheck /health. Deploy after reviewing the usage cost. Generate an HTTPS service domain only after the deployment is healthy. The login page is internet reachable; records are not public.
4. Open the app service's Railway SSH session, then run:
   `flask --app app:create_app create-user admin --role admin`
   Enter a unique strong password at the prompt; do not put credentials in Git or chat.
5. Log in at the HTTPS URL as admin. Add a fictional student with roll SAMPLE001. In the app SSH session, run:
   `flask --app app:create_app create-user student1 --role client --roll SAMPLE001`
6. Open a separate browser profile and log in as student1. Confirm that only the linked record is visible and no admin actions are available. Test unauthorized edit URLs and log out.
7. Check /health, GitHub Actions and service logs. Do not use actual student information until independent security, privacy, backup and recovery reviews pass. Current rate limiting is per process and IP, and may group users behind the edge; run one instance for demo only. Use shared rate-limit storage and MFA before production. Keep database backups and test restores.
8. To demonstrate offline physical LAN, follow the local README instead. Cloud mode is not a no-internet LAN.

The container assumes that the platform terminates HTTPS and redirects or blocks plaintext public HTTP. Do not expose the container port directly on the public internet. The platform's HTTPS-only edge is part of the security boundary; the container intentionally does not accept arbitrary forwarded protocol/IP headers.

## Temporary cloud development without a Railway web service
If your GitHub account is eligible for Codespaces and has available quota, open a Codespace on this branch and follow the Railway guide's application setup using a private forwarded port. A Codespace stops when idle, is not a permanent deployment, and consumes account quota. Do not make its forwarded port public or import real student records. GitHub Actions also runs an actual MySQL service and builds and smoke-tests the cloud container; those test resources are ephemeral and not a public website.
