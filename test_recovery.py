import importlib
import os
import subprocess
from pathlib import Path

import pytest

from ops.backup_status import status

try:
    fcntl = importlib.import_module("fcntl")
except ModuleNotFoundError:  # pragma: no cover
    fcntl = None  # type: ignore[assignment]  # fcntl is unavailable (e.g. Windows)

_flock = getattr(fcntl, "flock", None)
_LOCK_EX = getattr(fcntl, "LOCK_EX", 0)

REPO_ROOT = Path(__file__).resolve().parent
BACKUP_SH = str(REPO_ROOT / "ops" / "backup.sh")
RESTORE_SH = str(REPO_ROOT / "ops" / "restore.sh")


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


@pytest.mark.skipif(
    _flock is None,
    reason="fcntl.flock is unavailable on this platform (e.g. Windows); "
    "the backup mutual-exclusion assertion runs on Unix-like hosts.",
)
def test_backup_lock(tmp_path):
    assert _flock is not None  # guarded by the skipif decorator above
    with (tmp_path / ".sis.lock").open("w") as lock:
        _flock(lock, _LOCK_EX)
        result = subprocess.run(
            ["bash", BACKUP_SH],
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
            ["bash", RESTORE_SH, path],
            env={**os.environ, "RESTORE_DB": name},
            capture_output=True,
            check=False,
        )
        assert result.returncode == 1 and not result.stderr


def test_backup_db_failure_does_not_publish(tmp_path):
    # A nonexistent named container makes pg_dump fail before producing an archive.
    result = subprocess.run(
        ["bash", BACKUP_SH],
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
    assert result.returncode not in (0, 127)
    assert b"No such file or directory" not in result.stderr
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


def _write_fake_tool(directory, name, source):
    tool = directory / name
    tool.write_text("#!/usr/bin/env python3\n" + source)
    tool.chmod(0o700)
    return tool


def _recovery_test_env(tmp_path, plaintext):
    import os

    tools = tmp_path / "bin"
    tools.mkdir()
    payload = tmp_path / "decrypted-payload"
    payload.write_bytes(plaintext)
    log = tmp_path / "docker-calls"
    _write_fake_tool(
        tools,
        "gpg",
        """import os, pathlib, sys
args = sys.argv[1:]
if '--status-fd' in args:
    os.write(3, b'[GNUPG:] DECRYPTION_OKAY\\n')
elif '--decrypt' in args:
    sys.stdout.buffer.write(pathlib.Path(os.environ['FAKE_PLAINTEXT']).read_bytes())
elif '--encrypt' in args:
    output = pathlib.Path(args[args.index('--output') + 1])
    output.write_bytes(b'FAKE-GPG\\x00' + sys.stdin.buffer.read())
else:
    raise SystemExit(2)
""",
    )
    _write_fake_tool(
        tools,
        "docker",
        """import os, pathlib, sys
args = sys.argv[1:]
with pathlib.Path(os.environ['FAKE_DOCKER_LOG']).open('a') as log_file:
    log_file.write(' '.join(args) + '\\n')
if 'pg_dump' in args:
    sys.stdout.buffer.write(b'synthetic snapshot')
elif 'pg_restore' in args:
    payload = sys.stdin.buffer.read()
    if '--list' in args:
        raise SystemExit(0 if payload.startswith(b'valid archive') else 2)
    raise SystemExit(2 if b'restore-failure' in payload else 0)
elif 'psql' in args:
    print('synthetic counts reconciled')
""",
    )
    return {
        **os.environ,
        "PATH": str(tools) + os.pathsep + os.environ["PATH"],
        "FAKE_PLAINTEXT": str(payload),
        "FAKE_DOCKER_LOG": str(log),
        "DB_CONTAINER": "sis-synthetic-test",
        "BACKUP_DIR": str(tmp_path),
        "RESTORE_DB": "sis_restore_synthetic_test",
        "RECIPIENT": "A" * 40,
    }, log


def test_backup_publishes_private_encrypted_snapshot(tmp_path):
    import stat
    import subprocess

    env, _ = _recovery_test_env(tmp_path, b"unused")
    result = subprocess.run(
        ["bash", BACKUP_SH], capture_output=True, text=True, env=env, check=False
    )
    assert result.returncode == 0, result.stderr
    archive = tmp_path / result.stdout.strip().split("/")[-1]
    assert archive.read_bytes() == bytes.fromhex(
        "46414b452d4750470073796e74686574696320736e617073686f74"
    )
    assert stat.S_IMODE(archive.stat().st_mode) == 0o600
    assert not list(tmp_path.glob(".incomplete.*"))


def test_restore_rejects_non_archive_before_creating_database(tmp_path):
    import subprocess

    env, log = _recovery_test_env(tmp_path, b"encrypted but not a PostgreSQL archive")
    source = tmp_path / "synthetic.dump.gpg"
    source.write_bytes(b"synthetic encrypted input")
    result = subprocess.run(
        ["bash", RESTORE_SH, str(source)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode != 0
    calls = log.read_text().splitlines()
    assert any("pg_restore --list" in call for call in calls)
    assert not any(" createdb " in f" {call} " for call in calls)


def test_restore_drops_new_database_after_restore_failure(tmp_path):
    import subprocess

    env, log = _recovery_test_env(tmp_path, b"valid archive with restore-failure")
    source = tmp_path / "synthetic.dump.gpg"
    source.write_bytes(b"synthetic encrypted input")
    result = subprocess.run(
        ["bash", RESTORE_SH, str(source)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode != 0
    calls = log.read_text().splitlines()
    preflight = next(i for i, call in enumerate(calls) if "pg_restore --list" in call)
    createdb = next(i for i, call in enumerate(calls) if " createdb " in f" {call} ")
    restore = next(
        i for i, call in enumerate(calls) if "pg_restore --exit-on-error" in call
    )
    dropdb = next(i for i, call in enumerate(calls) if " dropdb " in f" {call} ")
    assert preflight < createdb < restore < dropdb


def test_restore_reconciles_valid_synthetic_snapshot(tmp_path):
    import subprocess

    env, log = _recovery_test_env(tmp_path, b"valid archive synthetic records")
    source = tmp_path / "synthetic.dump.gpg"
    source.write_bytes(b"synthetic encrypted input")
    result = subprocess.run(
        ["bash", RESTORE_SH, str(source)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    calls = log.read_text().splitlines()
    preflight = next(i for i, call in enumerate(calls) if "pg_restore --list" in call)
    createdb = next(i for i, call in enumerate(calls) if " createdb " in f" {call} ")
    restore = next(
        i for i, call in enumerate(calls) if "pg_restore --exit-on-error" in call
    )
    reconcile = next(i for i, call in enumerate(calls) if " psql " in f" {call} ")
    assert preflight < createdb < restore < reconcile
    assert not any(" dropdb " in f" {call} " for call in calls)
    assert "synthetic counts reconciled" in result.stdout
