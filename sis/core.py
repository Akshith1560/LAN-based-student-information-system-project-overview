import re
import unicodedata
from datetime import date
from decimal import Decimal

from django.core import signing
from django.db.models import Model

from .models import Audit


class Problem(Exception):
    def __init__(self, message, status=422):
        self.message, self.status = message, status


def require(ok, message="Check the fields and try again.", status=422):
    if not ok:
        raise Problem(message, status)


def fields(d, keys):
    require(
        isinstance(d, dict) and not d.keys() - set(keys.split()), "Unexpected fields."
    )


def string(d, key, n):
    s = d.get(key)
    require(isinstance(s, str), f"Enter {key}.")
    s = unicodedata.normalize("NFC", s.strip())
    require(
        0 < len(s) <= n and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", s),
        f"Check {key} (up to {n} characters).",
    )
    return s


def number(v):
    require(
        isinstance(v, str) and re.fullmatch("[1-9][0-9]{0,17}", v),
        "Select a valid record.",
    )
    return int(v)


def day(d, k="day"):
    try:
        raw = string(d, k, 10)
        require(re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw), "Use YYYY-MM-DD.")
        return date.fromisoformat(raw)
    except ValueError:
        raise Problem("Choose a valid date.")


def decimal(d, k):
    s = string(d, k, 8)
    require(
        re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,2})?", s),
        "Use up to five digits and two decimal places.",
    )
    return Decimal(s)


def version(o, d):
    require(
        str(o.version if o else 0) == d.get("version"),
        "This record changed. Reload before saving.",
        409,
    )
    if o:
        o.version += 1


def dto(o, keys):
    out = {}
    for k in keys.split():
        v = getattr(o, k)
        out[k] = (
            str(v) if isinstance(v, (int, Decimal)) and not isinstance(v, bool) else v
        )
    return out


def event(r, action, obj=None, reason=""):
    Audit.objects.create(
        actor=r.actor,
        action=action,
        entity=type(obj).__name__ if obj else "Session",
        target=obj.pk if isinstance(obj, Model) else None,
        reason=reason,
        request_id=r.rid,
    )


def page(q, d, render, descending=False):
    size = number(d.get("limit", "50"))
    require(size <= 100)
    if d.get("after"):
        require(isinstance(d["after"], str) and len(d["after"]) < 256, "Invalid page.")
        try:
            q = q.filter(
                **{
                    "pk__lt" if descending else "pk__gt": signing.loads(
                        d["after"], salt="page"
                    )
                }
            )
        except (signing.BadSignature, TypeError, ValueError):
            raise Problem("Invalid page.")
    rows = list(q.order_by("-id" if descending else "id")[: size + 1])
    more = len(rows) > size
    return {
        "data": [render(x) for x in rows[:size]],
        "pagination": {
            "hasMore": more,
            "nextCursor": signing.dumps(rows[size - 1].pk, salt="page")
            if more
            else None,
        },
    }
