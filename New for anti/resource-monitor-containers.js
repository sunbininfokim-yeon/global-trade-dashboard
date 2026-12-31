// 자원 모니터 › 항만 › 컨테이너 (window.ResourceMonitorContainers)
//
// Which ports: container_ports_v1.json. World ports are the ones the liner lane data
// (global_lanes_v1.json) knows, plus ports without lanes: every port with regular calls in
// Korea, Türkiye, India and China (local), and the busy ones elsewhere (more).
// Calls and tonnes: IMF PortWatch (resource_ports_v1.json), read by portid.
// Lanes: shortest sea path between representative ports, weighted by reported trade
// (global_trade_mix_v1.json), as in the 해운 menu. They are not carrier services.
//
// Rules kept here:
//  - a port without lane data says so; no lane is guessed from distance;
//  - PortWatch tonnes come from draught, for the whole port. They are never turned into TEU;
//  - depth only: no container ship class is judged, there is no sourced class table;
//  - weather is values only (container_weather_v1.json). port_weather_v1.json judges bulk
//    terminals and is not used; no official limit is confirmed for these container terminals.
//  - congestion only where an official count of waiting container ships exists
//    (container_queue_v1.json). Arrivals against usual are shown apart: they did not follow
//    the real queue where both are known, so they are never called congestion.
(() => {
    const X = window.ResourceMonitorDetail;
    const LIST = 'container_ports_v1.json';
    const LANES = 'global_lanes_v1.json';
    const MIX = 'global_trade_mix_v1.json';
    const DETOUR = 'cascade_lanes_v1.json';
    const LIMITS = 'port_limits_v1.json';
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const num = (v) => Number(v).toLocaleString('ko-KR', { maximumFractionDigits: 1 });
    const NONE = '<span class="rm-dim">없음</span>';

    // The liner trades of the 해운 menu (shipping.js ROUTE_PICKS) plus the intra-Asia one.
    // `n`: how many of a trade's lanes the opening map draws.
    const TRADES = [
        ['asia_na', '아시아 ↔ 북미', 'east_asia', 'north_america', 6], ['asia_eu', '아시아 ↔ 유럽', 'east_asia', 'europe', 6],
        ['eu_na', '유럽 ↔ 북미', 'europe', 'north_america', 5], ['asia_in', '아시아 역내', 'east_asia', 'east_asia', 4],
        ['asia_me', '아시아 ↔ 중동', 'east_asia', 'middle_east', 2], ['asia_sa', '아시아 ↔ 인도', 'east_asia', 'south_asia', 2],
        ['asia_la', '아시아 ↔ 중남미', 'east_asia', 'latin_america', 3], ['asia_af', '아시아 ↔ 아프리카', 'east_asia', 'africa', 3],
        ['asia_oc', '아시아 ↔ 오세아니아', 'east_asia', 'oceania', 2], ['na_la', '북미 ↔ 중남미', 'north_america', 'latin_america', 3],
        ['eu_la', '유럽 ↔ 중남미', 'europe', 'latin_america', 3], ['eu_af', '유럽 ↔ 아프리카', 'europe', 'africa', 3],
    ].map(([id, label, a, b, n]) => ({ id, label, a, b, n }));
    const LOCAL = ['KOR', 'TUR', 'IND', 'CHN'];
    const SEAS = [['pacific', '태평양'], ['indian', '인도양·중동'], ['atlantic', '대서양·지중해']];
    let pick = 'all'; // all | trade id | iso:XXX | sea:xxx

    // Fetched apart from the other files: it is read again every hour, and the list works without it.
    let wx = null;
    const loadWeather = () => fetch('/public/data/container_weather_v1.json', { cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw new Error(`container weather ${r.status}`); return r.json(); })
        .then((d) => { if (d.schema !== 'container_weather_v1') throw new Error('container weather schema'); wx = d; })
        .catch((e) => { console.error('[ResourceMonitor]', e); }); // an older copy stays; weather() checks its age
    let q = null;
    const loadQueue = () => fetch('/public/data/container_queue_v1.json', { cache: 'no-cache' })
        .then((r) => { if (!r.ok) throw new Error(`container queue ${r.status}`); return r.json(); })
        .then((d) => { if (d.schema !== 'container_queue_v1') throw new Error('container queue schema'); q = d; })
        .catch((e) => { console.error('[ResourceMonitor]', e); });
    const FILES = [LIST, LANES, MIX, DETOUR];
    const load = () => Promise.all([X.loadPorts(), X.loadAll(FILES), wx ? null : loadWeather(), q ? null : loadQueue()]);
    const settled = () => X.portsReady() && FILES.every((f) => X.peek(f) !== undefined);
    const ready = () => settled() && !!(X.peek(LIST) && X.allPorts().length);

    let cache = { key: [], ports: [], lanes: [], nodes: new Map(), region: new Map(), regions: [] };
    const model = () => {
        const all = X.allPorts();
        const key = [X.peek(LIST), all, X.peek(LANES), X.peek(MIX)];
        if (key.every((k, i) => k === cache.key[i])) return cache;
        const [list, , L, mix] = key;
        const byId = new Map(all.map((p) => [p.portid, p]));
        const regions = mix?.trade_lanes?.groups || [];
        const region = new Map(regions.flatMap((g) => g.members.map((iso) => [iso, g.id])));
        const ports = (list?.ports || []).map((c) => {
            const p = byId.get(c.portid);
            return p && { ...p, ...c, name: c.name_ko || c.name, original: c.name, calls: p.year?.container?.calls ?? null, box: p.year?.container || null, _t: p.year?.container?.calls || 0 };
        }).filter(Boolean).sort((a, b) => b._t - a._t);
        const nodes = new Map((L?.ports || []).map((n) => [n.node, n]));
        const lanes = new Map((L?.lanes || []).filter((l) => !l.overland && l.path?.length > 1).map((l) => [`${l.a}|${l.b}`, { ...l, t: 0 }]));
        for (const p of mix?.pairs || []) for (const g of p.legs || []) {
            const l = lanes.get(`${g.a}|${g.b}`) || lanes.get(`${g.b}|${g.a}`);
            if (l) l.t += (p.container_core_t_est_annualized || 0) * g.share;
        }
        const rows = [...lanes.values()].filter((l) => l.t > 0).sort((a, b) => b.t - a.t);
        for (const l of rows) {
            const [a, b] = [region.get(nodes.get(l.a)?.iso3), region.get(nodes.get(l.b)?.iso3)];
            l.trade = TRADES.find((t) => (t.a === a && t.b === b) || (t.a === b && t.b === a))?.id || null;
        }
        cache = { key, ports, lanes: rows, nodes, region, regions };
        return cache;
    };
    const find = (id) => model().ports.find((p) => p.portid === id) || null;
    const tradeOf = (id) => TRADES.find((t) => t.id === id) || null;
    const isoOf = () => (pick.startsWith('iso:') ? pick.slice(4) : null);
    const seaOf = () => SEAS.find(([id]) => pick === `sea:${id}`) || null;
    const inTrade = (p, t) => p.tier === 'liner' && [t.a, t.b].includes(model().region.get(p.iso3));
    const ports = () => {
        const { ports: all } = model();
        const iso = isoOf();
        const t = tradeOf(pick);
        const sea = seaOf();
        return iso ? all.filter((p) => p.iso3 === iso) : sea ? all.filter((p) => p.sea === sea[0]) : t ? all.filter((p) => inTrade(p, t)) : all;
    };
    const hasCountry = (iso) => model().ports.some((p) => p.iso3 === iso);
    const setPick = (v) => { pick = tradeOf(v) || SEAS.some(([id]) => v === `sea:${id}`) || (v.startsWith('iso:') && hasCountry(v.slice(4))) ? v : 'all'; };

    /** Lanes to draw: of the open port, else of the picked trade or country. */
    const lanes = (portid) => {
        const { lanes: all, nodes } = model();
        const p = portid ? find(portid) : null;
        const iso = isoOf();
        const sea = seaOf()?.[0];
        const inSea = new Set(sea ? model().ports.filter((x) => x.node && x.sea === sea).map((x) => x.node) : []);
        const rows = p ? all.filter((l) => p.node && (l.a === p.node || l.b === p.node))
            : iso ? all.filter((l) => nodes.get(l.a)?.iso3 === iso || nodes.get(l.b)?.iso3 === iso).slice(0, 30)
                : sea ? all.filter((l) => inSea.has(l.a) || inSea.has(l.b)).slice(0, 40)
                : tradeOf(pick) ? all.filter((l) => l.trade === pick).slice(0, 40)
                    : TRADES.flatMap((t) => all.filter((l) => l.trade === t.id).slice(0, t.n));
        const max = Math.max(1, ...rows.map((l) => l.t));
        return rows.map((l) => ({ ...l, w: 0.8 + 4 * Math.sqrt(l.t / max) }));
    };
    /** The Cape routes the data has for Asia–Europe: Shanghai to Rotterdam and to Genoa. */
    const detours = (portid) => (pick === 'asia_eu' && !portid ? (X.peek(DETOUR)?.lanes || []).filter((l) => l.role === 'affected_detour').map((l) => ({ ...l, w: 2 })) : []);
    const nodeKo = (id) => model().nodes.get(id)?.port_ko || id;
    const corridorKo = (id) => X.peek(LANES)?.corridors?.find((c) => c.id === id)?.name_ko || id;
    /** Straits far below what these shortest paths imply: ships there are going another way. */
    const avoided = (rows) => {
        const low = new Set((X.peek(MIX)?.observed_check?.corridors || []).filter((c) => c.vs_baseline < 0.67).map((c) => c.id));
        return [...new Set(rows.flatMap((l) => l.corridors || []))].filter((id) => low.has(id));
    };
    const avoidedHtml = (rows) => {
        const ids = avoided(rows);
        return ids.length ? `<p class="rm-small rm-warn">${ids.map((id) => esc(corridorKo(id))).join(', ')}: 최근 1년 컨테이너선 통과량이 이 항로대로 다닐 때보다 크게 적습니다. 그려진 선이 실제 경로와 다를 수 있습니다.</p>` : '';
    };

    const period = () => {
        const f = X.portFile();
        return f?.window?.since ? `${f.window.since}부터 ${f.window.days}일` : '기간 미확인';
    };
    const SOURCE = '<a href="https://portwatch.imf.org/" target="_blank" rel="noopener">IMF PortWatch</a>';
    const TONS_NOTE = '톤은 컨테이너선의 흘수로 추정한 항만 전체 값이며 컨테이너 개수(TEU)가 아닙니다.';
    const LANE_NOTE = '항로선은 구역별 대표 항만 사이의 최단 바닷길입니다. 선사의 실제 노선이나 기항 순서가 아닙니다.';
    const LOCAL_NOTE = '로컬항과 추가 항만은 정기선 항로 자료에 없어 항로선이 없습니다. 큰 배가 들르지 않는다는 뜻은 아닙니다.';
    const TIER = { liner: '정기선 주요 기항지', local: '로컬항', more: '추가 항만' };
    const tier = (p) => (p.tier === 'liner' ? '' : `<span class="rm-tag rm-tag-fac">${TIER[p.tier]}</span>`);

    // ---- list -----------------------------------------------------------
    const chip = (id, label, n) => `<button type="button" class="ec-filter${pick === id ? ' is-on' : ''}" data-rm-cpick="${id}" aria-pressed="${pick === id}">${esc(label)}${n == null ? '' : `<span>${n}</span>`}</button>`;
    const rowHtml = (nameOf) => (p, i) => `<li><button type="button" class="ec-country" data-rm-wport="${esc(p.portid)}" data-rm-wiso="${p.iso3}"><span class="rm-rank-n">${i + 1}</span>
        <span class="ec-name">${esc(p.name)} ${tier(p)}<br><span class="rm-dim">${esc(nameOf(p.iso3))}${p.box ? ` · 수입 ${X.tons(p.box.import_t)} · 수출 ${X.tons(p.box.export_t)}` : ''}<br>${nowLine(p)}${flowLine(p)}</span>${queueBadge(p)}</span><span class="rm-count">${p.calls == null ? '없음' : `${num(p.calls)}회`}</span></button></li>`;
    const group = (title, list, nameOf) => (list.length ? `<h4>${esc(title)} <span class="rm-tag">${list.length}곳</span></h4><ol class="rm-rank">${list.map(rowHtml(nameOf)).join('')}</ol>` : '');
    const laneList = (rows, limit = 10) => (rows.length ? `<ul class="rm-dest">${rows.slice(0, limit).map((l) => `<li><span class="rm-dest-h"><b>${esc(nodeKo(l.a))} ↔ ${esc(nodeKo(l.b))}</b><span>${X.tons(l.t)}</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, l.t / rows[0].t * 100).toFixed(1)}%"></i></span>
        <span class="rm-dim">약 ${num(l.distance_nm)}해리${l.corridors?.length ? ` · ${l.corridors.map((c) => esc(corridorKo(c))).join(', ')}` : ''}</span></li>`).join('')}</ul>` : '<p class="rm-small rm-dim">항로 자료 없음</p>');
    const listHtml = (nameOf) => {
        if (!settled()) return '<p class="ec-empty">컨테이너 항만을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
        if (!ready()) return '<p class="ec-warn">컨테이너 항만 자료를 불러오지 못했습니다.</p>';
        const m = model();
        const local = (iso) => m.ports.filter((p) => p.tier === 'local' && p.iso3 === iso);
        const more = m.ports.filter((p) => p.tier === 'more');
        const sea = seaOf();
        const fold = (title, list) => (list.length ? `<details class="rm-refs"><summary>${esc(title)} ${list.length}곳</summary><ol class="rm-rank">${list.map(rowHtml(nameOf)).join('')}</ol></details>` : '');
        const rule = `<p class="rm-small rm-dim">로컬항은 연 ${X.peek(LIST).local_min_calls}회 이상, 추가 항만은 연 ${X.peek(LIST).more_min_calls}회 이상 컨테이너선이 들른 곳입니다. ${LOCAL_NOTE}</p>`;
        const iso = isoOf();
        const t = tradeOf(pick);
        const shown = ports();
        const rows = lanes();
        const liner = m.ports.filter((p) => p.tier === 'liner');
        const regionKo = (id) => m.regions.find((g) => g.id === id)?.name_ko || id;
        const inRegion = (list, id) => list.filter((p) => m.region.get(p.iso3) === id);
        const body = iso || sea ? `${Object.entries(TIER).map(([k, title]) => group(title, shown.filter((p) => p.tier === k), nameOf)).join('')}${shown.some((p) => p.tier !== 'liner') ? rule : ''}`
            : t ? [...new Set([t.a, t.b])].map((r) => group(regionKo(r), inRegion(shown, r), nameOf)).join('')
                : `${group('정기선 주요 기항지', liner, nameOf)}${LOCAL.map((c) => fold(`${nameOf(c)} 로컬항`, local(c))).join('')}${SEAS.map(([id, title]) => fold(`${title} 추가 항만`, more.filter((p) => p.sea === id))).join('')}${rule}`;
        return `<div class="ec-filters rm-types" role="group" aria-label="정기선 항로"><span class="rm-chip-l">항로</span>${chip('all', '전체')}${TRADES.map((x) => chip(x.id, x.label)).join('')}</div>
            <div class="ec-filters rm-types" role="group" aria-label="나라별 항만"><span class="rm-chip-l">나라</span>${LOCAL.map((c) => chip(`iso:${c}`, nameOf(c), m.ports.filter((p) => p.iso3 === c).length)).join('')}${iso && !LOCAL.includes(iso) ? chip(pick, nameOf(iso), shown.length) : ''}</div>
            <div class="ec-filters rm-types" role="group" aria-label="바다별 항만"><span class="rm-chip-l">바다</span>${SEAS.map(([id, title]) => chip(`sea:${id}`, title, m.ports.filter((p) => p.sea === id).length)).join('')}</div>
            <p class="rm-summary">${iso ? `<b>${esc(nameOf(iso))}</b> 컨테이너 항만 <b>${shown.length}</b>곳` : sea ? `<b>${sea[1]}</b> 컨테이너 항만 <b>${shown.length}</b>곳` : t ? `<b>${esc(t.label)}</b> 주요 기항지 <b>${shown.length}</b>곳` : `컨테이너 항만 <b>${m.ports.length}</b>곳 · 주요 기항지 <b>${liner.length}</b> · 로컬항 <b>${m.ports.length - liner.length - more.length}</b> · 추가 항만 <b>${more.length}</b>`}</p>
            <p class="rm-small rm-dim">숫자는 1년간 컨테이너선 기항 수입니다. 바람과 파고는 현재 예보값입니다.</p>
            ${iso || sea || t ? '' : queueList(nameOf)}
            ${body}
            <h4>${iso ? '이 나라를 오가는 항로' : '큰 항로'} <span class="rm-tag">컨테이너 화물 추정, 양방향</span></h4>${laneList([...rows].sort((a, b) => b.t - a.t))}
            ${avoidedHtml(rows)}${detours().length ? '<p class="rm-small">주황 선은 희망봉으로 돌아가는 상하이–로테르담, 상하이–제노바 항로입니다.</p>' : ''}
            <p class="rm-small rm-dim">${LANE_NOTE} 항로의 화물량은 나라 사이 교역 통계를 나눈 추정입니다. ${TONS_NOTE} 기준 기간 ${esc(period())}. 출처 ${SOURCE}, <a href="https://comtradeplus.un.org/" target="_blank" rel="noopener">UN Comtrade</a> 가공</p>`;
    };

    // ---- one port -------------------------------------------------------
    // ---- congestion and arrivals ----------------------------------------
    const GRADES = ['', '원활', '정상', '주의', '혼잡', '심각'];
    const GRADE_FILL = [null, [45, 212, 191, 240], [45, 212, 191, 240], [250, 204, 21, 240], [251, 146, 60, 240], [251, 85, 100, 240]];
    const ageDays = (day) => (Date.now() - Date.parse(`${day}T00:00:00Z`)) / 864e5;
    /** The official count of waiting ships, while it is recent enough for how often it comes out. */
    const queueOf = (p) => {
        const x = q?.queue?.[p.portid];
        return x && GRADES[x.grade] && ageDays(x.day) >= -1 && ageDays(x.day) < (x.cadence === 'weekly' ? 30 : 4) ? x : null;
    };
    const flowOf = (p) => {
        const x = q?.arrivals?.[p.portid];
        return x && ageDays(x.end) >= 0 && ageDays(x.end) < 21 ? x : null;
    };
    const badge = (x) => `<b class="rm-pressure" data-grade="${x.grade}">혼잡도 ${GRADES[x.grade]}</b>`;
    const queueBadge = (p) => { const x = queueOf(p); return x ? ` ${badge(x)}` : ''; };
    const FLOW = { more: '평소보다 많음', less: '평소보다 적음', usual: '평소 범위' };
    const flowLine = (p) => { const x = flowOf(p); return x?.label && x.label !== 'usual' ? ` · 입항 ${FLOW[x.label]}` : ''; };
    const queueList = (nameOf) => {
        const list = model().ports.filter(queueOf);
        return list.length ? group('혼잡도를 볼 수 있는 항만', list, nameOf) : '';
    };
    const queueHtml = (p) => {
        const kv = (k, v) => `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>`;
        const x = queueOf(p);
        const f = flowOf(p);
        const weekly = x?.cadence === 'weekly';
        const top = x ? Math.max(1, ...x.series.map((r) => r[1])) : 1;
        const last = x ? x.series.slice(weekly ? -26 : -30) : [];
        return `<h4>혼잡도</h4>${x ? `<p><b class="rm-pressure" data-grade="${x.grade}">${GRADES[x.grade]}</b> <b>선석을 기다리는 컨테이너선 ${num(x.count)}척</b></p>
            <div class="rm-qbars" role="img" aria-label="최근 대기 척수. 최대 ${num(Math.max(...last.map((r) => r[1])))}척">${last.map(([d, n]) => `<i style="height:${Math.max(3, n / top * 100).toFixed(0)}%" title="${esc(d)} ${n}척"></i>`).join('')}</div>
            ${kv('자료 날짜', `${esc(x.day)} <span class="rm-dim">${weekly ? '주 1회 자료' : '매일 자료'}</span>`)}${kv('평소', `${num(x.base)}척 <span class="rm-dim">${weekly ? `지난 ${x.n}주` : `지난 ${x.n}일`} 중간값</span>`)}${kv('단계 기준', `주의 ${x.cuts[1]}척, 혼잡 ${x.cuts[2]}척, 심각 ${x.cuts[3]}척부터`)}
            <p class="rm-small rm-dim">이 항만의 과거와 비교한 상대 단계입니다. 척수가 적어도 평소보다 많으면 단계가 올라가며, 다른 항만과 비교할 수 없습니다. 기다린 시간은 자료에 없습니다. 출처 <a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.source)}</a></p>`
        : '<p class="rm-small rm-dim">혼잡도 자료 없음. 이 항만에서 기다리는 컨테이너선 수를 매일이나 매주 공개하는 자료를 아직 연결하지 못했습니다.</p>'}
            <h4>입항 흐름</h4>${f ? `${kv('최근 7일', `<b>${num(f.last)}회</b>${f.label ? ` · ${FLOW[f.label]}` : ''}`)}${kv('평소 7일', `${num(f.base)}회${f.pct == null ? '' : ` <span class="rm-dim">(${f.pct > 0 ? '+' : ''}${f.pct}%)</span>`}`)}${kv('자료 끝', esc(f.end))}
            <p class="rm-small rm-dim">${f.label ? '평소는 직전 8주의 중간값입니다. 평소와 15% 넘게 차이 나고 지난 1년에서도 드문 수준일 때만 많음, 적음으로 표시합니다. 연말연시 같은 휴일에도 줄어듭니다.' : '기항이 적어 평소와 비교하지 않습니다.'} 혼잡도가 아닙니다. 대기 선박 수가 공개된 미국 두 항만에서 견줘 보니 입항 횟수는 대기와 함께 움직이지 않았습니다. 출처 ${SOURCE}</p>` : '<p class="rm-small rm-dim">최근 입항 자료 없음</p>'}`;
    };
    const weatherHtml = (p) => {
        const w = weather(p);
        const wrap = (b) => `<div class="rm-wx" data-rm-cweather><div class="rm-wx-top"><b>항만 날씨</b>${w ? `<span>${stamp(w.t)} KST</span>` : ''}</div>${b}</div>`;
        if (!w) return wrap('<p class="rm-small rm-dim">최신 날씨 예보가 없습니다.</p>');
        const { site, rows, t } = w;
        const cells = ([wind, gust, vis, rain, wave, period]) => [['풍속', val(wind, 'm/s')], ['돌풍', val(gust, 'm/s')], ['유의파고', val(wave, 'm')], ['파주기', val(period, '초')], ['강수', val(rain, 'mm')], ['시정', val(vis == null ? null : vis / 1000, 'km')]];
        const today = kst(t).slice(0, 10);
        const days = site.days.filter((d) => kst(d[0]).slice(0, 10) > today).slice(0, 7);
        const table = (head, list) => `<table class="rm-metrics rm-cwx"><thead><tr><th>${head}</th><th>풍속</th><th>돌풍</th><th>파고</th><th>강수</th></tr></thead><tbody>${list.map(([name, r]) => `<tr><td>${name}</td>${[r[0], r[1], r[4], r[3]].map((v) => `<td class="rm-num">${val(v, '')}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
        return wrap(`<div class="rm-wx-values">${cells(rows[0]).map(([k, v]) => `<span>${k} <b>${v}</b></span>`).join('')}</div>
            ${site.fallback ? '<p class="rm-banner">갱신에 실패해 이전 예보를 보여줍니다.</p>' : ''}
            <details><summary>앞으로 24시간</summary>${table('시각', rows.slice(0, 24).map((r, i) => [stamp(t + i * 3600), r]))}</details>
            <h4>날짜별 가장 나쁜 값</h4>${table('날짜', days.map(([d, ...r], i) => [`${i + 1}일 후 <span class="rm-dim">${stamp(d).slice(0, 5)}</span>`, r]))}
            <p class="rm-small rm-dim">단위는 풍속·돌풍 m/s, 파고 m, 강수 mm입니다. 날짜는 한국 시간 0~24시이며 풍속·돌풍·파고는 그날 최댓값, 강수는 합계입니다. 날짜마다 값이 나온 시각은 서로 다를 수 있습니다.</p>
            <p class="rm-small rm-dim">접안이나 하역이 가능한지는 판정하지 않습니다. 이 항만의 컨테이너 부두에 적용할 공식 기준을 확인하지 못했습니다.</p>
            ${site.sea_grid ? '' : '<p class="rm-small">가까운 바다 격자가 없어 파고와 파주기가 없습니다.</p>'}
            ${sourceHtml(site)}`);
    };
    const kst = (t) => new Date((t + 32400) * 1000).toISOString();
    const stamp = (t) => `${kst(t).slice(5, 10).replace('-', '/')} ${kst(t).slice(11, 13)}시`;
    const val = (v, unit) => (Number.isFinite(v) ? `${num(v)}${unit && ` ${unit}`}` : '없음');
    /** The forecast row of this hour and those after it; null when the file is over 30 hours old. */
    const weather = (p) => {
        const site = wx?.ports?.[p.portid];
        if (!site) return null;
        const t = Math.floor(Date.now() / 3600000) * 3600;
        const i = (t - site.start) / 3600;
        return i >= 0 && i < 30 && site.hours[i]?.[0] != null ? { site, t, rows: site.hours.slice(i) } : null;
    };
    const nowLine = (p) => {
        const r = weather(p)?.rows[0];
        return r ? `바람 ${val(r[0], 'm/s')} · 파고 ${val(r[4], 'm')}` : '날씨 예보 없음';
    };
    /** The same grid cells and models on the source's own page. */
    const sourceHtml = (s) => {
        const url = (path, cell, hourly, model) => `https://open-meteo.com/en/docs${path}?latitude=${cell[1]}&longitude=${cell[0]}&hourly=${hourly}&models=${model}&timezone=Asia%2FTokyo&forecast_days=8`;
        const links = [[`${url('', s.air_grid, 'wind_speed_10m,wind_gusts_10m,visibility,precipitation', 'gfs_global')}&wind_speed_unit=ms#api_response`, '바람·강수·시정 예보'],
            ...(s.sea_grid ? [[`${url('/marine-weather-api', s.sea_grid, 'wave_height,wave_period', s.waveModel || 'ecmwf_wam')}#api_response`, '파도 예보']] : [])];
        return `<div class="rm-wx-src"><span>이 항만 날씨 원본</span>${links.map(([u, l]) => `<a href="${esc(u)}" target="_blank" rel="noopener">${l} ↗</a>`).join('')}<small>Open-Meteo · 바람 격자 ${num(s.air_grid[2])}km${s.sea_grid ? `, 파도 격자 ${num(s.sea_grid[2])}km 거리` : ' 거리'}</small></div>`;
    };
    const lanesHtml = (p) => {
        if (!p.node) return '<h4>지나는 항로</h4><p class="rm-small rm-dim">항로 자료 없음. 정기선 항로 자료에 이 항만이 들어 있지 않습니다.</p>';
        const { nodes, region, regions } = model();
        const rows = lanes(p.portid);
        if (!rows.length) return '<h4>지나는 항로</h4><p class="rm-small rm-dim">항로 자료 없음</p>';
        const by = new Map();
        for (const l of rows) {
            const far = l.a === p.node ? l.b : l.a;
            const r = region.get(nodes.get(far)?.iso3);
            if (!by.has(r)) by.set(r, []);
            by.get(r).push({ far, l });
        }
        const sum = (list) => list.reduce((s, x) => s + x.l.t, 0);
        const max = Math.max(...[...by.values()].map(sum));
        return `<h4>지나는 항로 <span class="rm-tag">컨테이너 화물 추정, 양방향</span></h4>
            ${p.rep ? '' : `<p class="rm-small">같은 구역의 대표 항만 <b>${esc(nodeKo(p.node))}</b> 기준입니다. 이 항만만의 물량이 아닙니다.</p>`}
            <ul class="rm-dest">${[...by].sort((a, b) => sum(b[1]) - sum(a[1])).map(([r, list]) => `<li><span class="rm-dest-h"><b>${esc(regions.find((g) => g.id === r)?.name_ko || r)}</b><span>${X.tons(sum(list))}</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, sum(list) / max * 100).toFixed(1)}%"></i></span>
                <span class="rm-dim">${list.map((x) => esc(nodeKo(x.far))).join(', ')}</span></li>`).join('')}</ul>
            ${avoidedHtml(rows)}<p class="rm-small rm-dim">${LANE_NOTE} 화물량은 나라 사이 교역 통계를 구역별로 나눈 추정입니다. 출처 UN Comtrade 가공</p>`;
    };
    const DEPTH = { cargo_pier: '화물 부두', channel: '진입 수로', anchorage: '정박지' };
    const DOUBT = ['wpi_contradiction', 'implausible_wpi_value', 'wpi_port_shared', 'wpi_vs_official'];
    const depthHtml = (p) => {
        const file = X.peek(LIMITS);
        const L = file?.ports?.[p.portid];
        const kv = (k, v) => `<div class="rm-kv"><span>${esc(k)}</span><span>${v}</span></div>`;
        const metres = (e) => Object.entries(DEPTH).filter(([k]) => e.depth_m?.[k]).map(([k, ko]) => `${ko} ${num(e.depth_m[k])}m${e.coded?.includes(k) ? ' 이상' : ''}`).join('<br>');
        const official = (L?.official || []).filter((o) => o.item === 'depth' && !o.cargo);
        const wpi = L ? [L, ...(L.wpi_parts || [])].filter(metres) : [];
        if (!official.length && !wpi.length) return '<h4>수심</h4><p class="rm-small rm-dim">수심 자료 없음</p>';
        const s = file.sources?.wpi;
        const doubt = wpi.length && (file.review || []).some((r) => r.portid === p.portid && DOUBT.includes(r.code));
        return `<h4>수심</h4>${official.map((o) => kv(o.waterway ? '수로' : '부두', `${num(o.value)}m <span class="rm-dim">${esc(o.terminal)} · ${esc(o.as_of || '')}</span>${o.url ? ` <a href="${esc(o.url)}" target="_blank" rel="noopener">원문</a>` : ''}`)).join('')}
            ${wpi.map((e) => kv(e === L ? '항만 전체' : e.wpi_name, metres(e))).join('')}
            ${doubt ? '<p class="rm-small rm-warn">이 항만은 목록의 값이 서로 맞지 않습니다.</p>' : ''}
            <p class="rm-small rm-dim">${wpi.length ? '컨테이너 부두만 따로 잰 값이 아니며, 오래된 값이 섞여 실제보다 얕게 적힌 항만이 있습니다. ' : ''}들어올 수 있는 컨테이너선 크기는 판정하지 않습니다.${wpi.length && s ? ` 출처 <a href="${esc(s.terms_url || s.url)}" target="_blank" rel="noopener">NGA World Port Index</a> ${esc(s.release || '')}` : ''}</p>`;
    };
    const detailHtml = (p, nameOf) => {
        const kv = (k, v) => `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>`;
        const latest = X.portFile()?.countries?.find((c) => c.iso3 === p.iso3)?.latest_date;
        return `<div class="rm-detail"><p class="rm-type"><i class="rm-dot ${p.tier === 'liner' ? 'rm-dot-port' : 'rm-dot-cport'}"></i>컨테이너 항만 · ${TIER[p.tier]}</p><h3>${esc(p.name)}</h3>
            <p class="rm-small rm-dim">${p.original === p.name ? '' : `${esc(p.original)} · `}${esc(nameOf(p.iso3))}</p>
            ${queueHtml(p)}${weatherHtml(p)}
            <h4>컨테이너선 실적 <span class="rm-tag">1년</span></h4>
            ${kv('기항 수', p.calls == null ? NONE : `<b>${num(p.calls)}회</b>`)}${kv('수입 추정', p.box ? X.tons(p.box.import_t) : NONE)}${kv('수출 추정', p.box ? X.tons(p.box.export_t) : NONE)}
            ${kv('기준 기간', `${esc(period())}${latest ? `<br><span class="rm-dim">이 나라의 최근 관측 ${esc(latest)}</span>` : ''}`)}
            <p class="rm-small rm-dim">${TONS_NOTE} 출처 ${SOURCE}</p>
            ${lanesHtml(p)}${depthHtml(p)}</div>`;
    };

    // ---- map ------------------------------------------------------------
    const layers = (h, D, portLayer, portid) => {
        if (!ready()) return [];
        const cape = detours(portid);
        return [D.laneLayer(h, lanes(portid)), ...(cape.length ? [D.laneLayer(h, cape, [251, 146, 60], 200).clone({ id: 'resource-monitor-lanes-detour', pickable: false })] : []), portLayer(ports().map((p) => { const x = queueOf(p); return x ? { ...p, fill: GRADE_FILL[x.grade] } : p; }))];
    };
    const tip = (p, nameOf) => `<div class="tooltip-title">${esc(p.name)}</div><div class="tooltip-stat"><span>${TIER[p.tier]}</span><span>${esc(nameOf(p.iso3))}</span></div>
        <div class="tooltip-stat"><span>컨테이너선 기항(1년)</span><span>${p.calls == null ? '없음' : `${num(p.calls)}회`}</span></div>
        <div class="tooltip-stat"><span>현재 예보</span><span>${nowLine(p)}</span></div>${queueOf(p) ? `<div class="tooltip-stat"><span>혼잡도</span><span>${GRADES[queueOf(p).grade]} · 대기 ${num(queueOf(p).count)}척</span></div>` : ''}`;
    const laneTip = (l) => `<div class="tooltip-title">${esc(nodeKo(l.a))} ↔ ${esc(nodeKo(l.b))}</div><div class="tooltip-stat"><span>컨테이너 화물(연, 추정)</span><span>${X.tons(l.t)}</span></div>
        <div class="tooltip-stat"><span>최단 바닷길</span><span>약 ${num(l.distance_nm)}해리</span></div>`;
    const legendHtml = () => `<div class="rm-leg"><span><i class="rm-dot rm-dot-port"></i>정기선 주요 기항지(크기 = 기항 수)</span>${ports().some((p) => p.tier !== 'liner') ? '<span><i class="rm-dot rm-dot-cport"></i>로컬·추가 항만</span>' : ''}${ports().some(queueOf) ? `<span>원 안 색 = 혼잡도</span>${[2, 3, 4, 5].map((g) => `<span><i class="rm-dot" style="--c:rgb(${GRADE_FILL[g].slice(0, 3).join(',')})"></i>${GRADES[g]}</span>`).join('')}` : ''}<span><i class="rm-sw rm-sw-lane"></i>항로(최단 바닷길, 굵기 = 화물 추정)</span>${detours().length ? '<span><i class="rm-sw rm-sw-lane" style="background:rgb(251,146,60)"></i>희망봉 우회</span>' : ''}</div>`;
    /** Bounds of the picked country's ports; null for the world and the trades. */
    const bounds = () => {
        const at = isoOf() ? ports().map((p) => p.coordinates) : [];
        if (!at.length) return null;
        const xs = at.map((c) => c[0]);
        const ys = at.map((c) => c[1]);
        return [[Math.min(...xs) - 1.5, Math.min(...ys) - 1.5], [Math.max(...xs) + 1.5, Math.max(...ys) + 1.5]];
    };

    window.ResourceMonitorContainers = { load, loadWeather, loadQueue, weather, queueOf, flowOf, settled, ready, ports, find, lanes, detours, hasCountry, setPick, pick: () => pick, reset: () => { pick = 'all'; }, listHtml, detailHtml, layers, tip, laneTip, legendHtml, bounds, TRADES };
})();
