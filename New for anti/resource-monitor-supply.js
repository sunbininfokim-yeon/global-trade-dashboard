// 자원 모니터 › 개요·수입·수급 위험 (window.ResourceMonitorSupply)
//
// Data: resource_supply_v1.json (scripts/resource_monitor/supply_risk.py): energy
// mix, reported imports by origin, and the straits their modelled lanes pass.
// chokepoint_regimes_v1.json: observed traffic against a calm year, per strait.
//
// Every share is a share of reported imports in the named year, not of
// consumption, and a strait share is the model's route, not a counted ship. The
// two are shown side by side and never multiplied into a forecast of a shortage.
(() => {
    const DIR = '/public/data';
    const SEG = { crude: '원유', products: '석유제품', lng: 'LNG', lpg: 'LPG', coal: '석탄', iron_ore: '철광석', bauxite: '보크사이트' };
    const SHIP = { crude: 'tanker', products: 'tanker', lng: 'tanker', lpg: 'tanker', coal: 'dry_bulk', iron_ore: 'dry_bulk', bauxite: 'dry_bulk' };
    const SHIP_KO = { tanker: '탱커', dry_bulk: '벌크선' };
    // Drawn in this order: neighbouring colours were checked for colour blindness.
    const PART = {
        gas: ['가스', '#338ced'], oil: ['석유', '#e76624'], hydro: ['수력', '#00a888'], solar: ['태양광', '#d28e05'],
        nuclear: ['원자력', '#e24d8b'], other: ['바이오·기타', '#0aac23'], wind: ['풍력', '#9887ef'], coal: ['석탄', '#eb6263'],
    };
    const DETOUR = {
        hormuz: '대신할 바닷길이 없습니다. 사우디와 UAE의 송유관으로 일부만 돌릴 수 있습니다.', bosporus: '흑해로 드나드는 유일한 바닷길입니다.',
        gibraltar: '지중해와 대서양을 잇는 유일한 바닷길입니다.', malacca: '순다·롬복 해협으로 돌아갈 수 있습니다.', taiwan_strait: '대만 동쪽으로 돌아갈 수 있습니다.',
        suez: '희망봉으로 돌아갈 수 있지만 더 오래 걸립니다.', bab_el_mandeb: '희망봉으로 돌아갈 수 있지만 더 오래 걸립니다.', panama: '다른 항로로 돌아갈 수 있지만 더 오래 걸립니다.',
    };
    // Rules behind the notices, printed on the panel.
    const RULE = { strait: 20, high: 50, origin: 50, originHigh: 70, slow: 0.7, least: 1e6 };

    let data;   // undefined = loading, null = failed
    let state = {}; // strait -> { ratio: {tanker, dry_bulk}, window, name }
    let pending = null;
    const st = { kind: 'strait', strait: 'hormuz', origin: 'SAU' };

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const pct = (v) => `${v >= 10 ? Math.round(v) : Number(v.toFixed(1))}%`;
    const tons = (t) => (t >= 1e8 ? `${(t / 1e8).toFixed(2)}억 톤` : t >= 1e4 ? `${Math.round(t / 1e4).toLocaleString('ko-KR')}만 톤` : `${Math.round(t).toLocaleString('ko-KR')}톤`);
    const get = (f) => fetch(`${DIR}/${f}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${f} ${r.status}`); return r.json(); });
    const readStraits = (doc) => {
        const out = {};
        const made = Date.parse(doc?.generated_at || '');
        for (const e of doc?.events || []) for (const c of e.corridors || []) {
            // Only a window that is still running says anything about now.
            if (c.status === 'ok' && made - Date.parse(c.event_window[1]) < 45 * 864e5) out[c.id] = { ratio: c.ratio, window: c.event_window, base: c.baseline_window, name: e.name_ko };
        }
        return out;
    };
    const load = () => {
        pending = pending || Promise.all([get('resource_supply_v1.json'), get('chokepoint_regimes_v1.json').catch(() => null)])
            .then(([d, r]) => { data = d; state = readStraits(r); })
            .catch((e) => { console.error('[ResourceSupply]', e); data = null; pending = null; });
        return pending;
    };
    const ready = () => data !== undefined;
    const of = (iso) => data?.countries?.[iso] || null;
    const straitKo = (id) => data?.straits?.[id] || id;
    const STRAIT_KO = { suez: '수에즈 운하', bab_el_mandeb: '바브엘만데브 해협', hormuz: '호르무즈 해협', malacca: '말라카 해협', panama: '파나마 운하', gibraltar: '지브롤터 해협', taiwan_strait: '대만 해협', bosporus: '보스포루스 해협' };
    const slow = (id, seg) => { const r = state[id]?.ratio?.[SHIP[seg]]; return Number.isFinite(r) && r < RULE.slow ? r : null; };

    // ---- notices --------------------------------------------------------
    const notices = (iso, nameOf) => {
        const out = [];
        for (const [seg, m] of Object.entries(of(iso)?.imports || {})) {
            if (!['crude', 'products', 'lng', 'lpg', 'coal'].includes(seg) || m.t < RULE.least) continue;
            for (const [id, share] of Object.entries(m.via)) {
                const r = slow(id, seg);
                if (share < RULE.strait || r == null) continue;
                out.push({ seg, level: share >= RULE.high ? 'high' : 'mid', score: share * (1 - r), kind: 'strait', id,
                    text: `${SEG[seg]} 수입의 <b>${pct(share)}</b>가 ${esc(straitKo(id))}${/운하$/.test(straitKo(id)) ? '를' : '을'} 지납니다. 최근 1년 ${SHIP_KO[SHIP[seg]]} 통항은 평소의 <b>${pct(r * 100)}</b>입니다.` });
            }
            const top = m.from[0];
            if (top && top.pct >= RULE.origin) out.push({ seg, level: top.pct >= RULE.originHigh ? 'high' : 'mid', score: top.pct * 0.4, kind: 'origin', id: top.iso,
                text: `${SEG[seg]} 수입의 <b>${pct(top.pct)}</b>가 ${esc(nameOf(top.iso))} 한 나라에 집중돼 있습니다.` });
        }
        // Two straits on one route (Suez and Bab el-Mandeb) are one problem.
        const seen = new Set();
        return out.sort((a, b) => (b.level === 'high') - (a.level === 'high') || b.score - a.score).filter((n) => {
            const k = `${n.seg}|${n.id === 'bab_el_mandeb' ? 'suez' : n.id}`;
            return !seen.has(k) && seen.add(k);
        });
    };
    const noticeHtml = (iso, nameOf, limit = 4) => {
        const list = notices(iso, nameOf);
        if (!of(iso)?.imports) return '<p class="rm-small rm-dim">이 나라의 상대국별 수입 자료를 확보하지 못해 위험을 판단하지 않았습니다(안전하다는 뜻이 아님).</p>';
        if (!list.length) return '<p class="rm-small rm-dim">기준에 걸린 항목이 없습니다. 안전하다는 뜻은 아닙니다.</p>';
        return `<ul class="rm-alerts">${list.slice(0, limit).map((n) => `<li class="is-${n.level}"><span class="rm-alert-k">${n.level === 'high' ? '높음' : '주의'}</span><span>${n.text}</span></li>`).join('')}</ul>
            <p class="rm-small rm-dim">수입 구조는 ${[...new Set(Object.values(of(iso).imports).flatMap((m) => m.years))].sort().join('·')}년 신고 기준입니다. 그 뒤 바뀐 구매처는 반영되지 않았습니다.</p>
            <details class="rm-sources"><summary>판단 기준</summary><p class="rm-small rm-dim">수입의 ${RULE.strait}% 이상이 통항이 평소의 ${RULE.slow * 100}% 아래로 줄어든 해협을 지나거나, ${RULE.origin}% 이상이 한 나라에서 올 때 표시합니다. ${RULE.high}%를 넘으면(한 나라 의존은 ${RULE.originHigh}%) "높음"입니다. 연 100만 톤이 안 되는 수입은 뺐습니다.
            통항은 선박 위치 신호로 추정한 값이라 신호를 끈 배가 빠져 실제보다 낮을 수 있습니다. 재고와 송유관 우회도 계산에 넣지 않았습니다.</p></details>`;
    };

    // ---- energy mix -----------------------------------------------------
    const folded = (parts) => {
        const p = { ...parts, other: (parts.other || 0) + (parts.biofuel || 0) };
        return Object.keys(PART).map((k) => [k, p[k] || 0]).filter(([, v]) => v >= 0.05);
    };
    const barHtml = (title, m, unit) => {
        if (!m) return `<div class="rm-nat"><div class="rm-nat-head"><span>${title}</span><span class="rm-dim">미확보(0이 아님)</span></div></div>`;
        const rows = folded(m.parts);
        return `<div class="rm-nat"><div class="rm-nat-head"><span>${title}</span><span class="rm-nat-v">${m.twh ? `${Math.round(m.twh).toLocaleString('ko-KR')} TWh ` : ''}<small>${m.year}년</small></span></div>
            <div class="rm-mix" role="img" aria-label="${title}: ${rows.map(([k, v]) => `${PART[k][0]} ${pct(v)}`).join(', ')}">${rows.map(([k, v]) => `<i style="width:${v}%;background:${PART[k][1]}" title="${PART[k][0]} ${pct(v)}"></i>`).join('')}</div>
            <div class="rm-mix-key">${rows.map(([k, v]) => `<span><i style="background:${PART[k][1]}"></i>${PART[k][0]} <b>${pct(v)}</b></span>`).join('')}</div>${unit || ''}</div>`;
    };
    const mixHtml = (iso) => {
        const c = of(iso);
        return `<section class="rm-sec"><h4>에너지 믹스 <span class="rm-tag rm-tag-nat">국가 단위</span></h4>
            ${barHtml('1차 에너지 구성', c?.energy)}${barHtml('발전원 구성', c?.power)}
            <p class="rm-small rm-dim">출처 <a href="${esc(data.energy.url)}" target="_blank" rel="noopener">${esc(data.energy.name)}</a></p></section>`;
    };

    // ---- imports --------------------------------------------------------
    const FUEL = { crude: 'oil', products: 'oil', lng: 'gas', coal: 'coal' };
    const segsOf = (iso) => Object.keys(SEG).filter((s) => of(iso)?.imports?.[s]);
    const gapHtml = (m) => (m.gap ? '<p class="rm-small rm-warn">이 나라는 신고된 수입이 석유 소비에 견줘 크게 모자랍니다. 빠진 공급국이 있을 수 있어 비중을 그대로 믿기 어렵습니다.</p>' : '');
    const stripHtml = (iso, seg, nameOf) => {
        const m = of(iso).imports[seg];
        const top = m.from.slice(0, 3);
        // The strait without a way round comes first; the others only when none does.
        const big = (ids) => ids.map((id) => [id, m.via[id] || 0]).filter(([, v]) => v >= RULE.strait).sort((x, y) => y[1] - x[1])[0];
        const main = big(['hormuz', 'bosporus', 'gibraltar', 'suez', 'panama']) || big(['malacca']);
        return `<button type="button" class="rm-imp" data-rm-import="${seg}"><span class="rm-imp-h"><b>${SEG[seg]}</b><span>${tons(m.t)}</span></span>
            <span class="rm-imp-bar">${top.map((x, i) => `<i style="width:${x.pct}%;opacity:${1 - i * 0.28}"></i>`).join('')}</span>
            <span class="rm-dim">${top.map((x) => `${esc(nameOf(x.iso))} ${pct(x.pct)}`).join(' · ')}${main ? `<br>${esc(straitKo(main[0]))} 경유 ${pct(main[1])}` : ''}${m.gap ? '<br><span class="rm-warn">신고 누락 가능</span>' : ''}</span></button>`;
    };
    const wait = '<p class="ec-empty">불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    const failed = '<p class="ec-empty">자료를 불러오지 못했습니다.</p>';
    const overviewHtml = (iso, nameOf) => {
        if (data === undefined) return wait;
        if (data === null) return failed;
        const segs = segsOf(iso).filter((s) => FUEL[s] || s === 'lpg');
        return `<section class="rm-sec"><h4>수급 위험 요인</h4>${noticeHtml(iso, nameOf)}</section>${mixHtml(iso)}
            <section class="rm-sec"><h4>주요 수입 상대국 <span class="rm-tag">연간 수입</span></h4>
            ${segs.length ? `${segs.map((s) => stripHtml(iso, s, nameOf)).join('')}<p class="rm-small rm-dim">막대는 상위 3개국입니다. 누르면 전체 상대국이 나옵니다.</p>` : '<p class="rm-small rm-dim">상대국별 수입 자료를 확보하지 못했습니다(미확보 · 0이 아님).</p>'}</section>`;
    };
    const straitRows = (m, seg) => Object.entries(m.via).filter(([, v]) => v >= 1).map(([id, v]) => {
        const r = state[id]?.ratio?.[SHIP[seg]];
        return `<div class="rm-kv"><span>${esc(straitKo(id))}</span><span><b>${pct(v)}</b>${Number.isFinite(r) ? ` · <span class="${r < RULE.slow ? 'rm-warn' : 'rm-dim'}">최근 1년 통항 평소의 ${pct(r * 100)}</span>` : ''}<br><span class="rm-dim">${DETOUR[id] || ''}</span></span></div>`;
    }).join('');
    const importsHtml = (iso, seg, nameOf) => {
        if (data === undefined) return wait;
        if (data === null) return failed;
        const segs = segsOf(iso);
        if (!segs.length) return '<section class="rm-sec"><h4>수입 상대국</h4><p class="rm-small rm-dim">이 나라의 상대국별 수입 물동량을 확보하지 못했습니다(미확보 · 0이 아님).</p></section>';
        const s = segs.includes(seg) ? seg : segs[0];
        const m = of(iso).imports[s];
        const max = m.from[0].t;
        return `<div class="ec-filters rm-types" role="group" aria-label="수입 품목">${segs.map((x) => `<button type="button" class="ec-filter${x === s ? ' is-on' : ''}" data-rm-import="${x}">${SEG[x]}</button>`).join('')}</div>
            <section class="rm-sec"><h4>수입 상대국 · ${SEG[s]} <span class="rm-tag">연간 물동량</span></h4>
            <p class="rm-small">확인된 상대국 ${m.from.length}곳 합계 <b>${tons(m.t)}</b> <span class="rm-dim">${m.years.join('·')}년</span></p>${gapHtml(m)}
            <ul class="rm-dest">${m.from.slice(0, 15).map((x) => `<li><span class="rm-dest-h"><b>${esc(nameOf(x.iso))}</b><span>${tons(x.t)} · ${pct(x.pct)}</span></span>
                <span class="rm-dest-bar"><i style="width:${Math.max(1, (x.t / max) * 100).toFixed(1)}%"></i></span>
                ${x.via.length ? `<span class="rm-dim">${x.via.map((v) => esc(straitKo(v))).join(', ')}</span>` : ''}</li>`).join('')}</ul></section>
            <section class="rm-sec"><h4>경유 해협 <span class="rm-tag">모형 항로</span></h4>
            ${straitRows(m, s) || '<p class="rm-small rm-dim">주요 해협을 지나는 물량이 거의 없습니다.</p>'}
            <p class="rm-small rm-dim">한 배가 여러 해협을 지나므로 비중을 더하지 않습니다.${m.not_sea_pct >= 1 ? ` 수입의 ${pct(m.not_sea_pct)}는 바닷길이 아닙니다(송유관·철도 등).` : ''}${s === 'lng' ? ' 파이프라인으로 들어오는 가스는 여기에 없습니다.' : ''}</p></section>
            <p class="rm-small rm-dim">출처 <a href="${esc(data.trade.url)}" target="_blank" rel="noopener">${esc(data.trade.name)}</a>. 상대국을 밝히지 않은 수입은 빠져 있습니다.</p>`;
    };
    /** iso -> share of this country's imports, for colouring the map. */
    const originShares = (iso, seg) => {
        const segs = segsOf(iso);
        const m = of(iso)?.imports?.[segs.includes(seg) ? seg : segs[0]];
        return new Map((m?.from || []).map((x) => [x.iso, x.pct]));
    };

    // ---- world: who is exposed if … --------------------------------------
    const exposure = (seg) => {
        const out = new Map();
        for (const [iso, c] of Object.entries(data?.countries || {})) {
            const m = c.imports?.[seg];
            if (!m) continue;
            const v = st.kind === 'strait' ? m.via[st.strait] || 0 : m.from.find((x) => x.iso === st.origin)?.pct || 0;
            out.set(iso, { pct: v, t: m.t, gap: !!m.gap });
        }
        return out;
    };
    const origins = (seg) => {
        const by = {};
        for (const c of Object.values(data?.countries || {})) for (const x of c.imports?.[seg]?.from || []) by[x.iso] = (by[x.iso] || 0) + x.t;
        return Object.entries(by).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([iso]) => iso);
    };
    const worldHtml = (seg, nameOf) => {
        if (data === undefined) return wait;
        if (data === null) return failed;
        const list = origins(seg);
        if (st.kind === 'origin' && !list.includes(st.origin)) st.origin = list[0];
        const rows = [...exposure(seg)].filter(([, x]) => x.pct >= 1).sort((a, b) => b[1].pct - a[1].pct);
        const r = st.kind === 'strait' ? state[st.strait] : null;
        const ratio = r?.ratio?.[SHIP[seg]];
        const what = st.kind === 'strait' ? straitKo(st.strait) : nameOf(st.origin);
        const chip = (on, attr, label, warn) => `<button type="button" class="ec-filter${on ? ' is-on' : ''}" ${attr}>${label}${warn ? '<span class="rm-warn">●</span>' : ''}</button>`;
        return `<h4 class="rm-q">공급 차질 시나리오</h4>
            <div class="ec-filters rm-types"><span class="rm-chip-l">해협</span>${Object.keys(data.straits).map((id) => chip(st.kind === 'strait' && st.strait === id, `data-rm-risk-strait="${id}"`, esc(straitKo(id).replace(/ (해협|운하)$/, '')), slow(id, seg) != null)).join('')}</div>
            <div class="ec-filters rm-types"><span class="rm-chip-l">나라</span>${list.map((iso) => chip(st.kind === 'origin' && st.origin === iso, `data-rm-risk-origin="${iso}"`, esc(nameOf(iso)))).join('')}</div>
            <p class="rm-summary"><b>${esc(what)}</b>의 공급·통항 차질 시 <b>${SEG[seg]}</b> 수입에 영향을 받는 국가 <b>${rows.length}</b>곳</p>
            ${Number.isFinite(ratio) ? `<p class="rm-small ${ratio < RULE.slow ? 'rm-warn' : 'rm-dim'}">최근 1년(${r.window[0]}~${r.window[1]}) ${SHIP_KO[SHIP[seg]]} 통항이 평소의 ${pct(ratio * 100)}입니다. 신호를 끈 배는 빠져 실제보다 낮을 수 있습니다.</p>` : ''}
            ${st.kind === 'strait' ? `<p class="rm-small rm-dim">${DETOUR[st.strait] || ''}</p>` : ''}
            <ol class="rm-rank">${rows.map(([iso, x], i) => `<li><button type="button" class="ec-country" data-rm-iso="${iso}"><span class="rm-rank-n">${i + 1}</span>
                <span class="ec-name">${esc(nameOf(iso))}<span class="ec-iso">${iso}</span>${x.gap ? ' <span class="rm-dim">신고 누락 가능</span>' : ''}</span><span class="rm-count rm-count-risk">${pct(x.pct)}</span></button></li>`).join('')}</ol>
            <p class="rm-small rm-dim">숫자는 그 나라 ${SEG[seg]} 수입 중 ${st.kind === 'strait' ? '그 해협을 지나는' : '그 나라에서 오는'} 비중입니다. 소비 중 비중이 아닙니다. 주요 수입국만 있고, 자료가 없는 나라는 지도에서 비워 둡니다. ● 는 최근 1년 통항이 크게 줄어든 해협입니다.
            출처 <a href="${esc(data.trade.url)}" target="_blank" rel="noopener">${esc(data.trade.name)}</a>, <a href="https://portwatch.imf.org/" target="_blank" rel="noopener">IMF PortWatch</a></p>`;
    };
    const pick = (kind, value) => { st.kind = kind; st[kind] = value; };

    const LOW = [30, 58, 95, 190];
    const SCALE = [[1, [71, 85, 105, 170]], [10, [120, 98, 60, 190]], [25, [180, 116, 40, 205]], [50, [220, 90, 40, 220]], [75, [235, 60, 60, 230]]];
    const colour = (v) => (v == null ? [0, 0, 0, 0] : SCALE.reduce((c, [min, rgb]) => (v >= min ? rgb : c), LOW));
    const legendHtml = (title) => `<div class="rm-leg"><b>${title}</b><span><i class="rm-sw" style="background:rgb(${LOW.slice(0, 3).join(',')})"></i>1% 미만</span>${SCALE.map(([min, c], i) => `<span><i class="rm-sw" style="background:rgba(${c.slice(0, 3).join(',')},.95)"></i>${min}${SCALE[i + 1] ? `–${SCALE[i + 1][0]}` : '+'}%</span>`).join('')}<span><i class="rm-sw rm-sw-empty"></i>자료 미확보</span></div>`;

    window.ResourceMonitorSupply = { SEG, load, ready, overviewHtml, importsHtml, originShares, worldHtml, exposure, pick, colour, legendHtml, notices, state: () => ({ ...st }), STRAITS: STRAIT_KO, isSlow: (id, seg) => slow(id, seg) != null };
})();
