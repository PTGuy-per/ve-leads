"""Shared helpers: settings, paths, logging, and the database.

Everything the loader keeps lives under data/ (never committed to Git):
  data/filings.db        every filing ever seen, its change history, and a log of runs
  data/raw/<date>/       every downloaded file, kept as downloaded
  data/archive/          every previous leads.json / leads_admin.json
  data/logs/loader.log   what each run did
"""
import logging
import sqlite3
import tomllib
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # the "LeadGen tool" folder
DATA = ROOT / "data"
RAW, ARCHIVE, LOGS = DATA / "raw", DATA / "archive", DATA / "logs"
DB_PATH = DATA / "filings.db"


CHOICES = Path(__file__).with_name("type_choices.json")   # saved from the admin "Project types" tab


def _choices_file():
    import json
    try:
        return json.loads(CHOICES.read_text())
    except FileNotFoundError:
        return {}


def type_choices():
    """Type codes VE staff grouped on the admin page: {code: kind, or "OTHER" = decided, stays Other}."""
    return _choices_file().get("codes", {})


def added_kinds():
    """Project types VE staff added on the admin page: {KEY: [group, label]}."""
    return _choices_file().get("kinds", {})


def settings():
    with open(Path(__file__).with_name("settings.toml"), "rb") as f:
        cfg = tomllib.load(f)
    # Choices made on the admin page sit on top of settings.toml. "OTHER" keeps a code as Other.
    codes = cfg.setdefault("types", {}).setdefault("codes", {})
    kinds = cfg["types"].setdefault("kinds", {})
    for key, (group, label) in added_kinds().items():
        kinds[key] = [group, label]                    # new types, and category changes made on the admin page
    for code, kind in type_choices().items():
        if kind == "OTHER":
            codes.pop(code, None)
        elif kind in cfg["types"].get("kinds", {}):
            codes[code] = kind
    return cfg


def today():
    return date.today()


def now():
    return datetime.now().isoformat(timespec="seconds")


def log():
    lg = logging.getLogger("loader")
    if not lg.handlers:
        LOGS.mkdir(parents=True, exist_ok=True)
        fmt = logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
        fh = logging.FileHandler(LOGS / "loader.log")
        fh.setFormatter(fmt)
        sh = logging.StreamHandler()
        sh.setFormatter(logging.Formatter("%(message)s"))
        lg.addHandler(fh)
        lg.addHandler(sh)
        lg.setLevel(logging.INFO)
    return lg


# Columns kept for each filing. The full original row is also kept in `raw` (JSON),
# so nothing the source gives us is lost, even columns not listed here.
FILING_COLUMNS = [
    "asn", "case_type", "region", "year", "status", "determination", "entered", "received",
    "completed", "expiration", "lat", "lon", "survey_accuracy", "marking_lighting",
    "structure_name", "city", "county", "state", "nearest_airport", "distance_from_airport",
    "direction_from_airport", "on_airport", "proposal", "location", "notice_of", "duration",
    "duration_days", "duration_months", "sched_begin", "sched_end", "date_built", "fcc_number",
    "structure_type", "agl_det", "agl_dne", "agl_proposed", "elevation", "amsl_det", "amsl_dne",
    "amsl_proposed", "representative", "sponsor", "signature_control_number", "prior_asn",
]

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS filings (
  {", ".join(c + (" TEXT PRIMARY KEY" if c == "asn" else "") for c in FILING_COLUMNS)},
  raw TEXT,                 -- the full original row as JSON
  contact_email TEXT,       -- filled in by hand later; the loader never overwrites it
  detail_source TEXT,       -- 'csv' (weekly file, full details) or 'api' (fallback, fewer details)
  first_seen TEXT, last_seen TEXT, last_changed TEXT,
  missing_since TEXT        -- set when a filing drops out of the source file; never deleted
);
CREATE TABLE IF NOT EXISTS filing_changes (
  asn TEXT, field TEXT, old TEXT, new TEXT, seen_at TEXT
);
CREATE TABLE IF NOT EXISTS downloads (
  file TEXT, region TEXT, year INTEGER, data_as_of TEXT, rows INTEGER, bytes INTEGER,
  path TEXT, downloaded_at TEXT
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, command TEXT, started TEXT, finished TEXT,
  result TEXT, added INTEGER, changed INTEGER, missing INTEGER, sites INTEGER, notes TEXT
);
CREATE TABLE IF NOT EXISTS row_problems (
  file TEXT, region TEXT, year INTEGER, asn TEXT, problem TEXT, sample TEXT, seen_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_changes_asn ON filing_changes(asn);
CREATE INDEX IF NOT EXISTS ix_filings_entered ON filings(entered);
"""


def db():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(filings)")}
    if "detail_source" not in cols:                       # databases made before this column existed
        con.execute("ALTER TABLE filings ADD COLUMN detail_source TEXT")
        con.execute("UPDATE filings SET detail_source = 'csv'")
        con.commit()
    return con
