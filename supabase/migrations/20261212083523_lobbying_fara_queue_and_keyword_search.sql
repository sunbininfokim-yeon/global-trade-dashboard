-- Recover FARA intake and evidence processing under the Data API timeout.
begin;
set local lock_timeout = '2s';
set local statement_timeout = '15s';

create index lobby_records_fara_pdf_queue_idx
  on public.lobby_records (last_text_attempt asc nulls first, source_date desc nulls last)
  where source='fara' and kind='document' and text_state in ('pending','source_unavailable')
    and source_url like 'https://efile.fara.gov/docs/%';

create index lobby_records_fara_structure_queue_idx
  on public.lobby_records (source_date desc nulls last, record_id)
  where source='fara' and kind='document' and text_state='extracted';

-- Fixed predicates let PostgreSQL use the partial index even with a generic plan.
-- Keep the existing snapshot fields while the raw-data retention contract stands.
create function public.lobby_next_fara_pdfs(p_limit integer)
returns table(record_id text,source_url text,raw_payload jsonb,payload_hash text)
language sql stable security invoker
set search_path=public,pg_temp as $$
  select record_id,source_url,raw_payload,payload_hash
  from lobby_records
  where source='fara' and kind='document' and text_state in ('pending','source_unavailable')
    and source_url like 'https://efile.fara.gov/docs/%'
  order by last_text_attempt asc nulls first,source_date desc nulls last
  limit least(greatest(p_limit,0),100)
$$;

revoke all on function public.lobby_next_fara_pdfs(integer) from public,anon,authenticated;
grant execute on function public.lobby_next_fara_pdfs(integer) to service_role;

create or replace function public.lobby_claim_structure(p_owner uuid,p_profile text,p_source text)
returns jsonb language plpgsql security invoker
set search_path=public,pg_temp as $$
declare chosen record; result jsonb;
begin
  if p_source is not null and p_source not in ('fara','lda') then raise exception 'Invalid source'; end if;

  if p_source='fara' then
    -- Begin with resumable jobs. The record lock serializes competing claimants
    -- and coordinates with ingestion changing a document's source version.
    with resumable as materialized (
      select j.record_id,j.source_version,j.last_attempt_at
      from lobby_structure_jobs j
      where j.profile=p_profile and j.status in ('pending','partial','error','running')
        and j.record_id like 'fara:%'
        and coalesce(j.lease_until,'-infinity')<now()
        and (j.status<>'error' or j.last_attempt_at<now()-interval '1 hour')
    )
    select r.record_id,j.source_version as version into chosen
    from resumable j
    join lobby_records r on r.record_id=j.record_id
    where r.source='fara' and r.kind='document' and r.text_state='extracted'
      and j.source_version=r.payload_hash||':'||coalesce(r.body_sha256,'')
    order by j.last_attempt_at nulls first,r.source_date desc nulls last,r.record_id
    limit 1 for update of r skip locked;

    if not found then
      select r.record_id,r.payload_hash||':'||coalesce(r.body_sha256,'') as version into chosen
      from lobby_records r
      where r.source='fara' and r.kind='document' and r.text_state='extracted'
        and not exists (
          select 1 from lobby_structure_jobs j where j.record_id=r.record_id
            and j.source_version=r.payload_hash||':'||coalesce(r.body_sha256,'') and j.profile=p_profile
        )
      order by r.source_date desc nulls last,r.record_id
      limit 1 for update of r skip locked;
    end if;
  else
    select r.record_id,r.payload_hash||':'||coalesce(r.body_sha256,'') as version into chosen
    from lobby_records r left join lobby_structure_jobs j on j.record_id=r.record_id
      and j.source_version=r.payload_hash||':'||coalesce(r.body_sha256,'') and j.profile=p_profile
    where r.kind='document' and r.text_state='extracted'
      and (p_source is null or r.source=p_source)
      and (j.record_id is null or (j.status in ('pending','partial','error','running')
        and coalesce(j.lease_until,'-infinity')<now()
        and (j.status<>'error' or j.last_attempt_at<now()-interval '1 hour')))
    order by j.last_attempt_at nulls first,r.source_date desc nulls last,r.record_id
    limit 1 for update of r skip locked;
  end if;
  if not found then return null; end if;

  insert into lobby_structure_jobs as j(record_id,source_version,profile,status,lease_owner,lease_until,last_attempt_at)
    values(chosen.record_id,chosen.version,p_profile,'running',p_owner,now()+interval '10 minutes',now())
  on conflict(record_id,source_version,profile) do update
    set status='running',lease_owner=p_owner,lease_until=now()+interval '10 minutes',last_attempt_at=now(),last_error=null
    where j.status in ('pending','partial','error','running')
      and coalesce(j.lease_until,'-infinity')<now()
      and (j.status<>'error' or j.last_attempt_at<now()-interval '1 hour')
  returning jsonb_build_object('record_id',record_id,'source_version',source_version,'next_ordinal',next_ordinal) into result;
  return result;
end $$;

-- Reuse the existing GIN index, filters and API response. Semantic search
-- still uses the existing shared embeddings and ordering.
create or replace function public.lobby_card_search(p_filters jsonb default '{}',p_embedding extensions.halfvec(768) default null)
returns jsonb language plpgsql volatile security invoker
set search_path=public,extensions,pg_temp as $$
declare
  result jsonb;
  keyword text := nullif(btrim(p_filters->>'q'),'');
  aliases text;
  keyword_query tsquery;
begin
  if keyword is not null then
    -- Whole-query aliases keep proper names and combined queries intact.
    aliases := case regexp_replace(keyword,'[[:space:]]','','g')
      when '반도체' then 'semiconductor OR semiconductors OR "CHIPS Act"'
      when '광산' then 'mining OR "critical minerals" OR "rare earth"'
      when '핵심광물' then '"critical mineral" OR "critical minerals" OR "rare earth"'
      when '농산물' then 'agriculture OR agricultural OR soybean OR corn OR wheat'
      when '데이터센터' then '"data center" OR "data centers" OR datacenter'
      when '철강' then 'steel OR steelmaking'
      when '철강업' then 'steel OR steelmaking'
      when '공급망' then '"supply chain" OR "supply chains"'
      when '에너지' then 'energy'
      when '자동차' then 'automotive OR automobile OR automobiles'
    end;
    keyword_query := websearch_to_tsquery('simple',keyword);
    if aliases is not null then
      keyword_query := keyword_query || websearch_to_tsquery('simple',aliases);
    end if;
  end if;
  -- Function-level SET of hnsw.* is refused for this role; set them for this transaction.
  perform set_config('hnsw.ef_search','400',true);
  with near as materialized (
    select v.text_hash,v.embedding<=>p_embedding as distance from lobby_text_vectors v
    where p_embedding is not null and v.model='gemini-embedding-001' and v.dims=768
    order by v.embedding<=>p_embedding limit 400
  ), filtered as materialized (
    -- Two branches, not "embedding is null or in near", so the semantic branch
    -- starts from the near hits and the filter branch can use the GIN indexes.
    -- Only the columns the counts need are carried; page rows are fetched after.
    select c.card_id,c.occurred_on,c.countries,c.targets,c.actor_name,c.intermediary,c.themes,n.distance from near n join lobby_cards c on c.text_hash=n.text_hash
    where p_embedding is not null
      and (nullif(p_filters->>'source','') is null or c.source=p_filters->>'source')
      and (nullif(p_filters->>'theme','') is null or c.themes @> array[p_filters->>'theme'])
      and (nullif(p_filters->>'country','') is null or c.countries @> array[p_filters->>'country'])
      and (nullif(p_filters->>'target','') is null or c.targets @> array[p_filters->>'target'])
      and (nullif(p_filters->>'year_from','') is null or c.filing_year >= (p_filters->>'year_from')::integer)
      and (nullif(p_filters->>'year_to','') is null or c.filing_year <= (p_filters->>'year_to')::integer)
      and (keyword_query is null or c.search_vector @@ keyword_query)
      and (nullif(p_filters->>'policy_id','') is null or exists(select 1 from lobby_policy_links l where l.record_id=c.record_id
        and l.resolution_status='confirmed' and l.target_type=p_filters->>'policy_type' and l.target_id=p_filters->>'policy_id'))
    union all
    select c.card_id,c.occurred_on,c.countries,c.targets,c.actor_name,c.intermediary,c.themes,null::double precision from lobby_cards c
    where p_embedding is null
      and (nullif(p_filters->>'source','') is null or c.source=p_filters->>'source')
      and (nullif(p_filters->>'theme','') is null or c.themes @> array[p_filters->>'theme'])
      and (nullif(p_filters->>'country','') is null or c.countries @> array[p_filters->>'country'])
      and (nullif(p_filters->>'target','') is null or c.targets @> array[p_filters->>'target'])
      and (nullif(p_filters->>'year_from','') is null or c.filing_year >= (p_filters->>'year_from')::integer)
      and (nullif(p_filters->>'year_to','') is null or c.filing_year <= (p_filters->>'year_to')::integer)
      and (keyword_query is null or c.search_vector @@ keyword_query)
      and (nullif(p_filters->>'policy_id','') is null or exists(select 1 from lobby_policy_links l where l.record_id=c.record_id
        and l.resolution_status='confirmed' and l.target_type=p_filters->>'policy_type' and l.target_id=p_filters->>'policy_id'))
  ), page as (
    select c.*,f.distance from (
      select card_id,distance,occurred_on from filtered
      order by distance nulls last,occurred_on desc nulls last,card_id
      limit least(greatest(coalesce((p_filters->>'limit')::integer,25),1),50)
      offset least(greatest(coalesce((p_filters->>'offset')::integer,0),0),100000)
    ) f join lobby_cards c using(card_id)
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

revoke all on function lobby_card_search(jsonb,extensions.halfvec) from public,anon,authenticated;
grant execute on function lobby_card_search(jsonb,extensions.halfvec) to service_role;

commit;
