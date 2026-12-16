-- 0009: history logs only what really happened (2026-12-17)
--
-- The pages save with "insert, or update if it exists" (upsert). The history triggers ran
-- BEFORE the row was written, so an upsert of an existing row was logged twice: once as a
-- new row ("(none) → new value", which never happened) and once as the real change.
-- Now: a BEFORE trigger only stamps who/when, and an AFTER trigger writes the history,
-- which runs only for what the database actually did. Saves that change nothing aren't logged.
-- Existing history rows are kept as they are. Safe to run more than once.

-- Contact emails
create or replace function app.stamp_contact() returns trigger language plpgsql security definer set search_path = public as $$
begin
  new.updated_by := app.my_email();
  new.updated_at := now();
  return new;
end $$;
create or replace function app.log_contact_change() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' or new.contact_email is distinct from old.contact_email then
    insert into public.site_contact_history (site_id, old_email, new_email, by_email)
    values (new.site_id, case when tg_op = 'UPDATE' then old.contact_email end, new.contact_email, app.my_email());
  end if;
  return null;
end $$;
drop trigger if exists contact_change on public.site_contacts;
drop trigger if exists contact_stamp on public.site_contacts;
create trigger contact_stamp before insert or update on public.site_contacts
  for each row execute function app.stamp_contact();
create trigger contact_change after insert or update on public.site_contacts
  for each row execute function app.log_contact_change();

-- Research values
create or replace function app.stamp_research() returns trigger language plpgsql security definer set search_path = public as $$
begin
  new.updated_by := app.my_email();
  new.updated_at := now();
  return new;
end $$;
create or replace function app.log_research_change() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'DELETE' then
    insert into public.site_research_history (site_id, field, old_value, new_value, source_url, by_email)
    values (old.site_id, old.field, old.value, null, null, app.my_email());
  elsif tg_op = 'INSERT' or new.value is distinct from old.value or new.source_url is distinct from old.source_url then
    insert into public.site_research_history (site_id, field, old_value, new_value, source_url, by_email)
    values (new.site_id, new.field, case when tg_op = 'UPDATE' then old.value end, new.value, new.source_url, app.my_email());
  end if;
  return null;
end $$;
drop trigger if exists research_change on public.site_research;
drop trigger if exists research_stamp on public.site_research;
create trigger research_stamp before insert or update on public.site_research
  for each row execute function app.stamp_research();
create trigger research_change after insert or update or delete on public.site_research
  for each row execute function app.log_research_change();
