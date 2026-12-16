# QA (test) environment

A full copy of VE Leads for trying changes before they reach the live site. Set up 2026-12-16.

|  | Live | QA |
| --- | --- | --- |
| Website | https://ve-leads.pavan-iiml.workers.dev | https://ve-leads-qa.pavan-iiml.workers.dev |
| Database | Supabase project "VE Lead Gen" (`qnfggixssqzrfhjjfqyv`) | Supabase project "VE Leads QA" |
| Loader keys | `.env` | `.env.qa` (same layout; never committed) |
| Upload leads | `python3 -m loader publish` (also part of `run`) | `python3 -m loader publish --qa` |
| Who can open it | Cloudflare Access "VE team" (Pavan, Kyle) | Same |
| Badge on the page | none (red "LIVE data" when opened on this Mac) | orange "QA · test data" |

The same files serve both sites: `ve-leads/config.js` picks the database from the address the
page is opened at. On this Mac (localhost) pages use **QA**; to look at live data locally, run
`localStorage.veDb = "live"` in the browser console and reload (`"qa"` to switch back).

## The rule

Every change goes to QA first, and to live only after it checks out:
1. **Database changes:** run the new `supabase/migrations/NNNN_*.sql` in the QA project, test,
   then run the same file in live.
2. **Pages:** `python3 deploy/build_site.py`, upload `site/` to **ve-leads-qa**, test, then upload
   the same folder to **ve-leads**.
3. **Data:** `publish --qa` whenever QA needs fresh leads (it isn't automatic).

## Test accounts (QA only)

QA has fixed test accounts that sign in with a password, so tests don't need an emailed code.
Their passwords are in `.env.qa` on this Mac only. Live never has password accounts.

| Account | What it checks |
| --- | --- |
| Staff (owner) | Everything, incl. staff-only sites and details |
| Customer, 2 states, active | Sees only those 2 states, categories only, no staff-only sites |
| Customer, plan ended | Sees no leads |

To check something on live as a customer, invite a `pavan.iiml+name@gmail.com` address
(Gmail delivers it to Pavan's inbox) and sign in with the emailed code.

## Setting it up (once)

**Supabase**
1. New project in the same organization: name "VE Leads QA", region East US (Ohio).
2. Project Settings → API Keys: the Project URL and publishable key go in `ve-leads/config.js`
   (the `QA` block). The secret key goes in `.env.qa` in the project folder:
   ```
   SUPABASE_URL=https://<qa-project>.supabase.co
   SUPABASE_SECRET_KEY=<sb_secret_…>
   ```
3. SQL Editor: run every file in `supabase/migrations/` in number order.
4. Authentication, same as live:
   - URL Configuration: Site URL `https://ve-leads-qa.pavan-iiml.workers.dev`; Redirect URLs
     `http://localhost:8765/**` and `https://ve-leads-qa.pavan-iiml.workers.dev/**`.
   - Sign In / Providers: "Allow new users to sign up" off; "Confirm email" on.
   - Emails → SMTP Settings: same as live (no-reply@ sender, Gmail, projects@ app password).
   - Emails → Templates → Magic Link: same code template as live.
5. Upload test data: `python3 -m loader publish --qa`, then create the test accounts.

**Cloudflare**
1. Workers & Pages → Create application → upload assets, name **ve-leads-qa**, drag in `site/`.
2. Its Settings → turn on Cloudflare Access for the workers.dev address, with the "VE team"
   policy (Pavan, Kyle).

Free plan note: QA is the second of the two free Supabase projects. A paused QA project
(7 days without use) can be restored from the dashboard; nothing is lost.
