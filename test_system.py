import secrets
import shutil
from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth.hashers import check_password, make_password
from django.test import Client
from django.utils import timezone
from hypothesis import given, settings
from hypothesis import strategies as st
from playwright.sync_api import expect, sync_playwright

from sis.core import Problem, decimal
from sis.models import Attendance, Audit, Score, Session, Staff, Student


@pytest.fixture
def users(db):
    pw = secrets.token_urlsafe(20)
    hashed = make_password(pw)
    for name in ["admin", "registrar", "teacher", "other"]:
        Staff.objects.create(
            username=name, password=hashed, role="teacher" if name == "other" else name
        )
    return pw


def post(c, path, d, status=200):
    res = c.post("/api/v1/" + path, d, content_type="application/json")
    assert res.status_code == status, res.content
    return res.json() if res.content else None


def client(name, pw):
    c = Client()
    post(c, "login", {"username": name, "password": pw})
    return c


def test_identity(users):
    a = client("admin", users)
    pw = secrets.token_urlsafe(20)
    s = post(
        a, "staff", {"username": "new", "role": "teacher", "temporaryPassword": pw}, 201
    )
    c = client("new", pw)
    assert c.get("/api/v1/classes").status_code == 403
    post(c, "password", {"current": pw, "new": users}, 204)
    assert c.get("/api/v1/classes").status_code == 401
    c = client("new", users)
    post(a, "staff/" + s["id"], {"suspend": True, "version": "2"})
    assert c.get("/api/v1/classes").status_code == 401
    post(a, "staff/" + s["id"], {"suspend": True, "version": "2"}, 409)
    assert a.get("/api/v1/students").status_code == 403
    assert Client(enforce_csrf_checks=True).post("/api/v1/login", {}).status_code == 403


def test_linked_account_reset_password_and_suspension_invalidate_sessions(users):
    admin = client("admin", users)
    temporary = secrets.token_urlsafe(18)
    linked = post(
        admin,
        "staff",
        {
            "username": "synthetic-linked-registrar",
            "role": "registrar",
            "temporaryPassword": temporary,
        },
        201,
    )
    account = Staff.objects.get(pk=linked["id"])
    assert linked["must_change"]
    assert "password" not in linked and account.password != temporary
    assert Audit.objects.filter(action="staff_create", target=account.pk).exists()

    first = client(account.username, temporary)
    second = client(account.username, temporary)
    assert Session.objects.filter(staff=account).count() == 2
    assert first.get("/api/v1/students").status_code == 403

    reset_password = secrets.token_urlsafe(18)
    post(
        admin,
        f"staff/{account.pk}",
        {"version": "1", "temporaryPassword": reset_password},
    )
    assert not Session.objects.filter(staff=account).exists()
    assert first.get("/api/v1/me").status_code == 401
    assert second.get("/api/v1/me").status_code == 401
    assert not check_password(temporary, Staff.objects.get(pk=account.pk).password)

    first = client(account.username, reset_password)
    second = client(account.username, reset_password)
    assert first.get("/api/v1/students").status_code == 403
    replacement = secrets.token_urlsafe(18)
    post(first, "password", {"current": reset_password, "new": replacement}, 204)
    assert not Session.objects.filter(staff=account).exists()
    assert first.get("/api/v1/me").status_code == 401
    assert second.get("/api/v1/me").status_code == 401

    current = client(account.username, replacement)
    assert current.get("/api/v1/me").status_code == 200
    assert check_password(replacement, Staff.objects.get(pk=account.pk).password)
    post(admin, f"staff/{account.pk}", {"version": "3", "suspend": True})
    assert not Session.objects.filter(staff=account).exists()
    assert current.get("/api/v1/me").status_code == 401
    assert Audit.objects.filter(
        action="staff_temporaryPassword", target=account.pk
    ).exists()
    assert Audit.objects.filter(action="password", actor=account).exists()
    assert Audit.objects.filter(action="staff_suspend", target=account.pk).exists()


def test_linked_account_logout_and_revocation_are_session_scoped(users):
    admin = client("admin", users)
    temporary = secrets.token_urlsafe(18)
    linked = post(
        admin,
        "staff",
        {
            "username": "synthetic-linked-teacher",
            "role": "teacher",
            "temporaryPassword": temporary,
        },
        201,
    )
    account = Staff.objects.get(pk=linked["id"])
    first = client(account.username, temporary)
    second = client(account.username, temporary)
    assert Session.objects.filter(staff=account).count() == 2

    post(first, "logout", {}, 204)
    assert first.get("/api/v1/me").status_code == 401
    assert second.get("/api/v1/me").status_code == 200
    assert Session.objects.filter(staff=account).count() == 1

    post(admin, f"staff/{account.pk}", {"version": "1", "suspend": True})
    assert not Session.objects.filter(staff=account).exists()
    assert second.get("/api/v1/me").status_code == 401
    assert Audit.objects.filter(action="logout", actor=account).exists()
    assert Audit.objects.filter(action="staff_suspend", target=account.pk).exists()


def test_records(users):
    r = client("registrar", users)
    t = client("teacher", users)
    other = client("other", users)
    today = timezone.localdate()
    dates = {"starts": str(today - timedelta(days=10)), "ends": str(today)}
    g = post(
        r,
        "classes",
        dict(
            dates,
            label="Science",
            teacher=str(Staff.objects.get(username="teacher").id),
        ),
        201,
    )
    path = "classes/" + g["id"]
    ids = []
    for n in ["001", "002"]:
        d = {"name": "Zoë 李", "admission": n}
        s = post(r, "students", d, 201)
        post(r, "students", d, 409)
        en = dict(dates, student=s["id"])
        e = post(r, path + "/enrollments", en, 201)
        ids.append(e["id"])
        post(r, path + "/enrollments", en, 409)
        post(r, "students/" + s["id"], {"version": "1", "archived": True}, 409)
    assert Student.objects.count() == 2
    a = path + "/attendance"
    assert other.get("/api/v1/" + a, {"day": str(today)}).status_code == 404
    assert t.get("/api/v1/students").status_code == 403
    rows = [{"enrollment": i, "status": "present", "version": "0"} for i in ids]
    payload = {"day": str(today), "rows": rows}
    rows[1]["status"] = "unknown"
    post(t, a, payload, 422)
    assert not Attendance.objects.exists()
    rows[1]["status"] = "late"
    post(t, a, payload)
    post(t, a, payload, 409)
    test = post(
        t,
        path + "/assessments",
        {"title": "Quiz", "day": str(today), "maximum": "10"},
        201,
    )
    score = "assessments/" + test["id"] + "/scores"
    data = {"rows": [{"enrollment": ids[1], "version": "0", "points": "11"}]}
    post(t, score, data, 422)
    data["rows"][0]["points"] = "0"
    post(t, score, data)
    assert Score.objects.get().points == 0
    report = r.get(
        "/api/v1/students/" + s["id"] + "/report", {"enrollment": ids[1]}
    ).json()
    assert report["counts"] == {"late": 1} and report["data"][0]["points"] == "0.00"
    assert Audit.objects.filter(action="report").exists()
    post(r, "enrollments/" + e["id"], {"ends": dates["starts"], "version": "1"}, 409)


@pytest.mark.parametrize("value", ["-1", "1.234", "NaN", "100000", "Infinity"])
def test_decimal(value):
    with pytest.raises(Problem):
        decimal({"x": value}, "x")


@pytest.mark.django_db(transaction=True)
def test_browser(live_server, users):
    day = str(timezone.localdate())
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        p = browser.new_page()
        p.set_default_timeout(4000)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)

        def click(name):
            p.get_by_role("button", name=name, exact=True).click()

        def fill(name, value):
            p.get_by_label(name, exact=True).first.fill(value)

        def login(name):
            p.goto(live_server.url)
            fill("Username", name)
            fill("Password", users)
            click("Sign in")
            expect(p.locator("nav")).to_contain_text("Sign out")

        def layout():
            for w in [320, 375, 768, 1024, 1280, 1440]:
                p.set_viewport_size({"width": w, "height": 900})
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")

        login("registrar")
        layout()
        click("Classes")
        fill("Class name", "Orchid")
        p.get_by_label("Teacher", exact=True).select_option(label="teacher")
        fill("End", day)
        click("Create class")
        expect(p.locator("article")).to_contain_text("Orchid")
        click("Students")
        fill("Full name", "Alex Sample")
        fill("Admission number", "001")
        click("Register student")
        p.get_by_label("Class", exact=True).select_option(index=1)
        fill("End", day)
        click("Enroll")
        expect(p.get_by_text("View report")).to_be_visible()
        click("Sign out")
        expect(p.get_by_text("Staff sign in")).to_be_visible()
        login("teacher")
        click("Attendance")
        p.get_by_label("Alex Sample · status").select_option("present")
        click("Save changes")
        expect(p.locator("#notice")).to_have_text("Saved.")
        p.reload()
        click("Attendance")
        expect(p.get_by_label("Alex Sample · status")).to_have_value("present")
        layout()
        p.evaluate(Path("node_modules/axe-core/axe.min.js").read_text())
        assert not p.evaluate("async()=> (await axe.run()).violations.map(v=>v.id)")
        click("Classes")
        click("Assessments")
        fill("Title", "Pending")
        click("Add assessment")
        expect(p.get_by_text("Pending", exact=True)).to_be_visible()
        fill("Title", "Final")
        click("Add assessment")
        p.locator(".row").filter(has_text="Final").get_by_role(
            "button", name="Scores"
        ).click()
        fill("Alex Sample · points", "0")
        click("Save changes")
        expect(p.locator("#notice")).to_have_text("Saved.")
        click("Sign out")
        expect(p.get_by_text("Staff sign in")).to_be_visible()
        login("registrar")
        click("Open record")
        click("View report")
        expect(p.get_by_text("0.00 / 100.00")).to_be_visible()
        expect(p.get_by_text("Ungraded / 100.00")).to_be_visible()
        p.emulate_media(media="print")
        expect(p.get_by_text("Ungraded / 100.00")).to_be_visible()
        expect(p.get_by_text("0.00 / 100.00")).to_be_visible()
        if shutil.which("pdftotext"):
            import subprocess

            text = subprocess.run(
                ["pdftotext", "-", "-"], input=p.pdf(), check=True, capture_output=True
            ).stdout.decode()
            assert "Ungraded / 100.00" in text and "0.00 / 100.00" in text
        p.emulate_media(media="screen")
        layout()
        assert not errors
        browser.close()


@pytest.mark.django_db(transaction=True)
def test_two_clients(users):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from django.db import connections

    student = Student.objects.create(name="First", admission="001")
    clients = [client("registrar", users) for _ in range(2)]
    barrier = Barrier(2)

    def change(i):
        try:
            barrier.wait(timeout=5)
            return (
                clients[i]
                .post(
                    f"/api/v1/students/{student.id}",
                    {"version": "1", "name": f"Edit {i}"},
                    content_type="application/json",
                )
                .status_code
            )
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as executor:
        assert sorted(executor.map(change, [0, 1])) == [200, 409]
    student.refresh_from_db()
    assert student.version == 2


def test_transfer(users):
    r = client("registrar", users)
    t = str(Staff.objects.get(username="teacher").pk)
    dates = {"starts": "2025-01-01", "ends": "2025-12-31"}
    a, b = [
        post(r, "classes", {**dates, "teacher": t, "label": name}, 201)["id"]
        for name in ["A", "B"]
    ]
    s = post(r, "students", {"name": "Student", "admission": "003"}, 201)
    prior = post(r, f"classes/{a}/enrollments", dict(dates, student=s["id"]), 201)
    transfer = {
        "student": s["id"],
        "prior": {"id": prior["id"], "version": "1"},
        "starts": "2025-02-01",
        "ends": dates["ends"],
    }
    post(r, f"classes/{b}/enrollments", transfer, 201)
    assert (
        r.get("/api/v1/students/" + s["id"]).json()["data"][0]["ends"] == "2025-01-31"
    )
    post(r, f"classes/{b}/enrollments", transfer, 409)
    post(r, "students/" + s["id"], {"version": "1", "archived": True})
    post(r, "classes/" + a, {"version": "1", "close": True})
    post(r, "classes/" + a + "/enrollments", dict(dates, student=s["id"]), 409)


def test_expiry(users):
    from sis.models import Session

    c = client("teacher", users)
    Session.objects.update(seen=timezone.now() - timedelta(minutes=16))
    assert c.get("/api/v1/classes").status_code == 401


def test_rate(users):
    c = Client()
    for i in range(5):
        post(c, "login", {"username": "teacher", "password": "invalid"}, 401)
    post(c, "login", {"username": "teacher", "password": "invalid"}, 429)


def test_bootstrap(db, monkeypatch):
    from django.core.management import call_command
    from django.core.management.base import CommandError

    pw = secrets.token_urlsafe(18)
    monkeypatch.setattr("builtins.input", lambda prompt: "head")
    monkeypatch.setattr("sis.management.commands.bootstrap.getpass", lambda *args: pw)
    call_command("bootstrap")
    with pytest.raises(CommandError):
        call_command("bootstrap")
    c = client("head", pw)
    response = c.get("/api/v1/audit")
    assert response.json()["data"][0]["action"] == "login"
    assert "X-Request-ID" in response
    post(c, "logout", {}, 204)
    assert c.get("/api/v1/me").status_code == 401


@pytest.mark.django_db(transaction=True)
def test_two_browsers_without_external_requests(live_server, users):
    day = str(timezone.localdate())
    errors = []

    def local_only(route):
        if route.request.url.startswith(live_server.url + "/"):
            route.continue_()
        else:
            errors.append("external request")
            route.abort()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))

        def open_staff(name, width):
            ctx = browser.new_context(
                viewport={"width": width, "height": 900}, service_workers="block"
            )
            ctx.route("**/*", local_only)
            page = ctx.new_page()
            page.set_default_timeout(7000)
            page.on(
                "console",
                lambda m: errors.append(m.type) if m.type == "error" else None,
            )
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on(
                "response",
                lambda response: (
                    errors.append(str(response.status))
                    if response.status >= 400
                    else None
                ),
            )
            page.goto(live_server.url)
            page.get_by_label("Username").fill(name)
            page.get_by_label("Password").fill(users)
            page.get_by_role("button", name="Sign in").click()
            expect(page.locator("nav")).to_contain_text("Sign out")
            return page

        registrar = open_staff("registrar", 1440)
        teacher = open_staff("teacher", 375)
        registrar.get_by_role("button", name="Classes", exact=True).click()
        registrar.get_by_label("Class name").fill("Reading")
        registrar.get_by_label("Teacher", exact=True).select_option(label="teacher")
        registrar.get_by_label("End", exact=True).fill(day)
        registrar.get_by_role("button", name="Create class").click()
        expect(registrar.get_by_text("Reading", exact=True)).to_be_visible()
        registrar.get_by_role("button", name="Students", exact=True).click()
        registrar.get_by_label("Full name", exact=True).fill("Test Learner")
        registrar.get_by_label("Admission number", exact=True).first.fill("044")
        registrar.get_by_role("button", name="Register student").click()
        registrar.get_by_label("Class", exact=True).select_option(
            label=f"Reading · {day} – {day}"
        )
        registrar.get_by_label("End", exact=True).fill(day)
        registrar.get_by_role("button", name="Enroll", exact=True).click()
        expect(registrar.get_by_text("View report")).to_be_visible()
        teacher.reload()
        registrar.reload()
        registrar.get_by_text("Open record").click()
        registrar.get_by_text("View report").click()

        def count():
            return registrar.locator(".row").filter(has_text="present").locator("p")

        expect(count()).to_have_text("0")
        teacher.get_by_text("Attendance", exact=True).click()
        teacher.get_by_label("Test Learner · status").select_option("present")
        teacher.get_by_text("Save changes").click()
        expect(teacher.locator("#notice")).to_have_text("Saved.")
        teacher.get_by_role("button", name="Classes", exact=True).click()
        teacher.get_by_role("button", name="Assessments", exact=True).click()
        teacher.get_by_label("Title", exact=True).fill("Quiz")
        teacher.get_by_role("button", name="Add assessment").click()
        teacher.get_by_role("button", name="Scores", exact=True).click()
        teacher.get_by_label("Test Learner · points").fill("85.25")
        teacher.get_by_text("Save changes").click()
        expect(teacher.locator("#notice")).to_have_text("Saved.")
        registrar.reload()
        registrar.get_by_text("Open record").click()
        registrar.get_by_text("View report").click()
        expect(count()).to_have_text("1")
        expect(registrar.get_by_text("85.25 / 100.00")).to_be_visible()
        registrar.emulate_media(media="print")
        expect(registrar.locator("nav")).to_be_hidden()
        assert registrar.pdf().startswith(b"%PDF-")
        registrar.emulate_media(media="screen")
        teacher.get_by_text("Sign out").click()
        expect(teacher.get_by_text("Staff sign in")).to_be_visible()
        registrar.reload()
        expect(registrar.get_by_text("Open record")).to_be_visible()
        teacher.get_by_label("Username").fill("teacher")
        teacher.get_by_label("Password").fill(users)
        teacher.get_by_role("button", name="Sign in").click()
        teacher.get_by_role("button", name="Assessments", exact=True).click()
        teacher.get_by_role("button", name="Scores", exact=True).click()
        expect(teacher.get_by_label("Test Learner · points")).to_have_value("85.25")
        assert not errors
        browser.close()


def test_contract_boundaries(users):
    c = client("registrar", users)
    group = {
        "teacher": str(Staff.objects.get(username="teacher").id),
        "label": "Art",
        "starts": "20250101",
        "ends": "2025-12-31",
    }
    post(c, "classes", group, 422)
    assert c.get("/api/v1/students?limit=1&limit=2").status_code == 400
    assert c.get("/api/v1/students/search").status_code == 404
    assert (
        c.post(
            "/api/v1/students",
            '{"name":"First","name":"Second","admission":"A"}',
            content_type="application/json",
        ).status_code
        == 400
    )
    assert not Student.objects.exists()


def test_malformed_roster_rows(users):
    r = client("registrar", users)
    teacher = Staff.objects.get(username="teacher")
    g = post(
        r,
        "classes",
        {
            "label": "Blue",
            "teacher": str(teacher.id),
            "starts": "2025-01-01",
            "ends": "2025-12-31",
        },
        201,
    )
    c = client("teacher", users)
    post(
        c,
        "classes/" + g["id"] + "/attendance",
        {"day": "2025-01-02", "rows": [None]},
        422,
    )
    assert not Attendance.objects.exists()


def test_unknown_staff_resource(users):
    a = client("admin", users)
    assert a.get("/api/v1/staff/999999").status_code == 404


def test_cursors_and_access(users):
    r = client("registrar", users)
    Student.objects.bulk_create(
        [Student(name=f"Row {i}", admission=str(i)) for i in range(51)]
    )
    first = r.get("/api/v1/students").json()
    assert len(first["data"]) == 50
    token = first["pagination"]["nextCursor"]
    second = r.get("/api/v1/students", {"after": token}).json()
    assert len(second["data"]) == 1
    assert second["pagination"]["hasMore"] is False
    assert second["data"][0]["id"] not in {s["id"] for s in first["data"]}
    assert r.get("/api/v1/students", {"after": token + "x"}).status_code == 422
    for path in ("staff", "audit", "classes/1/assessments"):
        assert r.get("/api/v1/" + path).status_code in (403, 404)


def test_ready_schema(users):
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("SELECT indexname FROM pg_indexes WHERE tablename LIKE 'sis_%%'")
        names = {name for (name,) in cursor.fetchall()}
    assert {
        "student_name_prefix",
        "sis_staff_role_0406f5_idx",
        "sis_audit_entity_144549_idx",
        "sis_student_archive_a48348_idx",
        "sis_group_teacher_b31bdc_idx",
        "sis_enrollm_group_i_52e92c_idx",
    } <= names


def test_archive_conflict_and_direct_audit_guard(users):
    from django.db import IntegrityError, transaction

    r = client("registrar", users)
    s = post(r, "students", {"name": "Sample", "admission": "78"}, 201)
    post(r, "students/" + s["id"], {"archived": True, "version": "1"})
    post(r, "students/" + s["id"], {"name": "Stale", "version": "1"}, 409)
    assert r.get("/api/v1/students").json()["data"] == []
    assert (
        r.get("/api/v1/students", {"archived": "true"}).json()["data"][0]["name"]
        == "Sample"
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Audit.objects.filter(action="register").update(action="changed")
    assert Audit.objects.filter(action="register").exists()


@settings(max_examples=1000, derandomize=True)
@given(st.integers(min_value=0, max_value=9999999))
def test_exact_decimal_round_trip(hundredths):
    value = f"{hundredths // 100}.{hundredths % 100:02d}"
    parsed = decimal({"score": value}, "score")
    assert parsed * 100 == hundredths
    assert str(parsed) == value


@pytest.mark.django_db(transaction=True)
def test_staff_activation_browser(live_server, users):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.set_default_timeout(6000)
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
        page.goto(live_server.url)

        def login(name, password):
            page.get_by_label("Username", exact=True).fill(name)
            page.get_by_label("Password", exact=True).fill(password)
            page.get_by_role("button", name="Sign in").click()

        login("admin", users)
        expect(page.get_by_role("heading", name="Staff accounts")).to_be_visible()
        temporary = secrets.token_urlsafe(18)
        page.get_by_label("Username", exact=True).fill("fresh")
        page.get_by_label("Role", exact=True).first.select_option("teacher")
        page.get_by_label("Temporary password · 12+ characters", exact=True).fill(
            temporary
        )
        page.get_by_role("button", name="Create account").click()
        expect(page.get_by_text("fresh", exact=True)).to_be_visible()
        page.get_by_role("button", name="Sign out").click()
        expect(page.get_by_text("Staff sign in")).to_be_visible()
        login("fresh", temporary)
        page.get_by_label("Current password").fill(temporary)
        page.get_by_label("New password").fill(users)
        page.get_by_text("Change and sign out").click()
        expect(page.get_by_text("Staff sign in")).to_be_visible()
        login("fresh", users)
        expect(page.get_by_role("heading", name="Classes", exact=True)).to_be_visible()
        assert not errors
        browser.close()
