"""Prove that selected regression tests reject changed rules in isolated copies."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def check_change(module: str, original: str, changed: str, case: str) -> None:
    with TemporaryDirectory() as work:
        root = Path(work)
        shutil.copytree(
            "sis", root / "sis", ignore=shutil.ignore_patterns("__pycache__")
        )
        for path in ("test_system.py", "pyproject.toml"):
            shutil.copy(path, root)
        source = root / "sis" / module
        code = source.read_text()
        if code.count(original) != 1:
            raise ValueError(f"Unexpected target in {module}")
        source.write_text(code.replace(original, changed))
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", f"test_system.py::{case}"],
            cwd=root,
            check=False,
            capture_output=True,
            text=True,
            env={**os.environ, "SIS_LOCAL": "1", "PYTHONPATH": str(root)},
        )
        if (
            result.returncode != 1
            or f"FAILED test_system.py::{case}" not in result.stdout
            or "AssertionError" not in result.stdout
        ):
            raise RuntimeError(result.stdout + result.stderr)
        print(f"{module} · {case} detected changed behavior")


if __name__ == "__main__":
    check_change("school.py", "ends__gte=when", "ends__gt=when", "test_records")
    check_change(
        "core.py",
        '== d.get("version")',
        '!= d.get("version")',
        "test_archive_conflict_and_direct_audit_guard",
    )
    check_change(
        "identity.py",
        'path == "staff" and (write or pk is None)',
        'path == "staff"',
        "test_unknown_staff_resource",
    )
