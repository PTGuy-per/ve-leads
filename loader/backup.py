"""Copy the loader's data to a backup folder (Google Drive) after each run.

What's copied (compressed, with date and time in the names), and never deleted:
  filings-<date_time>.db.gz           a consistent copy of data/filings.db
  raw/<date>/<file>.csv.gz            that day's downloads (each day only once)
  leads/leads-<date_time>.json.gz     the two lead files
  leads/leads_admin-<date_time>.json.gz

The database is copied with SQLite's own backup function, so the copy is never half-written,
and the live database never sits inside the synced folder.
"""
import gzip
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from .common import DB_PATH, RAW, ROOT, log, settings


class BackupError(Exception):
    pass


def _gzip(src, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with open(src, "rb") as f, gzip.open(tmp, "wb", compresslevel=6) as g:
        shutil.copyfileobj(f, g, 1024 * 1024)
    tmp.replace(dest)


def backup():
    cfg = settings().get("backup", {})
    if not cfg.get("enabled"):
        log().info("Backup is switched off in settings.toml")
        return None
    folder = Path(cfg["folder"]).expanduser()
    if not folder.parent.exists():
        raise BackupError(f"backup location not found: {folder.parent} (is Google Drive running and signed in?)")
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")

    # 1. database: consistent copy first, then compress into the backup folder
    tmp_db = DB_PATH.with_name("filings-backup.tmp.db")
    src = sqlite3.connect(DB_PATH)
    dst = sqlite3.connect(tmp_db)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    db_out = folder / f"filings-{stamp}.db.gz"
    _gzip(tmp_db, db_out)
    tmp_db.unlink()

    # 2. raw downloads: each file once (skip ones already backed up)
    new_raw = 0
    for f in sorted(RAW.glob("*/*.csv")):
        out = folder / "raw" / f.parent.name / (f.name + ".gz")
        if not out.exists():
            _gzip(f, out)
            new_raw += 1

    # 3. the lead files
    for key in ("customer_file", "admin_file"):
        p = ROOT / settings()["output"][key]
        if p.exists():
            _gzip(p, folder / "leads" / f"{p.stem}-{stamp}.json.gz")

    mb = db_out.stat().st_size / 1e6
    log().info(f"Backed up to {folder}: database ({mb:.0f} MB), {new_raw} new download file(s), lead files")
    return folder
