import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const minerals = read('critical_materials_chain_v1.json');
const utilities = read('fab_utilities_chain_v1.json');
const cooling = read('thermal_management_chain_v1.json');
const catalogues = {critical_materials: minerals, fab_utilities: utilities, thermal_management: cooling};
const ledger = read(minerals.event_overlay);

test('three catalogues cover KOSPI and KOSDAQ with resolved companies and evidence', () => {
    const companies = Object.assign({}, ...Object.values(catalogues).map(({companies}) => companies));
    assert.equal(Object.keys(companies).length, 36);
    assert.equal(Object.values(companies).filter(({market}) => market === 'KOSDAQ').length, 18);
    for (const [id, data] of Object.entries(catalogues)) {
        assert.equal(data.schema, 'portfolio_theme_candidates_v1');
        assert.equal(data.as_of, '2026-12-04');
        assert.deepEqual(data.lag_bands.at(-1), [121, 180]);
        assert.equal(data.event_overlay, minerals.event_overlay);
        assert.ok(Object.values(data.companies).some(({market}) => market === 'KOSDAQ'));
        assert.equal(new Set(data.cards.map(({id}) => id)).size, data.cards.length);
        for (const card of data.cards) {
            assert.equal(card.theme_id, id);
            assert.ok(data.programs[card.program_id]);
            assert.ok(data.companies[card.candidate_code]);
            assert.ok(card.anchor_codes.every((code) => data.companies[code]));
            assert.ok(data.companies[card.actual_buyer_id] || data.external_entities[card.actual_buyer_id]);
            assert.equal(new URL(card.business_relation.evidence_url).protocol, 'https:');
        }
        for (const edge of data.other_relationships) {
            assert.ok(data.programs[edge.program_id]);
            assert.equal(new URL(edge.source_url).protocol, 'https:');
            for (const id of [edge.from_id, edge.to_id]) assert.ok(data.companies[id] || data.external_entities[id], id);
        }
    }
});

test('nonlisted joint venture is the actual recycler customer and magnet recovery stays in development', () => {
    const [recycler] = minerals.cards;
    assert.equal(recycler.candidate_code, '107600');
    assert.deepEqual(recycler.anchor_codes, ['010130']);
    assert.equal(recycler.actual_buyer_id, 'korea_precursor');
    assert.equal(recycler.price_driver_scope, 'listed_group_proxy');
    assert.deepEqual(recycler.proxy_path_ids, ['kemco', 'korea_precursor']);
    assert.equal(minerals.development[0].stage, 'research_patent');
    assert.ok(minerals.other_relationships.some(({program_id, stage}) => program_id === 'magnet_recovery' && stage === 'pilot_mou'));
    assert.ok(minerals.other_relationships.some(({to_id, stage}) => to_id === 'sunglim' && stage === 'stake_acquisition'));
    assert.ok(!minerals.cards.some(({program_id}) => program_id === 'magnet_recovery'));
});

test('P5 contract chain reaches KOSDAQ through the actual general contractor', () => {
    const upstream = utilities.cards.find(({program_id, candidate_code}) => program_id === 'pyeongtaek_p5' && candidate_code === '028260');
    const downstream = utilities.cards.find(({program_id, candidate_code}) => program_id === 'pyeongtaek_p5' && candidate_code === '045100');
    assert.deepEqual(upstream.anchor_codes, ['005930']);
    assert.deepEqual(downstream.anchor_codes, ['028260']);
    assert.equal(downstream.actual_buyer_id, '028260');
    assert.equal(upstream.candidate_tier, downstream.source_tier);
    assert.equal(utilities.companies['045100'].market, 'KOSDAQ');
    assert.ok(utilities.other_relationships.some(({program_id, to_id}) => program_id === 'onsite_bulk' && to_id === 'air_liquide'));
});

test('data center chiller agreement and proposed CDU expansion have independent stages', () => {
    const air = cooling.other_relationships.filter(({from_id}) => from_id === 'air_control');
    assert.deepEqual(air.map(({program_id, stage}) => [program_id, stage]), [
        ['site_water_loop', 'signed_supply'],
        ['cold_plate_liquid', 'discussion'],
    ]);
    assert.ok(air.every(({to_id, listed_anchor_code}) => to_id === 'lge_usa' && listed_anchor_code === '066570'));
    assert.ok(cooling.other_relationships.some(({from_id, to_id, stage}) => from_id === '010950' && to_id === '083450' && stage === 'pilot_mou'));
    assert.ok(!cooling.cards.some(({program_id}) => program_id === 'immersion'));
    assert.ok(cooling.cards.some(({program_id, candidate_code}) => program_id === 'ess_liquid' && candidate_code === '107640'));
});

test('walk-forward summaries preserve both directional recalls and the same held-out sample', () => {
    const tracks = Object.values(catalogues).flatMap((x) => Object.values(x.theme_price_comparisons));
    assert.equal(tracks.length, 9);
    for (const track of tracks) {
        const summary = track.disjoint['1-5'].walk_forward.last_1y;
        assert.ok(summary.n > 150);
        assert.deepEqual(Object.keys(summary.forecasts), ['base', 'with_chain']);
        for (const result of Object.values(summary.forecasts)) {
            for (const key of ['brier', 'recall_up', 'recall_down']) {
                assert.ok(Number.isFinite(result[key]) && result[key] >= 0 && result[key] <= 1);
            }
        }
    }
});

test('events preserve observed closing windows and unavailable forward returns', () => {
    assert.equal(ledger.as_of, minerals.as_of);
    assert.equal(ledger.events.length, 17);
    const acquisition = ledger.events.find(({event_id}) => event_id === 'bng_sunglim');
    assert.equal(acquisition.published_timing, 'after_close');
    assert.equal(acquisition.first_close, '2026-10-07');
    assert.equal(acquisition.reference_end_close, '2026-10-08');
    assert.equal(acquisition.reactions['004560'].post_180, null);
    for (const row of ledger.events) {
        const data = catalogues[row.theme_id];
        assert.ok(data.programs[row.program_id]);
        assert.ok(Object.keys(row.reactions).every((code) => data.companies[code]));
        assert.ok(row.first_close < row.reference_end_close && row.reference_end_close <= data.as_of);
    }
});

test('later development distinguishes contracts, amendments, certification, and waiting for close', () => {
    assert.ok(utilities.cards.some(({program_id, candidate_code}) => program_id === 'yongin_fab1_wastewater' && candidate_code === '066980'));
    assert.ok(utilities.other_relationships.some(({program_id, stage}) => program_id === 'cheongju_pt7_wastewater' && stage === 'loi'));
    assert.ok(cooling.other_relationships.some(({stage}) => stage === 'specification_approval'));
    assert.ok(cooling.other_relationships.some(({stage}) => stage === 'deployment_plan'));
    const paired = ledger.events.filter(({contract_id}) => contract_id === 'cns_sk_hynix_bulk_2026');
    assert.deepEqual(paired.map(({event_kind}) => event_kind), ['order', 'amendment']);
    assert.equal(ledger.pending_events[0].status, 'awaiting_reference_close');
    assert.equal(ledger.pending_events[0].reactions, undefined);
});

test('peer results use declared comparison names and exclude the announcement issuers', () => {
    for (const row of ledger.events) {
        for (const peers of Object.values(row.peer_benchmarks)) {
            assert.ok(peers.length >= 2 && new Set(peers).size === peers.length);
            assert.ok(peers.every((p) => ledger.peer_company_labels[p] && !row.reactions[p]));
        }
    }
    const example = ledger.events.find(({event_id}) => event_id === 'bng_sunglim').reactions['004560'].announcement;
    assert.ok(example.kospi_relative_pct > 0 && example.peer_relative_pct < 0);
    const unmatched = ledger.events.find(({event_id}) => event_id === 'motor_recycle_pilot');
    assert.equal(unmatched.reactions['005380'].announcement.peer_relative_pct, null);
});

test('individual paths preserve all lag bands, selected earlier window, and later measurements', () => {
    const data = read('industrial_follow_on_candidates_v1.json');
    assert.equal(data.records.length, 19);
    for (const path of data.records) {
        assert.deepEqual(path.details.map(({lag}) => lag), utilities.lag_bands);
        const selected = path.details.find(({lag}) => lag.join() === path.selected_lag?.join());
        if (selected) {
            assert.ok(selected.selection.bands_per_sample_approx >= data.selection_minimum_approx_nonoverlap_windows);
            assert.ok(path.details.every(({selection}) =>
                !selection || selection.bands_per_sample_approx < data.selection_minimum_approx_nonoverlap_windows
                    || selection.brier_gain <= selected.selection.brier_gain));
        }
    }
    const upstream = data.records.find(({source_code, target_code}) => source_code === '005930' && target_code === '045100');
    assert.deepEqual(upstream.business_relation.intermediate_codes, ['028260']);
    assert.ok(upstream.details[0].partial_r.last_1y > .25);
    assert.ok(upstream.details[0].later.brier_gain < 0);
    assert.ok(data.records.every(({status}) => status === 'history_only'));
});
