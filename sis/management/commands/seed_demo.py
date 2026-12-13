from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from sis.models import Assessment, Attendance, Enrollment, Group, Score, Staff, Student


class Command(BaseCommand):
    help = "Load deterministic synthetic records into sis_demo only."

    @transaction.atomic
    def handle(self, **options):
        with connection.cursor() as c:
            c.execute("SELECT current_database()")
            if c.fetchone()[0] != "sis_demo":
                raise CommandError("Requires sis_demo")
        teacher, _ = Staff.objects.get_or_create(
            username="demo_teacher",
            defaults={"password": "!", "role": "teacher", "active": False},
        )
        student, _ = Student.objects.get_or_create(
            admission="DEMO01", defaults={"name": "Example Student"}
        )
        start = date(2025, 1, 1)
        end = date(2025, 12, 31)
        g, _ = Group.objects.get_or_create(
            label="Sample", starts=start, ends=end, teacher=teacher
        )
        e, _ = Enrollment.objects.get_or_create(
            student=student, group=g, starts=start, ends=end
        )
        Attendance.objects.get_or_create(enrollment=e, day=start, status="present")
        test, _ = Assessment.objects.get_or_create(
            group=g, day=start, title="Example", maximum=100
        )
        Score.objects.get_or_create(
            enrollment=e, assessment=test, points=Decimal("85.25")
        )
        self.stdout.write("Demo records present.")
