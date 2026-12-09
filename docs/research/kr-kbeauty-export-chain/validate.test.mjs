import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (filename) => JSON.parse(readFileSync(new URL(filename, import.meta.url)));
const catalog = read('sector_spillover_candidates_v1.json');
const audit = read('direction_validation_v1.json');
const layout = read('supply_chain_paths_v1.json');
const exportsData = read('export_input_coverage_v1.json');

test('K-beauty catalogue represents substantiated links separately from price comparisons', () => {
  assert.equal(catalog.as_of, audit.as_of);
  assert.equal(Object.values(catalog.companies).filter((v) => v.market === 'KOSPI').length, 7);
  assert.equal(Object.values(catalog.companies).filter((v) => v.market === 'KOSDAQ').length, 13);
  assert.equal(catalog.cards.length, 12);
  assert.equal(catalog.price_comparisons.length, 6);
  assert.equal(new Set(audit.records.map((x) => x.id)).size, 18);
  const ids = new Set(layout.paths.map((x) => x.id));
  for (const x of catalog.cards) assert.ok(ids.has(x.id) && x.business_relation.evidence_urls.length);
  for (const x of catalog.price_comparisons) assert.ok(!ids.has(x.id));
});

test('distribution and acquisition are separate steps and the private firm has no ticker', () => {
  const route = layout.paths.find(({ id }) => id === 'amore_silicon');
  assert.deepEqual(route.node_ids, ['090430','cosrx','257720']);
  assert.deepEqual(route.steps.map((s) => s.kind_ko), ['지분','업계 자료 유통']);
  assert.equal(layout.nodes.cosrx.ticker, null);
  assert.ok(route.steps.every((step) => step.source_url.startsWith('https://')));
  assert.equal(route.research_status, 'monitor_only');
  assert.equal(layout.direction_units, 'historical_fraction');
  assert.ok(layout.context_edges.every((step) => step.price_forecast === null));
});

test('direction records retain both outcome classes and fail the monitoring candidate against the simple baseline', () => {
  const row = audit.records.find(({ id }) => id === 'amore_silicon');
  assert.equal(row.status, 'positive_in_held_out_period');
  assert.ok(row.confirmation.brier_gain_vs_naive < 0);
  assert.ok(row.confirmation.adjusted_block_ci95[0] <= 0);
  assert.equal(row.selected_lag_overlap.max_disjoint_outcome_windows, 10);
  for (const rec of audit.records) {
    const fixed = rec.fixed_short_horizons['5'].forward_sector_neutral;
    if (!fixed) continue;
    const score = fixed.forecasts.augmented;
    assert.equal(score.balanced_hit, (score.recall_up + score.recall_down) / 2);
  }
  assert.equal(audit.records.find(({ id }) => id === 'dalba_silicon').fixed_short_horizons['5'].forward_sector_neutral, null);
});

test('incomplete monthly exports remain missing and official totals are never model inputs', () => {
  assert.equal(exportsData.periods.length, 94);
  assert.equal(exportsData.complete_periods, 15);
  assert.equal(exportsData.rate_limited_periods, 77);
  assert.equal(exportsData.official_context.used_as_forecast_input, false);
  assert.equal(exportsData.monthly_model_status, 'not_estimated_insufficient_contiguous_coverage');
  assert.deepEqual(exportsData.empty_response_periods, ['202603','202609']);
  assert.equal(exportsData.periods.filter((v) => v.exports_usd.world === null).length, 79);
  assert.ok(exportsData.periods.every((v) => v.exports_usd.world === null || v.exports_usd.world > 0));
});
