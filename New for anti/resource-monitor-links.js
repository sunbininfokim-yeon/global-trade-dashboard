// 포집지에서 유전까지: projects that join a CO₂ source to an oil or gas field. Built by
// scripts/resource_monitor/ccus_ep/links.py. Same interface as ResourceStudy and ResourceFields.
// The dashed line on the map says two places belong to one project; it is not a pipeline route.
(() => {
    const KINDS = {
        boost: ['더 생산하려고 넣기', 'CO₂를 유전이나 가스전에 넣어 원유나 가스를 더 생산합니다(EOR·EGR).'],
        depleted: ['다 쓴 곳을 저장소로', '생산이 끝났거나 줄어든 유·가스전을 CO₂ 저장소로 바꿉니다.'],
        gasfield: ['가스에서 나온 CO₂ 저장', '가스에 섞여 나온 CO₂를 분리해 다른 지층에 넣습니다. 제품이나 추가 생산에 쓰지 않아 CCU가 아니며, 비교용입니다.'],
    };
    const STAGES = { running: ['가동', [0, 158, 115]], building: ['건설 중', [29, 142, 210]], stopped: ['중단 보도', [140, 148, 160]] };
    const ROLES = { source: 'CO₂가 나오는 곳', transport: '옮기는 길', field: '유·가스전', storage: '저장소' };
    let data, active = false, kind = 'all', picked = '';
    const esc = (x) => String(x ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const load = () => fetch('/public/data/co2_links.json', { cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw Error(r.status); return r.json(); }).then(install);
    const install = (d) => { if (d?.version !== 1) throw Error('links schema'); data = d; };
    const shown = () => data.links.filter((l) => kind === 'all' || l.kind === kind);
    const current = () => data?.links.find((l) => l.id === picked) || null;
    const nodes = () => shown().flatMap((l) => l.nodes.filter((n) => n.pos).map((n) => ({ id: l.id, link: l, name: n.name, role: n.role, pos: n.pos })));
    const box = (pts) => {
        const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
        return [[Math.min(...xs) - 4, Math.min(...ys) - 2.5], [Math.max(...xs) + 4, Math.max(...ys) + 2.5]]; // wide enough to show a coast or border
    };
    const bounds = () => {
        const own = current()?.nodes.filter((n) => n.pos).map((n) => n.pos);
        return own?.length ? box(own) : [[-130, -45], [157, 73]];
    };
    const pick = (id) => { if (data.links.some((l) => l.id === id)) { picked = id; if (kind !== 'all' && current().kind !== kind) kind = 'all'; } };
    const setKind = (k) => { if (k === 'all' || KINDS[k]) { kind = k; picked = ''; } };
    const dot = (s) => `<i class="rm-dot" style="--c:rgb(${STAGES[s][1].join(',')})"></i>`;
    const legend = () => `${Object.entries(STAGES).map(([k, [l]]) => `<span>${dot(k)}${l}</span>`).join('')}<span><i class="rm-dot rm-dot-src"></i>노란 테두리 = CO₂가 나오는 곳</span><span>┄ 같은 사업(관로 노선 아님)</span>`;
    const mt = (t) => `${(t / 1e4).toLocaleString('ko-KR', { maximumFractionDigits: 1 })}만 톤`;
    const cite = (f) => `<a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">${esc(f.agency)} ↗</a>${f.checked === 'source' ? '' : ' <span class="rm-tag">원문 대조 전</span>'}`;
    const bar = (l) => (l.share_pct == null ? '' : `<div class="rm-gap" role="img" aria-label="계획 ${mt(l.plan.t)} 가운데 실적 ${mt(l.actual.t)}, ${l.share_pct}%"><i style="width:${Math.min(100, l.share_pct)}%"></i></div>
        <p class="rm-small">계획의 <b>${l.actual.over ? '약 ' : ''}${l.share_pct}%</b> · ${esc(l.actual.period)}</p>`);
    const open = (l, n) => (n.facility ? `<button type="button" class="rm-link" data-link-site="${esc(n.facility)}" data-link-iso="${esc(l.iso)}">시설 보기 →</button>`
        : n.area && n.pos ? `<button type="button" class="rm-link" data-link-area="${esc(n.area)}" data-link-iso="${esc(l.iso)}">기록 보기 →</button>` : '');
    const detail = (l) => `<section class="rm-study-detail"><button type="button" class="ec-back" data-link-list>← 사업 목록</button>
        <h3>${dot(l.stage)} ${esc(l.name)}</h3><p class="rm-small">${STAGES[l.stage][0]} · ${KINDS[l.kind][0]}</p><p>${esc(l.summary)}</p>
        <ol class="rm-chain">${l.nodes.map((n) => `<li class="is-${n.role}"><small>${ROLES[n.role]}</small><b>${esc(n.name)}</b>${open(l, n)}</li>`).join('')}</ol>
        <h4>계획과 실적</h4>
        <table class="rm-metrics"><tbody><tr><td>계획</td><td>${esc(l.plan.text)}<br><small>${cite(l.plan)}</small></td></tr>
            <tr><td>실적</td><td>${l.actual ? `${esc(l.actual.text)}<br><small>${cite(l.actual)}</small>` : '아직 없음'}</td></tr></tbody></table>
        ${bar(l)}<p class="rm-small">${esc(l.compare)}</p>
        ${l.more.length ? `<h4>더 알아볼 것</h4>${l.more.map((m) => `<p class="rm-small">${esc(m.text)} ${cite(m)}</p>`).join('')}` : ''}</section>`;
    const row = (l) => `<li><button type="button" data-link-pick="${esc(l.id)}"><span>${dot(l.stage)}<b>${esc(l.name)}</b><small>${STAGES[l.stage][0]}</small></span>
        <small>계획 ${esc(l.plan.text)}</small><small>실적 ${l.actual ? esc(l.actual.text) : '아직 없음'}</small>${l.share_pct == null ? '' : `<small class="rm-share">계획의 ${l.actual.over ? '약 ' : ''}${l.share_pct}%</small>`}</button></li>`;
    const compare = (list) => `<section class="rm-compare" aria-label="계획 대비 실적"><h4>계획한 만큼 들어갔나</h4>${[...list].sort((a, b) => b.share_pct - a.share_pct).map((l) =>
        `<button type="button" data-link-pick="${esc(l.id)}"><span>${esc(l.name)}<small>${esc(l.actual.period)}</small></span><b>${l.actual.over ? '약 ' : ''}${l.share_pct}%</b><span class="rm-gap"><i style="width:${Math.min(100, l.share_pct)}%"></i></span></button>`).join('')}
        <p class="rm-small rm-dim">사업마다 재는 것이 포집량, 주입량, 저장량으로 달라 사업끼리의 순위가 아닙니다.</p></section>`;
    const panel = () => {
        if (!data) return '<p class="ec-empty">사업을 불러오는 중…</p>';
        const l = current(), count = (k) => data.links.filter((x) => k === 'all' || x.kind === k).length;
        const chip = (k, t) => `<button type="button" data-link-kind="${k}" aria-pressed="${kind === k}"><span>${t}</span><b>${count(k)}</b><small>사업</small></button>`;
        const share = data.links.filter((x) => x.share_pct != null);
        return `<h3>유·가스전에 붙는 CO₂ 사업</h3>
            ${l ? detail(l) : `<p class="rm-small">포집한 CO₂가 어느 유·가스전으로 가는지, 계획한 만큼 실제로 들어갔는지 봅니다.</p>
            ${kind === 'all' ? compare(share) : ''}<div class="rm-stages is-pairs" role="group" aria-label="연결 방식">${chip('all', '전체')}${Object.entries(KINDS).map(([k, [t]]) => chip(k, t)).join('')}</div>
            ${kind === 'all' ? '' : `<p class="rm-small">${KINDS[kind][1]}</p>`}
            <ol class="rm-links">${shown().map(row).join('')}</ol>
            <p class="rm-small">비율은 계획과 실적이 같은 것을 1년 단위로 잰 ${share.length}곳만 계산했습니다. 나머지는 포집량과 저장량, 1년 값과 누적 값처럼 서로 다른 값이라 나누지 않았습니다.</p>
            ${kind === 'all' || kind === 'boost' ? `<details class="rm-refs"><summary>CO₂ 출처를 확인하지 못한 미국 유전 ${data.unlinked_eor.length}곳</summary><p class="rm-small">원유를 더 생산하려고 CO₂를 넣는 것은 EPA 문서로 확인했지만, 그 CO₂가 어디서 왔는지 확인하지 못해 연결하지 않았습니다.</p>
                ${data.unlinked_eor.map((id) => `<button type="button" class="rm-link" data-link-area="${esc(id)}" data-link-iso="USA">${esc(window.ResourceMonitorCCUS?.areas().find((a) => a.id === id)?.name || id)}</button>`).join(' · ')}</details>` : ''}`}
            <p class="rm-small rm-dim">대표 사업만 골라 실었으며 전체 목록이 아닙니다. 연결은 기관이나 사업자가 밝힌 경우만 적었고 거리로 짐작하지 않았습니다. 지도의 점선은 같은 사업이라는 표시이며 실제 관로 노선이 아닙니다. 위치는 Global Energy Monitor(CC BY 4.0)와 EPA 자료입니다.</p>`;
    };
    // PathLayer has no dashes of its own here, so each dash is a short path.
    const dashes = () => shown().flatMap((l) => {
        const pts = l.nodes.filter((n) => n.pos && n.role !== 'transport'), from = pts.filter((n) => n.role === 'source'), to = pts.filter((n) => n.role !== 'source');
        return l.nodes[0].role === 'field' ? [] : from.flatMap((a) => to.flatMap((b) => Array.from({ length: 12 }, (_, i) => {
            const at = (t) => [a.pos[0] + (b.pos[0] - a.pos[0]) * t, a.pos[1] + (b.pos[1] - a.pos[1]) * t];
            return { path: [at(i / 12), at((i + 0.55) / 12)], on: l.id === picked };
        })));
    });
    // One project: its places. The world: one name per project, kept short.
    const names = (placeOf) => (current() ? nodes().filter((n) => n.id === picked).map((n) => ({ pos: n.pos, text: [n.name, placeOf?.(n.pos)].filter(Boolean).join(' · ') }))
        : shown().flatMap((l) => { const n = l.nodes.find((x) => x.pos); return n ? [{ pos: n.pos, text: l.name }] : []; }));
    const layer = (h, placeOf) => [
        new h.PathLayer({ id: 'rm-study-link-lines', data: dashes(), getPath: (d) => d.path, getWidth: (d) => (d.on ? 3 : 2), widthUnits: 'pixels', getColor: (d) => (d.on ? [255, 214, 102, 255] : [226, 232, 240, 210]), updateTriggers: { getWidth: picked, getColor: picked } }),
        new h.ScatterplotLayer({
            id: 'rm-study-links', data: nodes(), pickable: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels', stroked: true, getPosition: (d) => d.pos,
            getRadius: (d) => (d.id === picked ? 9 : 6.5), getFillColor: (d) => STAGES[d.link.stage][1], getLineColor: (d) => (d.role === 'source' ? [255, 214, 102] : [245, 250, 252]), getLineWidth: 2,
            updateTriggers: { getRadius: picked },
        }),
        new h.TextLayer({
            id: 'rm-study-link-names', data: names(placeOf), characterSet: 'auto', getPosition: (d) => d.pos, getText: (d) => d.text, getSize: picked ? 14 : 11.5, sizeUnits: 'pixels',
            fontFamily: 'Inter, "Noto Sans KR", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif', fontWeight: 600, getColor: [241, 245, 249], background: true, getBackgroundColor: [15, 23, 42, 215], backgroundPadding: [5, 2, 5, 2],
            getTextAnchor: (d) => (d.pos[0] > 90 ? 'end' : 'start'), getAlignmentBaseline: 'center', getPixelOffset: (d) => [(d.pos[0] > 90 ? -1 : 1) * (picked ? 18 : 13), 0], updateTriggers: { getSize: picked, getPixelOffset: picked },
        }),
    ];
    window.ResourceLinks = {
        load, install, ready: () => !!data, active: () => active, toggle: (v) => { active = v; if (!v) picked = ''; }, bounds, panel, legend, layer, change: () => false,
        on: (id) => (data?.links || []).filter((l) => l.nodes.some((n) => n.facility === id)), kindName: (l) => KINDS[l.kind][0],
        current, pick, setKind, unpick: () => { picked = ''; },
        tooltip: (d) => `<div class="tooltip-title">${esc(d.link.name)}</div><div class="tooltip-stat"><span>${esc(d.name)}</span><span>${STAGES[d.link.stage][0]}</span></div>`,
    };
})();
