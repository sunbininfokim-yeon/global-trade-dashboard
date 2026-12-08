begin;
set local lock_timeout = '1s';
set local statement_timeout = '20s';

-- Keep the principal refresh from reading unrelated FARA records in ID order.
create index if not exists lobby_records_principal_candidates_idx
  on public.lobby_records (record_id)
  where (kind = 'principal' or source = 'lda') and nullif(client_name, '') is not null;

commit;
