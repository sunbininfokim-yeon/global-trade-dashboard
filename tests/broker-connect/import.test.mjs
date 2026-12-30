// Run: node --test tests/broker-connect/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = (f) => readFileSync(new URL(`../../New for anti/${f}`, import.meta.url), 'utf8');
const REG = [
    { id: 'eq:kr:005930', yahoo: '005930.KS', asset_class: 'equity' },
    { id: 'syn', yahoo: 'KO', synthetic_leverage: true, leverage_factor: 2, leveraged: true },
];
const load = (spots = {}, positions = []) => {
    const state = { pf: { positions } };
    const ctx = vm.createContext({ PF_REGISTRY: REG, PF_MAX: 20, finEsc: (s) => String(s).replace(/</g, '&lt;'),
        pfLoad: () => state.pf, pfBlank: () => ({ positions: [] }), pfSave: (p) => { state.pf = p; },
        pfSpot: async (s) => { if (!spots[s]) throw new Error('none'); return spots[s]; },
        divpStr: (v) => (Number.isFinite(v) ? String(v) : ''), DIV_TAX: { KRW: 15.4, USD: 15 } });
    vm.runInContext(`${read('broker-holdings.js')}\n;globalThis.api = { brkParse, brkResolve, brkMerge, brkImport, brkRowHtml, brkToDividend };`, ctx);
    return { ...ctx.api, state };
};
const plain = (x) => JSON.parse(JSON.stringify(x));
const krw = (price) => ({ price, fx: 1, currency: 'KRW' });
const h = (market, code, currency, quantity, avg_price, last_price = null) => ({ market, code, name: code, currency, quantity, avg_price, last_price });
const file = (brokers, failed = []) => ({ text: async () => JSON.stringify({ format: 'chokepoint-broker-holdings', version: 1, fetched_at: '2026-12-26T01:00:00+00:00', failed,
    brokers: brokers.map(([id, holdings]) => ({ id, label: id, paper: false, scope: 's', holdings })) }) });

test('KOSDAQ listing is chosen by price, and a wrong-suffix quote is refused', async () => {
    const a = load({ '035900.KS': krw(520000), '035900.KQ': krw(70500) });
    const row = { market: 'KR', code: '035900', currency: 'KRW', last: 70000 };
    assert.equal((await a.brkResolve(row)).symbol, '035900.KQ');
    assert.equal(await a.brkResolve({ ...row, last: 1000 }), null);
    assert.equal(await a.brkResolve({ ...row, last: null }), null);
});

test('symbols: BRK.B, Hong Kong padding, and synthetic registry rows are not matched', async () => {
    const usd = (price) => ({ price, fx: 1400, currency: 'USD' });
    const a = load({ 'BRK-B': usd(500), KO: usd(70), '0700.HK': { price: 400, fx: 180, currency: 'HKD' } });
    assert.equal((await a.brkResolve({ market: 'US', code: 'BRK/B', currency: 'USD' })).symbol, 'BRK-B');
    assert.equal((await a.brkResolve({ market: 'HK', code: '00700', currency: 'HKD' })).symbol, '0700.HK');
    assert.equal((await a.brkResolve({ market: 'US', code: 'KO', currency: 'USD' })).known, null);
});

test('two brokers merge; re-import replaces only that broker; manual rows stay', async () => {
    const manual = { id: 'x', side: 'long', mode: 'value', value: 1000, inst: { name_ko: '금', yahoo: 'GC=F' } };
    const a = load({ '005930.KS': krw(72000), KO: { price: 70, fx: 1400, currency: 'USD' } }, [manual]);
    await a.brkImport(file([['toss', [h('KR', '005930', 'KRW', '10', '60000', '72000')]], ['kis', [h('KR', '005930', 'KRW', '30', '80000', '72000'), h('US', 'KO', 'USD', '5', '60.5', '70')]]]), () => {});
    let sam = a.state.pf.positions.find((p) => p.brokerKey === 'KR:005930');
    assert.deepEqual([sam.shares, sam.avgLocal, sam.price * sam.shares], [40, 75000, 2880000]);

    // 토스에서 전량 매도, 한투는 조회 실패 -> 한투 수량은 남는다
    const r = await a.brkImport(file([['toss', []]], [{ label: 'kis', error: '연결 실패' }]), () => {});
    sam = a.state.pf.positions.find((p) => p.brokerKey === 'KR:005930');
    assert.deepEqual([sam.shares, sam.avgLocal], [30, 80000]);
    assert.match(r.notes[0], /이전 값을 그대로/);

    const s = await a.brkImport(file([['kis', []]]), () => {});
    assert.deepEqual(plain(a.state.pf.positions), [manual]);
    assert.match(s.status, /2종목 삭제/);
});

test('a quote outage on re-import keeps the row with the new share count', async () => {
    const first = load({ '005930.KS': krw(72000) });
    await first.brkImport(file([['toss', [h('KR', '005930', 'KRW', '10', '60000', '72000')]]]), () => {});
    const down = load({}, plain(first.state.pf.positions));
    await down.brkImport(file([['toss', [h('KR', '005930', 'KRW', '12', '61000', '73000')]]]), () => {});
    const p = down.state.pf.positions[0];
    assert.deepEqual([p.shares, p.price, p.inst.yahoo], [12, 73000, '005930.KS']);
});

test('cap keeps the largest holdings and names the rest; overlap with a manual row is flagged', () => {
    const a = load();
    const hs = [1, 2, 3].map((n) => ({ key: `US:${n}`, market: 'US', code: String(n), name: `n${n}`, currency: 'USD', quantity: n, avg: 1, last: 10 }));
    const resolved = new Map(hs.map((x) => [x.key, { symbol: x.code, spot: { price: 10, fx: 1 }, known: null }]));
    const r = a.brkMerge([{ id: 'm', inst: { yahoo: '3' } }], { day: 'd', brokers: [{ id: 'b', label: 'B', holdings: hs }] }, resolved, 3);
    assert.deepEqual([...r.positions].map((p) => p.id), ['m', 'broker:US:3', 'broker:US:2']);
    assert.equal(r.notes.length, 2);
});

test('foreign P&L is in trading currency; names are escaped; bad files are refused', () => {
    const a = load();
    const html = a.brkRowHtml({ inst: { currency: 'USD' }, price: 110, avgLocal: 100, shares: 2, lots: { b: { label: '<b>', shares: 2 } } });
    assert.match(html, /\+20 USD \(\+10\.0%, 환율 변동 제외\)/);
    assert.ok(!html.includes('<b>'));
    assert.throws(() => a.brkParse('{}'), /잔고 파일이 아닙니다/);
    assert.throws(() => a.brkParse(JSON.stringify({ format: 'chokepoint-broker-holdings', version: 1, brokers: [{ label: 'T', holdings: [h('KR', '1', 'KRW', 'abc', '1')] }] })), /읽을 수 없는/);
});

test('dividend hand-off updates cost and shares but keeps an edited dividend and tax', async () => {
    const lots = { t: { shares: 3, avg: 60 } };
    const a = load({}, [{ lots, shares: 3, avgLocal: 60, inst: { name_ko: '코카콜라', yahoo: 'KO', currency: 'USD' } }, { lots, shares: 7, avgLocal: 65000, inst: { name_ko: '삼성전자', yahoo: '005930.KS', currency: 'KRW' } }]);
    const items = [{ yahoo: '005930', avg: '1', shares: '1', dps: '999', tax: '9' }];
    const r = await a.brkToDividend(items, 20, async () => ({ cur: 'USD', price: 70, dps: 2.04 }), () => {});
    assert.equal(r.count, 2);
    assert.deepEqual(items[0], { yahoo: '005930', avg: '65000', shares: '7', dps: '999', tax: '9' });
    assert.deepEqual([items[1].avg, items[1].shares, items[1].dps, items[1].tax], ['60', '3', '2.04', '15']);
});
