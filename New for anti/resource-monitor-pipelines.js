// 자원 모니터 › 파이프라인 레이어 (window.ResourceMonitorPipes)
//
// Data: public/data/pipelines/ (scripts/pipelines/build_pipelines.py, from GEM
// GGIT/GOIT). routes_v1.json = the lines on the map; countries/<ISO3>.json =
// every pipeline row for one country, list only.
//
// The lines are schematic: a few places joined up by us, because GEM's
// workbook has no geometry. The panel, tooltip and legend all say so. Capacity
// is nameplate, never presented as flow.
(() => {
    const DIR = '/public/data/pipelines';
    const FUEL = { gas: { ko: '가스', color: [56, 189, 248] }, oil: { ko: '원유', color: [251, 191, 36] }, ngl: { ko: 'NGL', color: [163, 230, 53] } };
    const STATUS = { operating: '가동', construction: '건설 중', proposed: '계획', idle: '유휴', mothballed: '가동 중단(보존)', retired: '폐쇄', mixed: '구간마다 다름' };
    const SOLID = new Set(['operating', 'mixed']);
    const PAGE = 40;
    const RISK = [248, 113, 113];

    let data = null;
    let pending = null;
    const lists = new Map(); // iso -> rows | null (failed)
    let legs = [];
    let risks = [];

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (n, d = 1) => Number(n).toLocaleString('ko-KR', { maximumFractionDigits: d });
    const get = (p) => fetch(`${DIR}/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });

    const load = () => {
        pending = pending || get('routes_v1.json').then((d) => {
            data = d;
            legs = d.routes.flatMap((route) => route.legs.map((leg) => ({ route, sea: leg.sea, path: leg.path })));
            risks = d.routes.flatMap((route) => (route.risks || []).map((risk) => ({ route, risk })));
            return d;
        }).catch((e) => { console.error('[Pipelines]', e); pending = null; return null; });
        return pending;
    };
    const loadCountry = (iso) => {
        if (lists.has(iso)) return Promise.resolve(lists.get(iso));
        if (!data?.country_counts?.[iso]) return Promise.resolve(null);
        return get(`countries/${iso}.json`).then((rows) => { lists.set(iso, rows); return rows; })
            .catch((e) => { console.error('[Pipelines]', e); return null; });
    };

    const applies = (commodity) => commodity === 'oil_gas' || commodity === 'oil' || commodity === 'gas';
    const fits = (fuel, commodity) => commodity === 'oil_gas' || (commodity === 'gas' ? fuel === 'gas' : fuel !== 'gas');
    const routesFor = (commodity, iso) => (data?.routes || []).filter((r) => fits(r.fuel, commodity) && (!iso || r.countries.includes(iso)));
    const find = (key) => data?.routes.find((r) => r.key === key) || null;

    const width = (r) => (r.boed ? 1.6 + 5 * Math.sqrt(Math.min(r.boed, 5e6) / 5e6) : 1.6);
    const bounds = (r) => {
        const pts = r.legs.flatMap((l) => l.path);
        const xs = pts.map((p) => p[0]);
        const ys = pts.map((p) => p[1]);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 1], [Math.max(...xs) + 1, Math.max(...ys) + 1]];
    };

    // ---- map ------------------------------------------------------------
    const layers = (h, { commodity, iso, key }) => {
        if (!data || !applies(commodity)) return [];
        const rows = legs.filter((l) => fits(l.route.fuel, commodity));
        const near = (r) => (key ? r.key === key : !iso || r.countries.includes(iso));
        const trig = [commodity, iso, key];
        const dash = window.deck?.PathStyleExtension;
        const common = {
            getPath: (d) => d.path, widthUnits: 'pixels', capRounded: true, jointRounded: true,
        };
        const marks = risks.filter((x) => fits(x.route.fuel, commodity) && near(x.route));
        return [
            // Pale casing under the sea legs; also a wider thing to tap.
            new h.PathLayer({
                ...common, id: 'resource-monitor-pipes-sea', data: rows.filter((d) => d.sea), pickable: false,
                getWidth: (d) => width(d.route) + 3.5, getColor: (d) => [226, 232, 240, near(d.route) ? 95 : 18], updateTriggers: { getColor: trig },
            }),
            new h.PathLayer({
                ...common, id: 'resource-monitor-pipes', data: rows, pickable: true,
                getWidth: (d) => width(d.route) + (d.route.key === key ? 1.5 : 0),
                getColor: (d) => [...FUEL[d.route.fuel].color, near(d.route) ? (SOLID.has(d.route.status) ? 235 : 200) : 45],
                ...(dash ? { extensions: [new dash({ dash: true })], getDashArray: (d) => (SOLID.has(d.route.status) ? [0, 0] : [3, 2.5]), dashJustified: true } : {}),
                updateTriggers: { getColor: trig, getWidth: trig },
            }),
            ...(marks.length ? [new h.ScatterplotLayer({
                id: 'resource-monitor-pipe-risks', data: marks, pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
                getPosition: (d) => d.risk.at, getRadius: 6, getFillColor: [15, 23, 42, 220], getLineColor: [...RISK, 255], getLineWidth: 2.5,
            })] : []),
        ];
    };
    const routeOf = (info) => (['resource-monitor-pipes', 'resource-monitor-pipe-risks'].includes(info?.layer?.id) ? info.object?.route || null : null);

    // ---- text -----------------------------------------------------------
    /** Nameplate capacity in the unit people use for that fuel. */
    const capText = (r) => {
        if (r.capacity_review) return '원본 값 확인 필요';
        if (r.fuel === 'gas') return r.bcm != null ? `연 ${fmt(r.bcm)} bcm` : '용량 미확보';
        return r.boed ? `하루 ${fmt(r.boed / 1e4, 0)}만 배럴` : '용량 미확보';
    };
    const tooltip = (info) => {
        const r = routeOf(info);
        const risk = info.object.risk;
        return `<div class="tooltip-title">${esc(r.name_ko)}</div>
            <div class="tooltip-stat"><span>${FUEL[r.fuel].ko} · ${STATUS[r.status]}</span><span>용량 ${capText(r)}</span></div>
            <div class="tooltip-stat"><span>${risk ? `사건 ${esc(risk.date)}` : info.object.sea ? '해저 구간' : '육상 구간'}</span><span>개략 경로</span></div>`;
    };
    const row = (r, on) => `<li><button type="button" class="rm-fac${on ? ' is-on' : ''}" data-rm-pipe="${esc(r.key)}">
        <i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i>
        <span class="rm-fac-main"><span class="rm-fac-name">${esc(r.name_ko)}</span><span class="rm-fac-sub">${STATUS[r.status]} · ${capText(r)}${r.has_sea ? ' · 해저' : ''}</span></span>
        ${r.risks ? '<span class="rm-badge">사건 기록</span>' : ''}</button></li>`;
    const byCapacity = (a, b) => (b.boed || 0) - (a.boed || 0);
    const NOTE = '<p class="rm-small rm-dim">선은 주요 경유지를 이은 <b>개략 경로</b>입니다. 실제 매설 위치가 아닙니다. 용량은 설비 용량이며 실제 수송량이 아닙니다.</p>';
    const toggle = (show) => `<label class="rm-toggle"><input type="checkbox" data-rm-pipes ${show ? 'checked' : ''}> 지도에 파이프라인 표시</label>`;
    const cites = () => `<details class="rm-sources"><summary>파이프라인 출처·라이선스</summary><ul class="rm-cites">
        ${Object.values(data.sources).map((s) => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> · ${esc(s.release)} · <a href="${esc(s.license_url)}" target="_blank" rel="noopener">${esc(s.license)}</a><span class="rm-cite-text">${esc(s.citation)}</span></li>`).join('')}
        <li>경유지 좌표: <a href="${esc(data.places_source.url)}" target="_blank" rel="noopener">GeoNames</a> · ${esc(data.places_source.license)}. 바다 구간과 일부 지점은 직접 찍었습니다.</li></ul>
        <p class="rm-small rm-dim">가공: ${esc(data.changes_ko)}</p></details>`;

    const worldHtml = (commodity, show) => {
        if (!applies(commodity) || !data) return '';
        const rows = routesFor(commodity).sort(byCapacity);
        return `<details class="rm-pipes"><summary>주요 파이프라인 ${rows.length}개</summary>
            ${toggle(show)}${NOTE}<ul class="rm-facs">${rows.map((r) => row(r)).join('')}</ul>${cites()}</details>`;
    };

    const listRow = (r) => `<div class="rm-kv rm-pipe-row"><span><i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i>${FUEL[r.fuel].ko}</span>
        <span>${r.route ? `<button type="button" class="rm-link rm-pipe-link" data-rm-pipe="${esc(r.route)}">${esc(r.name)}</button>` : `<b>${esc(r.name)}</b>`}${r.segment ? ` <span class="rm-dim">${esc(r.segment)}</span>` : ''}<br>
        <span class="rm-dim">${STATUS[r.status]}${r.capacity != null ? ` · ${r.capacity_review ? '용량 원본 값 확인 필요' : `${fmt(r.capacity)} ${esc(r.unit)}`}` : ' · 용량 미확보'}${r.km ? ` · ${fmt(r.km, 0)} km` : ''}${r.from || r.to ? `<br>${esc(r.from || '?')} → ${esc(r.to || '?')}` : ''}</span></span></div>`;

    const countryHtml = (iso, commodity, { show, limit }) => {
        if (!data) return '<p class="rm-small rm-dim">파이프라인 자료를 불러오지 못했습니다.</p>';
        const drawn = routesFor(commodity, iso).sort(byCapacity);
        const all = lists.get(iso);
        const rows = (all || []).filter((r) => fits(r.fuel, commodity));
        const has = !!data.country_counts[iso];
        const live = rows.filter((r) => r.status === 'operating').length;
        return `${toggle(show)}
            <section class="rm-sec"><h4>지도에 그린 노선 <span class="rm-tag">개략 경로</span></h4>
                ${drawn.length ? `<ul class="rm-facs">${drawn.map((r) => row(r)).join('')}</ul>${NOTE}` : '<p class="rm-small rm-dim">이 나라를 지나는 노선은 지도에 그리지 않았습니다. 아래 목록에서 확인하세요.</p>'}</section>
            <section class="rm-sec"><h4>전체 목록 <span class="rm-tag rm-tag-fac">GEM</span></h4>
                ${!has ? '<p class="rm-small rm-dim">출처에 이 나라 파이프라인이 없습니다. 실제로 없다는 뜻은 아닙니다.</p>'
                    : !all ? '<p class="rm-small rm-dim">불러오는 중…</p>'
                        : `<p class="rm-small">${rows.length.toLocaleString('ko-KR')}건 · 가동 ${live.toLocaleString('ko-KR')}건 <span class="rm-dim">(관·구간·증설마다 1건, 취소·보류 제외)</span></p>
                    ${rows.slice(0, limit).map(listRow).join('')}
                    ${rows.length > limit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${(rows.length - limit).toLocaleString('ko-KR')}건 남음)</button>` : ''}`}</section>${cites()}`;
    };

    const detailHtml = (r, nameOf) => `<div class="rm-detail">
        <p class="rm-type"><i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i> ${FUEL[r.fuel].ko} 파이프라인 · ${STATUS[r.status]}</p>
        <h3>${esc(r.name_ko)} <span class="rm-dim rm-small">${esc(r.name)}</span></h3>
        <div class="rm-kv"><span>용량</span><span><b>${capText(r)}</b> <span class="rm-dim">설비 용량 · 실제 수송량 아님</span>
            ${r.capacity.length > 1 || r.capacity_review ? `<br>${r.capacity.map((c) => `${c.segment ? `${esc(c.segment)} ` : ''}${c.capacity != null ? `${fmt(c.capacity)} ${esc(c.unit)}` : '미확보'}`).join(' + ')}` : ''}
            ${r.capacity_review ? `<br><span class="rm-warn">${esc(r.capacity_review)}</span>` : ''}</span></div>
        <div class="rm-kv"><span>지나는 나라</span><span>${r.countries.map((c) => esc(nameOf(c))).join(', ')}</span></div>
        <div class="rm-kv"><span>구간</span><span>${r.has_sea ? (r.legs.some((l) => !l.sea) ? '육상 + 해저' : '해저') : '육상'}</span></div>
        ${r.start ? `<div class="rm-kv"><span>가동 시작</span><span>${r.start}</span></div>` : ''}
        ${r.stop ? `<div class="rm-kv"><span>중단 기록</span><span>${r.stop} <span class="rm-dim">출처에 적힌 연도</span></span></div>` : ''}
        <div class="rm-kv"><span>위치</span><span class="rm-review-t">개략 경로 <span class="rm-dim">— 주요 경유지를 이은 선이며 실제 매설 위치가 아닙니다</span></span></div>
        <h4>안보·중단 사건</h4>
        ${r.risks ? r.risks.map((k) => `<div class="rm-pipe-risk"><b>${esc(k.date)}</b> ${esc(k.ko)}<br><a href="${esc(k.url)}" target="_blank" rel="noopener">${esc(k.source)}</a></div>`).join('')
            + `<p class="rm-small rm-dim">편집 요약 · ${esc(data.risk_as_of)} 기준. 과거 사건 기록이며 현재 가동 여부가 아닙니다.</p>`
        : '<p class="rm-small rm-dim">등록한 사건이 없습니다. 안전하다는 뜻은 아닙니다.</p>'}
        <p class="rm-small rm-src">출처: Global Energy Monitor · ${esc(data.sources[r.fuel === 'gas' ? 'gas' : 'oil'].release)} · CC BY 4.0${r.updated ? ` · 항목 갱신 ${esc(r.updated)}` : ''}<br><span class="rm-dim">ID ${r.gem_ids.map(esc).join(', ')}</span></p></div>`;

    const legendHtml = (commodity) => {
        if (!data || !applies(commodity)) return '';
        const fuels = ['gas', 'oil'].filter((f) => fits(f, commodity));
        return `${fuels.map((f) => `<span><i class="rm-pipe-sw" style="--c:rgb(${FUEL[f].color.join(',')})"></i>${FUEL[f].ko}관(개략 경로)</span>`).join('')}
            <span><i class="rm-pipe-sw is-sea" style="--c:#94a3b8"></i>밝은 테두리 = 해저</span><span><i class="rm-pipe-sw is-dash" style="--c:#94a3b8"></i>점선 = 비가동</span>
            <span>굵기 = 설비 용량</span><span><i class="rm-dot rm-dot-risk"></i>사건 기록</span>`;
    };

    window.ResourceMonitorPipes = { PAGE, load, loadCountry, applies, find, bounds, layers, routeOf, tooltip, worldHtml, countryHtml, detailHtml, legendHtml, ready: () => !!data };
})();
