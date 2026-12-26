"""Exercise the staff API across an isolated backup boundary in ops/drill.sh."""

import json
import os
import secrets

from django.contrib.auth.hashers import make_password
from django.db import connection
from django.test import Client
from django.utils import timezone

from sis.models import Staff

BASE = "/api/v1/"


def post(client, path, body, expected=200):
    response = client.post(
        BASE + path,
        body,
        content_type="application/json",
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )
    if response.status_code != expected:
        raise RuntimeError(f"{path} expected {expected}, got {response.status_code}")
    return response.json() if response.content else None


def login(name, password):
    client = Client(HTTP_HOST="localhost", enforce_csrf_checks=True)
    client.get("/")
    post(client, "login", {"username": name, "password": password})
    return client


def provision(admin, role, password):
    temporary = secrets.token_urlsafe(24)
    name = "drill_" + role
    profile = post(
        admin,
        "staff",
        {
            "username": name,
            "role": role,
            "temporaryPassword": temporary,
        },
        201,
    )
    client = login(name, temporary)
    post(client, "password", {"current": temporary, "new": password}, 204)
    return profile["id"]


def journey():
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_database(), current_user")
        database, user = cursor.fetchone()
    if (database, user) not in {
        ("sis_demo", "postgres"),
        ("sis_restore_drill", "sis_runtime"),
    } or os.environ.get("SIS_LOCAL") != "1":
        raise RuntimeError("Requires isolated milestone drill")
    creating = database == "sis_demo"
    password = os.environ["DRILL_PASSWORD"]
    if creating:
        Staff.objects.create(
            username="drill_admin", role="admin", password=make_password(password)
        )
    admin = login("drill_admin", password)
    if creating:
        provision(admin, "registrar", password)
        teacher_id = provision(admin, "teacher", password)
    registrar = login("drill_registrar", password)
    teacher = login("drill_teacher", password)
    if creating:
        day = str(timezone.localdate())
        dates = {"starts": day, "ends": day}
        student = post(
            registrar,
            "students",
            {"admission": "DRILL02", "name": "Synthetic Learner"},
            201,
        )
        group = post(
            registrar,
            "classes",
            {**dates, "teacher": teacher_id, "label": "Drill"},
            201,
        )
        path = "classes/" + group["id"]
        member = post(
            registrar, path + "/enrollments", {**dates, "student": student["id"]}, 201
        )
        row = {"enrollment": member["id"], "version": "0"}
        post(
            teacher,
            path + "/attendance",
            {"day": day, "rows": [{**row, "status": "late"}]},
        )
        exam = post(
            teacher,
            path + "/assessments",
            {"title": "Checkpoint", "day": day, "maximum": "10"},
            201,
        )
        post(
            teacher,
            "assessments/" + exam["id"] + "/scores",
            {"rows": [{**row, "points": "0"}]},
        )
    (student,) = post(registrar, "students/search", {"admission": "DRILL02"})["data"]
    profile = BASE + "students/" + student["id"]
    (period,) = registrar.get(profile).json()["data"]
    report = registrar.get(
        profile + "/report", {"enrollment": period["id"], "print": "1"}
    ).json()
    (result,) = report["data"]
    if (
        report["counts"] != {"late": 1}
        or result["points"] != "0.00"
        or result["title"] != "Checkpoint"
    ):
        raise RuntimeError("Unexpected milestone report")
    actions = {
        "staff_create",
        "password",
        "register",
        "class_create",
        "enroll",
        "attendance",
        "assessment",
        "score",
        "report",
    }
    events = admin.get(BASE + "audit").json()["data"]
    if actions.difference(event["action"] for event in events):
        raise RuntimeError("Incomplete milestone audit history")
    # Retain immutable write IDs and actors for exact pre/post restore comparison.
    writes = [event for event in events if event["action"] in actions - {"report"}]
    print(json.dumps({"report": report, "writes": writes}, sort_keys=True))
