import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const catalogue = read('sector_spillover_candidates_v1.json');
const validation = read('direction_validation_v1.json');
const cards = [...catalogue.cards, ...catalogue.price_comparisons];
const records = new Map(validation.records.map((row) => [row.id, row]));

test('four industry catalogues connect known listed companies with distinct evidence levels', () => {
  assert.equal(catalogue.schema, 'portfolio_theme_candidates_v1');
  assert.equal(catalogue.as_of, validation.as_of);
  assert.equal(Object.keys(catalogue.themes).length, 4);
  assert.equal(Object.keys(catalogue.companies).length, 37);
  assert.equal(catalogue.cards.length, 16);
  assert.equal(catalogue.price_comparisons.length, 8);
  assert.equal(records.size, cards.length);
  for (const card of cards) {
    assert.ok(records.has(card.id));
    const [lead] = card.anchor_codes;
    const target = card.candidate_code;
    assert.ok(catalogue.companies[lead] && catalogue.companies[target]);
    assert.equal(catalogue.companies[target].market, 'KOSDAQ');
    assert.ok(card.industry_peer_codes.length >= 3);
    for (const peer of card.industry_peer_codes) {
      assert.equal(catalogue.companies[peer].sector, card.theme_id);
      assert.ok(![lead, target, ...(card.intermediate_codes ?? [])].includes(peer));
    }
  }
  for (const card of catalogue.cards) {
    assert.match(card.business_relation.evidence_url, /^https:\/\//);
    assert.equal(card.candidate_tier, card.source_tier + 1);
  }
  for (const item of catalogue.price_comparisons) {
    assert.equal(item.source_tier, undefined);
    assert.equal(item.candidate_tier, undefined);
  }
});

test('valid linked company paths do not join partnerships or unrelated programmes', () => {
  function path(lead, final) {
    return catalogue.cards
      .filter((card) => card.anchor_codes.includes(lead))
      .flatMap((a) => catalogue.cards.filter((b) =>
        b.anchor_codes.includes(a.candidate_code)
        && b.candidate_code === final
        && a.program_id === b.program_id
        && a.candidate_tier === b.source_tier));
  }
  assert.equal(path('035720', '376300')[0].id, 'sm_dearu');
  assert.equal(path('001040', '253450')[0].id, 'enm_dragon');
  assert.deepEqual(path('035420', '253450'), []);
  const pulmuone = catalogue.cards.find(({ id }) => id === 'pulmuone_wooyang');
  assert.equal(pulmuone.business_relation.type, 'listed_parent_proxy');
  assert.deepEqual(pulmuone.related_entity_ids, ['pulmuone_foods']);
});

test('security histories respect current exchange and operating entity dates', () => {
  for (const [code, date] of [
    ['068270','2018-02-09'], ['035760','2018-07-02'], ['260970','2021-09-29'], ['358570','2023-03-30'],
  ]) {
    const firm = catalogue.companies[code];
    assert.ok(firm.first_eligible_close >= date);
    assert.match(firm.market_history_source, /^https:\/\//);
    assert.ok(firm.last_eligible_close <= catalogue.as_of);
  }
});

test('fixed horizons match dates across benchmark variants and preserve both recall measures', () => {
  for (const row of records.values()) {
    assert.deepEqual(row.details.map(({ lag }) => lag), catalogue.lag_bands);
    assert.deepEqual(Object.keys(row.fixed_short_horizons), ['1', '5']);
    for (const short of Object.values(row.fixed_short_horizons)) {
      const series = [short.forward_market_only, short.forward_sector_neutral, short.reverse_sector_neutral];
      for (const model of series.filter(Boolean)) {
        const { base, augmented } = model.forecasts;
        assert.equal(model.n, short.matched_holdout_n);
        assert.ok(Math.abs(model.brier_gain - (base.brier - augmented.brier)) < 1e-12);
        for (const run of [base, augmented]) {
          assert.equal(run.balanced_hit, (run.recall_up + run.recall_down) / 2);
          assert.ok(run.recall_up >= 0 && run.recall_up <= 1 && run.recall_down >= 0 && run.recall_down <= 1);
        }
      }
    }
  }
});

test('public milestones do not mix windows across the published date', () => {
  const rows = validation.records.filter((row) => row.relationship_milestone);
  assert.equal(rows.length, 5);
  for (const { relationship_milestone: date } of rows) {
    if (date.periods.before) assert.ok(date.periods.before.to < date.public_milestone);
    if (date.periods.after) assert.ok(date.periods.after.from > date.public_milestone);
  }
});

test('research qualification requires multiple checks beyond the original overlapping holdout', () => {
  assert.equal(validation.confirmation_family_n, records.size);
  for (const row of records.values()) {
    if (!row.selected_lag) {
      assert.equal(row.confirmation, null);
      assert.equal(row.selected_lag_overlap, null);
    }
    if (row.research_disposition === 'confirmation_candidate') {
      assert.ok(row.confirmation.brier_gain_vs_naive > 0);
      assert.ok(row.confirmation.adjusted_block_ci95[0] > 0);
      assert.ok(row.confirmation.holdout_halves.every((part) => part.brier_gain > 0));
      assert.ok(row.selected_lag_overlap.qualified_phases > 0);
      assert.equal(row.selected_lag_overlap.qualified_phases, row.selected_lag_overlap.positive_brier_gain_phases);
    }
  }
});

test('predecessor sensitivity is quarantined and agrees with canonical output', () => {
  const scan = read('listing_history_sensitivity_v1.json');
  assert.equal(scan.id, 'naver_enm');
  const canonical = records.get(scan.id);
  assert.deepEqual(scan.production_research.selected_lag, canonical.selected_lag);
  assert.equal(scan.production_research.status, canonical.status);
  assert.equal(scan.production_research.status, 'history_only');
  assert.equal(scan.counterfactual_with_predecessor_quotes.status, 'positive_in_held_out_period');
});
