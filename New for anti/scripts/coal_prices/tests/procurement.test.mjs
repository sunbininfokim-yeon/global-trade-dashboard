import assert from 'node:assert/strict';
import test from 'node:test';
import { evaluateQuote, rankQuotes, reverseQuote } from '../../../coal-procurement.mjs';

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
