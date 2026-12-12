# Portable LAN evaluation kit (Windows x64)

## Download
Open the GitHub Actions workflow named **Build portable Windows LAN kit** on the CampusOS development branch. Choose a successful run, scroll to Artifacts and download **CampusOS-Windows-x64-Portable**. A GitHub sign-in may be required. Verify the included SHA256SUMS.txt if desired. Artifacts expire after 30 days; download and retain a copy before evaluation.

Extract the entire ZIP to a writable USB folder (or an approved PC folder). Do not execute inside a compressed archive. The build bundles official Windows embeddable Python and dependencies. No Python/pip, Docker, MySQL Server, installation privileges, internet or cloud account is needed for the SQLite demonstration once downloaded. Windows 10/11 x64 only; organization application controls, USB restrictions, missing system libraries, and firewall rules can still prevent execution. Ask the owner/IT first. Do not bypass policies.

## Single-PC rehearsal
1. Run Start-Local-Only.cmd. Keep the terminal open.
2. Open http://127.0.0.1:8000. Sign in as demo-admin with the current randomly generated password shown in the terminal.
3. View, add, edit and delete fictional students. DEMO001/002 are linked to client accounts and intentionally cannot be deleted. Use a newly created record for deletion.
4. Open a private browser window and sign in as demo-client1. Verify that only DEMO001 appears. Close the private window and use demo-client2 to verify isolation.
5. Ctrl+C stops the server. Wait until it exits before ejecting USB. The data folder persists fictional records; passwords and sessions are regenerated on every launch. To reset, stop the server and rename the data folder (or remove it only if you no longer need those demo records).

## Three-PC physical LAN
Hardware: one host, two client PCs, Ethernet switch, three Ethernet cables, optional USB Ethernet adapters, writable USB drive.
Ask college IT to approve the isolated switch, static IPs and a restricted inbound TCP 8000 rule for the host's Ethernet subnet. Do not disable antivirus or the firewall. Do not use a college production network without permission. Disconnect unrelated Wi-Fi/VPN/network connections during the demo.

Connect all three PCs to the switch. Example addressing (IPv4):
- Host 192.168.50.100, subnet mask 255.255.255.0
- Client 1 192.168.50.101, subnet mask 255.255.255.0
- Client 2 192.168.50.102, subnet mask 255.255.255.0
- Leave gateway and DNS blank on this isolated Ethernet network.
A plain unmanaged switch usually does not supply DHCP. Changing network settings may require an authorized administrator. Record the original settings and restore them after evaluation.

Run Start-CampusOS.cmd only on the host, confirm the prompt, and keep the terminal open. Admin uses http://127.0.0.1:8000. Run ipconfig to confirm the Ethernet address. Clients open http://192.168.50.100:8000 and sign in using their assigned demo-client credentials. Clients need only a browser; never share the USB or admin password. After an admin changes a record, reload the relevant client page to observe the central update. Verify /health on clients and try /students/new as a client: it must return 403. Try the admin account from a remote client: login must be refused.

If port 8000 is occupied, run runtime\python.exe portable_start.py --port 8080 from the kit folder and use port 8080 on all browsers; IT must approve any inbound firewall rule. If clients cannot connect, check Ethernet link, correct subnet, host IP and permitted firewall rule. If IT refuses, use single-PC loopback demonstration or a previously approved machine. Do not bypass security controls. Restore network settings and eject the USB safely.

## Database and security distinctions
The USB edition uses one server-side SQLite database file, not a browser-local database. It preserves the client-server topology, HTTP requests, centralized storage, server-side RBAC and offline behavior. Cloud and full local editions support MySQL separately; the portable kit does not include MySQL Server. HTTP is for synthetic records only on an isolated approved network; do not use actual student records. There is no automatic cloud sync. If the examiner requires MySQL specifically, use an approved host with MySQL already installed and follow README.md, or demonstrate the separately tested cloud database with internet.
