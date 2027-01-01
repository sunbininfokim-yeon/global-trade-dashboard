// 유·가스전 E&P와 CCUS를 잇는 공통 부분 (window.ResourceEP).
//
// Two axes, one menu each. E&P runs from an assessed area to production; CCUS says
// whether a project sits on an oil or gas field. This file draws the step bars and the
// three joins: an assessed area and what lies inside it, a field and the areas around
// it, a field and the CO₂ projects on it. An area and a field are joined only when the
// point is inside the outline. An undiscovered estimate is never set against output.
(() => {
    const STEPS = [['유망 지역', '있을 만한 곳(추정)'], ['탐사 시추', '뚫어서 확인'], ['발견 · 평가', '찾았지만 미개발'], ['개발 · 생산', '뽑아내는 곳']];
    const esc = (x) => String(x ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const SHOWN = 20;

    const flow = (step) => `<div class="rm-flow" role="group" aria-label="E&amp;P 단계">${STEPS.map(([t, s], i) =>
        `<button type="button" data-ep-step="${i + 1}" aria-pressed="${step === i + 1}"><b>${i + 1}. ${t}</b><small>${s}</small></button>`).join('')}</div>`;
    const CCUS = {
        joined: ['유·가스전에 붙는 사업', '더 뽑기(EOR) · 다 쓴 곳에 저장'],
        storage: ['지하 저장 기록', '염수층 등'],
        product: ['제품 전환(CCU)', '공장에 붙는 사업'],
    };
    const ccusNav = (now) => `<div class="rm-flow is-ccus" role="group" aria-label="CCUS 종류">${Object.entries(CCUS).map(([k, [t, s]]) =>
        `<button type="button" data-ccus-open="${k}" aria-pressed="${now === k}"><b>${t}</b><small>${s}</small></button>`).join('')}</div>`;

    // ---- an assessed area and what lies inside it ----------------------------
    let held = { id: null, rows: [], wells: [] };
    /** rows: world points [id, name, iso3, lon, lat, type]. null while they load. */
    const inside = (zone) => {
        const D = window.ResourceMonitorWorld, R = window.ResourceMonitorProvinces;
        if (!zone || zone.geometry.type === 'Point' || !D.ready('oil_gas')) return null;
        if (held.id !== zone.id) {
            const [w, s, e, n] = zone.box;
            const hit = (x, y) => x >= w && x <= e && y >= s && y <= n && R.contains(zone.geometry, x, y);
            held = {
                id: zone.id,
                rows: D.rowsFor('oil_gas', null, () => true).filter((r) => hit(r[3], r[4])),
                wells: (window.ResourceMonitorCCUS?.areas() || []).filter((a) => a.theme === 'ep' && a.pos && hit(...a.pos)),
            };
        }
        return held;
    };
    const short = (s) => s.replace(/ (?:Oil and Gas|Oil|Gas) (?:and Condensate )?Field(?= \(|$)/, '').replace(/ \([^()]*\)$/, '');
    const zoneHtml = (zone) => {
        const got = inside(zone);
        if (!got) return '<section class="rm-ep-join"><h4>이 구역 안의 유·가스전</h4><p class="ec-empty">불러오는 중…</p></section>';
        const { rows, wells } = got;
        const list = [...rows].sort((a, b) => a[1].localeCompare(b[1]));
        return `<section class="rm-ep-join"><h4>이 구역 안의 유·가스전 <b>${rows.length.toLocaleString('ko-KR')}</b>곳</h4>
            ${rows.length ? `<p>${list.slice(0, SHOWN).map((r) => `<button type="button" class="rm-link" data-ep-site="${esc(r[0])}" data-ep-iso="${esc(r[2])}">${esc(short(r[1]))}</button>`).join(' · ')}</p>${rows.length > SHOWN ? `<p class="rm-small">이름순 ${SHOWN}곳입니다. 나머지는 지도의 노란 점을 누르세요.</p>` : ''}`
        : '<p class="rm-small">목록에 있는 유·가스전이 없습니다. 이 구역에 유전이 없다는 뜻은 아닙니다.</p>'}
            <h4>최근 탐사 시추 기록 <b>${wells.length}</b>건</h4>
            ${wells.length ? `<p>${wells.map((a) => `<button type="button" class="rm-link" data-area-pick="${esc(a.id)}">${esc(a.name)}</button>`).join(' · ')}</p>` : '<p class="rm-small">모아 둔 기록 가운데 이 구역 안에 있는 것이 없습니다. 기록은 노르웨이와 미국 멕시코만 위주입니다.</p>'}
            <p class="rm-small rm-dim">위치가 구역 경계 안에 있는지만 따졌습니다. 위의 추정량은 아직 발견되지 않은 양이므로 이 유·가스전들의 생산량이나 매장량과 더하거나 비교하지 않습니다. 구역의 지층과 유전의 지층이 같다는 뜻도 아닙니다.</p></section>`;
    };
    const zoneLayers = (h, zone) => {
        const got = inside(zone);
        if (!got) return [];
        const dot = { pickable: true, radiusUnits: 'pixels', stroked: true, lineWidthUnits: 'pixels', getLineWidth: 1, getLineColor: [15, 23, 42] };
        return [
            new h.ScatterplotLayer({ ...dot, id: 'rm-zone-fields', data: got.rows, getPosition: (r) => [r[3], r[4]], getRadius: 4, getFillColor: [251, 191, 36] }),
            new h.ScatterplotLayer({ ...dot, id: 'rm-zone-wells', data: got.wells, getPosition: (a) => a.pos, getRadius: 6, getFillColor: [56, 189, 248], getLineColor: [245, 250, 252] }),
        ];
    };
    const zoneLegend = '<span><i class="rm-dot" style="--c:rgb(251,191,36)"></i>구역 안 유·가스전</span><span><i class="rm-dot" style="--c:rgb(56,189,248)"></i>탐사 시추</span>';
    const zoneTip = (o) => `<div class="tooltip-title">${esc(Array.isArray(o) ? o[1] : o.name)}</div><div class="tooltip-stat"><span>${Array.isArray(o) ? '유·가스전' : '탐사 시추'}</span><span>누르면 열립니다</span></div>`;

    // ---- a field and the areas around it, a field and its CO₂ projects -------
    let around = { id: null, zones: null }; // zones: null = loading, false = failed
    const fuelOf = (z) => (z.properties.undiscovered.some((u) => u.commodity === 'oil') ? 'oil' : 'gas');
    const findZones = async (id, lon, lat) => {
        const V = window.ResourceMonitorPotential, R = window.ResourceMonitorProvinces;
        around = { id, zones: null };
        for (const c of ['oil', 'gas', 'oil_gas']) V.choose(c, 'est');
        await V.load('oil_gas');
        if (around.id !== id) return;
        const all = V.areas('oil_gas', null, 'est');
        const size = (z) => (z.box[2] - z.box[0]) * (z.box[3] - z.box[1]);
        around.zones = all.length ? all.filter((z) => lon >= z.box[0] && lon <= z.box[2] && lat >= z.box[1] && lat <= z.box[3] && R.contains(z.geometry, lon, lat)).sort((a, b) => size(a) - size(b)) : false;
    };
    const projectsOn = (id) => {
        const joined = window.ResourceLinks?.on(id) || [];
        // A record of the same site is the same project, so it is shown only where no project is.
        const areas = joined.length ? [] : (window.ResourceMonitorCCUS?.areas() || []).filter((a) => a.theme === 'ccus' && a.facility === id && a.pos);
        return [...joined.map((l) => `<button type="button" class="rm-link" data-link-pick="${esc(l.id)}">${esc(l.name)} →</button> <small>${esc(window.ResourceLinks.kindName(l))}</small>`),
            ...areas.map((a) => `<button type="button" class="rm-link" data-link-area="${esc(a.id)}" data-link-iso="${esc(a.iso)}">${esc(a.name)} →</button>`)];
    };
    const fieldHtml = (id, pos) => {
        const co2 = projectsOn(id);
        const zones = around.id === id ? around.zones : undefined;
        const where = zones === undefined ? (pos?.every(Number.isFinite) ? `<button type="button" class="rm-link" data-ep-around="${esc(id)}" data-ep-pos="${pos.join()}">이곳이 들어 있는 유망 지역 찾기 →</button>` : '')
            : zones === null ? '유망 지역을 찾는 중…' : zones === false ? '유망 지역 자료를 불러오지 못했습니다.'
                : zones.length ? `${zones.map((z) => `<button type="button" class="rm-link" data-ep-zone="${esc(z.id)}" data-ep-fuel="${fuelOf(z)}">${esc(z.properties.name)} →</button>`).join('<br>')}<br><small>경계 안에 있는 평가 구역입니다. 이 유전의 지층을 평가했다는 뜻은 아닙니다.</small>` : '이 위치를 포함하는 평가 구역이 없습니다.';
        return !co2.length && !where ? '' : `<section class="rm-ep-join"><h4>이어서 보기</h4>
            ${co2.length ? `<p><b>이곳과 이어진 CO₂ 사업</b><br>${co2.join('<br>')}</p>` : ''}${where ? `<p>${where}</p>` : ''}</section>`;
    };
    window.ResourceEP = { flow, ccusNav, inside, zoneHtml, zoneLayers, zoneLegend, zoneTip, findZones, fieldHtml };
})();
