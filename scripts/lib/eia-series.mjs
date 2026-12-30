// EIA v2 series fetch for the Worker's /api/macro?source=eia route.
//
// FRED republishes these EIA daily spot series unchanged. EIA rejected our key
// from both the Worker and GitHub Actions in 2026-12, which blanked WTI and
// Henry Hub, so spot prices fall back to FRED. The weekly stock series (SPR,
// Cushing) have no FRED counterpart here and still need a working EIA key.
const FRED_TWIN = new Map([
    ['RWTC', 'DCOILWTICO'],
    ['RBRTE', 'DCOILBRENTEU'],
    ['RNGWHHD', 'DHHNGSP'],
]);

const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Same rows in EIA's own response shape (newest first), so callers read either
// source alike; `response.source` says which one answered.
async function fromFred(seriesId, length, fredKey) {
    const fredId = FRED_TWIN.get(seriesId);
    if (!fredId || !fredKey) return null;
    try {
        // FRED keeps a "." row for market holidays; ask for spares to drop them.
        const res = await fetch(`https://api.stlouisfed.org/fred/series/observations?series_id=${fredId}&api_key=${fredKey}&file_type=json&sort_order=desc&limit=${length + 30}`);
        if (!res.ok) return null;
        const data = ((await res.json()).observations || [])
            .filter((o) => o.value !== '' && Number.isFinite(Number(o.value)))
            .slice(0, length)
            .map((o) => ({ period: o.date, series: seriesId, value: o.value }));
        return data.length ? { response: { source: `FRED ${fredId}`, data } } : null;
    } catch {
        return null;
    }
}

export async function fetchEiaSeries({ route, seriesId, frequency, length, eiaKey, fredKey, retryMs = 400 }) {
    const url = `https://api.eia.gov/v2/${route}?api_key=${eiaKey}&frequency=${frequency}&data[0]=value&facets[series][]=${encodeURIComponent(seriesId)}&sort[0][column]=period&sort[0][direction]=desc&offset=0&length=${length}`;
    let failure;
    // EIA occasionally bounces a request with a bare 5xx/network error that
    // succeeds a moment later, so retry once. A 4xx (rejected key) will not
    // change on retry.
    for (let attempt = 0; attempt < 2; attempt++) {
        if (attempt) await pause(retryMs);
        try {
            const res = await fetch(url);
            if (res.ok) return { ok: true, body: await res.json() };
            // Pass on EIA's reason code (API_KEY_INVALID, ...) but never its
            // free text, which could echo the request.
            const code = (await res.json().catch(() => null))?.error?.code;
            failure = { ok: false, status: res.status, statusText: /^[A-Z_]{1,40}$/.test(code) ? code : '' };
            if (res.status < 500) break;
        } catch {
            failure = { ok: false, status: 0, statusText: 'network error' };
        }
    }
    console.log(`[eia] ${seriesId} failed: ${failure.status} ${failure.statusText}`);
    const body = await fromFred(seriesId, length, fredKey);
    return body ? { ok: true, body } : failure;
}
