-- 0004: the lead finder reads leads from the database instead of a file (2026-12-16)
-- Run once in Supabase → SQL Editor → New query → paste → Run. Safe to run again.
--
--   sites.staff_only      true for the "Other" sites only VE staff see (never shown to customers)
--   site_admin.kind/kinds the real project types behind a site (staff only; customers see the category)
--   lead_meta             small facts the page needs: data date, the list of types/categories.
--                         The 'admin' row (type names) is staff only; 'customer' is for signed-in users.

alter table public.sites      add column if not exists staff_only boolean not null default false;
alter table public.site_admin add column if not exists kind  text;
alter table public.site_admin add column if not exists kinds text[] not null default '{}';

-- Customers never see staff-only sites, whatever their plan
drop policy if exists sites_read on public.sites;
create policy sites_read on public.sites for select to authenticated
  using (app.can_edit_contacts() or (not staff_only and app.has_access() and app.can_see_state(st)));

create table if not exists public.lead_meta (
  key        text primary key,          -- 'customer' or 'admin'
  staff_only boolean not null default false,
  value      jsonb not null,            -- {"updated": "YYYY-MM-DD", "generated_at": "...", "kinds": {...}}
  loaded_at  timestamptz not null default now()
);
alter table public.lead_meta enable row level security;
drop policy if exists lead_meta_read on public.lead_meta;
create policy lead_meta_read on public.lead_meta for select to authenticated
  using (not staff_only or app.is_staff());
grant select on public.lead_meta to authenticated;
grant all on public.lead_meta to service_role;
