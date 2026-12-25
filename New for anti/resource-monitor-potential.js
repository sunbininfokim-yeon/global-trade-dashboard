// 자원 모니터 › 유망 지역 (window.ResourceMonitorPotential)
//
// Data: public/data/resource_prospective/ (scripts/resource_monitor/prospective.py):
// geological areas a survey judged able to hold a deposit, with what is already
// known there and a probability estimate of what is not yet found.
//
// The two never meet: `identified` and `undiscovered` have their own headings, and
// nothing is summed across areas, fractiles or countries. An estimate belongs to
// the whole area, not to one of the countries it crosses.
(() => {
    const DIR = '/public/data/resource_prospective';
    const KIND = { porphyry_copper: '반암 구리', sediment_hosted_copper: '퇴적암형 구리', petroleum: '석유·가스 평가 단위' };
    const GOOD = { copper: '구리', oil: '석유', gas: '가스', ngl: '천연가스액(NGL)' };
    const FIELD = { oil_field: '유전', gas_field: '가스전' };
    // One hue, dark to light, for the mean estimate. Edges per commodity, source units.
    const RAMP = [[76, 62, 128], [103, 84, 176], [136, 116, 214], [174, 158, 238], [214, 204, 252]];
    const EDGES = { copper: [2e6, 1e7, 3e7, 1e8], oil: [100, 500, 2000, 1e4], gas: [1000, 5000, 2e4, 1e5] };

    let index;  // undefined = loading, null = failed
    let pending = null;
    const files = new Map(); // key -> FeatureCollection | null
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const n = (v, d = 1) => v.toLocaleString('ko-KR', { maximumFractionDigits: v >= 100 ? 0 : d });
    const amount = (v, unit) => {
        if (v == null) return '—';
        if (unit === 't') return v >= 1e8 ? `${n(v / 1e8, 2)}억 톤` : v >= 1e4 ? `${n(v / 1e4)}만 톤` : `${n(v)}톤`;
        if (/^MMB/.test(unit)) return v >= 100 ? `${n(v / 100)}억 배럴` : `${n(v * 100)}만 배럴`;
        if (unit === 'BCFG') { const m = v * 0.0283168; return m >= 1000 ? `${n(m / 1000, 2)}조 m³` : `${n(m * 10)}억 m³`; }
        return `${n(v)} ${esc(unit)}`;
    };
    const get = (f) => fetch(`${DIR}/${f}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${f} ${r.status}`); return r.json(); });
    const layerOf = (c) => index?.layers.find((l) => l.commodities.includes(c));
    const size = (f) => {
        const b = [180, 90, -180, -90];
        const walk = (x) => { if (typeof x[0] === 'number') { b[0] = Math.min(b[0], x[0]); b[1] = Math.min(b[1], x[1]); b[2] = Math.max(b[2], x[0]); b[3] = Math.max(b[3], x[1]); } else x.forEach(walk); };
        walk(f.geometry.coordinates);
        return b;
    };
    const load = (c) => {
        pending = pending || get('index.json').then((d) => { index = d; }).catch((e) => { console.error('[Potential]', e); index = null; pending = null; });
        return pending.then(async () => {
            const l = layerOf(c);
            if (!l || files.has(l.key)) return;
            files.set(l.key, await get(l.file).then((d) => {
                for (const f of d.features) f.box = size(f);
                // Large areas first, so a small one on top of them can still be picked.
                d.features.sort((a, b) => (b.box[2] - b.box[0]) * (b.box[3] - b.box[1]) - (a.box[2] - a.box[0]) * (a.box[3] - a.box[1]));
                return d;
            }).catch((e) => { console.error('[Potential]', e); return null; }));
        });
    };
    const data = (c) => files.get(layerOf(c)?.key);
    const ready = (c) => index === null || (!!index && (!layerOf(c) || files.has(layerOf(c).key)));
    /** The estimate an area is coloured and ranked by. Gas comes in two parts that are not added. */
    const main = (f, c) => {
        const list = f.properties.undiscovered.filter((u) => u.commodity === c);
        return list.find((u) => u.field_type === 'gas_field') || list[0] || null;
    };
    const inCountry = (f, iso) => !iso || f.properties.iso3.includes(iso);
    const areas = (c, iso) => (data(c)?.features || []).filter((f) => inCountry(f, iso) && (c === 'copper' || !f.properties.undiscovered.length || main(f, c)));
    const colour = (f, c) => {
        const v = main(f, c)?.mean;
        return v == null ? null : RAMP[EDGES[c].filter((x) => v >= x).length];
    };
    const layers = (h, { commodity: c, iso, id }) => [new h.GeoJsonLayer({
        id: 'resource-monitor-potential', data: areas(c, iso), pickable: true, stroked: true, filled: true, autoHighlight: true, highlightColor: [255, 255, 255, 50],
        lineWidthUnits: 'pixels', getLineWidth: (f) => (f.id === id ? 2.5 : 0.8),
        getFillColor: (f) => { const k = colour(f, c); return k ? [...k, f.id === id ? 235 : 165] : [148, 163, 184, 28]; },
        getLineColor: (f) => (f.id === id ? [255, 255, 255, 255] : colour(f, c) ? [221, 214, 254, 150] : [148, 163, 184, 130]),
        updateTriggers: { getFillColor: [c, id], getLineColor: [c, id], getLineWidth: [id] },
    })];
    const areaOf = (info) => (info?.layer?.id === 'resource-monitor-potential' ? info.object : null);
    const find = (c, id) => (data(c)?.features || []).find((f) => f.id === id) || null;
    const tooltip = (f, c) => {
        const u = main(f, c);
        return `<div class="tooltip-title">${esc(f.properties.name)}</div><div class="tooltip-stat"><span>${KIND[f.properties.kind] || ''}</span><span>${f.properties.assessed_year || ''}</span></div>
            <div class="tooltip-stat"><span>미발견 ${GOOD[c]} 추정 평균</span><span>${u ? amount(u.mean, u.unit) : '평가값 없음'}</span></div>`;
    };
    const legendHtml = (c) => {
        const u = { copper: 't', oil: 'MMBO', gas: 'BCFG' }[c];
        const e = EDGES[c];
        return `<div class="rm-leg"><b>미발견 ${GOOD[c]} 추정 평균(구역 전체)</b>${RAMP.map((k, i) => `<span><i class="rm-sw" style="background:rgb(${k.join(',')})"></i>${i === 0 ? `${amount(e[0], u)} 미만` : `${amount(e[i - 1], u)}${i === 4 ? ' 이상' : '~'}`}</span>`).join('')}<span><i class="rm-sw rm-sw-empty"></i>평가값 없음</span></div>`;
    };

    const NOTE = '<p class="rm-status"><b>매장량이 아닙니다.</b> 지질 조건으로 볼 때 광상이 있을 수 있는 구역과, 아직 발견되지 않은 양의 확률 추정입니다. 캘 만한 경제성은 따지지 않았습니다. 구역이 없는 곳에 자원이 없다는 뜻도 아닙니다.</p>';
    const sourceHtml = (c) => {
        const l = layerOf(c);
        return l ? `<p class="rm-small rm-dim">출처 <a href="${esc(l.source.url)}" target="_blank" rel="noopener">${esc(l.source.title)}</a> · ${esc(l.source.publisher)} ${esc(l.source.date)} · 평가 ${esc(l.assessed)}년. ${esc(l.processing_ko || '')}</p>` : '';
    };
    const wait = '<p class="ec-empty">유망 구역을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    const listHtml = (c, iso, nameOf, limit) => {
        if (!ready(c)) return wait;
        if (!data(c)) return '<p class="ec-empty">유망 구역 자료를 불러오지 못했습니다.</p>';
        const all = areas(c, iso);
        const rows = all.map((f) => [f, main(f, c)]).sort((a, b) => (b[1]?.mean ?? -1) - (a[1]?.mean ?? -1));
        return `<p class="rm-summary">${iso ? `${esc(nameOf(iso))}에 걸친 ` : ''}<b>${GOOD[c]}</b> 유망 구역 <b>${rows.length}</b>곳</p>${NOTE}
            ${rows.length ? '' : `<p class="rm-small rm-dim">이 나라에 걸친 평가 구역이 없습니다. 평가 대상이 아니었을 수 있습니다.${c === 'copper' ? '' : ' 바다에만 있는 구역은 나라가 적혀 있지 않아 세계 지도에서만 보입니다.'}</p>`}
            <ol class="rm-rank">${rows.slice(0, limit).map(([f, u], i) => `<li><button type="button" class="ec-country" data-rm-zone="${esc(f.id)}"><span class="rm-rank-n">${i + 1}</span>
                <span class="ec-name">${esc(f.properties.name)}<br><span class="rm-dim">${f.properties.iso3.length ? f.properties.iso3.slice(0, 4).map((x) => esc(nameOf(x))).join(', ') + (f.properties.iso3.length > 4 ? ' 등' : '') : '해상'} · ${f.properties.assessed_year || '연도 미상'}</span></span>
                <span class="rm-count rm-count-pot">${u ? amount(u.mean, u.unit) : '평가 없음'}</span></button></li>`).join('')}</ol>
            ${rows.length > limit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${rows.length - limit}곳 남음)</button>` : ''}
            <p class="rm-small rm-dim">숫자는 미발견 추정량의 평균이고 구역 전체의 값입니다. 여러 나라에 걸친 구역은 나라별로 나누지 않습니다.${c === 'gas' ? ' 가스는 가스전에 있을 양 기준입니다.' : ''}</p>${sourceHtml(c)}`;
    };
    const estimate = (u) => {
        const lo = u.p95 != null ? ['p95', 95] : u.p90 != null ? ['p90', 90] : null;
        const hi = u.p5 != null ? ['p5', 5] : u.p10 != null ? ['p10', 10] : null;
        return `<div class="rm-kv"><span>${GOOD[u.commodity] || esc(u.commodity)}${u.field_type ? `<br><span class="rm-dim">${FIELD[u.field_type]}</span>` : ''}</span><span><b>평균 ${amount(u.mean, u.unit)}</b>
            ${lo && hi ? `<br><span class="rm-dim">${lo[1]}% 확률로 ${amount(u[lo[0]], u.unit)} 이상, ${hi[1]}% 확률로 ${amount(u[hi[0]], u.unit)} 이상</span>` : ''}</span></div>`;
    };
    const detailHtml = (f, c, nameOf) => {
        const p = f.properties;
        return `<div class="rm-detail"><p class="rm-type">유망 구역 · ${KIND[p.kind] || esc(p.kind)}</p><h3>${esc(p.name)}</h3>
            <h4>확인된 자원 <span class="rm-tag">이미 발견</span></h4>
            ${p.identified.length ? p.identified.map((x) => `<div class="rm-kv"><span>${GOOD[x.commodity] || esc(x.commodity)}</span><span><b>${amount(x.value, x.unit)}</b><br><span class="rm-dim">평가 당시 알려진 광상의 양</span></span></div>`).join('') : '<p class="rm-small rm-dim">원문에 값이 없습니다(0이 아님).</p>'}
            <h4>미발견 추정량 <span class="rm-tag rm-tag-pot">확률 추정</span></h4>
            ${p.undiscovered.length ? p.undiscovered.map(estimate).join('') : `<p class="rm-small rm-dim">평가값이 없습니다.${p.not_assessed ? ` ${esc(p.not_assessed)}` : ''}</p>`}
            <p class="rm-small rm-dim">두 값은 뜻이 달라 더하지 않습니다.${p.undiscovered.some((u) => u.field_type) ? ' 유전과 가스전의 양도 더하지 않고 나란히 적었습니다.' : ''}</p>${NOTE}
            <div class="rm-kv"><span>평가 연도</span><span>${p.assessed_year || '원문에 없음'}</span></div>
            <div class="rm-kv"><span>걸친 나라</span><span>${p.iso3.length ? p.iso3.map((x) => `<button type="button" class="rm-link" data-rm-iso="${x}">${esc(nameOf(x))}</button>`).join(', ') : '해상(원문에 나라 표시 없음)'}</span></div>
            <p class="rm-small rm-src">출처: <a href="${esc(p.source_url)}" target="_blank" rel="noopener">구역 보고서</a></p>${sourceHtml(c)}</div>`;
    };
    window.ResourceMonitorPotential = { load, ready, layers, areaOf, find, tooltip, legendHtml, listHtml, detailHtml, bounds: (f) => [[f.box[0], Math.max(-80, f.box[1])], [f.box[2], Math.min(80, f.box[3])]] };
})();
