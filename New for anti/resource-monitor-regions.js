// 자원 모니터 › 지역별 묶음 (window.ResourceMonitorRegions)
//
// Groups a country's facilities by province: the point against the outlines of
// resource-monitor-provinces.js. The sources' own region names are not used --
// they are missing for many mines and spelled more than one way.
// Counts only. Output years and bases differ by facility, so nothing is summed.
(() => {
    const R = window.ResourceMonitorProvinces;
    // Countries with the grouped view. Any country with outlines works; add its ISO3.
    const ON = new Set(['RUS', 'USA', 'CHN', 'CAN', 'IND', 'ZAF']);
    const OUT = '__out'; // has a point, inside no province (mostly offshore)
    const NONE = '__none'; // no coordinates
    const BINS = [1, 5, 20, 50, 100];
    // Dark enough for the facility points on top: coal is grey and steel is light blue.
    const FILL = [[30, 46, 74, 230], [30, 58, 104, 230], [31, 70, 134, 230], [34, 84, 164, 230], [42, 102, 196, 230]];
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const num = (n) => n.toLocaleString('ko-KR');

    const enabled = (iso) => ON.has(iso) && !!R && (R.ready(iso) || !R.settled(iso));
    const ready = (iso) => ON.has(iso) && !!R && R.ready(iso);

    const boxes = new Map(); // iso -> [{ code, geometry, box }]
    const provinces = (iso) => {
        if (!boxes.has(iso)) {
            boxes.set(iso, R.features(iso).map(({ geometry, properties }) => {
                const box = [Infinity, Infinity, -Infinity, -Infinity];
                for (const [ring] of geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates) for (const [x, y] of ring) {
                    if (x < box[0]) box[0] = x; if (y < box[1]) box[1] = y; if (x > box[2]) box[2] = x; if (y > box[3]) box[3] = y;
                }
                return { code: properties.code || properties.name, properties, geometry, box };
            }));
        }
        return boxes.get(iso);
    };
    const found = new Map(); // `iso|facility id` -> code
    const codeOf = (iso, f, drawable) => {
        if (!drawable) return NONE;
        const key = `${iso}|${f.id}`;
        if (!found.has(key)) {
            const { lon, lat } = f.location;
            const p = provinces(iso).find((x) => lon >= x.box[0] && lon <= x.box[2] && lat >= x.box[1] && lat <= x.box[3] && R.contains(x.geometry, lon, lat));
            found.set(key, p ? p.code : OUT);
        }
        return found.get(key);
    };
    const label = (iso, code) => {
        if (code === OUT) return '도·주 경계 밖(주로 해상)';
        if (code === NONE) return '좌표 없음';
        const p = provinces(iso).find((x) => x.code === code);
        return p ? R.label(p.properties) : code;
    };

    /** code -> { n, live, types }, over the facilities given. */
    const groups = (iso, list, isDrawable) => {
        const out = new Map();
        for (const f of list) {
            const code = codeOf(iso, f, isDrawable(f));
            const g = out.get(code) || { code, n: 0, live: 0, types: {} };
            g.n += 1;
            if (f.status === 'operating') g.live += 1;
            g.types[f.facility_type] = (g.types[f.facility_type] || 0) + 1;
            out.set(code, g);
        }
        return out;
    };

    const isProvince = (code) => code !== OUT && code !== NONE;
    const listHtml = (iso, by, typeKo) => {
        const rows = [...by.values()].sort((a, b) => (isProvince(b.code) - isProvince(a.code)) || b.n - a.n || label(iso, a.code).localeCompare(label(iso, b.code)));
        const max = Math.max(1, ...rows.map((g) => g.n));
        return `<p class="rm-small">시설이 있는 지역 <b>${num(rows.filter((g) => isProvince(g.code)).length)}</b>곳 <span class="rm-dim">· 지역을 누르면 그곳의 시설이 나옵니다. 생산량은 시설마다 연도와 기준이 달라 합치지 않습니다.</span></p>
            <ul class="rm-regions">${rows.map((g) => `<li><button type="button" class="rm-region" data-rm-region="${esc(g.code)}">
                <span class="rm-region-h"><b>${esc(label(iso, g.code))}</b><span class="rm-count">${num(g.n)}곳</span></span>
                <span class="rm-region-bar" aria-hidden="true"><i style="width:${(100 * g.live / max).toFixed(1)}%"></i><i class="is-rest" style="width:${(100 * (g.n - g.live) / max).toFixed(1)}%"></i></span>
                <span class="rm-fac-sub">가동 ${num(g.live)}${g.n > g.live ? ` · 그 밖 ${num(g.n - g.live)}` : ''}${Object.keys(g.types).length > 1 ? ` · ${Object.entries(g.types).sort((a, b) => b[1] - a[1]).map(([t, n]) => `${esc(typeKo(t))} ${num(n)}`).join(', ')}` : ''}</span>
            </button></li>`).join('')}</ul>`;
    };

    const binOf = (n) => BINS.filter((b) => n >= b).length - 1;
    const layer = (h, iso, by, picked) => new h.GeoJsonLayer({
        id: 'resource-monitor-regions', data: R.features(iso), pickable: false, stroked: true, filled: true,
        lineWidthUnits: 'pixels', lineWidthMinPixels: 0,
        getFillColor: (f) => { const n = by.get(f.properties.code || f.properties.name)?.n; return !picked && n ? FILL[binOf(n)] : [0, 0, 0, 0]; },
        getLineColor: [186, 230, 253, 255],
        getLineWidth: (f) => (picked && (f.properties.code || f.properties.name) === picked ? 2 : 0),
        updateTriggers: { getFillColor: [picked, [...by].map(([k, g]) => `${k}${g.n}`).join()], getLineWidth: [picked] },
    });
    const legendHtml = () => `<b>지역별 시설 수</b>${BINS.map((b, i) => `<span><i class="rm-sw" style="background:rgba(${FILL[i].slice(0, 3).join(',')},.95)"></i>${b}${BINS[i + 1] ? `–${BINS[i + 1] - 1}` : '+'}</span>`).join('')}`;
    const tooltip = (iso, info, by) => {
        const p = info.object.properties;
        const g = by.get(p.code || p.name);
        return `<div class="tooltip-title">${esc(R.label(p))}</div>${g
            ? `<div class="tooltip-stat"><span>시설</span><span>${num(g.n)}곳</span></div><div class="tooltip-stat"><span>가동</span><span>${num(g.live)}곳</span></div>`
            : '<div class="tooltip-stat"><span>조건에 맞는 시설 기록 없음</span></div>'}`;
    };

    window.ResourceMonitorRegions = { enabled, ready, codeOf, label, groups, isProvince, listHtml, layer, legendHtml, tooltip };
})();
