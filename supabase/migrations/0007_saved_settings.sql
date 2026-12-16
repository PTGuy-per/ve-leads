-- 0007: each person's saved views and table columns follow them to any browser (2026-12-17)
-- Run once in Supabase → SQL Editor → New query → paste → Run. Safe to run again. QA first, then live.
--
-- The lead finder keeps one row per person in saved_views, named '__settings', holding their
-- saved views (search, filters, sort; which one opens by default) and their column order, widths
-- and hidden columns. Only that person can read or change it (policy views_own from 0001).
create unique index if not exists saved_views_user_name on public.saved_views (user_email, name);
grant select, insert, update, delete on public.saved_views to authenticated;
