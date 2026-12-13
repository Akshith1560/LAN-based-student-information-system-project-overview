import uuid
from getpass import getpass

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from sis.core import Problem
from sis.identity import secret, username
from sis.models import Audit, Staff


class Command(BaseCommand):
    help = "Create the first administrator interactively"

    @transaction.atomic
    def handle(self, **options):
        with connection.cursor() as c:
            c.execute("LOCK TABLE sis_staff IN EXCLUSIVE MODE")
        if Staff.objects.exists():
            raise CommandError("Already initialized.")
        try:
            name = username({"username": input("Username: ")})
            pw = secret({"password": getpass()}, "password")
        except Problem as e:
            raise CommandError(e.message)
        if pw != getpass("Repeat: "):
            raise CommandError("Passwords differ.")
        a = Staff.objects.create(
            username=name, password=make_password(pw), role="admin"
        )
        Audit.objects.create(
            actor=a,
            action="bootstrap",
            entity="Staff",
            target=a.pk,
            request_id=uuid.uuid4(),
        )
        self.stdout.write("Administrator created.")
