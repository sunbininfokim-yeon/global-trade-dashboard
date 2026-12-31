-- lobby_record_versions stored a second copy of every current payload (424,046
-- of 428,917 rows, ~0.75GB). From here on it holds only payloads that were
-- replaced, plus the FARA PDF text extractions. Removing the
-- existing copies is a separate one-off step, not part of this migration.
create or replace function public.lobby_commit_batch(p_stream text,p_owner uuid,p_records jsonb,
  p_cursor jsonb,p_expected bigint default null,p_complete boolean default false)
returns integer language plpgsql security invoker set search_path=public,pg_temp as $$
declare r jsonb; a jsonb; ref jsonb; rid text; n integer:=0; resolved boolean;
begin
  perform 1 from lobby_sync_state where stream=p_stream and lease_owner=p_owner
    and lease_until>now() for update;
  if not found then raise exception 'Lobby lease unavailable'; end if;
  if jsonb_typeof(p_records)<>'array' or jsonb_array_length(p_records)>500 then
    raise exception 'Invalid lobby batch';
  end if;
  for r in select value from jsonb_array_elements(p_records) loop
    rid:=r->>'record_id';
    if r ? 'source' then
      if split_part(p_stream,':',1)<>r->>'source' then raise exception 'Source mismatch'; end if;
      -- Keep the superseded payload only; the current one is in lobby_records.
      insert into lobby_record_versions(record_id,payload_hash,payload)
        select record_id,payload_hash,raw_payload from lobby_records
        where record_id=rid and payload_hash<>r->>'payload_hash' on conflict do nothing;
      insert into lobby_records(record_id,source,kind,source_url,source_date,registrant_id,registrant_name,
        client_name,title,country_raw,country_codes,related_countries,topics,raw_payload,payload_hash,text_state,body_text)
      values(rid,r->>'source',r->>'kind',r->>'source_url',(r->>'source_date')::date,r->>'registrant_id',r->>'registrant_name',
        r->>'client_name',r->>'title',r->>'country_raw',array(select jsonb_array_elements_text(r->'country_codes')),
        array(select jsonb_array_elements_text(r->'related_countries')),array(select jsonb_array_elements_text(r->'topics')),
        r->'raw_payload',r->>'payload_hash',r->>'text_state',r->>'body_text')
      on conflict(record_id) do update set
        source_date=excluded.source_date,registrant_name=excluded.registrant_name,client_name=excluded.client_name,
        title=excluded.title,country_raw=excluded.country_raw,country_codes=excluded.country_codes,
        related_countries=excluded.related_countries,raw_payload=excluded.raw_payload,payload_hash=excluded.payload_hash,
        body_text=case when r ? 'body_text' then excluded.body_text else lobby_records.body_text end,
        text_state=case when r ? 'body_text' then excluded.text_state else lobby_records.text_state end,
        topics=case when r ? 'body_text' then excluded.topics else lobby_records.topics end,updated_at=now();
    else
      if p_stream<>'fara:text' then raise exception 'Invalid text stream'; end if;
      update lobby_records set text_state=r->>'text_state',text_error=r->>'text_error',last_text_attempt=now(),
        body_text=coalesce(r->>'body_text',body_text),body_sha256=coalesce(r->>'body_sha256',body_sha256),
        pages=case when r ? 'body_text' then r->'pages' else pages end,
        topics=case when r ? 'body_text' then array(select jsonb_array_elements_text(r->'topics')) else topics end,
        updated_at=now() where record_id=rid and source='fara';
      if not found then raise exception 'Missing FARA text parent'; end if;
      if r ? 'body_sha256' then
        insert into lobby_record_versions(record_id,payload_hash,payload)
          values(rid,r->>'body_sha256',r) on conflict do nothing;
      end if;
    end if;
    if r ? 'activities' then
      delete from lobby_activities where record_id=rid;
      for a in select value from jsonb_array_elements(r->'activities') loop
        insert into lobby_activities values(a->>'activity_id',rid,a->>'grain',coalesce(a->>'description',''),
          a->>'issue_code',a->'government_entities',a->'lobbyists',
          array(select jsonb_array_elements_text(a->'topics')),a->'evidence');
      end loop;
    end if;
    if r ? 'references' then
      delete from lobby_policy_links where record_id=rid;
      for ref in select value from jsonb_array_elements(r->'references') loop
        resolved:=false;
        if ref->>'target_id' is not null then
          case ref->>'target_type'
            when 'bill' then select exists(select 1 from bills where bill_id=ref->>'target_id') into resolved;
            when 'public_law' then select exists(select 1 from public_laws where public_law_id=ref->>'target_id') into resolved;
            when 'executive_order' then select exists(select 1 from executive_orders where eo_number::text=ref->>'target_id') into resolved;
            when 'regulation' then select exists(select 1 from regulations where regulation_id=ref->>'target_id') into resolved;
          end case;
        end if;
        insert into lobby_policy_links values(rid,ref->>'reference_key',ref->>'target_type',ref->>'target_id',ref->>'raw_reference',
          case when resolved then 'confirmed' when ref->>'target_id' is null then 'ambiguous' else 'target_not_collected' end,ref->'evidence');
      end loop;
    end if;
    n:=n+1;
  end loop;
  update lobby_sync_state set cursor=p_cursor,expected_count=coalesce(p_expected,expected_count),
    last_success_at=now(),last_error=null,lease_until=now()+interval '15 minutes',
    last_completed_pass_at=case when p_complete then now() else last_completed_pass_at end,
    status=case when p_complete then 'complete_pass' else 'partial' end where stream=p_stream;
  return n;
end $$;
