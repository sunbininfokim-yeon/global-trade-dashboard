// One "activity card" per LDA issue block or FARA activity, so both sources can
// be searched together: who (actor, country) -> via (registrant) -> where
// (targets) -> what (text, themes) -> when, with the official link.
//
// Only the "what" text is embedded. Who/where stay as filter columns: adding
// them to the vector input made almost every LDA card unique (measured
// 2026-12-10: 40,191 blocks -> 30,390 unique descriptions, but 39,647 unique
// when client/agency were included), so identical quarterly text shares one
// vector.
import { createHash } from 'node:crypto';
import { parentOf } from './parents.mjs';

// v2 (2026-12-11): foreign parent of US-subsidiary clients (parents.mjs).
export const CARD_VERSION = 'lobby-card-v2';
export const MODEL = 'gemini-embedding-001';
export const DIMENSIONS = 768;
export const ABSTRACT_CHARS = 600;
const EMBED_CHARS = 2000;

// Search themes the dashboard asks about. A theme is a filter hint, never a
// finding that the filing concerns the theme; `theme_signals` says why.
export const THEMES = {
  semiconductors: /\bsemi-?conductors?\b|\bCHIPS(?: and Science)? Act\b|\bmicro-?chips?\b|\bchip (?:manufactur\w*|fabrication|export\w*|subsid\w*)\b|\bfoundr(?:y|ies)\b|\bwafers?\b|\blithograph\w*\b/i,
  critical_minerals: /\bcritical (?:minerals?|materials)\b|\brare[- ]earths?\b|\blithium\b|\bcobalt\b|\bnickel\b|\bgraphite\b|\bgallium\b|\bgermanium\b|\bantimony\b|\btungsten\b|\bmining\b|\bseabed minerals?\b/i,
  energy: /\benergy\b|\bcrude oil\b|\boil and gas\b|\bnatural gas\b|\bLNG\b|\bnuclear (?:power|energy|reactors?|fuel)\b|\belectricity\b|\bpower grid\b|\btransmission lines?\b|\brenewables?\b|\bsolar\b|\bwind (?:energy|power|projects?)\b|\bhydrogen\b|\bpipelines?\b/i,
  data_centers: /\bdata ?cent(?:er|re)s?\b|\bhyperscal\w*\b|\bcolocation\b|\bAI (?:infrastructure|compute)\b|\bcloud (?:computing|infrastructure)\b/i,
  automotive: /\bautomo(?:tive|biles?)\b|\bautomakers?\b|\bauto parts\b|\b(?:electric|clean|motor|passenger|autonomous) vehicles?\b|\bEV (?:tax credits?|batteries|charging)\b|\b30D\b/i,
};
// LDA general issue codes that by themselves place a block in a theme.
const ISSUE_THEMES = { ENG: 'energy', FUE: 'energy', UTI: 'energy', AUT: 'automotive' };

export const hashText = text => createHash('sha256').update(text).digest('hex');
const clean = value => String(value ?? '').replace(/\s+/g, ' ').trim();
const iso2 = value => (/^[A-Z]{2}$/.test(value || '') ? value : null);

export function themes(text, issueCode = null) {
  const signals = {};
  for (const [theme, pattern] of Object.entries(THEMES)) if (pattern.test(text)) signals[theme] = 'keyword';
  const byCode = ISSUE_THEMES[issueCode];
  if (byCode) signals[byCode] = signals[byCode] ? 'keyword+issue_code' : 'issue_code';
  return signals;
}

function finish(card, whatText) {
  const text = clean(whatText).slice(0, EMBED_CHARS);
  const signals = themes(text, card.issue_code);
  return {
    ...card, version: CARD_VERSION,
    abstract: clean(whatText).slice(0, ABSTRACT_CHARS),
    embed_text: text || null,
    text_hash: text ? hashText(text) : null,
    themes: Object.keys(signals), theme_signals: signals,
  };
}

// lobby_activities row with its parent lobby_records columns.
export function ldaCard(activity, record) {
  const foreign = (Array.isArray(record.foreign_entities) ? record.foreign_entities : [])
    .map(e => ({ name: clean(e?.name), country: iso2(e?.country) || iso2(e?.ppb_country) }))
    .filter(e => e.name);
  const targets = (Array.isArray(activity.government_entities) ? activity.government_entities : [])
    .map(e => clean(e?.name)).filter(Boolean);
  const year = Number(record.filing_year);
  const filed = (record.country_codes || [])[0] || null;
  const parent = parentOf(record.client_name);
  if (parent && parent.country !== filed && !foreign.some(e => e.country === parent.country))
    foreign.push({ name: parent.name, country: parent.country, via: 'parent' });
  return finish({
    card_id: activity.activity_id, source: 'lda', record_id: activity.record_id,
    source_url: record.source_url, occurred_on: record.source_date || null,
    filing_year: Number.isInteger(year) ? year : null,
    actor_name: clean(record.client_name) || null, actor_kind: 'client',
    actor_country: parent?.country || filed,
    foreign_entities: foreign,
    countries: [...new Set([filed, ...foreign.map(e => e.country)].filter(Boolean))],
    intermediary: clean(record.registrant_name) || null,
    targets, target_branches: [], issue_code: activity.issue_code || null,
    summary_ko: null, review_status: 'source_structured',
  }, activity.description);
}

// lobby_current_units row (FARA, Gemini-extracted and quote-validated).
export function faraCard(unit) {
  const d = unit.detail || {};
  const principal = d.principal || {};
  const country = iso2(unit.principal_country) || iso2(principal.country);
  const what = [d.issue, d.quote].map(clean).filter(Boolean).join('. ');
  return finish({
    card_id: unit.unit_id, source: 'fara', record_id: unit.record_id,
    source_url: unit.source_url, occurred_on: unit.occurred_on || unit.source_date || null,
    filing_year: Number((unit.occurred_on || unit.source_date || '').slice(0, 4)) || null,
    actor_name: clean(principal.name) || null, actor_kind: unit.principal_kind || principal.kind || 'unknown',
    actor_country: country, foreign_entities: [], countries: country ? [country] : [],
    intermediary: clean(unit.registrant_name) || null,
    targets: (d.recipients || []).map(r => clean(r?.organization || r?.department || r?.name)).filter(Boolean),
    target_branches: unit.recipient_branches || [], issue_code: null,
    summary_ko: clean(d.summary_ko) || null, review_status: unit.review_status,
  }, what);
}

// Gemini returns MRL embeddings: a prefix of a longer vector is itself a
// usable embedding once renormalized. Used to compare dimensions from one call.
export function truncate(values, dims) {
  if (!Array.isArray(values) || values.length < dims || !values.every(Number.isFinite)) throw Error('Invalid embedding');
  const head = values.slice(0, dims);
  const norm = Math.hypot(...head);
  if (!norm) throw Error('Zero embedding');
  return head.map(x => x / norm);
}

export const cosine = (a, b) => a.reduce((sum, x, i) => sum + x * b[i], 0);

// Estimated Postgres bytes for halfvec storage plus an HNSW graph (m=16).
export function estimateBytes(vectors, dims = DIMENSIONS) {
  const vector = 2 * dims + 8;
  return { heap: vectors * (vector + 120), hnsw: vectors * (vector + 16 * 2 * 8 + 40) };
}
