import hashlib
import json
import time
import uuid

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, RequestDataTooBig
from django.db import (
    DatabaseError,
    IntegrityError,
    OperationalError,
    connection,
    transaction,
)
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.urls import path, re_path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie

from .core import Problem, number, require
from .identity import authenticate, digest, identity, login, username
from .models import Bucket, Session


def error(r, status, message):
    return JsonResponse(
        {
            "success": False,
            "error": {
                "code": {
                    400: "INVALID",
                    401: "AUTH",
                    403: "DENIED",
                    404: "MISSING",
                    409: "CONFLICT",
                    413: "SIZE",
                    415: "FORMAT",
                    422: "VALIDATION",
                    429: "LIMIT",
                    503: "UNAVAILABLE",
                }.get(status, "SERVER"),
                "message": message,
                "requestId": str(getattr(r, "rid", uuid.uuid4())),
            },
        },
        status=status,
    )


def csrf_error(request, reason=""):
    return error(request, 403, "Reload this page and try again.")


def throttle(key, limit):
    minute = int(time.time() / 60)
    key = hashlib.sha256(f"{minute}:{key}".encode()).hexdigest()
    with transaction.atomic():
        b, _ = Bucket.objects.select_for_update().get_or_create(
            key=key, defaults={"minute": minute}
        )
        require(b.hits < limit, "Too many requests. Wait one minute.", 429)
        b.hits += 1
        b.save()


@never_cache
@ensure_csrf_cookie
def home(r):
    response = render(
        r,
        "index.html",
        {
            "session": "yes" if r.COOKIES.get("sis") else "no",
            "today": timezone.localdate().isoformat(),
        },
    )
    response["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate field.", 400)
        result[key] = value
    return result


def invalid_number(value):
    raise Problem("Expected a finite number.", 400)


@never_cache
def api(r, route):
    r.actor = None

    write = r.method == "POST"
    try:
        require(r.method in ("GET", "POST"))
        if write:
            require(r.content_type == "application/json", "Send JSON.", 415)
            require(not r.GET, "Unexpected query string.", 400)
            d = json.loads(
                r.body, object_pairs_hook=unique_object, parse_constant=invalid_number
            )
            require(isinstance(d, dict))
        else:
            require(
                all(len(values) == 1 for _, values in r.GET.lists()),
                "Duplicate filter.",
                400,
            )
            require(route != "students/search", "Unknown route.", 404)
            d = r.GET.dict()
        parts = route.split("/")
        root = parts[0]
        pk = number(parts[1]) if len(parts) > 1 and route != "students/search" else None
        ip = (
            r.META["REMOTE_ADDR"]
            if not settings.SECURE
            else r.headers.get("X-Real-Ip", r.META["REMOTE_ADDR"])
        )
        if route == "login":
            Bucket.objects.filter(minute__lt=int(time.time() / 60) - 2).delete()
            Session.objects.filter(expires__lte=timezone.now()).delete()
            require(write)
            throttle("login" + ip, 20)
            throttle("account" + username(d), 5)
        elif route != "logout":
            throttle("ip" + ip, 600)
            tier = (
                5
                if root == "password" or route.endswith("/report")
                else 30
                if write
                else 120
            )

            uid = (
                Session.objects.filter(digest=digest(r.COOKIES.get("sis", "")))
                .values_list("staff_id", flat=True)
                .first()
            )
            if uid:
                throttle(f"{uid}:{tier}", tier)
        with transaction.atomic():
            if write and root == "staff":
                with connection.cursor() as c:
                    c.execute("SELECT pg_advisory_xact_lock(17475)")
            if route == "login":
                data = login(r, d)
                if data is None:
                    return error(
                        r, 401, "Check your credentials or contact an administrator."
                    )
            else:
                authenticate(r)

                if root in ("staff", "audit", "me", "logout", "password"):
                    require(len(parts) <= 2, "Unknown route.", 404)
                    data = identity(r, root, pk, d, write)
                else:
                    from .school import school

                    data = school(r, root, pk, parts[2:], d, write)
        created = write and (
            route in ["staff", "classes", "students"]
            or route.endswith(("/enrollments", "/assessments"))
        )
        response = (
            HttpResponse(status=204)
            if data is None
            else JsonResponse(data, safe=False, status=201 if created else 200)
        )
        if hasattr(r, "token"):
            if r.token:
                response.set_cookie(
                    "sis",
                    r.token,
                    secure=settings.SECURE,
                    httponly=True,
                    samesite="Strict",
                )
            else:
                response.delete_cookie("sis")
        response["X-Request-ID"] = str(r.rid)
        return response
    except RequestDataTooBig:
        return error(r, 413, "Request too large.")
    except (ValueError, RecursionError):
        return error(r, 400, "Invalid input.")
    except Problem as e:
        response = error(r, e.status, e.message)
        if e.status == 429:
            response["Retry-After"] = "60"
        return response
    except ObjectDoesNotExist:
        return error(r, 404, "Record unavailable.")
    except IntegrityError:
        return error(r, 409, "Duplicate record or overlapping enrollment.")
    except OperationalError:
        return error(r, 503, "Database busy or unavailable. Reload before retrying.")


def probe(r):
    if r.path == "/readyz":
        try:
            with connection.cursor() as c:
                c.execute("""SELECT 1 FROM sis_staff, sis_session, sis_bucket,
                    sis_student, sis_group, sis_enrollment, sis_assessment,
                    sis_attendance, sis_score, sis_audit LIMIT 0""")
        except DatabaseError:
            return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("", home, name="home"),
    path("login", home, name="login"),
    path("health", probe, name="campus_health"),
    path("healthz", probe, name="health"),
    path("readyz", probe, name="readiness"),
    re_path(r"^api/v1/(?P<route>[a-z0-9/-]+)$", api, name="api"),
]
