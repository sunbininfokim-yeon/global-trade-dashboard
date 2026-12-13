-- Compare explicit positions on the same confirmed policy identifier.
begin;

create function public.lobby_policy_position_evidence(p_type text,p_id text,p_source text,p_offset int,p_limit int)
returns jsonb language sql stable security invoker
set search_path=public,pg_temp as $$
  with link_page as materialized (
    select l.record_id,l.reference_key,l.raw_reference,l.evidence,r.source,r.source_url,r.source_date,
      r.client_name,r.registrant_name
    from lobby_policy_links l join lobby_records r using (record_id)
    where l.target_type=p_type and l.target_id=p_id and l.resolution_status='confirmed'
      and (nullif(p_source,'') is null or r.source=p_source)
    order by r.source_date desc nulls last,r.record_id,l.reference_key
    limit least(greatest(coalesce(p_limit,25),1),50)+1
    offset least(greatest(coalesce(p_offset,0),0),100000)
  ), source_text as (
    select l.*,case when l.source='lda' then a.description else pdf.body end as body
    from link_page l
    left join lateral (
      select description from lobby_activities a
      where l.source='lda' and a.record_id=l.record_id
        and a.evidence->>'json_path'=l.evidence->>'json_path'
      order by activity_id limit 1
    ) a on true
    left join lateral (
      select p.value->>'text' body from lobby_records r
      cross join lateral jsonb_array_elements(r.pages) p
      where l.source='fara' and r.record_id=l.record_id and p.value->>'page'=l.evidence->>'page'
      limit 1
    ) pdf on true
  ), locations as (
    select t.*, case
      -- Current offsets are zero-based character positions in the exact source.
      when evidence->>'char_start' ~ '^[0-9]{1,7}$' then case
        when substring(body from ((evidence->>'char_start')::int+1) for char_length(raw_reference))=raw_reference
        then (evidence->>'char_start')::int+1 end
      -- Older links lack offsets. Use the declared path/page only if the
      -- literal appears there once, so an ambiguous excerpt stays unclassified.
      when not (evidence ? 'char_start') and strpos(body,raw_reference)>0
        and strpos(substring(body from (strpos(body,raw_reference)+char_length(raw_reference))),raw_reference)=0
        then strpos(body,raw_reference)
      end at_ref
    from source_text t
  )
  select jsonb_build_object('policy_type',p_type,'policy_id',p_id,'evidence',coalesce(jsonb_agg(
    jsonb_build_object('record_id',record_id,'reference_key',reference_key,'source',source,'source_url',source_url,
      'source_date',source_date,'client_name',client_name,'registrant_name',registrant_name,
      'raw_reference',raw_reference,'location',jsonb_strip_nulls(jsonb_build_object(
        'page',evidence->'page','json_path',evidence->'json_path')),
      'before',case when at_ref is not null then substring(body from greatest(1,at_ref-420) for least(at_ref-1,420)) end,
      'after',case when at_ref is not null then substring(body from (at_ref+char_length(raw_reference)) for 220) end,
      'starts_at_beginning',coalesce(at_ref<=421,false))
    order by source_date desc nulls last,record_id,reference_key),'[]'))
  from locations;
$$;

revoke all on function public.lobby_policy_position_evidence(text,text,text,int,int) from public,anon,authenticated;
grant execute on function public.lobby_policy_position_evidence(text,text,text,int,int) to service_role;

commit;
