-- 0010: Project types in the database (2026-12-17)
--
-- The admin "Project types" tab used to work only on the loader computer (files in loader/ and
-- ve-leads/). Now:
--   type_list     the list of source type codes with counts and examples, written by the loader
--                 each week (one row). Owners and admins can read it.
--   type_choices  what VE staff decided on the tab. Every Save adds a new row; the newest row is
--                 the current one. Rows are never changed or deleted, so every earlier version is kept.
-- The weekly loader reads the newest type_choices row from the LIVE database, so Kyle and Pavan can
-- change types from anywhere. QA choices are for testing only.

create table if not exists public.type_list (
  id         int primary key default 1 check (id = 1),
  data       jsonb not null,
  updated_at timestamptz not null default now()
);

create table if not exists public.type_choices (
  id        bigint generated always as identity primary key,
  kinds     jsonb not null default '{}'::jsonb,   -- types added or moved on the tab: {KEY: [category, label]}
  codes     jsonb not null default '{}'::jsonb,   -- {source code: KEY, or "OTHER"}
  log       jsonb not null default '[]'::jsonb,   -- recent changes, newest last
  by_email  text,
  saved_at  timestamptz not null default now()
);
create index if not exists type_choices_saved_idx on public.type_choices (saved_at desc);

alter table public.type_list    enable row level security;
alter table public.type_choices enable row level security;

drop policy if exists type_list_read on public.type_list;
create policy type_list_read on public.type_list for select to authenticated using ((select app.is_staff()));
drop policy if exists type_choices_read on public.type_choices;
create policy type_choices_read on public.type_choices for select to authenticated using ((select app.is_staff()));
drop policy if exists type_choices_add on public.type_choices;
create policy type_choices_add on public.type_choices for insert to authenticated with check ((select app.is_staff()));

-- Who saved it comes from the sign-in, not from the page (the loader, which has no sign-in, names itself)
create or replace function app.stamp_type_choice() returns trigger language plpgsql security definer set search_path = public as $$
begin
  new.by_email := coalesce(nullif(app.my_email(), ''), new.by_email);
  new.saved_at := now();
  return new;
end $$;
drop trigger if exists type_choice_stamp on public.type_choices;
create trigger type_choice_stamp before insert on public.type_choices
  for each row execute function app.stamp_type_choice();

grant select on public.type_list, public.type_choices to authenticated;
grant insert on public.type_choices to authenticated;
