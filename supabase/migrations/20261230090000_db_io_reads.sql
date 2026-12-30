-- Cut disk reads and index rewrites on the Micro instance (plan: stay on
-- Micro, upgrade only if this is not enough). Measured 2026-12-24..30.

-- 1. The lobbying record list (kind = X, newest first) had no matching index:
--    a sequential scan and sort of 443MB per page view.
create index if not exists lobby_records_kind_date_idx
  on public.lobby_records (kind, source_date desc nulls last, record_id);

-- 2. policy_search_status() scanned the 186MB passages heap to count rows
--    with a vector. Count the few without one through a small partial index.
create index if not exists policy_search_passages_no_embedding_idx
  on public.policy_search_passages (document_id) where embedding is null;

create or replace function public.policy_search_status()
returns jsonb language sql stable set search_path to 'public', 'extensions'
as $function$
  with p as (
    select (select count(*) from policy_search_passages) total,
           (select count(*) from policy_search_passages where embedding is null) missing
  )
  select jsonb_build_object('database_bytes',pg_database_size(current_database()),
    'documents',(select count(*) from policy_search_documents),
    'passages',p.total,'embedded_passages',p.total-p.missing,
    'partial_vector_documents',(select count(*) from policy_search_documents where coverage->>'embedding_coverage'='partial'),
    'without_body',(select count(*) from policy_search_documents where coverage->>'text_status'='unavailable'),
    'pending',(select count(*) from policy_search_jobs where status in ('queued','processing')),
    'failed',(select count(*) from policy_search_jobs where status='failed'),
    'last_refreshed_at',(select max(refreshed_at) from policy_search_documents))
  from p;
$function$;

-- 3. Saving a document rewrote every passage, changed or not, and nearly every
--    rewrite (99.6%) re-inserted the row into its HNSW index. Same function as
--    before plus the final WHERE: leave a passage alone when it brings no new
--    vector and nothing about it differs.
create or replace function public.save_policy_search_document(p_document jsonb, p_passages jsonb, p_token uuid)
returns boolean language plpgsql security definer set search_path to 'public', 'extensions'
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
        when policy_search_passages.input_hash=excluded.input_hash then policy_search_passages.embedded_at end
    where excluded.embedding is not null
      or (policy_search_passages.input_hash,policy_search_passages.field,policy_search_passages.text_content,
          policy_search_passages.source_url,policy_search_passages.target_type,policy_search_passages.target_id)
        is distinct from (excluded.input_hash,excluded.field,excluded.text_content,
          excluded.source_url,excluded.target_type,excluded.target_id);
  end loop;
  delete from policy_search_passages where document_id=ident and passage_index>=jsonb_array_length(p_passages);
  return true;
end; $function$;
