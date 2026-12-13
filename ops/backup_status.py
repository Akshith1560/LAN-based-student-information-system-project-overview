"""Exit nonzero when no recently published encrypted backup is present."""

import os
import re
import sys
from pathlib import Path
from time import time


def status(directory: Path, now: float) -> str:
    timestamps = []
    for item in directory.iterdir():
        if not re.fullmatch(r"sis-[0-9]{8}T[0-9]{6}Z\.dump\.gpg", item.name):
            continue
        if item.is_symlink() or not item.is_file():
            continue
        stat = item.stat()
        if stat.st_size:
            timestamps.append(stat.st_mtime)
    if not timestamps:
        return "missing"
    age = now - max(timestamps)
    if age < 0:
        return "clock skew"
    return "stale" if age > 86400 else "current"


if __name__ == "__main__":
    result = status(Path(os.environ["BACKUP_DIR"]), time())
    print("Backup freshness", result)
    sys.exit(0 if result == "current" else 1)
