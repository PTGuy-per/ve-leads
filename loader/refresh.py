"""Download this year's source files and update the database.

The first run and the weekly run are the same: download the whole year's file for each
region, then add new filings, update changed ones, and mark ones that went missing.
Nothing is ever deleted.
"""
import csv
import io
import json
import re
import time
import urllib.error
import urllib.request

from .api_fallback import fill_region
from .common import FILING_COLUMNS, RAW, log, now, settings, today

# Source CSV header -> our column name
CSV_MAP = {
    "STUDY (ASN)": "asn", "PRIOR ASN": "prior_asn", "STATUS": "status",
    "DETERMINATION": "determination", "ENTERED DATE": "entered", "RECEIVED DATE": "received",
    "COMPLETION DATE": "completed", "EXPIRATION DATE": "expiration", "LATITUDE": "lat",
    "LONGITUDE": "lon", "SURVEY_ACCURACY": "survey_accuracy",
    "MARKING LIGHTING TYPE": "marking_lighting", "STRUCTURE NAME": "structure_name",
    "STRUCTURE CITY": "city", "STRUCTURE COUNTY NAME": "county", "STRUCTURE STATE": "state",
    "NEAREST AIRPORT": "nearest_airport", "DISTANCE FROM AIRPORT": "distance_from_airport",
    "DIRECTION FROM AIRPORT": "direction_from_airport", "ON AIRPORT": "on_airport",
    "PROPOSAL DESCRIPTION": "proposal", "LOCATION DESCRIPTION": "location",
    "NOTICE OF": "notice_of", "DURATION": "duration", "DURATION DAYS": "duration_days",
    "DURATION MONTHS": "duration_months", "WORK SCHEDULE BEGINNING DATE": "sched_begin",
    "WORK SCHEDULE ENDING DATE": "sched_end", "DATE BUILT": "date_built",
    "FCC NUMBER": "fcc_number", "STRUCTURE TYPE": "structure_type", "AGL HEIGHT DET": "agl_det",
    "AGL HEIGHT DNE": "agl_dne", "AGL HEIGHT PROPOSED": "agl_proposed", "ELEVATION": "elevation",
    "AMSL HEIGHT DET": "amsl_det", "AMSL HEIGHT DNE": "amsl_dne",
    "AMSL HEIGHT PROPOSED": "amsl_proposed", "REPRESENTATIVE NAME": "representative",
    "SPONSOR NAME": "sponsor", "SIGNATURE CONTROL NUMBER": "signature_control_number",
}
# Changes to these are bookkeeping, not news; they're updated without a change record.
QUIET = {"asn"}
ISO_DATE = re.compile(r"^\d{4}-\d\d-\d\d")
STRUCT_CODE = re.compile(r"^[A-Z0-9_$ /-]+$")


class DownloadError(Exception):
    pass


_fetched = False      # pause between real downloads (not before the first, not for reused files)


def years_to_fetch(cfg):
    t = today()
    ys = [t.year]
    if t.month <= cfg["source"]["previous_year_until_month"]:
        ys.insert(0, t.year - 1)
    return ys


def download(region, year, cfg, redownload=False):
    """Fetch one region/year file into data/raw/<today>/, reusing today's copy if present."""
    src = cfg["source"]
    name = f"Part77{region}{year}List.csv"
    folder = RAW / today().isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    if path.exists() and path.stat().st_size > 0 and not redownload:
        log().info(f"  {name}: already downloaded today, reusing it")
        return path, False
    global _fetched
    if _fetched:
        time.sleep(src["pause_seconds"])
    _fetched = True
    url = src["csv_url"].format(region=region, year=year)
    last = None
    for attempt in range(1, src["retries"] + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": src["user_agent"]})
            with urllib.request.urlopen(req, timeout=src["timeout_seconds"]) as r:
                body = r.read()
            if not body.strip():
                raise DownloadError("empty file")
            path.write_bytes(body)
            log().info(f"  {name}: downloaded {len(body) / 1e6:.1f} MB")
            return path, True
        except (urllib.error.URLError, TimeoutError, DownloadError, OSError) as e:
            last = e
            wait = 30 * attempt
            log().warning(f"  {name}: attempt {attempt} failed ({e}); waiting {wait}s")
            time.sleep(wait)
    raise DownloadError(f"{name}: gave up after {src['retries']} tries ({last})")


def parse(path):
    """Return (rows, data_as_of). Rows are dicts with our column names plus `raw`."""
    text = path.read_bytes().decode("utf-8", errors="replace")
    data_as_of = ""
    for line in reversed(text.splitlines()[-5:]):
        if line.startswith("Data as of"):
            data_as_of = line.replace("Data as of", "").strip()
    # The source writes a quote inside a field as \" (e.g. a height of 231' 8\"). Standard CSV
    # reads that as an unclosed quote, so the rest of the row (and sometimes the next rows) spill
    # into the wrong columns. Rewrite it as the standard "" first. (Line breaks written as \n stay.)
    text = text.replace('\\"', '""')
    rows, problems = [], []
    for r in csv.DictReader(io.StringIO(text)):
        extra = r.get(None)
        short = any(v is None for k, v in r.items() if k)
        r = {(k or "").strip(): (v or "").strip() for k, v in r.items() if k}
        asn = r.get("STUDY (ASN)", "")
        if not asn[:2] == "20":
            continue                          # footer lines
        # Rows that still look wrong are kept as they are, and logged for a later fix
        issue = []
        if extra:
            issue.append(f"{len(extra)} extra column(s)")
        if short:
            issue.append("too few columns")
        if r.get("ENTERED DATE") and not ISO_DATE.match(r.get("ENTERED DATE", "")):
            issue.append("entered date isn't a date")
        st = r.get("STRUCTURE TYPE", "")
        if st and not STRUCT_CODE.match(st):
            issue.append("type code isn't a code")
        if issue:
            problems.append((asn, "; ".join(issue), (st or r.get("ENTERED DATE", ""))[:80]))
        row = {CSV_MAP[k]: v for k, v in r.items() if k in CSV_MAP}
        parts = asn.split("-")
        row["case_type"] = parts[-1] if len(parts) >= 4 else ""
        row["region"] = parts[1] if len(parts) >= 4 else ""
        row["year"] = parts[0]
        row["raw"] = json.dumps(r, ensure_ascii=False)
        rows.append(row)
    return rows, data_as_of, problems


def apply(con, rows, region, year, run_at):
    """Add or update filings from one file. Returns (added, changed, missing)."""
    added = changed = 0
    seen = set()
    cols = FILING_COLUMNS + ["raw"]
    for row in rows:
        asn = row["asn"]
        seen.add(asn)
        old = con.execute("SELECT * FROM filings WHERE asn = ?", (asn,)).fetchone()
        if old is None:
            vals = [row.get(c, "") for c in cols]
            con.execute(
                f"INSERT INTO filings ({', '.join(cols)}, detail_source, first_seen, last_seen, last_changed) "
                f"VALUES ({', '.join('?' * len(cols))}, 'csv', ?, ?, ?)", vals + [run_at, run_at, run_at])
            added += 1
            continue
        diffs = [c for c in FILING_COLUMNS if c not in QUIET and (old[c] or "") != (row.get(c) or "")]
        if diffs:
            for c in diffs:
                con.execute("INSERT INTO filing_changes VALUES (?, ?, ?, ?, ?)",
                            (asn, c, old[c], row.get(c, ""), run_at))
            sets = ", ".join(f"{c} = ?" for c in diffs + ["raw"])
            con.execute(f"UPDATE filings SET {sets}, detail_source = 'csv', last_seen = ?, last_changed = ?, missing_since = NULL WHERE asn = ?",
                        [row.get(c, "") for c in diffs + ["raw"]] + [run_at, run_at, asn])
            changed += 1
        else:
            con.execute("UPDATE filings SET last_seen = ?, detail_source = 'csv', missing_since = NULL WHERE asn = ?", (run_at, asn))
    # Filings of this region/year we had before but that aren't in the file any more:
    # mark them, never delete (a missing row may just be a glitch in one file).
    missing = 0
    for (asn,) in con.execute("SELECT asn FROM filings WHERE region = ? AND year = ? AND missing_since IS NULL",
                              (region, str(year))).fetchall():
        if asn not in seen:
            con.execute("UPDATE filings SET missing_since = ? WHERE asn = ?", (run_at, asn))
            missing += 1
    return added, changed, missing


def refresh(con, redownload=False):
    cfg = settings()
    run_at = now()
    totals = [0, 0, 0]
    ys = years_to_fetch(cfg)
    regions = cfg["source"]["regions"]
    log().info(f"Refreshing {len(regions)} regions for {', '.join(map(str, ys))}")
    failed = []
    fallback = []
    for year in ys:
        for region in regions:
            # A region that fails is skipped: its filings from earlier runs stay in the database
            # untouched (nothing is marked missing), and the other regions carry on.
            try:
                path, _ = download(region, year, cfg, redownload)
            except DownloadError as e:
                log().warning(f"  {region} {year}: weekly file failed ({e}). Earlier data for this region is kept.")
                fallback.append((region, year))
                continue
            rows, as_of, problems = parse(path)
            for asn, issue, sample in problems:
                con.execute("INSERT INTO row_problems VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (path.name, region, year, asn, issue, sample, run_at))
            if problems:
                log().warning(f"  {region} {year}: {len(problems)} row(s) look broken; kept as they are and logged (row_problems)")
            if not rows:
                log().warning(f"  {region} {year}: weekly file had no filings. Earlier data for this region is kept.")
                fallback.append((region, year))
                continue
            a, c, m = apply(con, rows, region, year, run_at)
            con.execute("INSERT INTO downloads VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (path.name, region, year, as_of, len(rows), path.stat().st_size, str(path), run_at))
            con.commit()
            totals = [totals[0] + a, totals[1] + c, totals[2] + m]
            log().info(f"  {region} {year}: {len(rows):,} filings · {a:,} new · {c:,} changed · {m:,} missing · data as of {as_of}")
    for region, year in fallback:
        if not cfg.get("api_fallback", {}).get("enabled"):
            failed.append(f"{region} {year}")
            continue
        log().info(f"  {region} {year}: fetching recent filings from the API instead (fewer details)")
        try:
            a, u = fill_region(con, region, year, cfg, run_at)
            totals[0] += a
            log().info(f"  {region} {year}: {a:,} new and {u:,} refreshed from the API. Schedule and location text "
                       f"fill in when the weekly file comes through.")
            failed.append(f"{region} {year} (API only)")
        except RuntimeError as e:
            log().warning(f"  {region} {year}: API fallback failed too ({e}). SKIPPED.")
            failed.append(f"{region} {year}")
    if fallback and len(fallback) == len(ys) * len(regions) and all("API only" not in f for f in failed):
        raise DownloadError("every download failed; nothing was updated")
    return totals, failed
