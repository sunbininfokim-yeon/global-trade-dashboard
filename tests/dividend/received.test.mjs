// Run: node --test tests/dividend/*.test.mjs
// 산 날부터 지금까지 받은 배당: 배당락일 규칙, 연평균, 자료가 모자랄 때.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const src = readFileSync(new URL('../../New for anti/calculator-dividend.js', import.meta.url), 'utf8');
const load = (files = {}) => {
    const ctx = vm.createContext({ finEsc: String, PECR_MARKET: { quotes: {} }, finDataPaths: (n) => [n], loadFirstJson: async ([n]) => { if (!files[n]) throw new Error(n); return files[n]; } });
    vm.runInContext(`${src}\n;globalThis.api = { divReceived, divReceivedAll, divHoldLots, divLotSum, divMonthsAgo, divMonthsSince, divReceivedHtml, divHistLoad, divYearsAgo, divIso, DIV_HIST_ROWS };`, ctx);
    return ctx.api;
};
const NOW = new Date(2027, 0, 1);
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-3, `${a} vs ${b}`);
const quarterly = [2024, 2025, 2026].flatMap((y) => ['03-15', '06-15', '09-15', '12-15'].map((d) => [`${y}-${d}`, 100]));

test('three years at 10,000 won: 12 payments, 12% in all, 4% a year', () => {
    const r = load().divReceived({ hist: { p: [['2023-12-15', 100], ...quarterly] }, buy: '2024-01-01', avg: 10000, shares: 10, tax: 15.4, price: 11000 }, NOW);
    assert.equal(r.count, 12);
    assert.equal(r.gross, 12000);
    near(r.net, 10152);
    near(r.yield, 0.12);
    near(r.yearly, 0.04);
    near(r.total, 0.1 + 0.10152);
    assert.deepEqual([...r.rows].map((x) => [x.y, x.n, x.dps]), [['2024', 4, 400], ['2025', 4, 400], ['2026', 4, 400]]);
});

test('buying on the ex-date misses that dividend, the day before gets it; future ex-dates do not count', () => {
    const { divReceived } = load();
    const base = { hist: { p: [...quarterly, ['2027-03-15', 100]] }, avg: 10000, shares: 1, tax: 0 };
    assert.equal(divReceived({ ...base, buy: '2026-09-15' }, NOW).count, 1);
    assert.equal(divReceived({ ...base, buy: '2026-09-14' }, NOW).count, 2);
    assert.equal(divReceived({ ...base, buy: '2026-09-14' }, NOW).yearly, null);          // 1년이 안 되면 연평균을 내지 않는다
    assert.equal(divReceived({ ...base, buy: '2027-01-01' }, NOW), null);
});

test('when the data starts later than the purchase the average uses the covered years', () => {
    const r = load().divReceived({ hist: { p: quarterly, f: '2024-01-01' }, buy: '2020-01-01', avg: 10000, shares: 1, tax: 0 }, NOW);
    assert.equal(r.from, '2024-01-01');
    near(r.yearly, 0.04);
});

test('page text: loading, missing file, and payments short of the published year', async () => {
    const api = load({ 'dividend_history/A.json': { AAA: { p: [[load().divYearsAgo(1), 1]] } } });
    const st = { buy: api.divYearsAgo(3), avg: '100', shares: '10' };
    const opt = { tax: 15, price: 100, money: (x) => `$${x.toFixed(2)}` };
    assert.match(api.divReceivedHtml('AAA', st, opt), /불러오는 중/);
    await api.divHistLoad('AAA'); await api.divHistLoad('BBB');
    assert.match(api.divReceivedHtml('AAA', st, opt), /세전 <b>\$10\.00/);
    assert.match(api.divReceivedHtml('AAA', st, { ...opt, expected: 5, recent: { payments: [] } }), /빠진 회차/);
    assert.match(api.divReceivedHtml('BBB', st, opt), /불러오지 못했습니다/);
    assert.match(api.divReceivedHtml('AAA', { ...st, buy: '' }, opt), /평균 보유기간이나/);
    assert.match(api.divReceivedHtml('AAA', { ...st, mode: 'lots', lots: [{ d: '', p: '', n: '' }] }, opt), /한 줄씩/);
    assert.match(api.divReceivedHtml('AAA', { ...st, mode: 'lots', lots: [{ d: st.buy, p: '100', n: '10' }, { d: '', p: '5', n: '1' }] }, opt), /1줄은 계산에서/);
});

test('bought in two parts: each part only gets the dividends after its own date', () => {
    const { divReceivedAll, divHoldLots, divLotSum } = load();
    const st = { mode: 'lots', lots: [{ d: '2026-01-01', p: '20,000', n: '10' }, { d: '2024-01-01', p: '10000', n: '10' }, { d: '2099-01-01', p: '1', n: '1' }] };
    assert.deepEqual({ ...divLotSum(st) }, { avg: '15000', shares: '20' });
    const r = divReceivedAll({ hist: { p: quarterly }, lots: divHoldLots(st, NOW), tax: 0, price: 15000 }, NOW);
    assert.equal(r.gross, 12 * 100 * 10 + 4 * 100 * 10);
    near(r.yield, 16000 / 300000);
    near(r.years, (3 * 100000 + 200000) / 300000);
    near(r.yearly, 16000 / 500000);                     // 금액 × 보유기간으로 나눈다
    near(r.total, 16000 / 300000);
    assert.deepEqual([...r.rows].map((x) => [x.y, x.n, x.gross]), [['2024', 4, 4000], ['2025', 4, 4000], ['2026', 4, 8000]]);
});

test('one part gives the same answer as the average input; a part bought today adds money but no dividend', () => {
    const { divReceivedAll, divReceived } = load();
    const base = { hist: { p: quarterly }, tax: 15.4, price: 11000 }, lot = { buy: '2024-01-01', avg: 10000, shares: 10 };
    const one = divReceivedAll({ ...base, lots: [lot] }, NOW), old = divReceived({ ...base, ...lot }, NOW);
    ['gross', 'net', 'yield', 'yearly', 'yearlyGross', 'gain', 'total', 'years'].forEach((k) => near(one[k], old[k]));
    const two = divReceivedAll({ ...base, lots: [lot, { ...lot, buy: '2027-01-01' }] }, NOW);
    assert.equal(two.gross, one.gross); near(two.yield, one.yield / 2); near(two.yearly, one.yearly);
});

test('holding period to date and back, with month ends clamped', () => {
    const { divMonthsAgo, divMonthsSince } = load();
    assert.equal(divMonthsAgo(30, NOW), '2024-07-01');
    assert.equal(divMonthsAgo(1, new Date(2027, 2, 31)), '2027-02-28');
    for (const now of [NOW, new Date(2027, 2, 31), new Date(2028, 1, 29)]) for (let m = 1; m < 130; m++) assert.equal(divMonthsSince(divMonthsAgo(m, now), now), m);
    assert.equal(divMonthsSince('2024-07-02', NOW), 29);
});
