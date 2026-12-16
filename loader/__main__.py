"""VE Leads loader. Run from the project folder ("LeadGen tool"):

  python3 -m loader run        download this year's files, update the database, write the lead files
  python3 -m loader refresh    only download and update the database
  python3 -m loader build      only write the lead files from the database
  python3 -m loader publish    only upload the current lead files to the live database (Supabase)
  python3 -m loader backup     only copy the database, downloads and lead files to the backup folder
  python3 -m loader types      only rewrite the type list for the admin "Project types" tab
  python3 -m loader status     show what's in the database and the last runs
  python3 -m loader report     make the weekly report again for the last run (add --to-me to email only the first person)

Options:
  --force        write the lead files even if the safety check says the list shrank a lot
  --redownload   download again even if today's files are already in data/raw/<today>/
  --qa           with publish only: upload to the QA database (keys in .env.qa) instead of live

See loader/RUNBOOK.md for the full guide.
"""
import os
import sys

from .backup import BackupError, backup
from .build import CheckFailed, build, write_type_list
from .publish import PublishError, configured, publish
from .type_sync import pull_choices, push_type_list
from .common import DB_PATH, db, log, now
from .refresh import DownloadError, refresh
from . import report as weekly


def record(con, command, started, result, added=0, changed=0, missing=0, sites=0, notes=""):
    con.execute("INSERT INTO runs (command, started, finished, result, added, changed, missing, sites, notes) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (command, started, now(), result, added, changed, missing, sites, notes))
    con.commit()


def send_report(subject, body, only_first=False):
    """Email the report; a mail problem never fails the run (the report is saved either way)."""
    try:
        weekly.send(subject, body, only_first)
        return 0
    except Exception as e:
        log().error(f"Report not emailed: {e}. It's saved in data/reports/.")
        return 4


def status(con):
    n = con.execute("SELECT count(*) FROM filings").fetchone()[0]
    print(f"Database: {DB_PATH}")
    print(f"Filings: {n:,}")
    for r in con.execute("SELECT region, year, count(*) n, sum(missing_since IS NOT NULL) m FROM filings GROUP BY region, year ORDER BY year, region"):
        print(f"  {r['region']} {r['year']}: {r['n']:,} filings" + (f" ({r['m']} marked missing)" if r["m"] else ""))
    print("Last runs:")
    for r in con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 5"):
        print(f"  {r['started']}  {r['command']:<8} {r['result']:<7} new {r['added']}, changed {r['changed']}, missing {r['missing']}, sites {r['sites']}  {r['notes'] or ''}")


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, force, redl = argv[0], "--force" in argv, "--redownload" in argv
    if "--qa" in argv:
        if cmd != "publish":
            print("--qa only works with publish (python3 -m loader publish --qa).")
            return 2
        os.environ["VE_TARGET"] = "qa"
    con = db()
    if cmd == "status":
        status(con)
        return 0
    if cmd == "types":
        pull_choices()
        write_type_list(con)
        return 0
    if cmd == "backup":
        try:
            backup()
            return 0
        except BackupError as e:
            log().error(f"Backup failed: {e}")
            return 1
    if cmd == "report":
        last = con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT 1").fetchone()
        started, result = (last["started"], last["result"]) if last else (now(), "none")
        failed = [x.strip() for x in (last["notes"] or "").removeprefix("skipped:").split(",") if x.strip()] if last and result == "partial" else []
        subject, body = weekly.make(con, started, result, failed, last["notes"] if last and result == "stopped" else "")
        print(subject + "\n\n" + body)
        return send_report(subject, body, only_first="--to-me" in argv)
    if cmd not in ("run", "refresh", "build", "publish"):
        print(f"Unknown command: {cmd}\n{__doc__}")
        return 2
    started = now()
    log().info(f"=== {cmd} started ===")
    a = c = m = sites = 0
    failed = []
    try:
        if cmd in ("run", "refresh"):
            (a, c, m), failed = refresh(con, redownload=redl)
            log().info(f"Database updated: {a:,} new, {c:,} changed, {m:,} marked missing")
            if failed:
                log().warning(f"Not complete this time: {', '.join(failed)}. Run again after the next weekly update to fill them in.")
        if cmd in ("run", "build"):
            pull_choices()   # choices saved on the admin "Project types" tab (live database)
            sites = build(con, force=force)
        if cmd == "publish" or (cmd == "run" and configured()):
            try:
                publish()
                try:
                    push_type_list()
                except PublishError as e:
                    log().warning(f"Project types: the type list wasn't uploaded ({e}); the admin tab shows last week's")
            except PublishError as e:
                if cmd == "publish":
                    raise
                log().error(f"Upload to the live database failed: {e}")
                log().error("The lead files on this Mac were updated; the live site was not. Fix the problem, then run: python3 -m loader publish")
                failed.append("upload to live database")
        elif cmd == "run":
            log().info("No .env with the database key, so nothing was uploaded (lead files on this Mac are updated).")
        if cmd == "run":
            try:
                backup()
            except (BackupError, OSError) as e:
                log().error(f"Backup failed: {e}. Everything else is done; run: python3 -m loader backup")
                failed.append("backup")
        note = f"skipped: {', '.join(failed)}" if failed else ""
        record(con, cmd, started, "partial" if failed else "ok", a, c, m, sites, note)
        log().info(f"=== {cmd} finished {'but not complete (see above)' if failed else 'OK'} ===")
        if cmd == "run":
            send_report(*weekly.make(con, started, "partial" if failed else "ok", failed))
        return 3 if failed else 0
    except (DownloadError, CheckFailed, PublishError) as e:
        log().error(f"STOPPED: {e}")
        record(con, cmd, started, "stopped", a, c, m, sites, str(e))
        if isinstance(e, PublishError):
            qa = os.environ.get("VE_TARGET") == "qa"
            log().error(f"The {'QA' if qa else 'live'} database was not fully updated. Fix the problem, then run: python3 -m loader publish{' --qa' if qa else ''}")
        else:
            log().error("The lead files were NOT changed. See loader/RUNBOOK.md → 'When a run stops'.")
        if cmd == "run":
            send_report(*weekly.make(con, started, "stopped", failed, str(e)))
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
