-- VE Leads: let the loader (secret key = service_role) write to the tables (2026-12-14)
-- Run once in Supabase: SQL Editor → New query → paste → Run.
-- Needed because new tables don't get API access automatically (a setting chosen at project creation).
-- service_role is only ever used by the loader on Pavan's Mac; it never appears in a web page.

grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
grant usage on schema app to service_role;
grant execute on all functions in schema app to service_role;

-- Tables added by later migrations get the same, without another grant
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
