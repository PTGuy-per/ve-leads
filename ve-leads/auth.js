// Real sign-in (Supabase Auth). Every page loads this after config.js and pricing.js.
//
// How it works:
//  - Sign-in is by email only: we email a 6-digit code and a link (from no-reply@). No passwords.
//  - New sign-ups are switched off in Supabase, so only people we invited can sign in.
//  - Supabase keeps the signed-in session in this browser. The rest of the pages still read the
//    small "veUser" record (email + name), so this file keeps that record in step with the session:
//    no session means no veUser. What each person may READ is enforced by the database itself
//    (Row Level Security), not by this file.
(function(){
  const C = window.VE_CONFIG || {};
  if (!window.supabase || !C.supabaseUrl) { console.warn("VE auth: Supabase library or config missing"); return; }

  // Which database is this? A badge on QA, and on this Mac, so test and live are never confused.
  const onMac = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);
  if (C.env === "qa" || onMac) document.addEventListener("DOMContentLoaded", () => {
    const b = document.createElement("div");
    const qa = C.env === "qa";
    b.textContent = qa ? "QA · test data" : "LIVE data";
    b.title = qa ? "This is the test copy (QA). Changes here don't affect the live site."
                 : "This Mac is using the LIVE database. Switch back to QA: localStorage.veDb = 'qa', then reload.";
    b.style.cssText = `position:fixed;left:10px;bottom:10px;z-index:99999;padding:4px 10px;border-radius:999px;font:600 11px/1.4 -apple-system,Segoe UI,Arial,sans-serif;color:#fff;background:${qa ? "#ef6c00" : "#c62828"};box-shadow:0 2px 8px rgba(0,0,0,.2);pointer-events:auto`;
    document.body.appendChild(b);
  });
  const ref = new URL(C.supabaseUrl).hostname.split(".")[0];
  const TOKEN_KEY = `sb-${ref}-auth-token`;
  const readJSON = k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch(e){ return null; } };

  // 0) Time limit on a sign-in (decided 2026-12-16): customers sign in again every 30 days,
  //    VE staff (owners, admins, contact editors) every 7 days. Counted from the last time they
  //    typed a code or clicked an email link, not from their last visit. Checked on every page
  //    load, before Supabase starts, so an old sign-in is never used.
  const DAY = 864e5, LIMIT_CUSTOMER = 30 * DAY, LIMIT_STAFF = 7 * DAY;
  let expired = false;
  (function(){
    const t = readJSON(TOKEN_KEY), u = t && t.user;
    if (!u || !u.last_sign_in_at || typeof adminRole !== "function") return;   // sign-in page: checked on the next page
    const staff = (typeof canEditContacts === "function" ? canEditContacts(u.email) : !!adminRole(u.email));
    if (Date.now() - Date.parse(u.last_sign_in_at) > (staff ? LIMIT_STAFF : LIMIT_CUSTOMER)) {
      localStorage.removeItem(TOKEN_KEY); localStorage.removeItem("veUser"); expired = true;
      try { caches.delete("ve-leads-data"); } catch(e) {}
    }
  })();

  const sb = window.supabase.createClient(C.supabaseUrl, C.supabaseKey, {
    auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true },
  });
  window.VE_SB = sb;
  const cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";

  function userRecord(u, old){
    const email = String(u.email || "").toLowerCase();
    const md = u.user_metadata || {};
    const local = email.split("@")[0].split(/[._-]/);
    const same = old && old.email === email;
    return {
      email,
      first: md.first || (same && old.first) || cap(local[0]),
      last:  md.last  || (same && old.last)  || (local.length > 1 ? cap(local[1]) : ""),
    };
  }
  function writeUser(u){
    const rec = u ? userRecord(u, readJSON("veUser")) : null;
    rec ? localStorage.setItem("veUser", JSON.stringify(rec)) : localStorage.removeItem("veUser");
    return rec;
  }

  // 1) Right away (before the page's own code runs): match veUser to the stored session.
  const stored = readJSON(TOKEN_KEY);
  const signingInFromLink = /access_token=|[?&]code=|error_description=/.test(location.hash + location.search);
  if (stored && stored.user) writeUser(stored.user);
  else if (!signingInFromLink) localStorage.removeItem("veUser");

  // Pages other than the sign-in and plans pages are for signed-in people only:
  // send everyone else to login.html before anything (like leads) is shown.
  const here = location.pathname.split("/").pop() || "index.html";
  function toLogin(){
    document.documentElement.style.visibility = "hidden";
    location.replace("login.html?next=" + encodeURIComponent(here + location.search) + (expired ? "&again=1" : ""));
  }
  const PUBLIC = !!window.VE_PUBLIC_PAGE;
  if (!PUBLIC && !(readJSON("veUser") || {}).email && !signingInFromLink) { toLogin(); return; }

  // 2) Then check with Supabase that the session is still valid, and react to sign-in / sign-out.
  let reloading = false;
  const reload = () => { if (!reloading) { reloading = true; location.reload(); } };
  sb.auth.onAuthStateChange((event, session) => {
    const before = readJSON("veUser");
    if (session && session.user) {
      const rec = writeUser(session.user);
      if (signingInFromLink && location.hash) history.replaceState(null, "", location.pathname + location.search);
      if (!PUBLIC && (!before || before.email !== rec.email)) setTimeout(reload, 0);   // just signed in: redraw for this person
    } else if (event === "SIGNED_OUT" || event === "INITIAL_SESSION") {
      writeUser(null);
      if (!PUBLIC) toLogin();                 // e.g. an expired email link, or signed out
      else if (before) setTimeout(reload, 0);
    }
  });
  if (stored) sb.auth.getUser().then(({ data, error }) => {
    // Sign out only when Supabase itself says the session is no good (expired, account removed).
    // A network hiccup, or the page moving on mid-check, is not a reason to sign anyone out.
    const rejected = error && (error.status === 401 || error.status === 403 || /session|jwt|token|user/i.test(String(error.name || "") + " " + String(error.code || "")) && !/fetch|network/i.test(String(error.message || "")));
    if (rejected) sb.auth.signOut({ scope: "local" });   // expired or removed account
  });

  // Helpers for the pages.
  const home = () => location.origin + location.pathname;
  window.VE_AUTH = {
    // Step 1: email a code + link. Only invited people get one (sign-ups are off in Supabase).
    async sendCode(email){
      const { error } = await sb.auth.signInWithOtp({
        email: String(email).trim().toLowerCase(),
        options: { shouldCreateUser: false, emailRedirectTo: home() },
      });
      if (!error) return { ok: true };
      const m = String(error.message || "");
      if (/signups? not allowed|not found|otp_disabled/i.test(m) || error.status === 422)
        return { ok: false, msg: "This email doesn't have access yet. Contact us and we'll set you up." };
      if (/rate|seconds|too many/i.test(m) || error.status === 429)
        return { ok: false, msg: "Please wait a minute before asking for another code." };
      return { ok: false, msg: "Couldn't send the email. Please try again in a minute." };
    },
    // Step 2: check the code from the email.
    async verifyCode(email, code){
      const { data, error } = await sb.auth.verifyOtp({
        email: String(email).trim().toLowerCase(), token: String(code).replace(/\s/g, ""), type: "email",
      });
      if (error || !data.session) return { ok: false, msg: "That code didn't work. Check it, or ask for a new one." };
      writeUser(data.session.user);
      return { ok: true };
    },
    async signOut(){
      try { await sb.auth.signOut(); } catch(e) {}
      try { await caches.delete("ve-leads-data"); } catch(e) {}   // the leads kept in this browser
      localStorage.removeItem("veUser");
    },
    // Names are kept on the account, so they follow the person to other browsers.
    async saveName(first, last){
      const { data, error } = await sb.auth.updateUser({ data: { first, last } });
      if (!error && data.user) writeUser(data.user);
      return !error;
    },
  };
})();
