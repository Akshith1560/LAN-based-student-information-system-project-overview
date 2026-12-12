import os
import ipaddress
import io
import csv
import hmac
import hashlib
import re
from datetime import date
import sqlite3
import time
import threading
import uuid
from pathlib import Path
import qrcode
from qrcode.image.svg import SvgPathImage
from datetime import datetime, timezone
from functools import wraps
import click
from flask import current_app, send_file, Flask, abort, flash, redirect, render_template, request, url_for, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import select, or_, text, func
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

VERSION = '2.0.1-rc2'

db = SQLAlchemy()
login = LoginManager()
csrf = CSRFProtect()
limiter = Limiter(get_remote_address, default_limits=[])

class Student(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    roll = db.Column(db.String(40), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    department = db.Column(db.String(80), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    attendance = db.Column(db.Integer, nullable=True)
    marks = db.Column(db.Integer, nullable=True)
    __table_args__ = (
        db.CheckConstraint("semester BETWEEN 1 AND 12"),
        db.CheckConstraint("attendance BETWEEN 0 AND 100"),
        db.CheckConstraint("marks BETWEEN 0 AND 100"),
    )

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(12), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id", ondelete="RESTRICT"), nullable=True)

class Audit(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    actor = db.Column(db.String(80), nullable=False)
    action = db.Column(db.String(20), nullable=False)
    record_id = db.Column(db.Integer, nullable=False)
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)

class AcademicEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student.id", ondelete="CASCADE"), nullable=False, index=True)
    subject = db.Column(db.String(80), nullable=False)
    kind = db.Column(db.String(12), nullable=False)
    day = db.Column(db.Date, nullable=False)
    value = db.Column(db.Integer, nullable=False)
    __table_args__ = (
        db.CheckConstraint("kind IN ('marks','attendance')"),
        db.CheckConstraint("value BETWEEN 0 AND 100"),
        db.UniqueConstraint("student_id","subject","kind","day",name="uq_academic_entry"),
    )

class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False)
    body = db.Column(db.String(1000), nullable=False)
    created = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)

@login.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None

def local_request():
    # Never trust forwarded headers for host authorization.
    try:
        return ipaddress.ip_address(request.remote_addr or "").is_loopback
    except ValueError:
        return False

def admin_access():
    if current_app.config['CAMPUS_MODE'] == 'cloud':
        return current_app.config['CAMPUS_CLOUD_ADMIN'] and request.is_secure
    return local_request()

def host_admin(f):
    @wraps(f)
    @login_required
    def wrapped(*args, **kwargs):
        if current_user.role != "admin" or not admin_access():
            abort(403)
        return f(*args, **kwargs)
    return wrapped

def snapshot_sqlite(source, directory):
    source = Path(source).resolve()
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    final = directory / f"campus-{stamp}-{uuid.uuid4().hex[:8]}.sqlite3"
    partial = final.with_suffix(".tmp")
    try:
        with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=10) as src:
            with sqlite3.connect(partial, timeout=10) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA quick_check").fetchone() != ("ok",):
                    raise RuntimeError("Snapshot integrity check failed")
        # SQLite context managers do not close connections on Windows.
        src.close()
        dst.close()
        partial.replace(final)
        return final
    finally:
        if 'src' in locals():
            src.close()
        if 'dst' in locals():
            dst.close()
        partial.unlink(missing_ok=True)

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("CAMPUS_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("CAMPUS_DATABASE_URL"),
        CAMPUS_LOCAL_MODEL=os.environ.get("CAMPUS_LOCAL_MODEL",""),
        CAMPUS_LAN_URLS=(), CAMPUS_LAN_LABELS=(), CAMPUS_BACKUP_DIR=None,
        CAMPUS_MODE=os.environ.get("CAMPUS_MODE", "lan"),
        CAMPUS_CLOUD_ADMIN=os.environ.get("CAMPUS_CLOUD_ADMIN") == "1",
        RATELIMIT_STORAGE_URI="memory://",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("CAMPUS_DEMO_HTTP") != "1",
        MAX_CONTENT_LENGTH=64 * 1024,
        PERMANENT_SESSION_LIFETIME=1800)
    if config:
        app.config.update(config)
    if not app.config["SECRET_KEY"] or not app.config["SQLALCHEMY_DATABASE_URI"]:
        raise RuntimeError("Set CAMPUS_SECRET_KEY and CAMPUS_DATABASE_URL before starting.")
    if app.config['CAMPUS_MODE'] not in ('lan', 'cloud'):
        raise RuntimeError('Invalid CAMPUS_MODE')
    if app.config['CAMPUS_MODE'] == 'cloud':
        if not app.config['SESSION_COOKIE_SECURE'] or (not app.testing and len(app.config['SECRET_KEY']) < 32):
            raise RuntimeError('Cloud mode requires secure cookies and a strong secret')
        if not app.testing and not make_url(app.config['SQLALCHEMY_DATABASE_URI']).drivername.startswith('mysql'):
            raise RuntimeError('Cloud mode requires MySQL')
    uri = app.config['SQLALCHEMY_DATABASE_URI']
    if isinstance(uri, str) and uri.startswith('mysql://'):
        app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://' + uri[len('mysql://'):]
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
    db.init_app(app)
    limiter.init_app(app)
    login.init_app(app)
    login.login_view = "sign_in"
    csrf.init_app(app)
    started = time.monotonic()
    active_clients = {}
    activity_lock = threading.Lock()
    backup_lock = threading.Lock()

    def recent_clients(mark=False):
        now = time.monotonic()
        with activity_lock:
            if mark and current_user.is_authenticated and current_user.role == 'client':
                active_clients[current_user.id] = now
            for key, seen in list(active_clients.items()):
                if now - seen > 90:
                    del active_clients[key]
            return len(active_clients)

    def backup_now():
        with app.app_context(), backup_lock:
            source = db.engine.url.database
            directory = app.config['CAMPUS_BACKUP_DIR']
            if not directory or db.engine.dialect.name != 'sqlite' or not source or source == ':memory:':
                raise RuntimeError('Portable file database required')
            result = snapshot_sqlite(source, directory)
            return result
    app.extensions['campus_backup_now'] = backup_now

    def password_version(user):
        return hmac.new(app.config["SECRET_KEY"].encode(),user.password_hash.encode(),hashlib.sha256).hexdigest()

    @app.before_request
    def restrict_admin_session():
        if current_user.is_authenticated and not hmac.compare_digest(str(session.get("auth_version","")),password_version(current_user)):
            logout_user()
            session.clear()
            return redirect(url_for("sign_in"))
        if current_user.is_authenticated and current_user.role == "admin" and not admin_access():
            abort(403)

    @app.after_request
    def headers(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        return response

    @app.route("/login", methods=["GET", "POST"])
    @limiter.limit("10 per minute", methods=["POST"])
    def sign_in():
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = db.session.scalar(select(User).where(User.username == username))
            if user and check_password_hash(user.password_hash, password):
                if user.role != "admin" or admin_access():
                    session.clear()
                    session.permanent = True
                    login_user(user)
                    session["auth_version"] = password_version(user)
                    return redirect(url_for("dashboard"))
            flash("Invalid credentials or access is not permitted.")
        return render_template("login.html")

    @app.post("/logout")
    @login_required
    def sign_out():
        with activity_lock:
            active_clients.pop(current_user.id, None)
        logout_user()
        session.clear()
        return redirect(url_for("sign_in"))

    def visible_students(q):
        stmt = select(Student)
        if current_user.role == "client":
            stmt = stmt.where(Student.id == current_user.student_id)
        elif current_user.role != "admin":
            abort(403)
        if q:
            stmt = stmt.where(or_(Student.roll.contains(q, autoescape=True),
                Student.name.contains(q, autoescape=True), Student.department.contains(q, autoescape=True)))
        return db.session.scalars(stmt.order_by(Student.roll).limit(200)).all()

    @app.get("/")
    @login_required
    def dashboard():
        q = request.args.get("q", "").strip()[:120]
        recent_clients(mark=True)
        return render_template("dashboard.html", students=visible_students(q), q=q)

    @app.get("/api/records")
    @login_required
    def records_api():
        q = request.args.get("q", "").strip()[:120]
        recent_clients(mark=True)
        return {"records": [{key:getattr(s,key) for key in ("roll","name","department","semester","attendance","marks")} for s in visible_students(q)]}

    def require_lan():
        if app.config["CAMPUS_MODE"] != "lan" or not local_request():
            abort(403)

    def network_state():
        discovery = app.extensions.get("campus_network")
        if discovery:
            return discovery.snapshot()
        labels = app.config["CAMPUS_LAN_LABELS"]
        return {"revision":0,"interfaces":[{"url":url,"label":labels[i] if i < len(labels) else "LAN interface"}
            for i,url in enumerate(app.config["CAMPUS_LAN_URLS"])],
            "hostname_url":None,"discovery":"disabled","mode":"lan","last_checked":None}

    @app.get("/control")
    @host_admin
    def control():
        require_lan()
        state = network_state()
        urls = tuple(item["url"] for item in state["interfaces"])
        selected = request.args.get("interface", 0, type=int)
        if not 0 <= selected < len(urls):
            selected = 0
        labels = tuple(item["label"] for item in state["interfaces"])
        return render_template("control.html", urls=urls, labels=labels, selected=selected, network=state, backup_enabled=bool(app.config["CAMPUS_BACKUP_DIR"]), version=VERSION)

    @app.get("/api/control")
    @host_admin
    def control_api():
        require_lan()
        directory = app.config["CAMPUS_BACKUP_DIR"]
        backups = sorted(Path(directory).glob("campus-*.sqlite3")) if directory else []
        return {"version":VERSION, "uptime":int(time.monotonic()-started), "recent_accounts":recent_clients(), "backups":len(backups), "latest_backup":backups[-1].name if backups else None, "network":network_state()}

    @app.get("/control/qr/<int:index>")
    @host_admin
    def client_qr(index):
        require_lan()
        urls = tuple(item["url"] for item in network_state()["interfaces"])
        if index >= len(urls):
            abort(404)
        return render_qr(urls[index])

    @app.get("/control/qr")
    @host_admin
    def selected_qr():
        require_lan()
        state = network_state()
        allowed = {item["url"] for item in state["interfaces"]}
        if state["hostname_url"]:
            allowed.add(state["hostname_url"])
        value = request.args.get("url", "")
        if value not in allowed:
            abort(404)
        return render_qr(value)

    def render_qr(value):
        image = qrcode.make(value, image_factory=SvgPathImage, box_size=8, border=4)
        out = io.BytesIO()
        image.save(out)
        out.seek(0)
        return send_file(out, mimetype="image/svg+xml")

    @app.post("/control/backup")
    @host_admin
    def backup():
        require_lan()
        if not app.config["CAMPUS_BACKUP_DIR"]:
            abort(404)
        try:
            file = backup_now()
            flash(f"Snapshot saved: {file.name}")
        except (OSError, sqlite3.Error, RuntimeError):
            app.logger.exception("Portable backup failed")
            flash("Backup failed. Check available storage and permissions.")
        return redirect(url_for("control"))

    def student_values():
        def number(key, low, high, optional=False):
            raw = request.form.get(key, "").strip()
            if optional and not raw:
                return None
            value = int(raw)
            if not low <= value <= high:
                raise ValueError(key)
            return value
        values = {}
        for key, limit in (("roll",40), ("name",120), ("department",80)):
            v = request.form.get(key, "").strip()
            if not v or len(v) > limit:
                raise ValueError(key)
            values[key] = v
        values.update(semester=number("semester",1,12),
            attendance=number("attendance",0,100,True), marks=number("marks",0,100,True))
        return values

    @app.route("/students/new", methods=["GET", "POST"])
    @host_admin
    def add_student():
        if request.method == "GET":
            return render_template("student.html", student=None)
        try:
            row = Student(**student_values())
            db.session.add(row)
            db.session.flush()
            db.session.add(Audit(actor=current_user.username, action="create", record_id=row.id))
            db.session.commit()
        except (ValueError, IntegrityError):
            db.session.rollback()
            flash("Invalid data or duplicate roll number.")
            return redirect(url_for("add_student"))
        return redirect(url_for("dashboard"))

    @app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
    @host_admin
    def edit_student(student_id):
        row = db.get_or_404(Student, student_id)
        if request.method == "GET":
            return render_template("student.html", student=row)
        try:
            for key, value in student_values().items():
                setattr(row, key, value)
            db.session.add(Audit(actor=current_user.username, action="edit", record_id=row.id))
            db.session.commit()
        except (ValueError, IntegrityError):
            db.session.rollback()
            flash("Invalid data or duplicate roll number.")
            return redirect(url_for("edit_student", student_id=student_id))
        return redirect(url_for("dashboard"))

    @app.post("/students/<int:student_id>/delete")
    @host_admin
    def delete_student(student_id):
        row = db.get_or_404(Student, student_id)
        if db.session.scalar(select(User.id).where(User.student_id == row.id).limit(1)):
            flash("Remove the linked account before deleting this record.")
            return redirect(url_for("dashboard"))
        try:
            db.session.execute(db.delete(AcademicEntry).where(AcademicEntry.student_id==row.id))
            db.session.add(Audit(actor=current_user.username, action="delete", record_id=row.id))
            db.session.delete(row)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Record could not be deleted because it is in use.")
        return redirect(url_for("dashboard"))

    def scoped_query():
        stmt = select(Student)
        if current_user.role == "client":
            stmt = stmt.where(Student.id == current_user.student_id)
        elif current_user.role != "admin":
            abort(403)
        return stmt

    def summary():
        from intelligence import summarize
        # Unbounded aggregate view of the caller's authorized scope, not the 200-row dashboard limit.
        rows = db.session.execute(scoped_query().with_only_columns(Student.attendance, Student.marks)).all()
        return summarize(rows)

    @app.get("/analytics")
    @login_required
    def analytics():
        return render_template("analytics.html", stats=summary())

    @app.get("/reports.csv")
    @login_required
    def report_csv():
        from intelligence import csv_cell
        buf=io.StringIO()
        writer=csv.writer(buf)
        writer.writerow(["Roll","Name","Department","Semester","Attendance (%)","Marks (%)"])
        for s in db.session.scalars(scoped_query().order_by(Student.roll)):
            writer.writerow([csv_cell(getattr(s,k)) for k in ("roll","name","department","semester","attendance","marks")])
        return send_file(io.BytesIO(buf.getvalue().encode("utf-8-sig")),mimetype="text/csv",as_attachment=True,download_name="campusos-records.csv")

    @app.route("/assistant",methods=["GET","POST"])
    @login_required
    @limiter.limit("12 per minute",methods=["POST"])
    def assistant():
        from intelligence import answer, local_summary
        question = request.form.get("question","").strip()[:240]
        response = None
        mode = "Deterministic offline assistant"
        if request.method == "POST":
            stats=summary()
            response=answer(question,stats)
            if current_user.role=="admin" and admin_access() and app.config["CAMPUS_MODE"]=="lan" and request.form.get("model")=="1" and app.config["CAMPUS_LOCAL_MODEL"]:
                try:
                    response += "\n\nLocal model commentary (verify against statistics): " + local_summary(app.config["CAMPUS_LOCAL_MODEL"],stats)
                    mode="Verified statistics + local model commentary"
                except Exception:
                    mode="Local model unavailable; deterministic answer retained"
        return render_template("assistant.html", question=question,response=response,mode=mode,
            model_enabled=bool(app.config["CAMPUS_LOCAL_MODEL"] and current_user.role=="admin" and admin_access() and app.config["CAMPUS_MODE"]=="lan"))

    @app.get("/academics")
    @login_required
    def academics():
        student_rows = db.session.scalars(scoped_query().order_by(Student.roll)).all()
        allowed = [s.id for s in student_rows]
        entries = db.session.execute(select(AcademicEntry,Student.roll).join(Student,Student.id==AcademicEntry.student_id)
            .where(AcademicEntry.student_id.in_(allowed)).order_by(AcademicEntry.day.desc(),AcademicEntry.id.desc()).limit(500)).all()
        return render_template("academics.html", entries=entries, students=student_rows)

    @app.post("/academics/add")
    @host_admin
    def academic_add():
        try:
            sid=int(request.form["student_id"]); kind=request.form["kind"]
            subject=request.form["subject"].strip(); day=date.fromisoformat(request.form["day"])
            value=int(request.form["value"])
            if kind not in ("marks","attendance") or not 1<=len(subject)<=80 or not 0<=value<=100 or not db.session.get(Student,sid):
                raise ValueError()
            entry=AcademicEntry(student_id=sid,subject=subject,kind=kind,day=day,value=value)
            db.session.add(entry)
            db.session.flush()
            db.session.add(Audit(actor=current_user.username,action="academic-add",record_id=entry.id))
            db.session.commit()
            flash("Academic entry recorded. Summary fields remain independently managed.")
        except (ValueError,KeyError,IntegrityError):
            db.session.rollback();flash("Invalid or duplicate academic entry.")
        return redirect(url_for("academics"))

    @app.post("/academics/<int:entry_id>/delete")
    @host_admin
    def academic_delete(entry_id):
        entry=db.get_or_404(AcademicEntry,entry_id)
        db.session.delete(entry)
        db.session.add(Audit(actor=current_user.username,action="academic-delete",record_id=entry_id))
        db.session.commit()
        return redirect(url_for("academics"))

    @app.route("/announcements",methods=["GET","POST"])
    @login_required
    def announcements():
        if request.method=="POST":
            if current_user.role!="admin" or not admin_access(): abort(403)
            title=request.form.get("title","").strip(); body=request.form.get("body","").strip()
            if not 1<=len(title)<=120 or not 1<=len(body)<=1000:
                flash("Invalid announcement.")
            else:
                row=Announcement(title=title,body=body);db.session.add(row);db.session.flush()
                db.session.add(Audit(actor=current_user.username,action="announce",record_id=row.id));db.session.commit()
            return redirect(url_for("announcements"))
        rows=db.session.scalars(select(Announcement).order_by(Announcement.id.desc()).limit(100)).all()
        return render_template("announcements.html",rows=rows)

    @app.post("/announcements/<int:item_id>/delete")
    @host_admin
    def announcement_delete(item_id):
        row=db.get_or_404(Announcement,item_id);db.session.delete(row)
        db.session.add(Audit(actor=current_user.username,action="announce-delete",record_id=item_id));db.session.commit()
        return redirect(url_for("announcements"))

    @app.get("/audit")
    @host_admin
    def audit_view():
        rows=db.session.scalars(select(Audit).order_by(Audit.id.desc()).limit(200)).all()
        return render_template("audit.html",rows=rows)

    def account_password():
        password = request.form.get("password","")
        if not 12 <= len(password) <= 128:
            raise ValueError("Password must contain 12–128 characters.")
        if password != request.form.get("confirm_password",password):
            raise ValueError("Passwords do not match.")
        return generate_password_hash(password)

    @app.route("/accounts",methods=["GET","POST"])
    @host_admin
    def accounts():
        if request.method=="POST":
            username=request.form.get("username","").strip()
            try:
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}",username):
                    raise ValueError("Use 1–80 letters, digits, periods, underscores or hyphens.")
                if username.lower().startswith("demo-"):
                    raise ValueError("Choose a new username. The demo- prefix is reserved.")
                sid=int(request.form.get("student_id",""))
                if not db.session.get(Student,sid):
                    raise ValueError("Select an existing student.")
                if db.session.scalar(select(User.id).where(func.lower(User.username)==username.lower())):
                    raise ValueError("Username already exists. Use its Reset password button.")
                user=User(username=username,role="client",student_id=sid,password_hash=account_password())
                db.session.add(user);db.session.flush()
                db.session.add(Audit(actor=current_user.username,action="account-create",record_id=user.id));db.session.commit()
                flash("Client account created. Sign in from a separate browser with the new credentials.")
            except ValueError as exc:
                db.session.rollback();flash(str(exc) or "Invalid student or password.")
            except IntegrityError:
                db.session.rollback();flash("Username already exists or student is no longer available.")
            return redirect(url_for("accounts"))
        users=db.session.execute(select(User.id,User.username,User.role,Student.roll).outerjoin(Student,Student.id==User.student_id).order_by(User.username)).all()
        students=db.session.scalars(select(Student).order_by(Student.roll)).all()
        return render_template("accounts.html",users=users,students=students)

    @app.route("/accounts/<int:account_id>/reset",methods=["GET","POST"])
    @host_admin
    def account_reset(account_id):
        user=db.get_or_404(User,account_id)
        if user.role!="client":
            abort(403)
        if request.method=="POST":
            try:
                user.password_hash=account_password()
                db.session.add(Audit(actor=current_user.username,action="account-reset",record_id=user.id))
                db.session.commit()
                with activity_lock:
                    active_clients.pop(user.id,None)
                flash("Password reset. All previous sessions for this account are invalidated.")
                return redirect(url_for("accounts"))
            except ValueError as exc:
                db.session.rollback();flash(str(exc))
        return render_template("account_reset.html",account=user)

    @app.get("/health")
    def health():
        try:
            db.session.execute(select(Student.id).limit(1))
            db.session.execute(select(User.id).limit(1))
            db.session.execute(select(Audit.id).limit(1))
            db.session.execute(select(AcademicEntry.id).limit(1))
            db.session.execute(select(Announcement.id).limit(1))
            return {"status":"ready"}
        except Exception:
            db.session.rollback()
            return {"status":"unavailable"}, 503

    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        click.echo("Database initialized.")

    @app.cli.command("create-user")
    @click.argument("username")
    @click.option("--role", type=click.Choice(["admin","client"]), required=True)
    @click.option("--roll", default=None)
    @click.password_option(confirmation_prompt=True)
    def create_user(username, role, roll, password):
        if not 1 <= len(username) <= 80 or len(password) < 12:
            raise click.ClickException("Username must be 1–80 characters and password at least 12.")
        student = db.session.scalar(select(Student).where(Student.roll == roll)) if roll else None
        if role == "client" and student is None:
            raise click.ClickException("Client must be linked to an existing roll number.")
        if role == "admin" and roll:
            raise click.ClickException("Admin must not be linked to a student.")
        db.session.add(User(username=username, role=role, student_id=student.id if student else None,
                            password_hash=generate_password_hash(password)))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            raise click.ClickException("Username already exists.")
        click.echo("Account created.")
    return app
