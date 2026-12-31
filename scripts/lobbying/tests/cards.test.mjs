import test from 'node:test';
import assert from 'node:assert/strict';
import { ldaCard, faraCard, themes, truncate, cosine, hashText, ABSTRACT_CHARS } from '../cards.mjs';
import { measure, pickSample, compareDims, embed, parseArgs } from '../embed_cards.mjs';

const record = {
  client_name: 'UPL LIMITED', registrant_name: 'Example Strategies', source_date: '2026-10-20',
  source_url: 'https://lda.gov/filings/public/filing/x/print/', country_codes: ['US'], filing_year: '2026',
  foreign_entities: [{ name: 'UPL LIMITED', country: 'IN' }, { name: '', country: 'JP' }],
};
const activity = (description, issue_code = 'TRD', id = 'lda:x:0') => ({
  activity_id: id, record_id: 'lda:x', description, issue_code,
  government_entities: [{ id: 1, name: 'SENATE' }, { id: 2, name: 'Commerce, Dept of (DOC)' }],
});

test('LDA card keeps who/where as columns and hashes only the issue text', () => {
  const card = ldaCard(activity('  CHIPS Act   incentives for a new fab '), record);
  assert.equal(card.actor_name, 'UPL LIMITED');
  assert.deepEqual(card.countries, ['US', 'IN']);
  assert.deepEqual(card.targets, ['SENATE', 'Commerce, Dept of (DOC)']);
  assert.equal(card.intermediary, 'Example Strategies');
  assert.equal(card.filing_year, 2026);
  assert.equal(card.embed_text, 'CHIPS Act incentives for a new fab');
  assert.equal(card.text_hash, hashText('CHIPS Act incentives for a new fab'));
  assert.deepEqual(card.themes, ['semiconductors']);
  // Same text from another client/quarter shares the vector.
  const other = ldaCard(activity('CHIPS Act incentives for a new fab', 'TRD', 'lda:y:0'), { ...record, client_name: 'Other' });
  assert.equal(other.text_hash, card.text_hash);
});

test('abstract is bounded and empty descriptions get no vector', () => {
  assert.equal(ldaCard(activity('x'.repeat(5000)), record).abstract.length, ABSTRACT_CHARS);
  const empty = ldaCard(activity('   '), record);
  assert.equal(empty.text_hash, null);
  assert.equal(empty.embed_text, null);
});

test('themes come from keywords or LDA issue codes, with the reason kept', () => {
  assert.deepEqual(themes('Issues related to LNG export permits', 'FUE'), { energy: 'keyword+issue_code' });
  assert.deepEqual(themes('Section 232 tariffs', 'AUT'), { automotive: 'issue_code' });
  assert.deepEqual(themes('rare earth magnets and lithium supply'), { critical_minerals: 'keyword' });
  assert.deepEqual(themes('data center power demand'), { data_centers: 'keyword' });
  assert.deepEqual(themes('soil conservation and turmoil'), {});
});

test('FARA card uses the extracted principal country and recipients', () => {
  const card = faraCard({
    unit_id: 'u1', record_id: 'fara:document:a', principal_kind: 'government', principal_country: 'JP',
    recipient_branches: ['legislative'], review_status: 'machine_extracted', source_url: 'https://efile.fara.gov/docs/a.pdf',
    registrant_name: 'Firm', source_date: '2025-05-01', occurred_on: null,
    detail: { issue: 'semiconductor export controls', quote: 'Met staff of Senator X about semiconductor export controls.',
      summary_ko: '반도체 수출통제 관련 면담', principal: { name: 'Embassy of Japan', country: 'JP' },
      recipients: [{ name: 'Senator X', organization: null, department: null }] },
  });
  assert.equal(card.actor_country, 'JP');
  assert.equal(card.filing_year, 2025);
  assert.deepEqual(card.targets, ['Senator X']);
  assert.deepEqual(card.themes, ['semiconductors']);
  assert.equal(card.summary_ko, '반도체 수출통제 관련 면담');
});

test('MRL truncation renormalizes and rejects bad vectors', () => {
  const v = truncate([3, 4, 12], 2);
  assert.ok(Math.abs(cosine(v, v) - 1) < 1e-12);
  assert.throws(() => truncate([1], 2));
  assert.throws(() => truncate([0, 0, 1], 2));
});

test('measure counts unique recent texts and estimates storage', () => {
  const cards = [
    ldaCard(activity('Energy permitting', 'ENG', 'a'), record),
    ldaCard(activity('Energy permitting', 'ENG', 'b'), record),
    ldaCard(activity('Old issue', 'TRD', 'c'), { ...record, source_date: '2021-03-01', filing_year: '2021', foreign_entities: [] }),
  ];
  const m = measure(cards, '2024-01-01');
  assert.equal(m.cards, 3);
  assert.equal(m.unique_texts_all, 2);
  assert.equal(m.cards_recent, 2);
  assert.equal(m.unique_texts_recent, 1);
  assert.equal(m.themes.energy, 2);
  assert.ok(m.estimated_storage_mb.bytes > 1500);
});

test('sample spreads across themes and dedupes text', () => {
  const cards = ['LNG exports', 'LNG exports', 'lithium mining', 'tax policy', 'chip foundry grants'].map((t, i) => ldaCard(activity(t, 'TRD', String(i)), record));
  const sample = pickSample(cards, 10);
  assert.equal(sample.length, 4);
});

test('dimension comparison reports overlap with the full vector', () => {
  const sample = [0, 1, 2].map(i => ldaCard(activity('LNG exports ' + i, 'ENG', String(i)), record));
  const docs = [[1, 0, 0, 0], [0, 1, 0, 0], [0.9, 0.1, 0, 0]].map(v => truncate(v, 4));
  const out = compareDims(sample, docs, { energy: truncate([1, 0.05, 0, 0], 4) }, [2], 2);
  assert.equal(out.energy.overlap_2, 1);
  assert.equal(out.energy.keyword_agree_2, 1);
});

test('embedding batches requests and retries rate limits', async () => {
  let calls = 0;
  const fetcher = async (_url, init) => {
    calls++;
    if (calls === 1) return { ok: false, status: 429, body: { cancel: async () => {} } };
    const n = JSON.parse(init.body).requests.length;
    return { ok: true, json: async () => ({ embeddings: Array.from({ length: n }, () => ({ values: [1, 0] })) }) };
  };
  const realTimeout = globalThis.setTimeout;
  globalThis.setTimeout = fn => realTimeout(fn, 0);
  try {
    const out = await embed(Array.from({ length: 120 }, (_, i) => 't' + i), 'RETRIEVAL_DOCUMENT', 768, 'k', fetcher);
    assert.equal(out.length, 120);
    assert.equal(calls, 4); // one retry + three batches of <=50
  } finally { globalThis.setTimeout = realTimeout; }
});

test('arguments are validated', () => {
  assert.equal(parseArgs([]).mode, 'measure');
  assert.throws(() => parseArgs(['--mode', 'drop']));
  assert.throws(() => parseArgs(['--since', 'yesterday']));
});

test('vector upserts halve and retry after a statement timeout', async () => {
  const { upsertVectors } = await import('../embed_cards.mjs');
  const calls = [];
  const rpc = async (_name, { p_rows }) => {
    calls.push(p_rows.length);
    if (p_rows.length > 20) { const e = Error('Database HTTP 500'); e.status = 500; throw e; }
  };
  const written = await upsertVectors(rpc, Array.from({ length: 50 }, (_, i) => ({ text_hash: String(i) })), async () => {});
  assert.equal(written, 50);
  assert.deepEqual(calls, [50, 25, 13, 12, 25, 13, 12]);
  // A single row that keeps timing out gets two more tries, then gives up.
  let single = 0;
  const flaky = async () => { single++; if (single < 3) { const e = Error('Database HTTP 500'); e.status = 500; throw e; } };
  assert.equal(await upsertVectors(flaky, [{}], async () => {}), 1);
  const stuck = async () => { const e = Error('Database HTTP 500'); e.status = 500; throw e; };
  await assert.rejects(upsertVectors(stuck, [{}], async () => {}));
  const fatal = async () => { const e = Error('Database HTTP 400'); e.status = 400; throw e; };
  await assert.rejects(upsertVectors(fatal, [{}], async () => {}));
});

test('vector scope: recent cards, plus older themed or non-US cards only', async () => {
  const { wantsVector } = await import('../embed_cards.mjs');
  const old = { ...record, source_date: '2021-06-01', filing_year: '2021', foreign_entities: [] };
  assert.equal(wantsVector(ldaCard(activity('Tax policy', 'TAX'), old), '2024-12-10'), false);
  assert.equal(wantsVector(ldaCard(activity('LNG export permits', 'FUE'), old), '2024-12-10'), true);
  assert.equal(wantsVector(ldaCard(activity('Tax policy', 'TAX'), { ...old, foreign_entities: [{ name: 'X', country: 'KR' }] }), '2024-12-10'), true);
  assert.equal(wantsVector(ldaCard(activity('Tax policy', 'TAX'), { ...old, source_date: '2026-01-01' }), '2024-12-10'), true);
  assert.equal(wantsVector(ldaCard(activity('  '), { ...old, source_date: '2026-01-01' }), '2024-12-10'), false);
});

test('incremental: write defaults to auto cursor, sample must read everything', () => {
  assert.equal(parseArgs(['--mode', 'write']).changed, 'auto');
  assert.equal(parseArgs([]).changed, 'full');
  assert.equal(parseArgs(['--mode', 'write', '--changed', '2026-12-01T00:00:00Z']).changed, '2026-12-01T00:00:00Z');
  assert.throws(() => parseArgs(['--mode', 'write', '--changed', 'soon']));
  assert.throws(() => parseArgs(['--mode', 'sample', '--changed', 'auto']));
});

test('incremental: cursor is the newest LDA card minus six hours', async () => {
  const { changedCursor } = await import('../embed_cards.mjs');
  const seen = [];
  const db = async path => { seen.push(path); return path.startsWith('rpc/') ? null : [{ updated_at: '2026-12-10T12:00:00Z' }]; };
  assert.equal(await changedCursor(db, 'auto', Date.parse('2026-12-11T00:00:00Z')), '2026-12-10T06:00:00.000Z');
  assert.equal(seen[0], 'rpc/lobby_card_cursor_get');
  assert.match(seen[1], /^lobby_cards\?select=updated_at&source=eq\.lda&order=updated_at\.desc&limit=1$/);
  // A saved progress point wins over the newest card.
  const saved = async path => path.startsWith('rpc/') ? '2026-12-20T03:00:00+00:00' : [{ updated_at: '2026-12-23T00:00:00Z' }];
  assert.equal(await changedCursor(saved, 'auto', Date.parse('2026-12-23T01:00:00Z')), '2026-12-20T02:50:00.000Z');
  assert.equal(await changedCursor(async () => [], 'auto'), null); // no cards yet: full read
  assert.equal(await changedCursor(db, 'full'), null);
  assert.equal(await changedCursor(db, '2026-12-01T00:00:00Z'), '2026-12-01T00:00:00.000Z');
});

test('incremental: loads only activities of changed records', async () => {
  const { loadCards, inList } = await import('../embed_cards.mjs');
  assert.equal(inList(['lda:a', 'x"y']), 'in.("lda:a","x\\"y")');
  const paths = [];
  const db = async path => {
    paths.push(decodeURIComponent(path));
    const table = path.split('?')[0];
    if (table === 'lobby_records') return [{ record_id: 'lda:x' }];
    if (table === 'lobby_activities') return [{ ...activity('Semiconductor export controls'), lobby_records: record }];
    return [];
  };
  const cards = await loadCards(db, 0, '2026-12-10T06:00:00.000Z');
  assert.equal(cards.filter(c => c.source === 'lda').length, 1);
  assert.ok(paths[0].startsWith('lobby_records?select=record_id') && paths[0].includes('updated_at=gte.2026-12-10T06:00:00.000Z'));
  assert.ok(paths[0].includes('order=updated_at.asc,record_id.asc'), 'pages follow the (source, updated_at, record_id) index');
  assert.ok(paths[1].includes('record_id=in.("lda:x")'));
  assert.ok(paths.some(p => p.startsWith('lobby_current_units?')), 'FARA is always read whole');
});

test('incremental: cards keep record time order and carry record_at', async () => {
  const { loadCards } = await import('../embed_cards.mjs');
  const records = [{ record_id: 'lda:b', updated_at: '2026-12-20T01:00:00Z' }, { record_id: 'lda:a', updated_at: '2026-12-20T02:00:00Z' }];
  const db = async path => {
    const table = path.split('?')[0];
    if (table === 'lobby_records') return records;
    if (table === 'lobby_activities') return ['lda:a', 'lda:b'].map(id => ({ ...activity('Chips'), activity_id: id + ':0', record_id: id, lobby_records: record }));
    return [];
  };
  const cards = (await loadCards(db, 0, '2026-12-19T00:00:00Z')).filter(c => c.source === 'lda');
  assert.deepEqual(cards.map(c => c.record_at), ['2026-12-20T01:00:00Z', '2026-12-20T02:00:00Z']);
});

test('write: saves the cursor after each batch and stops at the deadline', async () => {
  const { write } = await import('../embed_cards.mjs');
  const calls = [];
  const db = async (path, body) => { calls.push([path, body]); return path === 'rpc/lobby_upsert_cards' ? 500 : path.endsWith('cursor_set') ? body.p_at : []; };
  const cards = Array.from({ length: 1200 }, (_, i) => ({ card_id: 'c' + i, text_hash: null, themes: [], foreign_entities: [], countries: [],
    record_at: '2026-12-20T00:00:' + String(Math.floor(i / 100)).padStart(2, '0') + 'Z' }));
  const done = await write(db, cards, '2024-12-01', 'k');
  assert.equal(done.complete, true);
  const sets = calls.filter(c => c[0] === 'rpc/lobby_card_cursor_set').map(c => c[1].p_at);
  assert.deepEqual(sets, ['2026-12-20T00:00:04Z', '2026-12-20T00:00:09Z', '2026-12-20T00:00:11Z']);
  assert.ok(calls.filter(c => c[0] === 'rpc/lobby_upsert_cards').every(c => c[1].p_rows.every(r => !('record_at' in r))));
  calls.length = 0;
  const stopped = await write(db, cards, '2024-12-01', 'k', { deadline: Date.now() - 1 });
  assert.equal(stopped.complete, false);
  assert.equal(stopped.cards_left, 1200);
  assert.equal(calls.length, 0, 'nothing written past the deadline');
});

test('incremental: next page starts after the last (updated_at, record_id)', async () => {
  const { loadCards } = await import('../embed_cards.mjs');
  const paths = [];
  const full = Array.from({ length: 1000 }, (_, i) => ({ record_id: 'lda:' + String(i).padStart(4, '0'), updated_at: '2026-12-20T00:00:00+00:00' }));
  const db = async path => {
    paths.push(decodeURIComponent(path));
    if (!path.startsWith('lobby_records')) return [];
    return paths.filter(p => p.startsWith('lobby_records')).length === 1 ? full : [];
  };
  await loadCards(db, 0, '2026-12-10T06:00:00.000Z');
  const second = paths.filter(p => p.startsWith('lobby_records'))[1];
  assert.ok(second, 'a full page asks for the next one');
  assert.ok(second.includes('updated_at=gte.2026-12-20T00:00:00+00:00'));
  assert.ok(second.includes('or=(updated_at.gt."2026-12-20T00:00:00+00:00",and(updated_at.eq."2026-12-20T00:00:00+00:00",record_id.gt."lda:0999"))'));
});

test('write: persistent database timeouts stop the run with progress kept', async () => {
  const { write } = await import('../embed_cards.mjs');
  let upserts = 0;
  const db = async (path, body) => {
    if (path === 'rpc/lobby_upsert_cards' && ++upserts > 1) { const e = Error('Database HTTP 500'); e.status = 500; throw e; }
    return path.endsWith('cursor_set') ? body.p_at : 500;
  };
  const cards = Array.from({ length: 1000 }, (_, i) => ({ card_id: 'c' + i, text_hash: null, themes: [], foreign_entities: [], countries: [],
    record_at: i < 500 ? '2026-12-20T00:00:01Z' : '2026-12-20T00:00:02Z' }));
  const out = await write(db, cards, '2024-12-01', 'k', { wait: async () => {} });
  assert.equal(out.complete, false);
  assert.equal(out.stopped, 'database timeouts');
  assert.equal(out.cards_written, 500);
  assert.equal(out.cursor, '2026-12-20T00:00:01Z');
});

test('write: pauses between batches, not after the last', async () => {
  const { write, parseArgs } = await import('../embed_cards.mjs');
  assert.equal(parseArgs(['--mode', 'write']).pauseSeconds, 3);
  assert.equal(parseArgs(['--mode', 'write']).budgetMinutes, 20);
  const pauses = [];
  const db = async (path, body) => path.endsWith('cursor_set') ? body.p_at : 500;
  const cards = Array.from({ length: 1200 }, (_, i) => ({ card_id: 'c' + i, text_hash: null, themes: [], foreign_entities: [], countries: [] }));
  await write(db, cards, '2024-12-01', 'k', { pauseMs: 3000, wait: async ms => { pauses.push(ms); } });
  assert.deepEqual(pauses, [3000, 3000]);
});

test('lanes: cards never touch Gemini, vectors wait on HTTP 402 with their own cursor', async () => {
  const { write, vectorsLane } = await import('../embed_cards.mjs');
  const calls = [];
  const db = async (path, body) => { calls.push([path, body]); return path.endsWith('cursor_set') ? body.p_at : path.endsWith('missing') ? ['h1'] : 1; };
  const cards = [{ card_id: 'c1', source: 'lda', record_id: 'lda:1', text_hash: 'h1', embed_text: 't', occurred_on: '2026-12-01', themes: [], foreign_entities: [], countries: [], record_at: '2026-12-20T00:00:01Z' }];
  assert.equal((await write(db, cards, '2024-12-01', null)).complete, true);
  assert.deepEqual(calls.map(c => c[0]), ['rpc/lobby_upsert_cards', 'rpc/lobby_refresh_bill_filings', 'rpc/lobby_card_cursor_set']);
  assert.deepEqual(calls[1][1], { p_record_ids: ['lda:1'] });
  assert.equal(calls[2][1].p_source, 'lda');

  const realFetch = globalThis.fetch;
  calls.length = 0;
  globalThis.fetch = async () => ({ ok: false, status: 402, body: null });
  try {
    const out = await write(db, cards, '2024-12-01', 'k', { lane: 'vectors' });
    assert.equal(out.stopped, 'Embedding provider HTTP 402');
    assert.ok(!calls.some(c => c[0].endsWith('cursor_set')), 'cursor stays for the next run');
    calls.length = 0;
    const lane = await vectorsLane(db, { changed: 'auto', since: '2024-12-01', maxCards: 0 }, 'k', Infinity, () => ({}));
    assert.deepEqual(lane, { skipped: 'Embedding provider HTTP 402' });
    assert.equal(calls.length, 0, 'the backlog is not read when Gemini refuses');
    globalThis.fetch = async () => ({ ok: true, json: async () => ({ embeddings: [{ values: Array(3072).fill(0.1) }] }) });
    const done = await write(db, cards, '2024-12-01', 'k', { lane: 'vectors' });
    assert.equal(done.vectors_written, 1);
    assert.equal(calls.at(-1)[1].p_source, 'lda-vectors');
    assert.ok(!calls.some(c => c[0] === 'rpc/lobby_upsert_cards'));
  } finally { globalThis.fetch = realFetch; }
});

test('parent companies: US subsidiaries get the parent country', async () => {
  const { parentOf } = await import('../parents.mjs');
  const cases = {
    'SAMSUNG ELECTRONICS AMERICA, INC.': 'KR', 'SK AMERICAS, INC.': 'KR', 'LG ENERGY SOLUTIONS, LTD.': 'KR',
    'HANWHA Q CELLS AMERICA INC.': 'KR', 'COUPANG, INC.': 'KR', 'HD HYUNDAI ELECTRIC CO. LTD.': 'KR',
    'DAERYOOK & AJU LLC (ON BEHALF OF POSCO INTERNATIONAL CORPORATION)': 'KR',
    'TOYOTA MOTOR NORTH AMERICA, INC.': 'JP', 'TSMC ARIZONA': 'TW', 'GENENTECH, INC.': 'CH',
    'TIBER CREEK GROUP OBO SIEMENS HEALTHINEERS': 'DE', 'ABB, INC.': 'CH', 'AVANGRID, INC.': 'ES',
  };
  for (const [name, country] of Object.entries(cases)) assert.equal(parentOf(name)?.country, country, name);
  for (const name of ['UNIVERSITY OF ROCHESTER', 'CJ LAKE, LLC (ON BEHALF OF COUNTY OF ALAMEDA)', 'ABBOTT LABORATORIES',
    'ABBVIE INC.', 'SK HART MANAGEMENT, LLC', 'TIKTOK USDS JOINT VENTURE LLC', 'TWENTY-SIX DEFENSE FKA ELBIT SYSTEMS OF AMERICA',
    'HARD ROCK JAPAN K.K.', 'CITY OF CHARLOTTE', 'INTEL CORPORATION'])
    assert.equal(parentOf(name), null, name);
});

test('parent companies: card country, actor country and entity provenance', () => {
  const us = { ...record, client_name: 'SAMSUNG ELECTRONICS AMERICA, INC.', foreign_entities: [] };
  const card = ldaCard(activity('CHIPS Act incentives'), us);
  assert.equal(card.actor_country, 'KR');
  assert.deepEqual(card.countries, ['US', 'KR']);
  assert.deepEqual(card.foreign_entities, [{ name: 'Samsung', country: 'KR', via: 'parent' }]);
  // already disclosed as a foreign entity: no duplicate
  const disclosed = ldaCard(activity('x'), { ...us, foreign_entities: [{ name: 'SAMSUNG ELECTRONICS CO', country: 'KR' }] });
  assert.equal(disclosed.foreign_entities.length, 1);
  // unmapped client keeps the filed country
  assert.equal(ldaCard(activity('x'), { ...record, client_name: 'INTEL CORPORATION', foreign_entities: [] }).actor_country, 'US');
});
