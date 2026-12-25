"""Exit nonzero when no recently published encrypted backup is present."""

import os
import re
import stat
import sys
from pathlib import Path
from time import time


def status(directory: Path, now: float) -> str:
    if not directory.is_dir():
        return "missing"
    timestamps = []
    for item in directory.iterdir():
        if not re.fullmatch(r"sis-[0-9]{8}T[0-9]{6}Z\.dump\.gpg", item.name):
            continue
        try:
            st = item.lstat()
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        if st.st_size:
            timestamps.append(st.st_mtime)
    if not timestamps:
        return "missing"
    age = now - max(timestamps)
    if age < 0:
        return "clock skew"
    return "stale" if age > 86400 else "current"


if __name__ == "__main__":
    backup_dir = os.environ.get("BACKUP_DIR")
    if not backup_dir:
        print("Backup freshness missing (BACKUP_DIR unset)", file=sys.stderr)
        sys.exit(1)
    result = status(Path(backup_dir), time())
    print("Backup freshness", result)
    sys.exit(0 if result == "current" else 1)
