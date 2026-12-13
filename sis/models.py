from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField
from django.contrib.postgres.indexes import OpClass
from django.db import models as m
from django.db.models.functions import Lower


class Versioned(m.Model):
    version = m.PositiveBigIntegerField(default=1)

    class Meta:
        abstract = True


class Staff(Versioned):
    username = m.CharField(max_length=64)
    password = m.CharField(max_length=255)
    role = m.CharField(max_length=12)
    active = m.BooleanField(default=True)
    temporary_until = m.DateTimeField(null=True)

    class Meta:
        indexes = (m.Index(fields=["role", "active"]),)
        constraints = (
            m.UniqueConstraint(Lower("username"), name="unique_staff"),
            m.CheckConstraint(
                condition=m.Q(role__in=["admin", "teacher", "registrar"]),
                name="valid_role",
            ),
        )


class Session(m.Model):
    digest = m.BinaryField(unique=True)
    staff = m.ForeignKey(Staff, m.CASCADE)
    seen = m.DateTimeField()
    expires = m.DateTimeField(db_index=True)


class Bucket(m.Model):
    key = m.CharField(max_length=64, unique=True)
    minute = m.BigIntegerField(db_index=True)
    hits = m.PositiveIntegerField(default=0)


class Student(Versioned):
    name = m.CharField(max_length=150, db_index=True)
    admission = m.CharField(max_length=32, unique=True)
    archived = m.BooleanField(default=False)

    class Meta:
        indexes = (
            m.Index(fields=["archived", "id"]),
            m.Index(
                OpClass(m.functions.Upper("name"), name="text_pattern_ops"),
                name="student_name_prefix",
            ),
        )


class Group(Versioned):
    label = m.CharField(max_length=80)
    teacher = m.ForeignKey(Staff, m.PROTECT)
    starts = m.DateField()
    ends = m.DateField()
    closed = m.BooleanField(default=False)

    class Meta:
        indexes = (m.Index(fields=["teacher", "closed", "id"]),)
        unique_together = ("label", "starts")
        constraints = (
            m.CheckConstraint(
                condition=m.Q(starts__lte=m.F("ends")), name="class_dates"
            ),
        )


class Enrollment(Versioned):
    student = m.ForeignKey(Student, m.PROTECT)
    group = m.ForeignKey(Group, m.PROTECT)
    starts = m.DateField()
    ends = m.DateField()

    class Meta:
        indexes = (m.Index(fields=["group", "starts", "id"]),)
        constraints = (
            m.CheckConstraint(
                condition=m.Q(starts__lte=m.F("ends")), name="valid_dates"
            ),
            ExclusionConstraint(
                name="one_class_per_day",
                expressions=[
                    ("student", "="),
                    (
                        m.Func(
                            "starts",
                            "ends",
                            m.Value("[]"),
                            function="DATERANGE",
                            output_field=DateRangeField(),
                        ),
                        "&&",
                    ),
                ],
            ),
        )


class Attendance(Versioned):
    enrollment = m.ForeignKey(Enrollment, m.PROTECT)
    day = m.DateField()
    status = m.CharField(max_length=10)

    class Meta:
        unique_together = ("enrollment", "day")
        constraints = (
            m.CheckConstraint(
                condition=m.Q(status__in=["present", "absent", "late", "excused"]),
                name="valid_status",
            ),
        )


class Assessment(Versioned):
    group = m.ForeignKey(Group, m.PROTECT)
    title = m.CharField(max_length=100)
    day = m.DateField()
    maximum = m.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        unique_together = ("group", "day", "title")
        constraints = (
            m.CheckConstraint(condition=m.Q(maximum__gt=0), name="positive_max"),
        )


class Score(Versioned):
    enrollment = m.ForeignKey(Enrollment, m.PROTECT)
    assessment = m.ForeignKey(Assessment, m.PROTECT)
    points = m.DecimalField(max_digits=7, decimal_places=2)

    class Meta:
        unique_together = ("assessment", "enrollment")
        constraints = (
            m.CheckConstraint(condition=m.Q(points__gte=0), name="nonnegative_score"),
        )


class Audit(m.Model):
    actor = m.ForeignKey(Staff, m.PROTECT, null=True)
    action = m.CharField(max_length=64)
    entity = m.CharField(max_length=40)
    target = m.BigIntegerField(null=True)
    reason = m.CharField(max_length=32, blank=True)
    request_id = m.UUIDField(db_index=True)
    occurred = m.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        indexes = (m.Index(fields=["entity", "target", "occurred"]),)
