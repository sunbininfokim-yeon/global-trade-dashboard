-- One HNSW over all 94k passages cannot be built on Micro compute: it outgrows
-- shared memory in parallel and the single-worker build overruns the 60s
-- migration window. The passages are split into partial indexes no larger than
-- ~28k rows (each builds in <40s), and every vector read goes through
-- policy_search_nearest(), which queries each bucket with the exact predicate of
-- its index and merges. Buckets partition the table: a new document type needs
-- a new bucket here and an index in 20261211090100. Callers set ef_search
-- (100: each bucket is a cold disk walk on Micro; 200 took 9s) and take at
-- most that many rows per bucket.
create or replace function public.policy_search_nearest(p_h extensions.halfvec, p_model text, p_kind text, p_limit integer)
returns table(document_id text, distance double precision)
language sql stable
set search_path to 'public', 'extensions'
-- Large limits make the planner cost HNSW above a seq scan + sort (7s on
-- Micro); HNSW returns at most ef_search rows anyway, so force the index.
set enable_seqscan to off
as $$
  select x.document_id, x.distance from (
    (select p.document_id, p.embedding<=>p_h distance from policy_search_passages p
      where p_kind in ('all','public_law') and p.embedding is not null and p.document_id like 'public_law:%' and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
    union all
    (select p.document_id, p.embedding<=>p_h from policy_search_passages p
      where p_kind in ('all','executive_order') and p.embedding is not null and p.document_id like 'executive_order:%' and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
    union all
    (select p.document_id, p.embedding<=>p_h from policy_search_passages p
      where p_kind in ('all','regulation') and p.embedding is not null and p.document_id like 'regulation:%' and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
    union all
    (select p.document_id, p.embedding<=>p_h from policy_search_passages p
      where p_kind in ('all','bill') and p.embedding is not null and p.document_id like 'bill:%' and p.document_id ~ '^bill:[0-9]+-s'
        and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
    union all
    (select p.document_id, p.embedding<=>p_h from policy_search_passages p
      where p_kind in ('all','bill') and p.embedding is not null and p.document_id like 'bill:%' and p.document_id !~ '^bill:[0-9]+-s'
        and p.document_id ~ '[02468]$' and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
    union all
    (select p.document_id, p.embedding<=>p_h from policy_search_passages p
      where p_kind in ('all','bill') and p.embedding is not null and p.document_id like 'bill:%' and p.document_id !~ '^bill:[0-9]+-s'
        and p.document_id !~ '[02468]$' and p.embedding_model=p_model
      order by p.embedding<=>p_h limit p_limit)
  ) x order by x.distance limit p_limit
$$;

create or replace function public.search_policy_document_vectors(p_query_embedding extensions.vector, p_embedding_model text, p_result_limit integer default 50)
 returns table(source_type text, source_id text, title text, similarity_score double precision)
 language plpgsql stable
 set search_path to 'public', 'extensions'
as $function$
declare budget int:=least(greatest(p_result_limit,1),100);
begin
  if p_query_embedding is null then return; end if;
  perform set_config('hnsw.ef_search','100',true);
  return query
  select d.source_type,d.source_id,d.title,(1-n.distance)::double precision
  from (select n.document_id,min(n.distance) distance
        from policy_search_nearest(policy_search_half(p_query_embedding),p_embedding_model,'all',budget*24) n
        group by n.document_id) n
  join policy_search_documents d using(document_id)
  order by 4 desc,d.document_id limit budget;
end; $function$;

create or replace function public.search_policy_vectors_for_type(p_query_embedding extensions.vector, p_embedding_model text, p_source_type text, p_per_type_limit integer default 25)
 returns table(source_type text, source_id text, title text, similarity_score double precision, coverage jsonb, refresh_pending boolean)
 language plpgsql stable
 set search_path to 'public', 'extensions'
as $function$
declare kind text:=p_source_type; budget int:=least(greatest(p_per_type_limit,1),50);
begin
  if p_query_embedding is null or kind not in ('bill','public_law','executive_order','regulation') then return; end if;
  perform set_config('hnsw.ef_search','100',true);
  return query
    with nearest as materialized (
      select * from public.policy_search_nearest(public.policy_search_half(p_query_embedding),p_embedding_model,kind,budget*24)
    ), fresh as (
      select d.source_type,d.source_id,d.title,(1-min(n.distance))::double precision similarity_score
      from nearest n join public.policy_search_documents d using(document_id)
      where d.source_type=kind group by d.source_type,d.source_id,d.title
      order by 4 desc,d.source_id limit budget
    ), combined as (
      select * from fresh union all
      select l.* from public.search_policy_legacy_vectors_for_type(p_query_embedding,p_embedding_model,kind,budget*2) l
      where not exists(select 1 from public.policy_search_documents d join public.policy_search_passages p using(document_id)
        where d.source_type=kind and d.source_id=l.source_id and p.embedding is not null and p.embedding_model=p_embedding_model)
    ) select c.source_type,c.source_id,c.title,c.similarity_score,d.coverage,coalesce(j.status<>'done',false)
      from combined c left join public.policy_search_documents d on d.source_type=c.source_type and d.source_id=c.source_id
      left join public.policy_search_jobs j on j.document_id=d.document_id
      order by c.similarity_score desc,c.source_id limit budget;
end; $function$;

revoke all on function public.policy_search_nearest(extensions.halfvec,text,text,integer) from public, anon, authenticated;
grant execute on function public.policy_search_nearest(extensions.halfvec,text,text,integer) to service_role;
