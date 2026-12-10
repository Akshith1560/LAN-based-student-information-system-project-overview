"""USB-friendly synthetic-data LAN demo. No system installation or cloud access."""
import argparse
import ipaddress
import secrets
import socket
import tempfile
import webbrowser
from pathlib import Path

from sqlalchemy import select
from werkzeug.security import generate_password_hash
from waitress import serve
from app import create_app, db, Student, User

ROOT = Path(__file__).resolve().parent
DEMO_ROWS = [
    ("DEMO001", "Demo Student One", "CCB", 6, 92, 88),
    ("DEMO002", "Demo Student Two", "CSE", 6, 79, 83),
    ("DEMO003", "Demo Student Three", "CCB", 6, 68, 74),
]

def prepare(data_dir):
    data_dir.mkdir(parents=True, exist_ok=True)
    uri = "sqlite:///" + (data_dir / "campus-demo.sqlite3").as_posix()
    app = create_app({
        "SECRET_KEY": secrets.token_hex(32),
        "SQLALCHEMY_DATABASE_URI": uri,
        "CAMPUS_MODE": "lan",
        "CAMPUS_CLOUD_ADMIN": False,
        "SESSION_COOKIE_SECURE": False,
    })
    credentials = {}
    with app.app_context():
        db.create_all()
        for roll, name, department, semester, attendance, marks in DEMO_ROWS:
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

def main():
    p = argparse.ArgumentParser(description="CampusOS portable LAN demo: synthetic records only")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--local", action="store_true", help="Only listen on the host")
    p.add_argument("--no-browser", action="store_true")
    p.add_argument("--self-test", action="store_true")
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
    app, passwords = prepare(ROOT / "data")
    print("\nCampusOS | OFFLINE DEMO - fictional data only")
    print("Use only on a permitted, isolated local network. Never use real student records.")
    print(f"Host/admin: http://127.0.0.1:{args.port}")
    if not args.local:
        for ip in addresses():
            print(f"Candidate client URL: http://{ip}:{args.port}")
        print("Confirm the Ethernet IPv4 address using ipconfig. No firewall changes are automated.")
    print("\nPasswords are regenerated each launch; keep this window private.")
    for name, password in passwords.items():
        print(f"  {name}: {password}")
    print("\nPress Ctrl+C to stop before ejecting the USB drive.")
    if not args.no_browser:
        try:
            webbrowser.open(f"http://127.0.0.1:{args.port}")
        except Exception:
            pass
    serve(app, host="127.0.0.1" if args.local else "0.0.0.0", port=args.port)

if __name__ == "__main__":
    main()
