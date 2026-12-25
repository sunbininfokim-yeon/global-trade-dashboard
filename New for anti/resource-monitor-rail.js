// 자원 모니터 › 러시아 석탄 철도 노선 레이어 (window.ResourceMonitorRail)
//
// Data: public/data/resource_rail/ (scripts/resource_monitor/rail_russia.py).
// russia_coal_v1.json = representative lines along Natural Earth tracks, never
// a train's actual path; where the source has no track the line simply stops.
// news_v1.json = article list. An article nobody opened is marked 원문 미확인
// and shows no figures.
(() => {
    const DIR = '/public/data/resource_rail';
    const COLOR = { east: [96, 165, 250], west: [52, 211, 153], south: [251, 146, 60] };
    const LAYER = 'resource-monitor-rail';

    let data = null;
    let news = null; // optional: the lines work without it
    let pending = null;

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (n, d = 0) => Number(n).toLocaleString('ko-KR', { maximumFractionDigits: d });
    const get = (p) => fetch(`${DIR}/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });
    const safeUrl = (u) => (/^https?:\/\//.test(u || '') ? u : '#');

    const load = () => {
        pending = pending || Promise.all([get('russia_coal_v1.json'), get('news_v1.json').catch((e) => { console.error('[Rail]', e); return null; })])
            .then(([d, n]) => { data = d; news = n; return d; })
            .catch((e) => { console.error('[Rail]', e); pending = null; return null; });
        return pending;
    };
    const find = (id) => data?.routes.find((r) => r.key === id) || null;
    const bounds = (r) => {
        const xs = r.path.map((p) => p[0]);
        const ys = r.path.map((p) => p[1]);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 1], [Math.max(...xs) + 1, Math.max(...ys) + 1]];
    };

    // ---- map ------------------------------------------------------------
    /** `route` is the selected route's key. Routes share their trunk line, so
     *  the selected one is drawn last, on top. */
    const layers = (h, { route, onReady } = {}) => {
        if (!data) {
            if (!pending) load().then((d) => { if (d) onReady?.(); });
            return [];
        }
        const on = (r) => r.key === route;
        const rows = [...data.routes].sort((a, b) => on(a) - on(b));
        const trig = [route];
        return [
            // A wide, all but invisible line under the drawn one: 3 px is hard to hit with a finger.
            new h.PathLayer({
                id: `${LAYER}-hit`, data: rows, pickable: true, widthUnits: 'pixels', getPath: (r) => r.path, getWidth: 16,
                getColor: [148, 163, 184, 1], updateTriggers: { getPath: trig },
            }),
            new h.PathLayer({
                id: LAYER, data: rows, pickable: true, widthUnits: 'pixels', capRounded: true, jointRounded: true,
                getPath: (r) => r.path, getWidth: (r) => (on(r) ? 5 : 3),
                getColor: (r) => [...COLOR[r.group], !route || on(r) ? 235 : 50],
                updateTriggers: { getColor: trig, getWidth: trig, getPath: trig },
            }),
            new h.ScatterplotLayer({
                id: `${LAYER}-ports`, data: rows, pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
                getPosition: (r) => r.port.at, getRadius: 5, getFillColor: [15, 23, 42, 230], getLineWidth: 2.5,
                getLineColor: (r) => [...COLOR[r.group], !route || on(r) ? 255 : 70],
                updateTriggers: { getLineColor: trig, getPosition: trig },
            }),
        ];
    };
    const routeOf = (info) => ([LAYER, `${LAYER}-hit`, `${LAYER}-ports`].includes(info?.layer?.id) ? info.object || null : null);

    // ---- text -----------------------------------------------------------
    const swatch = (group) => `<i class="rm-pipe-sw" style="--c:rgb(${COLOR[group].join(',')})"></i>`;
    const tooltip = (info) => {
        const r = routeOf(info);
        return `<div class="tooltip-title">${esc(r.name_ko)}</div>
            <div class="tooltip-stat"><span>${esc(data.groups[r.group])} · ${esc(r.via_ko)}</span><span>석탄</span></div>
            <div class="tooltip-stat"><span>${esc(data.note_ko)}</span></div>`;
    };
    const legendHtml = () => (data ? `${Object.entries(data.groups).map(([k, ko]) => `<span>${swatch(k)}${esc(ko)}</span>`).join('')}
        <span>${esc(data.note_ko)}</span>` : '');

    const newsFor = (r) => (news?.items || []).filter((n) => n.routes.includes(r.group) || n.routes.includes('all'))
        .sort((a, b) => (b.date || '').localeCompare(a.date || ''));
    const cite = (n) => (n.agency ? `${esc(n.agency)} 인용, ${esc(n.outlet)}` : esc(n.outlet));
    const article = (n) => `<li><a href="${esc(safeUrl(n.url))}" target="_blank" rel="noopener" title="${esc(n.title)}">${esc(n.title_ko)}</a>
        ${n.verified ? '' : '<span class="rm-badge rm-badge-review">원문 미확인</span>'}
        <span class="rm-cite-text">${cite(n)} · ${n.date ? esc(n.date) : '날짜 미확인'}${n.routes.includes('all') ? ' · 러시아 철도 전체' : ''}<br>${esc(n.summary_ko)}
        ${n.verified ? n.figures.map((f) => `<br>${esc(f.label)} <b>${esc(f.value)} ${esc(f.unit)}</b> · ${esc(f.as_of)} 기준${f.agency ? ` · ${esc(f.agency)}` : ''}`).join('') : ''}</span></li>`;
    const newsHtml = (r) => {
        if (!news) return '<p class="rm-small rm-dim">기사 목록을 불러오지 못했습니다.</p>';
        const rows = newsFor(r);
        const byTopic = news.topics.map((t) => [t, rows.filter((n) => n.topic === t)]);
        const empty = byTopic.filter(([, list]) => !list.length).map(([t]) => t);
        return `${byTopic.filter(([, list]) => list.length).map(([t, list]) => `<h4>${esc(t)}</h4><ul class="rm-cites">${list.map(article).join('')}</ul>`).join('')}
            ${empty.length ? `<p class="rm-small rm-dim">아직 등록한 기사가 없는 주제: ${empty.map(esc).join(', ')}</p>` : ''}
            ${rows.some((n) => !n.verified) ? '<p class="rm-small rm-dim"><b>원문 미확인</b>은 검색 결과로만 본 기사입니다. 수치는 싣지 않았습니다. 링크에 마우스를 올리면 원제가 나옵니다.</p>' : ''}
            <p class="rm-small rm-dim">${esc(news.as_of)} 기준 목록</p>`;
    };
    const sourceHtml = () => {
        const s = data.source;
        return `<p class="rm-small rm-src">철로: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> · ${esc(s.release)} · <a href="${esc(s.license_url)}" target="_blank" rel="noopener">${esc(s.license)}</a><br>
            <span class="rm-dim">항만 위치: ${esc(data.port_source)} · 탄광 위치: ${esc(data.origin.source)}</span></p>`;
    };
    const noteHtml = () => `<p class="rm-small"><b>${esc(data.note_ko)}</b></p><p class="rm-small rm-dim">${esc(data.method_ko)}</p>`;

    const listHtml = () => {
        if (!data) return '<p class="rm-small rm-dim">철도 노선 자료를 불러오지 못했습니다.</p>';
        const gaps = data.routes.flatMap((r) => r.gaps);
        return `${noteHtml()}<p class="rm-small rm-dim">여러 노선이 함께 쓰는 구간은 지도에서 한 색으로 보입니다. 아래에서 고르면 그 노선만 진하게 나옵니다.</p>${Object.entries(data.groups).map(([k, ko]) => `<section class="rm-sec"><h4>${esc(ko)}</h4><ul class="rm-facs">${data.routes.filter((r) => r.group === k).map((r) => `<li>
            <button type="button" class="rm-fac" data-rm-rail="${esc(r.key)}">${swatch(k)}
            <span class="rm-fac-main"><span class="rm-fac-name">${esc(r.name_ko)}</span><span class="rm-fac-sub">${esc(r.via_ko)}${r.gaps.length ? ' · 항만 앞 끊김' : ''}</span></span></button></li>`).join('')}</ul></section>`).join('')}
            ${gaps.map((g) => `<p class="rm-small rm-dim">${esc(g.at)}: ${esc(g.ko)}</p>`).join('')}${sourceHtml()}`;
    };

    const detailHtml = (r) => {
        const o = data.origin;
        return `<div class="rm-detail">
        <p class="rm-type">${swatch(r.group)} 석탄 철도 노선 · ${esc(data.groups[r.group])}</p>
        <h3>${esc(r.name_ko)}</h3>
        ${noteHtml()}
        <div class="rm-kv"><span>경유</span><span>${esc(r.via_ko)}</span></div>
        <div class="rm-kv"><span>출발</span><span>${esc(o.name_ko)} <span class="rm-dim">${esc(o.facility)}<br>${esc(o.rule_ko)}</span></span></div>
        <div class="rm-kv"><span>도착</span><span>${esc(r.port.name_ko)}항</span></div>
        <div class="rm-kv"><span>선 길이</span><span>약 ${fmt(r.km)} km <span class="rm-dim">지도에 그린 선의 길이. 운임 거리가 아님</span></span></div>
        ${r.gaps.map((g) => `<div class="rm-kv"><span>끊긴 구간</span><span class="rm-review-t">${esc(g.ko)}</span></div>`).join('')}
        <h4>관련 기사</h4>${newsHtml(r)}${sourceHtml()}</div>`;
    };

    window.ResourceMonitorRail = { load, ready: () => !!data, layers, routeOf, find, tooltip, legendHtml, listHtml, detailHtml, bounds };
})();
