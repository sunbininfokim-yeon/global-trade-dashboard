import assert from 'node:assert/strict';
import test from 'node:test';
import { annualFuel, evaluateQuote, rankQuotes, reverseQuote } from '../../../coal-procurement.mjs';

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

test('kiln heat adjustment is applied to ranking, annual tonnage and inverse FOB', () => {
    const base = evaluateQuote(kilnCoal, 'NAR');
    const confirmed = { ...pks, importVerified: true };
    const result = evaluateQuote(confirmed, 'NAR');
    assert.equal(result.energy, 4200 * 0.004184 * 0.8);
    assert.equal(result.landed, 43);
    const annual = annualFuel(result, 10000, base.unitCost);
    assert.equal(annual.tonnes, 10000 / result.energy);
    assert.equal(annual.spend, 10000 * result.unitCost);
    assert.ok(annual.savings > 0);
    const { ceiling } = reverseQuote({ ...confirmed, fob: NaN }, 'NAR', base.unitCost, 'fob');
    assert.equal(ceiling, 52.14);
    assert.ok(evaluateQuote({ ...confirmed, fob: ceiling + 0.01 }, 'NAR').unitCost > base.unitCost);
    assert.ok(evaluateQuote({ ...confirmed, usablePct: 101 }, 'NAR').problem);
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
