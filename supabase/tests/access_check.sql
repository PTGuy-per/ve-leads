-- VE Leads: check who can see what (no real accounts needed; leaves nothing behind)
-- Run in Supabase: SQL Editor → New query → paste → Run. Read the table it shows at the end.
-- It pretends to be different users by setting the role and email the access rules look at.

-- clean up any leftovers from an earlier run
delete from public.companies   where name like 'TEST ·%';
delete from public.staff_roles where email like '%@test-ve.example';

-- test accounts (removed again at the end)
insert into public.companies (name, domains, plan, status, states, renews, failed_on) values
  ('TEST · Active FL+GA',   '{active-ve.example}', 'starter', 'active',   '{FL,GA}', current_date + 30, null),
  ('TEST · Payment lapsed', '{lapsed-ve.example}', 'starter', 'past_due', '{FL}',    current_date + 30, current_date - 20),
  ('TEST · National',       '{nat-ve.example}',    'national', 'active',  '{}',      current_date + 30, null);
update public.companies set all_states = true where name = 'TEST · National';
insert into public.staff_roles (email, role, added_by) values
  ('helper@test-ve.example', 'editor', 'test'),
  ('admin@test-ve.example',  'admin',  'test');

create temp table access_results (who text, sites int, outside_their_states int, staff_details int,
  contact_emails int, companies int, staff_list int, prices int);
grant all on access_results to authenticated, anon;

create or replace function pg_temp.check_as(label text) returns void language plpgsql as $$
begin
  insert into access_results select label,
    (select count(*) from public.sites),
    (select count(*) from public.sites where st not in ('FL', 'GA')),
    (select count(*) from public.site_admin),
    (select count(*) from public.site_contacts),
    (select count(*) from public.companies),
    (select count(*) from public.staff_roles),
    (select count(*) from public.pricing_versions);
end $$;
grant execute on function pg_temp.check_as(text) to authenticated;

set role authenticated;
set request.jwt.claims = '{"email":"buyer@active-ve.example"}';   select pg_temp.check_as('1 customer, active, FL+GA');
set request.jwt.claims = '{"email":"buyer@lapsed-ve.example"}';   select pg_temp.check_as('2 customer, payment lapsed 20 days');
set request.jwt.claims = '{"email":"buyer@nat-ve.example"}';      select pg_temp.check_as('3 customer, national plan');
set request.jwt.claims = '{"email":"someone@gmail.com"}';         select pg_temp.check_as('4 signed in, no company');
set request.jwt.claims = '{"email":"helper@test-ve.example"}';    select pg_temp.check_as('5 contact editor');
set request.jwt.claims = '{"email":"admin@test-ve.example"}';     select pg_temp.check_as('6 admin');
set request.jwt.claims = '{"email":"pavan.iiml@gmail.com"}';      select pg_temp.check_as('7 owner');
reset role;
reset request.jwt.claims;

delete from public.companies   where name like 'TEST ·%';
delete from public.staff_roles where email like '%@test-ve.example';

select * from access_results order by who;
