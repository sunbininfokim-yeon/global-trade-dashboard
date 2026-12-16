-- Run on an isolated database after applying the lobbying migrations.
begin;
set local statement_timeout='8s';

do $$
declare
  worker uuid := gen_random_uuid();
  profile text := 'test-fara-queue-search';
  job jsonb;
  result jsonb;
begin
  insert into lobby_records(record_id,source,kind,source_url,source_date,raw_payload,payload_hash,text_state)
    values
    ('fara:test-resume','fara','document','https://efile.fara.gov/docs/resume','2099-01-01','{}','old','extracted'),
    ('fara:test-fresh','fara','document','https://efile.fara.gov/docs/fresh','2099-01-02','{}','new','extracted'),
    ('fara:test-office','fara','document','https://efile.fara.gov/','2099-01-02','{}','meta','pending'),
    ('fara:test-pdf','fara','document','https://efile.fara.gov/docs/pdf','2099-01-02','{}','meta','pending');

  if (select record_id from lobby_next_fara_pdfs(1)) is distinct from 'fara:test-pdf' then
    raise exception 'PDF queue did not select the eligible PDF';
  end if;
  if exists(select 1 from lobby_next_fara_pdfs(0)) then raise exception 'Zero limit returned a PDF'; end if;
  if has_function_privilege('anon','lobby_next_fara_pdfs(integer)','execute') then
    raise exception 'Public PDF queue RPC';
  end if;

  insert into lobby_structure_jobs(record_id,source_version,profile,status,next_ordinal,last_attempt_at)
    values('fara:test-resume','old:',profile,'partial',7,now()-interval '1 day');
  job := lobby_claim_structure(worker,profile,'fara');
  if job->>'record_id' is distinct from 'fara:test-resume' or (job->>'next_ordinal')::int is distinct from 7 then
    raise exception 'Resumable FARA job did not keep its cursor or priority';
  end if;
  job := lobby_claim_structure(gen_random_uuid(),profile,'fara');
  if job->>'record_id' is distinct from 'fara:test-fresh' then raise exception 'Active lease was not skipped'; end if;

  update lobby_records set payload_hash='revision' where record_id='fara:test-resume';
  job := lobby_claim_structure(worker,profile,'fara');
  if job->>'source_version' is distinct from 'revision:' or (job->>'next_ordinal')::int is distinct from 0 then
    raise exception 'A new source version inherited an old cursor';
  end if;

  insert into lobby_cards(card_id,version,source,record_id,source_url,abstract,review_status,search_vector)
    values ('test-fara-keyword','test','fara','fara:test-resume','https://efile.fara.gov/docs/resume',
      'steel tariffs and supply chain provisions','machine_extracted',to_tsvector('simple','steel tariffs and supply chain provisions'));
  result := lobby_card_search('{"q":"철강","source":"fara"}');
  if not (result->'items' @> '[{"card_id":"test-fara-keyword"}]') then
    raise exception 'Korean alias did not match the FARA card';
  end if;
  result := lobby_card_search('{"q":"\"supply chain\" OR datacenter","source":"fara"}');
  if not (result->'items' @> '[{"card_id":"test-fara-keyword"}]') then
    raise exception 'Phrase or OR keyword search did not match the FARA card';
  end if;
  result := lobby_card_search('{"q":"steel -tariffs","source":"fara"}');
  if result->'items' @> '[{"card_id":"test-fara-keyword"}]' then
    raise exception 'Excluded keyword matched the FARA card';
  end if;
end $$;
rollback;
