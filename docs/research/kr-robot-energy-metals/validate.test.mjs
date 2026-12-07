import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const sectors = [
  read('robotics_automation_chain_v1.json'),
  read('oil_gas_chemicals_chain_v1.json'),
  read('steel_nonferrous_chain_v1.json'),
];
const [robots, energy, metals] = sectors;
const validation = read('direction_validation_v1.json');
const bands = [[1, 5], [6, 10], [11, 20], [21, 40], [41, 60], [61, 120], [121, 180]];
const keys = bands.map((band) => band.join('-'));

test('sector catalogues contain listed KOSPI and KOSDAQ names with dated price coverage', () => {
  for (const sector of sectors) {
    assert.equal(sector.schema, 'portfolio_theme_candidates_v1');
    assert.equal(sector.as_of, validation.as_of);
    assert.deepEqual(sector.lag_bands, bands);
    assert.deepEqual(new Set(Object.values(sector.companies).map((row) => row.market)), new Set(['KOSPI', 'KOSDAQ']));
    for (const [code, row] of Object.entries(sector.companies)) {
      assert.match(code, /\d{6}$/);
      assert.equal(row.quote_symbol, code + (row.market === 'KOSPI' ? '.KS' : '.KQ'));
      assert.ok(row.first_observed_date <= row.last_observed_date);
      assert.ok(row.last_observed_date <= sector.as_of);
      assert.ok(row.program_ids.every((id) => sector.programs[id]));
      assert.match(row.source_url, /^https:\/\//);
    }
  }
});

test('portfolio routes use disclosed relationships and preserve counterparty roles', () => {
  const cards = sectors.flatMap((sector) => sector.cards);
  assert.equal(new Set(cards.map((card) => card.id)).size, cards.length);
  for (const sector of sectors) {
    const entities = { ...sector.companies, ...sector.external_entities };
    for (const card of sector.cards) {
      assert.ok(card.anchor_codes.every((code) => sector.companies[code]));
      assert.ok(sector.companies[card.candidate_code]);
      assert.ok(sector.programs[card.program_id]);
      assert.match(card.business_relation.evidence_url, /^https:\/\//);
      assert.equal(card.candidate_tier, card.source_tier + 1);
      const { actual_buyer_id: buyer, actual_supplier_id: supplier } = card;
      if (card.business_relation.type === 'project_owner_to_participant') {
        assert.ok(entities[card.project_owner_id] && entities[card.participant_id]);
        assert.equal(buyer, undefined);
      } else {
        assert.ok(entities[buyer] && entities[supplier]);
        assert.equal(card.candidate_code, card.business_relation.type === 'supplier_to_distributor' ? buyer : supplier);
      }
    }
  }
  const gas = energy.cards.find((card) => card.id === 'kogas_gse');
  assert.equal(gas.anchor_codes[0], '036460');
  assert.equal(gas.actual_buyer_id, '053050');
  assert.equal(gas.actual_supplier_id, '036460');
  const packing = metals.cards.find((card) => card.id === 'posco_mtech');
  assert.equal(packing.anchor_codes[0], '005490');
  assert.equal(packing.actual_buyer_id, 'posco');
  assert.ok(robots.other_relationships.some((relation) => relation.from_id === 'anonymous_robot_oem'));
  assert.ok(robots.cards.every((card) => !['277810', '090360', '389500'].includes(card.candidate_code)));
  for (const card of energy.cards.filter((card) => card.candidate_code === '014620')) {
    assert.equal(card.program_id, 'industrial_fittings');
  }
});

test('descriptive results retain disjoint and cumulative lags and both directions', () => {
  for (const sector of sectors) {
    const stats = [
      ...sector.cards.map((card) => ({ disjoint: card.price_history, cumulative: card.cumulative_price_history })),
      ...Object.values(sector.theme_price_comparisons),
    ];
    for (const stat of stats) {
      assert.deepEqual(Object.keys(stat.disjoint), keys);
      assert.deepEqual(Object.keys(stat.cumulative).map(Number).sort((a, b) => a - b), bands.slice(1).map((band) => band[1]));
      for (const band of Object.values(stat.disjoint)) {
        for (const period of Object.values(band.periods)) {
          assert.ok(period.n >= 60);
          assert.ok(Math.abs(period.partial_r) <= 1);
          for (const row of [period, period.on_weak_source, period.on_strong_source]) {
            assert.ok(row.up >= 0 && row.down >= 0 && row.up + row.down <= 1 + 1e-12);
          }
        }
      }
    }
  }
});

test('iron and aluminum reference quotes never produce directional forecasts', () => {
  const excluded = Object.entries(metals.theme_price_comparisons)
    .filter(([, track]) => track.driver_scope === 'reference_quotes_only');
  assert.deepEqual(excluded.map(([id]) => id), ['iron_steel', 'iron_processors', 'alu_deoxidizers']);
  for (const [id, track] of excluded) {
    assert.equal(track.forecast_status, 'excluded_insufficient_reported_volume');
    assert.equal(track.current_source_state, undefined);
    assert.ok(validation.records.every((row) => row.id !== id));
  }
  assert.equal(validation.commodity_inputs.iron_ore.positive_volume_recent_sample, 0);
  assert.ok(validation.commodity_inputs.aluminum.positive_volume_recent_sample < 150);
});

test('direction checks retain baseline, up/down recall and unavailable periods', () => {
  const records = new Map(validation.records.map((row) => [row.id, row]));
  assert.equal(records.size, validation.records.length);
  for (const sector of sectors) {
    for (const { id } of sector.cards) assert.ok(records.has(id));
    for (const [id, track] of Object.entries(sector.theme_price_comparisons)) {
      if (track.driver_scope !== 'reference_quotes_only') assert.ok(records.has(id));
    }
  }
  assert.equal(records.get('copper_wires').selected_lag, null);
  assert.equal(records.get('brent_refiners').fixed_next_5d_with_daily_commodity_move.n > 200, true);
  for (const { details, status, selected_lag: lag } of records.values()) {
    assert.deepEqual(details.map((row) => row.lag), bands);
    const selected = details.find((row) => row.lag.join('-') === lag?.join('-'));
    assert.equal(Boolean(selected), Boolean(lag));
    if (status === 'positive_in_held_out_period') {
      assert.ok(selected.selection.brier_gain > 0 && selected.later.brier_gain_block_ci95[0] > 0);
      assert.ok(selected.later.forecasts.augmented.balanced_hit > Math.max(.5, selected.later.forecasts.base.balanced_hit));
    }
    for (const result of details.flatMap((row) => [row.selection, row.later]).filter(Boolean)) {
      const { base, augmented } = result.forecasts;
      assert.ok(Math.abs(result.brier_gain - (base.brier - augmented.brier)) < 1e-12);
      for (const { recall_up: up, recall_down: down, balanced_hit: hit } of [base, augmented]) {
        assert.ok(up >= 0 && up <= 1 && down >= 0 && down <= 1 && hit === (up + down) / 2);
      }
    }
  }
});
