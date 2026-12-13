import fcntl
import os
import subprocess

from ops.backup_status import status


def test_freshness(tmp_path):
    now = 100000
    candidate = tmp_path / "sis-20250101T010000Z.dump.gpg"
    (tmp_path / ".incomplete.123").write_bytes(b"unfinished")
    (tmp_path / "sis-20250102T010000Z.dump.gpg").symlink_to(
        tmp_path / ".incomplete.123"
    )
    candidate.touch()
    assert status(tmp_path, now) == "missing"
    candidate.write_bytes(b"sample")
    os.utime(candidate, (now, now))
    assert status(tmp_path, now - 1) == "clock skew"
    assert status(tmp_path, now + 86400) == "current"
    assert status(tmp_path, now + 86401) == "stale"


def test_backup_lock(tmp_path):
    with (tmp_path / ".sis.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        result = subprocess.run(
            ["bash", "ops/backup.sh"],
            env={**os.environ, "BACKUP_DIR": str(tmp_path), "RECIPIENT": "A" * 40},
            capture_output=True,
            check=False,
        )
        assert result.returncode != 0 and b"already running" in result.stderr
        assert not list(tmp_path.glob("*.gpg"))


def test_invalid_restore_target(tmp_path):
    path = tmp_path / "test"
    path.touch()
    for name in ["sis", "sis_restore_" + "a" * 60, "sis_restore_bad name"]:
        result = subprocess.run(
            ["bash", "ops/restore.sh", path],
            env={**os.environ, "RESTORE_DB": name},
            capture_output=True,
            check=False,
        )
        assert result.returncode == 1 and not result.stderr


def test_backup_db_failure_does_not_publish(tmp_path):
    # A nonexistent named container makes pg_dump fail before producing an archive.
    result = subprocess.run(
        ["bash", "ops/backup.sh"],
        env={
            **os.environ,
            "BACKUP_DIR": str(tmp_path),
            "GNUPGHOME": str(tmp_path),
            "RECIPIENT": "A" * 40,
            "DB_CONTAINER": "sis-absent-recovery-test",
        },
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    assert not list(tmp_path.glob("*.dump.gpg")) and not list(
        tmp_path.glob(".incomplete.*")
    )


def test_ops_snapshot(db, tmp_path, monkeypatch):
    import json
    from io import StringIO

    import pytest
    from django.core.management import call_command
    from django.core.management.base import CommandError

    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    with pytest.raises(CommandError, match="freshness"):
        call_command("ops_snapshot", stdout=StringIO())
    (tmp_path / "sis-20251213T010000Z.dump.gpg").write_bytes(b"fixture")
    output = StringIO()
    call_command("ops_snapshot", stdout=output)
    snapshot = json.loads(output.getvalue())
    assert snapshot["backup_freshness"] == "current"
    assert snapshot["database_bytes"] > 0 and snapshot["backup_free_bytes"] > 0
    assert (
        0
        < snapshot["cluster_client_connections"]
        <= snapshot["cluster_connection_limit"]
    )
