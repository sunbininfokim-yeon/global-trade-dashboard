// 자원 모니터 › 도 경계 레이어 (window.ResourceMonitorProvinces)
//
// Data: public/data/resource_provinces/ (scripts/resource_monitor/provinces.py,
// Natural Earth, public domain). Country view only. Only internal borders are
// drawn; the polygons are there for the name and for counting the points shown.
(() => {
    const DIR = '/public/data/resource_provinces';
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    // Natural Earth gives two Russian regions the same Korean name, and Shaanxi and Shanxi too;
    // few people know the Kuzbass as 케메로보. It has the codes of Moscow city and oblast
    // the wrong way round (the oblast is the large one). The Canadian territories were cut short.
    const NAME = {
        'RU-ALT': '알타이 지방', 'RU-MOW': '모스크바주', 'RU-MOS': '모스크바시', 'RU-KEM': '케메로보(쿠즈바스)',
        'CN-SN': '산시성(섬서)', 'CN-SX': '산시성(산서)', 'CN-X01~': '파라셀 군도',
        'CA-YT': '유콘 준주', 'CA-NT': '노스웨스트 준주', 'CA-NU': '누나부트 준주', 'CA-NL': '뉴펀들랜드 래브라도',
        'US-WA': '워싱턴주', 'PE-LIM': '리마',
        'UZ-TK': '타슈켄트시', 'UZ-TO': '타슈켄트주', 'HU-VM': '베스프렘시', 'HU-VE': '베스프렘주', 'AZ-LA': '랜캐란시', 'AZ-LAN': '랜캐란구', 'AE-X01~': '중립 지대 1', 'AE-X02~': '중립 지대 2',
    };
    const base = (p) => NAME[p.code] || p.name_ko || p.name;
    const label = (p) => p.label || base(p);
    // Two regions of a country with one Korean name (Lima city and province) show the English name too.
    const setLabels = (features) => {
        const by = new Map();
        for (const { properties: p } of features) by.set(base(p), (by.get(base(p)) || new Set()).add(p.code || p.name));
        for (const { properties: p } of features) p.label = by.get(base(p)).size > 1 ? `${base(p)} (${p.name})` : base(p);
    };
    let index = null;
    const cache = new Map(); // iso -> data | null once settled
    const pending = new Map();

    const get = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(`${r.status} ${url}`); return r.json(); });
    const load = (iso) => {
        if (!pending.has(iso)) {
            index = index || get(`${DIR}/index.json`).then((list) => new Set(list));
            pending.set(iso, index.then((has) => (has.has(iso) ? get(`${DIR}/${iso}.json`) : null))
                // The country outline still shows without this layer.
                .catch((err) => { console.warn('[자원 모니터] 도 경계를 불러오지 못했습니다', err); return null; })
                .then((d) => { if (d) setLabels(d.features); cache.set(iso, d); return d; }));
        }
        return pending.get(iso);
    };
    const ready = (iso) => !!cache.get(iso);
    const settled = (iso) => cache.has(iso);
    const features = (iso) => cache.get(iso)?.features || [];

    const inRing = (x, y, ring) => {
        let hit = false;
        for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
            const [xi, yi] = ring[i]; const [xj, yj] = ring[j];
            if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
        }
        return hit;
    };
    const contains = (geometry, x, y) => (geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.type === 'MultiPolygon' ? geometry.coordinates : [])
        .some((rings) => inRing(x, y, rings[0]) && !rings.slice(1).some((hole) => inRing(x, y, hole)));

    const layers = (h, { iso, onReady }) => {
        const d = cache.get(iso);
        if (!d) { if (!cache.has(iso)) load(iso).then((x) => { if (x) onReady(); }); return []; }
        const out = [new h.GeoJsonLayer({
            id: 'resource-monitor-provinces', data: d.features, pickable: true, stroked: false, filled: true,
            getFillColor: [148, 163, 184, 1], autoHighlight: true, highlightColor: [125, 211, 252, 34],
        })];
        if (d.lines) out.push(new h.GeoJsonLayer({
            id: 'resource-monitor-province-lines', data: d.lines, pickable: false, stroked: true, filled: false,
            lineWidthUnits: 'pixels', getLineWidth: 1, lineWidthMinPixels: 1, getLineColor: [148, 197, 233, 120],
        }));
        return out;
    };
    const isLayer = (info) => info?.layer?.id === 'resource-monitor-provinces' && !!info.object?.properties;
    // facilities = the points on the map now, or null when the map shows something else.
    const tooltip = (info, facilities) => {
        const { name } = info.object.properties;
        const ko = label(info.object.properties);
        const n = facilities && facilities.filter((f) => contains(info.object.geometry, f.location.lon, f.location.lat)).length;
        return `<div class="tooltip-title">${esc(ko || name)}</div>${ko && name && ko !== name ? `<div class="tooltip-stat"><span>${esc(name)}</span></div>` : ''}${
            facilities ? `<div class="tooltip-stat"><span>지도에 표시된 시설</span><span>${n.toLocaleString('ko-KR')}곳</span></div>` : ''}`;
    };
    window.ResourceMonitorProvinces = { load, ready, settled, features, label, layers, isLayer, tooltip, contains };
})();
