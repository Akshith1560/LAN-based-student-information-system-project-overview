"""Defensive contract and isolation checks against a disposable PostgreSQL database."""

import secrets
import shutil
from datetime import timedelta
from types import SimpleNamespace
from typing import Literal

import pytest
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from playwright.sync_api import expect, sync_playwright

from sis.models import (
    Assessment,
    Attendance,
    Audit,
    Enrollment,
    Group,
    Score,
    Session,
    Staff,
    Student,
)

BASE = "/api/v1/"


def send(c, path, data):
    return c.post(BASE + path, data, content_type="application/json")


@pytest.fixture
def school(db):
    pw = secrets.token_urlsafe(20)
    hashed = make_password(pw)
    actors = {}
    clients = {}
    for name in ("admin", "registrar", "teacher", "second"):
        actors[name] = Staff.objects.create(
            username=name, password=hashed, role="teacher" if name == "second" else name
        )
        clients[name] = Client()
        assert (
            send(clients[name], "login", {"username": name, "password": pw}).status_code
            == 200
        )
    day = timezone.localdate()
    group = Group.objects.create(
        label="Blue",
        teacher=actors["teacher"],
        starts=day - timedelta(days=2),
        ends=day,
    )
    s = Student.objects.create(name="Demo student", admission="074")
    member = Enrollment.objects.create(
        student=s, group=group, starts=group.starts, ends=day
    )
    exam = Assessment.objects.create(group=group, title="Maths", day=day, maximum=10)
    return SimpleNamespace(
        **clients,
        actors=actors,
        member=member,
        student=s,
        group=group,
        exam=exam,
        day=str(day),
        pw=pw,
    )


def test_logout_after_normal_write_quota(school):
    from sis.views import throttle

    user = school.actors["registrar"]
    for _ in range(30):
        throttle(f"{user.pk}:30", 30)
    assert send(school.registrar, "logout", {}).status_code == 204
    assert not Session.objects.filter(staff=user).exists()


def test_unknown_host_rejected(client):
    assert client.get("/", HTTP_HOST="unconfigured.invalid").status_code == 400


def test_readiness_missing_schema(db):
    from django.db import transaction

    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("ALTER TABLE sis_score RENAME TO unavailable_scores")
        assert Client().get("/readyz").status_code == 503
        transaction.set_rollback(True)


def test_anonymous_lan_probes_return_only_status(db):
    client = Client()
    for path in ("/health", "/healthz", "/readyz"):
        response = client.get(path)
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_bounded_class_write_queries(school):
    g = school.group
    pupils = Student.objects.bulk_create(
        [Student(name=f"Pupil {i}", admission=f"S{i}") for i in range(30)]
    )
    members = Enrollment.objects.bulk_create(
        [Enrollment(student=s, group=g, starts=g.starts, ends=g.ends) for s in pupils]
    )
    path = f"classes/{g.pk}/attendance"
    for version, status in [("0", "present"), ("1", "late")]:
        rows = [
            {
                "enrollment": str(m.pk),
                "version": version,
                "status": status,
                "reason": "review",
            }
            for m in members
        ]
        with CaptureQueriesContext(connection) as captured:
            response = send(school.teacher, path, {"rows": rows, "day": school.day})
        assert response.status_code == 200
        print("attendance write statements", version, len(captured))
        assert len(captured) <= 30
        assert Attendance.objects.filter(status=status).count() == 30
        assert (
            Audit.objects.filter(action="attendance").count() == 30 * int(version) + 30
        )
    with CaptureQueriesContext(connection) as captured:
        data = school.teacher.get(BASE + path, {"day": school.day}).json()
    assert len(data["data"]) == 31 and len(captured) <= 25


@pytest.mark.django_db(transaction=True)
def test_unsaved_attendance_guard(live_server, school):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 320, "height": 728})
        page.set_default_timeout(6000)
        page.goto(live_server.url)
        page.get_by_label("Username").fill("teacher")
        page.get_by_label("Password").fill(school.pw)
        page.get_by_text("Sign in", exact=True).click()
        page.get_by_text("Attendance", exact=True).click()
        status = page.get_by_label("Demo student · status")
        status.select_option("present")
        page.get_by_text("Show date", exact=True).click()
        confirmation = page.get_by_role("dialog", name="Leave this page?")
        expect(confirmation).to_be_visible()
        expect(confirmation).to_contain_text(
            "This page has unsaved edits. Leaving now will discard them."
        )
        confirmation.get_by_role("button", name="Keep editing").click()
        expect(page.locator("#notice")).to_be_empty()
        expect(status).to_have_value("present")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        browser.close()


def test_route_access_matrix(school):
    g = f"classes/{school.group.id}"
    t = f"assessments/{school.exam.id}/scores"
    s = f"students/{school.student.id}"
    e = f"enrollments/{school.member.id}"
    # Scope checks precede validation of data for protected operations.
    scopes = {
        "admin": [
            ("staff", "GET"),
            ("staff", "POST"),
            ("staff/" + str(school.actors["teacher"].id), "POST"),
            ("audit", "GET"),
        ],
        "registrar": [
            ("students", "GET"),
            ("students", "POST"),
            ("students/search", "POST"),
            (s, "GET"),
            (s, "POST"),
            (s + "/report", "GET"),
            ("teachers", "GET"),
            ("classes", "POST"),
            (g, "POST"),
            (g + "/enrollments", "POST"),
            (e, "POST"),
        ],
        "teacher": [
            (g + "/attendance", "GET"),
            (g + "/attendance", "POST"),
            (g + "/assessments", "GET"),
            (g + "/assessments", "POST"),
            (t, "GET"),
            (t, "POST"),
        ],
        "registrar teacher": [("classes", "GET"), (g + "/roster", "GET")],
        "admin registrar teacher": [
            ("me", "GET"),
            ("logout", "POST"),
            ("password", "POST"),
        ],
    }
    clients = {
        "anonymous": Client(),
        "admin": school.admin,
        "registrar": school.registrar,
        "teacher": school.teacher,
    }
    for roles, requests in scopes.items():
        for path, method in requests:
            for role, c in clients.items():
                if role in roles.split():
                    continue
                response = c.get(BASE + path) if method == "GET" else send(c, path, {})
                assert response.status_code == (401 if role == "anonymous" else 403), (
                    path,
                    method,
                    role,
                    response.status_code,
                )
                assert "Demo student" not in response.content.decode()
    assert not Attendance.objects.exists() and not Score.objects.exists()
    assert not Audit.objects.exclude(action="login").exists()


def test_assignment_and_report_boundaries(school):
    g = f"classes/{school.group.id}"
    t = f"assessments/{school.exam.id}/scores"
    c = school.second
    assert c.get(BASE + "classes").json()["data"] == []
    paths = [g + "/attendance", g + "/assessments", t]
    for path in [*paths, g + "/roster"]:
        assert c.get(BASE + path, {"day": school.day}).status_code == 404
    for path in paths:
        assert send(c, path, {}).status_code == 404
    other = Student.objects.create(name="Other", admission="075")
    assert (
        school.registrar.get(
            BASE + f"students/{other.id}/report", {"enrollment": str(school.member.id)}
        ).status_code
        == 404
    )
    assert (
        send(
            school.registrar,
            g,
            {"version": "1", "teacher": str(school.actors["second"].pk)},
        ).status_code
        == 200
    )
    assert school.teacher.get(BASE + t).status_code == 404
    assert c.get(BASE + t).status_code == 200
    assert not Score.objects.exists() and not Attendance.objects.exists()


def test_score_corrections_and_stale_version(school):
    path = f"assessments/{school.exam.id}/scores"
    row = {"enrollment": str(school.member.pk), "version": "0", "points": "0"}
    assert send(school.teacher, path, {"rows": [row]}).status_code == 200
    mark = Score.objects.get()
    edit = {**row, "version": "1", "points": "10", "reason": "correction"}
    assert send(school.teacher, path, {"rows": [edit]}).status_code == 200
    assert send(school.teacher, path, {"rows": [edit]}).status_code == 409
    mark.refresh_from_db()
    assert mark.points == 10 and mark.version == 2
    assert (
        Audit.objects.filter(
            action="score", target=mark.pk, reason="correction"
        ).count()
        == 1
    )


@pytest.mark.django_db(transaction=True)
def test_concurrent_class_writes(school):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from django.db import connections

    peer = Client()
    assert (
        send(peer, "login", {"username": "teacher", "password": school.pw}).status_code
        == 200
    )
    barrier = Barrier(2)

    def save(c, status):
        try:
            barrier.wait(timeout=5)
            data = {
                "day": school.day,
                "rows": [
                    {
                        "enrollment": str(school.member.pk),
                        "version": "0",
                        "status": status,
                    }
                ],
            }
            return send(c, f"classes/{school.group.pk}/attendance", data).status_code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as executor:
        codes = list(executor.map(save, [school.teacher, peer], ["late", "present"]))
    assert sorted(codes) == [200, 409]
    assert Attendance.objects.count() == 1
    assert Audit.objects.filter(action="attendance").count() == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("SIS_HOST", "*"),
        ("SIS_SECRET", "short"),
        ("SIS_LOCAL", "yes"),
        ("SIS_ZONE", "unknown"),
    ],
)
def test_configuration_is_validated(monkeypatch, field, value):
    import runpy

    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setenv(field, value)
    with pytest.raises(ImproperlyConfigured):
        runpy.run_path("sis/settings.py")


def test_invalid_filter_types(school):
    for data in [{"after": []}, {"limit": 3}, {"namePrefix": False}, {"admission": 0}]:
        assert send(school.registrar, "students/search", data).status_code == 422


@pytest.mark.parametrize("host", ["localhost", "school.example.org", "192.168.1.40"])
def test_configured_lan_host(monkeypatch, host):
    import runpy

    monkeypatch.setenv("SIS_HOST", host)
    assert host in runpy.run_path("sis/settings.py")["ALLOWED_HOSTS"]


@pytest.mark.django_db(transaction=True)
def test_registrar_large_lists(live_server, school):
    today = timezone.localdate()
    staff = Staff.objects.bulk_create(
        [
            Staff(username=f"educator{i}", role="teacher", password="!")
            for i in range(51)
        ]
    )
    groups = Group.objects.bulk_create(
        [
            Group(
                label=f"Group {i}",
                teacher=staff[-1],
                starts=today - timedelta(days=100),
                ends=today,
            )
            for i in range(51)
        ]
    )
    Enrollment.objects.bulk_create(
        [
            Enrollment(
                student=school.student,
                group=g,
                starts=today - timedelta(days=i + 4),
                ends=today - timedelta(days=i + 4),
            )
            for i, g in enumerate(groups)
        ]
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        p = browser.new_page(viewport={"width": 375, "height": 812})
        p.set_default_timeout(5000)
        requests: list[str] = []
        p.on(
            "request", lambda req: requests.append(req.url) if BASE in req.url else None
        )
        p.goto(live_server.url)
        p.get_by_label("Username").fill("registrar")
        p.get_by_label("Password").fill(school.pw)
        p.get_by_text("Sign in", exact=True).click()
        p.get_by_text("Open record").click()
        expect(p.get_by_text("Enrollment history")).to_be_visible()
        assert (
            sum("/students/" + str(school.student.pk) in url for url in requests) == 1
        )
        assert sum("/classes" in url for url in requests) == 1
        expect(p.get_by_text("View report", exact=True)).to_have_count(50)
        select = p.get_by_label("Class", exact=True)
        select.select_option(index=1)
        p.get_by_text("Next classes", exact=True).click()
        expect(select).to_have_value(str(school.group.pk))
        select.select_option(value=str(groups[-1].pk))
        p.get_by_text("First classes", exact=True).click()
        expect(select).to_have_value(str(groups[-1].pk))
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.get_by_text("Next page", exact=True).click()
        discard_dialog = p.get_by_role("dialog", name="Leave this page?")
        expect(discard_dialog).to_be_visible()
        discard_dialog.get_by_role("button", name="Discard edits").click()
        expect(p.get_by_text("View report", exact=True)).to_have_count(2)
        expect(p.get_by_text("End enrollment", exact=True)).to_have_count(2)
        p.get_by_role("button", name="Classes", exact=True).click()
        field = p.get_by_label("Class name")
        field.fill("New group")
        assert sum("/teachers" in url for url in requests) == 1
        p.get_by_role("button", name="Next teachers", exact=True).click()
        expect(field).to_have_value("New group")
        p.get_by_label("Teacher", exact=True).first.select_option(label="educator50")
        p.get_by_label("End", exact=True).fill(str(today))
        p.get_by_text("Create class", exact=True).click()
        expect(p.locator("#notice")).to_have_text("Saved.")
        browser.close()
    assert Group.objects.get(label="New group").teacher_id == staff[-1].id


@pytest.mark.django_db(transaction=True)
def test_registrar_recovery(live_server, school):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        p = browser.new_page(viewport={"width": 375, "height": 812})
        p.set_default_timeout(5000)
        p.goto(live_server.url)
        p.get_by_label("Username").fill("registrar")
        p.get_by_label("Password").fill(school.pw)
        p.get_by_text("Sign in", exact=True).click()
        p.get_by_label("Name starts with").fill("No results")
        p.get_by_role("button", name="Search", exact=True).click()
        expect(p.get_by_text("No students match this view.")).to_be_visible()
        p.get_by_text("Reset filters").click()
        expect(p.get_by_text("Open record")).to_be_visible()
        p.get_by_text("Archive", exact=True).click()
        expect(p.get_by_text("No archived students.")).to_be_visible()
        p.get_by_text("Active students", exact=True).click()
        name = p.get_by_label("Full name")
        name.fill("Test recovery")
        admission = p.get_by_label("Admission number", exact=True).first
        admission.fill("BAD CODE")
        save = p.get_by_text("Register student", exact=True)
        save.click()
        expect(p.locator("#error")).to_contain_text("Use letters")
        expect(p.locator("#error")).to_be_focused()
        admission.fill("RECOVER01")
        p.context.set_offline(True)
        save.click()
        expect(p.locator("#error")).to_contain_text("Connection interrupted")
        expect(p.locator("#error")).to_be_focused()
        expect(name).to_have_value("Test recovery")
        expect(admission).to_have_value("RECOVER01")
        p.context.set_offline(False)
        save.click()
        expect(p.get_by_role("heading", name="Test recovery")).to_be_visible()
        browser.close()
    assert Student.objects.filter(admission="RECOVER01").count() == 1


@pytest.mark.django_db(transaction=True)
def test_keyboard_same_name_roster(live_server, school):
    from pathlib import Path

    second = Student.objects.create(name=school.student.name, admission="099")
    second_member = Enrollment.objects.create(
        student=second,
        group=school.group,
        starts=school.group.starts,
        ends=school.group.ends,
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        p = browser.new_page(viewport={"width": 375, "height": 812})
        p.set_default_timeout(6000)
        p.goto(live_server.url)
        expect(p.get_by_text("Staff sign in")).to_be_visible()
        p.keyboard.press("Tab")
        expect(p.locator(".skip")).to_be_focused()
        p.keyboard.press("Enter")
        expect(p.locator("main")).to_be_focused()
        p.keyboard.press("Tab")
        expect(p.get_by_label("Username")).to_be_focused()
        p.keyboard.type("teacher")
        p.keyboard.press("Tab")
        p.keyboard.type(school.pw)
        p.keyboard.press("Enter")
        attendance = p.get_by_role("button", name="Attendance", exact=True)
        expect(attendance).to_be_visible()
        attendance.focus()
        p.keyboard.press("Enter")
        controls = p.get_by_label("Demo student · status")
        expect(controls).to_have_count(2)
        save = p.get_by_role("button", name="Save changes")
        save.focus()
        p.keyboard.press("Enter")
        expect(p.locator("#notice")).to_have_text("No changes.")
        expect(save).to_be_focused(timeout=1500)
        for index, code in enumerate(["074", "099"]):
            expect(controls.nth(index)).to_have_accessible_description(
                "Admission " + code
            )
        controls.first.focus()
        p.keyboard.press("ArrowDown")
        save.focus()
        p.keyboard.press("Enter")
        expect(p.locator("#notice")).to_have_text("Saved.")
        expect(p.locator("main")).to_be_focused()
        expect(controls.first).to_have_value("present")
        expect(controls.last).to_have_value("")
        p.evaluate(Path("node_modules/axe-core/axe.min.js").read_text())
        cases: list[tuple[Literal["light", "dark"], int]] = [
            ("light", 375),
            ("dark", 1440),
        ]
        for theme, width in cases:
            p.emulate_media(color_scheme=theme)
            p.set_viewport_size({"width": width, "height": 900})
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not p.evaluate("async()=> (await axe.run()).violations.map(v=>v.id)")
        for label in ("Classes", "Assessments", "Scores"):
            button = p.get_by_role("button", name=label, exact=True)
            button.focus()
            p.keyboard.press("Enter")
        marks = p.get_by_label("Demo student · points")
        expect(marks.first).to_have_accessible_description("Admission 074")
        expect(marks.last).to_have_accessible_description("Admission 099")
        marks.last.fill("0")
        save.focus()
        p.keyboard.press("Enter")
        expect(p.locator("#notice")).to_have_text("Saved.")
        expect(marks.last).to_have_value("0.00")
        expect(marks.first).to_have_value("")
        expect(p.locator("main")).to_be_focused()
        assert not p.evaluate("async()=> (await axe.run()).violations.map(v=>v.id)")
        browser.close()
    assert Attendance.objects.get().enrollment_id == school.member.id
    assert Score.objects.get().enrollment_id == second_member.pk


@pytest.mark.django_db(transaction=True)
def test_staff_screen_accessibility(live_server, school):
    from pathlib import Path

    violations = []
    errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(8000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on(
            "console",
            lambda message: (
                errors.append(message.text) if message.type == "error" else None
            ),
        )
        page.on(
            "response",
            lambda response: (
                errors.append(response.url) if response.status >= 400 else None
            ),
        )
        axe = Path("node_modules/axe-core/axe.min.js").read_text()

        def audit(title: str):
            expect(page.locator("h1")).to_have_text(title)
            if not page.evaluate("Boolean(window.axe)"):
                page.evaluate(axe)
            cases: list[tuple[Literal["light", "dark"], int]] = [
                ("light", 320),
                ("dark", 320),
                ("light", 680),
                ("dark", 680),
                ("light", 681),
                ("dark", 681),
                ("light", 375),
                ("dark", 375),
                ("light", 1440),
                ("dark", 1440),
            ]
            for theme, width in cases:
                page.emulate_media(color_scheme=theme)
                page.set_viewport_size({"width": width, "height": 900})
                checks = page.evaluate("""async()=> {
                    const problems=(await axe.run()).violations.map(v=>[v.id,v.nodes[0].target]);
                    if(document.documentElement.scrollWidth>innerWidth) problems.push(["overflow"]);
                    for(const item of document.querySelectorAll("button,summary,input:not([type=hidden]),select")){
                        const {width,height}=item.getBoundingClientRect();
                        if(width && height && (width<44 || height<44)) problems.push(["target",item.tagName,item.getAttribute("name"),width,height]);
                    }
                    return problems;
                }""")
                if checks:
                    violations.append((title, theme, width, checks))

        def click(label):
            page.get_by_role("button", name=label, exact=True).click()

        def login(role):
            page.get_by_label("Username").fill(role)
            page.get_by_label("Password", exact=True).fill(school.pw)
            click("Sign in")
            expect(page.locator("nav")).to_contain_text("Sign out")

        def logout():
            click("Sign out")
            expect(page.get_by_text("Staff sign in")).to_be_visible()

        page.goto(live_server.url)
        audit("Your school, in one place.")
        login("admin")
        page.get_by_text("Manage registrar", exact=True).click()
        audit("Staff accounts")
        click("Activity log")
        audit("Activity log")
        click("Password")
        audit("Change password")
        logout()
        login("registrar")
        audit("Students")
        click("Archive")
        audit("Archived students")
        click("Active students")
        click("Open record")
        page.get_by_text("End enrollment", exact=True).click()
        audit("Demo student")
        click("View report")
        audit("Student report")
        click("Classes")
        page.get_by_text("Manage class", exact=True).click()
        audit("Classes")
        click("Roster")
        audit("Blue · Roster")
        logout()
        login("teacher")
        audit("Classes")
        click("Closed classes")
        audit("Closed classes")
        click("Open classes")
        click("Attendance")
        audit("Blue · Attendance")
        click("Classes")
        click("Assessments")
        audit("Blue · Assessments")
        click("Scores")
        audit("Blue · Maths")
        browser.close()
    assert not errors
    assert not violations, str(violations)


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("factor", [2, 4])
def test_native_zoom(live_server, school, tmp_path, factor):
    import json
    import math

    profile = tmp_path / "Default"
    profile.mkdir()
    # Chromium stores zoom levels as powers of 1.2, keyed by storage partition.
    (profile / "Preferences").write_text(
        json.dumps({"partition": {"default_zoom_level": {"x": math.log(factor, 1.2)}}})
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch_persistent_context(
            tmp_path,
            executable_path=shutil.which("chromium"),
            no_viewport=True,
            args=["--window-size=1280,960"],
        )
        page = browser.pages[0]
        page.set_default_timeout(6000)
        page.goto(live_server.url)
        assert page.evaluate("devicePixelRatio") == pytest.approx(factor)

        def check(title):
            expect(page.locator("h1")).to_have_text(title)
            assert page.evaluate("innerWidth") == 1280 / factor
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

        check("Your school, in one place.")
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        check("Students")
        page.get_by_role("button", name="Open record", exact=True).click()
        check("Demo student")
        page.get_by_role("button", name="Sign out", exact=True).click()
        check("Your school, in one place.")
        browser.close()


@pytest.mark.django_db(transaction=True)
def test_registrar_record_descriptions(live_server, school):
    Student.objects.create(name=school.student.name, admission="099")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(live_server.url)
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        records = page.get_by_role("button", name="Open record", exact=True)
        expect(records).to_have_count(2)
        for admission in ("074", "099"):
            button = (
                page.locator(".row")
                .filter(has_text=admission)
                .get_by_role("button", name="Open record", exact=True)
            )
            expect(button).to_have_accessible_description(
                f"Demo student Admission {admission}"
            )
        button.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_text("Admission 099", exact=True)).to_be_visible()
        browser.close()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("role", ["teacher", "registrar"])
def test_row_actions(live_server, school, role):
    day = school.group.starts - timedelta(days=1)
    Group.objects.filter(pk=school.group.pk).update(starts=day)
    Enrollment.objects.create(
        student=school.student, group=school.group, starts=day, ends=day
    )
    Assessment.objects.create(
        group=school.group, title="Science", day=school.group.ends, maximum=20
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(live_server.url)
        page.get_by_label("Username").fill(role)
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        if role == "teacher":
            page.get_by_role("button", name="Assessments", exact=True).click()
            label = "Scores"
            descriptions = [
                f"Maths {school.day} · 10.00 points",
                f"Science {school.day} · 20.00 points",
            ]
            target = "Science"
            title = "Blue · Science"
        else:
            page.get_by_role("button", name="Open record", exact=True).click()
            label = "View report"
            descriptions = [
                f"Blue {school.group.starts} – {school.day}",
                f"Blue {day} – {day}",
            ]
            target = str(day)
            title = "Student report"
        expect(page.get_by_role("button", name=label, exact=True)).to_have_count(2)
        for description in descriptions:
            item = page.locator(".row").filter(
                has_text=description.split(" ", 1)[1]
                if role == "registrar"
                else description.split()[0]
            )
            expect(
                item.get_by_role("button", name=label)
            ).to_have_accessible_description(description)
        page.locator(".row").filter(has_text=target).get_by_role(
            "button", name=label
        ).press("Enter")
        expect(page.locator("h1")).to_have_text(title)
        if role == "registrar":
            expect(page.get_by_text(f"074 · {day} – {day}", exact=True)).to_be_visible()
        browser.close()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("role", ["teacher", "registrar"])
def test_class_controls(live_server, school, role):
    old = Group.objects.create(
        label="Blue",
        teacher=school.actors["teacher"],
        starts=school.group.starts - timedelta(days=30),
        ends=school.group.starts - timedelta(days=1),
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.goto(live_server.url)
        page.get_by_label("Username").fill(role)
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).press("Enter")
        if role == "registrar":
            expect(page.locator("h1")).to_have_text("Students")
            page.get_by_role("button", name="Classes", exact=True).press("Enter")
        expect(page.get_by_role("article")).to_have_count(2)
        for group in (school.group, old):
            card = page.get_by_role("article").filter(has_text=str(group.starts))
            description = f"Blue teacher · {group.starts} – {group.ends}"
            if role == "registrar":
                manage = card.locator("summary")
                expect(manage).to_have_accessible_description(description)
                manage.press("Enter")
                expect(card.get_by_role("combobox")).to_have_accessible_description(
                    description
                )
                actions = ["Roster", "Reassign"]
                if group == old:
                    actions.append("Close class")
            else:
                actions = ["Attendance", "Assessments"]
            for action in actions:
                expect(
                    card.get_by_role("button", name=action, exact=True)
                ).to_have_accessible_description(description)
        target = "Roster" if role == "registrar" else "Attendance"
        with page.expect_response(
            lambda response: f"/classes/{old.pk}/{target.lower()}" in response.url
        ) as response:
            card.get_by_role("button", name=target, exact=True).press("Enter")
        assert response.value.status == 200
        expect(page.locator("h1")).to_have_text(f"Blue · {target}")
        browser.close()


@pytest.mark.django_db(transaction=True)
def test_same_name_enrollment_terms(live_server, school):
    future = Group.objects.create(
        label="Blue",
        teacher=school.actors["teacher"],
        starts=school.group.ends + timedelta(days=1),
        ends=school.group.ends + timedelta(days=30),
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.goto(live_server.url)
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.get_by_role("button", name="Open record", exact=True).click()
        page.get_by_label("Class", exact=True).select_option(
            label=f"Blue · {future.starts} – {future.ends}"
        )
        page.get_by_label("Start", exact=True).fill(str(future.starts))
        page.get_by_label("End", exact=True).fill(str(future.ends))
        page.get_by_role("button", name="Enroll", exact=True).press("Enter")
        expect(page.get_by_text("End enrollment", exact=True)).to_have_count(2)
        for group in (school.group, future):
            dates = f"{group.starts} – {group.ends}"
            row = page.locator(".row").filter(has_text=dates)
            toggle = row.locator("summary")
            expect(toggle).to_have_accessible_description("Blue " + dates)
            toggle.press("Enter")
            field = row.get_by_label("Last day")
            save = row.get_by_role("button", name="Save end date")
            expect(field).to_have_accessible_description("Blue " + dates)
            expect(save).to_have_accessible_description("Blue " + dates)
        shortened = future.ends - timedelta(days=1)
        field.fill(str(shortened))
        save.press("Enter")
        expect(
            page.get_by_text(f"{future.starts} – {shortened}", exact=True)
        ).to_be_visible()
        browser.close()
    assert list(
        Enrollment.objects.filter(student=school.student)
        .order_by("starts")
        .values_list("group_id", "starts", "ends")
    ) == [
        (school.group.pk, school.group.starts, school.group.ends),
        (future.pk, future.starts, shortened),
    ]


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("record", ["none", "attendance", "score"])
def test_transfer_retry(live_server, school, record):
    cutoff = school.group.ends - timedelta(days=1)
    if record == "attendance":
        Attendance.objects.create(
            enrollment=school.member, day=cutoff, status="present"
        )
    elif record == "score":
        school.exam.day = cutoff
        school.exam.save()
        Score.objects.create(enrollment=school.member, assessment=school.exam, points=8)
    source = school.group
    target = Group.objects.create(
        label="Green",
        teacher=source.teacher,
        starts=source.starts,
        ends=source.ends + timedelta(days=10),
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.goto(live_server.url)
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.get_by_role("button", name="Open record", exact=True).click()
        destination = page.get_by_label("Class", exact=True)
        destination.select_option(label=f"Green · {target.starts} – {target.ends}")
        prior = page.get_by_label("Transfer from (optional)", exact=True)
        prior.select_option(value=str(school.member.pk))
        start = page.get_by_label("Start", exact=True)
        end = page.get_by_label("End", exact=True)
        start.fill(str(source.starts if record == "none" else cutoff))
        end.fill(str(target.ends))
        submit = page.get_by_role("button", name="Enroll", exact=True)
        with page.expect_response(lambda r: r.url.endswith("/enrollments")) as response:
            submit.press("Enter")
        alert = page.get_by_role("alert")
        if record == "none":
            assert response.value.status == 422
            expect(alert).to_contain_text("Transfer start must be after")
        else:
            assert response.value.status == 409
            expect(alert).to_contain_text(f"Start the transfer after {cutoff}.")
        expect(alert).to_be_focused()
        expect(prior.locator("option:checked")).to_have_text(
            f"Blue · {source.starts} – {source.ends}"
        )
        expect(destination).to_have_value(str(target.pk))
        expect(end).to_have_value(str(target.ends))
        snapshot = page.request.get(
            f"{live_server.url}{BASE}students/{school.student.pk}"
        )
        assert snapshot.status == 200
        periods = snapshot.json()["data"]
        assert len(periods) == 1
        assert periods[0]["ends"] == str(source.ends)
        start.fill(str(source.ends))
        submit.press("Enter")
        expect(page.get_by_text("End enrollment", exact=True)).to_have_count(2)
        browser.close()
    assert list(
        Enrollment.objects.filter(student=school.student)
        .order_by("starts")
        .values_list("group_id", "starts", "ends")
    ) == [
        (source.pk, source.starts, source.ends - timedelta(days=1)),
        (target.pk, source.ends, target.ends),
    ]
    if record == "attendance":
        assert (
            Attendance.objects.get(enrollment=school.member, day=cutoff).status
            == "present"
        )
    elif record == "score":
        assert (
            Score.objects.get(enrollment=school.member, assessment=school.exam).points
            == 8
        )


@pytest.mark.django_db
@pytest.mark.parametrize("same_class", [True, False])
def test_transfer_source_validation(school, same_class):
    source = school.group
    if same_class:
        target = source
        message = "Choose a different destination class."
    else:
        target = Group.objects.create(
            label="Green",
            teacher=source.teacher,
            starts=source.starts,
            ends=source.ends,
        )
        Enrollment.objects.filter(pk=school.member.pk).update(starts=source.ends)
        message = "A one-day enrollment cannot be split. Choose another enrollment."
    response = send(
        school.registrar,
        f"classes/{target.pk}/enrollments",
        {
            "student": str(school.student.pk),
            "starts": school.day,
            "ends": school.day,
            "prior": {
                "id": str(school.member.pk),
                "version": str(school.member.version),
            },
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"] == message
    assert Enrollment.objects.get(student=school.student).ends == source.ends


@pytest.mark.django_db
@pytest.mark.parametrize("last_score", [True, False])
def test_recorded_boundary(school, last_score):
    e = school.member
    earlier = e.ends - timedelta(days=1)
    if not last_score:
        school.exam.day = earlier
        school.exam.save()
    Attendance.objects.create(
        enrollment=e, day=earlier if last_score else e.ends, status="late"
    )
    Score.objects.create(enrollment=e, assessment=school.exam, points=7)
    response = send(
        school.registrar,
        f"enrollments/{e.pk}",
        {"ends": str(e.starts), "version": str(e.version)},
    )
    assert response.status_code == 409
    assert (
        f"Keep the end date on or after {e.ends}."
        in response.json()["error"]["message"]
    )
    original = (e.ends, e.version)
    e.refresh_from_db()
    assert (e.ends, e.version) == original
    target = Group.objects.create(
        label="Green", teacher=school.group.teacher, starts=e.starts, ends=e.ends
    )
    result = send(
        school.registrar,
        f"classes/{target.pk}/enrollments",
        {
            "student": str(e.student_id),
            "starts": str(e.ends),
            "ends": str(e.ends),
            "prior": {"id": str(e.pk), "version": str(e.version)},
        },
    )
    assert result.status_code == 409
    assert "Enroll separately after this period." in result.json()["error"]["message"]
    assert Enrollment.objects.get(student=e.student).ends == original[0]


@pytest.mark.django_db(transaction=True)
def test_print_from_later_results(live_server, school):
    import subprocess

    Assessment.objects.bulk_create(
        [
            Assessment(
                group=school.group,
                day=school.group.ends,
                title=f"Quiz {i:03d}",
                maximum=10,
            )
            for i in range(1, 106)
        ]
    )
    Score.objects.create(enrollment=school.member, assessment=school.exam, points=0)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page()
        page.goto(live_server.url)
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        for label in ("Sign in", "Open record", "View report", "Next results"):
            page.get_by_role("button", name=label, exact=True).click()
        expect(page.get_by_text("First results")).to_be_visible()
        # Stub native print so the later page.pdf() call is not blocked by a print job.
        page.evaluate(
            """window.print=()=>{window.dispatchEvent(new Event('beforeprint'))};
            window.addEventListener('beforeprint',()=>{window.printed=document.querySelectorAll('section:last-of-type .row').length})"""
        )
        warning = page.get_by_text("Partial results.", exact=False)
        expect(warning).to_be_visible()
        page.context.set_offline(True)
        page.get_by_role("button", name="Print report").click()
        expect(page.get_by_role("alert")).to_contain_text("Connection interrupted")
        assert page.evaluate("window.printed") is None
        expect(warning).to_be_visible()
        page.context.set_offline(False)
        page.get_by_role("button", name="Print report").click()
        expect(page.locator("section:last-of-type .row")).to_have_count(106)
        expect(warning).to_have_count(0)
        assert page.evaluate("window.printed") == 106
        expect(page.get_by_text("First results")).to_have_count(0)
        if shutil.which("pdftotext"):
            text = subprocess.run(
                ["pdftotext", "-", "-"],
                input=page.pdf(),
                capture_output=True,
                check=True,
            ).stdout.decode()
            assert "Maths" in text and "0.00 / 10.00" in text
            assert all(text.count(f"Quiz {i:03d}") == 1 for i in range(1, 106))
            assert text.count("Ungraded") == 105
        browser.close()


@pytest.mark.django_db
def test_print_limit_is_explicit(school):
    path = BASE + f"students/{school.student.pk}/report"
    params = {"enrollment": str(school.member.pk), "print": "1"}
    for invalid in ({"limit": "1"}, {"after": "1"}, {"print": "0"}):
        assert school.registrar.get(path, params | invalid).status_code == 422
    Assessment.objects.bulk_create(
        [
            Assessment(
                group=school.group,
                day=school.group.ends,
                title=f"Result {i}",
                maximum=10,
            )
            for i in range(999)
        ]
    )
    good = school.registrar.get(path, params)
    assert len(good.json()["data"]) == 1000
    Assessment.objects.create(
        group=school.group, day=school.group.ends, title="Extra", maximum=10
    )
    error = school.registrar.get(path, params)
    assert error.status_code == 422 and "1,000" in error.json()["error"]["message"]


def test_http_payload_and_role_body_guards(school):
    text_response = school.registrar.post(
        BASE + "students", "{}", content_type="text/plain"
    )
    assert text_response.status_code == 415
    oversized = school.registrar.post(
        BASE + "students",
        b'{"name":"' + (b"a" * 70000) + b'","admission":"BIG"}',
        content_type="application/json",
    )
    assert oversized.status_code == 413
    for invalid_json in (
        '{"name":"Bad","admission":NaN}',
        '{"name":"Bad","admission":Infinity}',
    ):
        bad = school.registrar.post(
            BASE + "students", invalid_json, content_type="application/json"
        )
        assert bad.status_code == 400
    admin_post = send(
        school.admin, "students", {"name": "Blocked", "admission": "BLK01"}
    )
    assert admin_post.status_code == 403
    teacher_post = send(
        school.teacher,
        "classes",
        {
            "label": "Blocked",
            "teacher": str(school.actors["teacher"].pk),
            "starts": school.day,
            "ends": school.day,
        },
    )
    assert teacher_post.status_code == 403
    registrar_post = send(
        school.registrar,
        f"classes/{school.group.pk}/attendance",
        {
            "day": school.day,
            "rows": [
                {
                    "enrollment": str(school.member.pk),
                    "version": "0",
                    "status": "present",
                }
            ],
        },
    )
    assert registrar_post.status_code == 403
    assert Student.objects.count() == 1
    assert Group.objects.count() == 1
    assert not Attendance.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_remote_revocation_and_temporary_expiry(live_server, school):
    temp_pw = secrets.token_urlsafe(18)
    assert (
        send(
            school.admin,
            "staff",
            {"username": "tempuser", "role": "teacher", "temporaryPassword": temp_pw},
        ).status_code
        == 201
    )
    temp_client = Client()
    assert (
        send(
            temp_client, "login", {"username": "tempuser", "password": temp_pw}
        ).status_code
        == 200
    )
    assert temp_client.get(BASE + "classes").status_code == 403
    Staff.objects.filter(username="tempuser").update(
        temporary_until=timezone.now() - timedelta(minutes=1)
    )
    assert temp_client.get(BASE + "me").status_code == 401

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        admin_ctx = browser.new_context(viewport={"width": 1280, "height": 800})
        admin_page = admin_ctx.new_page()
        admin_page.set_default_timeout(6000)
        admin_page.goto(live_server.url)
        admin_page.get_by_label("Username").fill("admin")
        admin_page.get_by_label("Password", exact=True).fill(school.pw)
        admin_page.get_by_role("button", name="Sign in", exact=True).click()
        expect(admin_page.locator("h1")).to_have_text("Staff accounts")

        teacher_ctx = browser.new_context(viewport={"width": 375, "height": 812})
        page = teacher_ctx.new_page()
        page.set_default_timeout(6000)
        page.goto(live_server.url)
        page.get_by_label("Username").fill("teacher")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.get_by_role("button", name="Attendance", exact=True).click()
        page.get_by_label("Demo student · status").select_option("present")

        admin_page.get_by_text("Manage teacher", exact=True).click()
        details = admin_page.locator("details").filter(has_text="Manage teacher")
        details.get_by_label("Temporary password").fill(secrets.token_urlsafe(18))
        details.get_by_role("button", name="Reset and activate", exact=True).click()
        expect(admin_page.locator("#notice")).to_have_text("Saved.")

        page.get_by_role("button", name="Save changes", exact=True).click()
        expect(page.get_by_text("Staff sign in")).to_be_visible()
        expect(page.locator("#error")).to_contain_text("Sign in again.")
        browser.close()
    assert not Attendance.objects.exists()


@pytest.mark.django_db
def test_timezone_dst_and_leap_day_boundaries(school, monkeypatch):
    from datetime import UTC, datetime

    from django.test import override_settings

    leap_student = Student.objects.create(name="Leap Pupil", admission="LP29")
    with override_settings(TIME_ZONE="America/New_York"):
        timezone.activate("America/New_York")
        try:
            monkeypatch.setattr(
                timezone,
                "now",
                lambda: datetime(2024, 3, 1, 3, 0, tzinfo=UTC),
            )
            home = school.registrar.get("/")
            assert home.status_code == 200
            assert b'data-today="2024-02-29"' in home.content
            leap_group = send(
                school.registrar,
                "classes",
                {
                    "label": "Leap",
                    "teacher": str(school.actors["teacher"].pk),
                    "starts": "2024-02-29",
                    "ends": "2024-03-01",
                },
            )
            assert leap_group.status_code == 201
            gid = leap_group.json()["id"]
            leap_enr = send(
                school.registrar,
                f"classes/{gid}/enrollments",
                {
                    "student": str(leap_student.pk),
                    "starts": "2024-02-29",
                    "ends": "2024-03-01",
                },
            )
            assert leap_enr.status_code == 201
            eid = leap_enr.json()["id"]
            assert (
                send(
                    school.teacher,
                    f"classes/{gid}/attendance",
                    {
                        "day": "2024-02-29",
                        "rows": [
                            {"enrollment": eid, "version": "0", "status": "present"}
                        ],
                    },
                ).status_code
                == 200
            )
            assert (
                send(
                    school.teacher,
                    f"classes/{gid}/attendance",
                    {
                        "day": "2024-03-01",
                        "rows": [
                            {"enrollment": eid, "version": "0", "status": "present"}
                        ],
                    },
                ).status_code
                == 422
            )
            monkeypatch.setattr(
                timezone,
                "now",
                lambda: datetime(2026, 3, 8, 4, 30, tzinfo=UTC),
            )
            assert timezone.localdate().isoformat() == "2026-03-07"
            monkeypatch.setattr(
                timezone,
                "now",
                lambda: datetime(2026, 3, 8, 7, 30, tzinfo=UTC),
            )
            assert timezone.localdate().isoformat() == "2026-03-08"
        finally:
            timezone.deactivate()


@pytest.mark.django_db(transaction=True)
def test_onboarding_error_and_print_accessibility(live_server, school):
    from pathlib import Path

    temp_pw = secrets.token_urlsafe(18)
    assert (
        send(
            school.admin,
            "staff",
            {"username": "onboard", "role": "registrar", "temporaryPassword": temp_pw},
        ).status_code
        == 201
    )
    axe = Path("node_modules/axe-core/axe.min.js").read_text()
    violations: list[tuple[str, str, int, object]] = []

    def check_page(page, label: str) -> None:
        if not page.evaluate("Boolean(window.axe)"):
            page.evaluate(axe)
        cases: list[tuple[Literal["light", "dark"], int]] = [
            ("light", 320),
            ("dark", 320),
            ("light", 375),
            ("dark", 375),
            ("light", 1440),
            ("dark", 1440),
        ]
        for theme, width in cases:
            page.emulate_media(color_scheme=theme)
            page.set_viewport_size({"width": width, "height": 900})
            issues = page.evaluate("""async()=> {
                const problems=(await axe.run()).violations.map(v=>[v.id,v.nodes[0].target]);
                if(document.documentElement.scrollWidth>innerWidth) problems.push(["overflow"]);
                for(const item of document.querySelectorAll("button,summary,input:not([type=hidden]),select")){
                    const {width,height}=item.getBoundingClientRect();
                    if(width && height && (width<44 || height<44)) problems.push(["target",item.tagName,item.getAttribute("name"),width,height]);
                }
                return problems;
            }""")
            if issues:
                violations.append((label, theme, width, issues))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 375, "height": 812})
        page.set_default_timeout(6000)
        page.goto(live_server.url)
        page.get_by_label("Username").fill("onboard")
        page.get_by_label("Password", exact=True).fill(temp_pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        expect(page.locator("h1")).to_have_text("Change password")
        expect(page.locator("nav button")).to_have_count(1)
        check_page(page, "forced-password-change")
        page.get_by_role("button", name="Sign out", exact=True).click()
        page.get_by_label("Username").fill("registrar")
        page.get_by_label("Password", exact=True).fill(school.pw)
        page.get_by_role("button", name="Sign in", exact=True).click()
        page.get_by_label("Full name").fill("Bad Entry")
        page.get_by_label("Admission number", exact=True).first.fill("BAD CODE")
        page.get_by_role("button", name="Register student", exact=True).click()
        expect(page.locator("#error")).to_contain_text("Use letters")
        check_page(page, "validation-alert")
        page.get_by_role("button", name="Open record", exact=True).click()
        discard_dialog = page.get_by_role("dialog", name="Leave this page?")
        expect(discard_dialog).to_be_visible()
        discard_dialog.get_by_role("button", name="Discard edits").click()
        page.get_by_role("button", name="View report", exact=True).click()
        page.emulate_media(media="print")
        for width in (375, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            expect(page.locator("header")).to_be_hidden()
        page.emulate_media(media="screen")
        browser.close()
    assert not violations, str(violations)


@pytest.mark.django_db(transaction=True)
def test_school_connection_panel(live_server):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.set_default_timeout(10000)
        page.goto(live_server.url)
        user = page.get_by_label("Username")
        user.fill("synthetic")
        panel = page.locator("#connection")
        result = panel.locator("#connection-result")
        summary = panel.locator("summary")
        check = panel.get_by_role("button", name="Check now")
        seen = []

        def inspect(route):
            seen.append(route.request.all_headers())
            route.continue_()

        page.route("**/healthz", inspect)
        summary.focus()
        summary.press("Enter")
        expect(result).to_contain_text("server and database ready")
        assert len(seen) == 1 and "cookie" not in seen[0]
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.route("**/readyz", lambda route: route.fulfill(status=503))
        check.click()
        expect(result).to_contain_text("Database check failed")
        page.route("**/healthz", lambda route: route.abort())
        check.click()
        expect(result).to_contain_text("Cannot reach")
        page.unroute("**/healthz")
        page.unroute("**/readyz")
        page.clock.install()
        page.route("**/healthz", inspect)
        panel.locator("select").select_option("60")
        page.clock.fast_forward(61000)
        expect(result).to_contain_text("server and database ready")
        summary.click()
        expect(panel).not_to_have_attribute("open", "")
        count = len(seen)
        page.clock.fast_forward(120000)
        assert len(seen) == count
        expect(user).to_have_value("synthetic")
        browser.close()
