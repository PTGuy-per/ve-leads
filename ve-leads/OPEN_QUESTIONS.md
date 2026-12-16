# Open questions

Answer inline under each question when you're ready. Answered items move to the bottom.
Numbers stay the same when items move, so "#9" always means the same question.

## Data & scraping

**2. Do we need each case's detail page?** Each FAA filing has a public page on the FAA site
   with the full form. The free FAA data feed (API) gives a summary of every filing. We needed
   the detail pages for contact names, which we have now dropped. The scraper will check whether
   the feed alone has everything else (work schedule, descriptions). *(You: revisit later.)*
   - Answer: we will keep for internal reference and blur it later.  

**24. Street address.** FAA filings have no separate address field. We show the coordinates,
nearest city, county and state, plus the "Description of Location" text, which usually
holds the address. Is that enough, or do we want a clean address for every site? That needs
a reverse-geocoding service, which costs money at volume.
- Answer: Kyle - I believe we agreed that we do not need clean address right?

## For the meeting with Kyle (2026-12-10)

**22. Status for a site with several filings.** *(Kyle to answer.)* One row per site, but its filings can have
different statuses (e.g. one crane "Determined – No Hazard", another "Work in Progress").
Which status should the row show? Suggested: the most recent filing's status. Every status
still counts as a lead (#5).
- Answer: the most recent is fine. No status at all as of 14 Dec

**27. Can permits be removed, and should we track that?** A filing can be withdrawn by the
filer, terminated or expired by the FAA, or simply drop out of the FAA's search results.
Should a removed or withdrawn site disappear from the list, stay with a "Withdrawn" status,
or be flagged as "Removed by FAA"? Suggested: keep it, show the status, and keep the full
history in our database either way (it is useful for year-on-year planning, #4). The
scraper would mark a filing as removed when it stops appearing.
- Answer: It is possible. Even if it is removed - we can leave this scenario out for now.

**23. For Kyle: do target users use company email or Gmail?** This decides how we work out a
user's company (#20) and whether "Sign in with Microsoft" matters (#19).
- Answer: we will force it to business users only.

**25. Stripe: who opens the account, and as which company?**
- Stripe checks identity for every account: the business (or the individual), the person
  who controls it, its owners (each with more than 25%), and a bank account.
- **India:** new Stripe accounts in India are by invitation only (since May 2024). Taking
  payments from abroad also needs a registered Indian business (sole proprietorship, LLP or
  company), not an individual, and new users now do a live video KYC call.
- **US (suggested):** form a US LLC. Kyle, as a US citizen with an SSN, can be the person
  who represents the account; Pavan is listed as an owner using a passport. Stripe Atlas
  can form the company if needed. A US account can charge customers in EUR and pay out in USD.
- **To check with a CPA (US) and a CA (India):** US tax for the LLC; Pavan's Indian tax and
  the rules for an India resident owning part of a foreign company (overseas investment);
  EU VAT if we sell to EU customers (Stripe Tax can work it out).
- Decide: US LLC or not, who is the account representative, ownership split.
- Answer: Kyle to open the account
- **Update 2026-12-15:** Kyle has opened the Stripe account. Still to know: which company it's under (Value Engineers LLC?), so invoices and the card statement show the right name.

**28. Pricing: plans, prices and slots.** *(Discuss with Kyle.)* Full comparison and proposal
in [PRICING_NOTES.md](PRICING_NOTES.md). To agree:
- Plans: Starter 5 slots $149/mo, Regional 25 slots $399/mo, National $799/mo; extra user
  $29/mo; yearly = 2 months free. (These replace #9 and #10.)
- Slot rule: projects in the last 3 months, 0–30 = 1 slot, 31–60 = 2, 61+ = 3. With
  today's data that puts 15 states at 3 slots. Too tight for Starter?
- When volumes change: recalculate quarterly, with a buffer zone; customers keep their
  slot counts until renewal (see PRICING_NOTES.md).
- Answer: Kyle to get back on this
- Update 2026-12-17: Kyle agreed **$1,000/month is the top price, for all states**. Pavan proposed
  **$250 and $500** for the other two. Set up as the one starting price version: Starter $250
  (5 slots, 1 user), Regional $500 (25 slots, 3 users), National $1,000 (all states, 10 users).
  Extra user $29, yearly = 2 months free, slot rule unchanged. Can still change before launch.
  Still to confirm with Kyle: the slots in Starter and Regional, and the extra-user price.

**29. Account rules.** *(Discuss with Kyle.)* Built into the prototype as proposals; sample
screens are in the "VE Leads account screens" page.
- Trial length: 14 days, full access, email 3 days before the end.
- Failed payment: 14 days' grace with full access (Stripe retries the card), then access pauses.
- Cancelling: access continues until the end of the paid period.
- Notice before renewal when a state's slots or our price change: 30 days.
- Saved views and notes kept 90 days after an account ends or pauses.
- If a state's new slot count no longer fits the plan and the customer does nothing by
  renewal: move them up a plan, or drop the most recently added state?
- Answer: *@Kyle* No trial period at all right?
- **Confirmed by Pavan (2026-12-15): no trial.** Free ways to let buyers try it are in #47.

**30. A friendlier word than "slots"?** Options: *state credits* (familiar, but sounds like
something you spend), *coverage points*, *state units*, *territory points*. Suggested: keep
"slots" with the "i" tooltip, or switch to "state credits" if customers find slots odd.
- Answer: Lets keep 'state credits' for now

**31. Should we contact the FAA OE/AAA team about using their data?** *(Discuss with Kyle.)*
The FAA's Download page invites developers and the private sector to use the public data,
and we found no rule against commercial reuse. Asking would confirm commercial use is fine
and the preferred request rate, but it also puts us on their radar. Pavan's suggestion:
don't ask for now. Details in [DATA_SOURCE_NOTES.md](DATA_SOURCE_NOTES.md).
- Answer: Leave it for now. have a domain / email ID for us.

**32. Is the FAA's "entered date" our "submitted date"?** *(Kyle to answer.)* The API filters
by `dateEntered` ("date an ASN was accepted"). If that's not when the sponsor submitted, the
Estimated Start Date tooltip needs new wording.
- Answer: We will only keep the project start date and end date

**33. Do we need 2025 filings too?** *(Discuss with Kyle.)* The first run loads 2026 only.
2025 would give a full 12 months for the slot rules (projects in the last 3 months) and show
seasonal swings before prices are fixed. Cost: a few more CSV downloads, once.
- Answer: ignore for now. We will keep only show the last 90 days and any active project. Later enhancement of the predicted stage the project is in basis the duration

**34. Wind turbine leads?** *(Discuss with Kyle.)* The FAA groups wind turbines in two separate
"regions" (WTE, WTW). Skipping them saves 2 calls a night and keeps the list to buildings,
cranes, bridges and roads. Are turbine projects useful to our customers?
- Answer:  Yes we should consider them too. 

**35. How fresh does the FAA status need to be?** *(Discuss with Kyle.)* Proposed: refresh
status weekly from the FAA's CSV download (no extra calls). Daily would cost 1 extra API call
a night for the whole country. Does a customer care if a status is up to 6 days old?
- Answer: weekly refresh is fine for now. 

**36. Where do the work schedule and site address come from?** *(Kyle may know.)* The app shows
Estimated Start/End Dates (from the filing's work schedule) and a site address ("Project
located at 1428 Brickell Avenue…"). Tested 2026-12-14: the FAA API returns neither, not
even when asking for one filing by its ID. It gives the coordinates, nearest city, height,
structure type, status and a short description. Options:
- **a. The weekly CSV** may include them. To check by downloading one region's file.
- **b. Each filing's page on the FAA site:** this would be scraping, about 100–300 page
  loads a night (one per new filing). Heavier and more fragile.
- **c. Work them out:** address from the coordinates via a map service (reverse
  geocoding); start date = date entered; end date left blank or estimated.
- How did the files Kyle shared originally get the schedule and address?
- **Update 2026-12-14:** checked option a. The weekly CSV **has** work schedule start/end,
  a location description, city, county, proposal description and "notice of". Cranes and
  other temporary structures have a schedule 99% of the time; permanent ones (towers,
  buildings) usually don't. The location description is free text ("West corner of
  Winthrop Ave and Washburn Ave"), not always a street address. Remaining question: is
  a week's delay on these details OK, or do we fetch them daily (option b)?
- Answer: discussed already. 

**37. How should we treat "Prior ASN" and "Existing" filings?** *(Discuss with Kyle.)* The
weekly CSV has a PRIOR ASN column, which links a filing to an earlier FAA filing for the same
structure (not defined in the FAA guide; read from the data). In the New England 2026 sample,
392 of 3,448 filings have one, mostly towers marked "Notice of: Existing" (e.g. a 2004 tower
getting new frequencies), plus 69 cranes re-filed at the same site.
- Should a filing whose prior ASN we already have join that site's row instead of showing
  as a new lead? (Suggested: yes.)
- Should "Existing" filings (changes to structures already built) be hidden, since they're
  not new construction? Or shown with a label?
- Answer: at the end of the day - no double counting. We should maintain lead / one line only per project
- **Pavan (2026-12-15):** re-filings aren't hidden as such. If the project is still active,
  show it; if not, hide it. So this follows the active-project rule in #42 (option C) and #44.
  Re-filings already join their project's line (no double counting).

**38. Should customers see when a project was filed?** *(Discuss with Kyle.)* Today the app shows
the filing date (as "Estimated Start Date" and the "Filed: last 30/60/90 days" filter). A
filing date hints that the data comes from a public filing. Options: keep it; show only
the work schedule; or replace it with a neutral "Added" date (when it entered VE Leads).
- Answer: We do not show this to end user. We should have a column for lead identified date, so customers can use it to filter the newer ones.

**39. Which project types count as leads?** *(Discuss with Kyle.)* The loader shows cranes,
buildings, construction equipment, roads, bridges, power plants, stadiums and rigs. Towers,
utility poles, power lines, antennas, tanks and similar are kept in the database but not
shown (they're mostly maintenance, not new construction). Settings: `lead_types` in
`loader/settings.toml`. Anything to add or remove?
- Answer: This is the list to consider
BUILDING
HIGH RISE/SKY SCRAPER
CRANE (GENERIC)
MOBILE CONSTRUCTION EQUIPMENT
TOWER CRANE
MOBILE CRANE
PARKING STRUCTURE
COMMERCIAL USE BUILDING
MULTI-PURPOSE BUILDING
MULTI-UNIT HOUSING
STATIONARY/FIXED CRANE
STADIUM
POWER PLANT
ROADS
BRIDGES
WIND TURBINES
SOLAR FARMS
RAILROAD

**41. Should customers see the project description?** *(Discuss with Kyle.)* The lead finder
shows a "Project Description" column with the filer's own words: Location ("1 Mercedes Drive
Vance AL") and Scope ("Providing crane service to hoist HVAC equipment"). Useful for judging
a lead, but it's free text written for the regulator; references to the filing are already
removed. Options: show both; show Location only; hide both.
- Answer: We discussed on this. Lets have these columns internally in our admin view for reference. WE might have to do some masking or modification to ensure it is not traced back easily to FAA. so yes - we should break this one column into location, descriptoin and other as three columsn. which at some future state we might make it live. 

**42. Should projects stay listed while work is ongoing?** *(Discuss with Kyle.)* Today a lead
shows only if it has a filing from the last 90 days. A project filed in August with work
until December 2027 drops off in November unless new cranes are filed. Options:
- **A.** Keep today's rule (fresh leads only).
- **B.** Show every project whose work schedule hasn't ended (many more leads; old ones crowd
  the list; needs a rule for projects with no schedule).
- **C. (suggested)** Default to the last 90 days, plus an "Include ongoing projects" option.
- Slot counts (projects in the last 3 months) wouldn't change; each state's value would go up.
- Answer: yes the option c is fine.

**43. Type codes not on Kyle's list.** *(Kyle to answer.)* Kyle's grouping is applied; these
codes aren't on it, so they're "Other" (staff only) for now. Last 90 days:
- **Stationary/Fixed Construction Equipment** (`CONSTRUCTION$OTHER`): 2,598 filings, the
  most common construction code of all. Likely belongs in Commercial with the cranes?
- **Barge crane, Derrick/gantry crane, Wind-turbine barge crane** (a few dozen): Commercial,
  or Renewables for the last one?
- **Met towers at wind farms** (measuring masts): part of the wind farm, or leave out?
- **Rigs** (drilling, workover: ~1,300) were shown before and are now hidden. OK?
- Unmapped status wording seen: CIR, DET-to-Prop, NPF (shown to staff as "In review").
- **Full list (2026-12-15):** 62 codes are still undecided. The biggest are utility poles
  (4,491 filings), power-line towers (3,936), construction equipment (2,639), "Other" with
  no detail (1,943), antenna towers (1,934), lighting poles (1,533), drilling and workover
  rigs (1,302), catenary and power lines (421) and towers with no detail (403). Smaller ones
  include hangars, homes, schools, stacks, water towers, billboards and fences.
- **Now on the admin page:** Admin → **Project types** lists every code with counts and 3
  recent examples. Pick a group (or "Other (decided)") and save; **+ New type** adds a type
  or category that isn't on Kyle's list yet. The next build uses it.
  Saving works on the loader computer for now; for Kyle it works once real sign-in is
  built (step 2). Until then, Kyle can reply here or on a call and Pavan saves the choices.
- **Answer (Pavan's notes, 2026-12-16):**
  - **Heavy Civil ("Civil"):** stationary/fixed construction equipment (`CONSTRUCTION$OTHER`).
    *(Decided 2026-12-16: Civil, not Commercial.)*
  - **Heavy Civil:** barge crane, derrick/gantry crane, billboards, fences.
  - **Renewables:** wind-turbine barge crane.
  - **New category "Infrastructure":** utility poles, power-line towers, antenna towers,
    lighting poles, catenary and power lines, water towers.
  - **New category "Oil & Gas":** drilling and workover rigs (and plain "rig").
  - **Left out:** met towers at wind farms.
  - **Stay "Other":** hangars, homes, schools, stacks, "Other" with no detail (1,943),
    towers with no detail (403).
  - "If no sponsor, we ignore those leads for the end user."
- **Notes and decisions (2026-12-16):**
  - **Construction equipment:** Heavy Civil (Pavan). The 2,639 filings are `CONSTRUCTION$OTHER`.
  - **"No sponsor → hide" is skipped for now** (Pavan). Why: the source leaves sponsor and
    representative blank only while a filing is *Studying* or *Evaluating* (every such filing,
    and none in any other status). Hiding them would drop 1,898 of 4,056 customer leads (47%),
    incl. 296 of 313 wind farms. Idea for later (Pavan likes it): keep them, labelled
    **"early stage"**. See #50.
  - **Rigs: left unassigned for now.** Of 852 drilling-rig filings in the last 90 days, about
    380 describe foundation work (piles, boring, caissons), which is construction; workover
    rigs (450) are oil and gas wells. Kyle will set these himself on the admin page (Project
    types) once it's hosted with sign-in. **⬇ raw data** there downloads every filing per code.
  - **Applied 2026-12-16** on the admin page (`loader/type_choices.json`): everything above
    except the rigs. Customer leads went from 4,056 to 7,135 (Commercial 3,354, Infrastructure
    2,637, Heavy Civil 721, Renewables 423). A site takes the category of its most common type,
    so 40 crane or building sites are now Heavy Civil because they have more stationary-
    equipment filings than cranes, and some equipment filings joined nearby Commercial sites
    into one lead. Should a crane or building on a site always make it Commercial instead?

**44. When does a project with no work schedule start, and how long is it "ongoing"?**
*(Kyle to answer; needed for #42 option C.)* Cranes nearly always give a schedule;
buildings and towers usually don't. Suggested: start = the date we first identified the
lead; treat it as ongoing for 12 months (or a different length per type, e.g. high-rise 24
months, road 18). What fits how long these projects really last?
- **Answer (Pavan's notes, 2026-12-16):** start date = the scheduled start the sponsor
  gives, or the date of submission when there's none. *(Still open: how long a project with
  no schedule counts as "ongoing" for #42 option C.)*

**45. Project name: show it as it is?** *(Kyle to answer.)* The name is whatever the filer
typed. Recent crane examples: "Crane_41", "B", "S2EC", "2437/66 Crane", "LMT 1090",
"182W8 (CRANE)", "Bruce's Mobile Homes Butler Building", and sometimes a full street
address. Many say nothing useful, and some look like internal filing codes. Options:
- **a.** Show it as it is.
- **b. (suggested)** Show our own title, built from type and place, e.g. "Tower crane ·
  Buena Park, CA", and show the filer's name only when it looks meaningful (has real words,
  isn't just "Crane" plus a number).
- **c.** Our title for customers; the filer's name for staff only.
- **Answer (Pavan's notes, 2026-12-16):** if the project name contains "Crane", show
  "Unknown Project Name". *(To confirm: only names that are just "Crane" + a code, like
  "Crane_41" or "24Z309 (CRANE)", or any name with the word? Today 985 of 4,056 customer
  leads have "crane" in the name, and many still carry useful words: "1428 Brickell Crane 2",
  "TOWER CRANE - AMAN HOTEL", "Rowan Six Forks Tower Crane". Suggested: remove the word
  "crane" (and "tower", "mobile") and keep the rest; show "Unknown Project Name" only when
  nothing useful is left. Names like "B" or "S2EC" aren't covered by either rule.)*

**46. Dates: just "Start date" and "Duration"?** *(Pavan's suggestion; Kyle to confirm.)*
Customers now see Estimated Start Date, Estimated End Date, Rough Schedule (start → end)
and Rough Schedule Duration, which repeat each other. With #32 (keep start and end only),
suggested customer columns:
- **Start date:** work schedule start, or the date we identified the lead when there's no
  schedule (see #44).
- **Duration:** in months, from the schedule; blank when there's none.
- **Lead identified:** the date the lead first appeared (from #38).
- End date dropped, since start + duration gives it. Or keep End instead of Duration?
- **Answer (Pavan's notes, 2026-12-16):** no duration at all. Only **Start date** and
  **End date**. Start = the scheduled start the sponsor provides, or the date of submission
  if there's none. End = the schedule's end, or **"Unknown"** when there's none, with a
  tooltip explaining what "Unknown" means.

**48. Which email do customers and services see?** *(Pavan and Kyle.)* Suggested:
projects@valueengineersllc.com as the sender of the weekly report and customer emails,
the owner of service accounts (Supabase, Cloudflare, Stripe) and the "Contact us" address
(#18). Use the site valueengineersllc.com on the plans page and in emails. OK, or a
separate support@ address?
- **Google setup for sending (discuss with Kyle):** the domain's email runs on Google
  Workspace, so the weekly report can send from projects@ with an **app password**. Needs:
  (1) who is the Workspace admin; (2) 2-Step Verification turned on for projects@;
  (3) app passwords allowed for the account (Admin console → Security → Authentication →
  2-Step Verification / less secure apps settings); (4) Pavan creates the app password and
  puts it in the loader's `.env` (never in chat or email). Later, customer emails (sign-in
  links, receipts) go through a mail service (e.g. the one built into Supabase or Stripe),
  which also needs a DNS record on valueengineersllc.com added by whoever manages the domain.
- **Answer (Pavan's notes, 2026-12-16):** use projects@valueengineersllc.com for Contact us,
  and for now as the sender of the weekly report to Pavan and Kyle.
- **Still open: customer emails.** These are the emails the product sends customers itself:
  the sign-in or invite link, "reset your password", payment receipts and "card declined"
  (sent by Stripe), renewal and price-change notices (30 days ahead, #29), and later maybe a
  weekly "new leads in your states" email. Send them from projects@ too, or from a separate
  address such as no-reply@ or support@?
- **Decision (Pavan, 2026-12-16):** customer emails come from **no-reply@valueengineersllc.com**.
  Suggested setup: make no-reply@ a free **alias** of projects@ (Google Admin → Directory →
  Users → projects@ → Alternate emails), not a new paid user. Emails are sent with projects@'s
  app password but show no-reply@ as the sender. Replies to no-reply@ land in projects@, so
  nothing is lost. Later, if volume grows, move customer emails to an email-sending service.

**49. Notes and export: keep them for launch?** *(Kyle to confirm.)* Both were in the first
prototype; neither came from Kyle's original brief.
- **Notes:** each user can type a private note on any lead (e.g. "called GC, follow up in
  Jan"). Only that user sees it. Today it's saved in the browser; step 2 moves it to the
  database (the table exists). Keep private notes only, or should a company's users share
  notes on a lead?
- **Export:** paid users download the leads they've filtered or selected as a CSV file that
  opens in Excel. It was labelled "Export to CRM", but there's no CRM connection; renamed to
  "Export CSV" (2026-12-15). A direct HubSpot/Salesforce push could come in a later phase.
  Keep the CSV export for paid users at launch?
- **Answer (Pavan, 2026-12-16):** no Notes column for now, for staff or customers. Removed
  from the lead finder. *(Export: still to confirm.)*

**50. Sponsor and representative: when do they arrive, and do we show them?**
*(Pavan to confirm the display; Kyle may know the FAA side.)*
- **What we see:** the weekly file has no sponsor or representative while a filing is
  *Studying* or *Evaluating*. They're there in every other status: Pending, Reevaluating,
  Public Comment, Determined (No Hazard and the few Hazard ones).
- **How we get them:** through the weekly refresh. Each week's file shows each filing as it is
  that week, and the loader updates our copy, keeping a history of what changed. So the
  sponsor should appear within a week of the FAA moving a filing on. Not yet seen happen in our
  own data: we have only two loads so far.
- **Unknown:** if a filing is withdrawn or ends while still Studying, it may drop out of the
  file without ever showing a sponsor (we keep it, marked missing). How often does that happen?
  Watch over the next few weekly runs.
- **Display (Pavan, 2026-12-16):** show one of them (sponsor or representative) to customers.
  **Open:** which one, and when the other is missing. That would change the 2026-12-10 decision "no people or company
  details" (see Answered).
- **Early stage:** keep leads without a sponsor, labelled "early stage" (Pavan likes this).
- Answer:

**51. Research details added per lead.** *(Plan; build after sign-in, step 2.)* A researcher
(hired later) uses Google search and web scraping to add details to each lead beyond the filing.
- **Where:** a "Research" panel on each lead (opened from the staff lead finder), plus a
  research queue page for the researcher role: filter by state, category, newest, "not
  researched yet", early stage; work down the list.
- **What to capture (to agree):** owner/developer, general contractor, architect/engineer,
  project name (real), project value, start/finish, website or news links, contact person,
  email, phone, source link for each fact, "last checked" date, researcher's notes.
- **Who sees what:** everything is staff-only by default; we choose field by field what
  customers see (e.g. real project name and GC yes, phone maybe on higher plans).
- **Tracking:** every change logged with who and when; a lead can be marked "researched".
- Answer:

**40. Slot tiers with real data.** *(Discuss with Kyle, with #28.)* First real load (90 days,
without Iowa/Kansas/Missouri/Nebraska yet): 23 states at 1 slot, 9 at 2, 21 at 3. The busiest
states are far above the top tier (California 516 projects, Texas 506, Florida 461 vs the
61+ cut-off). Add a higher tier (e.g. 300+ = 5 slots) for the biggest states?
- Answer: for revisiting later. For now Kyle is still working on pricing

## Other data sources

**6. Which sources come next?** e.g. city building permits, state DOT bids. Each one needs its
   own scraper writing the same lead format with its own `src` value. *(Not finalized. Not a blocker.)*
   - Answer: 

## Product

**17. Default columns.** Some columns will be hidden by default. You'll send the exact list.
*(The ability to hide columns exists already. Not a blocker.)*
- Answer:

**18. Support email.** "Contact us" opens an email to support@ve.com. Needs the final address and domain.
- **Answer (2026-12-16):** projects@valueengineersllc.com (see #48).

## Business setup

**14. Hosting.** Cheapest start: Supabase (database + sign-in, free tier), Cloudflare Pages
(website, free), GitHub Actions (daily scraper, free minutes), Stripe (payments). Waiting
for the go-ahead to set it up.
- Answer:

**52. Supabase: when to move to the paid plan?** *(Discuss with Kyle.)* We're on the Free plan
($0). Our data is about 10–20 MB of the 500 MB allowed, so size isn't the issue. What Free lacks:
- **No backups.** If something goes wrong, there is no copy to restore from.
- **Pauses after a week without activity.** The weekly loader run should keep it awake.
- **5 GB of downloads a month.** One full lead-finder load is about 1–4 MB; leads are kept in
  the browser until the weekly data changes, so this covers roughly 1,000–5,000 full loads a month.
- **No server-side session limits.** Our 30-day / 7-day sign-in limits are enforced in the page.

Pro is **$25/month**: daily backups, no pausing, 250 GB of downloads, 8 GB database, session
limits on the server. Suggestion: move to Pro before the first paying customer. Who pays, and
on which company card (see #25)?
- Answer:

**53. Show the general contractor to customers.** *(Discuss with Kyle.)* Customers should see
the general contractor (GC) for a project, taken from the sponsor and representative names in the
filing (staff see both today). Those names are a mix: GCs, owners, utilities, tower companies,
permit consultants, and private individuals (one person's name is on 189 filings), so they can't
all be shown as "General Contractor", and private names must never reach customers.
- Later (agreed): match the names against a list of known GCs and show matches to customers as
  the GC; everything else goes to a staff review list.
- Reference list: ENR Top 400 Contractors 2024, saved as `loader/reference/enr_top400_2024.csv`
  (400 firms, internal only). A first exact-name test matches **157 of 9,821 sites** (e.g. Burns &
  McDonnell, MasTec, AECOM, Kiewit). Looser matching and other lists would find more. The 2025 list
  Pavan has is copy-protected, so it needs an export or typing in.
- **To decide with Kyle, until the matching is built:** show customers nothing, or show only
  company-looking names (LLC, Inc, Corp…) labelled "Companies on the filing" (not "General Contractor")?
- Answer:

---

## Last, with Kyle (later phases)

**47. No trial: how can a buyer try before paying?** *(Last item with Kyle; phase 2 or 3, not for launch.)*
Options that don't give the whole product away:
- **a. Sample leads (suggested):** sign up with a work email, pick one state, see 3 full
  leads from it. Real value, nothing to scale. The rest of the state shows as a count and
  dots on the map ("47 more projects in Texas").
- **b. Teaser everywhere:** anyone signed in sees counts, types and map dots for every
  state, but no names, places or dates. Shows the size of the market.
- **c. Delayed leads:** free accounts see leads older than 60 days only. Shows real data,
  but the timely ones are what people pay for.
- **d. Money-back:** pay for the first month; full refund within 7 days if not useful.
- **e. Weekly email:** a free weekly email with 2–3 sample leads in a chosen state, linking
  to the plans page. Keeps leads coming back.
- a + b together work well: the count shows what's there, the 3 leads show the quality.
  Limit to one free account per company domain to stop repeat sign-ups.
- **Pavan (2026-12-15):** any free option can be abused a lot (new emails, several
  accounts). Park it as a phase 2/3 to-do and talk it through with Kyle at the end.
- Answer:

**54. Email alerts on saved searches.** *(Phase 2, after launch. Worth raising with Kyle as a selling point.)*
Since 2026-12-17 customers can keep any number of **saved searches**: search, filters, sort, columns,
layout and row density, stored on their account so they follow them to any browser (the button was
renamed from "Saved views", the term lead-tool buyers know).
- **What competitors do:** saved searches are a core feature of construction lead services (Dodge,
  ConstructConnect, BidClerk) and of sales and listing tools (LinkedIn Sales Navigator, Apollo,
  Zillow, Indeed). Most pair them with **alerts**: "email me when new projects match". Customers
  check the same states and project types every week, so this is what brings them back and keeps
  them renewing. (Outlook, a different kind of tool, has the same idea as "Search Folders".)
- **Proposal:** a "Email me new matches" switch on each saved search. After each weekly data load,
  check every saved search for new projects and send one summary email per person (from
  no-reply@, never mentioning the data source). Options: weekly or daily, and an unsubscribe link.
- **To decide:** included in every plan or only higher plans? Limit on how many alerts per user?
- Answer:

---

## Answered

- **Source kept private (2026-12-14):** no source name in customer-facing text; filing ID hidden
  from customers; statuses shown as Cleared / In review / Objection raised / Closed. Source column
  and IDs are admin-only. *(Done.)*
- **Contact emails (2026-12-14):** a contact_email per site, filled in by contact editors (a list in
  Team & access) on a dedicated contact page. Not shown to customers. *(Done in the prototype.)*

- **Customer price versions and plans (2026-12-14):** Admins can put any company on any price
  version (and change its plan within that version); it's logged. Plans can be added, and removed
  when no current-version company is on them. Price versions with no companies can be deleted;
  an old version's customers can be moved to current prices early. *(Done.)*
- **Banner levels (2026-12-14):** Info (grey, dismissible), action needed (amber, countdown,
  stays until fixed) and urgent (red, payment). Price changes are info with a "+$50/mo" tag.
  *(Done; the screens page shows all three.)*

- **Price versions include slots (2026-12-10):** A new version is made when prices, users
  included, the yearly discount, slot rules or overrides change. Each version's breakdown shows
  slots per state and the states (with slots bought) for every company on it. *(Done.)*
- **Admin "Preview as" (2026-12-10):** Admins can open the lead finder as any account state, or
  as a specific company, from the admin header or a company's panel. *(Done.)*

- **Slot overrides (2026-12-10):** The Override list only offers slot counts used in the slot
  rules. "Custom number…" allows any other count but needs a reason, and shows who set it.
  New counts for everyone go in the rules (Slot rules → "+ Add a tier"). *(Done.)*

- **Source column (2026-12-10):** Only VE owners and admins see the Source column, its filter and
  the CSV "Lead Source" column. Customers don't. *(Done.)*
- **Change log and billing history (2026-12-10):** Each company has a History section on the admin
  page: payments and every change, with who made it. *(Done.)*
- **Price history (2026-12-10):** The admin Pricing tab lists every price version and which
  customers are still on it, with the date they move to the current price. *(Done.)*

- **#26 Admin screen (2026-12-10):** Built (admin.html). Company admins (customers) can add and
  remove their own users; only VE staff change plans and states. Owners pavan.iiml@gmail.com
  and kpgreen3@gmail.com see everything and decide who else is an admin (Team & access tab).
- **Price changes (2026-12-10):** Existing customers keep their price until renewal.
- **Slots (2026-12-10):** Based on each state's projects in the last 3 months, editable by
  admins, with a "?" tooltip explaining slots to customers. Limits still to agree (#28).

- **No people or company details (2026-12-10):** The app shows the project site only. Contact
  names, phones, emails, company names and company category are removed. This also settles
  #8, #12 and Kyle's "permit filer name" idea. *(Done.)*
- **#1 Start date (2026-12-10):** Keep the FAA submitted date as "Estimated Start Date", with a
  tooltip explaining it. Added "Estimated End Date" from the end of the work schedule. *(Done.)*
- **#3 What a lead is (2026-12-10):** One row per site. Earliest submitted date as the start,
  latest end date as the end. Don't show the number of cranes or filings. *(UI done; the merge
  itself happens in the scraper.)*
- **#4 Lookback (2026-12-10):** Keep all history in the database. Users see projects submitted
  in the last 90 days. *(Filter now offers 30/60/90 days, default 90.)*
- **#5 Statuses (2026-12-10):** Show every status; all count as leads.
- **#7 Duplicates across sources (2026-12-10):** Merge into one lead.
- **#11 Free tier (2026-12-10):** No free tier. Upselling extra states may come later. No change for now.
- **#13 Accounts (2026-12-10):** Company accounts that can grow to several seats, controlled at
  company level, plus an admin screen for VE staff (#26).
- **#15 Parent-company line (2026-12-10):** "by Value Engineering". *(Done.)*
- **#19 Sign-in (2026-12-10):** Email + password plus "Sign in with Google" for now.
- **#20 Profile (2026-12-10):** Company, phone and job title are optional. Company is guessed from
  the email domain; one company can have several domains, and free-mail domains (gmail.com etc.)
  are ignored.
- **#21 Saved views (2026-12-10):** Must work across devices, so they move to the user's account
  when the backend exists. Today they are kept in the browser only.
- **Rows per page (2026-11-30):** 20, 50 or 100, default 20. *(Done.)*
- **Filter and sort on every column (2026-11-30):** Done through the ▾ menu in each column header.
  Any filter or sort change goes back to page 1.
- **Saved views (2026-11-30):** Save search, filters and sort as named views, and ★ one as the default. *(Done.)*
- **Source filter (2026-11-30):** Its own "Data source" section in Filters. *(Done.)*
- **Login and profile (2026-11-30):** Placeholder login, profile and Contact us. *(Done, no real sign-in yet.)*
- **Color scheme (2026-11-30):** Charcoal + coral is the default. The other themes stay in the Theme menu for now.
- **Permit types (2026-11-29):** Keep Bridge and Road. Any new type found in the data is added automatically.
- **FAA regions (2026-11-29):** Keep WTE and WTW in addition to the 9 regions for now.
- **Refresh (2026-11-29):** Daily.
- **Data source (2026-11-29):** Add a Source column, since more sources are coming. *(Done.)*
