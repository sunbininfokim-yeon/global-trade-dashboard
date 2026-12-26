// 자원 모니터 › 제재 명단 표시 (window.ResourceMonitorSanctions)
//
// Data: resource_sanctions_v1.json (scripts/resource_sanctions, daily): which
// facilities have an operator, owner or parent on a government's sanctions list.
//
// The lists name companies. A coloured point means "this site's company is on a
// list", never "this site is listed", and says nothing about the 50% rule.
// Asked for by the user on 2026-12-26 as an exception to "제재는 수출통제 모니터에서만".
(() => {
    let d;       // undefined = loading, null = failed
    let pending = null;
    const st = { on: false, list: '' };
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const load = () => {
        pending = pending || fetch('/public/data/resource_sanctions_v1.json', { cache: 'no-cache' })
            .then((r) => { if (!r.ok) throw new Error(`sanctions ${r.status}`); return r.json(); })
            .then((x) => { d = x; }).catch((e) => { console.error('[Sanctions]', e); d = null; });
        return pending;
    };
    const EUROPE = ['EU', 'GB', 'CH'];
    // Checked for colour-blind readers; the fourth is a neutral on purpose.
    const CAT = {
        both: { ko: '미국 + 유럽', color: [227, 73, 72] }, us: { ko: '미국만', color: [201, 133, 0] },
        eu: { ko: '유럽만(EU·영국·스위스)', color: [57, 135, 229] }, other: { ko: '캐나다·호주·유엔 또는 미국 일부 제한', color: [203, 213, 225] },
    };
    const listsOf = (id) => {
        const out = new Set();
        for (const [c] of d?.sites[id] || []) for (const k of Object.keys(d.companies[c].on)) out.add(k);
        return out;
    };
    const cats = new Map();
    const catOf = (id) => {
        if (!d || !d.sites[id]) return null;
        if (!cats.has(id)) {
            const on = listsOf(id);
            const eu = EUROPE.some((k) => on.has(k));
            cats.set(id, on.has('US') ? (eu ? 'both' : 'us') : eu ? 'eu' : 'other');
        }
        return cats.get(id);
    };
    const shown = (id) => { const c = catOf(id); return c && (!st.list || listsOf(id).has(st.list)) ? c : null; };
    /** Owners who hold less than half between them, and no listed operator or parent: drawn hollow. */
    const minor = (id) => {
        const rows = d.sites[id].filter(([c]) => !st.list || d.companies[c].on[st.list]);
        if (rows.some(([, roles, share]) => share == null || roles.includes('operator') || roles.includes('parent'))) return false;
        return rows.reduce((s, r) => s + r[2], 0) < 50;
    };
    /** Coloured points over the dimmed ones. points: [{id, at:[lon,lat]}] */
    const layer = (h, points) => new h.ScatterplotLayer({
        id: 'resource-monitor-sanctions', data: points.filter((p) => shown(p.id)), pickable: false, stroked: true, filled: true,
        radiusUnits: 'pixels', lineWidthUnits: 'pixels', getRadius: 4.2, getLineWidth: 1.4, getPosition: (p) => p.at,
        getFillColor: (p) => [...CAT[shown(p.id)].color, minor(p.id) ? 40 : 235], getLineColor: (p) => (minor(p.id) ? [...CAT[shown(p.id)].color, 255] : [15, 23, 42, 220]),
        updateTriggers: { getFillColor: [st.list], getLineColor: [st.list] },
    });
    const chip = (k, l, n) => `<button type="button" class="ec-filter${st.list === k ? ' is-on' : ''}" data-rm-sanc="${k}" ${n ? '' : 'disabled'}>${l}<span>${n.toLocaleString('ko-KR')}</span></button>`;
    /** The switch, and when it is on the lists to choose from. ids: facilities on screen. */
    const controlHtml = (ids, isoOf, nameOf) => {
        if (d === null) return '<p class="rm-small rm-dim">제재 명단을 불러오지 못했습니다.</p>';
        const box = `<label class="rm-toggle"><input type="checkbox" data-rm-sancon ${st.on ? 'checked' : ''}> 제재 명단 표시 <span class="rm-dim">${d ? '운영사·소유주가 명단에 오른 시설' : '불러오는 중'}</span></label>`;
        if (!st.on || !d) return box;
        const listed = ids.filter((id) => d.sites[id]);
        const n = Object.fromEntries(Object.keys(d.lists).map((k) => [k, listed.filter((id) => listsOf(id).has(k)).length]));
        const by = new Map();
        for (const id of listed.filter(shown)) { const iso = isoOf?.(id); if (iso) by.set(iso, (by.get(iso) || 0) + 1); }
        const top = [...by].sort((a, b) => b[1] - a[1]);
        return `${box}<div class="ec-filters rm-sanc" role="group" aria-label="제재한 나라">${chip('', '전체', listed.length)}${Object.entries(d.lists).map(([k, v]) => chip(k, esc(v.ko), n[k])).join('')}</div>
            ${listed.length ? '' : '<p class="rm-small">이 화면에는 명단에 오른 회사의 시설이 없습니다.</p>'}
            ${top.length ? `<p class="rm-small">시설이 많은 나라: ${top.slice(0, 8).map(([iso, c]) => `<button type="button" class="rm-link" data-rm-iso="${iso}">${esc(nameOf(iso))} ${c.toLocaleString('ko-KR')}</button>`).join(' · ')}</p>` : ''}
            <p class="rm-small rm-dim">회사가 명단에 올랐다는 뜻이며 시설 자체가 제재됐다는 뜻은 아닙니다. 속 빈 점은 명단에 오른 소유주의 지분 합이 50% 미만입니다. 나라 전체 금수(이란·북한·쿠바 등)와 EU의 거래 금지처럼 명단에 이름이 없는 조치는 빠집니다. 소유주를 모르는 시설도 표시되지 않습니다.</p>`;
    };
    const legendHtml = () => (st.on && d ? `<span><b>제재 명단</b></span>${Object.values(CAT).map((c) => `<span><i class="rm-dot" style="--c:rgb(${c.color.join(',')})"></i>${c.ko}</span>`).join('')}` : '');
    const ROLE = { operator: '운영사', owner: '소유주', parent: '모회사' };
    const dateKo = (x) => (x ? x.split('-').map(Number).join('. ') + '.' : '');
    /** On a facility's page. Shown whether or not the switch is on. */
    const siteHtml = (id) => {
        const rows = d?.sites[id];
        if (!rows) return '';
        return `<h4>제재 명단 <span class="rm-tag">회사 기준</span></h4>${rows.map(([c, roles, share]) => {
            const co = d.companies[c];
            return `<div class="rm-kv"><span>${roles.map((r) => ROLE[r]).join('·')}</span><span><b>${esc(co.name)}</b>${share != null ? ` ${share.toLocaleString('ko-KR')}%` : ''}<br>
                ${Object.entries(d.lists).filter(([k]) => co.on[k]).map(([k, v]) => `<a href="${esc(v.url)}" target="_blank" rel="noopener" title="${esc(`${v.title}\n${co.on[k][0]}\n${co.on[k][2]}`)}">${esc(v.ko)}</a>${co.on[k][1] ? ` <span class="rm-dim">${dateKo(co.on[k][1])}</span>` : ''}`).join(' · ')}</span></div>`;
        }).join('')}<p class="rm-small rm-dim">각 정부 명단과 회사 이름·나라를 대조한 결과입니다(${dateKo(d.generated_at.slice(0, 10))} 확인). 이 시설 자체가 명단에 있다는 뜻은 아니며, 소유 관계는 위 시설 자료 기준이라 바뀌었을 수 있습니다. "미국 일부 제한"은 자금 조달·투자 등 일부 거래만 막는 명단입니다.</p>`;
    };
    const set = (k, v) => { st[k] = v; if (k === 'on' && !v) st.list = ''; };
    window.ResourceMonitorSanctions = { load, ready: () => d !== undefined, on: () => st.on && !!d, set, layer, controlHtml, legendHtml, siteHtml, catOf, _data: () => d };
})();
