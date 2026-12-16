# FAA data source: findings (2026-12-14)

How VE Leads should get FAA OE/AAA filings, what the FAA allows, and how often to refresh.
Not legal advice; see "Open points" for what to confirm.

## 1. The FAA offers official ways to get the data

We don't need to scrape web pages. The OE/AAA site has a **Download** page
(oeaaa.faa.gov → Download) with three tabs:

| Option | What it gives | Refresh | Best for |
| --- | --- | --- | --- |
| **Download Case Info** | One CSV per FAA region and year (Part 77 cases: OE and NRA) | Weekly, Saturday evenings | First load of history; weekly safety check |
| **Download Correspondence** | Letters/determinations | Not checked yet | Probably not needed |
| **Web Services** (public API) | XML, no login. Case by ASN; cases by date range, state, region, status | Live | Daily updates |

The page says it is "intended for developers, organizations, and individuals" and that FAA
makes the data available "so that it can easily be taken into the public and private sectors
through your own applications". The API guide (`External Web Services Guide V_2026-MAY.pdf`
in the Lead Generator Drive folder) says the services are for "computer-to-computer receipt".

## 2. Rules we found

- **API guide, Best Practices:** break large requests into several smaller calls; each query
  returns **at most 8,000 rows**.
- **Download page disclaimer:** data is "as is", may be incomplete, no promise it's always available.
- **FAA disclaimer statement:** "Unauthorized or improper use of this system is prohibited";
  traffic "may be … monitored, recorded".
- **FAA privacy policy:** the site logs IP address, browser, date/time and pages visited for
  every visitor. "Tampering" with the site is illegal (Computer Fraud and Abuse Act).
- **No robots.txt** on oeaaa.faa.gov, so the site states no limits for automated tools.
- We found **no rule against commercial reuse** of the public data. US federal government data
  is generally not copyrighted. Worth a short confirmation (see Open points).

What this means for us: using the official download and public API, at a gentle pace, within
the 8,000-row limit, is the intended use. Hammering the site, using the login-only services,
or hiding who we are would be "improper use".

## 3. Can the FAA tell we're pulling data automatically?

Yes, if they look, wherever it runs (your Mac or a cloud server). Every request carries your
internet address and a "user agent" naming the program, and the FAA logs both. A script making
hundreds of requests looks different from a person clicking.

That's fine, because the API exists for programs. We should **not** try to hide it. Instead:

- Name the program honestly in the user agent (e.g. `VE-Leads/1.0` plus a contact address for
  the business, not a personal one).
- Pause between requests (a few seconds) and run at night (US time).
- Keep each request small (one state, a few days), well under 8,000 rows.
- Stop and alert us on repeated errors instead of retrying in a loop.

## 4. Incremental updates work (tested)

Two small test calls on 2026-12-14:

| Call | Result |
| --- | --- |
| `/caseList/OE/2026?state=RI&dateEnteredStart=2026-12-01&dateEnteredEnd=2026-12-13` | 103 filings, 100 KB, 2 s. Only filings **entered** in those dates |
| `/caseList/date/OE?start=2026-12-10&end=2026-12-11` | 540 filings, 650 KB, 5 s. Filings the FAA **made a decision on** in those dates (status DET), including older filings |

So each day we can ask for:
1. **New filings:** entered in the last few days, state by state. We re-ask for a few days back
   each time, because the newest filings appeared about 5 days after entry (latest entered date
   2026-12-09 on 2026-12-14).
2. **Status changes:** filings decided in the last few days, to update their status.

About 50 states × 1 small call + 1 decisions call ≈ **50–60 requests a day**, spread over
~5 minutes. That's light.

**Gaps the API doesn't cover:**
- **Withdrawn or removed filings** (#27): no "changed since" list for these. **Decision
  (2026-12-14): never delete a filing because it's missing from a download**; a missed row in one
  refresh would wrongly drop a real lead. Keep every filing we've seen. If it's missing from
  several weekly downloads in a row, flag it as "not seen since <date>" for review, but keep it.
- **Field gaps:** some details in the current `leads.json` (work schedule, location description)
  may only be in the single-case call (`/case/{asn}`). To check in the first scraper.

## 5. History we already have

The project has one data file: `ve-leads/leads.json`, **984 sites submitted 2026-10-18 to
2026-11-13** (27 days). The other files in the Lead Generator folder are a UI mockup, an example
UI PDF, instructions and an older zip, not filing data.

That's enough to compare against, but for history (12 months, for slot rules and seasonality)
the weekly CSV download is the better source: one file per region per year, 9–11 regions.

## 6. Recommended setup

**Where it runs:** on Pavan's Mac to start (agreed 2026-12-14); move to a scheduled cloud job later.
**Maintenance:** Pavan for now, possibly handed over later, so the code and a runbook (how to
run, what each step does, what to do when it fails) are documented as we build.

1. **First load:** download the **2026** CSVs for all regions (11 files, once). 2025 is an open
   question for Kyle (OPEN_QUESTIONS #33).
2. **Daily (night):** API calls for new filings and status changes (section 4).
3. **Weekly (Sunday, after the Saturday refresh):** download the current year's CSVs and compare,
   to catch anything daily missed and spot removed filings.
4. **Check against `leads.json`:** the first build should reproduce the current 984 sites for
   those dates. That's our test that crane-to-site merging works.

Refresh frequency: **daily is possible and light**, so no need to fall back to weekly.

## Loader build steps (agreed 2026-12-14)

All filings live in one local database file (SQLite, `data/filings.db`), not in separate JSON
files. Every script reads and writes that database; `leads.json` is only the output the app reads.

| # | Script | Runs | What it does |
| --- | --- | --- | --- |
| 0 | Setup | Once | Folder layout, settings, log file, runbook |
| 1 | `initial_load` | Once | Downloads the 2026 CSV for each FAA region and saves every filing |
| 2 | `daily_new` | Daily | Asks the API for filings entered in the last 7 days, state by state; adds new ones, updates known ones |
| 3 | `daily_status` | Daily | Asks the API for filings decided in the last 7 days; updates their status and keeps the old status in a history table |
| 4 | `weekly_check` | Sundays | Downloads this year's CSVs again; adds anything daily missed; marks filings missing several weeks as "not seen since"; **never deletes** |
| 5 | `build_leads` | After 2–4 | Groups filings into sites, works out start/end dates, keeps the last 90 days, writes a new `leads.json` |
| 6 | Checks | Every run | Stops and reports instead of writing a bad file (e.g. far fewer sites than yesterday, repeated FAA errors) |

**Step 2 details (2026-12-14 discussion):**
- Uses the FAA's public API (official web service), not page scraping.
- One call per FAA region (not per state): 9 regions, OE cases, entered in the last 7 days.
  Each answer is far below the 8,000-row limit. Wind-turbine groups (WTE/WTW) skipped unless
  we want turbine leads.
- Overlap: every filing has a unique ASN. New ASN → added. Known ASN → compared field by field;
  only real changes are saved, and logged. Nothing is duplicated, so re-reading 7 days is safe.
- **Tested:** neither the list nor the single-case API (`/case/{asn}`) returns the work schedule or
  the site address. Source still open (OPEN_QUESTIONS #36): weekly CSV, the case web page
  (scraping), or working them out (reverse geocoding).

**Step 3 decision (proposed):** drop the daily status call. The weekly CSV (step 4) carries the
current status of every filing, so status is refreshed weekly at no extra cost. (If daily status
were wanted, it's 1 call for the whole country.) In Jan–Mar, the weekly check also downloads the
previous year's CSVs, because the last 90 days then include last year's filings.

**User agent:** `VE-Leads/1.0`, plus a business contact email if Pavan provides one (not personal).

One command (`run_daily`) runs 2, 5 and 6 in order; `run_weekly` runs 4, 5 and 6.
Started by hand at first; can be scheduled on the Mac later (runs only while it's on and awake).

**Old `leads.json` files:** before writing a new one, the current files are copied to
`data/archive/` with date and time in the name. **All are kept** (nothing is deleted, decided
2026-12-14). Downloads are kept too, in `data/raw/<date>/`. Data files are not committed to Git.

**As built (2026-12-14):** one command, `python3 -m loader run`, does the download (whole year's
files), database update and both lead files; first run and weekly run are the same. How to run
it: [loader/RUNBOOK.md](../loader/RUNBOOK.md).

## Open points

- [ ] **Terms:** whether to email the OE/AAA team. Moved to the Kyle meeting (OPEN_QUESTIONS #31);
      Pavan's suggestion is not to ask.
- [ ] **For Kyle:** is "entered date" the same as "submitted date"? (OPEN_QUESTIONS #32)
- [ ] Does the Download page ask for an email for any download? The API calls we tested didn't.
- [ ] Check which fields come from the CSV vs the API list vs the single-case call.
- [ ] Download Correspondence tab: check if anything useful.

## The weekly CSV (checked 2026-12-14)

Downloaded one file to check: New England (ANE), 2026.
- **Link:** `https://oeaaa.faa.gov/oeaaa/oe3a-external-api/downloadArchives.do?fname=Part77<REGION><YEAR>List.gzip`
  (e.g. `Part77ANE2026List.gzip`). Despite the name it's a plain CSV. **No email or login.**
- **Size:** 3.2 MB, 3,448 filings (2,113 OE, 1,335 NRA), 12 seconds.
- **Freshness:** the file ends "Data as of 12/12/2026 02:33 AM" and includes filings entered
  up to 2026-12-11, so it's at most about a week behind.
- **44 columns**, including everything the API lacks: `WORK SCHEDULE BEGINNING DATE`,
  `WORK SCHEDULE ENDING DATE`, `LOCATION DESCRIPTION`, `PROPOSAL DESCRIPTION`, `STRUCTURE NAME`,
  `STRUCTURE CITY`, `STRUCTURE COUNTY NAME`, `NOTICE OF`, `DURATION`, plus status in words
  ("Studying", "Determined - No Hazard") and sponsor/representative names (not shown in the app).
- **Schedules:** cranes 559 of 563 have one; temporary structures 630 of 631. Permanent
  structures (towers, poles, buildings) mostly don't.
- **Location description** is free text, sometimes a street address, sometimes "side of roadway".

What this changes: the CSV alone can supply every field the app shows. The daily API calls
only make new filings appear a few days sooner (without schedule/location until the next CSV).

## Keeping the source private (decided 2026-12-14)

Customers never see where the data comes from:
- No source name in any customer-facing text; wording is neutral ("Projects filed in the last 90 days").
- **Filing ID (ASN) hidden** from customers; admins see it (with a link to the source record).
- **Status shown in neutral groups:** Cleared, In review, Objection raised, Closed (mapping in
  `pricing.js` → `STATUS_GROUPS`). Admins also see the original wording.
- Source column, source filter and source fields in the CSV export: admins only.
- **For production:** today the prototype hides these in the page, but they're still in
  `leads.json`, which anyone could open. The loader should write two files (or the backend
  should serve two views): a customer file without ID, source and raw status, and a full admin file.
- Missing details tooltip (when daily data arrives before the weekly details): "Details being
  enriched. Ready by <next refresh date>."

## Contact emails (decided 2026-12-14)

Every site gets a `contact_email` field (empty to start), filled in by hand by **contact editors**,
people on a list in Admin → Team & access. They only see `contacts.html`: search sites, add or
change an email; each change records who and when. Customers never see these emails. Admins get a
"Contact Email" column in their CSV export. The loader must never overwrite this field.

## Glossary

- **Part 77:** the FAA rule (14 CFR Part 77) that says who must notify the FAA before building
  something tall or near an airport, e.g. anything over 200 ft, or shorter near a runway. Most
  of our leads exist because of this rule.
- **OE case:** Obstruction Evaluation. Something built **off** airport property (buildings,
  cranes, towers). Most of our leads. ASN ends in `-OE`.
- **NRA case:** Non-Rulemaking Airport. Construction **on** an airport that isn't a federally
  funded airport. ASN ends in `-NRA`. "On Airport Non Part77" cases on the Download page are a
  separate, smaller set.
- **ASN:** Aeronautical Study Number, the filing's ID, e.g. `2026-ANE-2562-OE`
  (year-region-number-type).
- **Region:** FAA's 9 regions plus 2 wind-turbine groups (WTE/WTW), e.g. ASO = Southern.
- **Status codes** (API guide pages 16–17): `WRK-…`, `EVL-…`, `HLD-…` = being evaluated;
  `DET-…` = FAA made a determination, e.g. `DET-DNH` (no hazard), `DET-DNE` (does not exceed the rules), `DET-DOH`
  (hazard),
  `DET-…-TMP` (temporary structure, like a crane); `NPH-…` = presumed hazard, pending.
