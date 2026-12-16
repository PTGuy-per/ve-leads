"""Upload the current sites to the live database (Supabase).

Reads the two lead files the build step just wrote, and replaces the live site list with them:
  sites          customer version (neutral wording, no IDs or source); the "Other" sites only
                 VE staff see are included with staff_only = true (customers never get them)
  site_admin     staff-only details for each site, incl. its real project types (kind, kinds)
  lead_meta      the data date and the list of categories / project types the page shows
  state_volumes  projects per state (for slot counts on the plans page)
Contact emails, companies, notes etc. are never touched.

Needs SUPABASE_URL and SUPABASE_SECRET_KEY in the .env file in the project folder.
The secret key bypasses the database's access rules, so it must never leave this Mac.
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

from .common import ROOT, log, settings
from .company_guess import guess, load_enr

BATCH = 500


class PublishError(Exception):
    pass


def target():
    """'qa' when run with --qa (uploads go to the QA project, keys in .env.qa), else 'live'."""
    return "qa" if os.environ.get("VE_TARGET") == "qa" else "live"


def env(file=None):
    """Settings from .env (live) or .env.qa (QA). The weekly email always uses .env."""
    path = ROOT / (file or (".env.qa" if target() == "qa" else ".env"))
    if not path.exists():
        return {}
    vals = {}
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    return vals


def configured():
    e = env()
    return bool(e.get("SUPABASE_URL") and e.get("SUPABASE_SECRET_KEY"))


def _req(method, path, body=None, prefer=None):
    e = env()
    url = e["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + path
    headers = {"apikey": e["SUPABASE_SECRET_KEY"], "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as err:
        detail = err.read().decode(errors="replace")[:300]
        raise PublishError(f"{method} {path.split('?')[0]} failed ({err.code}): {detail}") from None
    except urllib.error.URLError as err:
        raise PublishError(f"couldn't reach the database ({err.reason})") from None


def _count(table):
    e = env()
    req = urllib.request.Request(e["SUPABASE_URL"].rstrip("/") + f"/rest/v1/{table}?select=id&limit=1",
                                 headers={"apikey": e["SUPABASE_SECRET_KEY"], "Prefer": "count=exact"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return int(r.headers.get("Content-Range", "*/0").split("/")[-1])


def _upsert(table, rows):
    for i in range(0, len(rows), BATCH):
        _req("POST", table, rows[i:i + BATCH], prefer="resolution=merge-duplicates,return=minimal")


def publish():
    if not configured():
        raise PublishError(f"no {'.env.qa' if target() == 'qa' else '.env'} with SUPABASE_URL and SUPABASE_SECRET_KEY in the project folder")
    cfg = settings()
    cust = json.loads((ROOT / cfg["output"]["customer_file"]).read_text())
    adm = json.loads((ROOT / cfg["output"]["admin_file"]).read_text())
    as_of = cust.get("updated")
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    enr = load_enr()   # for the best-guess company name (company_guess.py)

    def site_row(d, staff_only):
        return {
            "id": d["id"], "sub": d.get("sub") or None, "end_date": d.get("end") or None, "name": d.get("name"),
            "type": d.get("type"), "types": d.get("types") or [], "notice": d.get("notice"),
            # Rough schedule, duration and description (loc + prop) are staff only for now (2026-12-17):
            # they go to site_admin, so customers can't read them even through the API
            "dur": None, "sched": None, "lat": d.get("lat"), "lon": d.get("lon"), "st": d.get("st"), "co": d.get("co"),
            "city": d.get("city"), "loc": None, "prop": None, "agl": d.get("agl"),
            "score": d.get("score"), "category": d.get("group"), "status": None,   # status: staff only for now
            "staff_only": staff_only, "data_as_of": as_of, "loaded_at": stamp,
        }
    # Customer sites (neutral wording, category only), then the "Other" sites only VE staff see
    live_ids = {d["id"] for d in cust["leads"]}
    sites = [site_row(d, False) for d in cust["leads"]]
    sites += [site_row({**d, "type": "OTHER", "types": ["OTHER"]}, True) for d in adm["leads"] if d["id"] not in live_ids]
    admin = [{
        "id": d["id"], "asn": d.get("asn"), "asns": d.get("asns") or [], "n": d.get("n"), "src": d.get("src"),
        "src_url": d.get("srcUrl"), "region": d.get("region"), "raw_status": d.get("status"),
        "sponsors": d.get("sponsors") or [], "representatives": d.get("representatives") or [],
        "name_orig": d.get("name"), "loc_orig": d.get("loc"), "prop_orig": d.get("prop"), "codes": d.get("codes") or [],
        "kind": d.get("type"), "kinds": d.get("types") or [], "sched": d.get("sched"), "dur": d.get("dur"),
        **dict(zip(("company_guess", "company_guess_why"), guess(d.get("sponsors"), d.get("representatives"), enr))),
    } for d in adm["leads"]]
    meta = [
        {"key": "customer", "staff_only": False, "loaded_at": stamp,
         "value": {"updated": as_of, "generated_at": cust.get("generated_at"), "kinds": cust.get("kinds") or {}}},
        {"key": "admin", "staff_only": True, "loaded_at": stamp,
         "value": {"updated": adm.get("updated"), "generated_at": adm.get("generated_at"), "kinds": adm.get("kinds") or {}}},
    ]
    counts = Counter(d["st"] for d in cust["leads"] if d.get("st"))
    volumes = [{"st": st, "projects_90d": n, "data_as_of": as_of} for st, n in counts.items()]

    where = "the QA database" if target() == "qa" else "the live database"
    log().info(f"Publishing {len(sites):,} sites to {where} ({env().get('SUPABASE_URL', '?')})…")
    _upsert("sites", sites)
    _upsert("site_admin", admin)
    _upsert("lead_meta", meta)
    # Sites that dropped out of the 90-day list (their staff details go with them; contact emails stay)
    _req("DELETE", "sites?loaded_at=lt." + urllib.parse.quote(stamp), prefer="return=minimal")
    _upsert("state_volumes", volumes)
    _req("DELETE", "state_volumes?st=not.in.(" + ",".join(counts) + ")", prefer="return=minimal")
    n_live = _count("sites")
    if n_live != len(sites):
        log().warning(f"Live database has {n_live:,} sites, expected {len(sites):,}")
    n_staff = sum(1 for x in sites if x["staff_only"])
    log().info(f"Published: {len(sites):,} sites ({len(sites) - n_staff:,} for customers, {n_staff:,} staff only), "
               f"{len(volumes)} states (data as of {as_of})")
    return len(sites)
