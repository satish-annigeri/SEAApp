"""Nightly backup of the SQLite database, uploaded media and applicants' documents.

Uses SQLite's online backup API, so the copy is consistent even while the
site is running. Keeps the newest KEEP_DAYS backups in BACKUP_DIR.

Run by seaapp-backup.timer. Copy BACKUP_DIR off the server as well
(see DEPLOY.md): a backup on the same disk does not survive losing the VPS.
"""

import os
import sqlite3
import tarfile
import time
from datetime import datetime
from pathlib import Path

DB_PATH = Path(os.environ.get("BACKUP_DB_PATH", "/srv/seaapp/data/db.sqlite3"))
MEDIA_DIR = Path(os.environ.get("BACKUP_MEDIA_DIR", "/srv/seaapp/media"))
PRIVATE_DIR = Path(os.environ.get("BACKUP_PRIVATE_DIR", "/srv/seaapp/private_media"))
BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "/srv/seaapp/backups"))
KEEP_DAYS = int(os.environ.get("BACKUP_KEEP_DAYS", "14"))


def main() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")

    db_copy = BACKUP_DIR / f"db_{stamp}.sqlite3"
    with sqlite3.connect(DB_PATH) as src, sqlite3.connect(db_copy) as dst:
        src.backup(dst)
    with sqlite3.connect(db_copy) as check:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
    if result != "ok":
        raise SystemExit(f"Backup failed integrity check: {result}")

    with tarfile.open(BACKUP_DIR / f"media_{stamp}.tar.gz", "w:gz") as tar:
        for folder in (MEDIA_DIR, PRIVATE_DIR):
            if folder.exists():
                tar.add(folder, arcname=folder.name)

    cutoff = time.time() - KEEP_DAYS * 86400
    for old in BACKUP_DIR.glob("*_*"):
        if old.stat().st_mtime < cutoff:
            old.unlink()

    print(f"Backup {stamp} written to {BACKUP_DIR}")


if __name__ == "__main__":
    main()
