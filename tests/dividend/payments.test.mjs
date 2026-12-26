// Run: node --test tests/dividend/*.test.mjs
// 회차별 배당 표: 최근 12개월만 담고, 회차 합계가 연간과 맞아야 한다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const src = readFileSync(new URL('../../New for anti/calculator-dividend.js', import.meta.url), 'utf8');
const quotes = {
    '000660': { code: '000660', exchange: 'KOSPI' },
    111111: { code: '111111', exchange: 'KOSDAQ', preferred: { code: '111115', exchange: 'KOSDAQ' } },
};
const ctx = vm.createContext({ PECR_MARKET: { quotes }, finEsc: String });
vm.runInContext(`${src}\n;globalThis.api = { divLastYear, divPaymentsHtml, divYahoo };`, ctx);
const { divLastYear, divPaymentsHtml, divYahoo } = ctx.api;
const NOW = Date.parse('2026-12-26T06:00:00Z');
const sum = (l) => l.reduce((a, [, v]) => a + v, 0);

test('SK hynix: four payments add up to the published 22,625 won', () => {
    const l = divLastYear({ payments: [['2025-11-27', 375], ['2026-02-26', 1875], ['2026-05-28', 375], ['2026-08-28', 375], ['2026-11-27', 20000]] }, NOW);
    assert.equal(l.length, 4);
    assert.equal(sum(l), 22625);
});

test('a year-end payment that drifts a few days is not counted twice', () => {
    assert.equal(divLastYear({ payments: [['2025-12-29', 500], ['2026-12-24', 600]] }, NOW).length, 1);
    // 삼성전자: 2025-12-29 결산은 아직 12개월 안이고 겹치는 회차가 없다
    assert.equal(sum(divLastYear({ payments: [['2025-12-29', 566], ['2026-03-30', 372], ['2026-06-29', 374], ['2026-09-29', 4601]] }, NOW)), 5913);
});

test('table shows yield and money per payment and says when the annual figure differs', () => {
    const day = (n) => new Date(Date.now() - n * 86400000).toISOString().slice(0, 10);
    const args = { avg: 100, shares: 10, tax: 15, used: 3, money: (v) => `$${v.toFixed(2)}` };
    const html = divPaymentsHtml({ payments: [[day(200), 1], [day(20), 1]] }, args);
    for (const x of ['1.00%', '2.00%', '$10.00', '$8.50', '$20.00', '$17.00', '연 2회', '$3.00을 썼습니다']) assert.ok(html.includes(x), x);
    assert.ok(divPaymentsHtml({ payments: [] }, args).includes('없습니다'));
    assert.equal(divPaymentsHtml(null, args), '');
});

test('Yahoo symbols follow the exchange', () => {
    assert.equal(divYahoo({ stock_code: '000660' }, 'common'), '000660.KS');
    assert.equal(divYahoo({ stock_code: '111111' }, 'preferred'), '111115.KQ');
    assert.equal(divYahoo({ source: 'SEC', ticker: 'BRK-B' }, 'common'), 'BRK-B');
});
