-- Foreign principal registration directory based on the DOJ bulk inventory.
begin;

create function public.lobby_fara_principal_directory(p_filters jsonb default '{}')
returns jsonb language sql stable security invoker
set search_path=public,pg_temp as $$
  with directory as materialized (
    select record_id,client_name as principal_name,registrant_name,source_date as registered_on,source_url,
      case upper(btrim(country_raw))
        when 'SOUTH KOREA' then 'KOREA, SOUTH'
        when 'REPUBLIC OF KOREA' then 'KOREA, SOUTH'
        else coalesce(nullif(upper(btrim(country_raw)),''),'unreported')
      end as country,
      case
        when client_name ~* '^(embassy|consulate)\M'
          or (client_name ~* '\m(embassy|consulate)( general)?[[:punct:][:space:]]*$'
              and client_name !~* '^(friends|association|society|supporters) of ') then 'diplomatic'
        when client_name ~* '^(government of |ministry of |office of the president of )' then 'government'
        when client_name ~* '\m(non[ -]?profit|non[ -]?governmental organi[sz]ation|charitable (organization|foundation|trust))\M' then 'civil_society'
        when client_name ~* '\m(incorporated|corporation|inc|corp|llc|limited|ltd|gmbh|plc)\.?[[:space:][:punct:]]*$' then 'business'
        when client_name ~* '\m(foundation|association|society)\M' then 'civil_society'
        else 'unknown'
      end as principal_type
    from public.lobby_records
    where source='fara' and kind='principal' and nullif(btrim(client_name),'') is not null
  ), by_country as (
    select * from directory
    where nullif(p_filters->>'country','') is null or country=p_filters->>'country'
  ), matching as materialized (
    select * from by_country
    where (nullif(p_filters->>'principal_type','') is null or principal_type=p_filters->>'principal_type')
      and (nullif(p_filters->>'q','') is null or strpos(lower(principal_name),lower(p_filters->>'q'))>0)
  ), page as (
    select * from matching
    order by registered_on desc nulls last,record_id
    limit least(greatest(coalesce((p_filters->>'limit')::integer,25),1),50)
    offset least(greatest(coalesce((p_filters->>'offset')::integer,0),0),100000)
  )
  select jsonb_build_object(
    'items',(select coalesce(jsonb_agg(to_jsonb(p) order by registered_on desc nulls last,record_id),'[]') from page p),
    'countries',(select coalesce(jsonb_agg(to_jsonb(c) order by country),'[]') from
      (select country,count(*) count from directory group by country) c),
    'principal_types',(select coalesce(jsonb_agg(to_jsonb(t) order by principal_type),'[]') from
      (select principal_type,count(*) count from by_country group by principal_type) t),
    'total',(select count(*) from matching),
    'count_unit','registration'
  );
$$;

revoke all on function public.lobby_fara_principal_directory(jsonb) from public,anon,authenticated;
grant execute on function public.lobby_fara_principal_directory(jsonb) to service_role;

commit;
