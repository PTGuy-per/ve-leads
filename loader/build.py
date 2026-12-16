"""Turn filings in the database into the two files the app reads.

  leads.json        customers: one row per site, last 90 days, neutral wording only
                    (no filing IDs, no source name, no original status wording, no people)
  leads_admin.json  VE staff: the same sites plus IDs, source, original status, sponsor names
"""
import hashlib
import json
import math
import re
import shutil
from collections import Counter
from datetime import date, datetime, timedelta

from .common import ARCHIVE, ROOT, added_kinds, log, now, settings, type_choices

# Same groups as STATUS_GROUPS in ve-leads/pricing.js. Keep the two in step.
STATUS_GROUPS = [
    ("Cleared", r"no hazard|^final$|^det-(dnh|dne|ebo)|exceeds but okay"),
    ("Objection raised", r"hazard|^det-(doh|dph)|^nph"),
    ("Closed", r"expired|terminat|withdraw|dismiss|cancel|removed"),
    ("In review", r"stud|evaluat|pending|revision|public comment|^wrk|^evl|^hld"),
]
SOURCE_NAME = "FAA OE/AAA"                     # admin file only
SOURCE_URL = "https://oeaaa.faa.gov/oeaaa/services/case/{asn}"   # admin file only


class CheckFailed(Exception):
    pass


# Filers often mention the filing itself in their text ("see FAA ASN 2025-ANE-366-OE", "7460-1",
# "Part 77"). Those references are removed from the customer file; the admin file keeps the
# original. Words about a real project (e.g. "Construction of an FAA building") are left alone.
SCRUB = [
    (r"\(?\b(?:FAA\s+)?(?:ASNs?|aeronautical study (?:no\.?|number|#)?)\s*[:#]?\s*", " "),
    (r"\b(?:19|20)\d\d-[A-Z]{3}-\d+(?:\s*(?:to|-|–|&|and|,)\s*\d+)*(?:-(?:OE|NRA))?\b\)?", "an earlier filing"),
    (r"\bOE/?AAA\b", ""),
    (r"\b(?:FAA\s+)?(?:form\s+)?7460-?\d?\b", "the filing"),
    (r"\b(?:FAA\s+)?(?:14\s*CFR\s*)?Part\s*77\b", "the rules"),
    (r"\bsee the FAA map\b", "see map"),
    (r"\b(?:the\s+)?FAA\s+(?:map|filing|submission|determination|notice|study)\b", "the filing"),
    (r"\b7460s\b", "filings"),
    (r"\b(?:FCC\s+ASR\s+\d+\s+)", ""),
    (r"\baeronautical stud(?:y|ies)\b", "filing"),
    (r"\ba FAA\b", "an aviation"),
    (r"\bFAA\b", "aviation"),
]


def scrub(text):
    if not text:
        return text
    text = text.replace("\\n", " ").replace("\n", " ")          # filers' line breaks
    for pat, rep in SCRUB:
        text = re.sub(pat, rep, text, flags=re.I)
    text = re.sub(r"(an earlier filing)(\s*,?\s*(and\s+)?an earlier filing)+", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def status_label(raw):
    if not raw:
        return "Not yet available"
    for label, pat in STATUS_GROUPS:
        if re.search(pat, raw, re.I):
            return label
    return "In review"


def as_of_date(con):
    """The source's own 'data as of' date from the latest downloads, else the newest filing."""
    row = con.execute("SELECT data_as_of FROM downloads ORDER BY downloaded_at DESC, rowid DESC LIMIT 1").fetchone()
    if row and row[0]:
        try:
            return datetime.strptime(row[0].split()[0], "%m/%d/%Y").date()
        except ValueError:
            pass
    row = con.execute("SELECT max(entered) FROM filings").fetchone()
    return date.fromisoformat(row[0][:10]) if row and row[0] else date.today()


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def meters(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def group_key(group):
    """"Heavy Civil" -> "HEAVY_CIVIL": the type key customers get (category only)."""
    return re.sub(r"[^A-Z0-9]+", "_", (group or "Other").upper()).strip("_")


def kind_of(code, cfg):
    """Our project type for a source code ('OTHER' if it isn't in Kyle's list)."""
    return cfg["types"]["codes"].get(code or "", "OTHER")


def group_of(kind, cfg):
    return cfg["types"]["kinds"].get(kind, ["Other", "Other"])[0]


def label_of(kind, cfg):
    return cfg["types"]["kinds"].get(kind, ["Other", "Other"])[1]


def candidates(con, cfg, asof):
    L = cfg["leads"]
    since = (asof - timedelta(days=L["lookback_days"])).isoformat()
    out = []
    for r in con.execute("SELECT * FROM filings WHERE entered >= ? ORDER BY entered, asn", (since,)):
        f = dict(r)
        if f["case_type"] not in L["case_types"]:
            continue
        f["kind"] = kind_of(f["structure_type"], cfg)
        if not iso(f["entered"]):
            continue
        if (f["notice_of"] or "") in L["skip_notice_of"]:
            continue
        f["lat"], f["lon"] = num(f["lat"]), num(f["lon"])
        if f["lat"] is None or f["lon"] is None:
            continue
        out.append(f)
    return out


def group(filings, cfg, by_sponsor_too=True):
    """Union-find: prior-ASN links, near each other, or same sponsor and fairly near.
    For "Other" filings (poles, power lines…) the same-sponsor rule is skipped: a utility's
    thousands of poles would otherwise all join into one."""
    S = cfg["sites"]
    parent = list(range(len(filings)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def join(i, j):
        a, b = find(i), find(j)
        if a != b:
            parent[max(a, b)] = min(a, b)

    by_asn = {f["asn"]: i for i, f in enumerate(filings)}
    for i, f in enumerate(filings):
        j = by_asn.get(f["prior_asn"] or "")
        if j is not None:
            join(i, j)
    # near: grid cells about near_meters wide; compare with the 3x3 neighbourhood
    cell = S["near_meters"] / 111000
    grid = {}
    for i, f in enumerate(filings):
        grid.setdefault((int(f["lat"] // cell), int(f["lon"] // cell)), []).append(i)
    for (cy, cx), members in grid.items():
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                for j in grid.get((cy + dy, cx + dx), []):
                    for i in members:
                        if i < j and meters(filings[i], filings[j]) <= S["near_meters"]:
                            join(i, j)
    # same sponsor within same_sponsor_meters
    by_sponsor = {}
    for i, f in enumerate(filings if by_sponsor_too else []):
        key = re.sub(r"[^a-z0-9]", "", (f["sponsor"] or "").lower())
        if key:
            by_sponsor.setdefault(key, []).append(i)
    for members in by_sponsor.values():
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                if meters(filings[i], filings[j]) <= S["same_sponsor_meters"]:
                    join(i, j)
    # wind farms: turbine filings carry no sponsor name, but a farm's turbines are filed together.
    # Join turbines filed on the same day within wind_farm_meters of each other.
    by_day = {}
    for i, f in enumerate(filings):
        if f.get("kind") == "WIND_TURBINE":
            by_day.setdefault(f["entered"][:10], []).append(i)
    wm = S.get("wind_farm_meters", 2000)
    for members in by_day.values():
        for a in range(len(members)):
            for b in range(a + 1, len(members)):
                i, j = members[a], members[b]
                if meters(filings[i], filings[j]) <= wm:
                    join(i, j)
    sites = {}
    for i in range(len(filings)):
        sites.setdefault(find(i), []).append(filings[i])
    return list(sites.values())


ISO = re.compile(r"^\d{4}-\d{2}-\d{2}")


def iso(v):
    """The date part of a value if it really is a date, else '' (some source rows are garbled)."""
    return v[:10] if v and ISO.match(v) else ""


def first(fs, key):
    return next((f[key] for f in fs if f.get(key)), "")


def duration_text(begin, end):
    if not begin or not end:
        return ""
    d0, d1 = date.fromisoformat(begin[:10]), date.fromisoformat(end[:10])
    months = (d1.year - d0.year) * 12 + d1.month - d0.month
    if d1.day < d0.day:
        months -= 1
    anchor_m = d0.month - 1 + months
    anchor = date(d0.year + anchor_m // 12, anchor_m % 12 + 1, min(d0.day, 28))
    days = max(0, (d1 - anchor).days)
    return f"{months} mo, {days} days" if months else f"{days} days"


def new_site_id(asn):
    return "s-" + hashlib.sha1(asn.encode()).hexdigest()[:12]


LAST_MERGES = []   # (kept ID, [joined IDs]) from the last build, for the weekly report


def assign_ids(con, sites, run_at):
    """Give each lead a lasting ID. A lead keeps its ID as long as any of its filings was in it
    before, even after older filings age out of the 90-day window (contact emails and notes are
    stored against this ID). Remembered in the site_ids table: filing -> lead ID."""
    con.execute("CREATE TABLE IF NOT EXISTS site_ids (asn TEXT PRIMARY KEY, site_id TEXT NOT NULL, assigned TEXT)")
    known = dict(con.execute("SELECT asn, site_id FROM site_ids").fetchall())
    first_seen = dict(con.execute("SELECT site_id, min(assigned) FROM site_ids GROUP BY site_id").fetchall())
    used, ids, merged = set(), [], []
    # Bigger leads choose first, so if a lead splits, the larger part keeps the old ID
    for idx in sorted(range(len(sites)), key=lambda i: -len(sites[i])):
        fs = sites[idx]
        old = {known[f["asn"]] for f in fs if f["asn"] in known} - used
        if old:
            sid = min(old, key=lambda x: (first_seen.get(x) or "", x))      # the oldest ID wins
            if len(old) > 1:
                merged.append((sid, sorted(old - {sid})))
        else:
            sid = new_site_id(min(fs, key=lambda f: (f["entered"] or "", f["asn"]))["asn"])
            while sid in used:                                              # very unlikely clash
                sid = new_site_id(sid)
        used.add(sid)
        ids.append((idx, sid))
        for f in fs:
            if f["asn"] not in known:
                con.execute("INSERT INTO site_ids VALUES (?, ?, ?)", (f["asn"], sid, run_at))
            elif known[f["asn"]] != sid:
                con.execute("UPDATE site_ids SET site_id = ? WHERE asn = ?", (sid, f["asn"]))
    con.commit()
    LAST_MERGES[:] = merged
    for sid, gone in merged:
        log().warning(f"Leads joined into {sid}: {', '.join(gone)}. Any contact email or notes on those IDs "
                      f"should be moved to {sid} (see RUNBOOK 'Leads joined').")
    out = [None] * len(sites)
    for idx, sid in ids:
        out[idx] = sid
    return out


def site_record(fs, asof, site_id, cfg):
    fs = sorted(fs, key=lambda f: (f["entered"] or "", f["asn"]))
    latest = max(fs, key=lambda f: (f["entered"] or "", f["asn"]))
    codes = [t for t, _ in Counter(f["structure_type"] for f in fs if f["structure_type"]).most_common()]
    kinds = [k for k, _ in Counter(f["kind"] for f in fs).most_common()]
    kinds = [k for k in kinds if k != "OTHER"] + (["OTHER"] if "OTHER" in kinds else [])   # Other last
    begins = sorted(iso(f["sched_begin"]) for f in fs if iso(f["sched_begin"]))
    ends = sorted(iso(f["sched_end"]) for f in fs if iso(f["sched_end"]))
    begin, end = (begins[0] if begins else ""), (ends[-1] if ends else "")
    perm = any((f["duration"] or "").lower() == "permanent" for f in fs)
    agl = max([v for f in fs for v in (num(f["agl_proposed"]), num(f["agl_det"])) if v is not None] or [0])
    sub = fs[0]["entered"][:10]
    age = (asof - date.fromisoformat(sub)).days
    big = any(k in ("TOWER_CRANE", "HIGH_RISE") for k in kinds)
    upcoming = bool(begin) and begin >= asof.isoformat()
    score = round(agl / 100 + 3 * max(0, 1 - age / 90) + (2 if big else 0) + min(len(fs), 10) * 0.2 + (1 if upcoming else 0), 2)
    customer = {
        # Opaque, lasting ID (see assign_ids); doesn't reveal the filing it came from
        "id": site_id,
        "sub": sub,
        "end": end,
        "name": scrub(first(fs, "structure_name") or first(fs, "city")),
        "type": kinds[0],                         # our project type (Kyle's list), e.g. TOWER_CRANE
        "types": kinds,
        "group": group_of(kinds[0], cfg),         # Commercial / Heavy Civil / Renewables / Other
        "notice": first(fs, "notice_of"),
        "dur": "Permanent" if perm and not begin else duration_text(begin, end),
        "sched": f"{begin} to {end}" if begin and end else "",
        "lat": round(sum(f["lat"] for f in fs) / len(fs), 6),
        "lon": round(sum(f["lon"] for f in fs) / len(fs), 6),
        "st": first(fs, "state"),
        "co": first(fs, "county"),
        "city": first(fs, "city"),
        "loc": scrub(first(fs, "location")),
        "prop": scrub(first(fs, "proposal")),
        "agl": int(agl),
        "score": score,
    }
    # Status isn't shown to customers for now (OPEN_QUESTIONS #22); admins get it below
    admin = dict(customer, **{
        "status": latest["status"],                  # original wording; the app shows the group
        "codes": codes,                              # source type codes
        "src": SOURCE_NAME,
        "asn": latest["asn"],
        "asns": [f["asn"] for f in fs],
        "n": len(fs),
        "region": latest["region"],
        "srcUrl": SOURCE_URL.format(asn=latest["asn"]),
        "name": first(fs, "structure_name") or first(fs, "city"),   # original wording
        "loc": first(fs, "location"),
        "prop": first(fs, "proposal"),
        "sponsors": sorted({f["sponsor"] for f in fs if f["sponsor"]}),
        "representatives": sorted({f["representative"] for f in fs if f["representative"]}),
        "contact_email": first(fs, "contact_email"),
    })
    return customer, admin


def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    tmp.replace(path)


def build(con, force=False):
    cfg = settings()
    asof = as_of_date(con)
    window_start = (asof - timedelta(days=cfg["leads"]["window_days"])).isoformat()
    fs = candidates(con, cfg, asof)
    # Leads (Kyle's types) and "Other" filings are grouped separately, so poles or power lines
    # never join two building sites together
    lead_fs = [f for f in fs if f["kind"] != "OTHER"]
    other_fs = [f for f in fs if f["kind"] == "OTHER"]
    sites = group(lead_fs, cfg) + group(other_fs, cfg, by_sponsor_too=False)
    sites = [s for s in sites if min(f["entered"][:10] for f in s) >= window_start]
    ids = assign_ids(con, sites, now())
    pairs = sorted((site_record(s, asof, sid, cfg) for s, sid in zip(sites, ids)), key=lambda p: -p[0]["score"])
    show_other = cfg["types"].get("show_other_to_customers", False)
    # Customers see the category only (Commercial / Heavy Civil / Renewables): the specific
    # project type (e.g. tower crane) would hint at where the data comes from. Staff keep both.
    customers = [dict(p[0], type=group_key(p[0]["group"]),
                      types=list(dict.fromkeys(group_key(group_of(k, cfg)) for k in p[0]["types"])))
                 for p in pairs if show_other or p[0]["group"] != "Other"]
    admins = [p[1] for p in pairs]
    log().info(f"Built {len(customers):,} customer sites ({len(admins) - len(customers):,} more 'Other' for staff only) from {sum(len(s) for s in sites):,} filings "
               f"({len(fs):,} candidate filings since {(asof - timedelta(days=cfg['leads']['lookback_days'])).isoformat()}); data as of {asof}")

    out_c, out_a = ROOT / cfg["output"]["customer_file"], ROOT / cfg["output"]["admin_file"]
    # Safety check: don't replace a good list with a much smaller one
    if out_c.exists() and not force:
        try:
            prev = json.loads(out_c.read_text())
        except ValueError:
            prev = None
        if isinstance(prev, dict) and prev.get("generated_by") == "loader":
            n_prev = len(prev.get("leads", []))
            if n_prev and len(customers) < cfg["checks"]["min_share_of_previous"] * n_prev:
                raise CheckFailed(f"New list has {len(customers):,} sites, the previous one {n_prev:,}. "
                                  f"Not replacing it. Check the log; run with --force if this is expected.")
    if not customers:
        raise CheckFailed("No sites to write. Not replacing the current files.")

    # Keep every previous version
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    for p in (out_c, out_a):
        if p.exists():
            shutil.copy2(p, ARCHIVE / f"{p.stem}-{stamp}.json")
    meta = {"updated": asof.isoformat(), "generated_by": "loader", "generated_at": now(),
            # our project types: key -> [group, label]; the app builds its type list and filters from this
            "kinds": dict(cfg["types"]["kinds"], OTHER=["Other", "Other"])}
    groups = list(dict.fromkeys(g for g, _ in cfg["types"]["kinds"].values())) + (["Other"] if show_other else [])
    write_json(out_c, dict(meta, kinds={group_key(g): [g, g] for g in groups}, leads=customers))
    write_json(out_a, dict(meta, leads=admins))
    log().info(f"Wrote {out_c.relative_to(ROOT)} and {out_a.relative_to(ROOT)}; previous versions are in data/archive/")
    write_type_list(con, cfg)
    return len(customers)


def write_type_list(con, cfg=None):
    """Staff-only list of every source type code in the lead window, for the admin "Project types" tab.
    Written to ve-leads/types_admin.json (never uploaded to the site)."""
    cfg = cfg or settings()
    asof = as_of_date(con)
    win = (asof - timedelta(days=cfg["leads"]["window_days"])).isoformat()
    mapped, chosen = cfg["types"]["codes"], type_choices()
    rows = []
    for code, n, total in con.execute(
            "SELECT structure_type, sum(entered >= ?), count(*) FROM filings WHERE structure_type GLOB '[A-Z]*' "
            "GROUP BY 1 HAVING sum(entered >= ?) > 0 ORDER BY 2 DESC", (win, win)):
        ex = [dict(name=r[0], text=(r[1] or "")[:160], state=r[2]) for r in con.execute(
            "SELECT structure_name, proposal, state FROM filings WHERE structure_type = ? AND entered >= ? "
            "ORDER BY entered DESC LIMIT 3", (code, win))]
        kind = mapped.get(code, "OTHER")
        rows.append(dict(code=code, recent=n, total=total, kind=kind,
                         decided=code in mapped or chosen.get(code) == "OTHER",
                         by=("admin page" if code in chosen else "settings.toml") if (code in mapped or code in chosen) else "",
                         examples=ex))
    path = ROOT / "ve-leads" / "types_admin.json"
    write_json(path, {"updated": asof.isoformat(), "window_days": cfg["leads"]["window_days"],
                      "kinds": dict(cfg["types"]["kinds"]), "added_kinds": sorted(added_kinds()), "codes": rows})
    log().info(f"Wrote {path.relative_to(ROOT)} ({len(rows)} type codes; {sum(not r['decided'] for r in rows)} not decided)")
    # Raw filings behind those codes, for the "Download raw data" button (staff only, never
    # uploaded): every column of the original weekly file, plus when we saw each filing.
    from .refresh import CSV_MAP
    src_cols = list(CSV_MAP)                       # the source file's own column names, in its order
    ours = {v: k for k, v in CSV_MAP.items()}      # our field -> source column (for API-filled rows)
    extra = ["First seen by us", "Last seen in source", "Missing from source since", "Details from"]
    picked = []
    for r in con.execute("SELECT * FROM filings WHERE entered >= ? AND structure_type GLOB '[A-Z]*' "
                         "ORDER BY structure_type, entered DESC", (win,)):
        try:
            raw = json.loads(r["raw"]) if r["raw"] else {}
        except ValueError:
            raw = {}
        if not raw:                                # filled from the API: use our copy of each field
            raw = {ours[k]: r[k] for k in r.keys() if k in ours}
        for k in raw:                              # columns we don't map (e.g. FREQUENCY_JSON) too
            if k not in src_cols:
                src_cols.append(k)
        picked.append((raw, [r["first_seen"], r["last_seen"], r["missing_since"],
                             "weekly file" if r["detail_source"] == "csv" else "API (fewer details)"]))
    rows_out = [[raw.get(c, "") for c in src_cols] + tail for raw, tail in picked]
    raw_path = ROOT / "ve-leads" / "types_raw.json"
    write_json(raw_path, {"updated": asof.isoformat(), "since": win, "columns": src_cols + extra,
                          "code_col": src_cols.index("STRUCTURE TYPE"), "rows": rows_out})
    log().info(f"Wrote {raw_path.relative_to(ROOT)} ({len(rows_out):,} filings since {win}, {len(src_cols + extra)} columns)")
    return path
