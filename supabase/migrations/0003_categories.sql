-- 0003: Kyle's project groups (2026-12-14)
-- Run once in Supabase → SQL Editor. Safe to run again.
--   sites.category    Commercial / Heavy Civil / Renewables (what customers filter by)
--   site_admin.codes  the source type codes behind a site (staff only)
-- sites.status is no longer filled for customers (OPEN_QUESTIONS #22); staff keep raw_status.

alter table public.sites      add column if not exists category text;
alter table public.site_admin add column if not exists codes text[] not null default '{}';
create index if not exists sites_category on public.sites (category);
