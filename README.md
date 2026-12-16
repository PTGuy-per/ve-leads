# VE Leads

Lead-generation prototype from Value Engineering. It finds new construction projects
(buildings, high-rises, cranes, bridges, roads) from FAA OE/AAA filings across the US
and shows them on a map and in a table that you can filter and export.

> **Status: prototype.** The data is a static snapshot (`ve-leads/leads.json`).
> Sign-in, payments, the paywall and the daily FAA scraper are placeholders for now.

## Run it locally

From this folder:

```bash
ruby serve.rb
```

`serve.rb` tells the browser not to keep old copies of the pages, so a reload always shows
the latest files. Any static server also works (for example
`python3 -m http.server 8765 --directory ve-leads`), but then you may need a hard refresh
(Cmd+Shift+R) after files change.

Then open http://localhost:8765. (Opening `index.html` directly won't work, because the page
loads its data with `fetch`.)

## What's in here

| Path | What it is |
|------|------------|
| `ve-leads/index.html` | The lead finder: map, table, filters, saved views. Shows only the states in the chosen plan |
| `ve-leads/plans.html` | Customer page: pick a plan and states (Stripe checkout comes later) |
| `ve-leads/contacts.html` | Contact editors: search sites and fill in a contact email (not shown to customers) |
| `ve-leads/DATA_SOURCE_NOTES.md` | Where the data comes from, loader plan, decisions |
| `supabase/` | Live database: setup SQL and a guide (`supabase/README.md`) |
| `ve-leads/config.js` | Public database settings for the pages (URL + publishable key) |
| `deploy/` | Private preview site: build the upload folder (`deploy/build_site.py`) and setup guide (`deploy/README.md`) |
| `docs/GO_LIVE.md` | Plan and checklist for going live, including the must-fix security items |
| `loader/` | Data loader: `python3 -m loader run` once a week. Guide: `loader/RUNBOOK.md` |
| `loader/tools/csv_freshness_check.sh` | Temporary 7-day check of when the weekly data file is refreshed |
| `ve-leads/admin.html` | VE staff page: companies, seats, states, pricing, slot rules, admin access. Log in on the lead finder with an owner or admin email, then use the **Admin** link |
| `ve-leads/PRICING_NOTES.md` | Competitor pricing, our proposal, slot rules, backend tables to build |
| `ve-leads/pricing.js` | Plans, prices, slot rules and admin owners shared by the three pages |
| `ve-leads/leads.json` | Lead data (scraper output). Format: `ve-leads/DATA_FORMAT.md` |
| `ve-leads/states.json` | US state shapes for the map |
| `ve-leads/assets/` | Logo |
| `ve-leads/DATA_FORMAT.md` | The format the scraper writes and the UI reads |
| `ve-leads/OPEN_QUESTIONS.md` | Product questions still to be decided |

## Prototype controls

- **Preview as: Free / Paid** shows what each plan sees (contact details blurred, export locked).
- **Theme** switches between color schemes. Charcoal + coral is the default.
- Everything a user changes (edits, notes, saved views, layout, columns) is saved in their
  own browser for now.
