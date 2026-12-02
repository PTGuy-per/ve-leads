# VE Leads

Lead-generation prototype from Value Engineering. It finds new construction projects
(buildings, high-rises, cranes, bridges, roads) from FAA OE/AAA filings across the US
and shows them on a map and in a table that you can filter and export.

> **Status: prototype.** The data is a static snapshot (`ve-leads/leads.json`).
> Sign-in, payments, the paywall and the daily FAA scraper are placeholders for now.

## Run it locally

The app is a static page, so any local web server works. From this folder:

```bash
ruby -run -e httpd ve-leads -p 8765
```

or

```bash
python3 -m http.server 8765 --directory ve-leads
```

Then open http://localhost:8765. (Opening `index.html` directly won't work, because the page
loads its data with `fetch`.)

## What's in here

| Path | What it is |
|------|------------|
| `ve-leads/index.html` | The whole app: map, table, filters, saved views, paywall preview |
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
