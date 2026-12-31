-- Who lobbies on which bill, and what their filing reports in total.
--
-- LDA filings name bills by number ("H.R. 3164") but rarely say the Congress,
-- so 99% of the bill references were left 'ambiguous'. A filing for 2025-2026
-- is about the 119th Congress unless the text says otherwise, but some filings
-- still carry old numbers. A reference therefore counts as 'verified' only when
-- the words of that bill's title stand next to the number (or the filing states
-- the 119th Congress); the rest are kept apart as 'number'. References next to
-- an older Congress or an "Act of 2024" that do not match a title are dropped.
--
-- LDA never splits money by bill: amounts are the whole filing's.

create table if not exists public.lobby_filing_money (
  record_id text primary key references public.lobby_records(record_id) on delete cascade,
  client_name text, client_country text, registrant_id text, registrant_name text,
  filing_year integer not null, filing_period text, filing_type text, source_date date,
  amount numeric, in_house boolean not null default false,
  bill_count integer not null default 0
);
create table if not exists public.lobby_bill_filings (
  record_id text not null references public.lobby_filing_money(record_id) on delete cascade,
  bill_id text not null,
  match text not null check (match in ('verified', 'number')),
  primary key (record_id, bill_id)
);
create index if not exists lobby_bill_filings_bill_idx on public.lobby_bill_filings (bill_id, match);
create index if not exists lobby_filing_money_client_idx on public.lobby_filing_money (lower(client_name));
alter table public.lobby_filing_money enable row level security;
alter table public.lobby_bill_filings enable row level security;
revoke all on public.lobby_filing_money, public.lobby_bill_filings from public, anon, authenticated;
grant select, insert, update, delete on public.lobby_filing_money, public.lobby_bill_filings to service_role;

create or replace function public.lobby_words(p_text text) returns text[]
language sql immutable set search_path = pg_catalog as $$
  select coalesce(array_agg(distinct w), '{}') from regexp_split_to_table(lower(p_text), '[^a-z0-9]+') w
  where length(w) > 2 and w !~ '^[0-9]+$' and w <> all (array['act','acts','the','and','for','this','that','with',
    'from','other','purposes','purpose','united','states','amend','section','year','fiscal','making','bill','provide','title','code'])
$$;

create or replace function public.lobby_refresh_bill_filings(p_record_ids text[])
returns integer language plpgsql security invoker set search_path = public, pg_temp as $$
declare n integer;
begin
  if cardinality(p_record_ids) > 2000 then raise exception 'Too many records'; end if;
  delete from lobby_filing_money where record_id = any (p_record_ids);

  create temp table if not exists lobby_bill_hits (record_id text, bill_id text, match text) on commit drop;
  truncate lobby_bill_hits;
  insert into lobby_bill_hits
  with refs as (
    select l.record_id, l.target_id,
      '119-' || case when l.raw_reference ~* '^h' then 'hr-' else 's-' end ||
        ltrim(regexp_replace(l.raw_reference, '\D', '', 'g'), '0') as bill_id,
      substr(a.description, greatest(1, x.s - 150), least(150, x.s)) || ' ' || substr(a.description, x.e + 1, 170) as ctx
    from lobby_policy_links l
    join lobby_records r on r.record_id = l.record_id and r.source = 'lda' and (r.raw_payload->>'filing_year')::int in (2025, 2026)
    join lobby_activities a on a.activity_id = l.record_id || ':' || substring(l.evidence->>'json_path' from '\[(\d+)\]')
    cross join lateral (select (l.evidence->>'char_start')::int s, (l.evidence->>'char_end')::int e) x
    where l.record_id = any (p_record_ids) and l.target_type = 'bill'
      and (l.target_id is null or l.target_id like '119-%')
  ), judged as (
    select f.record_id, f.bill_id, case
      when f.target_id is not null then 'verified'
      when f.bill_id = '119-hr-1' and f.ctx ~* 'big beautiful|reconciliation' then 'verified'
      when b.title ~* 'national defense authorization' and f.ctx ~ 'NDAA' then 'verified'
      when cardinality(w.words) > 0 and (select count(*) from unnest(w.words) t where t = any (w.near))
        >= 0.6 * cardinality(w.words) then 'verified'
      when f.ctx ~* '11[0-8]th|act of 20(0\d|1\d|2[0-4])' then null
      else 'number' end as match
    from refs f join bills b on b.bill_id = f.bill_id
    cross join lateral (select lobby_words(b.title) as words, lobby_words(f.ctx) as near offset 0) w
  )
  select record_id, bill_id, case when bool_or(match = 'verified') then 'verified' else 'number' end
  from judged where match is not null group by 1, 2;

  insert into lobby_filing_money
  select r.record_id, r.client_name, r.country_codes[1], r.registrant_id, r.registrant_name,
    (r.raw_payload->>'filing_year')::int, r.raw_payload->>'filing_period', r.raw_payload->>'filing_type', r.source_date,
    coalesce(nullif(r.raw_payload->>'expenses', ''), nullif(r.raw_payload->>'income', ''))::numeric,
    lower(r.client_name) = lower(r.registrant_name) or nullif(r.raw_payload->>'expenses', '') is not null, h.n
  from (select record_id, count(*) n from lobby_bill_hits group by 1) h join lobby_records r using (record_id);
  insert into lobby_bill_filings select * from lobby_bill_hits;
  get diagnostics n = row_count;
  return n;
end $$;

-- One bill: who lobbied, through whom, and the size of the filings naming it.
-- An amended report replaces the earlier one for the same client, firm and
-- quarter; registrations carry no money.
-- In-house spending already includes fees paid to outside firms, so the two
-- amounts are returned side by side and must never be added.
create or replace function public.lobby_bill_money(p_bill_id text, p_offset integer default 0, p_limit integer default 25)
returns jsonb language sql stable security invoker set search_path = public, pg_temp as $$
  with named as materialized (
    select m.* from lobby_bill_filings f join lobby_filing_money m using (record_id)
    where f.bill_id = p_bill_id and f.match = 'verified'
  ), latest as (
    select distinct on (lower(client_name), registrant_id, filing_year, filing_period) * from named
    order by lower(client_name), registrant_id, filing_year, filing_period, (filing_type like 'R%'), source_date desc nulls last, record_id
  ), clients as (
    select max(client_name) client_name, max(client_country) client_country, count(*) filings,
      sum(amount) filter (where in_house) in_house_amount, sum(amount) filter (where not in_house) outside_amount,
      array_agg(distinct registrant_name) filter (where not in_house) firms,
      min(bill_count) min_bills, max(bill_count) max_bills,
      min(filing_year) year_from, max(filing_year) year_to,
      (array_agg(record_id order by source_date desc nulls last, record_id))[1] record_id
    from latest group by lower(client_name)
  )
  select jsonb_build_object(
    'bill_id', p_bill_id, 'clients', (select count(*) from clients), 'filings', (select count(*) from latest),
    'number_only', (select count(*) from lobby_bill_filings where bill_id = p_bill_id and match = 'number'),
    'items', coalesce((select jsonb_agg(to_jsonb(c)) from (
      select * from clients order by greatest(in_house_amount, outside_amount) desc nulls last, client_name
      offset greatest(p_offset, 0) limit least(greatest(p_limit, 1), 100)) c), '[]'))
$$;

-- Bills ranked by how many clients lobbied on them; with p_client, the bills
-- one client (name contains) named.
create or replace function public.lobby_top_bills(p_client text default '', p_offset integer default 0, p_limit integer default 25)
returns jsonb language sql stable security invoker set search_path = public, pg_temp as $$
  with hits as (
    select f.bill_id, count(distinct lower(m.client_name)) clients, count(*) filings,
      count(distinct m.registrant_id) registrants
    from lobby_bill_filings f join lobby_filing_money m using (record_id)
    where f.match = 'verified' and (coalesce(p_client, '') = '' or position(lower(p_client) in lower(m.client_name)) > 0)
    group by 1
  ), page as (
    select * from hits order by clients desc, filings desc, bill_id
    offset greatest(p_offset, 0) limit least(greatest(p_limit, 1), 50)
  )
  select jsonb_build_object('total', (select count(*) from hits), 'items', coalesce((
    select jsonb_agg(jsonb_build_object('bill_id', p.bill_id, 'title', b.title, 'sponsor', b.sponsor,
      'stage', b.current_stage, 'clients', p.clients, 'filings', p.filings, 'registrants', p.registrants)
      order by p.clients desc, p.filings desc, p.bill_id)
    from page p join bills b using (bill_id)), '[]'))
$$;

revoke all on function public.lobby_words(text), public.lobby_refresh_bill_filings(text[]),
  public.lobby_bill_money(text, integer, integer), public.lobby_top_bills(text, integer, integer) from public, anon, authenticated;
grant execute on function public.lobby_words(text), public.lobby_refresh_bill_filings(text[]),
  public.lobby_bill_money(text, integer, integer), public.lobby_top_bills(text, integer, integer) to service_role;
