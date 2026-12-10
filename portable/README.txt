CampusOS portable demonstration kit
Windows x64 (Windows 10/11 supported subject to local policies and runtime compatibility).
Extract the whole archive into a writable folder or USB drive; do not run from inside the ZIP.
No Python, MySQL, Docker or package installation is required for the portable SQLite mode.
Run Start-Local-Only.cmd to test on one PC, or Start-CampusOS.cmd on an approved isolated LAN.
The console displays the administrator and two client credentials (randomized every launch).
Admin URL: http://127.0.0.1:8000. Clients: http://HOST_ETHERNET_IP:8000.
Use fictional demo records only. No real student records or public internet exposure.
The central database is SQLite inside data/campus-demo.sqlite3. The cloud edition uses MySQL.
Stop the server with Ctrl+C before removing the USB. Do not unplug while it is running.
Read DEMO-GUIDE.md for complete networking and evaluation instructions.
