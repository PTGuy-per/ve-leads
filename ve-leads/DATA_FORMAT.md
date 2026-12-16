# leads.json format (scraper → UI)

> **Update 2026-12-16:** the web pages no longer read these files. `python3 -m loader publish`
> uploads them to the database (`sites`, `site_admin`, `lead_meta`, `state_volumes`; see
> `supabase/migrations/0004_leads_from_database.sql`), and the pages read from there. The files
> are still written on the Mac (the upload and the weekly report use them) but are never put on
> the website (`deploy/build_site.py`). Field names below map to the database columns in
> `loader/publish.py`.

> **Update 2026-12-14:** the loader (`loader/`, see `loader/RUNBOOK.md`) now writes **two** files:
> `leads.json` for customers and `leads_admin.json` for VE staff. The customer file has **no**
> `asn`, `src`, `srcUrl`, original status wording, sponsor/representative names or filing
> references in the text; `status` is already the neutral group (Cleared / In review / …) and
> `id` is an opaque code (`s-27141e3c8020`). The admin file adds `asn`, `asns`, `n`, `src`,
> `srcUrl`, `region`, `sponsors`, `representatives`, `contact_email` and the original
> `status`, `name`, `loc`, `prop`. Both use the `{updated, generated_by, generated_at, leads}` shape.

**What this is:** the hand-off format between the scrapers and the UI. Each scraper writes
leads in this shape, and the UI reads them. Today it is one static file. In production the
same fields become the lead table in a database, and the UI gets them from an API that
checks the user's plan before returning anything. So this is the *shape* of the backend
data, but not yet a backend.

## What a lead is

**One lead = one project site** (decided 2026-12-10). Several FAA filings for the same site
(for example one per crane) are merged into one lead. The UI does not show how many filings
were merged.

When filings for one site disagree:

| Field    | Rule                                                        |
|----------|-------------------------------------------------------------|
| `sub`    | the **earliest** submitted date of all the site's filings   |
| `end`    | the **latest** work-schedule end date of all the filings    |
| `status` | see OPEN_QUESTIONS #22 (suggested: the latest filing's status) |
| `type`   | staff file: the main project type (others in `types`). Customer file: the **category** only (`COMMERCIAL`, `HEAVY_CIVIL`, `RENEWABLES`), so the specific type never reaches customers |

**No people or company details are shown** (decided 2026-12-10): no contact names, phones,
emails, company names or company category. The UI shows the site only. The scraper should
not store contact details either, unless we decide later that we need them.

## File shape

Either a plain array of leads (today's file), or, preferred for the daily refresh:

```json
{ "updated": "2026-11-29", "leads": [ { ... }, { ... } ] }
```

`updated` drives the "Updated …" date in the header and the "Submitted: last N days"
filter. If it is missing, the UI uses the newest `sub` date in the file.

**History:** the database keeps every filing ever collected (useful later for year-on-year
planning). The file or API sent to users only holds leads with `sub` in the **last 90 days**.

## Lead fields

A missing key shows as an empty cell (or "Not yet available").

| JSON key | FAA field (form / API)                         | UI column                      | Status        |
|----------|------------------------------------------------|--------------------------------|---------------|
| `id`     | unique id, stable across daily refreshes       | —                              | in data       |
| `src`    | data source, e.g. `"FAA OE/AAA"`               | Source (+ filter)              | UI defaults to `FAA OE/AAA` if missing |
| `asn`    | Aeronautical Study Number (`asn`) of the latest filing | link under Project Name | **new, needed** |
| `status` | case status (`statusCode`), shown as readable text, e.g. "Determined – No Hazard" | FAA Status (+ filter) | **new, needed** |
| `region` | FAA region code (`faaGeographyId`), e.g. `ASO` | — (CSV / future filter)        | new, optional |
| `sub`    | Submitted date (`dateEntered`), `YYYY-MM-DD`, earliest for the site | Estimated Start Date | in data |
| `end`    | end of the Work Schedule (item 5), `YYYY-MM-DD`, latest for the site | Estimated End Date | **new** – until then the UI uses the end of `sched` |
| `name`   | Structure Name                                 | Project Name                   | in data       |
| `type`   | Structure type code (`structureType`, e.g. `CRANE$TOWER`) | Project Type (pin color) | in data – unknown codes are added automatically |
| `types`  | all structure types at this site               | "+ other types" hint           | in data       |
| `notice` | 3. Notice of (e.g. "New Construction")         | shown under Project Name       | new, optional |
| `dur`    | 4. Duration (e.g. "18 mo", "Permanent")        | Rough Schedule Duration        | in data       |
| `sched`  | 5. Work Schedule, `YYYY-MM-DD to YYYY-MM-DD`   | Rough Schedule                 | in data       |
| `lat`,`lon` | 9/10. Latitude / Longitude, decimal degrees | Location + map pin             | in data       |
| `st`     | 12. Nearest State (2-letter)                   | State                          | in data       |
| `co`     | 12. Nearest County                             | County                         | in data       |
| `city`   | `nearestCity`                                  | under Project Name             | in data       |
| `loc`    | 20. Description of Location (often holds the street address) | Project Description: Location | in data |
| `prop`   | 21. Description of Proposal                    | Project Description: Scope     | in data       |
| `agl`    | 17. Structure Height AGL (ft)                  | "Tallest" sort, CSV            | in data       |
| `score`  | derived ranking score                          | "Best leads first" sort        | in data       |

**Removed 2026-12-10** (no longer shown, the UI ignores them if present): `c1`, `c1n`, `c1p`,
`c1e`, `c2`, `c2n`, `c2p`, `c2e` (sponsor and representative contacts), `filer` (company
category) and `n` (number of filings merged).

**About the address:** FAA filings have no separate street-address field. The site is given
by coordinates, nearest city/county/state, and the free-text "Description of Location",
which usually but not always contains the street address. A clean address for every site
would need reverse geocoding the coordinates (a paid service at volume).

## Adding another data source

Each new source writes leads with the same keys and its own `src` value. Fields a source
doesn't have can be left out. Keep `id` unique across sources, e.g. prefix it with the
source (`faa-2026-ASO-123-OE`). When the same site appears in two sources, merge them into
one lead (decided 2026-12-10).

## Scraper notes

- With contacts dropped, the public FAA API (`/caseList/...`) may have everything we need,
  so the scraper may not have to open each case's detail page. To be confirmed when the
  scraper is built (the work schedule and descriptions are the fields to check).
- Regions to search: the 9 listed in the instructions (AAL, ANM, AWP, ASW, ACE, AGL, ASO, AEA, ANE)
  plus WTE and WTW from the API guide, kept for now.
- Include every case status, and fill in `status`.
- Run daily. Each run adds new filings to the database, updates the status of known ones
  (by ASN), and rebuilds the 90-day lead list.
