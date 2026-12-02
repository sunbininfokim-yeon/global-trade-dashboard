import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { deliveryEstimate, evaluateQuote, rankQuotes, reverseQuote, searchAlternatives, shipmentTotals } from '../../../coal-procurement.mjs';

const australia = {
    origin: '호주', grade: '견적 A', basis: 'NAR', kcal: 5500, fob: 90,
    freight: 15, extra: 0, eligible: true,
};
const indonesia = {
    origin: '인도네시아', grade: '견적 B', basis: 'NAR', kcal: 4200, fob: 69,
    freight: 12, extra: 0, eligible: true,
};

test('multiple quotes can reverse their price-per-tonne order when ranked by energy', () => {
    const cheapTonnes = { ...indonesia, grade: '견적 C', fob: 62, kcal: 3400 };
    const ranked = rankQuotes([cheapTonnes, indonesia, australia], 'NAR');
    assert.deepEqual(ranked.map(({ quote }) => quote.grade), ['견적 A', '견적 B', '견적 C']);
    assert.deepEqual(ranked.map(({ landed }) => landed), [105, 81, 74]);
    assert.equal(ranked[0].unitCost.toFixed(4), '4.5628');
});

test('only eligible quotes on the selected basis rank, and equal quotes are co-cheapest', () => {
    const differentBasis = { ...indonesia, basis: 'GAR' };
    const failedSpec = { ...indonesia, fob: 0, eligible: false };
    const emptyCost = { ...indonesia, fob: NaN };
    const duplicate = { ...australia, origin: '콜롬비아' };
    const ranks = rankQuotes([differentBasis, failedSpec, emptyCost, australia, duplicate], 'NAR');
    assert.deepEqual(ranks.map((row) => row.rank), [1, 1, undefined, undefined, undefined]);
    assert.equal(ranks[2].landed, 81);
    assert.match(ranks[2].problem, /열량 기준/);
    assert.match(ranks[3].problem, /구매 조건/);
    assert.ok(evaluateQuote({ ...australia, kcal: 0 }, 'NAR').problem);
});

test('reverse FOB floors to a feasible cent, even when the candidate has no FOB yet', () => {
    const target = evaluateQuote(australia, 'NAR').unitCost;
    const candidate = { ...indonesia, fob: NaN };
    const result = reverseQuote(candidate, 'NAR', target, 'fob');
    assert.deepEqual(result, { ceiling: 68.18, aboveCeiling: false });
    assert.ok(evaluateQuote({ ...candidate, fob: 68.18 }, 'NAR').unitCost < target);
    assert.ok(evaluateQuote({ ...candidate, fob: 68.19 }, 'NAR').unitCost > target);
});

test('reverse freight includes the other costs and distinguishes zero from infeasibility', () => {
    const candidate = { ...australia, freight: NaN, extra: 2 };
    const exactTarget = 105 / (5500 * 0.004184);
    assert.equal(reverseQuote(candidate, 'NAR', exactTarget, 'freight').ceiling, 13);
    assert.equal(reverseQuote(candidate, 'NAR', 92 / (5500 * 0.004184), 'freight').ceiling, 0);
    assert.ok(reverseQuote(candidate, 'NAR', 4, 'freight').ceiling !== undefined);
    assert.ok(reverseQuote(candidate, 'NAR', 3, 'freight').shortfall > 0);
    assert.ok(reverseQuote({ ...candidate, fob: NaN }, 'NAR', 4, 'freight').problem);
    assert.ok(reverseQuote(candidate, 'GAR', 4, 'freight').problem);
});

const kilnCoal = {
    ...australia, kiln: true, domestic: false, fuel: 'coal', usablePct: 100, importVerified: true,
};
const pks = {
    ...indonesia, kiln: true, domestic: false, fuel: 'pks', usablePct: 80, importVerified: false, fob: 31,
};

test('kiln defaults to NAR, with optional process adjustment for rank and inverse FOB', () => {
    const base = evaluateQuote(kilnCoal, 'NAR');
    const confirmed = { ...pks, importVerified: true };
    const standard = evaluateQuote(confirmed, 'NAR');
    const adjusted = { adjusted: true };
    const result = evaluateQuote(confirmed, 'NAR', adjusted);
    assert.equal(standard.energy, 4200 * 0.004184);
    assert.equal(standard.adjustedCost, result.unitCost);
    assert.equal(result.energy, 4200 * 0.004184 * 0.8);
    const { ceiling } = reverseQuote({ ...confirmed, fob: NaN }, 'NAR', base.unitCost, 'fob', adjusted);
    assert.equal(ceiling, 52.14);
    assert.equal(reverseQuote(confirmed, 'NAR', base.unitCost, 'fob').ceiling, 68.18);
    assert.ok(evaluateQuote({ ...confirmed, fob: ceiling + 0.01 }, 'NAR', adjusted).unitCost > base.unitCost);
    assert.ok(evaluateQuote({ ...confirmed, usablePct: 101 }, 'NAR', adjusted).problem);
    assert.equal(evaluateQuote({ ...confirmed, usablePct: NaN }, 'NAR').problem, undefined);
});

test('shipment quantity calculates total landed spend and excludes quotes known to be short', () => {
    const short = { ...indonesia, fob: 35, availableTonnes: 15000 };
    const adequate = { ...australia, availableTonnes: 25000 };
    const tonnes = 20000;
    const [winner, held] = rankQuotes([short, adequate], 'NAR', { tonnes });
    assert.equal(winner.rank, 1);
    assert.equal(held.rank, undefined);
    assert.match(held.hold, /공급 가능 물량 부족/);
    assert.equal(shipmentTotals(winner, tonnes).spend, 2_100_000);
    assert.equal(shipmentTotals(winner, tonnes).energy, 5500 * 0.004184 * tonnes);
    assert.equal(shipmentTotals(winner, 0), null);
    const local = { ...kilnCoal, domestic: true, freight: 0 };
    assert.match(rankQuotes([local], 'NAR', { tonnes })[0].hold, /수입 순위 제외/);
});

test('delivery uses the reference sea route, then custom distance, then direct quoted days', () => {
    const initial = deliveryEstimate({ origin: 'Australia' });
    assert.equal(initial.kind, 'default');
    assert.equal(initial.distance, 4550);
    assert.equal(Math.round(initial.days), 19);
    assert.equal(deliveryEstimate({ origin: '신규 산지', distanceNm: 2400 }, { speed: 10, portDays: 2 }).days, 12);
    assert.deepEqual(deliveryEstimate({ origin: '호주', distanceNm: 3000, leadDays: 9 }), { days: 9, kind: 'quote' });
    assert.equal(deliveryEstimate({ origin: '신규 산지' }), null);
    assert.equal(deliveryEstimate({ origin: '호주', domestic: true }), null);
    assert.deepEqual(deliveryEstimate({ origin: '호주', distanceNm: -1 }), { invalid: true });
});

test('a cheaper unverified cargo remains a scenario and cannot set the procurement benchmark', () => {
    const result = rankQuotes([pks, kilnCoal, { ...pks, eligible: false }], 'NAR');
    assert.equal(result[0].quote.fuel, 'coal');
    assert.ok(result[1].unitCost < result[0].unitCost);
    assert.equal(result[1].rank, undefined);
    assert.match(result[1].hold, /통관/);
    assert.match(result[2].hold, /공장/);
});

test('kiln-use waste tyres are excluded from imports and domestic delivery can be ranked', () => {
    const tire = { ...kilnCoal, fuel: 'tire' };
    assert.match(evaluateQuote(tire, 'NAR').problem, /수입 불가/);
    assert.match(reverseQuote(tire, 'NAR', 4, 'fob').problem, /수입 불가/);
    const domestic = { ...tire, domestic: true, importVerified: false, freight: 0 };
    assert.equal(rankQuotes([domestic], 'NAR')[0].rank, 1);
    assert.match(reverseQuote(domestic, 'NAR', 4, 'fob').problem, /국내 견적/);
});


const reference = JSON.parse(readFileSync(new URL('../../../public/data/coal_procurement_reference_v1.json', import.meta.url)));
const conditions = {
    tonnes: 20000, maxDays: null, extra: 4, metric: 'landed',
    includePellets: false, heat: {}, assumptions: {},
};

test('public candidates use CIF once, rank the top three and filter by tonnage and delivery', () => {
    const top = searchAlternatives(reference.rows, conditions);
    assert.equal(top.length, 3);
    assert.equal(top[0].origin, '인도네시아');
    assert.equal(top[0].landed, top[0].cif + 4);
    assert.equal(top[0].total, top[0].landed * conditions.tonnes);
    assert.ok(top.every((row) => row.hs === '270112'));
    assert.equal(searchAlternatives(reference.rows, { ...conditions, tonnes: 0 }).length, 0);
    assert.equal(searchAlternatives(reference.rows, { ...conditions, tonnes: 1e11 }).length, 0);
    assert.equal(searchAlternatives(reference.rows, { ...conditions, maxDays: 1 }).length, 0);
    const override = { origin: '호주', leadDays: 1 };
    const faster = searchAlternatives(reference.rows, { ...conditions, metric: 'fastest', maxDays: 2, override });
    assert.deepEqual(faster.map((row) => row.origin), ['호주']);
});

test('search includes pellet alternatives only in the expanded mode and uses supplied NAR', () => {
    const filters = { ...conditions, metric: 'energy', includePellets: true };
    assert.equal(searchAlternatives(reference.rows, filters).length, 0);
    const top = searchAlternatives(reference.rows, { ...filters, heat: { '270112': 2500, '440131': 4500 } });
    assert.equal(top[0].hs, '440131');
    assert.ok(top[0].energyCost > 0);
});
