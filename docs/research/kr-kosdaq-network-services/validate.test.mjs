import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (file) => JSON.parse(readFileSync(new URL(file, import.meta.url), 'utf8'));
const catalogue = read('sector_spillover_candidates_v1.json');
const validation = read('direction_validation_v1.json');
const layout = read('supply_chain_paths_v1.json');
const catalogueRecords = [...catalogue.cards, ...catalogue.price_comparisons];
const paths = new Map(layout.paths.map((p) => [p.id, p]));
const audits = new Map(validation.records.map((r) => [r.id, r]));

test('four sectors preserve listed venues, public evidence and date coverage', () => {
  assert.equal(catalogue.schema, 'portfolio_theme_candidates_v1');
  assert.equal(Object.keys(catalogue.themes).length, 4);
  assert.equal(catalogue.as_of, validation.as_of);
  assert.equal(catalogue.as_of, layout.as_of);
  assert.equal(catalogue.cards.length, 18);
  assert.equal(catalogue.price_comparisons.length, 6);
  assert.equal(audits.size, catalogueRecords.length);
  for (const card of catalogueRecords) {
    const [a] = card.anchor_codes;
    const b = card.candidate_code;
    assert.ok(catalogue.companies[a]);
    assert.equal(catalogue.companies[b].market, 'KOSDAQ');
    assert.ok(audits.has(card.id));
    assert.match(card.business_relation.evidence_url, /^https:\/\//);
    assert.ok(card.industry_peer_codes.length >= 3);
    for (const peer of card.industry_peer_codes) {
      assert.ok(![a,b,...(card.intermediate_codes ?? [])].includes(peer));
    }
  }
  assert.equal(catalogue.companies['036030'].market, 'KOSDAQ');
  assert.ok(catalogue.companies['036030'].first_eligible_close >= '2021-07-01');
  assert.ok(catalogue.companies['188040'].first_eligible_close >= '2025-05-16');
  assert.ok(catalogue.companies['007070'].first_eligible_close >= '2024-12-23');
});

test('supply-chain display keeps named legal entities and distinguishes links from price endpoints', () => {
  assert.equal(layout.schema, 'portfolio_supply_chain_paths_v1');
  assert.equal(layout.direction_units, 'historical_fraction');
  assert.equal(paths.size, 19);
  const expectations = [
    ['hdec_eagon', ['000720','eagon_windows','039020'], ['발주·시공','상장 모회사']],
    ['nhn_kcp', ['181710','nhn_payco','060250'], ['지분','지분']],
    ['kb_coocon', ['105560','kb_bank','294570'], ['상장 모회사','공개 고객']],
    ['kakao_coocon', ['035720','377300','294570'], ['지분','공개 고객']],
    ['emart_bioport', ['139480','emart24','188040'], ['지분','공개 고객']],
  ];
  for (const [id, nodes, types] of expectations) {
    const path = paths.get(id);
    assert.deepEqual(path.node_ids, nodes);
    assert.deepEqual(path.steps.map((s) => s.kind_ko), types);
  }
  assert.equal(layout.nodes.eagon_windows.ticker, null);
  assert.equal(layout.nodes.kb_bank.ticker, null);
  for (const path of paths.values()) {
    const { node_ids: nodes, steps } = path;
    assert.equal(path.price_driver_code, nodes[0]);
    assert.equal(path.price_target_code, nodes.at(-1));
    assert.equal(layout.nodes[nodes[0]].market, 'KOSPI');
    assert.equal(layout.nodes[nodes.at(-1)].market, 'KOSDAQ');
    assert.deepEqual(steps.map((s) => s.from), nodes.slice(0,-1));
    assert.deepEqual(steps.map((s) => s.to), nodes.slice(1));
    assert.ok(steps.every((s) => s.source_url.startsWith('https://')));
    assert.equal(path.research_status, audits.get(path.id).research_disposition);
  }
  for (const id of ['emart_wooyang','gs_duck','skt_solid','kakaopay_nicevan','kcc_win']) assert.ok(!paths.has(id));
});

test('display uses the measured recent historical counts and preserves missing observations', () => {
  for (const entry of catalogueRecords) {
    const path = paths.get(entry.id);
    if (!path) continue;
    const measured = entry.price_history['1-5'].periods.last_1y;
    const obs = path.past_observation;
    assert.equal(Boolean(obs), Boolean(measured));
    if (!obs) continue;
    for (const key of ['n','up','down','partial_r','on_weak_source','on_strong_source']) {
      assert.deepEqual(obs[key], measured[key]);
    }
    for (const point of [obs, obs.on_weak_source, obs.on_strong_source]) {
      assert.ok(point.up >= 0 && point.down >= 0 && point.up + point.down <= 1 + 1e-12);
    }
  }
});

test('both forecast directions are evaluated on identical eligible dates with missing samples retained', () => {
  assert.equal(validation.confirmation_family_n, audits.size);
  for (const audit of audits.values()) {
    assert.deepEqual(audit.details.map((x) => x.lag), catalogue.lag_bands);
    assert.deepEqual(Object.keys(audit.fixed_short_horizons), ['1','5']);
    for (const outcome of Object.values(audit.fixed_short_horizons)) {
      const series = [outcome.forward_market_only,outcome.forward_sector_neutral,outcome.reverse_sector_neutral];
      for (const valid of series.filter(Boolean)) {
        assert.equal(valid.n, outcome.matched_holdout_n);
        const { base, augmented } = valid.forecasts;
        assert.equal(augmented.balanced_hit, (augmented.recall_up + augmented.recall_down) / 2);
        assert.ok(Math.abs(base.brier - augmented.brier - valid.brier_gain) < 1e-12);
      }
    }
    if (audit.research_disposition === 'confirmation_candidate') {
      assert.ok(audit.confirmation.adjusted_block_ci95[0] > 0);
      assert.ok(audit.confirmation.brier_gain_vs_naive > 0);
      assert.ok(audit.confirmation.holdout_halves.every((half) => half.brier_gain > 0));
    }
  }
});

test('short listing remains visible without publishing a directional score', () => {
  for (const id of ['gs_bioport','bgf_bioport','emart_bioport']) {
    assert.ok(paths.has(id));
    const result = audits.get(id);
    assert.equal(result.selected_lag, null);
    assert.ok(result.fixed_short_horizons['5'].matched_holdout_n < 60);
    assert.equal(result.fixed_short_horizons['5'].forward_sector_neutral, null);
  }
});
