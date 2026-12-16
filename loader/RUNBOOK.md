# VE Leads loader: runbook

How to run the data loader, what it does, and what to do when something goes wrong.
Written so someone new can take it over. Background and decisions:
[ve-leads/DATA_SOURCE_NOTES.md](../ve-leads/DATA_SOURCE_NOTES.md).

## What it does, in one paragraph

Once a week, the source publishes one CSV file per region with every filing of the year. The
loader downloads this year's files (9 regions), saves every filing in a small database on this
Mac, and writes the two files the app reads: `ve-leads/leads.json` for customers and
`ve-leads/leads_admin.json` for VE staff. It never deletes anything: not filings, not downloads,
not old lead files.

## One-time setup

Nothing to install. It uses only the Python that comes with macOS developer tools
(Python 3.11 or newer). Check in Terminal:

```bash
python3 --version
```

If that prints 3.11 or higher, you're set. If not, install Python from python.org.

## Running it

Open Terminal and go to the project folder:

```bash
cd "/Users/pavantadikonda/Projects/LeadGen tool"
```

Then run:

```bash
python3 -m loader run
```

- **When:** once a week, on **Sunday or Monday** (the source updates its files on Saturday
  evening). Running it more often does no harm: on the same day it reuses the files it already
  downloaded, and on other days it just finds little new.
- **How long:** a few minutes. It waits 5 seconds between downloads to be gentle on the source.
- **Your Mac** must be on and online while it runs. Nothing else is needed.

Other commands:

| Command | What it does |
| --- | --- |
| `python3 -m loader run` | The normal weekly run: download, update the database, write the lead files |
| `python3 -m loader status` | How many filings are in the database, and the last 5 runs |
| `python3 -m loader build` | Only rewrite the lead files from the database (no downloads) |
| `python3 -m loader refresh` | Only download and update the database (lead files unchanged) |
| `python3 -m loader help` | The list of commands |

## What a good run looks like

```
=== run started ===
Refreshing 9 regions for 2026
  Part77AAL2026List.csv: downloaded 1.2 MB
  AAL 2026: 1,234 filings · 12 new · 30 changed · 0 missing · data as of 12/12/2026 02:33 AM
  … one pair of lines per region …
Database updated: 1,500 new, 800 changed, 0 marked missing
Built 2,345 sites from 4,567 filings (…); data as of 2026-12-12
Wrote ve-leads/leads.json and ve-leads/leads_admin.json; previous versions are in data/archive/
=== run finished OK ===
```

Then open the app (see the main README) and check the "Updated" date in the header.

## Where everything is

All data is under `data/` in the project folder, on this Mac only. It is **not** in Git.

| Path | What |
| --- | --- |
| `data/filings.db` | The database: every filing ever seen, every change to it, every download and run |
| `data/raw/<date>/` | Every downloaded file, exactly as downloaded |
| `data/archive/` | Every previous `leads.json` and `leads_admin.json`, with date and time in the name. `leads-original-sample.json` is the hand-made sample the prototype started with |
| `data/logs/loader.log` | What every run did, line by line |
| `loader/settings.toml` | Settings you can change (regions, which project types count, how sites are grouped, safety check) |

**Backups happen automatically** at the end of every `run`: a compressed copy of the database,
any new downloads and both lead files go to Google Drive, in
`My Drive/VE Leads backups` of the pavan.iiml@gmail.com account (folder set in `settings.toml` →
`[backup]`). Nothing there is ever deleted (about 40 MB per week). To back up by hand:
`python3 -m loader backup`.

**To restore** on a new Mac: copy the latest `filings-….db.gz` from that folder, unzip it, and
save it as `data/filings.db`. Downloads are under `raw/`, old lead files under `leads/`.

## When a run stops

The loader stops instead of writing bad files. **When it stops, the app's files are not
changed**, so customers keep seeing the last good list. A run that skipped some regions ends with
"finished with skipped regions"; the lead files were written from everything that came through. The last lines say why:

| Message | What it means | What to do |
| --- | --- | --- |
| `attempt 1 failed … waiting 30s` | A download failed; it retries 3 times | Nothing, unless it then stops |
| `SKIPPED … gave up after 3 tries` / `SKIPPED (file had no filings)` | One region's file didn't come through (the source sometimes sends an empty file or "service unavailable"). The run carries on with the other regions; that region's earlier data is kept and nothing is marked missing | Run again later the same day: files already downloaded today are reused, so only the skipped regions are fetched again |
| `weekly file failed … fetching recent filings from the API instead` | The region's weekly file didn't come through, so the loader got that region's last 100 days from the public API (about 16 small requests). Those sites have no work schedule or location text yet | Nothing. They fill in on the next run where the weekly file works. The run ends "Not complete this time: … (API only)" as a reminder |
| `every download failed` | The source didn't answer at all (down, or your internet) | Try again in a few hours. If it keeps failing for days, check the source's download page in a browser |
| `New list has N sites, the previous one M` | The new list is much smaller (below 70% of the last one) | Look at the log for a region with few filings. If it's genuinely right (e.g. a quiet holiday period), run `python3 -m loader build --force` |
| `No sites to write` | Nothing matched | Check `settings.toml` wasn't changed by mistake |
| `N row(s) look broken; kept as they are and logged` | Some rows in a weekly file still have the wrong number of columns or a value that isn't a date or type code. They're kept and listed in the `row_problems` table and in the weekly email | Nothing urgent. Fix the reading in `refresh.py` → `parse()` when convenient |
| Python error with "Traceback" | A bug, or the source changed its file layout | Don't retry in a loop. Save the log and get help |

## Weekly email

Every `run` ends with a report: run result per region, leads by group (new this week), and
anything that needs a decision (type codes seen for the first time, "Other" codes, new status
wording, leads joined). It's always saved in `data/reports/`; it's emailed to the people in
`settings.toml` → `[report]` once email is set up. A mail problem never fails the run.

**Set up email (once, about 5 minutes; you do this, never share the password in chat):**
1. The Gmail account must have 2-Step Verification on (myaccount.google.com → Security).
2. Go to myaccount.google.com/apppasswords, create an app password named `VE Leads loader`.
   Google shows 16 letters once.
3. Open `.env` in the project folder and add two lines (no spaces around `=`):
   ```
   SMTP_USER=pavan.iiml@gmail.com
   SMTP_PASSWORD=<the 16 letters, without spaces>
   ```
4. Test, emailing only the first person on the list:
   ```bash
   python3 -m loader report --to-me
   ```
To stop emails, set `email = false` under `[report]`. Later, a business address (and an email
service such as Resend) can replace Gmail; only `.env` and `[report]` change.

## Safety check (why a build can refuse)

Before writing the lead files, the build compares the new customer list with the one already
there. If the new list has **fewer than 70%** of the previous one's leads
(`settings.toml` → `[checks] min_share_of_previous = 0.7`), it **stops and changes nothing**,
because a sudden drop usually means a download went wrong, not that projects vanished. Customers
keep the last good list. If the drop is expected (we changed which types count, as on 2026-12-14
when Kyle's grouping moved poles and power lines to Other), run `python3 -m loader build --force`
once. Every replaced file is also copied to `data/archive/` first.

## Broken source rows

The weekly files write a quote inside text as `\"` (e.g. a height of `231' 8\"`). Standard CSV
reading treats that as an unclosed quote, so the rest of the row (and sometimes whole next rows)
landed in the wrong columns. Since 2026-12-15 `parse()` rewrites it as a standard `""` first. On
the 2026-12-14 files this recovered **151 filings that had been swallowed** and corrected 1,230
(e.g. a 17-story Dallas building that had lost its type). Anything that still looks wrong is
kept, logged in the `row_problems` table and counted in the weekly email.

## Project types and groups

Kyle's grouping (Commercial, Heavy Civil, Renewables) is in `settings.toml` → `[types]`:
`[types.kinds]` lists our project types with their group and label; `[types.codes]` maps each
source type code to one of them. Customers see only the **category**; the specific type is staff-only (it hints at the source). **Any code not listed is "Other"**: kept, visible to staff,
hidden from customers (`show_other_to_customers`). When the weekly email lists a new code, add a
line under `[types.codes]` if it's a lead, and the next run picks it up.

**Easier: the admin page.** Admin → **Project types** lists every code from the last 90 days with
counts and recent examples. Pick a group, or "Other (decided)", and **Save choices**. **+ New type**
adds a project type (name + category, or a new category) that you can then pick for any code.
This works on the hosted site (owners and admins), from anywhere. Since 2026-12-17:
- Each **Save** adds a new row to the database table `type_choices` (every version is kept).
- Before each build, the loader copies the newest choices from the **live** database into
  `loader/type_choices.json` (the old file goes to `data/archive/` first); they take priority over
  `settings.toml`. So a change shows in the leads after the next weekly run (or run `build` + `publish`).
  If the database can't be reached, the loader uses the file as it is and logs a warning.
- Choices saved on **QA** are for testing only; the loader never reads them.
- The list the tab shows is `ve-leads/types_admin.json` (written by every build, or alone with
  `python3 -m loader types`); `publish` uploads it to the `type_list` table. The file itself is
  never uploaded to the site. The **Download raw data** button works only on the loader computer
  (`types_raw.json` is 22 MB and stays on this Mac).

Wind turbines come from two extra downloads (WTE, WTW). Their filings carry no sponsor name, so
turbines **filed the same day within 2 km** of each other become one lead (a wind farm;
`wind_farm_meters`).

## Lead IDs (why they matter)

Each lead (one project site) has a hidden ID like `s-27141e3c8020`. Contact emails and users'
notes are stored against it. The loader remembers which ID each filing belongs to (table
`site_ids` in `data/filings.db`), so a lead keeps its ID for as long as any of its filings is
in the list, even after its oldest filings pass 90 days.

Two rare cases change an ID:
- **Leads joined:** two leads become one (e.g. a new crane filed between them). The older ID
  wins and the log says `Leads joined into s-… : s-…`. If the other ID had a contact email,
  copy it to the surviving lead on the contact page.
- **Lead split:** a lead's filings no longer connect once the linking one ages out. The bigger
  part keeps the ID; the smaller part gets a new one.

In a simulation 45 days ahead, 2,365 of 2,388 leads kept their ID; 191 of those would have lost
it without this (their first filing had aged out).

## Rolling back to an earlier list

If a new list looks wrong in the app:

1. Open `data/archive/` and find the last good pair, e.g. `leads-2026-12-14_101500.json` and
   `leads_admin-2026-12-14_101500.json`.
2. Copy them over `ve-leads/leads.json` and `ve-leads/leads_admin.json` (rename to drop the date).
3. Reload the app.

## How it works (for whoever maintains it)

| File | Job |
| --- | --- |
| `loader/__main__.py` | The commands above; records each run in the database |
| `loader/refresh.py` | Downloads each region's file, compares every filing with the database: new ones added, changed fields saved (old value kept in `filing_changes`), missing ones marked `missing_since` (never deleted) |
| `loader/build.py` | Picks filings, groups them into sites, writes the two files, archives the old ones, runs the safety check |
| `loader/api_fallback.py` | Backup source for a region whose weekly file fails: recent filings from the public API (fewer details), marked `detail_source = 'api'` |
| `loader/report.py` | Weekly report: saved in data/reports/ and emailed (see 'Weekly email') |
| `loader/backup.py` | Copies the database (safely, via SQLite's backup), new downloads and lead files to the backup folder |
| `loader/common.py` | Settings, paths, log, database tables |
| `loader/settings.toml` | All the knobs |
| `loader/tools/csv_freshness_check.sh` | Temporary: the 7-day check of when the source refreshes its file |

**Rules built in (and where they were decided):**
- Never delete: filings, downloads, old lead files (decided 2026-12-14).
- A filing missing from the source file is only marked, never removed.
- Sites: filings join one site if linked by "prior ASN", within 100 m of each other, or same
  sponsor within 3 km (`[sites]` in settings).
- A site's start date is its earliest filing; end date its latest work-schedule end; status is
  the latest filing's (OPEN_QUESTIONS #22).
- Customers see the last 90 days, construction-type projects only (`lead_types`), not
  "Existing" structures (OPEN_QUESTIONS #37), with neutral status wording.
- **The customer file never contains** filing IDs, the source name or link, original status
  wording, sponsor or representative names, or references to the filing in the descriptions
  (e.g. "see ASN 2025-ANE-366-OE" becomes "see an earlier filing"). The admin file keeps them all.
- `contact_email` is filled in by hand (contact page); the loader never overwrites it.

**If the source changes its file layout:** the column names are mapped in `CSV_MAP` at the
top of `refresh.py`. Unknown columns are still kept in each filing's `raw` field.

## Scheduling later

For now it's run by hand. Later it can run on this Mac by itself every Sunday (macOS's
launchd, like the 7-day check), or in the cloud once the app is hosted. Neither is set up yet.
