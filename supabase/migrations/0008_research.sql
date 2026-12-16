-- 0008: lead research (2026-12-17)
-- Run once in Supabase → SQL Editor → New query → paste → Run. Safe to run again. QA first, then live.
-- Supabase warns about "destructive operations": that's the drop policy / drop constraint lines,
-- which only replace rules. No data is touched.
--
--   researcher role   new team role: opens the Research page (and the contact page), nothing else
--   site_research     the researched value of each field per site (end date, company, address,
--                     researched tick, notes…), with a source link. One row per site and field.
--   site_research_history  every change: old value, new value, who, when (kept for good)
--   research_fields   the list of fields, and whether customers see each one (off until switched on)
--   site_admin.company_guess  the loader's best guess at the company to show (ENR 400 match first,
--                     else the first sponsor that looks like a company, never a person's name)

-- 1. The researcher role
alter table public.staff_roles drop constraint if exists staff_roles_role_check;
alter table public.staff_roles add constraint staff_roles_role_check check (role in ('owner', 'admin', 'editor', 'researcher'));
create or replace function app.can_research() returns boolean language sql stable as $$
  select coalesce(app.my_role() in ('owner', 'admin', 'researcher'), false) $$;
grant execute on function app.can_research() to authenticated, service_role;
-- Admins can add and remove contact editors and researchers; only owners manage admins
drop policy if exists staff_insert on public.staff_roles;
create policy staff_insert on public.staff_roles for insert to authenticated
  with check (app.is_owner() or (app.is_staff() and role in ('editor', 'researcher')));
drop policy if exists staff_delete on public.staff_roles;
create policy staff_delete on public.staff_roles for delete to authenticated
  using (app.is_owner() or (app.is_staff() and role in ('editor', 'researcher')));
-- Researchers need the filing details (sponsor names, original location) to do their work
drop policy if exists site_admin_read on public.site_admin;
create policy site_admin_read on public.site_admin for select to authenticated
  using ((select app.is_staff()) or (select app.can_research()));

-- 2. The loader's best guess at the company name
alter table public.site_admin add column if not exists company_guess     text;
alter table public.site_admin add column if not exists company_guess_why text;   -- e.g. "ENR Top 400 (#12)", "Sponsor name"

-- 3. Fields and whether customers see them
create table if not exists public.research_fields (
  field            text primary key,
  label            text not null,
  sort             int not null default 0,
  customer_visible boolean not null default false,
  changed_by       text,
  changed_at       timestamptz not null default now()
);
insert into public.research_fields (field, label, sort) values
  ('end_date', 'Estimated end date', 1),
  ('company',  'Company to show',    2),
  ('address',  'Address',            3)
on conflict (field) do nothing;
alter table public.research_fields enable row level security;
drop policy if exists rf_read on public.research_fields;
create policy rf_read on public.research_fields for select to authenticated using (true);
drop policy if exists rf_write on public.research_fields;
create policy rf_write on public.research_fields for update to authenticated
  using ((select app.is_staff())) with check ((select app.is_staff()));
grant select, update on public.research_fields to authenticated;
grant all on public.research_fields to service_role;

create or replace function app.customer_field(f text) returns boolean language sql stable security definer set search_path = public as $$
  select coalesce((select customer_visible from public.research_fields where field = f), false) $$;
grant execute on function app.customer_field(text) to authenticated, service_role;

-- 4. Researched values ('researched' and 'notes' are kept here too, staff only)
create table if not exists public.site_research (
  site_id    text not null,
  field      text not null,
  value      text,
  source_url text,
  updated_by text,
  updated_at timestamptz not null default now(),
  primary key (site_id, field)
);
create table if not exists public.site_research_history (
  id         bigint generated always as identity primary key,
  site_id    text not null,
  field      text not null,
  old_value  text,
  new_value  text,
  source_url text,
  by_email   text,
  at         timestamptz not null default now()
);
create index if not exists site_research_history_site on public.site_research_history (site_id);
alter table public.site_research enable row level security;
alter table public.site_research_history enable row level security;

-- Researchers, admins and owners read and write everything. Customers read only the fields switched
-- on for customers, and only for sites they can see (the sites rules apply inside the check).
drop policy if exists sr_read on public.site_research;
create policy sr_read on public.site_research for select to authenticated
  using ((select app.can_research())
         or (app.customer_field(field) and exists (select 1 from public.sites s where s.id = site_research.site_id)));
drop policy if exists sr_insert on public.site_research;
create policy sr_insert on public.site_research for insert to authenticated with check ((select app.can_research()));
drop policy if exists sr_update on public.site_research;
create policy sr_update on public.site_research for update to authenticated
  using ((select app.can_research())) with check ((select app.can_research()));
drop policy if exists sr_delete on public.site_research;
create policy sr_delete on public.site_research for delete to authenticated using ((select app.can_research()));
drop policy if exists srh_read on public.site_research_history;
create policy srh_read on public.site_research_history for select to authenticated using ((select app.can_research()));
grant select, insert, update, delete on public.site_research to authenticated;
grant select on public.site_research_history to authenticated;
grant all on public.site_research, public.site_research_history to service_role;

-- Every change is written to the history by the database itself, with who and when
create or replace function app.log_research_change() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'DELETE' then
    insert into public.site_research_history (site_id, field, old_value, new_value, source_url, by_email)
    values (old.site_id, old.field, old.value, null, null, app.my_email());
    return old;
  end if;
  new.updated_by := app.my_email();
  new.updated_at := now();
  if tg_op = 'INSERT' or new.value is distinct from old.value or new.source_url is distinct from old.source_url then
    insert into public.site_research_history (site_id, field, old_value, new_value, source_url, by_email)
    values (new.site_id, new.field, case when tg_op = 'UPDATE' then old.value end, new.value, new.source_url, app.my_email());
  end if;
  return new;
end $$;
drop trigger if exists research_change on public.site_research;
create trigger research_change before insert or update or delete on public.site_research
  for each row execute function app.log_research_change();
