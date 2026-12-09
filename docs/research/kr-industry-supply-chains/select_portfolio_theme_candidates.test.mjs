import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {
    selectBatteryEssLeader,
    selectPortfolioThemeCandidates,
    selectPortfolioThemePaths,
} from './select_portfolio_theme_candidates.mjs';

const load = (filename) => JSON.parse(readFileSync(new URL(filename, import.meta.url), 'utf8'));
const filenames = [
    'semiconductor_chain_v1.json',
    'shipbuilding_chain_enriched_v1.json',
    'automotive_chain_enriched_v1.json',
    'power_equipment_chain_enriched_v1.json',
    'defense_chain_v1.json',
    'battery_ess_chain_v1.json',
];
const catalogues = filenames.map(load);

test('six catalogues have distinct themes, evidence links, and compatible lag windows', () => {
    const themes = new Set();
    for (const catalogue of catalogues) {
        const [theme] = Object.keys(catalogue.themes);
        themes.add(theme);
        assert.equal(catalogue.schema, 'portfolio_theme_candidates_v1');
        assert.equal(catalogue.as_of, '2026-12-04');
        assert.deepEqual(catalogue.lag_bands.at(-1), [121, 180]);
        assert.ok(catalogue.cards.length > 0);
        assert.equal(new Set(catalogue.cards.map(({id}) => id)).size, catalogue.cards.length);
        for (const card of catalogue.cards) {
            assert.equal(card.theme_id, theme);
            assert.match(card.candidate_code, /^[0-9A-Z]{6}$/);
            assert.ok(card.anchor_codes.length > 0);
            assert.ok(card.anchor_codes.every((code) => /^[0-9A-Z]{6}$/.test(code)));
            assert.equal(new URL(card.business_relation.evidence_url).protocol, 'https:');
        }
        if (catalogue.event_overlay) assert.equal(load(catalogue.event_overlay).as_of, catalogue.as_of);
    }
    assert.equal(themes.size, 6);
});

test('semiconductor basket retains both holding anchors and measured driver', () => {
    const [semis] = catalogues;
    const [theme] = selectPortfolioThemeCandidates(semis, ['005930', '000660', '074600']);
    const matches = theme.cards.filter(({candidate_code}) => candidate_code === '074600');
    assert.equal(matches.length, 1);
    assert.deepEqual(matches[0].matched_anchor_codes, ['005930', '000660']);
    assert.equal(matches[0].measured_driver_ko, '전공정 장비 바스켓');
    assert.equal(matches[0].already_held, true);
});

test('three shipyards lead to disclosed second-stage suppliers, including KOSDAQ', () => {
    const [, shipbuilding] = catalogues;
    const samples = [
        ['329180', ['077970', '103230']],
        ['042660', ['082740', '064820']],
        ['010140', ['071970', '101930']],
        ['010140', ['033500', '025000']],
        ['042660', ['0008Z0']],
    ];
    for (const [holding, path] of samples) {
        const match = selectPortfolioThemePaths(shipbuilding, [holding])
            .find(({candidate_code}) => candidate_code === path.at(-1));
        assert.ok(match?.paths.some(({edges}) => (
            edges.map(({candidate_code}) => candidate_code).join() === path.join()
        )), `${holding} -> ${path.join(' -> ')}`);
    }
    assert.deepEqual(Object.keys(shipbuilding.leaders).sort(), ['010140', '042660', '329180']);
    assert.equal(Object.values(shipbuilding.companies).filter(({market}) => market === 'KOSDAQ').length, 9);
});

test('the two Delfin disclosures refer to one project and unobserved horizons are null', () => {
    const {events} = load('shipbuilding_order_reactions_v1.json');
    const delfin = events.filter(({contract_id}) => contract_id === 'shi_delfin');
    assert.deepEqual(delfin.map(({event_kind}) => event_kind), ['conditional_order', 'contract_milestone']);
    assert.deepEqual(delfin.map(({amount_krw_100m}) => amount_krw_100m), [43301, null]);
    assert.equal(new Set(events.map(({contract_id}) => contract_id)).size, 16);
    assert.equal(events.at(-1).reactions.post_180, null);
    assert.ok(events.some(({issuer_code, filing_company_code}) => (
        issuer_code === '329180' && filing_company_code === '009540'
    )));
});

test('path traversal stays within the industry and program and reports the shortest tier', () => {
    const source = (theme_id, code, candidate_code, source_tier, program_id) => ({
        theme_id, anchor_codes: [code], candidate_code, source_tier, program_id,
        candidate_tier: source_tier + 1,
    });
    const cards = [
        source('ships', 'A', 'B', 1),
        source('ships', 'B', 'C', 2),
        source('ships', 'B', 'D', 2, 'contract'),
        source('battery', 'B', 'E', 2),
        source('ships', 'B', 'A', 2),
        source('ships', 'F', 'C', 1),
    ];
    for (const holdings of [['A', 'F'], ['F', 'A']]) {
        const results = selectPortfolioThemePaths({cards}, holdings);
        assert.deepEqual(results.map(({candidate_code}) => candidate_code).sort(), ['B', 'C']);
        const c = results.find(({candidate_code}) => candidate_code === 'C');
        assert.equal(c.candidate_tier, 2);
        assert.deepEqual(c.paths.map(({edges}) => edges.length).sort(), [1, 2]);
    }
});

test('all three listed battery leaders expose routes and SK On stays a separate entity', () => {
    const battery = catalogues.at(-1);
    assert.deepEqual(Object.keys(battery.leaders).sort(), ['006400', '096770', '373220']);
    for (const code of Object.keys(battery.leaders)) {
        const leader = selectBatteryEssLeader(battery, code);
        assert.ok(leader.tracks.some(({routes}) => routes.length > 0));
        assert.ok(leader.price_comparisons);
    }
    const sk = selectBatteryEssLeader(battery, '096770');
    assert.notEqual(sk.company.id, sk.business.id);
    assert.ok(sk.tracks.flatMap(({routes}) => routes).some(({nodes}) => nodes.some(({id}) => id === sk.business.id)));
});

test('listed holding company, cable company, and major shareholder remain separate from supply cards', () => {
    const power = catalogues.find(({themes}) => 'power_equipment' in themes);
    assert.equal(power.companies['006260'].role, 'holding_company');
    assert.equal(power.unlisted.ls_cable_system.name_ko, 'LS전선');
    assert.deepEqual(power.ownership_links.map(({owner_id, company_id}) => [owner_id, company_id]), [
        ['006260', '010120'],
        ['006260', 'ls_cable_system'],
        ['hoban_industrial', '001440'],
    ]);
    assert.deepEqual(selectPortfolioThemePaths(power, ['006260']), []);
});
