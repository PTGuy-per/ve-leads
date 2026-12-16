-- VE Leads: first database setup (2026-12-14)
-- Run once in Supabase: SQL Editor → New query → paste this whole file → Run.
-- Safe to read top to bottom: tables first, then helper functions, then access rules, then starting data.
--
-- Who can see what (enforced by the database, not the web page):
--   customers      → only sites in their plan's states, only while their account has access
--   contact editors→ site names/places + contact emails, nothing about customers or pricing
--   admins         → everything; can add/remove contact editors
--   owners         → everything; can add/remove admins
--   anyone         → plan prices and per-state project counts (for the public plans page)
-- The loader writes with the secret key, which bypasses these rules; it never goes in a web page.

create schema if not exists app;      -- helper functions (not exposed through the Data API)

-- ============ tables ============

-- VE staff and contact editors. Owners are seeded at the bottom.
create table public.staff_roles (
  email      text primary key check (email = lower(email)),
  role       text not null check (role in ('owner', 'admin', 'editor')),
  added_by   text,
  added_at   timestamptz not null default now()
);

-- Price versions (current one has is_current = true). Customers keep their version until renewal.
create table public.pricing_versions (
  version            int primary key,
  is_current         boolean not null default false,
  since              date not null,
  until              date,
  note               text,
  plans              jsonb not null,          -- [{id, name, slots (null = all states), monthly, seats}]
  extra_seat         numeric not null,
  annual_months_free int not null,
  slot_rule          jsonb not null,          -- [{upTo (null = no limit), slots}]
  overrides          jsonb not null default '{}'::jsonb,   -- {"FL": {"slots": 4, "reason": "...", "by": "...", "d": "..."}}
  created_by         text,
  created_at         timestamptz not null default now()
);
create unique index one_current_version on public.pricing_versions (is_current) where is_current;

create table public.companies (
  id                 uuid primary key default gen_random_uuid(),
  name               text not null,
  domains            text[] not null default '{}',     -- email domains that belong to this company
  plan               text not null,                    -- plan id within its price version
  all_states         boolean not null default false,   -- plans without a state limit
  billing            text not null default 'monthly' check (billing in ('monthly', 'annual')),
  status             text not null default 'trial' check (status in ('trial', 'active', 'past_due', 'paused', 'cancelled')),
  states             text[] not null default '{}',
  slot_snap          jsonb not null default '{}'::jsonb,   -- slots per state at purchase (kept until renewal)
  price_version      int references public.pricing_versions(version),
  extra_seats        int not null default 0,
  renews             date,                             -- renewal / trial end / cancellation end
  failed_on          date,                             -- first failed payment (payment due)
  note               text,
  stripe_customer_id text,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now()
);

-- People invited to a company one by one (in addition to anyone with a company email domain)
create table public.company_users (
  email      text primary key check (email = lower(email)),
  company_id uuid not null references public.companies(id) on delete cascade,
  added_by   text,
  added_at   timestamptz not null default now()
);

-- Change log and billing history per company
create table public.company_events (
  id         bigint generated always as identity primary key,
  company_id uuid not null references public.companies(id) on delete cascade,
  at         timestamptz not null default now(),
  by_email   text,
  kind       text not null default 'change',    -- change | invoice | payment | notice
  text       text not null,
  amount     numeric
);

-- Current project sites (the customer version: neutral wording, no IDs or source).
-- Written by the loader each week; the full history stays in the loader's own database.
create table public.sites (
  id       text primary key,
  sub      date,           -- first filing (estimated start)
  end_date date,           -- latest work-schedule end
  name     text,
  type     text,
  types    text[],
  notice   text,
  dur      text,
  sched    text,
  lat      double precision,
  lon      double precision,
  st       text,
  co       text,
  city     text,
  loc      text,
  prop     text,
  agl      int,
  score    real,
  status   text,           -- Cleared / In review / Objection raised / Closed
  data_as_of date,
  loaded_at  timestamptz not null default now()
);
create index sites_st on public.sites (st);

-- Staff-only details for each site (source, IDs, original wording, sponsor names)
create table public.site_admin (
  id              text primary key references public.sites(id) on delete cascade,
  asn             text,
  asns            text[],
  n               int,
  src             text,
  src_url         text,
  region          text,
  raw_status      text,
  sponsors        text[],
  representatives text[],
  name_orig       text,
  loc_orig        text,
  prop_orig       text
);

-- Contact emails, filled in by hand. Not tied to the weekly site list, so they're never lost.
create table public.site_contacts (
  site_id       text primary key,
  contact_email text,
  updated_by    text,
  updated_at    timestamptz not null default now()
);
create table public.site_contact_history (
  id         bigint generated always as identity primary key,
  site_id    text not null,
  old_email  text,
  new_email  text,
  by_email   text,
  at         timestamptz not null default now()
);

-- Projects per state in the last 90 days (for slot counts on the public plans page)
create table public.state_volumes (
  st           text primary key,
  projects_90d int not null,
  data_as_of   date
);

-- Each user's own notes and saved views
create table public.user_notes (
  user_email text not null,
  site_id    text not null,
  note       text,
  updated_at timestamptz not null default now(),
  primary key (user_email, site_id)
);
create table public.saved_views (
  id         uuid primary key default gen_random_uuid(),
  user_email text not null,
  name       text not null,
  view       jsonb not null,
  created_at timestamptz not null default now()
);

-- ============ helper functions (who is asking?) ============

create function app.my_email() returns text language sql stable as $$
  select lower(coalesce(auth.jwt() ->> 'email', ''))
$$;

create function app.my_role() returns text language sql stable security definer set search_path = public as $$
  select role from public.staff_roles where email = app.my_email()
$$;

create function app.is_owner() returns boolean language sql stable as $$ select app.my_role() = 'owner' $$;
create function app.is_staff() returns boolean language sql stable as $$ select coalesce(app.my_role() in ('owner', 'admin'), false) $$;
create function app.can_edit_contacts() returns boolean language sql stable as $$ select app.my_role() is not null $$;

-- The signed-in customer's company: invited by email first, else matched by email domain
create function app.my_company() returns uuid language sql stable security definer set search_path = public as $$
  select coalesce(
    (select company_id from public.company_users where email = app.my_email()),
    (select id from public.companies where split_part(app.my_email(), '@', 2) = any(domains) order by created_at limit 1))
$$;

-- Does the customer's account currently give access to leads? (trial, active, payment grace, paid-up cancellation)
create function app.has_access() returns boolean language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.companies c where c.id = app.my_company() and (
         (c.status = 'active')
      or (c.status = 'trial'     and (c.renews is null or c.renews >= current_date))
      or (c.status = 'past_due'  and (c.failed_on is null or c.failed_on >= current_date - 14))
      or (c.status = 'cancelled' and c.renews >= current_date)))
$$;

create function app.can_see_state(st text) returns boolean language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.companies c
    where c.id = app.my_company() and (c.all_states or st = any(c.states)))
$$;

grant usage on schema app to anon, authenticated;
grant execute on all functions in schema app to anon, authenticated;

-- ============ access rules ============

alter table public.staff_roles          enable row level security;
alter table public.pricing_versions     enable row level security;
alter table public.companies            enable row level security;
alter table public.company_users        enable row level security;
alter table public.company_events       enable row level security;
alter table public.sites                enable row level security;
alter table public.site_admin           enable row level security;
alter table public.site_contacts        enable row level security;
alter table public.site_contact_history enable row level security;
alter table public.state_volumes        enable row level security;
alter table public.user_notes           enable row level security;
alter table public.saved_views          enable row level security;

-- staff_roles: staff can see the list; owners manage everyone, admins manage contact editors only
create policy staff_read   on public.staff_roles for select to authenticated using (app.is_staff() or email = app.my_email());
create policy staff_insert on public.staff_roles for insert to authenticated with check (app.is_owner() or (app.is_staff() and role = 'editor'));
create policy staff_update on public.staff_roles for update to authenticated using (app.is_owner()) with check (app.is_owner());
create policy staff_delete on public.staff_roles for delete to authenticated using (app.is_owner() or (app.is_staff() and role = 'editor'));

-- pricing: anyone can read (plans page); staff change it
create policy pricing_read  on public.pricing_versions for select to anon, authenticated using (true);
create policy pricing_write on public.pricing_versions for all to authenticated using (app.is_staff()) with check (app.is_staff());

-- companies: staff everything; a customer reads only their own company
create policy companies_read  on public.companies for select to authenticated using (app.is_staff() or id = app.my_company());
create policy companies_write on public.companies for all to authenticated using (app.is_staff()) with check (app.is_staff());
create policy cu_read  on public.company_users for select to authenticated using (app.is_staff() or email = app.my_email());
create policy cu_write on public.company_users for all to authenticated using (app.is_staff()) with check (app.is_staff());
create policy ce_read  on public.company_events for select to authenticated using (app.is_staff() or company_id = app.my_company());
create policy ce_write on public.company_events for insert to authenticated with check (app.is_staff());

-- sites: staff and contact editors see all; a customer sees only their states while they have access
create policy sites_read on public.sites for select to authenticated
  using (app.can_edit_contacts() or (app.has_access() and app.can_see_state(st)));

-- staff-only site details: never visible to customers or contact editors
create policy site_admin_read on public.site_admin for select to authenticated using (app.is_staff());

-- contact emails: contact editors, admins and owners only
create policy contacts_read  on public.site_contacts for select to authenticated using (app.can_edit_contacts());
create policy contacts_write on public.site_contacts for insert to authenticated with check (app.can_edit_contacts());
create policy contacts_upd   on public.site_contacts for update to authenticated using (app.can_edit_contacts()) with check (app.can_edit_contacts());
create policy contact_hist_read on public.site_contact_history for select to authenticated using (app.can_edit_contacts());

-- state counts: public
create policy volumes_read on public.state_volumes for select to anon, authenticated using (true);

-- notes and saved views: each person only their own
create policy notes_own on public.user_notes  for all to authenticated using (user_email = app.my_email()) with check (user_email = app.my_email());
create policy views_own on public.saved_views for all to authenticated using (user_email = app.my_email()) with check (user_email = app.my_email());

-- Table privileges (Data API access was not granted automatically; RLS above still filters rows)
grant select on public.pricing_versions, public.state_volumes to anon;
grant select on all tables in schema public to authenticated;
grant insert, update, delete on public.staff_roles, public.pricing_versions, public.companies,
  public.company_users, public.user_notes, public.saved_views to authenticated;
grant insert on public.company_events to authenticated;
grant insert, update on public.site_contacts to authenticated;

-- Record who changed a contact email, and keep the old value
create function app.log_contact_change() returns trigger language plpgsql security definer set search_path = public as $$
begin
  new.updated_by := app.my_email();
  new.updated_at := now();
  insert into public.site_contact_history (site_id, old_email, new_email, by_email)
  values (new.site_id, case when tg_op = 'UPDATE' then old.contact_email end, new.contact_email, app.my_email());
  return new;
end $$;
create trigger contact_change before insert or update on public.site_contacts
  for each row execute function app.log_contact_change();

-- ============ starting data ============

insert into public.staff_roles (email, role, added_by) values
  ('pavan.iiml@gmail.com', 'owner', 'setup'),
  ('kpgreen3@gmail.com',   'owner', 'setup');

insert into public.pricing_versions (version, is_current, since, until, note, plans, extra_seat, annual_months_free, slot_rule) values
  (1, false, '2026-06-01', '2026-11-30', 'Launch prices',
   '[{"id":"starter","name":"Starter","slots":5,"monthly":129,"seats":1},
     {"id":"regional","name":"Regional","slots":25,"monthly":349,"seats":3},
     {"id":"national","name":"National","slots":null,"monthly":699,"seats":10}]', 25, 2,
   '[{"upTo":30,"slots":1},{"upTo":60,"slots":2},{"upTo":null,"slots":3}]'),
  (2, true, '2026-12-01', null, 'Current prices',
   '[{"id":"starter","name":"Starter","slots":5,"monthly":149,"seats":1},
     {"id":"regional","name":"Regional","slots":25,"monthly":399,"seats":3},
     {"id":"national","name":"National","slots":null,"monthly":799,"seats":10}]', 29, 2,
   '[{"upTo":30,"slots":1},{"upTo":60,"slots":2},{"upTo":null,"slots":3}]');
