"""USB-friendly synthetic-data LAN demo. No system installation or cloud access."""
import argparse
import ipaddress
import secrets
import socket
import sys
import sqlite3
import threading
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

def addresses():
    try:
        candidates = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        return sorted({r[4][0] for r in candidates if not ipaddress.ip_address(r[4][0]).is_loopback})
    except OSError:
        return []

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
    p.add_argument("--restore", type=Path, help="Restore an existing portable backup while server is stopped")
    args = p.parse_args()
    if not 1024 <= args.port <= 65535:
        p.error("Choose a port between 1024 and 65535")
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
    if args.bind and (args.bind.is_loopback or args.bind.is_unspecified or args.bind.is_multicast):
        p.error("Use a specific LAN interface IPv4 address")
    with exclusive_data_dir(args.data_dir.resolve()):
        if args.restore:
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

def run_server(args):
    app, passwords = prepare(args.data_dir.resolve())
    app.config["CAMPUS_LAN_URLS"] = tuple(f"http://{ip}:{args.port}" for ip in ([] if args.local else ([str(args.bind)] if args.bind else addresses())))
    def scheduled_backups():
        # First snapshot immediately, then every 30 minutes. No deletion of user backups.
        while True:
            try:
                app.extensions["campus_backup_now"]()
            except Exception:
                app.logger.exception("Scheduled snapshot failed")
            threading.Event().wait(1800)
    threading.Thread(target=scheduled_backups, daemon=True).start()
    print("\nCampusOS V1.1 | OFFLINE DEMO - fictional data only")
    print("Use only on a permitted, isolated local network. Never use real student records.")
    print(f"Host/admin: http://127.0.0.1:{args.port}")
    if not args.local:
        for ip in ([str(args.bind)] if args.bind else addresses()):
            print(f"Candidate client URL: http://{ip}:{args.port}")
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
    if args.bind:
        serve(app, listen=f"127.0.0.1:{args.port} {args.bind}:{args.port}")
    else:
        serve(app, host="127.0.0.1" if args.local else "0.0.0.0", port=args.port)

if __name__ == "__main__":
    main()
