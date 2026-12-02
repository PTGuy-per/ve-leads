# leads.json format (scraper → UI)

**What this is:** the hand-off format between the scrapers and the UI. Each scraper writes
leads in this shape, and the UI reads them. Today it is one static file. In production the
same fields become the lead table in a database, and the UI gets them from an API that
checks the user's plan before returning anything. So this is the *shape* of the backend
data, but not yet a backend.

## File shape

Either a plain array of leads (today's file), or, preferred for the daily refresh:

```json
{ "updated": "2026-11-29", "leads": [ { ... }, { ... } ] }
```

`updated` drives the "Updated …" date in the header and the "Submitted: last N days"
filter. If it is missing, the UI uses the newest `sub` date in the file.

## Lead fields

A missing key shows as an empty cell (or "Not yet available").

| JSON key | FAA field (form / API)                         | UI column                      | Status        |
|----------|------------------------------------------------|--------------------------------|---------------|
| `id`     | unique id, stable across daily refreshes       | —                              | in data       |
| `src`    | data source, e.g. `"FAA OE/AAA"`               | Source (+ filter)              | **new** – UI defaults to `FAA OE/AAA` if missing |
| `asn`    | Aeronautical Study Number (`asn`)              | link under Project Name        | **new, needed** |
| `status` | case status (`statusCode`), shown as readable text, e.g. "Determined – No Hazard" | FAA Status (+ filter) | **new, needed** |
| `region` | FAA region code (`faaGeographyId`), e.g. `ASO` | — (CSV / future filter)        | **new, optional** |
| `sub`    | Submitted date (`dateEntered`), `YYYY-MM-DD`   | Estimated Start Date           | in data       |
| `name`   | Structure Name                                 | Project Name                   | in data       |
| `type`   | Structure type code (`structureType`, e.g. `CRANE$TOWER`) | Project Type (pin color) | in data – unknown codes are added automatically |
| `types`  | all structure types grouped under this project | "+ other types" hint           | in data       |
| `c1`     | 1. Sponsor – Name (`sponsor`)                  | Main Contact Company Name      | in data       |
| `c1n` 🔒 | 1. Sponsor – Attn of                           | Main Contact Name              | **new, needed** |
| `c1p` 🔒 | 1. Sponsor – Phone (`sponsorPhone`)            | Main Contact Phone #           | **new, needed** |
| `c1e` 🔒 | 1. Sponsor – Email (`sponsorEmail`)            | Main Contact Email             | **new, needed** |
| `c2`     | 2. Sponsor's Representative – Name             | Second Contact Company Name    | in data       |
| `c2n` 🔒 | 2. Sponsor's Representative – Attn of          | Second Contact Name            | **new, needed** |
| `c2p` 🔒 | 2. Sponsor's Representative – Phone            | Second Contact Phone #         | **new, needed** |
| `c2e` 🔒 | 2. Sponsor's Representative – Email            | Second Contact Email           | **new, needed** |
| `notice` | 3. Notice of (e.g. "New Construction")         | shown under Project Name       | **new, optional** |
| `dur`    | 4. Duration (e.g. "18 mo", "Permanent")        | Rough Schedule Duration        | in data       |
| `sched`  | 5. Work Schedule, `YYYY-MM-DD to YYYY-MM-DD`   | Rough Schedule                 | in data       |
| `lat`,`lon` | 9/10. Latitude / Longitude, decimal degrees | Location + map pin             | in data       |
| `st`     | 12. Nearest State (2-letter)                   | State                          | in data       |
| `co`     | 12. Nearest County                             | County                         | in data       |
| `city`   | `nearestCity`                                  | under Project Name             | in data       |
| `loc`    | 20. Description of Location                    | Project Description: Location  | in data       |
| `prop`   | 21. Description of Proposal                    | Project Description: Scope     | in data       |
| `agl`    | 17. Structure Height AGL (ft)                  | "Tallest" sort, CSV            | in data       |
| `filer`  | derived: GC / Owner / Engineer / Trade / Unknown | Company Category             | in data       |
| `score`  | derived ranking score                          | "Best leads first" sort        | in data       |
| `n`      | number of FAA records grouped into this lead   | —                              | in data       |

🔒 = paid-only contact details. These are blurred for free users and left out of their CSV export.

## Adding another data source

Each new source writes leads with the same keys and its own `src` value. Fields a source
doesn't have can be left out. Keep `id` unique across sources, e.g. prefix it with the
source (`faa-2026-ASO-123-OE`).

## Scraper notes

- The public FAA API (`/caseList/...`) returns `sponsor`, `sponsorPhone` and `sponsorEmail`.
  It does not return the Sponsor "Attn of" or any Sponsor's Representative fields. Those are
  only on each case's detail page, so the scraper has to open that page for every case.
- Regions to search: the 9 listed in the instructions (AAL, ANM, AWP, ASW, ACE, AGL, ASO, AEA, ANE)
  plus WTE and WTW from the API guide, kept for now.
- Include every case status, and fill in `status`.
- Run daily. Each run writes `updated` and replaces `leads.json`.
