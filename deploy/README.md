# Private preview site

A copy of the prototype on the internet, so you, Kyle and a few testers can open it from
anywhere. **Private:** only email addresses you list can get past the front door.
This is step 3 of `docs/GO_LIVE.md`, done early as a preview. It is not the paid product yet.

## Why private

Until the pages read from the database (GO_LIVE step 2), the preview still uses the prototype's
files: `leads.json` holds every state, and sign-in is the prototype's "type any email". So the
whole site sits behind a gate that only lets listed emails in. The staff file
(`leads_admin.json`) is never uploaded.

## Chosen host: Cloudflare Pages + Cloudflare Access

- **Cloudflare Pages** hosts the files: free, fast, no tools to install (upload in the browser).
- **Cloudflare Access** is the gate: visitors enter their email, get a one-time code, and only
  listed emails get in. Free for up to 50 people.
- You get an address like `https://ve-leads.pages.dev`; a real domain can be added later.

(Vercel and Netlify also host for free, but their password protection is a paid feature.)

## One-time setup (you; about 15 minutes)

Cloudflare's screens change now and then; if a label differs, look for the nearest match.

1. **Create a Cloudflare account** at cloudflare.com (free plan). As with Supabase, a business
   email is better long-term; you can add Kyle later.
2. **Make the upload folder.** In Terminal, in the project folder:
   ```bash
   python3 deploy/build_site.py
   ```
   This creates `site/` (about 3 MB, without the staff file).
3. **Create the site:** Cloudflare dashboard → **Workers & Pages** → **Create** → **Pages** →
   **Upload assets** (direct upload). Name the project (e.g. `ve-leads`), drag in the **`site`**
   folder, click **Deploy**.
4. **Put up the gate:** Cloudflare dashboard → **Zero Trust** (first time: pick the free plan and a
   team name) → **Access** → **Applications** → **Add an application** → **Self-hosted**.
   - Application domain: your `*.pages.dev` address from step 3 (e.g. `ve-leads.pages.dev`).
   - Policy: **Allow**, rule **Emails** → add pavan.iiml@gmail.com, kpgreen3@gmail.com and any testers.
   - Login method: **One-time PIN** (the default).
5. **Test:** open the address in a private browser window. You should see a Cloudflare page asking
   for your email, then the app. Try an email that isn't listed: it should be refused.

Tell Claude when it's done, and the address; Claude can then check the gate from outside.

## Updating the site after a loader run

```bash
python3 deploy/build_site.py
```

Then in Cloudflare → your Pages project → **Create deployment** → drag in `site/` again.
(Later this becomes automatic, when the pages read from the database instead of files.)
