-- 0005: faster access rules for customers (2026-12-17)
-- Run once in Supabase → SQL Editor → New query → paste → Run. Safe to run again.
-- Run on QA first, then live (deploy/QA.md).
--
-- Found in QA: a customer loading leads timed out ("canceling statement due to statement timeout"),
-- because the sites rule looked up the customer's company again for every one of ~10,000 rows.
-- Wrapping each check in (select ...) makes Postgres work it out once per request
-- (Supabase's recommended pattern). Who can see what is unchanged.
-- Supabase will warn about "destructive operations": that is the drop policy lines,
-- which only replace a rule. No data is touched.

-- The customer's allowed states once per request: null = all states
create or replace function app.my_states() returns text[] language sql stable security definer set search_path = public as $$
  select case when c.all_states then null else coalesce(c.states, '{}') end
  from public.companies c where c.id = app.my_company()
$$;
create or replace function app.sees_all_states() returns boolean language sql stable security definer set search_path = public as $$
  select coalesce((select c.all_states from public.companies c where c.id = app.my_company()), false)
$$;
grant execute on function app.my_states(), app.sees_all_states() to authenticated, service_role;

drop policy if exists sites_read on public.sites;
create policy sites_read on public.sites for select to authenticated
  using (
    (select app.can_edit_contacts())
    or (not staff_only
        and (select app.has_access())
        and ((select app.sees_all_states()) or st = any((select app.my_states())::text[])))
  );

drop policy if exists site_admin_read on public.site_admin;
create policy site_admin_read on public.site_admin for select to authenticated using ((select app.is_staff()));

drop policy if exists lead_meta_read on public.lead_meta;
create policy lead_meta_read on public.lead_meta for select to authenticated
  using (not staff_only or (select app.is_staff()));

drop policy if exists contacts_read on public.site_contacts;
create policy contacts_read on public.site_contacts for select to authenticated using ((select app.can_edit_contacts()));

create index if not exists sites_st_idx on public.sites (st);
