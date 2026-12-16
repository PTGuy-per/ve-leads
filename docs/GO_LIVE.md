# Going live: plan and checklist

Written 2026-12-14. What it takes to turn the prototype (pages in `ve-leads/`, data from
`loader/`) into a live service customers pay for. Suggested order; each step lists what "done" means.

## Where we are

| Part | Today (prototype) | Live |
| --- | --- | --- |
| Pages | Files on this Mac, opened at localhost | Hosted at a real web address (e.g. app.veleads.com) |
| Lead data | `leads.json` / `leads_admin.json` files | A database; each user gets only what their plan and role allow |
| Sign-in | Type any email, no password | Real sign-in (email link or Google) |
| Companies, prices, staff, contacts, notes | Saved in each browser only | Saved in the database, shared by everyone |
| Payments | Not connected | Stripe checkout, card updates, renewals |
| Loader | Run by hand on this Mac | Runs weekly by itself, writes to the database |

## Must fix before any customer sees it (security)

These are fine for a prototype but **must not** go live as they are:

1. **Admin data only for staff.** Today anyone who knows the address `leads_admin.json` can open
   it. Live: the server only sends admin data to signed-in owners and admins.
2. **Customers only get their own states.** Today the page hides other states, but the file
   holds every state. Live: the server sends only the states on the customer's plan.
3. **Contact emails only for contact editors, admins and owners**, enforced by the server.
4. **Roles enforced by the server.** Today the owner list is in `pricing.js` and staff lists are in
   the browser, so anyone could edit them. Live: roles live in the database.
5. **No source details in anything customers can reach** (already true of `leads.json`; keep it so).

All five come from one change: the pages ask the server for data, and the server checks who's
asking (step 3 below).

## Steps

### 1. Decisions with Kyle (no build work)
Prices and slot tiers (#28, #40), account rules (#29), which project types count (#39),
descriptions and filing date shown or not (#38, #41), business setup and who owns the Stripe
account (#25). **Done:** answers written in OPEN_QUESTIONS.md.

### Done so far (2026-12-14)
- Supabase project created; tables and access rules live; role check passed (supabase/README.md).
- Loader uploads the weekly lead list to Supabase and backs up to Google Drive.
- Private preview site: files ready (deploy/README.md); Cloudflare account and gate to set up.
- Kyle's project groups applied; wind turbines added; weekly report email (needs a Gmail app password in .env).

### 2. Accounts to open (Pavan/Kyle, about an hour)
- **Domain name** (e.g. veleads.com), about $15/year.
- **Supabase** (database + sign-in): free to build; Pro ($25/month) once customers pay (backups).
- **Hosting for the pages:** Vercel, Netlify or Cloudflare Pages; free tier is enough to start.
- **Stripe** in the business's name (needs the business details from #25).
- **Email sending** (for sign-in links and notices): Resend or Postmark; free tiers to start.
Claude can't create accounts or enter payment details; these are yours to open.

### 3. Database and server rules
Tables for sites, filings, companies, users, plans, price versions, slot rules, staff, contact
emails, notes and saved views (outlined in PRICING_NOTES.md "Backend tables"). Access rules so
each person only gets what their role and plan allow (the five must-fixes). **Done:** the pages
read from the database instead of files and browser storage; a customer account can't fetch
another state's leads or any admin data.

### 4. Real sign-in
Email link or Google sign-in. Company matched by email domain (#23). Owners, admins and contact
editors set in the database. **Done:** sign in, sign out, and roles work across devices.

### 5. Loader writes to the database
Same loader, but `build` writes sites into the database instead of files. **Done:** a weekly run
updates what customers see without touching any files.

### 6. Payments
Stripe checkout for plans, the billing portal for card changes, and Stripe's messages
(paid, failed, cancelled) updating the account status. The account banners already designed
(trial, payment due, renewal notices) then run on real data. **Done:** a test card can buy a
plan, fail a payment and cancel, and the app reacts each time.

### 7. Emails
Sign-in links, payment failed, trial ending, 30-day renewal notices. **Done:** each is sent and
looks right.

### 8. Scheduling the loader
Weekly, without your Mac: a scheduled cloud job (GitHub Actions or the host's scheduler).
First test that the source doesn't block cloud servers; if it does, keep running it from the Mac
on a schedule. **Done:** four weekly runs in a row with no one touching it.

### 9. Legal and trust
Terms of service, privacy policy, cookie notice; a support email. **Done:** linked in the app.

### 10. Pilot
A few friendly customers for 2–4 weeks before announcing. **Done:** their feedback is in and the
loader has run unattended for a month.

## Rough running cost at launch

About **$40–60/month**: Supabase Pro $25, domain ~$1, hosting and email on free tiers, plus Stripe's
per-payment fee (about 2.9% + 30¢).
