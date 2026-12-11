"""USB-friendly synthetic-data LAN demo. No system installation or cloud access."""
import argparse
import ipaddress
import secrets
import socket
import json
import subprocess
import sys
import sqlite3
import threading
from network_discovery import NetworkDiscovery, persistent_name
from app import snapshot_sqlite
from contextlib import contextmanager
import tempfile
import webbrowser
from pathlib import Path

from sqlalchemy import select
from werkzeug.security import generate_password_hash
from waitress import serve
from app import create_app, db, Student, User

ROOT = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
DEMO_ROWS = [
    ("DEMO001", "Demo Student One", "CCB", 6, 92, 88),
    ("DEMO002", "Demo Student Two", "CSE", 6, 79, 83),
    ("DEMO003", "Demo Student Three", "CCB", 6, 68, 74),
]

def prepare(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    from sqlalchemy.engine import URL
    uri = URL.create("sqlite", database=str(data_dir.resolve() / "campus-demo.sqlite3"))
    app = create_app({
        "SECRET_KEY": secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": uri,
        "CAMPUS_MODE": "lan",
        "CAMPUS_CLOUD_ADMIN": False,
        "SESSION_COOKIE_SECURE": False,
        "CAMPUS_BACKUP_DIR": str(data_dir / "backups"),
    })
    credentials = {}
    with app.app_context():
        db.create_all()
        fresh = db.session.scalar(select(User.id).limit(1)) is None and db.session.scalar(select(Student.id).limit(1)) is None
        for roll, name, department, semester, attendance, marks in DEMO_ROWS if fresh else []:
            row = db.session.scalar(select(Student).where(Student.roll == roll))
            if row is None:
                db.session.add(Student(roll=roll, name=name, department=department,
                    semester=semester, attendance=attendance, marks=marks))
        db.session.flush()
        for username, role, roll in [
            ("demo-admin", "admin", None),
            ("demo-client1", "client", "DEMO001"),
            ("demo-client2", "client", "DEMO002"),
        ]:
            student = db.session.scalar(select(Student).where(Student.roll == roll)) if roll else None
            user = db.session.scalar(select(User).where(User.username == username))
            if user is None:
                user = User(username=username, role=role, student_id=student.id if student else None)
                db.session.add(user)
            user.role = role
            user.student_id = student.id if student else None
            password = secrets.token_urlsafe(15)
            user.password_hash = generate_password_hash(password)
            credentials[username] = password
        db.session.commit()
    return app, credentials

PRIVATE_LAN = tuple(ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))

def lan_ip(value):
    try:
        ip = ipaddress.IPv4Address(value)
        return str(ip) if any(ip in network for network in PRIVATE_LAN) else None
    except (ValueError, TypeError):
        return None

def windows_interfaces():
    """Read-only physical-adapter inventory; never change networking."""
    if sys.platform != "win32":
        return []
    script = (
        "Get-NetAdapter -Physical -ErrorAction Stop | Where-Object Status -eq 'Up' | "
        "ForEach-Object { $a = $_; "
        "Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | "
        "Where-Object AddressState -eq 'Preferred' | ForEach-Object { "
        "[PSCustomObject]@{ip=$_.IPAddress; name=$a.Name} } } | ConvertTo-Json -Compress"
    )
    try:
        result = subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
            capture_output=True,text=True,timeout=6,check=True,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        payload = json.loads(result.stdout or "[]")
        return [payload] if isinstance(payload,dict) else payload if isinstance(payload,list) else []
    except (OSError, ValueError, subprocess.SubprocessError):
        return []

def route_address():
    # UDP connect only asks the kernel for its source address; no packet is sent.
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1",9))
            return lan_ip(sock.getsockname()[0])
    except OSError:
        return None

def rank_addresses(physical, hostname, route):
    """Prefer physical adapters, then route-selected source, then other private addresses."""
    names = {}
    for item in physical:
        ip = lan_ip(item.get("ip"))
        if ip:
            names[ip] = str(item.get("name") or "Physical adapter")
    all_ips = set(names)
    all_ips.update(ip for raw in hostname if (ip := lan_ip(raw)))
    if route := lan_ip(route):
        all_ips.add(route)
    def rank(ip):
        return (0 if ip in names else 1, 0 if ip == route else 1, int(ipaddress.IPv4Address(ip)))
    return [(ip,names.get(ip,"Other LAN interface")) for ip in sorted(all_ips,key=rank)]

def network_candidates():
    try:
        hostname = [r[4][0] for r in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)]
    except OSError:
        hostname = []
    try:
        import ifaddr
        hostname.extend(ip.ip for adapter in ifaddr.get_adapters() for ip in adapter.ips if isinstance(ip.ip,str))
    except (ImportError, OSError, RuntimeError):
        pass
    return rank_addresses(windows_interfaces(),hostname,route_address())

def local_bind_available(ip):
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
            sock.bind((ip,0))
        return True
    except OSError:
        return False

@contextmanager
def exclusive_data_dir(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    with (data_dir / ".server.lock").open("a+b") as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise SystemExit("Another CampusOS server is using this data folder, or locking is unsupported.") from exc
        yield

def main():
    p = argparse.ArgumentParser(description="CampusOS portable LAN demo: synthetic records only")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--local", action="store_true", help="Only listen on the host")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--data-dir", type=Path, default=ROOT / "data")
    p.add_argument("--bind", type=ipaddress.IPv4Address, help="Listen on loopback plus this specific LAN IPv4 address")
    p.add_argument("--self-test", action="store_true")
    p.add_argument("--no-discovery", action="store_true", help="Disable local multicast DNS")
    p.add_argument("--list-interfaces", action="store_true", help="List private LAN addresses and exit")
    p.add_argument("--recovery", action="store_true", help="Guided offline backup recovery menu")
    p.add_argument("--recovery-self-test", action="store_true", help="Test vault and recovery using temporary fictional data")
    p.add_argument("--restore", type=Path, help="Restore an existing portable backup while server is stopped")
    p.add_argument("--seal", type=Path, help="Encrypt a trusted SQLite snapshot")
    p.add_argument("--unseal", type=Path, help="Decrypt a vault archive into a new snapshot")
    args = p.parse_args()
    if not 1024 <= args.port <= 65535:
        p.error("Choose a port between 1024 and 65535")
    if args.list_interfaces:
        for ip,label in network_candidates():
            print(f"{ip}  {label}")
        return
    if args.recovery_self_test:
        recovery_self_test()
        return
    if args.self_test:
        with tempfile.TemporaryDirectory() as tmp:
            app, passwords = prepare(Path(tmp))
            app.config["WTF_CSRF_ENABLED"] = False
            client = app.test_client()
            assert client.get("/health").json == {"status": "ready"}
            assert client.post("/login", data={"username":"demo-client1",
                "password":passwords["demo-client1"]},
                environ_overrides={"REMOTE_ADDR":"192.168.50.102"}).status_code == 302
            response = client.get("/")
            assert b"Demo Student One" in response.data and b"Demo Student Two" not in response.data
            assert client.post("/students/new").status_code == 403
            admin = app.test_client()
            assert admin.post("/login", data={"username":"demo-admin",
                "password":passwords["demo-admin"]},
                environ_overrides={"REMOTE_ADDR":"192.168.50.102"}).status_code == 200
            assert admin.post("/login", data={"username":"demo-admin",
                "password":passwords["demo-admin"]}).status_code == 302
            assert admin.get("/students/new").status_code == 200
            with app.app_context():
                db.session.remove()
                db.engine.dispose()
        print("Portable runtime self-test passed.")
        return
    if args.local and args.bind:
        p.error("--local and --bind cannot be combined")
    if args.bind and not lan_ip(str(args.bind)):
        p.error("Use a specific LAN interface IPv4 address")
    if sum(bool(x) for x in (args.recovery,args.restore,args.seal,args.unseal)) > 1:
        p.error("Choose one backup operation")
    with exclusive_data_dir(args.data_dir.resolve()):
        if args.recovery:
            recovery_menu(args.data_dir.resolve())
        elif args.seal or args.unseal:
            from vault import interactive_vault
            interactive_vault(args.seal,args.unseal,args.data_dir.resolve())
        elif args.restore:
            restore_database(args.data_dir.resolve(), args.restore.resolve())
        else:
            run_server(args)

def restore_database(data_dir, source):
    live = data_dir / "campus-demo.sqlite3"
    if source == live.resolve() or not source.is_file():
        raise SystemExit("Choose an existing backup file, not the live database.")
    conn = sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)
    try:
        if conn.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise SystemExit("Backup integrity check failed")
        required = {"student":{"id","roll","name","department","semester","attendance","marks"}, "user":{"id","username","password_hash","role","student_id"}, "audit":{"id","actor","action","record_id","created"}}
        for table, cols in required.items():
            if not cols.issubset({row[1] for row in conn.execute(f"PRAGMA table_info({table})")}):
                raise SystemExit("Not a compatible CampusOS backup")
    finally:
        conn.close()
    if any(Path(str(live)+suffix).exists() for suffix in ("-wal","-shm","-journal")):
        raise SystemExit("Database sidecar exists; stop server cleanly before restoring.")
    if live.exists():
        print("Pre-restore snapshot:", snapshot_sqlite(live, data_dir / "backups"))
    staged = snapshot_sqlite(source, data_dir)
    staged.replace(live)
    print("Restore complete. Start CampusOS normally; passwords rotate.")

def recovery_menu(data_dir):
    from vault import interactive_vault
    directory=data_dir/"backups"
    directory.mkdir(parents=True,exist_ok=True)
    while True:
        print("\nCampusOS Recovery | server stopped | fictional data only")
        print("1. List snapshots\n2. Restore snapshot\n3. Encrypt snapshot\n4. Decrypt archive\n5. Exit")
        try:
            choice=input("Choose 1–5: ").strip()
        except (EOFError,KeyboardInterrupt):
            return
        if choice=="5":
            return
        if choice not in ("1","2","3","4"):
            print("Choose a listed number.");continue
        suffix=".campusvault" if choice=="4" else ".sqlite3"
        files=sorted((p for p in directory.glob("*"+suffix) if p.is_file() and not p.is_symlink()),key=lambda p:p.name,reverse=True)
        if not files:
            print("No matching files in",directory);continue
        for i,p in enumerate(files,1):
            print(f"{i}. {p.name} ({p.stat().st_size:,} bytes)")
        if choice=="1":continue
        try:
            raw=input("Select file number (Enter cancels): ").strip()
            if not raw:continue
            index=int(raw)
            if not 1<=index<=len(files):raise ValueError("Invalid number")
            source=files[index-1]
            if choice=="2":
                print("Restoring replaces the current database. A pre-restore backup will be retained.")
                if input("Type RESTORE to confirm: ").strip()!="RESTORE":
                    print("Cancelled.");continue
                restore_database(data_dir,source)
            else:
                interactive_vault(source if choice=="3" else None,source if choice=="4" else None,data_dir)
        except (SystemExit,ValueError,OSError,sqlite3.Error) as exc:
            print("Recovery operation failed:",exc)
        except (EOFError,KeyboardInterrupt):
            print("Cancelled.")

def recovery_self_test():
    from vault import seal_bytes,unseal_bytes,save_new
    from cryptography.exceptions import InvalidTag
    from app import AcademicEntry,Announcement
    from datetime import date
    with tempfile.TemporaryDirectory() as tmp:
        data=Path(tmp)
        app,_=prepare(data)
        with app.app_context():
            row=db.session.scalar(select(Student).where(Student.roll=="DEMO001"))
            row.marks=91
            db.session.add(AcademicEntry(student_id=row.id,subject="Recovery test",kind="marks",day=date(2026,12,11),value=91))
            db.session.add(Announcement(title="Recovery test",body="Fictional"))
            db.session.commit()
        snapshot=app.extensions["campus_backup_now"]()
        password="fictional-recovery-self-test"
        blob=seal_bytes(snapshot.read_bytes(),password)
        archive=save_new(snapshot.with_suffix(".campusvault"),blob)
        for bad,pw in [(blob,"incorrect-test-passphrase"),(blob[:-1]+bytes([blob[-1]^1]),password)]:
            try:unseal_bytes(bad,pw)
            except InvalidTag:pass
            else:raise AssertionError("Unauthenticated data accepted")
        recovered=save_new(data/"backups"/"recovered.sqlite3",unseal_bytes(archive.read_bytes(),password))
        with app.app_context():
            row=db.session.scalar(select(Student).where(Student.roll=="DEMO001"));row.marks=12
            db.session.commit();db.session.remove();db.engine.dispose()
        restore_database(data,recovered)
        app,_=prepare(data)
        with app.app_context():
            assert db.session.scalar(select(Student).where(Student.roll=="DEMO001")).marks==91
            assert db.session.scalar(select(AcademicEntry.subject))=="Recovery test"
            assert db.session.scalar(select(Announcement.title))=="Recovery test"
            db.session.remove();db.engine.dispose()
    print("Recovery self-test passed: encrypted snapshot, decryption, wrong password, tampering, restore and academic data.")

def run_server(args):
    app, passwords = prepare(args.data_dir.resolve())
    def candidates_now():
        if args.local:
            return []
        if args.bind:
            ip = str(args.bind)
            return [(ip,'Explicitly selected adapter')] if local_bind_available(ip) else []
        return network_candidates()
    candidates = candidates_now()
    if args.bind and not candidates:
        raise SystemExit("Selected adapter is not detected. Check its IPv4 address.")
    discovery = NetworkDiscovery(candidates_now, args.port,
        persistent_name(args.data_dir.resolve()), enabled=not (args.local or args.no_discovery),
        local_only=args.local, explicit_bind=bool(args.bind))
    app.extensions["campus_network"] = discovery
    discovery.refresh()
    discovery.start()
    backup_stop=threading.Event()
    def scheduled_backups():
        # First snapshot immediately, then every 30 minutes. No deletion of user backups.
        while not backup_stop.is_set():
            try:
                app.extensions["campus_backup_now"]()
            except Exception:
                app.logger.exception("Scheduled snapshot failed")
            backup_stop.wait(1800)
    backup_thread=threading.Thread(target=scheduled_backups, daemon=True)
    backup_thread.start()
    print("\nCampusOS V2.0.1 RC2 | OFFLINE DEMO - fictional data only")
    print("Use only on a permitted, isolated local network. Never use real student records.")
    print(f"Host/admin: http://127.0.0.1:{args.port}")
    if not args.local:
        for index,(ip,label) in enumerate(candidates):
            print(f"{'Suggested' if index == 0 else 'Alternative'} client URL: http://{ip}:{args.port} ({label})")
        print("Confirm the host LAN IPv4 address in network settings (ipconfig on Windows). No firewall changes are automated.")
    print("\nPasswords are regenerated each launch; keep this window private.")
    for name, password in passwords.items():
        print(f"  {name}: {password}")
    print("\nPress Ctrl+C to stop before ejecting the USB drive.")
    if not args.no_browser:
        try:
            webbrowser.open(f"http://127.0.0.1:{args.port}")
        except Exception:
            pass
    try:
        if args.bind:
            serve(app, listen=f"127.0.0.1:{args.port} {args.bind}:{args.port}")
        else:
            serve(app, host="127.0.0.1" if args.local else "0.0.0.0", port=args.port)
    finally:
        backup_stop.set()
        discovery.close()
        backup_thread.join()
        with app.app_context():
            db.session.remove();db.engine.dispose()

if __name__ == "__main__":
    main()
