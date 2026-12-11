# CampusOS Universal Device Portable Server Edition

One common Flask/SQLite application, platform-specific runtimes. No cloud service is required to host a demonstration. All client devices only need a browser and a reachable LAN. Use fictional data on an approved isolated network: HTTP is unencrypted. Never expose the demo to the public internet, or use actual institutional data.

## Desktop
Download the appropriate successful GitHub Actions artifact. The original Windows x64 workflow builds its embedded-Python ZIP; the universal workflow builds Linux x64 (Ubuntu 22.04/glibc 2.35 or newer compatible distribution), Linux ARM64 (Ubuntu 24.04/glibc 2.39 or newer compatible distribution), Intel macOS, Apple Silicon macOS, and Windows ARM64. Check job results before assuming a package exists. The Unix tar.gz inside the artifact preserves executable permissions and symlinks. Extract to a local writable folder (or compatible writable USB filesystem supporting permissions and links). Linux/ARM64 may work on a compatible 64-bit Raspberry Pi OS, but actual Pi hardware is not tested. macOS builds are not notarized; if blocked use the approved source-based method or ask IT. Do not override organization controls. Windows ARM64 build requires native ARM64 Python and package support. No guarantee for legacy OSes.
- Windows x64: double-click Start-Local-Only.cmd to rehearse, or Start-CampusOS.cmd on the permitted LAN.
- Windows ARM64: run CampusOS.exe --local in a terminal, or CampusOS.exe for permitted LAN.
- macOS/Linux: in the extracted CampusOS directory run ./Start-Local-Only.sh or ./Start-CampusOS.sh. If launch is blocked by the filesystem or policy, use an approved local folder or approved source setup.
- Source fallback: install a supported Python 3.13 using normal authorized channels, create a venv and install requirements-portable.txt while online, then python portable_start.py --local.

## Android (Termux) — initial internet required, no root, not an APK
Install Termux from its official supported distribution (https://github.com/termux/termux-app#installation). Do not mix signatures or bypass device policy. Keep the source in Termux private home, not shared storage. Download the source ZIP/clone on the phone, or use the Android source artifact. Example from Termux:
```sh
pkg update
pkg install git
git clone --branch campusos/phase-1-foundation --single-branch https://github.com/Akshith1560/LAN-based-student-information-system-project-overview.git CampusOS
cd CampusOS
bash android/setup.sh
bash android/start.sh --local
```
Open Chrome at http://127.0.0.1:8000 and use demo-admin plus the random password printed privately in Termux. Once dependencies are installed, startup does not need internet. The setup may compile dependencies on Android and is not a zero-install kit. Actual Android/Termux hardware has not been tested by GitHub Linux CI. If dependency installation fails, preserve the error and use desktop host mode; do not disable security controls.
To host for other devices, stop local mode with Ctrl+C, connect to an approved isolated Wi-Fi network, look up your phone's Wi-Fi IPv4 address in Android Wi-Fi details, then run bash android/start.sh --bind YOUR_PHONE_IPV4 (replace with the actual address). Alternatively bash android/start.sh on an isolated network listens on all interfaces. Other devices open http://PHONE_IPV4:8000 and sign in as demo-client1 or demo-client2. Keep the phone powered and Termux open; Android may stop background apps. Hotspot connectivity varies by device. No root or system setting changes are required by the scripts.
iPhone/iPad: browser client only; no iOS server or native app is shipped. Chromebooks can use a compatible Linux package only if their approved Linux environment and network permissions support it.

## Shared data
Each installation uses data/campus-demo.sqlite3 in its own package folder unless --data-dir /approved/writable/folder is specified. Stop the server before copying the data folder between platforms. Never run two instances against the same file; a local file lock prevents accidental concurrent launches on compatible filesystems. Avoid network shares and cloud-synced folders while running. Passwords and session secrets rotate at each startup. No automatic synchronization. Always use local loopback for admin and a network URL for clients.
Use --port 8080 if 8000 is occupied. Use --local for single-device rehearsal, --bind HOST_IPV4 to bind loopback plus one approved interface, or default LAN mode only on an isolated network. IT must approve inbound firewall/network changes. Stop with Ctrl+C before disconnecting storage.

## V1.1 server control
Open Control centre on the host after signing in. Scan the URL QR on clients, which still need their own password. Client dashboards poll their authorized record every three seconds. The active-account count covers accounts seen in the last 90 seconds in the current process, not physical device count. Portable mode saves SQLite snapshots at startup and every 30 minutes, plus manual snapshots; backups are not automatically deleted. Keep synthetic data only. Stop the server before restore. Windows embedded runtime: runtime\\python.exe portable_start.py --restore data\\backups\\BACKUP.sqlite3 ; frozen desktop: ./CampusOS --restore data/backups/BACKUP.sqlite3 (Windows ARM64: CampusOS.exe); Android: bash android/start.sh --restore data/backups/BACKUP.sqlite3. Replace the filename with an actual trusted backup. A pre-restore snapshot is retained and credentials rotate on restart. Do not restore untrusted databases. To upgrade, stop server, back up the data folder, extract the new kit into a temporary directory, copy the original data folder into the new kit, test it, then retire the old kit. Android: git pull --ff-only then rerun setup to install the QR dependency. No automatic cloud sync or MySQL restore is provided.

## V1.1.1 QR connection fix
Windows prioritizes connected physical adapters, then route-selected private addresses; other platforms use private hostname/route candidates. Only RFC1918 private IPv4 addresses are advertised. The control centre shows a single QR for the selected interface, with alternatives in a selector. No route probe packets are sent. The recommended adapter cannot guarantee phone reachability. If necessary, run ipconfig and match the phone's network, or stop the host and explicitly bind using runtime\\python.exe portable_start.py --bind HOST_IP. The selector only changes the advertised URL, not listening interfaces. No firewall or adapter changes are performed. Reopen Control centre after restarting on a different network.
