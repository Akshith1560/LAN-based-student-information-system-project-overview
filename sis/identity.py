import hashlib
import re
import secrets
from datetime import timedelta
from functools import lru_cache

from django.contrib.auth.hashers import check_password, make_password
from django.middleware.csrf import rotate_token
from django.utils import timezone

from .core import Problem, dto, event, fields, page, require, string, version
from .models import Audit, Group, Session, Staff


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return make_password(secrets.token_urlsafe(24))


def username(d):
    name = string(d, "username", 64).lower()
    require(
        re.fullmatch("[a-z0-9._-]+", name),
        "Use letters, numbers, periods, hyphens or underscores.",
    )
    return name


def secret(d, key):
    value = d.get(key)
    require(
        isinstance(value, str)
        and 12 <= len(value.strip()) <= 128
        and len(value) <= 128
        and value.isprintable(),
        "Use 12–128 printable characters.",
    )
    return value


def digest(s):
    return hashlib.sha256(s.encode()).digest()


def authenticate(r):
    now = timezone.now()
    s = Session.objects.filter(
        digest=digest(r.COOKIES.get("sis", "")),
        expires__gt=now,
        seen__gt=now - timedelta(minutes=15),
    ).first()
    if s is None:
        raise Problem("Sign in again.", 401)
    staff = Staff.objects.select_for_update() if r.method == "POST" else Staff.objects
    r.actor = staff.filter(pk=s.staff_id, active=True).first()
    require(
        r.actor and Session.objects.filter(pk=s.pk).update(seen=now),
        "Sign in again.",
        401,
    )
    r.session_record = s
    if r.actor.temporary_until:
        require(r.actor.temporary_until > now, "Temporary password expired.", 401)
        require(
            r.path in ["/api/v1/password", "/api/v1/logout", "/api/v1/me"],
            "Change your password first.",
            403,
        )


def profile(o):
    return {
        **dto(o, "id username role active version"),
        "must_change": bool(o.temporary_until),
    }


def login(r, d):
    fields(d, "username password")
    name = username(d)
    pw = d.get("password")
    require(isinstance(pw, str) and len(pw) <= 128 and pw.isprintable())
    o = Staff.objects.select_for_update().filter(username=name).first()
    valid = check_password(pw, o.password if o else _dummy_password_hash())
    now = timezone.now()
    if not (
        o is not None
        and valid
        and o.active
        and (not o.temporary_until or o.temporary_until > now)
    ):
        event(r, "login_failed")
        return None
    r.actor = o
    Session.objects.filter(digest=digest(r.COOKIES.get("sis", ""))).delete()
    r.token = secrets.token_urlsafe(32)
    Session.objects.create(
        staff=o, digest=digest(r.token), seen=now, expires=now + timedelta(hours=8)
    )
    rotate_token(r)
    event(r, "login")
    return profile(o)


def identity(r, path, pk, d, write):
    a = r.actor
    if path == "me" and not pk and not write:
        fields(d, "")
        return profile(a)
    if path in ("password", "logout") and not pk and write:
        if path == "password":
            fields(d, "current new")
            pw = secret(d, "new")
            require(
                check_password(secret(d, "current"), a.password) and pw != d["current"],
                "Check the current password and choose a different new one.",
            )
            a.password = make_password(pw)
            a.temporary_until = None
            a.version += 1
            a.save()
            Session.objects.filter(staff=a).delete()
        else:
            fields(d, "")
            r.session_record.delete()
        r.token = ""
        event(r, path)
        return None
    require(a.role == "admin", "Administrator access required.", 403)
    if path == "audit" and not pk and not write:
        fields(d, "action after limit")
        q = Audit.objects.all()
        if d.get("action"):
            q = q.filter(action=d["action"])
        return page(
            q,
            d,
            lambda x: dto(
                x, "id actor_id action entity target reason occurred request_id"
            ),
            descending=True,
        )
    require(path == "staff" and (write or pk is None), "Unknown action.", 404)
    if not write:
        fields(d, "after limit")
        return page(Staff.objects.all(), d, profile)
    if pk:
        o = Staff.objects.select_for_update().get(pk=pk)
        version(o, d)
        require(len(d) == 2 and a.pk != pk, "Choose another account and one action.")
        if "role" in d:
            o.role = d["role"]
        elif d.get("suspend") is True:
            o.active = False
        else:
            fields(d, "version temporaryPassword")
        require(
            o.active
            and o.role == "teacher"
            or not Group.objects.filter(teacher=o, closed=False).exists(),
            "Reassign open classes first.",
            409,
        )
    else:
        fields(d, "username role temporaryPassword")
        o = Staff(username=username(d), role=d.get("role"))
    require(o.role in ("admin", "teacher", "registrar"))
    if not pk or "temporaryPassword" in d:
        o.password = make_password(secret(d, "temporaryPassword"))
        o.temporary_until = timezone.now() + timedelta(hours=24)
        o.active = True
    o.save()
    Session.objects.filter(staff=o).delete()
    event(
        r,
        "staff_create" if not pk else "staff_" + next(k for k in d if k != "version"),
        o,
    )
    return profile(o)
