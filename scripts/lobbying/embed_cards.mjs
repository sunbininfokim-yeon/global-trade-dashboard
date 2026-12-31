// Builds LDA+FARA activity cards and their 768-dim embeddings in GitHub Actions.
//
//   --mode measure  read-only: card counts, duplicate text ratio, storage estimate
//   --mode sample   measure + embed a sample once at 3072 dims, compare
//                   3072/1536/768/256 on Korean theme queries. No DB writes.
//   --mode write    upsert cards and missing vectors through the Supabase
//                   contract in docs/ops/lobbying-vectors.md (Codex migration).
//
//   --changed auto  (default for write) only LDA records updated since the
//                   newest LDA card, minus a 6h overlap; FARA is always read whole
//                   (tens of rows). --changed full reads everything; an ISO
//                   timestamp sets the cursor by hand.
//
// Report: <out>/report.json and report.md (also the Actions step summary).
import { mkdirSync, writeFileSync, appendFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { ldaCard, faraCard, truncate, cosine, estimateBytes, MODEL, DIMENSIONS, CARD_VERSION, THEMES } from './cards.mjs';

const PAGE = 1000;
const EMBED_BATCH = 50;
const VECTOR_BATCH = 20; // HNSW inserts on a cold Micro disk: 50 per call ran past 8s

export const QUERIES = {
  semiconductors: '반도체 보조금, 반도체 수출통제, 칩 제조 공장 관련 로비',
  critical_minerals: '핵심광물, 희토류, 리튬 공급망 관련 로비',
  energy: 'LNG 수출, 원자력, 전력망 등 에너지 정책 로비',
  data_centers: '데이터센터 전력 수요와 AI 인프라 관련 로비',
  automotive: '전기차 세액공제와 자동차 관세 관련 로비',
};

export function parseArgs(argv) {
  const args = { mode: 'measure', since: null, sample: 300, maxCards: 0, changed: null, budgetMinutes: 20, pauseSeconds: 3, out: 'lobbying-vectors-report' };
  for (let i = 0; i < argv.length; i += 2) {
    const [key, value] = [argv[i], argv[i + 1]];
    if (key === '--mode') args.mode = value;
    else if (key === '--since') args.since = value;
    else if (key === '--sample') args.sample = Number(value);
    else if (key === '--max-cards') args.maxCards = Number(value);
    else if (key === '--out') args.out = value;
    else if (key === '--changed') args.changed = value;
    else if (key === '--budget-minutes') args.budgetMinutes = Number(value);
    else if (key === '--pause-seconds') args.pauseSeconds = Number(value);
    else throw Error('Unknown argument ' + key);
  }
  if (!['measure', 'sample', 'write'].includes(args.mode)) throw Error('Invalid mode');
  if (!Number.isInteger(args.sample) || args.sample < 10 || args.sample > 2000) throw Error('Invalid sample size');
  if (!Number.isInteger(args.maxCards) || args.maxCards < 0) throw Error('Invalid max cards');
  if (!(args.budgetMinutes > 0)) throw Error('Invalid budget');
  if (!(args.pauseSeconds >= 0)) throw Error('Invalid pause');
  if (!args.changed) args.changed = args.mode === 'write' ? 'auto' : 'full';
  if (args.changed !== 'auto' && args.changed !== 'full' && Number.isNaN(Date.parse(args.changed))) throw Error('Invalid --changed');
  if (args.mode === 'sample' && args.changed !== 'full') throw Error('sample mode reads every card');
  if (!args.since) {
    const d = new Date(); d.setUTCFullYear(d.getUTCFullYear() - 2);
    args.since = d.toISOString().slice(0, 10);
  }
  if (!/^\d{4}-\d{2}-\d{2}$/.test(args.since)) throw Error('Invalid --since date');
  return args;
}

function database() {
  const url = process.env.SUPABASE_URL, secret = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !secret) throw Error('Missing database credentials');
  const headers = { apikey: secret, 'Content-Type': 'application/json' };
  if (secret.startsWith('eyJ')) headers.Authorization = 'Bearer ' + secret;
  return async (path, body) => {
    const response = await fetch(url.replace(/\/$/, '') + '/rest/v1/' + path, {
      method: body === undefined ? 'GET' : 'POST', headers,
      body: body === undefined ? undefined : JSON.stringify(body), signal: AbortSignal.timeout(90000),
    });
    // Never print response bodies: they can carry database values.
    if (!response.ok) { await response.body?.cancel(); const e = Error('Database HTTP ' + response.status); e.status = response.status; throw e; }
    const text = await response.text();
    return text ? JSON.parse(text) : null;
  };
}

// Keyset pages: each request stays an index range scan under the 8s timeout.
async function* pages(db, table, key, select, filters = {}) {
  let after = null;
  for (;;) {
    const q = new URLSearchParams({ select, order: key + '.asc', limit: String(PAGE), ...filters });
    if (after) q.set(key, 'gt.' + after);
    const rows = await db(table + '?' + q);
    if (!rows.length) return;
    yield rows;
    after = rows[rows.length - 1][key];
    if (rows.length < PAGE) return;
  }
}

// Changed records in (updated_at, record_id) order, the order of the
// lobby_records(source, updated_at, record_id) index. Paging them by record_id
// instead walked the primary key and filtered ~200k rows per page (42s, over
// the 8s statement timeout: every scheduled run from 2026-12-19 failed).
// The lower bound moves with each page so the index range shrinks; the or()
// keeps rows that share the last page's timestamp (batch upserts do).
async function* changedRecords(db, since) {
  let last = null;
  for (;;) {
    const q = new URLSearchParams({ select: 'record_id,updated_at', source: 'eq.lda',
      updated_at: 'gte.' + (last ? last.updated_at : since), order: 'updated_at.asc,record_id.asc', limit: String(PAGE) });
    if (last) q.set('or', `(updated_at.gt."${last.updated_at}",and(updated_at.eq."${last.updated_at}",record_id.gt.${JSON.stringify(last.record_id)}))`);
    const rows = await db('lobby_records?' + q);
    if (!rows.length) return;
    yield rows;
    last = rows[rows.length - 1];
    if (rows.length < PAGE) return;
  }
}

const OVERLAP_MS = 6 * 3600 * 1000;
// A saved cursor only has to cover commits still in flight when it was saved;
// server calls are cut at 8s, so ten minutes is ample.
const SAVED_OVERLAP_MS = 10 * 60 * 1000;
// LDA cards read per lane and run. A backlog is worked off over several runs
// instead of re-reading all of it from disk every night.
const RUN_CARDS = 30000;
const RECORD_CHUNK = 100;
const LDA_SELECT = 'activity_id,record_id,description,issue_code,government_entities,' +
  'lobby_records(client_name,registrant_name,source_date,source_url,country_codes,' +
  'filing_year:raw_payload->>filing_year,foreign_entities:raw_payload->foreign_entities)';

// Cursor for incremental runs: the saved progress point (source-record time
// of the last card batch written; see lobby_card_cursor), less an overlap for
// records committed late. Before the first save, fall back to the newest card.
export async function changedCursor(db, changed, now = Date.now(), source = 'lda') {
  if (changed === 'full') return null;
  if (changed !== 'auto') return new Date(changed).toISOString();
  const saved = await db('rpc/lobby_card_cursor_get', { p_source: source }).catch(error => {
    if (error.status === 404) return null; // function not deployed yet
    throw error;
  });
  if (typeof saved === 'string') return new Date(Math.min(Date.parse(saved), now) - SAVED_OVERLAP_MS).toISOString();
  const rows = await db('lobby_cards?' + new URLSearchParams({ select: 'updated_at', source: 'eq.lda', order: 'updated_at.desc', limit: '1' }));
  if (!rows.length) return null;
  return new Date(Math.min(Date.parse(rows[0].updated_at), now) - OVERLAP_MS).toISOString();
}

// PostgREST in.(...) list; ids are quoted because they contain ':'.
export function inList(ids) {
  return 'in.(' + ids.map(id => '"' + String(id).replace(/["\\]/g, '\\$&') + '"').join(',') + ')';
}

export async function loadCards(db, maxCards = 0, changedSince = null) {
  const cards = [], fara = [];
  const full = () => maxCards && cards.length >= maxCards;
  if (changedSince) {
    outer: for await (const records of changedRecords(db, changedSince)) {
      for (let i = 0; i < records.length; i += RECORD_CHUNK) {
        const chunk = records.slice(i, i + RECORD_CHUNK);
        const found = new Map();
        for await (const rows of pages(db, 'lobby_activities', 'activity_id', LDA_SELECT, { record_id: inList(chunk.map(r => r.record_id)) }))
          for (const row of rows) if (row.lobby_records) (found.get(row.record_id) || found.set(row.record_id, []).get(row.record_id)).push(row);
        // Keep record order (activities come back in activity_id order) so the
        // cards are written, and the cursor saved, in record time.
        for (const r of chunk) for (const row of found.get(r.record_id) || [])
          cards.push(Object.assign(ldaCard(row, row.lobby_records), { record_at: r.updated_at }));
        if (full()) break outer;
      }
    }
  } else {
    for await (const rows of pages(db, 'lobby_activities', 'activity_id', LDA_SELECT)) {
      for (const row of rows) if (row.lobby_records) cards.push(ldaCard(row, row.lobby_records));
      if (full()) break;
    }
  }
  const faraSelect = 'unit_id,record_id,grain,occurred_on,principal_country,principal_kind,recipient_branches,' +
    'review_status,detail,source,source_url,registrant_name,source_date';
  for await (const rows of pages(db, 'lobby_current_units', 'unit_id', faraSelect, { source: 'eq.fara' })) {
    for (const row of rows) fara.push(faraCard(row));
  }
  // The cap is on LDA; the few dozen FARA cards always come along.
  return (maxCards ? cards.slice(0, maxCards) : cards).concat(fara);
}

// Vector scope (storage): every card from the last two years, and older cards
// only when they carry a theme or a non-US link. The rest stay searchable by
// theme/country/target/name filters without a vector.
export function wantsVector(card, since) {
  if (!card.text_hash) return false;
  if (card.occurred_on && card.occurred_on >= since) return true;
  return card.themes.length > 0 || card.foreign_entities.length > 0 || card.countries.some(c => c !== 'US');
}

export function measure(cards, since) {
  const recent = cards.filter(c => wantsVector(c, since));
  const unique = list => new Set(list.map(c => c.text_hash).filter(Boolean)).size;
  const count = (list, fn) => list.reduce((acc, c) => { for (const k of [].concat(fn(c))) acc[k] = (acc[k] || 0) + 1; return acc; }, {});
  const vectors = unique(recent);
  const bytes = estimateBytes(vectors);
  return {
    card_version: CARD_VERSION, since,
    cards: cards.length, by_source: count(cards, c => c.source),
    by_year: count(cards, c => String(c.filing_year || 'unknown')),
    unique_texts_all: unique(cards), cards_recent: recent.length, unique_texts_recent: vectors,
    empty_text: cards.filter(c => !c.text_hash).length,
    themes: count(cards, c => c.themes), themes_recent: count(recent, c => c.themes),
    with_country: cards.filter(c => c.countries.length).length,
    estimated_storage_mb: { dims: DIMENSIONS, type: 'halfvec', heap: +(bytes.heap / 2 ** 20).toFixed(1), hnsw: +(bytes.hnsw / 2 ** 20).toFixed(1), bytes: bytes.heap + bytes.hnsw },
  };
}

export async function embed(texts, task, dims, key, fetcher = fetch) {
  const out = [];
  for (let i = 0; i < texts.length; i += EMBED_BATCH) {
    const batch = texts.slice(i, i + EMBED_BATCH);
    const body = JSON.stringify({ requests: batch.map(text => ({
      model: 'models/' + MODEL, content: { parts: [{ text }] }, taskType: task,
      ...(dims ? { outputDimensionality: dims } : {}) })) });
    for (let attempt = 0; ; attempt++) {
      const response = await fetcher(`https://generativelanguage.googleapis.com/v1beta/models/${MODEL}:batchEmbedContents`, {
        method: 'POST', headers: { 'x-goog-api-key': key, 'Content-Type': 'application/json' }, body,
        signal: AbortSignal.timeout(60000) });
      if (response.ok) {
        const result = await response.json();
        if (result.embeddings?.length !== batch.length) throw Error('Invalid embedding count');
        out.push(...result.embeddings.map(e => e.values));
        break;
      }
      await response.body?.cancel();
      if (![429, 500, 502, 503].includes(response.status) || attempt === 3) throw Error('Embedding provider HTTP ' + response.status);
      await new Promise(r => setTimeout(r, 2 ** attempt * 5000));
    }
  }
  return out;
}

// Spread the sample across themes so each query has candidates to find.
export function pickSample(cards, size) {
  const byHash = new Map();
  for (const c of cards) if (c.text_hash && !byHash.has(c.text_hash)) byHash.set(c.text_hash, c);
  const pool = [...byHash.values()].sort((a, b) => a.text_hash.localeCompare(b.text_hash));
  const chosen = new Map();
  const perTheme = Math.floor(size / 2 / Object.keys(THEMES).length);
  for (const theme of Object.keys(THEMES)) for (const c of pool.filter(c => c.themes.includes(theme)).slice(0, perTheme)) chosen.set(c.text_hash, c);
  for (const c of pool) { if (chosen.size >= size) break; chosen.set(c.text_hash, c); }
  return [...chosen.values()];
}

export function compareDims(sample, docVectors, queryVectors, dimsList = [1536, 768, 256], k = 10) {
  const rank = (q, vectors) => vectors.map((v, i) => [cosine(q, v), i]).sort((a, b) => b[0] - a[0]).slice(0, k).map(x => x[1]);
  const result = {};
  Object.keys(queryVectors).forEach(theme => {
    const base = rank(queryVectors[theme], docVectors);
    const row = { top_3072: base.slice(0, 5).map(i => describe(sample[i])) };
    for (const dims of dimsList) {
      const top = rank(truncate(queryVectors[theme], dims), docVectors.map(v => truncate(v, dims)));
      row['overlap_' + dims] = top.filter(i => base.includes(i)).length / k;
      row['keyword_agree_' + dims] = top.filter(i => sample[i].themes.includes(theme)).length / k;
    }
    result[theme] = row;
  });
  return result;
}

const describe = c => ({ source: c.source, actor: c.actor_name, countries: c.countries, via: c.intermediary,
  targets: c.targets.slice(0, 4), year: c.filing_year, themes: c.themes, abstract: c.abstract.slice(0, 220), link: c.source_url });

// HNSW inserts slow down as the graph grows and can hit the 8s statement
// timeout. A timed-out call is rolled back, so halve the batch and retry.
const sleep = ms => new Promise(r => setTimeout(r, ms));

// A statement timeout (HTTP 500) on a batch: halve it and retry; a batch
// already at the floor gets two more tries after a pause. The 8s limit is the
// gateway's for every server call, so the job adapts instead of raising it.
async function splitRetry(rpc, name, rows, floor, wait, tries = 2) {
  try {
    await rpc(name, { p_rows: rows });
    return rows.length;
  } catch (error) {
    if (error.status !== 500) throw error;
    if (rows.length <= floor) {
      if (!tries) throw error;
      await wait(5000);
      return splitRetry(rpc, name, rows, floor, wait, tries - 1);
    }
    await wait(2000);
    const half = Math.ceil(rows.length / 2);
    return (await splitRetry(rpc, name, rows.slice(0, half), floor, wait)) + (await splitRetry(rpc, name, rows.slice(half), floor, wait));
  }
}

export const upsertVectors = (rpc, rows, wait = sleep) => splitRetry(rpc, 'lobby_upsert_card_vectors', rows, 1, wait);
export const upsertCards = (rpc, rows, wait = sleep) => splitRetry(rpc, 'lobby_upsert_cards', rows, 25, wait);

async function saveCursor(rpc, batch, cursor, source) {
  const last = batch.findLast(c => c.record_at);
  if (!last || last.record_at === cursor) return cursor;
  await rpc('lobby_card_cursor_set', { p_source: source, p_at: last.record_at });
  return last.record_at;
}

// Two lanes, each with its own cursor. 'cards' stores the cards (themes,
// countries and agencies come from rules, no Gemini); 'vectors' embeds texts
// that have no vector yet. When Gemini is unavailable (e.g. HTTP 402, credits
// used up) only the vectors lane waits, and later resumes where it stopped.
// record_at is the source record's updated_at (changed mode only). After each
// batch the cursor moves to the record time of the batch's last card; a run
// that runs out of time stops between batches and the next run resumes there.
export async function write(db, cards, since, key, { deadline = Infinity, startedAt = null, wait = sleep, pauseMs = 0, lane = 'cards' } = {}) {
  const source = lane === 'vectors' ? 'lda-vectors' : 'lda';
  const rpc = (name, args) => db('rpc/' + name, args).catch(error => {
    if (error.status === 404) throw Error(`Supabase function ${name} is not deployed; see docs/ops/lobbying-vectors.md`);
    throw error;
  });
  let cardsWritten = 0, vectorsWritten = 0;
  let cursor = null;
  for (let i = 0; i < cards.length; i += 500) {
    const stop = reason => ({ cards_written: cardsWritten, vectors_written: vectorsWritten, complete: false, stopped: reason, cursor, cards_left: cards.length - i });
    if (Date.now() > deadline) return stop('time budget');
    const batch = cards.slice(i, i + 500);
    try {
      if (lane === 'vectors') vectorsWritten += await writeVectors(rpc, batch, since, key, wait);
      else {
        await upsertCards(rpc, batch.map(({ embed_text, record_at, ...card }) => card), wait);
        cardsWritten += batch.length;
        // Bill <-> filing amounts follow the same records (lobby_bill_money).
        const ids = [...new Set(batch.filter(c => c.source === 'lda' && c.record_id).map(c => c.record_id))];
        for (let k = 0; k < ids.length; k += 100) await rpc('lobby_refresh_bill_filings', { p_record_ids: ids.slice(k, k + 100) });
      }
      cursor = await saveCursor(rpc, batch, cursor, source);
      if (pauseMs && i + 500 < cards.length) await wait(pauseMs);
    } catch (error) {
      // Still timing out after the retries: keep what is saved, the cursor
      // points at the last whole batch and the next run starts there.
      if (error.status === 500) return stop('database timeouts');
      if (lane === 'vectors' && PROVIDER_ERROR.test(error.message)) return stop(error.message);
      throw error;
    }
  }
  // A whole read (full mode) covers every record changed before it started.
  if (startedAt) cursor = await rpc('lobby_card_cursor_set', { p_source: source, p_at: startedAt });
  return { cards_written: cardsWritten, vectors_written: vectorsWritten, complete: true, cursor };
}

const PROVIDER_ERROR = /^Embedding provider/;

async function writeVectors(rpc, batch, since, key, wait) {
  let vectorsWritten = 0;
  const wanted = [...new Map(batch.filter(c => wantsVector(c, since))
    .map(c => [c.text_hash, c.embed_text])).entries()];
  if (!wanted.length) return 0;
  const missing = new Set(await rpc('lobby_card_vectors_missing', { p_hashes: wanted.map(w => w[0]), p_model: MODEL, p_dims: DIMENSIONS }));
  const todo = wanted.filter(w => missing.has(w[0]));
  if (!todo.length) return 0;
  const vectors = (await embed(todo.map(w => w[1]), 'RETRIEVAL_DOCUMENT', DIMENSIONS, key)).map(v => truncate(v, DIMENSIONS));
  const rows = todo.map(([hash], j) => ({ text_hash: hash, model: MODEL, dims: DIMENSIONS, embedding: vectors[j] }));
  for (let k = 0; k < rows.length; k += VECTOR_BATCH) vectorsWritten += await upsertVectors(rpc, rows.slice(k, k + VECTOR_BATCH), wait);
  return vectorsWritten;
}

function markdown(report) {
  const m = report.measure;
  const lines = [`## Lobbying activity cards (${report.mode}${report.changed_since ? ', LDA changed since ' + report.changed_since : ''})`, '',
    `- cards: ${m.cards} (${Object.entries(m.by_source).map(([k, v]) => `${k} ${v}`).join(', ')})`,
    `- unique embed texts: all ${m.unique_texts_all}, since ${m.since}: ${m.unique_texts_recent} of ${m.cards_recent} cards`,
    `- estimated ${m.estimated_storage_mb.dims}-dim halfvec: heap ${m.estimated_storage_mb.heap} MB + HNSW ${m.estimated_storage_mb.hnsw} MB`,
    `- themes (all years): ${JSON.stringify(m.themes)}`, `- cards with a country: ${m.with_country}`];
  if (report.dimensions) {
    lines.push('', '| theme | overlap@10 vs 3072: 1536 / 768 / 256 | keyword agreement: 1536 / 768 / 256 |', '|---|---|---|');
    for (const [theme, r] of Object.entries(report.dimensions))
      lines.push(`| ${theme} | ${r.overlap_1536} / ${r.overlap_768} / ${r.overlap_256} | ${r.keyword_agree_1536} / ${r.keyword_agree_768} / ${r.keyword_agree_256} |`);
  }
  if (report.write) lines.push('', `- written: ${JSON.stringify(report.write)}`);
  if (report.vectors) lines.push(`- vectors: ${JSON.stringify(report.vectors)}`);
  return lines.join('\n') + '\n';
}

export async function vectorsLane(db, args, key, deadline, options, probe = embed) {
  if (!key) return { skipped: 'no Gemini key' };
  // One tiny call first: do not read the backlog if Gemini will refuse it.
  try { await probe(['lobbying'], 'RETRIEVAL_DOCUMENT', DIMENSIONS, key); }
  catch (error) {
    if (PROVIDER_ERROR.test(error.message)) return { skipped: error.message };
    throw error;
  }
  const since = await changedCursor(db, args.changed, Date.now(), 'lda-vectors');
  const cards = await loadCards(db, args.maxCards || (since ? RUN_CARDS : 0), since);
  return write(db, cards, args.since, key, { ...options(since), deadline, lane: 'vectors' });
}

export async function main(argv = process.argv.slice(2)) {
  if (process.env.GITHUB_ACTIONS === 'true' && process.env.GITHUB_REF !== 'refs/heads/main') throw Error('Production data access is main-only');
  const args = parseArgs(argv);
  const key = process.env.GEMINI_API_KEY;
  if (args.mode === 'sample' && !key) throw Error('Missing Gemini credentials');
  const db = database();
  const startedAt = new Date().toISOString();
  const startMs = Date.now();
  const deadline = startMs + args.budgetMinutes * 60000;
  const changedSince = await changedCursor(db, args.changed);
  const maxCards = args.maxCards || (args.mode === 'write' && changedSince ? RUN_CARDS : 0);
  const cards = await loadCards(db, maxCards, changedSince);
  const report = { generated_at: new Date().toISOString(), mode: args.mode, changed_since: changedSince, measure: measure(cards, args.since) };
  if (args.mode === 'sample') {
    const sample = pickSample(cards.filter(c => c.occurred_on >= args.since), args.sample);
    const docs = (await embed(sample.map(c => c.embed_text), 'RETRIEVAL_DOCUMENT', null, key)).map(v => truncate(v, v.length));
    const themes = Object.keys(QUERIES);
    const queries = await embed(themes.map(t => QUERIES[t]), 'RETRIEVAL_QUERY', null, key);
    report.sample_size = sample.length;
    report.dimensions = compareDims(sample, docs, Object.fromEntries(themes.map((t, i) => [t, truncate(queries[i], queries[i].length)])));
  }
  if (args.mode === 'write') {
    const options = since => ({ pauseMs: args.pauseSeconds * 1000, startedAt: since === null && !args.maxCards ? startedAt : null });
    // First run of the vectors lane: it starts where the cards lane is now.
    if (args.changed === 'auto' && !await db('rpc/lobby_card_cursor_get', { p_source: 'lda-vectors' })) {
      const at = await db('rpc/lobby_card_cursor_get', { p_source: 'lda' });
      if (at) await db('rpc/lobby_card_cursor_set', { p_source: 'lda-vectors', p_at: at });
    }
    report.write = await write(db, cards, args.since, key, { ...options(changedSince), deadline: startMs + args.budgetMinutes * 36000 });
    report.vectors = report.write.stopped === 'database timeouts' ? { skipped: 'database timeouts' }
      : await vectorsLane(db, args, key, deadline, options);
    // Cards are safe, so the run succeeds; the waiting vectors stay visible.
    const waiting = report.vectors.skipped || report.vectors.stopped;
    if (waiting) console.log(`::warning title=Lobbying vectors waiting::${waiting}`);
  }
  // A run that saved nothing is a failure; one cut short is progress.
  if (report.write && !report.write.complete && !report.write.cards_written) process.exitCode = 1;
  mkdirSync(args.out, { recursive: true });
  writeFileSync(join(args.out, 'report.json'), JSON.stringify(report, null, 2));
  writeFileSync(join(args.out, 'report.md'), markdown(report));
  if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, markdown(report));
  console.log(markdown(report));
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  main().catch(error => { console.error(error.message); process.exitCode = 1; });
}
