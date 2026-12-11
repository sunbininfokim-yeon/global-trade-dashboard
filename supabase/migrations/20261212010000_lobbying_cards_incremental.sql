-- Incremental card writes (scripts/lobbying/embed_cards.mjs --changed-since):
-- find LDA records changed after the newest LDA card, then their activities.
create index if not exists lobby_records_source_updated on public.lobby_records (source, updated_at, record_id);
create index if not exists lobby_cards_source_updated on public.lobby_cards (source, updated_at desc);
