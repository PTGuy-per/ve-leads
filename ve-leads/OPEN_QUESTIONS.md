# Open questions

Answer inline under each question when you're ready. Answered items move to the bottom.

## Data & scraping

1. **"Estimated Start Date" column.** The spreadsheet maps FAA *Submitted Date* to "Rough
   Start Date", but a submitted date isn't really a start date. Should this column show the
   work schedule's start date instead (FAA item 5)? *(Parked by you on 2026-11-29.)*
   - Answer: 

2. **Contact data is not in the current leads.json.** Contact names, phones and emails, the
   ASN and the FAA status all have to come from the scraper. "Attn of" and the Sponsor's
   Representative fields are only on each case's detail page, not in the public API. Is it
   OK for the scraper to open every case page (slower, and must be gentle on the FAA site)?
   - Answer:

3. **What counts as one lead?** Today several FAA records (e.g. multiple cranes on one site)
   are grouped into one project (`n` = number of records). Keep grouping, or one row per FAA case?
   - Answer:

4. **Lookback window.** With a daily refresh, should the file keep a rolling 30 days, or keep
   building history so users can filter further back (60/90/365 days)?
   - Answer:

5. **Determined – Hazard cases.** Included for now, with their status shown. Should any
   statuses be hidden by default or ranked lower (e.g. hazard, expired, withdrawn)?
   - Answer:

## Other data sources

6. **Which sources come next?** e.g. city building permits, state DOT bids, Dodge/ConstructConnect.
   Each one needs its own scraper writing the same lead format with its own `src` value.
   - Answer:

7. **Duplicates across sources.** When the same project shows up in two sources, merge them into
   one lead or show both rows?
   - Answer:

## Paywall, access & PII

8. **What exactly is locked?** The prototype blurs contact *name, phone and email*. Company
   names stay visible as a teaser. Should company names be locked too?
   - Answer:

9. **Plans.** Is it simply Free vs Paid, or tiers (e.g. by source, by state/region,
   by number of contact reveals or exports per month)? The `src` field allows per-source access.
   - Answer:

10. **Pay per lead or subscription?** e.g. "reveal this contact for 1 credit" vs. unlimited on a plan.
    - Answer:

11. **Free-user exports.** *(Updated 2026-11-30)* Export is now locked for free users: the button
    shows 🔒 and opens an upgrade dialog. Should free users get any export at all
    (e.g. a few rows, or companies only)?
    - Answer:

12. **Privacy policy & compliance.** Contact details from FAA filings are public records, but
    reselling names, emails and phones still brings obligations: a privacy policy, a way for
    people to ask to be removed, CAN-SPAM rules for emailing them, TCPA rules for calling or
    texting mobiles, and CCPA rules for California residents. Who will review this (lawyer/advisor)?
    - Answer:

## Product

15. **Parent-company line.** The header has a placeholder: "A Value Engineering company".
    Should it say that, something like "by Value Engineering", or present it as a VE service?
    - Answer:

17. **Default columns.** All 22 columns show by default. Users can hide columns from the
    Columns menu. Should some be hidden by default (e.g. Second Contact phone/email, County)?
    - Answer:

13. **Users & sign-in.** Individual accounts, or company accounts with several seats that
    share notes and edits?
    - Answer:

14. **Hosting.** Where will this run? It needs a server for sign-in, the paywall and the daily scraper.
    - Answer:

18. **Support email.** "Contact us" opens an email to support@ve.com. Is that the right address
    and domain (is ve.com yours)?
    - Answer:

19. **Sign-in method.** The login screen is a placeholder. For the real one: email and password,
    "Sign in with Google / Microsoft", a one-time email link, or a mix?
    - Answer:

20. **Profile fields.** The profile has first name, last name, email and plan. Should it also
    have company, phone, job title, or the states/project types the user cares about (for
    email alerts later)?
    - Answer:

21. **Saved views across devices.** Saved views and the default view are kept in the browser
    for now. In production they'd be saved to the user's account. Should a company account
    also be able to share views between its users?
    - Answer:

---

## Answered

- **Rows per page (2026-11-30):** 20, 50 or 100, default 20. *(Done.)*
- **Filter and sort on every column (2026-11-30):** Done through the ▾ menu in each column header.
  Any filter or sort change goes back to page 1.
- **Saved views (2026-11-30):** Save search, filters and sort as named views, and ★ one as the default. *(Done, saved in the browser for now.)*
- **Source filter (2026-11-30):** Its own "Data source" section in Filters. *(Done.)*
- **Login and profile (2026-11-30):** Placeholder login, profile (first/last name, plan, upgrade)
  and Contact us. *(Done, no real sign-in yet.)*
- **Color scheme (2026-11-30):** Charcoal + coral is the default. The other themes stay in the Theme menu for now.
- **Permit types (2026-11-29):** Keep Bridge and Road. Any new type found in the data is
  added automatically. *(Done in the UI.)*
- **FAA regions (2026-11-29):** Keep WTE and WTW in addition to the 9 regions for now.
- **Refresh (2026-11-29):** Daily.
- **Statuses (2026-11-29):** Include all statuses and show the status. *(FAA Status column + filter added.)*
- **Data source (2026-11-29):** Add a Source column, since more sources are coming. *(Done.)*
- **Contact details (2026-11-29):** Blur until the user pays, with a "Pay to see" tooltip. *(Done in the prototype.)*
