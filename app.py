import os
import ipaddress
from datetime import datetime, timezone
from functools import wraps
import click
from flask import current_app, Flask, abort, flash, redirect, render_template, request, url_for, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import select, or_, text
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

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

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.environ.get("CAMPUS_SECRET_KEY"),
        SQLALCHEMY_DATABASE_URI=os.environ.get("CAMPUS_DATABASE_URL"),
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
        # Railway terminates TLS at its edge. Trust scheme only, never client IP.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    uri = app.config['SQLALCHEMY_DATABASE_URI']
    if isinstance(uri, str) and uri.startswith('mysql://'):
        app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://' + uri[len('mysql://'):]
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
    db.init_app(app)
    limiter.init_app(app)
    login.init_app(app)
    login.login_view = "sign_in"
    csrf.init_app(app)

    @app.before_request
    def restrict_admin_session():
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
                    return redirect(url_for("dashboard"))
            flash("Invalid credentials or access is not permitted.")
        return render_template("login.html")

    @app.post("/logout")
    @login_required
    def sign_out():
        logout_user()
        session.clear()
        return redirect(url_for("sign_in"))

    @app.get("/")
    @login_required
    def dashboard():
        q = request.args.get("q", "").strip()[:120]
        stmt = select(Student)
        if current_user.role == "client":
            stmt = stmt.where(Student.id == current_user.student_id)
        elif current_user.role != "admin":
            abort(403)
        if q:
            stmt = stmt.where(or_(Student.roll.contains(q, autoescape=True),
                Student.name.contains(q, autoescape=True), Student.department.contains(q, autoescape=True)))
        rows = db.session.scalars(stmt.order_by(Student.roll).limit(200)).all()
        return render_template("dashboard.html", students=rows, q=q)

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
            db.session.add(Audit(actor=current_user.username, action="delete", record_id=row.id))
            db.session.delete(row)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Record could not be deleted because it is in use.")
        return redirect(url_for("dashboard"))

    @app.get("/health")
    def health():
        try:
            db.session.execute(select(Student.id).limit(1))
            db.session.execute(select(User.id).limit(1))
            db.session.execute(select(Audit.id).limit(1))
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
