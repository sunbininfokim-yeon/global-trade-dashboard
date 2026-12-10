-- LDA+FARA activity cards and 768-dim halfvec vectors (docs/ops/lobbying-vectors.md).
-- Kept apart from US policy search (policy_search_*) and Indonesia tables: own
-- tables, own RPCs, no triggers on other tables. Lobbying is connected to bills
-- only through confirmed lobby_policy_links (explicit IDs), returned with cards.
begin;
set local lock_timeout = '5s';

create table public.lobby_cards (
  card_id text primary key,
  version text not null,
  source text not null check (source in ('lda','fara')),
  record_id text not null references public.lobby_records(record_id) on delete cascade,
  source_url text not null,
  occurred_on date,
  filing_year integer,
  actor_name text,
  actor_kind text,
  actor_country text,
  foreign_entities jsonb not null default '[]',
  countries text[] not null default '{}',
  intermediary text,
  targets text[] not null default '{}',
  target_branches text[] not null default '{}',
  issue_code text,
  abstract text not null default '',
  summary_ko text,
  review_status text not null,
  themes text[] not null default '{}',
  theme_signals jsonb not null default '{}',
  text_hash text,
  search_vector tsvector not null default ''::tsvector,
  updated_at timestamptz not null default now()
);
create index lobby_cards_themes on public.lobby_cards using gin(themes);
create index lobby_cards_countries on public.lobby_cards using gin(countries);
create index lobby_cards_targets on public.lobby_cards using gin(targets);
create index lobby_cards_search on public.lobby_cards using gin(search_vector);
create index lobby_cards_date on public.lobby_cards(source, occurred_on desc, card_id);
create index lobby_cards_text_hash on public.lobby_cards(text_hash);
create index lobby_cards_record on public.lobby_cards(record_id);

-- One vector per distinct "what" text; cards share it through text_hash.
create table public.lobby_text_vectors (
  text_hash text not null,
  model text not null check (model = 'gemini-embedding-001'),
  dims integer not null check (dims = 768),
  embedding extensions.halfvec(768) not null,
  created_at timestamptz not null default now(),
  primary key (text_hash, model, dims)
);
create index lobby_text_vectors_hnsw on public.lobby_text_vectors
  using hnsw (embedding extensions.halfvec_cosine_ops);

create function public.lobby_upsert_cards(p_rows jsonb)
returns integer language plpgsql security invoker set search_path=public,pg_temp as $$
declare changed integer;
begin
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 500 then raise exception 'Invalid card batch'; end if;
  insert into lobby_cards(card_id,version,source,record_id,source_url,occurred_on,filing_year,actor_name,actor_kind,
    actor_country,foreign_entities,countries,intermediary,targets,target_branches,issue_code,abstract,summary_ko,
    review_status,themes,theme_signals,text_hash,search_vector,updated_at)
  select c.card_id,c.version,c.source,c.record_id,c.source_url,c.occurred_on,c.filing_year,c.actor_name,c.actor_kind,
    c.actor_country,coalesce(c.foreign_entities,'[]'),coalesce(c.countries,'{}'),c.intermediary,coalesce(c.targets,'{}'),
    coalesce(c.target_branches,'{}'),c.issue_code,left(coalesce(c.abstract,''),600),c.summary_ko,c.review_status,
    coalesce(c.themes,'{}'),coalesce(c.theme_signals,'{}'),c.text_hash,
    setweight(to_tsvector('simple',coalesce(c.actor_name,'')||' '||coalesce(c.intermediary,'')||' '||
      coalesce((select string_agg(e->>'name',' ') from jsonb_array_elements(coalesce(c.foreign_entities,'[]')) e),'')),'A')||
    setweight(to_tsvector('simple',coalesce(array_to_string(c.targets,' '),'')),'B')||
    setweight(to_tsvector('simple',coalesce(c.abstract,'')||' '||coalesce(c.summary_ko,'')),'C'),
    now()
  from jsonb_populate_recordset(null::lobby_cards,p_rows) c
  on conflict(card_id) do update set version=excluded.version,source=excluded.source,record_id=excluded.record_id,
    source_url=excluded.source_url,occurred_on=excluded.occurred_on,filing_year=excluded.filing_year,
    actor_name=excluded.actor_name,actor_kind=excluded.actor_kind,actor_country=excluded.actor_country,
    foreign_entities=excluded.foreign_entities,countries=excluded.countries,intermediary=excluded.intermediary,
    targets=excluded.targets,target_branches=excluded.target_branches,issue_code=excluded.issue_code,
    abstract=excluded.abstract,summary_ko=excluded.summary_ko,review_status=excluded.review_status,
    themes=excluded.themes,theme_signals=excluded.theme_signals,text_hash=excluded.text_hash,
    search_vector=excluded.search_vector,updated_at=now()
  where (lobby_cards.version,lobby_cards.text_hash,lobby_cards.abstract,lobby_cards.themes,lobby_cards.targets,lobby_cards.countries,lobby_cards.actor_name)
    is distinct from (excluded.version,excluded.text_hash,excluded.abstract,excluded.themes,excluded.targets,excluded.countries,excluded.actor_name);
  get diagnostics changed=row_count;
  return changed;
end $$;

create function public.lobby_card_vectors_missing(p_hashes text[],p_model text,p_dims integer)
returns text[] language sql stable security invoker set search_path=public,pg_temp as $$
  select coalesce(array_agg(h),'{}') from unnest(p_hashes) h
  where cardinality(p_hashes) <= 1000
    and not exists(select 1 from lobby_text_vectors v where v.text_hash=h and v.model=p_model and v.dims=p_dims);
$$;

create function public.lobby_upsert_card_vectors(p_rows jsonb)
returns integer language plpgsql security invoker set search_path=public,extensions,pg_temp as $$
declare changed integer;
begin
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 1000 then raise exception 'Invalid vector batch'; end if;
  if exists(select 1 from jsonb_array_elements(p_rows) r where jsonb_array_length(r->'embedding') <> 768) then
    raise exception 'Invalid embedding dimensions'; end if;
  insert into lobby_text_vectors(text_hash,model,dims,embedding)
  select r->>'text_hash',r->>'model',(r->>'dims')::integer,(r->>'embedding')::extensions.halfvec(768)
  from jsonb_array_elements(p_rows) r
  on conflict do nothing;
  get diagnostics changed=row_count;
  return changed;
end $$;

-- Filters: source, theme, country, target (exact), q (names/abstract keywords),
-- year_from, year_to, policy_type+policy_id (confirmed explicit links), limit, offset.
-- With p_embedding, results are similarity-ranked among the nearest texts.
create function public.lobby_card_search(p_filters jsonb default '{}',p_embedding extensions.halfvec(768) default null)
returns jsonb language plpgsql stable security invoker
set search_path=public,extensions,pg_temp set hnsw.ef_search=400 set hnsw.iterative_scan='relaxed_order' as $$
declare result jsonb;
begin
  with near as materialized (
    select v.text_hash,v.embedding<=>p_embedding as distance from lobby_text_vectors v
    where p_embedding is not null and v.model='gemini-embedding-001' and v.dims=768
    order by v.embedding<=>p_embedding limit 2000
  ), filtered as materialized (
    select c.*,n.distance from lobby_cards c left join near n on n.text_hash=c.text_hash
    where (p_embedding is null or n.text_hash is not null)
      and (nullif(p_filters->>'source','') is null or c.source=p_filters->>'source')
      and (nullif(p_filters->>'theme','') is null or c.themes @> array[p_filters->>'theme'])
      and (nullif(p_filters->>'country','') is null or c.countries @> array[p_filters->>'country'])
      and (nullif(p_filters->>'target','') is null or c.targets @> array[p_filters->>'target'])
      and (nullif(p_filters->>'year_from','') is null or c.filing_year >= (p_filters->>'year_from')::integer)
      and (nullif(p_filters->>'year_to','') is null or c.filing_year <= (p_filters->>'year_to')::integer)
      and (nullif(p_filters->>'q','') is null or c.search_vector @@ plainto_tsquery('simple',p_filters->>'q'))
      and (nullif(p_filters->>'policy_id','') is null or exists(select 1 from lobby_policy_links l where l.record_id=c.record_id
        and l.resolution_status='confirmed' and l.target_type=p_filters->>'policy_type' and l.target_id=p_filters->>'policy_id'))
  ), page as (
    select f.* from filtered f
    order by f.distance nulls last,f.occurred_on desc nulls last,f.card_id
    limit least(greatest(coalesce((p_filters->>'limit')::integer,25),1),50)
    offset least(greatest(coalesce((p_filters->>'offset')::integer,0),0),100000)
  )
  select jsonb_build_object(
    'items',(select coalesce(jsonb_agg(to_jsonb(p)-'search_vector'-'distance'
      ||jsonb_build_object('similarity',case when p.distance is null then null else round((1-p.distance)::numeric,4) end,
        'policy_links',(select coalesce(jsonb_agg(jsonb_build_object('type',l.target_type,'id',l.target_id,'reference',l.raw_reference)),'[]')
          from lobby_policy_links l where l.record_id=p.record_id and l.resolution_status='confirmed'))
      order by p.distance nulls last,p.occurred_on desc nulls last,p.card_id),'[]') from page p),
    'total',(select count(*) from filtered),
    'countries',(select coalesce(jsonb_agg(t),'[]') from (select x as value,count(*) as count from filtered,unnest(countries) x group by x order by count desc limit 30)t),
    'targets',(select coalesce(jsonb_agg(t),'[]') from (select x as value,count(*) as count from filtered,unnest(targets) x group by x order by count desc limit 30)t),
    'actors',(select coalesce(jsonb_agg(t),'[]') from (select actor_name as value,count(*) as count from filtered where actor_name is not null group by actor_name order by count desc limit 30)t),
    'intermediaries',(select coalesce(jsonb_agg(t),'[]') from (select intermediary as value,count(*) as count from filtered where intermediary is not null group by intermediary order by count desc limit 20)t),
    'themes',(select coalesce(jsonb_agg(t),'[]') from (select x as value,count(*) as count from filtered,unnest(themes) x group by x order by count desc)t),
    'semantic',p_embedding is not null,'count_unit','activity_card'
  ) into result;
  return result;
end $$;

alter table lobby_cards enable row level security;
alter table lobby_text_vectors enable row level security;
revoke all on lobby_cards,lobby_text_vectors from anon,authenticated;
grant all on lobby_cards,lobby_text_vectors to service_role;
revoke all on function lobby_upsert_cards(jsonb),lobby_card_vectors_missing(text[],text,integer),
  lobby_upsert_card_vectors(jsonb),lobby_card_search(jsonb,extensions.halfvec) from public,anon,authenticated;
grant execute on function lobby_upsert_cards(jsonb),lobby_card_vectors_missing(text[],text,integer),
  lobby_upsert_card_vectors(jsonb),lobby_card_search(jsonb,extensions.halfvec) to service_role;

commit;
