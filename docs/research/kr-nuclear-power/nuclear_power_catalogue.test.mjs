import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const chain = read('nuclear_power_chain_v1.json');
const ledger = read(chain.event_overlay);
const company = (id) => chain.companies[id] ?? chain.external_entities[id];

test('catalogue has known issuers, programs, evidence and the industry lag contract', () => {
    assert.equal(chain.schema, 'portfolio_theme_candidates_v1');
    assert.equal(Object.keys(chain.companies).length, 20);
    assert.equal(Object.values(chain.companies).filter(({market}) => market === 'KOSDAQ').length, 9);
    assert.equal(chain.cards.length, 32);
    assert.deepEqual(chain.lag_bands.at(-1), [121, 180]);
    assert.equal(new Set(chain.cards.map(({id}) => id)).size, chain.cards.length);
    for (const item of chain.cards) {
        assert.ok(item.anchor_codes.every((code) => chain.companies[code]));
        assert.ok(chain.companies[item.candidate_code]);
        assert.ok(company(item.actual_buyer_id));
        assert.ok(chain.projects[item.program_id]);
        assert.equal(item.candidate_tier, item.source_tier + 1);
        assert.equal(new URL(item.business_relation.evidence_url).protocol, 'https:');
        assert.ok(item.price_history['1-5'].periods);
    }
});

test('listed Korean Electric Power is the price proxy and KHNP is the actual buyer', () => {
    const first = chain.cards.filter(({actual_buyer_id}) => actual_buyer_id === 'khnp');
    assert.equal(chain.external_entities.khnp.listing, 'unlisted');
    assert.ok(first.length > 0);
    for (const item of first) {
        assert.deepEqual(item.anchor_codes, ['015760']);
        assert.equal(item.price_driver_scope, 'listed_parent_proxy');
    }
    const second = chain.cards.find(({program_id, actual_buyer_id, candidate_code}) => (
        program_id === 'shinhanul_34' && actual_buyer_id === '083650' && candidate_code === '044490'
    ));
    assert.equal(second.source_tier, 2);
    assert.equal(second.price_driver_scope, 'listed_actual_buyer');
});

test('civil negotiations, external orders, and ownership retain distinct contract status', () => {
    assert.ok(chain.ownership_links.every(({owner_id, company_id}) => company(owner_id) && company(company_id)));
    const types = Object.fromEntries(chain.external_relationships.map(({project_id, type}) => [project_id, type]));
    assert.equal(types.nuscale_smr, 'fabrication_contract');
    assert.equal(types.xenergy_smr, 'reservation');
    const civil = chain.external_relationships.find(({supplier_id}) => supplier_id === '047040');
    assert.equal(civil.type, 'negotiations_closed');
    assert.ok(!chain.cards.some(({candidate_code, program_id}) => (
        candidate_code === '047040' && program_id === 'dukovany_56'
    )));
    assert.ok(chain.cards.some(({candidate_code, program_id}) => (
        candidate_code === '047040' && program_id === 'shinwolsong_12'
    )));
    assert.ok(chain.cards.some(({candidate_code, program_id, business_relation}) => (
        candidate_code === '034020' && program_id === 'dukovany_56' && business_relation.type === 'supply_contract'
    )));
});

test('after-close and unknown-clock publications use the intended trading closes', () => {
    assert.equal(ledger.as_of, chain.as_of);
    assert.equal(ledger.events.length, 26);
    const epc = ledger.events.find(({contract_id}) => contract_id === 'duk_epc');
    assert.equal(epc.announcement_start_close, '2025-06-04');
    assert.equal(epc.announcement_end_close, '2025-06-05');
    const design = ledger.events.find(({contract_id}) => contract_id === 'duk_system_design');
    assert.equal(design.announcement_end_close, '2025-12-24');
    const steel = ledger.events.filter(({contract_id}) => contract_id === 'sh34_steel');
    assert.deepEqual(steel.map(({event_kind}) => event_kind), ['order', 'amendment']);
    assert.equal(steel[1].announcement_end_close, '2026-12-04');
    assert.equal(steel[1].reactions['006910'].post_1, null);
    const reservation = ledger.events.find(({event_kind}) => event_kind === 'reservation');
    assert.equal(reservation.announcement_start_close, '2025-12-11');
    assert.equal(reservation.announcement_end_close, '2025-12-15');
});

test('same-day news and missing prices are visible in the event records', () => {
    const module = ledger.events.find(({contract_id}) => contract_id === 'nuscale_module');
    assert.deepEqual(module.same_day_other_events, [{contract_id: 'duk_civil', shared_codes: ['034020']}]);
    const orbitech = ledger.events.find(({contract_id}) => contract_id === 'o_wolsong_radiation');
    assert.equal(orbitech.reactions['046120'].post_5, null);
    for (const row of ledger.events) {
        assert.ok(chain.projects[row.project_id]);
        assert.ok(row.source_urls.every((link) => new URL(link).protocol === 'https:'));
        assert.ok(row.announcement_start_close < row.announcement_end_close);
        assert.ok(row.announcement_end_close <= ledger.as_of);
        assert.ok(Object.keys(row.reactions).every((code) => chain.companies[code]));
    }
});

test('Gori licensing and restart do not imply procurement; the consortium has one contract amount', () => {
    const goriCards = chain.cards.filter(({program_id}) => program_id === 'gori_1_decommission');
    assert.deepEqual(goriCards.map(({candidate_code}) => candidate_code).sort(), ['034020', '051600', '097230']);
    assert.ok(goriCards.every(({business_relation}) => business_relation.type === 'consortium_contract'));
    assert.ok(!chain.cards.some(({program_id}) => program_id.endsWith('_lifetime')));
    const awards = ledger.events.filter(({project_id, event_kind}) => (
        project_id === 'gori_1_decommission' && event_kind === 'order'
    ));
    assert.equal(awards.length, 1);
    assert.deepEqual(awards[0].contract_value, {amount_krw_100m: 184, approximate: true, scope: 'consortium_total'});
    assert.deepEqual(Object.keys(awards[0].reactions).sort(), ['034020', '051600', '097230']);
    const regulations = ledger.events.filter(({reaction_scope}) => reaction_scope === 'listed_operator_parent_only');
    assert.equal(regulations.length, 4);
    assert.ok(regulations.every(({reactions, contract_value}) => (
        Object.keys(reactions).join() === '015760' && contract_value === undefined
    )));
});

test('5-session validation compares both directions and retains uncertainty', () => {
    const validation = read(chain.validation_overlay);
    assert.equal(validation.as_of, chain.as_of);
    assert.equal(validation.status, 'retrospective');
    assert.equal(validation.horizon_sessions, 5);
    assert.equal(validation.nonoverlap_stride_sessions, 10);
    assert.equal(Object.keys(validation.tracks).length, 4);
    for (const track of Object.values(validation.tracks)) {
        assert.equal(track.nonoverlap_last_1y.length, 10);
        for (const period of Object.values(track.validation)) {
            const base = period.forecasts.controls;
            const augmented = period.forecasts.plus_source;
            assert.ok(period.n > 0);
            assert.ok(Math.abs(base.brier - augmented.brier - period.source_brier_gain) < 1e-12);
            const [lower, upper] = period.source_brier_gain_block_ci95;
            assert.ok(lower <= upper);
            for (const forecast of Object.values(period.forecasts)) {
                assert.ok(forecast.recall_up >= 0 && forecast.recall_up <= 1);
                assert.ok(forecast.recall_down >= 0 && forecast.recall_down <= 1);
                assert.equal(forecast.balanced_hit, (forecast.recall_up + forecast.recall_down) / 2);
            }
        }
    }
    const {last_1y, last_3y} = validation.tracks.auxiliary.validation;
    assert.ok(last_1y.source_brier_gain > 0);
    assert.ok(last_1y.source_brier_gain_block_ci95[0] < 0);
    assert.ok(last_3y.source_brier_gain < 0);
});

test('project packages separate EPC prime, civil scope, and early engineering', () => {
    assert.equal(chain.epc_packages.length, 13);
    for (const pkg of chain.epc_packages) {
        assert.ok(chain.projects[pkg.project_id]);
        assert.ok(company(pkg.client_id));
        assert.ok(pkg.roles.every(({entity_id}) => company(entity_id)));
        assert.ok(pkg.source_urls.every((link) => new URL(link).protocol === 'https:'));
    }
    const packageFor = (project_id, package_type) => chain.epc_packages.find((pkg) => (
        pkg.project_id === project_id && pkg.package_type === package_type
    ));
    assert.equal(packageFor('barakah_14', 'plant_epc').client_id, 'enec');
    assert.deepEqual(packageFor('barakah_14', 'plant_epc').roles, [{entity_id: '015760', role: 'epc_prime'}]);
    assert.ok(packageFor('barakah_14', 'civil_construction').roles.some(({entity_id, role}) => (
        entity_id === '000720' && role === 'construction_lead'
    )));
    assert.equal(packageFor('dukovany_56', 'civil_construction').status, 'negotiations_closed');
    assert.equal(packageFor('kozloduy_78', 'engineering_services').status, 'contract_signed');
    assert.equal(packageFor('palisades_smr', 'early_development').status, 'participation_announced');
    assert.equal(packageFor('doicesti_smr', 'feed_2').status, 'design_phase_completed');
    for (const project of ['kozloduy_78', 'palisades_smr', 'doicesti_smr']) {
        assert.equal(packageFor(project, 'plant_epc'), undefined);
    }
    const direct = chain.cards.filter(({program_id}) => program_id === 'barakah_14');
    assert.equal(direct.length, 4);
    assert.ok(direct.every(({actual_buyer_id, price_driver_scope, source_tier}) => (
        actual_buyer_id === '015760' && price_driver_scope === 'listed_actual_buyer' && source_tier === 1
    )));
});
