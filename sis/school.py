import re
from datetime import timedelta

from django.db.models import Count, Manager, Max, Model
from django.utils import timezone

from .core import (
    Problem,
    day,
    decimal,
    dto,
    event,
    fields,
    number,
    page,
    require,
    string,
    version,
)
from .models import (
    Assessment,
    Attendance,
    Audit,
    Enrollment,
    Group,
    Score,
    Staff,
    Student,
)


def student(o):
    return dto(o, "id name admission archived version")


def group(o):
    return {
        **dto(o, "id label starts ends closed version teacher_id"),
        "teacher": o.teacher.username,
    }


def period(o):
    return {
        **dto(o, "id student_id group_id starts ends version"),
        "label": o.group.label,
        "closed": o.group.closed,
    }


def exam(o):
    return dto(o, "id title day maximum group_id version")


def students(r, pk, tail, d, write):
    if not pk:
        if not write or r.path.endswith("/search"):
            fields(d, "namePrefix admission archived limit after")
            require(
                all(isinstance(value, str) for value in d.values()),
                "Search filters must be text.",
            )
            require(d.get("archived", "false") in ["true", "false"])
            q = Student.objects.filter(archived=d.get("archived") == "true")
            if d.get("namePrefix"):
                q = q.filter(name__istartswith=string(d, "namePrefix", 150))
            if d.get("admission"):
                q = q.filter(admission=string(d, "admission", 32).upper())
            return page(q, d, student)
        fields(d, "name admission")
        code = string(d, "admission", 32).upper()
        require(
            re.fullmatch("[A-Z0-9_-]+", code),
            "Use letters, digits, dashes or underscores.",
        )
        o = Student.objects.create(name=string(d, "name", 150), admission=code)
        event(r, "register", o)
        return student(o)
    o = (Student.objects.select_for_update() if write else Student.objects).get(pk=pk)
    if tail == ["report"] and not write:
        fields(d, "enrollment after limit print")
        printing = "print" in d
        if printing:
            require(d["print"] == "1" and not ("after" in d or "limit" in d))
        e = o.enrollment_set.select_related("group").get(pk=number(d.get("enrollment")))
        counts = e.attendance_set.values("status").annotate(total=Count("id"))
        assessments = e.group.assessment_set.filter(day__range=(e.starts, e.ends))
        if printing:
            records = list(assessments.order_by("id")[:1001])
            require(
                len(records) <= 1000,
                "This report exceeds the 1,000 assessment print limit. No complete report was generated.",
            )
            result = {
                "data": [exam(item) for item in records],
                "pagination": {"hasMore": False, "nextCursor": None},
            }
        else:
            result = page(assessments, d, exam)
        scores = dict(
            e.score_set.filter(
                assessment_id__in=[x["id"] for x in result["data"]]
            ).values_list("assessment_id", "points")
        )
        for x in result["data"]:
            x["points"] = scores.get(int(x["id"]))
        event(r, "report", e)
        return {
            **result,
            "student": student(o),
            "period": period(e),
            "counts": {x["status"]: x["total"] for x in counts},
        }
    require(not tail)
    if not write:
        fields(d, "after limit")
        return {
            **student(o),
            **page(o.enrollment_set.select_related("group"), d, period),
        }
    fields(d, "name archived version")
    version(o, d)
    require(len(d) == 2)
    if "archived" in d:
        require(type(d["archived"]) is bool)
        require(
            not o.enrollment_set.filter(ends__gte=timezone.localdate()).exists(),
            "End active and future enrollments first.",
            409,
        )
        o.archived = d["archived"]
    else:
        o.name = string(d, "name", 150)
    o.save()
    event(r, "student_update", o)
    return student(o)


def edit_group(r, pk, d):
    if pk:
        fields(d, "version teacher close")
        o = Group.objects.select_for_update().get(pk=pk, closed=False)
        version(o, d)
        require(len(d) == 2)
    else:
        fields(d, "label teacher starts ends")
        o = Group(
            label=string(d, "label", 80), starts=day(d, "starts"), ends=day(d, "ends")
        )
        require(o.starts <= o.ends, "Class end must follow its start.")
    if pk and d.get("close") is True:
        require(o.ends < timezone.localdate(), "Class has not ended.")
        o.closed = True
    else:
        o.teacher = Staff.objects.select_for_update().get(
            pk=number(d.get("teacher")), active=True, role="teacher"
        )
    o.save()
    event(r, "class_update" if pk else "class_create", o)
    return group(o)


def shorten(r, e, end, v, *, transfer=False):
    version(e, v)
    require(
        not e.group.closed and e.starts <= end <= e.ends,
        "Choose an end date inside the open enrollment.",
    )
    attendance = e.attendance_set.aggregate(last=Max("day"))["last"]
    score = e.score_set.aggregate(last=Max("assessment__day"))["last"]
    latest = max(attendance or e.starts, score or e.starts)
    if end < latest:
        guidance = f"Keep the end date on or after {latest}."
        if transfer:
            guidance = (
                "Enroll separately after this period."
                if latest == e.ends
                else f"Start the transfer after {latest}."
            )
        raise Problem(
            f"Attendance or scores are recorded through {latest}. {guidance}", 409
        )
    e.ends = end
    e.save()
    event(r, "end_enrollment", e)
    return period(e)


def enroll(r, g, d):
    fields(d, "student starts ends prior")
    s = Student.objects.select_for_update().get(
        pk=number(d.get("student")), archived=False
    )
    start, end = day(d, "starts"), day(d, "ends")
    require(
        g.starts <= start <= end <= g.ends, "Dates must be inside the class period."
    )
    if "prior" in d:
        prev = d["prior"]
        fields(prev, "id version")
        old = Enrollment.objects.select_for_update().get(
            pk=number(prev.get("id")), student=s
        )
        require(
            prev.get("version") == str(old.version),
            "Enrollment changed. Reload before transferring.",
            409,
        )
        require(old.group_id != g.id, "Choose a different destination class.")
        require(
            old.starts < old.ends,
            "A one-day enrollment cannot be split. Choose another enrollment.",
        )
        require(
            old.starts < start <= old.ends,
            f"Transfer start must be after {old.starts} and on or before {old.ends}.",
        )
        shorten(r, old, start - timedelta(days=1), prev, transfer=True)
    e = Enrollment.objects.create(student=s, group=g, starts=start, ends=end)
    event(r, "enroll", e)
    return period(e)


def roster(q, d, kind, when, test):
    result = page(
        q.select_related("student"),
        d,
        lambda e: {
            **dto(e, "version"),
            "enrollment": str(e.pk),
            "name": e.student.name,
            "admission": e.student.admission,
        },
    )
    if kind == "roster":
        return result
    ids = [x["enrollment"] for x in result["data"]]
    rows = (
        Score.objects.filter(assessment=test, enrollment_id__in=ids)
        if test
        else Attendance.objects.filter(day=when, enrollment_id__in=ids)
    )
    lookup = {str(x.enrollment_id): x for x in rows}
    key = "points" if test else "status"
    for item in result["data"]:
        obj = lookup.get(item["enrollment"])
        item.update(dto(obj, "version " + key) if obj else {"version": "0", key: None})
    return result


def batch(r, q, d, when, test):
    rows = d.get("rows")
    require(isinstance(rows, list) and 0 < len(rows) <= 100, "Select 1–100 students.")
    key = "points" if test else "status"
    changes = {}
    for row in rows:
        fields(row, "enrollment version reason " + key)
        changes[number(row.get("enrollment"))] = row
    require(len(changes) == len(rows), "Duplicate student.")
    members = list(q.select_for_update().filter(pk__in=changes).order_by("pk"))
    require(len(members) == len(rows), "Roster changed. Reload first.", 409)
    model = Score if test else Attendance
    filters = {"assessment": test} if test else {"day": when}
    existing = {
        o.enrollment_id: o
        for o in model.objects.filter(enrollment__in=members, **filters)
    }
    pending = []
    for e in members:
        row = changes[e.pk]
        o = existing.get(e.id)
        version(o, row)
        reason = string(row, "reason", 32) if o else ""
        require(
            reason in ("", "correction", "review", "excused"),
            "Select a correction reason.",
        )
        o = o or model(enrollment=e, **filters)
        if isinstance(o, Score):
            o.points = decimal(row, key)
            require(o.points <= test.maximum, "Score exceeds maximum.")
        else:
            o.status = string(row, key, 10)
            require(o.status in ("present", "absent", "late", "excused"))
        pending.append((o, reason))

    # The caller holds the class and enrollment locks through all three writes.
    def persist[T: Model](manager: Manager[T]) -> None:
        creates: list[T] = []
        updates: list[T] = []
        for record, _ in pending:
            if not isinstance(record, manager.model):
                raise TypeError("Inconsistent batch type")
            (creates if record.pk is None else updates).append(record)
        if creates:
            manager.bulk_create(creates)
        if updates:
            manager.bulk_update(updates, [key, "version"])

    if test:
        persist(Score.objects)
    else:
        persist(Attendance.objects)
    Audit.objects.bulk_create(
        [
            Audit(
                actor=r.actor,
                action="score" if test else "attendance",
                entity=model.__name__,
                target=record.pk,
                reason=reason,
                request_id=r.rid,
            )
            for record, reason in pending
        ]
    )
    return [dto(record, "enrollment_id version " + key) for record, _ in pending]


def school(r, root, pk, tail, d, write):
    a = r.actor
    reg = a.role == "registrar"
    require(reg or a.role == "teacher", "Access denied.", 403)
    require(len(tail) <= 1 and (pk or not tail), "Unknown route.", 404)
    if root in ("students", "teachers", "enrollments"):
        require(reg, "Registrar access required.", 403)
        if root == "students":
            return students(r, pk, tail, d, write)
        if root == "teachers" and not write and not pk:
            fields(d, "limit after")
            return page(
                Staff.objects.filter(role="teacher", active=True),
                d,
                lambda o: dto(o, "id username"),
            )
        require(root == "enrollments" and pk and not tail and write)
        fields(d, "version ends")
        return shorten(
            r, Enrollment.objects.select_for_update().get(pk=pk), day(d, "ends"), d
        )
    require(
        root == "classes" or (root == "assessments" and tail == ["scores"] and pk),
        "Unknown route.",
        404,
    )
    groups = Group.objects.all() if reg else Group.objects.filter(teacher=a)
    if not tail:
        if write:
            require(reg, "Registrar access required.", 403)
            return edit_group(r, pk, d)
        require(not pk)
        fields(d, "closed limit after")
        require(d.get("closed", "false") in ("true", "false"))
        return page(
            groups.select_related("teacher").filter(closed=d.get("closed") == "true"),
            d,
            group,
        )
    kind = tail[0]
    if kind == "enrollments":
        require(reg, "Registrar access required.", 403)
    elif kind != "roster":
        require(not reg, "Teacher access required.", 403)
    test = (
        Assessment.objects.get(pk=pk, group__in=groups)
        if root == "assessments"
        else None
    )
    g = (groups.select_for_update() if write else groups).get(
        pk=test.group_id if test else pk
    )
    require(not write or not g.closed, "Class is closed.", 409)
    if kind == "enrollments" and write and reg:
        return enroll(r, g, d)
    require(
        not reg or (kind == "roster" and not write), "Teacher access required.", 403
    )
    if kind == "assessments":
        if not write:
            fields(d, "limit after")
            return page(g.assessment_set.all(), d, exam)
        fields(d, "title day maximum")
        when = day(d)
        maximum = decimal(d, "maximum")
        require(g.starts <= when <= g.ends and maximum > 0, "Check date and maximum.")
        o = Assessment.objects.create(
            group=g, title=string(d, "title", 100), day=when, maximum=maximum
        )
        event(r, "assessment", o)
        return exam(o)
    require(
        test or kind == "attendance" or (kind == "roster" and not write),
        "Unknown route.",
        404,
    )
    fields(d, ("rows" if write else "limit after") + ("" if test else " day"))
    when = test.day if test else day(d)
    require(g.starts <= when <= g.ends, "Choose a date within the class.")
    require(
        kind != "attendance" or when <= timezone.localdate(),
        "Attendance cannot be recorded in advance.",
    )
    q = g.enrollment_set.filter(starts__lte=when, ends__gte=when)
    return batch(r, q, d, when, test) if write else roster(q, d, kind, when, test)
