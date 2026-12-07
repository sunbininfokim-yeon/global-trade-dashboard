import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), 'utf8'));
const chain = read('nuclear_power_chain_v1.json');
const ledger = read(chain.event_overlay);
const company = (id) => chain.companies[id] ?? chain.external_entities[id];

test('catalogue has known issuers, programs, evidence and the industry lag contract', () => {
    assert.equal(chain.schema, 'portfolio_theme_candidates_v1');
    assert.equal(Object.keys(chain.companies).length, 18);
    assert.equal(Object.values(chain.companies).filter(({market}) => market === 'KOSDAQ').length, 9);
    assert.equal(chain.cards.length, 22);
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
    assert.ok(!chain.cards.some(({candidate_code}) => candidate_code === '047040'));
    assert.ok(chain.cards.some(({candidate_code, program_id, business_relation}) => (
        candidate_code === '034020' && program_id === 'dukovany_56' && business_relation.type === 'supply_contract'
    )));
});

test('after-close and unknown-clock publications use the intended trading closes', () => {
    assert.equal(ledger.as_of, chain.as_of);
    assert.equal(ledger.events.length, 21);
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
