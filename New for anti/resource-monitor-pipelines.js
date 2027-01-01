// 자원 모니터 › 파이프라인 레이어 (window.ResourceMonitorPipes)
//
// Data: public/data/pipelines/ (scripts/pipelines/build_pipelines.py, from GEM
// GGIT/GOIT). routes_v1.json = the lines on the map; countries/<ISO3>.json =
// every pipeline row for one country, list only.
//
// GEM schematic records stay in country lists. Capacity is per segment.
// GEM has no onshore/offshore field: its sea legs are our estimate against a
// coastline and are always labelled 추정. Korea's come from KOGAS's map.

// South Korea is not in GEM: korea_v1.json (build_korea.py) is a schematic
// followed on KOGAS's network map. Its routes carry `national` and cite KOGAS.
//
// World view: the named routes (Korean names, grouped segments) + other
// cross-border and large lines. Country view: every line in that country's file.
(() => {
    const DIR = '/public/data/pipelines';
    const FUEL = { gas: { ko: '가스', color: [56, 189, 248] }, oil: { ko: '원유', color: [251, 191, 36] }, ngl: { ko: 'NGL', color: [163, 230, 53] } };
    const STATUS = { operating: '가동', construction: '건설 중', proposed: '계획', idle: '유휴', mothballed: '가동 중단(보존)', retired: '폐쇄', mixed: '구간마다 다름' };
    const SOLID = new Set(['operating', 'mixed']);
    const ACC = { very_high: ['매우 높음(수 m 이내)', 235], high: ['높음(지도에서 따라 그림)', 230], medium: ['중간(직선은 아니나 추적 전)', 200], low: ['낮음(대략적인 경로)', 120], very_low: ['매우 낮음(직선·모식도)', 85] };
    const weak = (r) => r.accuracy === 'low' || r.accuracy === 'very_low';
    const PAGE = 40;
    const RISK = [248, 113, 113];

    let data = null;
    let korea = null; // optional: the layer works without it
    let flows = null; // optional: what actually moved (build_flows.py)
    let pending = null;
    const lists = new Map(); // iso -> rows
    const loading = new Map(); // iso -> promise
    const rowsById = new Map(); // GEM id -> drawable route built from a list row
    let legs = [];
    let risks = [];

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (n, d = 1) => Number(n).toLocaleString('ko-KR', { maximumFractionDigits: d });
    const get = (p) => fetch(`${DIR}/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });

    /** A list row in the shape the named routes have. */
    const asRoute = (r) => ({
        key: r.id, name_ko: r.name, name: r.segment || '', fuel: r.fuel, status: r.status, countries: r.countries, gem_ids: [r.id], accuracy: r.accuracy,
        legs: (r.legs || []).map(([sea, path]) => ({ sea: !!sea, path })), has_sea: (r.legs || []).some((l) => l[0]), boed: r.capacity_review ? null : r.boed, bcm: r.bcm,
        capacity: [{ capacity: r.capacity, unit: r.unit }], capacity_review: r.capacity_review, start: r.start, stop: r.stop, updated: r.updated,
        km: r.km, shape_km: r.shape_km, from: r.from, to: r.to, owner: r.owner,
    });
    const linesOf = (route) => route.legs.map((leg) => ({ route, sea: leg.sea, path: leg.path }));
    const countryLegs = new Map();

    const load = () => {
        pending = pending || Promise.all([get('routes_v1.json'), get('korea_v1.json').catch((e) => { console.error('[Pipelines]', e); return null; }), get('flows_v1.json').catch((e) => { console.error('[Pipelines]', e); return null; })]).then(([d, kr, fl]) => {
            data = d;
            flows = fl;
            korea = kr;
            const own = (kr?.routes || []).map((r) => ({ name: '', gem_ids: [], capacity: [], ...r }));
            for (const r of own) rowsById.set(r.key, r);
            for (const r of d.others) rowsById.set(r.id, asRoute(r));
            legs = [...d.routes, ...own, ...d.others.map((r) => rowsById.get(r.id))].flatMap(linesOf);
            risks = d.routes.flatMap((route) => (route.risks || []).map((risk) => ({ route, risk })));
            return d;
        }).catch((e) => { console.error('[Pipelines]', e); pending = null; return null; });
        return pending;
    };
    const loadCountry = (iso) => {
        if (lists.has(iso)) return Promise.resolve(lists.get(iso));
        if (!data?.country_counts?.[iso]) return Promise.resolve(null);
        if (!loading.has(iso)) {
            loading.set(iso, get(`countries/${iso}.json`).then((rows) => {
                lists.set(iso, rows);
                // A segment of a named route answers as that route.
                countryLegs.set(iso, rows.filter((r) => r.legs).flatMap((r) => {
                    const own = asRoute(r);
                    rowsById.set(r.id, own);
                    const named = r.route && data.routes.find((x) => x.key === r.route);
                    return linesOf(own).map((l) => ({ ...l, route: named || own, seg: own }));
                }));
                return rows;
            }).catch((e) => { console.error('[Pipelines]', e); loading.delete(iso); return null; }));
        }
        return loading.get(iso);
    };

    const applies = (commodity) => commodity === 'oil_gas' || commodity === 'oil' || commodity === 'gas';
    const fits = (fuel, commodity) => commodity === 'oil_gas' || (commodity === 'gas' ? fuel === 'gas' : fuel !== 'gas');
    const routesFor = (commodity, iso) => (data?.routes || []).filter((r) => fits(r.fuel, commodity) && (!iso || r.countries.includes(iso)));
    const nationalFor = (commodity, iso) => [...rowsById.values()].filter((r) => r.national && r.countries.includes(iso) && fits(r.fuel, commodity));
    const find = (key) => data?.routes.find((r) => r.key === key) || rowsById.get(key) || null;

    // Unnamed lines are thinner on the world map, where hundreds overlap.
    // A route of several pipes has no single capacity (adding them would be a
    // guess), so its largest pipe sets the line width and list order. Factors
    // are the ones GEM's own barrel-of-oil-equivalent column uses.
    const TO_BOED = { bpd: 1, 'bcm/y': 16118, mtpa: 20082 };
    const size = (r) => r.boed || (r.capacity_review ? 0 : Math.max(0, ...(r.capacity || []).map((c) => (c.capacity || 0) * (TO_BOED[c.unit] || 0))));
    const width = (r) => (size(r) ? 1 + 5 * Math.sqrt(Math.min(size(r), 5e6) / 5e6) : r.national ? 2.2 : 1);
    const bounds = (r) => {
        const pts = r.legs.flatMap((l) => l.path);
        const xs = pts.map((p) => p[0]);
        const ys = pts.map((p) => p[1]);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 1], [Math.max(...xs) + 1, Math.max(...ys) + 1]];
    };

    // ---- map ------------------------------------------------------------
    const layers = (h, { commodity, iso, key, onReady }) => {
        if (!data || !applies(commodity)) return [];
        const own = iso && countryLegs.get(iso);
        if (iso && !own && data.geometry_counts[iso] && !loading.has(iso)) loadCountry(iso).then((r) => { if (r) onReady?.(); });
        // The country file has these lines in finer detail; the rest of the
        // world stays as faint context.
        const base = own ? [...legs.filter((l) => !l.route.countries.includes(iso)), ...own] : legs;
        const rows = base.filter((l) => fits(l.route.fuel, commodity));
        const near = (r) => (key ? r.key === key : !iso || r.countries.includes(iso));
        const trig = [commodity, iso, key, !!own];
        const alpha = (d) => (!near(d.route) ? 40 : d.route.key === key ? 245 : weak(d.seg || d.route) ? ACC[(d.seg || d.route).accuracy]?.[1] || 120 : 225);
        const wide = (d) => width(d.seg || d.route) * (!iso && rowsById.get(d.route.key) === d.route && d.route.key !== key ? 0.5 : 1) + (d.route.key === key ? 1.5 : 0);
        const dash = window.deck?.PathStyleExtension;
        const common = {
            getPath: (d) => d.path, widthUnits: 'pixels', capRounded: true, jointRounded: true,
        };
        const marks = risks.filter((x) => fits(x.route.fuel, commodity) && near(x.route));
        return [
            // Pale casing under the sea legs; also a wider thing to tap.
            new h.PathLayer({
                ...common, id: 'resource-monitor-pipes-sea', data: rows.filter((d) => d.sea), pickable: false,
                getWidth: (d) => wide(d) + 3.5, getColor: (d) => [226, 232, 240, near(d.route) ? 95 : 15], updateTriggers: { getColor: trig, getWidth: trig },
            }),
            new h.PathLayer({
                ...common, id: 'resource-monitor-pipes', data: rows, pickable: true,
                getWidth: wide,
                getColor: (d) => [...FUEL[d.route.fuel].color, alpha(d)],
                ...(dash ? { extensions: [new dash({ dash: true })], getDashArray: (d) => (SOLID.has((d.seg || d.route).status) ? [0, 0] : [3, 2.5]), dashJustified: true } : {}),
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
        if (r.capacity.length > 1) return '구간별 용량';
        if (r.capacity_review) return '원본 값 확인 필요';
        if (r.fuel === 'gas') return r.bcm != null ? `연 ${fmt(r.bcm)} bcm` : '용량 미확보';
        if (r.boed > 0 && r.boed < 10000) return `하루 ${fmt(r.boed, 6)}배럴`;
        return r.boed ? `하루 ${fmt(r.boed / 1e4, 0)}만 배럴` : '용량 미확보';
    };
    const EST = (r) => (r.national ? '' : '(추정)');
    const surface = (r) => {
        if (r.national) return r.has_sea ? '육상 + 해저 (한국가스공사 배관망도)' : '육상';
        const where = !r.has_sea ? '육상' : r.legs.some((l) => !l.sea) ? '육상 + 해저' : '해저';
        return `${where} <b class="rm-review-t">추정</b><br><span class="rm-dim">출처에 없는 정보라 노선이 해안선 밖을 지나는지로 계산했습니다. 8km 미만은 구분하지 않습니다</span>`;
    };
    // Actual flow. Published totals are turned into a daily mean so lines compare.
    const DAYS = 365;
    const KCF = 0.0283168; // thousand ft3 -> thousand m3
    const perDay = (v) => {
        const gas = { bcm: v.value * 1000 / DAYS, mcm_d: v.value, MMcf_d: v.value * KCF }[v.unit];
        if (gas != null) return { gas };
        return { bpd: { bpd: v.value, Mbbl: v.value * 1e6 / DAYS, Mt: v.value * 1e6 * 7.33 / DAYS }[v.unit] };
    };
    const RAW = { bcm: ['연 ', ' bcm'], mcm_d: ['하루 평균 ', '백만 ㎥'], MMcf_d: ['하루 평균 ', '백만 cf'], Mt: ['연 ', '백만 톤'], Mbbl: ['연 ', '백만 배럴'], bpd: ['하루 평균 ', '배럴'] };
    const oneDay = (v) => v.period.length > 4; // a date, not a year
    const rawFlow = (v) => {
        const [pre, post] = RAW[v.unit];
        const n = v.unit === 'bpd' ? `${fmt(v.value / 1e4)}만` : fmt(v.value, 2);
        return `${oneDay(v) ? '하루 ' : pre}${v.approx ? '약 ' : ''}${n}${post}`;
    };
    const dayText = (v) => { const d = perDay(v); return d.gas != null ? `하루 약 ${fmt(d.gas)}백만 ㎥` : `하루 약 ${fmt(d.bpd / 1e4)}만 배럴`; };
    const meanText = (v) => {
        const d = perDay(v);
        const year = d.gas != null ? `월 약 ${fmt(d.gas * DAYS / 12000, 2)} bcm · 연 약 ${fmt(d.gas * DAYS / 1000)} bcm` : `월 약 ${fmt(d.bpd * DAYS / 12e6)}백만 배럴 · 연 약 ${fmt(d.bpd * DAYS / 1e6, 0)}백만 배럴`;
        return `${dayText(v)} · ${year}`;
    };
    const flowShort = (key) => {
        const d = flows?.daily?.[key];
        if (d) return `실제 하루 약 ${fmt(d.mcm_d)}백만 ㎥(${d.period.slice(5).replace('-', '/')})`;
        const v = flows?.published?.[key];
        return v ? `실제 ${dayText(v)}(${v.period})` : '';
    };
    const flowHtml = (r) => {
        if (r.national) return '';
        const d = flows?.daily?.[r.key];
        const v = flows?.published?.[r.key];
        const link = (s, u) => `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(s)}</a>`;
        const mean = (x, l) => (x ? `<br>${l} 평균 하루 약 ${fmt(x.mcm_d)}백만 ㎥ <span class="rm-dim">${x.span}일 중 ${x.days}일 측정</span>` : '');
        const body = `${d ? `<b>${esc(d.period)} 하루 약 ${fmt(d.mcm_d)}백만 ㎥</b> <span class="rm-dim">${fmt(d.raw)} ${esc(d.raw_unit)}, 1㎥=${d.per_m3} ${d.raw_unit === 'TJ' ? 'MJ' : 'kWh'}로 환산</span>${mean(d.week, '최근 1주')}${mean(d.month, '최근 1개월')}<br><span class="rm-dim">${esc(d.point)} · ${link(d.source, d.url)}</span>` : ''}
            ${d && v ? '<br>' : ''}${v ? `<b>${esc(v.period)}${oneDay(v) ? '' : '년'} ${rawFlow(v)}</b>${oneDay(v) ? '' : `<br>${meanText(v)} <span class="rm-dim">나누어 환산한 평균</span>`}<br><span class="rm-dim">${v.note ? `${esc(v.note)} · ` : ''}${link(v.source, v.url)}</span>` : ''}`;
        return `<div class="rm-kv"><span>실제 물동량</span><span>${d || v ? body : '<span class="rm-dim">공개된 실적을 찾지 못했습니다. 흐르지 않는다는 뜻은 아닙니다</span>'}</span></div>`;
    };
    const bordersHtml = (iso, commodity, name) => {
        const rows = commodity === 'oil' ? [] : (flows?.borders || []).filter((b) => b.from === iso || b.to === iso);
        return rows.length ? `<section class="rm-sec"><h4>국경 가스관 실제 물동량</h4>${rows.map((b) => `<div class="rm-kv"><span>${esc(name(b.from))} → ${esc(name(b.to))}</span><span><b>${esc(b.period)}년 ${rawFlow(b)}</b><br>${meanText(b)}<br><span class="rm-dim">${b.note ? `${esc(b.note)} · ` : ''}<a href="${esc(b.url)}" target="_blank" rel="noopener">${esc(b.source)}</a></span></span></div>`).join('')}</section>` : '';
    };
    const tooltip = (info) => {
        const r = routeOf(info);
        const risk = info.object.risk;
        return `<div class="tooltip-title">${esc(r.name_ko)}</div>
            <div class="tooltip-stat"><span>${FUEL[r.fuel].ko} · ${STATUS[r.status]}</span><span>${capText(r)}</span></div>
            <div class="tooltip-stat"><span>${risk ? `사건 ${esc(risk.date)}` : `${info.object.sea ? '해저 구간' : '육상 구간'}${EST(r)}`}</span><span>${weak(info.object.seg || r) ? '대략적인 위치' : '위치 정확도 ' + (r.accuracy === 'medium' ? '중간' : '높음')}</span></div>`;
    };
    const row = (r, on) => `<li><button type="button" class="rm-fac${on ? ' is-on' : ''}" data-rm-pipe="${esc(r.key)}">
        <i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i>
        <span class="rm-fac-main"><span class="rm-fac-name">${esc(r.name_ko)}</span><span class="rm-fac-sub">${STATUS[r.status]}${r.due ? ` · ${r.due}년 예정` : ''} · ${r.national ? (r.km ? `${fmt(r.km)} km` : '길이 미확보') : capText(r)}${r.has_sea ? ` · 해저${EST(r)}` : ''}${flowShort(r.key) ? `<br>${flowShort(r.key)}` : ''}</span></span>
        ${r.risks ? '<span class="rm-badge">사건 기록</span>' : ''}</button></li>`;
    const byCapacity = (a, b) => size(b) - size(a);
    const NOTE = '<p class="rm-small rm-dim">GEM 직선·모식도는 국가별 목록에서 확인할 수 있습니다. 해저 구간은 해안선으로 계산한 <b>추정</b>입니다. <b>흐린 선은 대략적인 위치</b>입니다. 용량은 설비 용량입니다. <b>실제</b>라고 적힌 값만 실제 물동량이며, 공개된 노선에만 있습니다.</p>';
    const KR_NOTE = '<p class="rm-small rm-dim">한국가스공사 <b>배관망도를 따라 그린 개략 경로</b>입니다. 실제 매설 위치가 아니며 몇 km씩 어긋날 수 있습니다. 구간별 용량은 공개 자료에서 찾지 못했습니다.</p>';
    const koreaHtml = (commodity) => {
        if (!korea) return '<p class="rm-small rm-dim">한국 배관 자료를 불러오지 못했습니다.</p>';
        const rows = nationalFor(commodity, 'KOR');
        const t = korea.totals;
        return `${rows.length ? `<p class="rm-small">가스 주배관 <b>${fmt(t.trunk_km, 0)} km</b> · 공급관리소 <b>${t.stations}곳</b> <a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.source)}</a></p>
            <ul class="rm-facs">${rows.map((r) => row(r)).join('')}</ul>${KR_NOTE}
            <p class="rm-small rm-dim">건설 구간은 ${esc(korea.source.release)}이라 지금은 완공됐을 수 있습니다.</p>` : ''}
            ${commodity === 'gas' ? '' : '<p class="rm-small rm-dim">송유관은 쓸 수 있는 노선 자료를 찾지 못해 그리지 않았습니다. 없다는 뜻이 아닙니다.</p>'}`;
    };
    const toggle = (show) => `<label class="rm-toggle"><input type="checkbox" data-rm-pipes ${show ? 'checked' : ''}> 지도에 파이프라인 표시</label>`;
    const cites = () => `<details class="rm-sources"><summary>파이프라인 출처·라이선스</summary><ul class="rm-cites">
        ${Object.values(data.sources).map((s) => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> · ${esc(s.release)} · <a href="${esc(s.license_url)}" target="_blank" rel="noopener">${esc(s.license)}</a><span class="rm-cite-text">${esc(s.citation)}</span></li>`).join('')}
        ${korea ? `<li>한국: <a href="${esc(korea.source.url)}" target="_blank" rel="noopener">${esc(korea.source.dataset)}</a> · ${esc(korea.source.publisher)} · ${esc(korea.source.release)} · ${esc(korea.source.license)}</li>` : ''}
        <li>해안선(해저 추정용): <a href="${esc(data.land_source.url)}" target="_blank" rel="noopener">${esc(data.land_source.dataset)}</a> · 퍼블릭 도메인</li></ul>
        <p class="rm-small rm-dim">가공: ${esc(data.changes_ko)}</p></details>`;

    const worldHtml = (commodity, show, plain) => {
        if (!applies(commodity) || !data) return '';
        const rows = routesFor(commodity).sort(byCapacity);
        if (plain) return `<p class="rm-summary">주요 파이프라인 <b>${rows.length}</b>개</p>
            <p class="rm-small rm-dim">세계 지도에는 국경을 넘거나 용량이 큰 노선을 그립니다. 국가를 누르면 그 나라의 모든 노선이 나옵니다.</p>
            ${NOTE}<ul class="rm-facs">${rows.map((r) => row(r)).join('')}</ul>${cites()}`;
        return `<details class="rm-pipes"><summary>주요 파이프라인 ${rows.length}개</summary>
            <p class="rm-small">세계 지도에는 국경을 넘거나 용량이 큰 노선을 더해 그립니다. 국가를 누르면 그 나라의 모든 노선이 나옵니다.</p>
            ${toggle(show)}${NOTE}<ul class="rm-facs">${rows.map((r) => row(r)).join('')}</ul>${cites()}</details>`;
    };

    const listRow = (r) => `<div class="rm-kv rm-pipe-row"><span><i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i>${FUEL[r.fuel].ko}</span>
        <span>${r.legs ? `<button type="button" class="rm-link rm-pipe-link" data-rm-pipe="${esc(r.route || r.id)}">${esc(r.name)}</button>` : `<b>${esc(r.name)}</b>`}${r.segment ? ` <span class="rm-dim">${esc(r.segment)}</span>` : ''}<br>
        <span class="rm-dim">${STATUS[r.status]}${r.capacity != null ? ` · ${r.capacity_review ? '용량 원본 값 확인 필요' : `${fmt(r.capacity)} ${esc(r.unit)}`}` : ' · 용량 미확보'}${r.km ? ` · ${fmt(r.km, 0)} km` : ''}${flowShort(r.id) ? ` · ${flowShort(r.id)}` : ''}${r.legs ? '' : r.route_review === 'schematic' ? ' · 직선·모식도 (목록 전용)' : ' · 노선 형상 없음'}${r.from || r.to ? `<br>${esc(r.from || '?')} → ${esc(r.to || '?')}` : ''}</span></span></div>`;

    const countryHtml = (iso, commodity, { show, limit, nameOf = String }) => {
        if (!data) return '<p class="rm-small rm-dim">파이프라인 자료를 불러오지 못했습니다.</p>';
        const drawn = routesFor(commodity, iso).sort(byCapacity);
        const all = lists.get(iso);
        const rows = (all || []).filter((r) => fits(r.fuel, commodity));
        const has = !!data.country_counts[iso];
        const live = rows.filter((r) => r.status === 'operating').length;
        return `${show == null ? '' : toggle(show)}
            <section class="rm-sec"><h4>주요 노선</h4>
                ${iso === 'KOR' ? koreaHtml(commodity) : drawn.length ? `<ul class="rm-facs">${drawn.map((r) => row(r)).join('')}</ul>${NOTE}` : '<p class="rm-small rm-dim">따로 묶은 주요 노선이 없습니다. 아래 목록에서 고르세요.</p>'}</section>
            ${bordersHtml(iso, commodity, nameOf)}
            <section class="rm-sec"><h4>전체 목록 <span class="rm-tag rm-tag-fac">GEM</span></h4>
                ${!has ? '<p class="rm-small rm-dim">GEM 자료에 이 나라 파이프라인이 없습니다. 실제로 없다는 뜻은 아닙니다.</p>'
                    : !all ? '<p class="rm-small rm-dim">불러오는 중…</p>'
                        : `<p class="rm-small">${rows.length.toLocaleString('ko-KR')}건 · 가동 ${live.toLocaleString('ko-KR')}건 · 지도 표시 ${rows.filter((r) => r.legs).length.toLocaleString('ko-KR')}건 <span class="rm-dim">(관·구간·증설마다 1건, 취소·보류 제외)</span></p>
                    ${rows.slice(0, limit).map(listRow).join('')}
                    ${rows.length > limit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${(rows.length - limit).toLocaleString('ko-KR')}건 남음)</button>` : ''}`}</section>${cites()}`;
    };

    const detailHtml = (r, nameOf) => `<div class="rm-detail">
        <p class="rm-type"><i class="rm-pipe-sw${SOLID.has(r.status) ? '' : ' is-dash'}" style="--c:rgb(${FUEL[r.fuel].color.join(',')})"></i> ${FUEL[r.fuel].ko} 파이프라인 · ${STATUS[r.status]}</p>
        <h3>${esc(r.name_ko)} <span class="rm-dim rm-small">${esc(r.name)}</span></h3>
        <div class="rm-kv"><span>용량</span><span><b>${capText(r)}</b>${r.national ? '' : ' <span class="rm-dim">설비 용량 · 실제 수송량 아님</span>'}
            ${r.capacity.length > 1 || r.capacity_review || (r.capacity[0]?.capacity != null && r.capacity[0].unit !== 'bcm/y') ? `<br>${r.capacity.map((c) => `${c.segment || c.id ? `${esc(c.segment || c.id)} ` : ''}${c.capacity != null ? `${fmt(c.capacity)} ${esc(c.unit)}` : '미확보'}`).join('<br>')}` : ''}
            ${r.capacity_review ? `<br><span class="rm-warn">${esc(r.capacity_review)}</span>` : ''}</span></div>
        ${flowHtml(r)}
        <div class="rm-kv"><span>지나는 나라</span><span>${r.countries.map((c) => esc(nameOf(c))).join(', ')}</span></div>
        <div class="rm-kv"><span>구간</span><span>${surface(r)}</span></div>
        ${r.undrawn_ids?.length ? `<p class="rm-small rm-dim">지도에서 제외한 구간 · ${r.undrawn_ids.map(esc).join(', ')}</p>` : ''}
        ${r.due ? `<div class="rm-kv"><span>완공 예정</span><span>${r.due}년 <span class="rm-dim">${esc(korea.source.release)}, 이미 완공됐을 수 있음</span></span></div>` : ''}
        ${r.start ? `<div class="rm-kv"><span>가동 시작</span><span>${r.start}</span></div>` : ''}
        ${r.stop ? `<div class="rm-kv"><span>중단 기록</span><span>${r.stop} <span class="rm-dim">출처에 적힌 연도</span></span></div>` : ''}
        ${r.from || r.to ? `<div class="rm-kv"><span>경로</span><span>${esc(r.from || '?')} → ${esc(r.to || '?')}</span></div>` : ''}
        ${r.km ? `<div class="rm-kv"><span>길이</span><span>${fmt(r.km, r.national ? 1 : 0)} km${r.national ? ` <span class="rm-dim">${r.due ? '배관망도에 적힌 길이' : '공식 총연장. 그린 선은 병행관을 한 줄로 합쳐 이보다 짧습니다'}</span>` : ''}</span></div>` : ''}
        ${r.owner ? `<div class="rm-kv"><span>소유주</span><span>${esc(r.owner)}</span></div>` : ''}
        <div class="rm-kv"><span>위치 정확도</span><span class="${weak(r) ? 'rm-review-t' : ''}">${r.national ? '낮음(배관망도를 따라 그린 개략 경로)' : ACC[r.accuracy]?.[0] || '미상'}${r.gem_ids.length > 1 ? ' <span class="rm-dim">묶은 구간 중 가장 낮은 등급</span>' : ''}${weak(r) ? '<br><span class="rm-dim">실제 매설 위치와 크게 다를 수 있습니다</span>' : ''}${r.shape_km ? `<br><span class="rm-warn">그려진 선은 약 ${fmt(r.shape_km, 0)} km로 출처의 길이와 크게 다릅니다</span>` : ''}</span></div>
        <h4>안보·중단 사건</h4>
        ${r.risks ? r.risks.map((k) => `<div class="rm-pipe-risk"><b>${esc(k.date)}</b> ${esc(k.ko)}<br><a href="${esc(k.url)}" target="_blank" rel="noopener">${esc(k.source)}</a></div>`).join('')
            + `<p class="rm-small rm-dim">편집 요약 · ${esc(data.risk_as_of)} 기준. 과거 사건 기록이며 현재 가동 여부가 아닙니다.</p>`
        : '<p class="rm-small rm-dim">등록한 사건이 없습니다. 안전하다는 뜻은 아닙니다.</p>'}
        ${r.national ? `<p class="rm-small rm-src">출처: ${esc(korea.source.publisher)} <a href="${esc(korea.source.url)}" target="_blank" rel="noopener">${esc(korea.source.dataset)}</a> · ${esc(korea.source.release)} · ${esc(korea.source.license)}</p></div>` : `<p class="rm-small rm-src">출처: Global Energy Monitor · ${esc(data.sources[r.fuel === 'gas' ? 'gas' : 'oil'].release)} · CC BY 4.0${r.updated ? ` · 항목 갱신 ${esc(r.updated)}` : ''}<br><span class="rm-dim">ID ${r.gem_ids.map(esc).join(', ')}</span></p></div>`}`;

    const legendHtml = (commodity) => {
        if (!data || !applies(commodity)) return '';
        const fuels = ['gas', 'oil'].filter((f) => fits(f, commodity));
        return `${fuels.map((f) => `<span><i class="rm-pipe-sw" style="--c:rgb(${FUEL[f].color.join(',')})"></i>${FUEL[f].ko}관</span>`).join('')}
            <span><i class="rm-pipe-sw is-sea" style="--c:#94a3b8"></i>밝은 테두리 = 해저(추정)</span><span><i class="rm-pipe-sw is-dash" style="--c:#94a3b8"></i>점선 = 비가동</span>
            <span>굵기 = 설비 용량(여러 관이면 가장 큰 관)</span><span>흐린 선 = 대략적인 위치</span><span><i class="rm-dot rm-dot-risk"></i>사건 기록</span>`;
    };

    window.ResourceMonitorPipes = { PAGE, load, loadCountry, applies, find, bounds, layers, routeOf, tooltip, worldHtml, countryHtml, detailHtml, legendHtml, ready: () => !!data };
})();
