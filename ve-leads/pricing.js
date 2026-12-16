// Shared by plans.html (customer), admin.html (VE staff), contacts.html and index.html (the lead finder).
// Pricing, companies and the team list live in the database (Supabase, since 2026-12-17): pages
// call `await VE_DATA.ready()` first, then use the same load/save functions as before. Saves go to
// the database in the background, one at a time. The customer's own subscription (veSub, used by
// plans.html before Stripe) is still kept in the browser.

const STATE_NAMES = {
  AL:"Alabama", AK:"Alaska", AZ:"Arizona", AR:"Arkansas", CA:"California", CO:"Colorado",
  CT:"Connecticut", DE:"Delaware", DC:"District of Columbia", FL:"Florida", GA:"Georgia",
  HI:"Hawaii", ID:"Idaho", IL:"Illinois", IN:"Indiana", IA:"Iowa", KS:"Kansas", KY:"Kentucky",
  LA:"Louisiana", ME:"Maine", MD:"Maryland", MA:"Massachusetts", MI:"Michigan", MN:"Minnesota",
  MS:"Mississippi", MO:"Missouri", MT:"Montana", NE:"Nebraska", NV:"Nevada", NH:"New Hampshire",
  NJ:"New Jersey", NM:"New Mexico", NY:"New York", NC:"North Carolina", ND:"North Dakota",
  OH:"Ohio", OK:"Oklahoma", OR:"Oregon", PA:"Pennsylvania", RI:"Rhode Island",
  SC:"South Carolina", SD:"South Dakota", TN:"Tennessee", TX:"Texas", UT:"Utah", VT:"Vermont",
  VA:"Virginia", WA:"Washington", WV:"West Virginia", WI:"Wisconsin", WY:"Wyoming",
};
const CODE_OF_NAME = Object.fromEntries(Object.entries(STATE_NAMES).map(([k, v]) => [v, k]));
const ALL_STATE_CODES = Object.keys(STATE_NAMES).sort((a, b) => STATE_NAMES[a].localeCompare(STATE_NAMES[b]));

// What the database gave this page (filled by VE_DATA.ready(), at the end of this file)
const VE_CACHE = {loaded: false, error: null, pricing: null, history: [], companies: null, staff: []};

// ---------- who can open the admin page ----------
// The team list is the database's staff_roles table: owner, admin, or editor (= contact editor).
// Owners are the only ones who can add or remove admins (enforced by the database too).
// OWNER_EMAILS is only a fallback for the first moment of a page load, before the database answers.
const OWNER_EMAILS = ["pavan.iiml@gmail.com", "kpgreen3@gmail.com"];
const ROLE_KEY = "veRole";   // last known role of the signed-in person (used by auth.js at startup)
function signedInUser(){ try { return JSON.parse(localStorage.getItem("veUser") || "null"); } catch(e){ return null; } }
const normEmail = e => String(e || "").trim().toLowerCase();
function staffRoleOf(email){
  const e = normEmail(email); if (!e) return null;
  if (VE_CACHE.loaded) { const s = VE_CACHE.staff.find(x => x.email === e); return s ? s.role : null; }
  try { const r = JSON.parse(localStorage.getItem(ROLE_KEY) || "null"); if (r && r.email === e) return r.role; } catch(e){}
  return OWNER_EMAILS.includes(e) ? "owner" : null;
}
function adminRole(email){ const r = staffRoleOf(email); return r === "owner" || r === "admin" ? r : null; }
function isContactEditor(email){ return staffRoleOf(email) === "editor"; }
function canEditContacts(email){ return !!staffRoleOf(email); }
const staffList = role => VE_CACHE.staff.filter(s => !role || s.role === role)
  .map(s => ({email: s.email, role: s.role, added: (s.added_at || "").slice(0, 10), by: s.added_by}));
function loadStaff(){ return staffList("admin"); }
function loadEditors(){ return staffList("editor"); }
// Add or change someone's team role (owner/admin/editor), or remove them (role null)
function setStaffRole(email, role){
  const e = normEmail(email), me = signedInUser()?.email || null;
  VE_CACHE.staff = VE_CACHE.staff.filter(x => x.email !== e);
  if (role) VE_CACHE.staff.push({email: e, role, added_by: me, added_at: new Date().toISOString()});
  return veWrite(async sb => {
    const r = role ? await sb.from("staff_roles").upsert({email: e, role, added_by: me})
                   : await sb.from("staff_roles").delete().eq("email", e);
    if (r.error) throw r.error;
  });
}
// Contact emails per site: the database's site_contacts table (staff only; customers can't read it).
// fetchContacts() loads them once per page; saveContact() writes one. The database keeps the history.
const CONTACT_KEY = "veContacts";   // the old browser-only copy (before 2026-12-17), moved into the database once
let _contactsP = null;
function fetchContacts(){
  return _contactsP || (_contactsP = (async () => {
    const m = {};
    (await veAll(window.VE_SB, "site_contacts", "site_id")).forEach(r =>
      m[r.site_id] = {email: r.contact_email || "", by: r.updated_by || "", d: (r.updated_at || "").slice(0, 10)});
    VE_CACHE.contacts = m;
    // Emails typed on this browser before the move: add any the database doesn't have yet (never overwrite).
    // The old copy is kept under another name, not deleted.
    let local = {}; try { local = JSON.parse(localStorage.getItem(CONTACT_KEY) || "{}") || {}; } catch(e){}
    const fresh = Object.entries(local).filter(([id, c]) => c && c.email && !(id in m));
    for (const [id, c] of fresh) await saveContact(id, c.email);
    if (Object.keys(local).length) try { localStorage.setItem(CONTACT_KEY + "_moved", JSON.stringify(local)); localStorage.removeItem(CONTACT_KEY); } catch(e){}
    return m;
  })().catch(e => { _contactsP = null; throw e; }));
}
function loadContacts(){ return VE_CACHE.contacts || {}; }
// Save one site's email ("" clears it). Returns true when the database has it.
function saveContact(id, email){
  const me = normEmail(signedInUser()?.email) || null, v = normEmail(email);
  VE_CACHE.contacts = VE_CACHE.contacts || {};
  VE_CACHE.contacts[id] = {email: v, by: me || "", d: new Date().toISOString().slice(0, 10)};
  return veWrite(async sb => {
    const r = await sb.from("site_contacts").upsert({site_id: id, contact_email: v || null, updated_by: me, updated_at: new Date().toISOString()});
    if (r.error) throw r.error;
  });
}

// ---------- plans and slot rules (OPEN_QUESTIONS #9/#10) ----------
// A "slot" is one unit of a plan's state allowance. Quiet states use 1 slot; busier states
// use more, based on how many projects they had in the last 3 months (slotRule).
const PRICING_DEFAULT = {
  plans: [
    {id:"starter",  name:"Starter",  slots:5,    monthly:250,  seats:1,  blurb:"For a contractor working one region."},
    {id:"regional", name:"Regional", slots:25,   monthly:500,  seats:3,  blurb:"For firms working across several regions."},
    {id:"national", name:"National", slots:null, monthly:1000, seats:10, blurb:"Every state, now and as we add sources."},
  ],
  // projects in the trailing 3 months → slots. upTo:null = everything above.
  slotRule: [{upTo:30, slots:1}, {upTo:60, slots:2}, {upTo:null, slots:3}],
  overrides: {},          // {state: {slots, reason, by, d}} set by VE staff, beats the rule
  extraSeat: 29,          // per extra user, per month
  annualMonthsFree: 2,    // pay yearly: 12 months for the price of 10
  version: 1, since: "2026-12-17",   // starting prices (Kyle: $1,000 is the top, for all states)
};
const SLOT_HELP = "A slot is one unit of your plan's state allowance. Quieter states use 1 slot. Busier states use 2 or 3, based on how many projects they had in the last 3 months.";

const SUB_KEY = "veSub";
const clone = o => JSON.parse(JSON.stringify(o));
// The current price version (pricing_versions.is_current), from the database
function loadPricing(){ return Object.assign(clone(PRICING_DEFAULT), VE_CACHE.pricing ? clone(VE_CACHE.pricing) : {}); }
function savePricing(p){
  VE_CACHE.pricing = clone(p);
  return veWrite(async sb => {
    let r = await sb.from("pricing_versions").update({is_current: false}).eq("is_current", true).neq("version", p.version); if (r.error) throw r.error;
    r = await sb.from("pricing_versions").upsert(pvToDb(p, true)); if (r.error) throw r.error;
  });
}
function resetPricing(){ return savePricing({...clone(PRICING_DEFAULT), version: VE_CACHE.pricing?.version || PRICING_DEFAULT.version, since: VE_CACHE.pricing?.since || TODAY}); }

// Projects per state over the last 90 days, from the database (state_volumes, filled by the
// weekly loader; readable without signing in, for the plans page). VOL.q = 3 months, VOL.m = per month.
const VOL = {q:{}, m:{}, days:0};
async function loadVolumes(){
  if (!window.VE_SB) throw new Error("database not available");
  const { data, error } = await VE_SB.from("state_volumes").select("st,projects_90d");
  if (error) throw error;
  for (const r of data) { VOL.q[r.st] = r.projects_90d; VOL.m[r.st] = Math.round(r.projects_90d / 3); }
  VOL.days = 90;
  return VOL;
}
function ruleSlots(count, P){
  for (const t of P.slotRule) if (t.upTo == null || count <= t.upTo) return t.slots;
  return P.slotRule[P.slotRule.length - 1].slots;
}
const autoSlots = (st, P) => ruleSlots(VOL.q[st] || 0, P);
const overrideOf = (st, P) => { const o = P.overrides && P.overrides[st]; return o == null ? null : typeof o === "object" ? o : {slots: +o}; };
const slotCost = (st, P) => { const o = overrideOf(st, P); return o ? o.slots : autoSlots(st, P); };
const slotsUsed = (states, P, cost = st => slotCost(st, P)) => states.reduce((s, st) => s + cost(st), 0);
function ruleText(P){
  let lo = 0;
  return P.slotRule.map(t => { const s = t.upTo == null ? `${lo + 1}+` : `${lo === 0 ? "0" : lo + 1}–${t.upTo}`; lo = t.upTo; return `${s} projects → ${t.slots} slot${t.slots > 1 ? "s" : ""}`; }).join(" · ");
}

// Price of a subscription. billing: "monthly" | "annual"
function priceOf(plan, extraSeats, billing, P){
  const perMonth = plan.monthly + Math.max(0, extraSeats) * P.extraSeat;
  const months = billing === "annual" ? 12 - P.annualMonthsFree : 1;
  return {perMonth, due: perMonth * months, period: billing === "annual" ? "year" : "month",
          effectiveMonthly: billing === "annual" ? perMonth * months / 12 : perMonth};
}

// The signed-in customer's subscription: {plan, states, slotsAtPurchase, extraSeats, billing, since}
function loadSub(){ try { return JSON.parse(localStorage.getItem(SUB_KEY) || "null"); } catch(e){ return null; } }
function saveSub(s){ try { s ? localStorage.setItem(SUB_KEY, JSON.stringify(s)) : localStorage.removeItem(SUB_KEY); } catch(e){} }

const money = v => "$" + (Math.round(v * 100) / 100).toLocaleString("en-US", {minimumFractionDigits: v % 1 ? 2 : 0, maximumFractionDigits: 2});

// Show script errors on screen in the prototype, so a broken button is visible rather than silent
window.addEventListener("error", e => {
  let b = document.getElementById("jsErr");
  if (!b) { b = document.createElement("div"); b.id = "jsErr";
    b.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:99;background:#B3261E;color:#fff;padding:8px 12px;border-radius:8px;font:12px/1.4 system-ui;max-width:min(560px,calc(100% - 24px))";
    document.body && document.body.appendChild(b); }
  b.textContent = "Something went wrong on this page: " + e.message + " (line " + e.lineno + "). Please send this to the team.";
});

// ---------- dates ----------
const TODAY = new Date().toISOString().slice(0, 10);
const addDays = (iso, n) => new Date(new Date(iso + "T12:00:00Z").getTime() + n * 864e5).toISOString().slice(0, 10);
const daysBetween = (a, b) => Math.round((new Date(b + "T12:00:00Z") - new Date(a + "T12:00:00Z")) / 864e5);
const fmtUS = d => { if (!d) return ""; const [y, m, dd] = d.split("-"); return `${m}/${dd}/${y}`; };
const fmtLong = d => d ? new Date(d + "T12:00:00Z").toLocaleDateString("en-US", {month:"short", day:"numeric", year:"numeric", timeZone:"UTC"}) : "";

// ---------- price versions ----------
// Old prices are kept, because customers keep their price until renewal (decided 2026-12-10).
// Older versions (pricing_versions where is_current = false)
function loadHistory(){ return clone(VE_CACHE.history); }
function saveHistory(h){
  VE_CACHE.history = clone(h);
  return veWrite(async sb => {
    if (h.length) { const r = await sb.from("pricing_versions").upsert(h.map(v => pvToDb(v, false))); if (r.error) throw r.error; }
    const keep = [...h.map(v => v.version), VE_CACHE.pricing?.version].filter(v => v != null);
    const r = await sb.from("pricing_versions").delete().eq("is_current", false).not("version", "in", `(${keep.join(",") || 0})`);
    if (r.error) throw r.error;
  });
}
// The price list a company pays: its own version until renewal, else the current one
function versionOf(c, P){ if (!c.priceVersion || c.priceVersion === P.version) return P; return loadHistory().find(h => h.version === c.priceVersion) || P; }

// ---------- companies ----------
// Sample companies (fictional) for testing: the admin page can add them, named "… - test",
// with .test email domains so no real person ever matches them. Dates are relative to today.
function companySeed(){
  const T = TODAY;
  return [
    {id:"c1", name:"Contoso Builders", domains:["contoso.com","contosobuild.com"], plan:"regional", billing:"annual", priceVersion:1,
     states:["TX","OK","LA","AR","NM","CO"], slotSnap:{TX:3,OK:2,LA:1,AR:1,NM:1,CO:3}, extraSeats:1, status:"active", renews:addDays(T, 173), started:addDays(T, -192),
     users:[{name:"Sam Rivera", email:"sam@contoso.com", role:"admin", last:addDays(T,-1)},{name:"Lee Park", email:"lee@contosobuild.com", role:"member", last:addDays(T,-2)},{name:"Ana Gomez", email:"ana@contoso.com", role:"member", last:addDays(T,-10)}], notes:"",
     invoices:[{d:addDays(T,-192), text:"Regional, yearly (launch price)", amount:3490+250, status:"paid"}],
     log:[{d:addDays(T,-192), by:"System", text:"Signed up: Regional plan, yearly"},{d:addDays(T,-60), by:"pavan.iiml@gmail.com", text:"Extra seats 0 → 1"},{d:addDays(T,-60), by:"System", text:"Added state CO"}]},
    {id:"c2", name:"Northwind Cranes", domains:["northwindcranes.com"], plan:"starter", billing:"monthly", priceVersion:2,
     states:["FL","SC"], slotSnap:{FL:3, SC:1}, extraSeats:0, status:"active", renews:addDays(T, 25), started:addDays(T, -95),
     users:[{name:"Chris Doe", email:"chris@northwindcranes.com", role:"admin", last:T}], notes:"Asked about adding AL.",
     invoices:[{d:addDays(T,-95), text:"Starter, monthly", amount:129, status:"paid"},{d:addDays(T,-65), text:"Starter, monthly", amount:129, status:"paid"},{d:addDays(T,-35), text:"Starter, monthly", amount:129, status:"paid"},{d:addDays(T,-5), text:"Starter, monthly (moved to current price)", amount:149, status:"paid"}],
     log:[{d:addDays(T,-95), by:"System", text:"Signed up: Starter plan, monthly"},{d:addDays(T,-5), by:"System", text:"Renewed. Price moved from version 1 ($129) to version 2 ($149)"}]},
    {id:"c3", name:"Fabrikam Construction", domains:["fabrikam.com"], plan:"national", billing:"annual", priceVersion:2,
     states:[], slotSnap:{}, extraSeats:4, status:"past_due", renews:addDays(T, 5), started:addDays(T, -360), failedOn:addDays(T, -9),
     users:[{name:"Jo Kim", email:"jo@fabrikam.com", role:"admin", last:addDays(T,-9)},{name:"Pat Lane", email:"pat@fabrikam.com", role:"member", last:addDays(T,-20)}], notes:"Card declined. Stripe retries automatically.",
     invoices:[{d:addDays(T,-360), text:"National, yearly", amount:6990+1000, status:"paid"},{d:addDays(T,-9), text:"National, yearly (renewal)", amount:7990+1160, status:"failed"}],
     log:[{d:addDays(T,-360), by:"System", text:"Signed up: National plan, yearly"},{d:addDays(T,-9), by:"Stripe", text:"Payment failed (card declined). Status Active → Payment due"}]},
    {id:"c4", name:"Tailspin Towers", domains:["tailspintowers.com"], plan:"starter", billing:"monthly", priceVersion:2,
     states:["AZ","NV","UT"], slotSnap:{AZ:3, NV:1, UT:1}, extraSeats:0, status:"trial", renews:addDays(T, 10), started:addDays(T, -4),
     users:[{name:"Max Ford", email:"max@tailspintowers.com", role:"admin", last:addDays(T,-3)}], notes:"14-day trial.", invoices:[],
     log:[{d:addDays(T,-4), by:"System", text:"Started a 14-day trial: Starter"}]},
    {id:"c5", name:"Wingtip Steel", domains:["wingtipsteel.com"], plan:"starter", billing:"monthly", priceVersion:2,
     states:["OH","WV"], slotSnap:{OH:3, WV:1}, extraSeats:0, status:"cancelled", renews:addDays(T, 12), started:addDays(T, -48),
     users:[{name:"Riley Ng", email:"riley@wingtipsteel.com", role:"admin", last:addDays(T,-2)}], notes:"Cancelled: budget.",
     invoices:[{d:addDays(T,-48), text:"Starter, monthly", amount:149, status:"paid"},{d:addDays(T,-18), text:"Starter, monthly", amount:149, status:"paid"}],
     log:[{d:addDays(T,-48), by:"System", text:"Signed up: Starter plan, monthly"},{d:addDays(T,-6), by:"riley@wingtipsteel.com", text:"Cancelled. Access continues until the end of the paid month"}]},
  ];
}
function testCompanies(P){
  const dom = d => d.replace(/\.com$/, ".test");
  return companySeed().map(c => ({...c, id: crypto.randomUUID(), name: c.name + " - test", priceVersion: P.version,
    domains: c.domains.map(dom), users: c.users.map(u => ({...u, email: u.email.replace(/@(.+)$/, (m, d) => "@" + dom(d)), last: null}))}));
}
// Staff get every company; a customer gets only their own (the database decides)
function loadCompanies(){ return VE_CACHE.companies || []; }
function saveCompanies(list){ VE_CACHE.companies = list; return veWrite(sb => syncCompanies(sb, list)); }
function companyForEmail(email, list = loadCompanies()){
  const e = String(email || "").toLowerCase(), dom = e.split("@")[1];
  return list.find(c => c.users.some(u => u.email === e)) || list.find(c => dom && c.domains.includes(dom)) || null;
}

// ---------- what a company's users see about their account ----------
const GRACE_DAYS = 14;   // access continues this long after a failed payment
function accountNotices(c, P){
  if (!c) return [];
  const out = [];
  if (c.status === "past_due") {
    const until = addDays(c.failedOn || TODAY, GRACE_DAYS), left = daysBetween(TODAY, until);
    out.push(left >= 0 ? {kind:"past_due", level:"red", until, left, popup:true}
                       : {kind:"paused", level:"block", until});
  }
  if (c.status === "cancelled") {
    const left = daysBetween(TODAY, c.renews);
    out.push(left >= 0 ? {kind:"ending", level:"amber", until:c.renews, left} : {kind:"ended", level:"block", until:c.renews});
  }
  if (c.status === "trial") out.push({kind:"trial", level:"blue", until:c.renews, left:daysBetween(TODAY, c.renews)});
  if (c.status === "active" || c.status === "trial") {
    const toRenew = daysBetween(TODAY, c.renews);
    if (toRenew >= 0 && toRenew <= 30) {
      const changes = (c.states || []).map(st => ({st, from:(c.slotSnap || {})[st] ?? slotCost(st, P), to:slotCost(st, P)})).filter(x => x.from !== x.to);
      const plan = P.plans.find(p => p.id === c.plan);
      const newUsed = (c.states || []).reduce((s, st) => s + slotCost(st, P), 0);
      if (changes.length) out.push({kind:"tier", level:"amber", until:c.renews, left:toRenew, changes, overBy: plan && plan.slots != null ? Math.max(0, newUsed - plan.slots) : 0});
      const v = versionOf(c, P);
      if (v !== P) { const o = v.plans.find(p => p.id === c.plan), n = P.plans.find(p => p.id === c.plan);
        if (o && n && o.monthly !== n.monthly) out.push({kind:"price", level:"amber", until:c.renews, left:toRenew, from:o.monthly, to:n.monthly}); }
    }
  }
  return out;
}

// ---------- what makes a price version ----------
// Prices, users included, yearly discount, slot rules and overrides all change what a customer
// gets for their money, so a change to any of them makes a new version.
function pricingKey(x){
  const ov = Object.fromEntries(Object.entries(x.overrides || {}).map(([k, o]) => [k, typeof o === "object" ? o.slots : +o]).sort());
  return JSON.stringify([x.plans.map(p => [p.id, p.slots, p.monthly, p.seats]), x.extraSeat, x.annualMonthsFree, x.slotRule || PRICING_DEFAULT.slotRule, ov]);
}
// Slots per state under a given version (its own rules and overrides)
function slotTableFor(v){
  if (v.slotTable) return v.slotTable;
  const rules = {slotRule: v.slotRule || PRICING_DEFAULT.slotRule}, out = {};
  ALL_STATE_CODES.forEach(st => { const o = v.overrides && v.overrides[st]; out[st] = o != null ? (typeof o === "object" ? o.slots : +o) : ruleSlots(VOL.q[st] || 0, rules); });
  return out;
}

// ---------- admin "Preview as": sample accounts in each state ----------
const PREVIEWS = [
  {key:"active",   label:"Active, nothing to tell"},
  {key:"trial",    label:"Trial, 10 days left"},
  {key:"tier",     label:"Renewal: a state changes slots"},
  {key:"tierOver", label:"Renewal: no longer fits the plan"},
  {key:"price",    label:"Renewal: our price changes"},
  {key:"due",      label:"Payment due (first visit, popup)"},
  {key:"due2",     label:"Payment due (later visits)"},
  {key:"paused",   label:"Access paused after grace period"},
  {key:"ending",   label:"Cancelled, before the end date"},
  {key:"ended",    label:"Cancelled, after the end date"},
];
function previewCompany(key, P){
  const seed = Object.fromEntries(companySeed().map(c => [c.id, c])), T = TODAY;
  const c = clone({active:seed.c1, trial:seed.c4, tier:seed.c2, tierOver:seed.c2, price:seed.c1, due:seed.c3, due2:seed.c3, paused:seed.c3, ending:seed.c5, ended:seed.c5}[key] || seed.c1);
  const snapNow = () => Object.fromEntries(c.states.map(st => [st, slotCost(st, P)]));
  if (key === "active") { c.slotSnap = snapNow(); c.priceVersion = P.version; c.renews = addDays(T, 120); }
  if (key === "trial") c.slotSnap = snapNow();
  // Renewal samples: pick states so the plan fits today, and one state goes up a tier at renewal
  if (key === "tier" || key === "tierOver") {
    const plan = P.plans.find(p => p.id === c.plan), cap = plan && plan.slots != null ? plan.slots : 5;
    const bump = ALL_STATE_CODES.find(st => slotCost(st, P) === 2 && !overrideOf(st, P)) || ALL_STATE_CODES.find(st => slotCost(st, P) > 1);
    const ones = ALL_STATE_CODES.filter(st => st !== bump && slotCost(st, P) === 1 && !overrideOf(st, P));
    c.states = bump ? [bump] : []; c.slotSnap = bump ? {[bump]: slotCost(bump, P) - 1} : {};
    let bought = bump ? slotCost(bump, P) - 1 : 0;
    const target = key === "tier" ? cap - 1 : cap;   // "tier": still fits after the change; "tierOver": one slot over
    for (const st of ones) { if (bought >= target) break; c.states.push(st); c.slotSnap[st] = 1; bought++; }
  }
  if (key === "price") { c.slotSnap = snapNow(); c.priceVersion = 1; c.renews = addDays(T, 20); }
  if (key === "paused") c.failedOn = addDays(T, -(GRACE_DAYS + 3));
  if (key === "ended") c.renews = addDays(T, -3);
  c.preview = key;
  return c;
}

// ---------- neutral project status (customers never see the raw source wording) ----------
// Raw values come from the filing data (words like "Studying" or codes like "DET-DNH").
const STATUS_GROUPS = [
  {label: "Cleared",          tip: "Reviewed and cleared to go ahead.",                      match: /no hazard|^final$|^det-(dnh|dne|ebo)|exceeds but okay/i},
  {label: "Objection raised", tip: "Concerns were raised; the project may change or stop.",   match: /hazard|^det-(doh|dph)|^nph/i},
  {label: "Closed",           tip: "Withdrawn, expired or ended.",                           match: /expired|terminat|withdraw|dismiss|cancel|removed/i},
  {label: "In review",        tip: "Filed and still being reviewed.",                         match: /stud|evaluat|pending|revision|public comment|^wrk|^evl|^hld/i},
];
function statusLabel(raw){ if (!raw) return "Not yet available"; if (STATUS_GROUPS.some(g => g.label === raw)) return raw; const g = STATUS_GROUPS.find(g => g.match.test(raw)); return g ? g.label : "In review"; }


// ---------- the database (Supabase) ----------
let _coSaved = {};   // company id -> JSON as last saved, so only changed companies are written
const pvToApp = r => ({version: r.version, since: r.since, until: r.until, note: r.note, plans: r.plans,
  extraSeat: +r.extra_seat, annualMonthsFree: r.annual_months_free, slotRule: r.slot_rule, overrides: r.overrides || {}});
const pvToDb = (p, current) => ({version: p.version, is_current: current, since: p.since || TODAY, until: current ? null : (p.until || null),
  note: p.note || null, plans: p.plans, extra_seat: p.extraSeat, annual_months_free: p.annualMonthsFree,
  slot_rule: p.slotRule || PRICING_DEFAULT.slotRule, overrides: p.overrides || {}, created_by: signedInUser()?.email || null});
const dayOf = t => t ? String(t).slice(0, 10) : null;
function coFromDb(r, users, events){
  const ev = events.filter(e => e.company_id === r.id);
  return {id: r.id, name: r.name, domains: r.domains || [], plan: r.plan, billing: r.billing, priceVersion: r.price_version,
    states: r.states || [], slotSnap: r.slot_snap || {}, extraSeats: r.extra_seats || 0, status: r.status,
    renews: r.renews, started: r.started || dayOf(r.created_at), failedOn: r.failed_on || undefined, notes: r.note || "",
    users: users.filter(u => u.company_id === r.id).map(u => ({name: u.name || "", email: u.email, role: u.role || "member", last: null})),
    invoices: ev.filter(e => e.kind === "invoice").map(e => ({eid: e.id, d: dayOf(e.at), text: e.text, amount: +e.amount, status: e.status || "paid"})),
    log: ev.filter(e => e.kind !== "invoice").map(e => ({eid: e.id, d: dayOf(e.at), by: e.by_email, text: e.text}))};
}
function coToDb(c){
  const v = VE_CACHE.history.find(h => h.version === c.priceVersion) || VE_CACHE.pricing || PRICING_DEFAULT;
  const plan = (v.plans || []).find(p => p.id === c.plan);
  return {id: c.id, name: c.name, domains: c.domains || [], plan: c.plan, all_states: !!plan && plan.slots == null,
    billing: c.billing || "monthly", status: c.status || "trial", states: c.states || [], slot_snap: c.slotSnap || {},
    price_version: c.priceVersion || VE_CACHE.pricing?.version || null, extra_seats: c.extraSeats || 0,
    renews: c.renews || null, failed_on: c.failedOn || null, note: c.notes || null, started: c.started || null,
    updated_at: new Date().toISOString()};
}
async function syncCompanies(sb, list){
  const now = {};
  for (const c of list) {
    const before = _coSaved[c.id]; if (before === JSON.stringify(c)) { now[c.id] = before; continue; }
    let r = await sb.from("companies").upsert(coToDb(c)); if (r.error) throw r.error;
    const users = (c.users || []).map(u => ({email: normEmail(u.email), company_id: c.id, name: u.name || null, role: u.role === "admin" ? "admin" : "member"}));
    if (users.length) { r = await sb.from("company_users").upsert(users); if (r.error) throw r.error; }
    const keep = users.map(u => `"${u.email.replace(/"/g, "")}"`).join(",");
    r = keep ? await sb.from("company_users").delete().eq("company_id", c.id).not("email", "in", `(${keep})`)
             : await sb.from("company_users").delete().eq("company_id", c.id);
    if (r.error) throw r.error;
    // New history lines and invoices (ones without an id yet) are added; old ones are never changed
    const fresh = [...(c.log || []).filter(x => !x.eid).map(x => [x, {kind: "change", by_email: x.by || null, text: x.text}]),
                   ...(c.invoices || []).filter(x => !x.eid).map(x => [x, {kind: "invoice", text: x.text, amount: x.amount, status: x.status || null}])];
    for (const [item, row] of fresh) {
      r = await sb.from("company_events").insert({...row, company_id: c.id, at: item.d ? item.d + "T12:00:00Z" : new Date().toISOString()}).select("id").single();
      if (r.error) throw r.error; item.eid = r.data.id;
    }
    now[c.id] = JSON.stringify(c);
  }
  for (const id of Object.keys(_coSaved)) if (!now[id]) { const r = await sb.from("companies").delete().eq("id", id); if (r.error) throw r.error; }
  _coSaved = now;
}
// Saves run one after another; a failure shows a message (pages define toast) and is logged
let _veQueue = Promise.resolve();
function veWrite(fn){
  const sb = window.VE_SB;
  if (!sb) { veSaveFailed(new Error("not connected")); return Promise.resolve(false); }
  _veQueue = _veQueue.then(() => fn(sb)).then(() => true, e => { veSaveFailed(e); return false; });
  return _veQueue;
}
function veSaveFailed(e){
  console.error("Saving to the database failed", e);
  if (typeof toast === "function") toast("Couldn't save to the database: " + (e?.message || e) + ". Reload the page and try again.");
}
async function veAll(sb, table, order){
  const out = [];
  for (let from = 0; ; from += 1000) {
    let q = sb.from(table).select("*").range(from, from + 999); if (order) q = q.order(order);
    const {data, error} = await q; if (error) throw error;
    out.push(...data); if (data.length < 1000) return out;
  }
}
// ---------- the signed-in person's own settings (saved views, table columns) ----------
// One row per person in saved_views, named "__settings". Saved a moment after the last change.
function loadPrefs(key){ return VE_CACHE.prefs && key in VE_CACHE.prefs ? clone(VE_CACHE.prefs[key]) : null; }
let _prefTimer = null;
function savePrefs(key, value){
  const me = normEmail(signedInUser()?.email); if (!me || !VE_CACHE.loaded) return;
  VE_CACHE.prefs = {...(VE_CACHE.prefs || {}), [key]: clone(value)};
  clearTimeout(_prefTimer);
  _prefTimer = setTimeout(() => veWrite(async sb => {
    const r = await sb.from("saved_views").upsert({user_email: me, name: "__settings", view: VE_CACHE.prefs}, {onConflict: "user_email,name"});
    if (r.error) throw r.error;
  }), 700);
}

// Load everything this person may see. Call `await VE_DATA.ready()` before using the functions above.
const VE_DATA = {_p: null, ready(){ return this._p || (this._p = veLoad()); }};
async function veLoad(){
  const sb = window.VE_SB, me = normEmail(signedInUser()?.email);
  try {
    if (!sb) throw new Error("Supabase isn't loaded");
    const pv = await veAll(sb, "pricing_versions", "version");
    const cur = pv.find(r => r.is_current);
    VE_CACHE.pricing = cur ? pvToApp(cur) : null;
    VE_CACHE.history = pv.filter(r => !r.is_current).map(pvToApp);
    if (me) {
      VE_CACHE.staff = (await veAll(sb, "staff_roles", "email")).map(s => ({...s, email: normEmail(s.email)}));
      const rf = await sb.from("research_fields").select("field,label,customer_visible").order("sort");
      VE_CACHE.researchFields = rf.error ? [] : rf.data;   // empty until migration 0008 has run
      const pr = await sb.from("saved_views").select("view").eq("name", "__settings").eq("user_email", me).maybeSingle();
      if (pr.error) console.error("Loading saved views failed", pr.error); else VE_CACHE.prefs = pr.data ? pr.data.view || {} : null;
      const [cos, users, events] = await Promise.all([veAll(sb, "companies", "name"), veAll(sb, "company_users", "email"), veAll(sb, "company_events", "at")]);
      VE_CACHE.companies = cos.map(r => coFromDb(r, users, events));
      _coSaved = Object.fromEntries(VE_CACHE.companies.map(c => [c.id, JSON.stringify(c)]));
    }
    VE_CACHE.loaded = true;
    const role = VE_CACHE.staff.find(s => s.email === me)?.role || null;
    try { me ? localStorage.setItem(ROLE_KEY, JSON.stringify({email: me, role})) : localStorage.removeItem(ROLE_KEY); } catch(e){}
    // First time on a new database: staff save the starting prices so companies can point at them
    if (!cur && (role === "owner" || role === "admin")) { VE_CACHE.pricing = clone(PRICING_DEFAULT); savePricing(VE_CACHE.pricing); }
  } catch(e) {
    console.error("Loading from the database failed", e);
    VE_CACHE.error = e; VE_CACHE.companies = VE_CACHE.companies || [];
  }
  return VE_CACHE;
}
