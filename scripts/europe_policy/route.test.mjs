import test from 'node:test';
import assert from 'node:assert/strict';
import { updates } from './updates.mjs';
import { cacheKey, handleEuropePolicy } from './route.mjs';

const request = (query = '', init) => new Request('https://x.test/api/europe/law-versions' + query, init);
function memory() {
  const map = new Map();
  return { map, get: async key => map.get(key) ?? null, put: async (key, value) => { map.set(key, value); } };
}

test('a successful answer is fetched once, then served from KV', async () => {
  const env = { API_CACHE: memory() };
  let calls = 0;
  const load = async () => { calls++; return Response.json({ versions: { a: 1 } }); };
  for (let i = 0; i < 2; i++) {
    const response = await handleEuropePolicy(request(), env, undefined, load);
    assert.deepEqual(await response.json(), { versions: { a: 1 } });
  }
  assert.equal(calls, 1);
});

test('failures and unknown feeds are never stored', async () => {
  const env = { API_CACHE: memory() };
  await handleEuropePolicy(request('?feed=cbam'), env, undefined, async () => Response.json({}, { status: 503 }));
  await handleEuropePolicy(request('?feed=other'), env, undefined, async () => Response.json({}));
  await handleEuropePolicy(request('', { method: 'POST' }), env, undefined, async () => Response.json({}));
  assert.equal(env.API_CACHE.map.size, 0);
});

test('a broken cache does not break the lookup', async () => {
  const fail = async () => { throw Error('KV down'); };
  const response = await handleEuropePolicy(request(), { API_CACHE: { get: fail, put: fail } }, undefined,
    async () => Response.json({ ok: true }));
  assert.deepEqual(await response.json(), { ok: true });
});

test('TARIC answers are separated by code and day', () => {
  const key = (code, day) => cacheKey(new URLSearchParams({ feed: 'taric', code }), new Date(day));
  assert.notEqual(key('2701110000', '2026-12-26'), key('2701110000', '2026-12-27'));
  assert.notEqual(key('2701110000', '2026-12-26'), key('7601100000', '2026-12-26'));
  assert.equal(key('../x', '2026-12-26'), null);
});

// Cloudflare throws on redirect: 'error', which Node accepts, so check the option itself.
test('upstream requests use a redirect mode that Workers support, and a redirect is a failure', async () => {
  const modes = [];
  const response = await updates(new URLSearchParams({ feed: 'cbam' }), async (url, init) => {
    modes.push(init.redirect);
    return new Response(null, { status: 302, headers: { Location: 'https://elsewhere.test/' } });
  });
  assert.deepEqual(modes, ['manual']);
  assert.equal(response.status, 503);
});
