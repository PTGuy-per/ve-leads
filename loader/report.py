"""Weekly report: what came in and anything that needs a person's attention.

Made at the end of every `run` (also when a run stops), saved in data/reports/, and emailed to
the people in settings.toml → [report] when email is set up (see RUNBOOK "Weekly email").
Internal only: it names the data source freely.

Sections:
  1. Run result: downloads per region, anything skipped, upload and backup.
  2. Leads: how many customers see now, new this week by group, change since the last report.
  3. Needs a decision: source type codes seen for the first time; "Other" codes in the window
     (not in Kyle's list); status wording never seen before; leads joined (contact emails to move).
  4. Data quality: garbled rows, filings without a location, source rows that still look broken.
"""
import json
import re
import os
import smtplib
import ssl
from collections import Counter
from datetime import date, timedelta
from email.message import EmailMessage
from email.utils import formataddr
from html import escape

from .build import LAST_MERGES, status_label, STATUS_GROUPS
from .common import DATA, ROOT, log, now, settings, type_choices
from .publish import env as read_env

REPORTS = DATA / "reports"
SNAPSHOT = REPORTS / "last_report_leads.json"


def _seen(con, kind, values, stamp):
    """Values not seen before (and remember them). First time: records all, flags none."""
    con.execute("CREATE TABLE IF NOT EXISTS seen_values (kind TEXT, value TEXT, first_seen TEXT, PRIMARY KEY (kind, value))")
    known = {r[0] for r in con.execute("SELECT value FROM seen_values WHERE kind = ?", (kind,))}
    baseline = not known
    new = sorted(v for v in values if v not in known)
    con.executemany("INSERT INTO seen_values VALUES (?, ?, ?)", [(kind, v, stamp) for v in new])
    con.commit()
    return [] if baseline else new, baseline


def make(con, started, result, failed, error=""):
    cfg = settings()
    stamp = now()
    codes_map = cfg["types"]["codes"]
    lines, flags = [], []

    # 1. run result
    lines.append(f"Run started {started}, result: {result.upper()}")
    if error:
        lines.append(f"  STOPPED: {error}")
        flags.append("The run stopped (see above)")
    for r in con.execute("SELECT region, year, rows, data_as_of FROM downloads WHERE downloaded_at >= ? ORDER BY region", (started,)):
        lines.append(f"  {r['region']} {r['year']}: {r['rows']:,} filings in the file (data as of {r['data_as_of']})")
    for f in failed:
        lines.append(f"  Not complete: {f}")
    if failed:
        flags.append("Not complete: " + ", ".join(failed))
    added = con.execute("SELECT count(*) FROM filings WHERE first_seen >= ?", (started,)).fetchone()[0]
    changed = con.execute("SELECT count(DISTINCT asn) FROM filing_changes WHERE seen_at >= ?", (started,)).fetchone()[0]
    missing = con.execute("SELECT count(*) FROM filings WHERE missing_since >= ?", (started,)).fetchone()[0]
    lines.append(f"  Filings: {added:,} new" + (f", {changed:,} changed") +
                 f", {missing:,} no longer in the source file (kept, marked missing)")

    # 2. leads
    cust_path = ROOT / cfg["output"]["customer_file"]
    lines.append("")
    if cust_path.exists():
        cust = json.loads(cust_path.read_text())
        leads = cust["leads"]
        prev = set(json.loads(SNAPSHOT.read_text())) if SNAPSHOT.exists() else None
        lines.append(f"Leads customers see now: {len(leads):,} (data as of {cust.get('updated')})")
        for g, n in Counter(d["group"] for d in leads).most_common():
            lines.append(f"  {g}: {n:,}")
        if prev is not None:
            ids = {d["id"] for d in leads}
            new = [d for d in leads if d["id"] not in prev]
            lines.append(f"  New since the last report: {len(new):,}; dropped off (older than the window): {len(prev - ids):,}")
            for g, n in Counter(d["group"] for d in new).most_common():
                lines.append(f"    new {g}: {n:,}")
        else:
            lines.append("  (First report: next week's will show what's new.)")
        if result != "stopped":
            REPORTS.mkdir(parents=True, exist_ok=True)
            SNAPSHOT.write_text(json.dumps(sorted(d["id"] for d in leads)))

    # 3. needs a decision
    lines.append("")
    lines.append("Needs a decision")
    all_codes = [r[0] for r in con.execute("SELECT DISTINCT structure_type FROM filings WHERE structure_type <> ''")]
    new_codes, base1 = _seen(con, "structure_type", all_codes, stamp)
    all_status = [r[0] for r in con.execute("SELECT DISTINCT status FROM filings WHERE status <> ''")]
    new_status, base2 = _seen(con, "status", all_status, stamp)
    if base1 or base2:
        lines.append("  (First report: today's type codes and status wordings are recorded as known.)")
    if new_codes:
        flags.append(f"{len(new_codes)} new type code(s)")
        lines.append("  Type codes seen for the first time (now shown as 'Other'; add to settings.toml [types.codes] if they're leads):")
        for c in new_codes:
            n = con.execute("SELECT count(*) FROM filings WHERE structure_type = ?", (c,)).fetchone()[0]
            lines.append(f"    {c}: {n:,} filing(s)" + ("  (already mapped)" if c in codes_map else ""))
    win = (date.today() - timedelta(days=cfg["leads"]["window_days"])).isoformat()
    decided = type_choices()
    other = [(r[0] or "(blank)", r[1]) for r in con.execute(
        "SELECT structure_type, count(*) FROM filings WHERE entered >= ? GROUP BY 1 ORDER BY 2 DESC", (win,))
        if (r[0] or "") not in codes_map and decided.get(r[0] or "") != "OTHER"]
    lines.append(f"  'Other' type codes not decided yet, last {cfg['leads']['window_days']} days (staff only; top 12 of {len(other)}; "
                 "group them on the admin page, Project types tab):")
    for c, n in other[:12]:
        lines.append(f"    {c}: {n:,}")
    unknown = [s for s in all_status if not any(re.search(pat, s, re.I) for _, pat in STATUS_GROUPS)]
    if new_status:
        flags.append(f"{len(new_status)} new status wording(s)")
        lines.append("  Status wording seen for the first time: " + "; ".join(
            f"{s} -> {status_label(s)}" for s in new_status))
    if unknown:
        lines.append("  Status wording that matches no group (shown as 'In review'): " + "; ".join(sorted(unknown)[:10]))
    if LAST_MERGES:
        flags.append(f"{len(LAST_MERGES)} lead(s) joined")
        lines.append("  Leads joined (move any contact email from the old ID to the kept one):")
        for kept, gone in LAST_MERGES:
            lines.append(f"    kept {kept}; joined in {', '.join(gone)}")
    if not (new_codes or new_status or LAST_MERGES):
        lines.append("  Nothing new to decide this week.")

    # 4. data quality
    lines.append("")
    lines.append("Data quality (new filings this run)")
    bad_date = con.execute("SELECT count(*) FROM filings WHERE first_seen >= ? AND entered NOT GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*'", (started,)).fetchone()[0]
    no_loc = con.execute("SELECT count(*) FROM filings WHERE first_seen >= ? AND (lat IS NULL OR lat = '' OR lon IS NULL OR lon = '')", (started,)).fetchone()[0]
    lines.append(f"  Garbled rows (no usable date, skipped): {bad_date:,}")
    lines.append(f"  No location (skipped): {no_loc:,}")
    probs = con.execute("SELECT region, problem, count(*), group_concat(asn, ', ') FROM row_problems WHERE seen_at >= ? "
                        "GROUP BY 1, 2 ORDER BY 3 DESC", (started,)).fetchall()
    if probs:
        flags.append(f"{sum(r[2] for r in probs)} broken source row(s)")
        lines.append("  Source rows that still look broken (kept as they are; table row_problems):")
        for region, problem, n, asns in probs:
            lines.append(f"    {region}: {n} x {problem} (e.g. {', '.join(asns.split(', ')[:3])})")
    else:
        lines.append("  Broken source rows: 0")

    subject = f"VE Leads weekly run {date.today().isoformat()}: {result.upper()}" + (f" - check: {'; '.join(flags)}" if flags else "")
    body = "\n".join(lines) + "\n\n(Sent by the VE Leads loader. Full log: data/logs/loader.log on the loader Mac.)\n"
    REPORTS.mkdir(parents=True, exist_ok=True)
    path = REPORTS / f"report-{stamp.replace(':', '').replace(' ', '_')}.txt"
    path.write_text(subject + "\n\n" + body)
    log().info(f"Report saved: {path.relative_to(ROOT)}")
    return subject, body


def send(subject, body, only_first=False):
    """Email the report. Needs SMTP_USER and SMTP_PASSWORD in .env (a Gmail app password)."""
    cfg = settings().get("report", {})
    env = read_env(".env")   # always the live settings (QA has no mail settings)
    user, pw = env.get("SMTP_USER"), env.get("SMTP_PASSWORD")
    to = cfg.get("recipients", [])[:1] if only_first else cfg.get("recipients", [])
    if not (cfg.get("email") and user and pw and to):
        log().info("Report not emailed (email isn't set up: see RUNBOOK 'Weekly email'). It's saved in data/reports/.")
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, formataddr(("VE Leads", user)), ", ".join(to)
    msg.set_content(body)
    msg.add_alternative(f"<pre style='font:13px/1.45 Menlo,Consolas,monospace'>{escape(body)}</pre>", subtype="html")
    with smtplib.SMTP(cfg.get("smtp_host", "smtp.gmail.com"), cfg.get("smtp_port", 587), timeout=60) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(user, pw)
        s.send_message(msg)
    log().info(f"Report emailed to {', '.join(to)}")
    return True
