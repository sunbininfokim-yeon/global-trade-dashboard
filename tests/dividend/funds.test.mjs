// Run: node --test tests/dividend/*.test.mjs
// 국내외 ETF·리츠: 필요한 파일만 받고, 이름으로 찾고, 12개월 합계를 연간 분배금으로 쓴다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const src = readFileSync(new URL('../../New for anti/calculator-dividend.js', import.meta.url), 'utf8');
const day = (n) => new Date(Date.now() - n * 86400000).toISOString().slice(0, 10);
const FILES = {
    'dividends_v1.json': { SPY: { currency: 'USD', payments: [[day(30), 2]] } },
    'dividends_kr_v1.json': {
        '111110.KS': { name: 'AAA 리츠부동산', currency: 'KRW', payments: [[day(40), 33], [day(10), 34]] },
        '111120.KS': { name: 'AAA 200TR', currency: 'KRW', payments: [] },
        '111130.KS': { name: 'AAA 커버드콜', currency: 'KRW', since: day(90), payments: [[day(10), 100]] },
        '222220.KS': { currency: 'KRW', payments: [[day(10), 380]] },
        '222230.KS': { currency: 'KRW', ttm: 142, payments: [[day(10), 24]] },
    },
    'dividends_world_v1.json': { RRR: { name: '가나 리츠', currency: 'USD', payments: [[day(10), 0.5]] }, FFF: { currency: 'USD', payments: [[day(10), 0.2]] },
        GAP: { name: '빠진 리츠', currency: 'USD', ref: 0.56, payments: [] } },
};
const load = () => {
    const asked = [];
    const ctx = vm.createContext({
        PECR_MARKET: { quotes: {} }, finEsc: String, KRX_FILERS: [], krxLoadFilers: async () => {}, pecrLoad: async () => null,
        finDataPaths: (n) => [n], loadFirstJson: async ([n]) => { asked.push(n); return { symbols: structuredClone(FILES[n]) }; },
        pfSpot: async (s, c) => ({ price: 1000, fx: c === 'KRW' ? 1 : 1400, currency: c }),
    });
    vm.runInContext(`${src}\n;globalThis.api = { divpLookup, divFundRows, divFundSearch, divBasisText };`, ctx);
    return { ...ctx.api, asked };
};

test('a Korean fund takes its 12-month total and reads only the Korean file', async () => {
    const { divpLookup, asked } = load();
    const d = await divpLookup({ yahoo: '111110.KS', currency: 'KRW' });
    assert.equal(d.dps, 67);
    assert.equal(d.hit.basis, 'payments');
    assert.deepEqual(asked, ['dividends_v1.json', 'dividends_kr_v1.json']);
    assert.equal((await divpLookup({ yahoo: '222220', currency: 'KRW' })).dps, 380);     // 이름 없는 주식(인프라펀드)
    const reit = await divpLookup({ yahoo: '222230', currency: 'KRW' });       // 회차가 빠진 리츠는 네이버 12개월 값
    assert.deepEqual({ ...reit.hit }, { dps: 142, basis: 'ttm' });
});

test('overseas funds come from the overseas file, listed ones from the main file', async () => {
    const { divpLookup, asked } = load();
    assert.equal((await divpLookup({ yahoo: 'SPY', currency: 'USD' })).dps, 2);
    assert.deepEqual(asked, ['dividends_v1.json']);
    assert.equal((await divpLookup({ yahoo: 'FFF', currency: 'USD' })).dps, 0.2);
    assert.equal((await divpLookup({ yahoo: 'NONE', currency: 'USD' })).dps, null);      // 모르는 종목은 0 이 아니라 빈칸
});

test('a fund that pays nothing is zero, and a young fund says its year is incomplete', async () => {
    const { divpLookup, divBasisText } = load();
    const none = await divpLookup({ yahoo: '111120.KS', currency: 'KRW' });
    assert.equal(none.dps, 0);
    assert.match(divBasisText(none.hit, false, String), /없어 0으로/);
    const young = await divpLookup({ yahoo: '111130.KS', currency: 'KRW' });
    assert.match(divBasisText(young.hit, false, String), /아직 1년치가 아닙니다/);
});

test('an overseas REIT with missing payments says so', async () => {
    const { divpLookup, divBasisText } = load();
    assert.match(divBasisText((await divpLookup({ yahoo: 'GAP', currency: 'USD' })).hit, true, String), /0\.56으로 더 큽니다/);
    assert.equal((await divpLookup({ yahoo: 'RRR', currency: 'USD' })).hit.ref, undefined);
});

test('names are searchable without minding spaces or case', async () => {
    const { divFundRows, divFundSearch } = load();
    const rows = await divFundRows();
    assert.equal(divFundSearch(rows, 'aaa 리츠')[0].yahoo, '111110.KS');
    assert.equal(divFundSearch(rows, 'AAA리츠')[0].yahoo, '111110.KS');
    assert.equal(divFundSearch(rows, '가나')[0].yahoo, 'RRR');
    assert.equal(divFundSearch(rows, ' ').length, 0);
});
