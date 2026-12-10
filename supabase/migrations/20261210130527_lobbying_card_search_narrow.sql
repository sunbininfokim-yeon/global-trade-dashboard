-- lobby_card_search: semantic and filter-only branches, narrow columns, 400 nearest texts.
-- (Applied after 20261210125613, which first split the branches; this replaces it.)
create or replace function public.lobby_card_search(p_filters jsonb default '{}',p_embedding extensions.halfvec(768) default null)
returns jsonb language plpgsql volatile security invoker
set search_path=public,extensions,pg_temp as $$
declare result jsonb;
begin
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
      and (nullif(p_filters->>'q','') is null or c.search_vector @@ plainto_tsquery('simple',p_filters->>'q'))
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
      and (nullif(p_filters->>'q','') is null or c.search_vector @@ plainto_tsquery('simple',p_filters->>'q'))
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
