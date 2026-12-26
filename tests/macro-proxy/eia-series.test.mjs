// Run: node --test tests/macro-proxy/*.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchEiaSeries } from '../../scripts/lib/eia-series.mjs';

const json = (body, status = 200) => new Response(JSON.stringify(body), { status });
const badKey = () => json({ error: { code: 'API_KEY_INVALID', message: 'EIA_SECRET' } }, 403);
const fredRows = () => json({ observations: [
    { date: '2026-12-22', value: '2.7' }, { date: '2026-12-21', value: '.' },
    { date: '2026-12-18', value: '3.22' }, { date: '2026-12-17', value: '3.26' }] });

async function run(seriesId, eia, fred) {
    const calls = [];
    const real = globalThis.fetch;
    globalThis.fetch = async (url) => {
        const host = new URL(url).hostname;
        calls.push(host);
        return host === 'api.eia.gov' ? eia() : fred();
    };
    try {
        const result = await fetchEiaSeries({ route: 'r/', seriesId, frequency: 'daily', length: 2,
            eiaKey: 'EIA_SECRET', fredKey: 'FRED_SECRET', retryMs: 1 });
        return { result, calls };
    } finally { globalThis.fetch = real; }
}

test('EIA answer is used when it works', async () => {
    const { result, calls } = await run('RNGWHHD', () => json({ response: { data: [{ value: '1' }] } }), fredRows);
    assert.deepEqual(calls, ['api.eia.gov']);
    assert.equal(result.body.response.data[0].value, '1');
});

test('rejected key falls back to FRED without retrying, in EIA shape', async () => {
    const { result, calls } = await run('RNGWHHD', badKey, fredRows);
    assert.deepEqual(calls, ['api.eia.gov', 'api.stlouisfed.org']);
    assert.deepEqual(result.body.response.data.map((d) => [d.period, d.value]),
        [['2026-12-22', '2.7'], ['2026-12-18', '3.22']]);
});

test('5xx is retried once before falling back', async () => {
    const { result, calls } = await run('RWTC', () => json({}, 502), fredRows);
    assert.deepEqual(calls, ['api.eia.gov', 'api.eia.gov', 'api.stlouisfed.org']);
    assert.equal(result.ok, true);
});

test('series with no FRED twin reports the reason, never the key', async () => {
    const { result, calls } = await run('WCSSTUS1', badKey, fredRows);
    assert.deepEqual(calls, ['api.eia.gov']);
    assert.deepEqual(result, { ok: false, status: 403, statusText: 'API_KEY_INVALID' });
});

test('both sources down stays a failure', async () => {
    const { result } = await run('RNGWHHD', badKey, () => json({}, 500));
    assert.equal(result.ok, false);
});
