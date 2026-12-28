"""Regression tests for backup status safety and login timing-equalizer hashing."""

import os
import subprocess
import sys
from pathlib import Path

from django.contrib.auth.hashers import check_password, is_password_usable

from ops.backup_status import status
from sis.identity import _dummy_password_hash


def test_backup_status_handles_missing_and_non_directory_paths(tmp_path):
    assert status(tmp_path / "does-not-exist", 100000) == "missing"
    regular_file = tmp_path / "not-a-dir"
    regular_file.write_bytes(b"data")
    assert status(regular_file, 100000) == "missing"


def test_backup_status_tolerates_vanished_file_during_stat(tmp_path, monkeypatch):
    now = 100000
    vanished = tmp_path / "sis-20250101T010000Z.dump.gpg"
    vanished.write_bytes(b"sample")
    original_lstat = Path.lstat

    def flaky_lstat(self, *args, **kwargs):
        if self == vanished:
            raise FileNotFoundError("rotated mid-scan")
        return original_lstat(self, *args, **kwargs)

    monkeypatch.setattr(Path, "lstat", flaky_lstat)
    assert status(tmp_path, now) == "missing"


def test_backup_status_cli_fails_cleanly_when_backup_dir_unset():
    env = {k: v for k, v in os.environ.items() if k != "BACKUP_DIR"}
    result = subprocess.run(
        [sys.executable, "ops/backup_status.py"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "BACKUP_DIR unset" in result.stderr


def test_dummy_password_hash_uses_usable_argon2_hash():
    dummy = _dummy_password_hash()
    assert is_password_usable(dummy)
    assert dummy.startswith("argon2$")
    assert not check_password("wrong-password-attempt", dummy)
    assert _dummy_password_hash() == dummy


def test_session_digest_is_deterministic_and_session_bound():
    from sis.identity import digest

    first = digest("sis-session-token-value")
    second = digest("sis-session-token-value")
    different = digest("other-sis-session-token-value")

    # The same token must validate to the same session digest so cookie
    # validation is consistent, and distinct tokens must not collide.
    assert first == second
    assert len(first) == 32  # SHA-256 digest
    assert first != different
