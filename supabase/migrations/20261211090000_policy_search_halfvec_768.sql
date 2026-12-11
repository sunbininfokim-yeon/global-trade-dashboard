-- US policy passage vectors: 1536 float32 -> 768 halfvec (MRL prefix + renormalize).
-- No re-embedding: gemini-embedding-001 is Matryoshka-trained, so the first 768
-- dims renormalized keep ranking (regulation sample: top-11 overlap 10.3/11).
-- Writers and readers keep their 1536 signatures; conversion happens in SQL.
set local maintenance_work_mem = '256MB';

drop index if exists public.policy_search_passages_embedding_idx;
drop index if exists public.policy_search_passages_regulation_ann;
drop index if exists public.policy_search_passages_public_law_ann;
drop index if exists public.policy_search_passages_executive_order_ann;

alter table public.policy_search_passages
  alter column embedding type extensions.halfvec(768)
  using extensions.l2_normalize(extensions.subvector(embedding, 1, 768))::extensions.halfvec(768);

create or replace function public.policy_search_half(p extensions.vector)
returns extensions.halfvec(768) language sql immutable parallel safe
set search_path to 'public', 'extensions'
as $$ select case when p is null then null
  else l2_normalize(subvector(p, 1, 768))::halfvec(768) end $$;

create or replace function public.save_policy_search_document(p_document jsonb, p_passages jsonb, p_token uuid)
 returns boolean language plpgsql security definer
 set search_path to 'public', 'extensions'
as $function$
declare ident text:=p_document->>'document_id'; item jsonb; job policy_search_jobs;
begin
  select * into job from policy_search_jobs where document_id=ident for update;
  if not found or p_token is null or job.claim_token is distinct from p_token or job.status<>'processing' or job.lease_until<now() then
    raise exception 'search job lease is no longer owned';
  end if;
  if job.revision<>job.claimed_revision then return false; end if;
  if ident<>job.source_type||':'||job.source_id or p_document->>'source_type'<>job.source_type
    or p_document->>'source_id'<>job.source_id then raise exception 'search document identity mismatch'; end if;
  if jsonb_array_length(p_passages)>24 then raise exception 'passage cap exceeded'; end if;
  insert into policy_search_documents(document_id,source_type,source_id,title,document_date,source_url,
    search_text,evidence_parts,references_json,coverage,input_hash)
  values(ident,job.source_type,job.source_id,p_document->>'title',(p_document->>'document_date')::date,
    p_document->>'source_url',p_document->>'search_text',p_document->'evidence_parts',p_document->'references',
    jsonb_build_object('text_status',p_document->>'text_status','embedding_coverage',p_document->>'embedding_coverage',
      'available_passages',p_document->'available_passages','body_characters',p_document->'body_characters',
      'retained_body_characters',p_document->'retained_body_characters','resolved_references',p_document->'resolved_references',
      'reference_count',p_document->'reference_count','version',p_document->>'version'),p_document->>'input_hash')
  on conflict(document_id) do update set title=excluded.title,document_date=excluded.document_date,
    source_url=excluded.source_url,search_text=excluded.search_text,evidence_parts=excluded.evidence_parts,
    references_json=excluded.references_json,coverage=excluded.coverage,input_hash=excluded.input_hash,refreshed_at=now();
  for item in select value from jsonb_array_elements(p_passages) loop
    insert into policy_search_passages(document_id,passage_index,field,text_content,source_url,target_type,target_id,
      input_hash,embedding,embedding_model,embedded_at)
    values(ident,(item->>'passage_index')::int,item->>'field',item->>'text',item->>'source_url',
      item->>'target_type',item->>'target_id',item->>'input_hash',
      case when item->'embedding' is not null and item->'embedding'<>'null'::jsonb
        then policy_search_half((item->'embedding')::text::extensions.vector(1536)) else null end,
      item->>'embedding_model',case when item->'embedding' is not null and item->'embedding'<>'null'::jsonb then now() end)
    on conflict(document_id,passage_index) do update set field=excluded.field,text_content=excluded.text_content,
      source_url=excluded.source_url,target_type=excluded.target_type,target_id=excluded.target_id,input_hash=excluded.input_hash,
      embedding=case when excluded.embedding is not null then excluded.embedding
        when policy_search_passages.input_hash=excluded.input_hash then policy_search_passages.embedding end,
      embedding_model=case when excluded.embedding is not null then excluded.embedding_model
        when policy_search_passages.input_hash=excluded.input_hash then policy_search_passages.embedding_model end,
      embedded_at=case when excluded.embedding is not null then now()
        when policy_search_passages.input_hash=excluded.input_hash then policy_search_passages.embedded_at end;
  end loop;
  delete from policy_search_passages where document_id=ident and passage_index>=jsonb_array_length(p_passages);
  return true;
end; $function$;

create or replace function public.search_policy_document_vectors(p_query_embedding extensions.vector, p_embedding_model text, p_result_limit integer default 50)
 returns table(source_type text, source_id text, title text, similarity_score double precision)
 language sql stable
 set search_path to 'public', 'extensions'
as $function$
  with q as (select policy_search_half(p_query_embedding) h),
  nearest as (
    select p.document_id,p.embedding<=>q.h distance
    from policy_search_passages p, q where p.embedding is not null and p.embedding_model=p_embedding_model
    order by p.embedding<=>q.h limit least(greatest(p_result_limit,1),100)*24
  )
  select d.source_type,d.source_id,d.title,(1-n.distance)::double precision
  from (select document_id,min(distance) distance from nearest group by document_id) n
  join policy_search_documents d using(document_id)
  order by 4 desc,d.document_id limit least(greatest(p_result_limit,1),100);
$function$;

-- Function-level SET hnsw.* is refused for the migration role; set it in the body.
create or replace function public.search_policy_vectors_for_type(p_query_embedding extensions.vector, p_embedding_model text, p_source_type text, p_per_type_limit integer default 25)
 returns table(source_type text, source_id text, title text, similarity_score double precision, coverage jsonb, refresh_pending boolean)
 language plpgsql stable
 set search_path to 'public', 'extensions'
as $function$
declare kind text:=p_source_type; budget int:=least(greatest(p_per_type_limit,1),50);
begin
  if p_query_embedding is null or kind not in ('bill','public_law','executive_order','regulation') then return; end if;
  perform set_config('hnsw.ef_search','200',true);
    return query execute format($query$
    with nearest as materialized (
      select p.document_id,p.embedding<=>$5 distance from public.policy_search_passages p
      where p.embedding is not null and p.embedding_model=$2 and p.document_id like %L
      order by p.embedding<=>$5 limit $3*24
    ), fresh as (
      select d.source_type,d.source_id,d.title,(1-min(n.distance))::double precision similarity_score
      from nearest n join public.policy_search_documents d using(document_id)
      where d.source_type=$4 group by d.source_type,d.source_id,d.title
      order by 4 desc,d.source_id limit $3
    ), combined as (
      select * from fresh union all
      select l.* from public.search_policy_legacy_vectors_for_type($1,$2,$4,$3*2) l
      where not exists(select 1 from public.policy_search_documents d join public.policy_search_passages p using(document_id)
        where d.source_type=$4 and d.source_id=l.source_id and p.embedding is not null and p.embedding_model=$2)
    ) select c.source_type,c.source_id,c.title,c.similarity_score,d.coverage,coalesce(j.status<>'done',false)
      from combined c left join public.policy_search_documents d on d.source_type=c.source_type and d.source_id=c.source_id
      left join public.policy_search_jobs j on j.document_id=d.document_id
      order by c.similarity_score desc,c.source_id limit $3
    $query$,kind||':%') using p_query_embedding,p_embedding_model,budget,kind,policy_search_half(p_query_embedding);
end; $function$;

revoke all on function public.policy_search_half(extensions.vector) from public, anon, authenticated;
grant execute on function public.policy_search_half(extensions.vector) to service_role;
