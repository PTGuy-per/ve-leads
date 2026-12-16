// Public connection settings for the VE Leads databases (Supabase).
// Both values are meant to be visible in web pages; what each person can read is decided by
// Row Level Security rules in the database (supabase/migrations/). Never put a secret key here.
//
// Two databases (see deploy/QA.md):
//   live  the real one, used by https://ve-leads.pavan-iiml.workers.dev
//   qa    the test copy, used by https://ve-leads-qa.pavan-iiml.workers.dev and by this Mac (localhost).
//         On localhost you can switch to live for a check: localStorage.veDb = "live" (and back: "qa").
(function(){
  const LIVE = {
    env: "live",
    supabaseUrl: "https://qnfggixssqzrfhjjfqyv.supabase.co",
    supabaseKey: "sb_publishable_Ez0JPCui0SUX4tG25U9yeA_Bir_wigB",
  };
  const QA = {
    env: "qa",
    supabaseUrl: "https://mhmgzrchyuujsmpvvfgx.supabase.co",   // "VE Leads QA" project
    supabaseKey: "sb_publishable_gXLctu71Bu9FYLv4eTZzHg_xYMZNuqk",
  };
  const host = location.hostname;
  const local = host === "localhost" || host === "127.0.0.1";
  let pick = LIVE;
  if (host.startsWith("ve-leads-qa.")) pick = QA;
  else if (local) { let o = null; try { o = localStorage.getItem("veDb"); } catch(e){} pick = o === "live" ? LIVE : QA; }
  if (!pick.supabaseUrl) pick = LIVE;   // QA not set up yet
  window.VE_CONFIG = pick;
})();
