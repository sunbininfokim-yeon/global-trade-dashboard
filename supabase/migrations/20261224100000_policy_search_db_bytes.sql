-- Cheap storage check for the indexing loop. sync-policy-search.js asked
-- policy_search_status() every 25 jobs only for database_bytes, but that
-- function counts every passage and job (~100MB read per call on Micro):
-- 767 calls had read 79GB by 2026-12-24, when Supabase warned that the
-- project was depleting its Disk IO budget.
create or replace function public.policy_search_db_bytes()
returns bigint language sql stable set search_path to 'public', 'pg_temp'
as $$ select pg_database_size(current_database()) $$;
revoke all on function public.policy_search_db_bytes() from public, anon, authenticated;
grant execute on function public.policy_search_db_bytes() to service_role;
