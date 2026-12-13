"""Operator-only capacity snapshot for a locally mounted backup volume."""

import json
import os
import shutil
import time
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from ops.backup_status import status


class Command(BaseCommand):
    help = "Print local operational metrics and fail if no current backup is present."

    def handle(self, **options):
        directory = os.getenv("BACKUP_DIR")
        if not directory:
            raise CommandError("Set BACKUP_DIR to the backup volume.")
        try:
            freshness = status(Path(directory), time.time())
            free = shutil.disk_usage(directory).free
        except OSError as exc:
            raise CommandError("Cannot inspect backup storage.") from exc
        with connection.cursor() as cursor:
            cursor.execute("""SELECT pg_database_size(current_database()),
                (SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend'),
                current_setting('max_connections')::int""")
            size, clients, limit = cursor.fetchone()
        self.stdout.write(
            json.dumps(
                {
                    "database_bytes": size,
                    "cluster_client_connections": clients,
                    "cluster_connection_limit": limit,
                    "backup_free_bytes": free,
                    "backup_freshness": freshness,
                }
            )
        )
        if freshness != "current":
            raise CommandError("Check backup freshness.")
