// 자원 모니터 › 세계 화면의 점과 선 (window.ResourceMonitorWorld)
//
// Shading alone leaves nothing to press, so every world view also shows what is
// there: facilities and power plants as points (resource_monitor/points/, made by
// scripts/resource_monitor/world_points.py), loading ports with their sea lanes,
// and the straits of the supply-risk page. Pressing one opens it.
(() => {
    const DIR = '/public/data/resource_monitor/points';
    const FUEL = { coal: [148, 163, 184], gas: [56, 189, 248], oil: [251, 191, 36], multi: [192, 132, 252], byproduct: [244, 114, 182], other: [203, 213, 225] };
    const FUEL_KO = { coal: '석탄', gas: '가스', oil: '석유', multi: '여러 연료 겸용', byproduct: '제철 부생가스', other: '기타' };
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const files = new Map(); // key -> rows | null
    const pending = new Map();
    const keyOf = (c) => (['oil', 'gas', 'oil_gas'].includes(c) ? 'oil_gas' : c);
    const load = (c) => {
        const k = keyOf(c);
        if (!pending.has(k)) {
            pending.set(k, fetch(`${DIR}/${k}.json`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`points ${k} ${r.status}`); return r.json(); })
                .then((rows) => { files.set(k, rows); }).catch((e) => { console.error('[자원 모니터]', e); files.set(k, null); }));
        }
        return pending.get(k);
    };
    const ready = (c) => files.has(keyOf(c));

    // [id, name, iso3, lon, lat, type, fuel mark | MW]
    let cache = { key: '', rows: [] };
    const rowsFor = (c, keep, key) => {
        if (cache.key !== key || !cache.rows.length) {
            const mark = { oil: 'o', gas: 'g' }[c];
            // 원유·가스 counts fields; refineries have their own page.
            cache = { key, rows: (files.get(keyOf(c)) || []).filter((r) => (!mark || r[6].includes(mark)) && (c !== 'oil_gas' || r[5] !== 'oil_refinery') && keep(r[5])) };
        }
        return cache.rows;
    };
    const facilityLayer = (h, { commodity, type, keep, color, hover }) => {
        const data = rowsFor(commodity, keep, `${commodity}|${type}`);
        const r = data.length > 3000 ? 1.7 : data.length > 700 ? 2.3 : 3.4;
        return new h.ScatterplotLayer({
            id: 'resource-monitor-world', data, pickable: true, stroked: data.length <= 3000, filled: true, lineWidthUnits: 'pixels', getLineWidth: 0.6, getLineColor: [8, 13, 26, 255],
            // Metres, held between two pixel sizes: small on the whole world, larger as you zoom in.
            radiusUnits: 'meters', getRadius: (d) => (d[0] === hover ? 60000 : 9000), radiusMinPixels: r, radiusMaxPixels: 4.5,
            getPosition: (d) => [d[3], d[4]], getFillColor: (d) => [...color(d[5]), 255],
            updateTriggers: { getFillColor: [commodity, type, color(data[0]?.[5]).join()], getPosition: [commodity, type], getRadius: [hover] },
        });
    };
    const powerLayer = (h) => new h.ScatterplotLayer({
        id: 'resource-monitor-world', data: files.get('power') || [], pickable: true, stroked: false, filled: true,
        radiusUnits: 'pixels', getRadius: (d) => 1.3 + 4 * Math.sqrt(Math.min(d[6], 6000) / 6000), getPosition: (d) => [d[3], d[4]], getFillColor: (d) => [...(FUEL[d[5]] || FUEL.other), 210],
    });
    const laneLayer = (h, lanes, color = [51, 140, 237], alpha = 150) => new h.PathLayer({
        id: 'resource-monitor-lanes', data: lanes, pickable: true, getPath: (d) => d.path, getWidth: (d) => d.w, widthUnits: 'pixels', widthMinPixels: 1, capRounded: true, jointRounded: true,
        getColor: [...color, alpha], updateTriggers: { getColor: [color.join()] },
    });
    /** The eight straits of the risk page. `at`: corridor boxes of the lane model. */
    const straitLayer = (h, list, picked) => new h.ScatterplotLayer({
        id: 'resource-monitor-straits', data: list, pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
        getPosition: (d) => d.at, getRadius: (d) => (d.id === picked ? 10 : 7), getLineWidth: 2.5, getFillColor: (d) => (d.id === picked ? [56, 189, 248, 220] : [15, 23, 42, 230]),
        getLineColor: (d) => (d.slow ? [248, 113, 113, 255] : [125, 211, 252, 255]), updateTriggers: { getRadius: [picked], getFillColor: [picked] },
    });
    const pointOf = (info) => (info?.layer?.id === 'resource-monitor-world' ? info.object || null : null);
    const straitOf = (info) => (info?.layer?.id === 'resource-monitor-straits' ? info.object || null : null);
    const tooltip = (d, { power, typeKo, nameOf }) => `<div class="tooltip-title">${esc(d[1])}</div>
        <div class="tooltip-stat"><span>${power ? `${FUEL_KO[d[5]] || '화력'} 발전소` : esc(typeKo(d[5]))}</span><span>${esc(nameOf(d[2]))}</span></div>
        ${power && d[6] ? `<div class="tooltip-stat"><span>설비 용량</span><span>${d[6].toLocaleString('ko-KR')} MW</span></div>` : ''}<div class="tooltip-stat"><span>누르면 상세</span></div>`;
    const typesOn = () => [...new Set(cache.rows.map((r) => r[5]))];
    const fuelLegend = () => Object.keys(FUEL).filter((k) => (files.get('power') || []).some((r) => r[5] === k)).map((k) => `<span><i class="rm-dot" style="--c:rgb(${FUEL[k].join(',')})"></i>${FUEL_KO[k]}</span>`).join('');

    window.ResourceMonitorWorld = { load, ready, facilityLayer, powerLayer, laneLayer, straitLayer, pointOf, straitOf, tooltip, typesOn, fuelLegend, powerRows: () => files.get('power') || [], rowsFor: (c, type, keep) => rowsFor(c, keep, `${c}|${type}`) };
})();
