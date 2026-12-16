"""Project types between this computer and the database (since 2026-12-17).

The admin "Project types" tab saves its choices in the database (table type_choices; every Save is a
new row, the newest is current). Before each build the loader copies the newest LIVE choices into
loader/type_choices.json, so everything that reads that file (settings(), the reports) works as
before. The old file is copied to data/archive first; nothing is deleted.

After publishing, the loader uploads the type list (ve-leads/types_admin.json: codes, counts,
examples) to the database's type_list table, so the tab works on the hosted site too.
"""
import json
import shutil

from .common import ARCHIVE, CHOICES, ROOT, log, now
from .publish import PublishError, _req, configured, target

TYPE_LIST = ROOT / "ve-leads" / "types_admin.json"
_KEYS = ("kinds", "codes", "log")


def _file():
    try:
        return json.loads(CHOICES.read_text())
    except FileNotFoundError:
        return {}


def _newest():
    rows = json.loads(_req("GET", "type_choices?select=*&order=id.desc&limit=1") or b"[]")
    return rows[0] if rows else None


def _seed_from_file():
    """First time on a database: start it from this computer's file."""
    f = _file()
    if not f:
        return
    _req("POST", "type_choices", {k: f.get(k, [] if k == "log" else {}) for k in _KEYS}
         | {"by_email": "loader (from type_choices.json)"}, prefer="return=minimal")
    log().info(f"Project types: started the {target()} database's choices from loader/type_choices.json")


def pull_choices():
    """Copy the newest live choices into loader/type_choices.json. If the database can't be
    reached, keep using the file as it is (and say so)."""
    if target() != "live" or not configured():
        return
    try:
        row = _newest()
        if row is None:
            _seed_from_file()
            return
        f = _file()
        if all(f.get(k) == row.get(k) for k in _KEYS):
            return
        if CHOICES.exists():
            ARCHIVE.mkdir(parents=True, exist_ok=True)
            shutil.copy2(CHOICES, ARCHIVE / f"type_choices-{now().replace(':', '').replace(' ', '_')}.json")
        out = {"updated": row["saved_at"][:16].replace("T", " "), "by": row.get("by_email") or "",
               "kinds": dict(sorted(row["kinds"].items())), "codes": dict(sorted(row["codes"].items())), "log": row["log"]}
        CHOICES.write_text(json.dumps(out, indent=2) + "\n")
        log().info(f"Project types: using the choices saved on the admin page by {out['by']} ({out['updated']} UTC)")
    except (PublishError, OSError, ValueError, KeyError) as e:
        log().warning(f"Project types: couldn't read the choices from the database ({e}); using loader/type_choices.json as it is")


def push_type_list():
    """Upload the type list for the admin tab (to the database being published to)."""
    if not TYPE_LIST.exists():
        return
    if _newest() is None:
        _seed_from_file()
    data = json.loads(TYPE_LIST.read_text())
    _req("POST", "type_list", [{"id": 1, "data": data, "updated_at": now_iso()}],
         prefer="resolution=merge-duplicates,return=minimal")
    log().info(f"Project types: uploaded the type list ({len(data.get('codes', []))} codes)")


def now_iso():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")
