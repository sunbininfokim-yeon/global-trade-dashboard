// Run: node --test tests/dividend/*.test.mjs
// 배당 계산기의 주당 배당금 기본값: 시세 파일의 최근 배당이 먼저이고 연간 보고서 값은 없을 때만 쓴다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const src = readFileSync(new URL('../../New for anti/calculator-dividend.js', import.meta.url), 'utf8');
const load = (quotes) => {
    const ctx = vm.createContext({ PECR_MARKET: { quotes } });
    vm.runInContext(`${src}\n;globalThis.api = { divSource, divJump, divBasisText, divCalc };`, ctx);
    return ctx.api;
};
const snap = (stock_code, dps, extra = {}) => ({ pecr: { stock_code, fiscal_year: 2025, investor_metrics: { shareholder: { dividends: { dps_common: dps } } }, ...extra } });

test('Korean default is the trailing 12 months, with the filed year kept beside it', () => {
    const { divSource, divJump } = load({ '005930': { price: 183900, naver_reference: { dividend: { value: 5913 } } } });
    const { hit } = divSource(snap('005930', { 2024: 1446, 2025: 1668 })).kinds.common;
    assert.deepEqual([hit.dps, hit.basis, hit.filed.dps, hit.filed.year], [5913, 'ttm', 1668, '2025']);
    assert.equal(divJump(hit), true);
});

test('a US amount filed as a single quarter does not reach the calculator', () => {
    const { divSource } = load({ V: { price: 447, naver_reference: { dividend: { value: 3.12 } } } });
    const { hit } = divSource(snap('V', { 2025: 0.67 }, { source: 'SEC', currency: 'USD' })).kinds.common;
    assert.deepEqual([hit.dps, hit.basis, hit.filed], [3.12, 'annualized', null]);
});

test('without a market value the filed year is used, and nothing at all stays empty', () => {
    const { divSource, divJump } = load({});
    const { hit } = divSource(snap('BTU', { 2025: 0.3 }, { source: 'SEC' })).kinds.common;
    assert.deepEqual([hit.dps, hit.basis], [0.3, 'filed']);
    assert.equal(divJump(hit), false);
    assert.ok(!divSource(snap('X', {})).kinds.common.hit);
});

test('totals: 100 shares at 50,000 won, 5,913 won a year, 15.4% tax', () => {
    const r = load({}).divCalc({ avg: 50000, shares: 100, years: 3, dps: 5913, tax: 15.4 });
    assert.equal(r.firstGross, 591300);
    assert.equal(Math.round(r.firstNet), 500240);
    assert.equal(Math.round(r.net), 1500719);
});
