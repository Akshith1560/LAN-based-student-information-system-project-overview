"""Run explicitly with pytest -s -q benchmark.py against a temporary test DB."""

import json
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from statistics import quantiles
from urllib.request import Request, urlopen

import pytest
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.test import Client

from sis.models import Staff, Student


@pytest.mark.django_db(transaction=True)
def test_lan_read_target(live_server):
    password = secrets.token_urlsafe(20)
    encoded = make_password(password)
    Student.objects.bulk_create(
        [Student(admission=str(i), name=f"Sample {i:04d}") for i in range(1000)]
    )
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE sis_student")
    print(
        Student.objects.filter(archived=False, name__istartswith="Sample 000")
        .order_by("id")[:50]
        .explain(analyze=True, buffers=True)
    )
    cookies = []
    for i in range(20):
        staff = Staff.objects.create(
            username=f"staff{i}", password=encoded, role="registrar"
        )
        c = Client()
        response = c.post(
            "/api/v1/login",
            {"username": staff.username, "password": password},
            content_type="application/json",
        )
        assert response.status_code == 200
        cookies.append(c.cookies["sis"].value)

    def read(i):
        request = Request(
            live_server.url + "/api/v1/students",
            headers={"Cookie": "sis=" + cookies[i % 20]},
        )
        start = time.perf_counter()
        with urlopen(request, timeout=5) as result:
            data = json.load(result)
            assert result.status == 200 and len(data["data"]) == 50
        return (time.perf_counter() - start) * 1000

    with ThreadPoolExecutor(max_workers=20) as pool:
        futures = []
        start = time.perf_counter()
        for i in range(100):
            # Pace requests at ten per second independently of response latency.
            time.sleep(max(0, start + i / 10 - time.perf_counter()))
            futures.append(pool.submit(read, i))
        times = [f.result() for f in futures]
    p95 = quantiles(times, n=100, method="inclusive")[94]
    print(f"20 sessions, 100 loopback reads, 10 scheduled/s, p95={p95:.2f} ms")
    assert p95 <= 300


@pytest.mark.django_db(transaction=True)
def test_class_save_target(live_server):
    """20 teachers submit 50-row registers on five distinct teaching days."""
    from datetime import timedelta

    from django.utils import timezone

    from sis.models import Attendance, Audit, Enrollment, Group

    today = timezone.localdate()
    first = today - timedelta(days=199)
    password = secrets.token_urlsafe(20)
    encoded = make_password(password)
    students = Student.objects.bulk_create(
        [Student(admission=str(i), name=f"Learner {i:04d}") for i in range(1000)]
    )
    requests = []
    login_times = []
    for i in range(20):
        teacher = Staff.objects.create(
            username=f"teacher{i}", password=encoded, role="teacher"
        )
        group = Group.objects.create(
            label=f"Group {i}", teacher=teacher, starts=first, ends=today
        )
        members = Enrollment.objects.bulk_create(
            [
                Enrollment(student=s, group=group, starts=first, ends=today)
                for s in students[i * 50 : (i + 1) * 50]
            ]
        )
        client = Client()
        before = time.perf_counter()
        response = client.post(
            "/api/v1/login",
            {"username": teacher.username, "password": password},
            content_type="application/json",
        )
        login_times.append((time.perf_counter() - before) * 1000)
        assert response.status_code == 200
        rows = [
            {"enrollment": str(e.pk), "status": "present", "version": "0"}
            for e in members
        ]
        headers = {
            "Content-Type": "application/json",
            "Cookie": client.cookies.output(header="", sep=";", attrs=[]).strip(),
            "X-CSRFToken": client.cookies["csrftoken"].value,
        }
        requests.append(
            (f"{live_server.url}/api/v1/classes/{group.pk}/attendance", rows, headers)
        )

    # 195 days already on file plus the five days saved by the real API.
    with connection.cursor() as cursor:
        cursor.execute("""INSERT INTO sis_attendance (enrollment_id,day,status,version)
            SELECT id,starts + n,'present',1 FROM sis_enrollment
            CROSS JOIN generate_series(0,194) AS dates(n)""")
        cursor.execute("ANALYZE sis_attendance")
    assert Attendance.objects.count() == 195000

    def save(i):
        url, rows, headers = requests[i % 20]
        day = today - timedelta(days=4 - i // 20)
        body = json.dumps({"day": str(day), "rows": rows}).encode()
        req = Request(url, data=body, headers=headers)
        before = time.perf_counter()
        with urlopen(req, timeout=8) as response:
            assert response.status == 200
            saved = json.load(response)
            assert isinstance(saved, list) and len(saved) == 50
            assert all(entry["status"] == "present" for entry in saved)
        return (time.perf_counter() - before) * 1000

    with ThreadPoolExecutor(max_workers=20) as pool:
        tasks = []
        start = time.perf_counter()
        for i in range(100):
            time.sleep(max(0, start + i / 10 - time.perf_counter()))
            tasks.append(pool.submit(save, i))
        times = [task.result() for task in tasks]
    assert Attendance.objects.count() == 200000
    assert Audit.objects.filter(action="attendance").count() == 5000
    p95 = quantiles(times, n=100, method="inclusive")[94]
    login = quantiles(login_times, n=100, method="inclusive")[94]
    print(f"20 Django test client logins, p95={login:.2f} ms")
    print(
        f"20 teachers, 100 loopback saves of 50 rows, 10 scheduled/s, p95={p95:.2f} ms"
    )
    print("200000 attendance rows and 5000 attendance audit events verified")
    assert p95 <= 1000


@pytest.mark.django_db(transaction=True)
def test_browser_timing(live_server):
    """Lab samples for the Students document and directory search."""
    import shutil

    from playwright.sync_api import expect, sync_playwright

    password = secrets.token_urlsafe(20)
    Staff.objects.create(
        username="registrar", password=make_password(password), role="registrar"
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
        for width in (375, 1440):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.add_init_script("""
            window.sample = {lcp:0, shifts:0, longestEvent:0};
            new PerformanceObserver(list => {
                for(const entry of list.getEntries()) sample.lcp = entry.startTime;
            }).observe({type:'largest-contentful-paint',buffered:true});
            new PerformanceObserver(list => {
                for(const entry of list.getEntries()) if(!entry.hadRecentInput) sample.shifts += entry.value;
            }).observe({type:'layout-shift',buffered:true});
            new PerformanceObserver(list => {
                for(const entry of list.getEntries()) if(entry.interactionId)
                    sample.longestEvent=Math.max(sample.longestEvent,entry.duration);
            }).observe({type:'event',buffered:true,durationThreshold:16});
            document.addEventListener('submit', () => {
                const start=performance.now();
                const observer = new MutationObserver(() => {
                    if(document.querySelector('#notice').textContent === 'Working…'){
                        observer.disconnect();
                        requestAnimationFrame(()=>{sample.feedback=performance.now()-start;});
                    }
                });
                observer.observe(document.querySelector('#notice'),{childList:true});
            },true);
            """)
            page.goto(live_server.url)
            page.get_by_label("Username").fill("registrar")
            page.get_by_label("Password", exact=True).fill(password)
            page.get_by_role("button", name="Sign in", exact=True).click()
            expect(page.locator("h1")).to_have_text("Students")
            deadline = time.monotonic() + 5
            while (
                not page.evaluate("window.sample.lcp") and time.monotonic() < deadline
            ):
                page.wait_for_timeout(50)
            page.get_by_label("Name starts with").fill("Sample")
            page.get_by_role("button", name="Search", exact=True).click()
            page.wait_for_timeout(500)
            metrics = page.evaluate("window.sample")
            print(f"Chromium {width}px lab sample (ms except shifts): {metrics}")
            assert 0 < metrics["lcp"] <= 2500 and metrics["shifts"] <= 0.1
            assert metrics["feedback"] <= 100 and metrics["longestEvent"] <= 200
            page.close()
        browser.close()
        

@pytest.mark.django_db(transaction=True)
def test_mixed_read_write_target(live_server):
    """20 sessions run concurrent reads and 50-row class saves at 10 req/s."""
    from datetime import timedelta

    from django.utils import timezone

    from sis.models import Attendance, Enrollment, Group

    today = timezone.localdate()
    first = today - timedelta(days=9)
    password = secrets.token_urlsafe(20)
    encoded = make_password(password)
    students = Student.objects.bulk_create(
        [Student(admission=f"M{i}", name=f"Mixed {i:04d}") for i in range(1000)]
    )
    registrars = []
    for i in range(10):
        staff = Staff.objects.create(
            username=f"mreg{i}", password=encoded, role="registrar"
        )
        c = Client()
        assert (
            c.post(
                "/api/v1/login",
                {"username": staff.username, "password": password},
                content_type="application/json",
            ).status_code
            == 200
        )
        registrars.append(c.cookies["sis"].value)

    writes = []
    for i in range(10):
        teacher = Staff.objects.create(
            username=f"mteach{i}", password=encoded, role="teacher"
        )
        group = Group.objects.create(
            label=f"Mixed {i}", teacher=teacher, starts=first, ends=today
        )
        members = Enrollment.objects.bulk_create(
            [
                Enrollment(student=s, group=group, starts=first, ends=today)
                for s in students[i * 50 : (i + 1) * 50]
            ]
        )
        c = Client()
        assert (
            c.post(
                "/api/v1/login",
                {"username": teacher.username, "password": password},
                content_type="application/json",
            ).status_code
            == 200
        )
        rows = [
            {"enrollment": str(e.pk), "status": "present", "version": "0"}
            for e in members
        ]
        headers = {
            "Content-Type": "application/json",
            "Cookie": c.cookies.output(header="", sep=";", attrs=[]).strip(),
            "X-CSRFToken": c.cookies["csrftoken"].value,
        }
        url = f"{live_server.url}/api/v1/classes/{group.pk}/attendance"
        writes.append((url, rows, headers))

    def run_op(i):
        if i % 2 == 0:
            idx = (i // 2) % 10
            req = Request(
                live_server.url + "/api/v1/students",
                headers={"Cookie": "sis=" + registrars[idx]},
            )
            before = time.perf_counter()
            with urlopen(req, timeout=5) as response:
                data = json.load(response)
                assert response.status == 200 and len(data["data"]) == 50
            return ("read", (time.perf_counter() - before) * 1000)
        idx = i // 2
        url, rows, headers = writes[idx % 10]
        day = today - timedelta(days=4 - idx // 10)
        body = json.dumps({"day": str(day), "rows": rows}).encode()
        req = Request(url, data=body, headers=headers)
        before = time.perf_counter()
        with urlopen(req, timeout=8) as response:
            saved = json.load(response)
            assert response.status == 200 and len(saved) == 50
        return ("write", (time.perf_counter() - before) * 1000)

    with ThreadPoolExecutor(max_workers=20) as pool:
        tasks = []
        start = time.perf_counter()
        for i in range(100):
            time.sleep(max(0, start + i / 10 - time.perf_counter()))
            tasks.append(pool.submit(run_op, i))
        results = [task.result() for task in tasks]

    read_times = [ms for kind, ms in results if kind == "read"]
    write_times = [ms for kind, ms in results if kind == "write"]
    read_p95 = quantiles(read_times, n=100, method="inclusive")[94]
    write_p95 = quantiles(write_times, n=100, method="inclusive")[94]
    print(
        f"Mixed load (50 reads, 50 50-row saves at 10/s): "
        f"read_p95={read_p95:.2f} ms, write_p95={write_p95:.2f} ms"
    )
    assert Attendance.objects.count() == 2500
    assert read_p95 <= 300 and write_p95 <= 1000
