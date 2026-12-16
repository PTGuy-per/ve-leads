# Supabase (the live database)

Project: `qnfggixssqzrfhjjfqyv`, region East US (Ohio), created 2026-12-14.
Public settings the web pages use are in [`ve-leads/config.js`](../ve-leads/config.js).

## Keys: which is which

| Key | Where it lives | Share it? |
| --- | --- | --- |
| Project URL | `ve-leads/config.js` | Fine, it's public |
| Publishable key (`sb_publishable_…`) | `ve-leads/config.js` | Fine, it's meant for web pages; the access rules decide what it can read |
| Secret key (`sb_secret_…`) | Only in `.env` on the Mac that runs the loader (never committed) | **Never.** Not in chat, not in pages, not in Git |
| Database password | Your password manager | **Never** |

## Setting up the tables (once)

1. In Supabase, open **SQL Editor** → **New query**.
2. Open [`migrations/0001_initial.sql`](migrations/0001_initial.sql), copy all of it, paste it in.
3. Click **Run**. It should end with "Success. No rows returned".
4. Check **Table Editor**: you should see 12 tables (`companies`, `sites`, `staff_roles`, …), each
   marked as protected by RLS. `staff_roles` has the two owners; `pricing_versions` has versions 1 and 2.

If it shows an error, copy the error message (not any keys) and send it over.

Each later change to the database gets a new numbered file in `migrations/` and is run the same
way, in order. Never edit a file that has already been run.

## Who can see what

Enforced by the database (Row Level Security), so it holds even if someone opens the page's code:

| Who | Can see |
| --- | --- |
| Anyone, not signed in | Plan prices, projects per state (for the plans page) |
| Customer | Only sites in their plan's states, only while the account has access (trial, active, 14 days' grace after a failed payment, or until a cancelled plan ends); their own company; their own notes and saved views |
| Contact editor | All sites (name and place) and contact emails. Nothing about customers, pricing or source details |
| Admin | Everything. Can add and remove contact editors |
| Owner | Everything. Can add and remove admins |

Staff-only details (filing IDs, source, original wording, sponsor names) are in a separate table,
`site_admin`, that only admins and owners can read.

## The loader's key (later)

When the loader starts uploading sites, it needs the secret key. Create a file named `.env` in
the project folder ("LeadGen tool") yourself, containing:

```
SUPABASE_URL=https://qnfggixssqzrfhjjfqyv.supabase.co
SUPABASE_SECRET_KEY=<paste the sb_secret_ key here>
```

`.env` is in `.gitignore`, so it never goes to GitHub. Don't paste the key into chat.

## Sign-in (set up 2026-12-16)

- **How:** email only. People type their email on `login.html`, get a code and a link from
  `VE Leads <no-reply@valueengineersllc.com>` (custom SMTP through Gmail, projects@ account), and
  sign in with either. No passwords. The code lives in `ve-leads/auth.js`.
- **Who:** sign-ups are switched off. Only people invited under **Authentication → Users** can
  sign in. New people should click **Accept invitation** first, then sign in with a code.
- **Signed out:** the lead finder, admin and contacts pages send signed-out visitors to
  `login.html`, and bring them back to the same page afterwards. The plans page stays public.
- **How long a sign-in lasts:** customers sign in again every **30 days**, VE staff (owners,
  admins, contact editors) every **7 days**, counted from their last code or link. There is no
  idle timeout. This is enforced in the page (`auth.js`), because Supabase's own session limits
  need the paid plan.
- **Email template:** Authentication → Emails → Templates → Magic Link includes the code
  (`{{ .Token }}`) and the link (`{{ .ConfirmationURL }}`).

## Free plan: gaps and dependencies (kept up to date)

What we rely on Supabase for, and what the Free plan does not give us. Decision on moving to Pro
($25/month) is open question #52 in `ve-leads/OPEN_QUESTIONS.md`.

**What depends on Supabase being up**

| Part | Depends on | If Supabase is down or paused |
| --- | --- | --- |
| Sign-in (all pages except plans) | Supabase Auth + custom SMTP (Gmail, projects@) | Nobody can sign in; signed-in people keep their session until it needs renewing (hourly) |
| Lead finder, contacts page | `sites`, `site_admin`, `lead_meta` (since 2026-12-16; no leads file on the site any more) | "Couldn't load leads". A copy kept in the browser from the same week still shows |
| Plans page slot counts | `state_volumes` | Counts missing |
| Weekly loader upload | Secret key in `.env` on Pavan's Mac | Upload fails; the run log and weekly report say so; the live data stays as it was |
| Sign-in emails | Gmail SMTP with the projects@ app password | No codes arrive. Gmail limit ~2,000 emails a day |

**Gaps on the Free plan**

| Gap | Effect for us | Today's workaround | Fixed by |
| --- | --- | --- | --- |
| No backups | A bad change or deleted row can't be restored | Loader data (sites) can be re-uploaded from the Mac any time; hand-entered data (companies, contacts, notes) has no copy | Pro (daily backups) |
| Paused after 7 days without activity | Site stops working until someone un-pauses it in the dashboard | Weekly loader upload should count as activity | Pro |
| 5 GB downloads a month | ~1,000–5,000 full lead-finder loads a month | Leads kept in the browser until the weekly data changes | Pro (250 GB) |
| No server-side session limits | Sign-in time limits can't be enforced by Supabase | 30-day (customers) / 7-day (staff) limit enforced in the page (`auth.js`) | Pro (Authentication → Sessions) |
| No branching / preview databases | No built-in test copy | A second free project as QA (planned) | Pro + branching, or keep the QA project |
| Gmail SMTP is meant for personal mail | Supabase warns deliverability may suffer at volume | Fine at our volume | A sending service (Resend, Postmark), a 5-minute change |
| 2 free projects per account | Live + QA uses both | — | Pro |

**Not yet in the database (still in the browser or on the Mac)**
- Companies, plans and their states, users per company, pricing edits, contact editors, saved
  views, notes: still saved in each browser (prototype). Moving them is the next part of step 2.
  Until then no real customer account can be given access to any state.
- Project type decisions (admin page "Project types" tab): saved on Pavan's Mac only
  (`loader/type_choices.json`), so they work on localhost, not on the hosted site.
