-- Where the incremental card job stopped, in source-record time. The job
-- writes cards in lobby_records.updated_at order and saves the cursor after
-- each batch, so a run that stops early (time budget, error) resumes from
-- there. lobby_cards.updated_at cannot serve: unchanged cards keep their old
-- timestamp, and a cut-off run would otherwise skip what it never reached.
create table if not exists public.lobby_card_cursor (
  source text primary key,
  record_updated_at timestamptz not null,
  updated_at timestamptz not null default now()
);
alter table public.lobby_card_cursor enable row level security;
revoke all on public.lobby_card_cursor from anon, authenticated;

create or replace function public.lobby_card_cursor_get(p_source text)
returns timestamptz language sql stable set search_path to 'public', 'pg_temp'
as $$ select record_updated_at from public.lobby_card_cursor where source = p_source $$;

create or replace function public.lobby_card_cursor_set(p_source text, p_at timestamptz)
returns timestamptz language sql set search_path to 'public', 'pg_temp'
as $$
  insert into public.lobby_card_cursor(source, record_updated_at) values (p_source, p_at)
  on conflict (source) do update set record_updated_at = excluded.record_updated_at, updated_at = now()
  returning record_updated_at
$$;

revoke all on function public.lobby_card_cursor_get(text) from public, anon, authenticated;
revoke all on function public.lobby_card_cursor_set(text, timestamptz) from public, anon, authenticated;
grant execute on function public.lobby_card_cursor_get(text) to service_role;
grant execute on function public.lobby_card_cursor_set(text, timestamptz) to service_role;
