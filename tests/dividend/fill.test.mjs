// Run: node --test tests/dividend/*.test.mjs
// 네이버가 연말에 배당금을 비워도 1년 전 사업보고서 값으로 내려가지 않아야 한다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const ctx = vm.createContext({ finEsc: String, PECR_MARKET: { quotes: {} } });
vm.runInContext(`${readFileSync(new URL('../../New for anti/calculator-dividend.js', import.meta.url), 'utf8')}\n;globalThis.api = { divFill, divBasisText };`, ctx);
const { divFill, divBasisText } = ctx.api;
const day = (n) => new Date(Date.now() - n * 86400000).toISOString().slice(0, 10);
const filed = { year: '2025', dps: 1668, basis: 'filed' };
const pays = [[day(280), 566], [day(190), 372], [day(100), 4975]];

test('last Naver value, then payments, then the filed year', () => {
    const a = divFill(filed, { currency: 'KRW', ttm: 5913, ttm_on: '2026-12-26', payments: [] }, 'KRW');
    assert.equal(a.dps, 5913);
    assert.equal(a.filed.dps, 1668);
    assert.match(divBasisText(a, false, String), /2026-12-26 기준/);
    const b = divFill(filed, { currency: 'KRW', payments: pays }, 'KRW');
    assert.deepEqual([b.dps, b.basis], [5913, 'payments']);
    assert.equal(divFill(filed, { currency: 'KRW', payments: [] }, 'KRW'), filed);
});

test('a live value is never replaced, and another currency is never used', () => {
    const live = { dps: 10, basis: 'ttm' };
    assert.equal(divFill(live, { currency: 'KRW', ttm: 5, payments: pays }, 'KRW'), live);
    assert.equal(divFill(filed, { currency: 'USD', payments: pays }, 'KRW'), filed);
});
