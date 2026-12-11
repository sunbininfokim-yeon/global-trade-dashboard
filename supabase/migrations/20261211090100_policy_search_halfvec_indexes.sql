-- HNSW on the 768 halfvec column, one partial index per bucket of
-- policy_search_nearest() (20261211090200). Built single-worker: parallel builds
-- exceed Micro shared memory, and a single index over all rows overruns 60s.
set local maintenance_work_mem = '200MB';
set local max_parallel_maintenance_workers = 0;
create index if not exists policy_search_passages_public_law_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops) where embedding is not null and document_id like 'public_law:%';
create index if not exists policy_search_passages_executive_order_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops) where embedding is not null and document_id like 'executive_order:%';
create index if not exists policy_search_passages_regulation_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops) where embedding is not null and document_id like 'regulation:%';
create index if not exists policy_search_passages_bill_senate_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops)
  where embedding is not null and document_id like 'bill:%' and document_id ~ '^bill:[0-9]+-s';
create index if not exists policy_search_passages_bill_house_even_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops)
  where embedding is not null and document_id like 'bill:%' and document_id !~ '^bill:[0-9]+-s' and document_id ~ '[02468]$';
create index if not exists policy_search_passages_bill_house_odd_ann on public.policy_search_passages
  using hnsw (embedding extensions.halfvec_cosine_ops)
  where embedding is not null and document_id like 'bill:%' and document_id !~ '^bill:[0-9]+-s' and document_id !~ '[02468]$';
