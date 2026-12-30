import { europeanVersions } from './versions.mjs';

const TTL = 21600; // 6 h. The upstream EU services are slow and change at most daily.

// One KV entry per known feed. TARIC answers are dated, so the key carries the day.
export function cacheKey(params, now = new Date()) {
  if (!params.has('feed')) return 'europe:v1:versions';
  const feed = params.get('feed');
  const day = now.toISOString().slice(0, 10);
  if (feed === 'recent') return 'europe:v1:recent:' + day;
  if (feed === 'cbam') return 'europe:v1:cbam';
  const code = params.get('code');
  if (feed === 'taric' && /^\d{10}$/.test(code)) return 'europe:v1:taric:' + code + ':' + day;
  return null;
}

// KV is an optimisation only: a cache failure must never hide a good upstream answer,
// and a failed upstream answer must never be stored.
export async function handleEuropePolicy(request, env, ctx, load = europeanVersions) {
  const key = request.method === 'GET' ? cacheKey(new URL(request.url).searchParams) : null;
  const kv = key && env?.API_CACHE;
  if (!kv) return load(request);
  const hit = await kv.get(key).catch(() => null);
  if (hit) {
    return new Response(hit, {
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'public, max-age=300', 'X-Cache': 'HIT' },
    });
  }
  const response = await load(request);
  if (response.status === 200) {
    const store = kv.put(key, await response.clone().text(), { expirationTtl: TTL }).catch(() => {});
    if (ctx?.waitUntil) ctx.waitUntil(store);
    else await store;
  }
  return response;
}
