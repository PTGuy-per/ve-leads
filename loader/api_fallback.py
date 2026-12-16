"""Fallback when a region's weekly file can't be downloaded: fetch that region's recent filings
from the source's public API instead, in small date chunks.

The API has fewer details than the weekly file: no work schedule, location description,
county, "notice of" or prior ASN. Those fill in automatically on the next run where the weekly
file comes through. Filings that came from the API are marked detail_source = 'api'.
Nothing is ever marked missing from an API fetch (it isn't a complete list).
"""
import re
import time
import urllib.error
import urllib.request
from datetime import timedelta

from .common import FILING_COLUMNS, log, today

API_MAP = {   # API field -> our column
    "asn": "asn", "dateEntered": "entered", "receivedDate": "received", "dateCompleted": "completed",
    "expirationDate": "expiration", "statusCode": "status", "nearestCity": "city",
    "nearestState": "state", "structureType": "structure_type", "structureDescription": "structure_name",
    "latitude": "lat", "longitude": "lon", "latLongAccuracy": "survey_accuracy",
    "aglStructureHeight": "agl_proposed", "aglStructureHeightDet": "agl_det",
    "siteElevationProposed": "elevation", "amslOverallHeightProposed": "amsl_proposed",
    "amslOverallHeightDet": "amsl_det", "sponsor": "sponsor", "nearestAirportName": "nearest_airport",
    "distanceFromNearestAirport": "distance_from_airport", "directionFromNearestAirport": "direction_from_airport",
    "recommendedMarkLightType": "marking_lighting", "fccAsrNumber": "fcc_number",
}


def _get(url, src):
    last = None
    for attempt in range(1, src["retries"] + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": src["user_agent"]})
            with urllib.request.urlopen(req, timeout=src["timeout_seconds"]) as r:
                return r.read().decode("utf-8", errors="replace")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last = e
            time.sleep(30 * attempt)
    raise RuntimeError(f"API gave up after {src['retries']} tries ({last})")


def _cases(xml):
    for m in re.finditer(r"<(OECase|NRACase)>(.*?)</\1>", xml, re.S):
        fields = dict(re.findall(r"<(\w+)>([^<]*)</\1>", m.group(2)))
        row = {col: fields.get(k, "").strip() for k, col in API_MAP.items()}
        if not row["asn"]:
            continue
        parts = row["asn"].split("-")
        row.update(case_type=parts[-1], region=parts[1], year=parts[0])
        for k in ("entered", "received", "completed", "expiration"):
            row[k] = row[k][:10]
        yield row


def fill_region(con, region, year, cfg, run_at):
    """Add recent filings for one region from the API. Returns (added, updated)."""
    src, api = cfg["source"], cfg["api_fallback"]
    end = today()
    start = max(end - timedelta(days=api["days"]), end.replace(year=year, month=1, day=1))
    if start.year != year and end.year != year:
        return 0, 0
    added = updated = 0
    for case_type in cfg["leads"]["case_types"]:
        d = start
        while d <= end:
            d2 = min(d + timedelta(days=api["chunk_days"] - 1), end)
            url = api["url"].format(type=case_type, year=year, region=region, start=d.isoformat(), end=d2.isoformat())
            time.sleep(src["pause_seconds"])
            n = 0
            for row in _cases(_get(url, src)):
                n += 1
                old = con.execute("SELECT detail_source FROM filings WHERE asn = ?", (row["asn"],)).fetchone()
                if old is None:
                    cols = [c for c in FILING_COLUMNS if c in row]
                    con.execute(f"INSERT INTO filings ({', '.join(cols)}, detail_source, first_seen, last_seen, last_changed) "
                                f"VALUES ({', '.join('?' * len(cols))}, 'api', ?, ?, ?)",
                                [row[c] for c in cols] + [run_at, run_at, run_at])
                    added += 1
                elif old[0] == "api":
                    # refresh API-sourced rows (status etc.); rows from the weekly file are richer, leave them
                    cols = [c for c in FILING_COLUMNS if c in row and c != "asn"]
                    con.execute(f"UPDATE filings SET {', '.join(c + ' = ?' for c in cols)}, last_seen = ? WHERE asn = ?",
                                [row[c] for c in cols] + [run_at, row["asn"]])
                    updated += 1
            con.commit()
            log().info(f"    API {region} {case_type} {d}..{d2}: {n} filings")
            d = d2 + timedelta(days=1)
    return added, updated
