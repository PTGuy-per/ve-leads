-- 0006: companies, team and pricing move to the database; schedule/description staff only (2026-12-17)
-- Run once in Supabase → SQL Editor → New query → paste → Run. Safe to run again. QA first, then live.
-- Supabase warns about "destructive operations": that's the one-time price reset below
-- (it runs only once, and only replaces the placeholder prices from 0001). No leads are touched.

-- 1. Rough schedule, duration and description are staff only.
--    The loader writes schedule and duration to site_admin and leaves sites.sched/dur/loc/prop empty
--    (the original location and scope were already in site_admin.loc_orig / prop_orig).
alter table public.site_admin add column if not exists sched text;
alter table public.site_admin add column if not exists dur   text;

-- 2. Fields the admin page keeps for each company
alter table public.companies      add column if not exists started date;                -- signed up / trial start
alter table public.company_users  add column if not exists name text;
alter table public.company_users  add column if not exists role text not null default 'member'
  check (role in ('admin', 'member'));                                                   -- admin = manages the company's seats
alter table public.company_events add column if not exists status text;                -- invoices: paid / failed / open

-- 3. One price version to start with: Starter $250, Regional $500, National $1,000 (all states).
--    Replaces the two placeholder versions from 0001, once. Later changes are made on the admin page.
do $$
begin
  if not exists (select 1 from public.pricing_versions where note = 'Starting prices (2026-12-17)') then
    update public.companies set price_version = null;
    delete from public.pricing_versions;
    insert into public.pricing_versions (version, is_current, since, until, note, plans, extra_seat, annual_months_free, slot_rule, created_by)
    values (1, true, '2026-12-17', null, 'Starting prices (2026-12-17)',
      '[{"id":"starter","name":"Starter","slots":5,"monthly":250,"seats":1,"blurb":"For a contractor working one region."},
        {"id":"regional","name":"Regional","slots":25,"monthly":500,"seats":3,"blurb":"For firms working across several regions."},
        {"id":"national","name":"National","slots":null,"monthly":1000,"seats":10,"blurb":"Every state, now and as we add sources."}]',
      29, 2, '[{"upTo":30,"slots":1},{"upTo":60,"slots":2},{"upTo":null,"slots":3}]', 'setup');
    update public.companies set price_version = 1;
  end if;
end $$;
