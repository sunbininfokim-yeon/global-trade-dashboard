// 자원 모니터 › 유망 지역 (window.ResourceMonitorPotential)
//
// Data: public/data/resource_prospective/. Three layer lists are read together:
// index.json (prospective.py), index.metals.json (prospective_metals.py) and
// index.energy.json (prospective_energy.py).
//
// The layers do not mean the same thing, so one kind is shown at a time (GROUP):
// an estimate of what is not yet found, a model's ranking, an area picked for new
// surveys, where coal lies, or a known deposit. Only known deposits may be laid
// over another kind. Nothing is summed across areas, fractiles or countries, and
// what is already identified never meets what is estimated as undiscovered.
(() => {
    const DIR = '/public/data/resource_prospective';
    const LISTS = ['index.json', 'index.metals.json', 'index.energy.json'];
    const GROUP = {
        est: ['평가 구역', '<b>매장량이 아닙니다.</b> 지질 조건으로 볼 때 자원이 있을 수 있는 구역과, 아직 발견되지 않은 양의 추정입니다. 구역이 없는 곳에 자원이 없다는 뜻도 아닙니다.'],
        shale: ['셰일 등 비재래형', '<b>매장량이 아닙니다.</b> 셰일층처럼 따로 뚫고 깨야 나오는 석유·가스 가운데 아직 발견되지 않은 양의 추정입니다. 평가 구역의 값과 더하지 않습니다.'],
        rank: ['유망도 지도', '<b>양이 아닙니다.</b> 지질 자료로 만든 모델이 그 나라 안에서 상대적으로 높게 본 곳입니다. 모델마다 기준이 달라 나라나 광물끼리 비교할 수 없습니다.'],
        coal: ['석탄 분포', '<b>경계만 있는 자료입니다.</b> 석탄층이 있는 곳이며, 원문에 구역별 매장량이 없습니다. 자료가 없는 나라에 석탄이 없다는 뜻이 아닙니다.'],
        dep: ['알려진 광상', '<b>이미 알려진 광상의 위치입니다.</b> 광산 목록에 있는 곳은 뺐습니다. 위치는 몇 km 어긋날 수 있고, 점이 없는 곳은 자료에 없을 뿐입니다.'],
        focus: ['조사 대상 구역(미국)', '<b>매장지 경계가 아닙니다.</b> 미국 지질조사국이 새로 조사할 곳으로 고른 넓은 구역입니다. 서로 겹칩니다.'],
    };
    const groupOf = (l) => ({ unconventional: 'shale', coal_basins: 'coal', deposits_metals: 'dep', lead_zinc: 'rank' }[l.key]
        || (l.key.startsWith('canada_') ? 'rank' : l.key.startsWith('us_critical') ? 'focus' : 'est'));
    const KIND = {
        porphyry_copper: '반암 구리', sediment_hosted_copper: '퇴적암형 구리', petroleum: '석유·가스 평가 단위',
        contact_type_pge: '접촉형 백금족', reef_type_pge: '광층형 백금족', pegmatite_lithium: '페그마타이트 리튬',
        stratabound_potash: '층상 칼륨', halokinetic_potash: '암염 구조 칼륨', mixed_potash: '층상·암염 구조 칼륨', potash_brine: '염수 칼륨', potash_type_unknown: '칼륨(유형 미상)',
        magmatic_nickel: '마그마성 니켈', mvt_lead_zinc: '미시시피 밸리형 납·아연', clastic_dominated_lead_zinc: '쇄설암형 납·아연', flake_graphite: '인상 흑연', carbonatite_rare_earths: '카보나타이트 희토류',
        shale_gas: '셰일가스', shale_oil: '셰일오일', tight_gas: '치밀가스', coalbed_gas: '석탄층 가스', continuous_oil: '연속형 석유', continuous_gas: '연속형 가스', continuous_oil_gas: '연속형 석유·가스', continuous: '연속형', gas_hydrate: '가스 하이드레이트', biogenic_gas: '생물기원 가스',
        coal_field: '탄전', coal_bearing_area: '함탄 지역', coal_mining_area: '채탄 지역', coal_basin: '석탄 분지', focus_area: '조사 대상 구역', deposit: '알려진 광상',
    };
    const GOOD = {
        copper: '구리', oil: '석유', gas: '가스', ngl: '천연가스액(NGL)', oil_gas: '석유·가스', coal: '석탄', potash: '칼륨', lithium: '리튬', nickel: '니켈', cobalt: '코발트', graphite: '흑연', rare_earths: '희토류',
        iron_ore: '철광석', bauxite: '보크사이트', aluminum: '알루미늄', lead: '납', zinc: '아연', gold: '금', silver: '은', manganese: '망간', tin: '주석', platinum: '백금', palladium: '팔라듐', rhodium: '로듐', platinum_palladium: '백금·팔라듐(합친 값)', chromium: '크롬',
    };
    const FIELD = { oil_field: '유전', gas_field: '가스전' };
    const CONTINUOUS = { oil_field: '석유가 주인 구역', gas_field: '가스가 주인 구역' };
    // One hue, dark to light, for the estimate. Edges per commodity, in base units (t, MMBO, BCFG).
    const RAMP = [[76, 62, 128], [103, 84, 176], [136, 116, 214], [174, 158, 238], [214, 204, 252]];
    const EDGES = {
        copper: [2e6, 1e7, 3e7, 1e8], oil: [100, 500, 2000, 1e4], gas: [1000, 5000, 2e4, 1e5],
        platinum: [200, 500, 1000, 2000], lithium: [1e5, 5e5, 1e6, 3e6], potash: [5e8, 1e9, 1e10, 3e10],
    };
    const TONNES = { t: 1, 'kt Li2O': 1e3, 't Li2O': 1, 'Mt K2O': 1e6, 'Bt K2O': 1e9 };
    const RATED = [217, 164, 65];
    const FOCUS = [45, 212, 191];
    const COAL = [190, 146, 112];
    const HIGH = ['R1', 'R2', 'Very High', 'High'];

    let index;  // undefined = loading, null = failed
    let claims = {}; // layer key -> area id -> waters claimed by more than one country
    let shale = null; // EIA/ARI 2013 table, no outlines
    let pending = null;
    let overlay = true; // known deposits over the kind on screen
    const chosen = new Map(); // commodity -> group picked by the user
    const files = new Map(); // layer key -> features | null
    const coming = new Map(); // layer key -> its one download
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const n = (v, d = 1) => v.toLocaleString('ko-KR', { maximumFractionDigits: v >= 100 ? 0 : d });
    const amount = (v, unit) => {
        if (v == null) return '—';
        if (TONNES[unit]) {
            const t = v * TONNES[unit];
            const of = /Li2O|K2O/.exec(unit)?.[0].replace('2', '₂');
            return `${t >= 1e8 ? `${n(t / 1e8, 2)}억 톤` : t >= 1e4 ? `${n(t / 1e4)}만 톤` : `${n(t)}톤`}${of ? `(${of})` : ''}`;
        }
        if (/^MMB/.test(unit)) return v >= 100 ? `${n(v / 100)}억 배럴` : v * 100 >= 1 ? `${n(v * 100)}만 배럴` : `${n(v * 1e6)}배럴`;
        if (unit === 'BCFG') { const m = v * 0.0283168; return m >= 1000 ? `${n(m / 1000, 2)}조 m³` : m >= 0.1 ? `${n(m * 10)}억 m³` : `${n(m * 1e5)}만 m³`; }
        return `${n(v)} ${esc(unit)}`;
    };
    const get = (f) => fetch(`${DIR}/${f}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${f} ${r.status}`); return r.json(); });

    // ---- layers of a commodity --------------------------------------------
    const layersOf = (c, g) => (index?.layers || []).filter((l) => l.commodities.includes(c) && (!g || l.group === g));
    const groupsFor = (c) => Object.keys(GROUP).filter((g) => layersOf(c, g).length);
    const groupNow = (c) => (groupsFor(c).includes(chosen.get(c)) ? chosen.get(c) : groupsFor(c)[0]);
    const withDeposits = (c) => overlay && groupNow(c) !== 'dep' && layersOf(c, 'dep').length > 0;
    const wanted = (c) => [...layersOf(c, groupNow(c)), ...(withDeposits(c) ? layersOf(c, 'dep') : [])];
    const choose = (c, g) => { if (GROUP[g]) chosen.set(c, g); };
    const setOverlay = (on) => { overlay = on; };

    const size = (f) => {
        const b = [180, 90, -180, -90];
        const walk = (x) => { if (typeof x[0] === 'number') { b[0] = Math.min(b[0], x[0]); b[1] = Math.min(b[1], x[1]); b[2] = Math.max(b[2], x[0]); b[3] = Math.max(b[3], x[1]); } else x.forEach(walk); };
        walk(f.geometry.coordinates);
        return b;
    };
    const area = (f) => (f.box[2] - f.box[0]) * (f.box[3] - f.box[1]);
    const prepare = (l, d) => {
        const newer = index.layers.find((x) => x.replaces?.[l.key]);
        const gone = new Set(newer?.replaces[l.key]);
        const older = new Set(newer?.overlaps?.[l.key]);
        const list = d.features.filter((f) => !gone.has(f.id) && !f.properties.facility);
        for (const f of list) {
            const p = f.properties;
            f.layer = l;
            f.older = older.has(f.id);
            f.claims = claims[l.key]?.[f.id] || [];
            f.id = `${l.key}:${f.id}`; // the same assessment code is used in two files
            // The map has no separate Svalbard: it is drawn with Norway.
            if (p.iso3.includes('SJM')) p.iso3 = [...new Set(p.iso3.map((x) => (x === 'SJM' ? 'NOR' : x)))];
            f.box = size(f);
        }
        // Large areas first, so a small one on top of them can still be picked.
        return list.sort((a, b) => area(b) - area(a));
    };
    const load = (c) => {
        pending = pending || Promise.all([...LISTS.map(get), get('maritime_claims.json').catch(() => null)])
            .then((all) => {
                claims = all.pop()?.claims || {};
                index = { layers: all.flatMap((d) => d.layers), tables: all.flatMap((d) => d.tables || []) };
                for (const l of index.layers) l.group = groupOf(l);
            })
            .catch((e) => { console.error('[Potential]', e); index = null; pending = null; });
        return pending.then(() => Promise.all([
            ...wanted(c).filter((l) => !files.has(l.key)).map((l) => {
                if (!coming.has(l.key)) coming.set(l.key, get(l.file).then((d) => { files.set(l.key, prepare(l, d)); })
                    .catch((e) => { console.error('[Potential]', e); files.set(l.key, null); }));
                return coming.get(l.key);
            }),
            shale || !(index?.tables || []).some((t) => t.commodities.includes(c)) ? null
                : get('shale_eia_2013.json').then((d) => { shale = d; }).catch(() => { shale = { rows: [] }; }),
        ]));
    };
    const ready = (c) => index === null || (!!index && wanted(c).every((l) => files.has(l.key)));
    const failed = (c) => index === null || wanted(c).some((l) => files.get(l.key) === null);

    /** The estimate an area is coloured and ranked by. Gas comes in two parts that are not added. */
    const main = (f, c) => {
        const list = (f.properties.undiscovered || []).filter((u) => u.commodity === c && valueOf(u) != null);
        return list.find((u) => u.field_type === 'gas_field') || list[0] || null;
    };
    const valueOf = (u) => u?.mean ?? u?.value ?? null; // `value`: one figure without a spread
    const base = (u) => (u ? valueOf(u) * (TONNES[u.unit] || 1) : null);
    const inCountry = (f, iso) => !iso || f.properties.iso3.includes(iso);
    const about = (f, c) => {
        const p = f.properties;
        if (p.commodities && c !== 'potash') return p.commodities.includes(c);
        // A petroleum unit assessed for the other fuel only is not listed under this one.
        return !['oil', 'gas'].includes(c) || !p.undiscovered.length || !!main(f, c);
    };
    const areas = (c, iso, g = groupNow(c)) => layersOf(c, g).flatMap((l) => files.get(l.key) || []).filter((f) => inCountry(f, iso) && about(f, c));
    const fuel = (c) => (c === 'oil_gas' ? 'oil' : c);

    // ---- map ----------------------------------------------------------------
    const colour = (f, c) => {
        const v = base(main(f, fuel(c)));
        const e = EDGES[fuel(c)];
        return v == null || !e ? null : RAMP[e.filter((x) => v >= x).length];
    };
    const fill = (f, c, on) => {
        const k = colour(f, c);
        if (k) return [...k, on ? 235 : 165];
        const g = f.layer.group;
        if (g === 'focus') return [...FOCUS, on ? 110 : 38];
        if (g === 'coal') return [...COAL, on ? 220 : 130];
        const r = f.properties.rating;
        if (r) return [...RATED, on ? 200 : g === 'rank' ? 125 : HIGH.includes(r.value) ? 135 : 70];
        return [148, 163, 184, on ? 90 : 28];
    };
    const line = (f, c) => (colour(f, c) ? [221, 214, 254, 150] : f.layer.group === 'focus' ? [...FOCUS, 150] : f.layer.group === 'coal' ? [...COAL, 220] : f.properties.rating ? [...RATED, 190] : [148, 163, 184, 130]);
    const LAYER = 'resource-monitor-potential';
    const layers = (h, { commodity: c, iso, id }) => {
        const g = groupNow(c);
        const out = [];
        if (g !== 'dep') out.push(new h.GeoJsonLayer({
            id: LAYER, data: areas(c, iso), pickable: true, stroked: true, filled: true, autoHighlight: true, highlightColor: [255, 255, 255, 50],
            lineWidthUnits: 'pixels', getLineWidth: (f) => (f.id === id ? 2.5 : g === 'rank' ? 0 : 0.8), // outlines of a model's many small patches would hide its two steps
            getFillColor: (f) => fill(f, c, f.id === id),
            getLineColor: (f) => (f.id === id ? [255, 255, 255, 255] : line(f, c)),
            updateTriggers: { getFillColor: [c, id, g], getLineColor: [c, id, g], getLineWidth: [id, g] },
        }));
        if (g === 'dep' || withDeposits(c)) out.push(new h.ScatterplotLayer({
            id: `${LAYER}-dep`, data: areas(c, iso, 'dep'), pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
            getPosition: (f) => f.geometry.coordinates, getRadius: (f) => (f.id === id ? 7 : 3.4), getFillColor: [226, 232, 240, 225], getLineColor: [15, 23, 42, 255], getLineWidth: 1,
            updateTriggers: { getRadius: [id], getPosition: [c, iso] },
        }));
        return out;
    };
    const areaOf = (info) => ([LAYER, `${LAYER}-dep`].includes(info?.layer?.id) ? info.object : null);
    const find = (c, id) => wanted(c).flatMap((l) => files.get(l.key) || []).find((f) => f.id === id) || null;
    const bounds = (f) => {
        const pad = f.geometry.type === 'Point' ? 1.5 : 0;
        return [[f.box[0] - pad, Math.max(-80, f.box[1] - pad)], [f.box[2] + pad, Math.min(80, f.box[3] + pad)]];
    };
    /** Bounds of everything in the kind on screen; null when it spreads over most of the world. */
    const extent = (c) => {
        const spans = [];
        let south = 90;
        let north = -90;
        for (const f of areas(c, null)) {
            const g = f.geometry;
            // Part by part: one area can have pieces on both sides of the date line.
            for (const part of g.type === 'MultiPolygon' ? g.coordinates : [g.coordinates]) {
                const b = g.type === 'MultiPolygon' ? size({ geometry: { coordinates: part } }) : f.box;
                spans.push([b[0], b[2]]);
                south = Math.min(south, b[1]);
                north = Math.max(north, b[3]);
            }
        }
        if (!spans.length) return null;
        // The widest empty stretch of longitude is left out, so the United States and
        // Australia are framed across the Pacific.
        spans.sort((a, b) => a[0] - b[0]);
        let east = spans[0][1];
        let gap = 0;
        let from = spans[0][0];
        let to = null;
        for (const [w, e] of spans) {
            if (w - east > gap) { gap = w - east; from = w; to = east + 360; }
            east = Math.max(east, e);
        }
        if (spans[0][0] + 360 - east >= gap) { from = spans[0][0]; to = east; }
        return to - from > 240 ? null : [[from, Math.max(-60, south)], [to, Math.min(78, north)]];
    };

    // ---- text ---------------------------------------------------------------
    const goods = (list) => (list || []).map((x) => GOOD[x] || x).join(', ');
    const rated = (f) => {
        const r = f.properties.rating;
        return !r ? '' : f.layer.group === 'rank' ? r.definition_ko : f.layer.group === 'focus' ? '새 조사 대상' : `등급 ${r.value}`;
    };
    /** What a row or the tooltip says about an area, in one phrase. */
    const gist = (f, c) => {
        const u = main(f, fuel(c));
        if (u) return amount(valueOf(u), u.unit);
        const g = f.layer.group;
        return g === 'coal' ? '분포' : g === 'dep' ? '광상' : g === 'rank' ? '상대 순위' : g === 'focus' ? '조사 대상' : f.properties.rating ? rated(f) : '평가 없음';
    };
    const tooltip = (f, c) => {
        const p = f.properties;
        const u = main(f, fuel(c));
        const second = f.layer.group === 'dep' ? ['품목', goods(p.commodities)]
            : f.layer.group === 'coal' ? ['양', '원문에 없음']
            : p.rating && !u ? [f.layer.group === 'est' ? '정성 등급(양이 아님)' : '양이 아님', rated(f)]
            : [`미발견 ${GOOD[fuel(c)]} 추정${u && u.mean == null ? '' : ' 평균'}`, u ? amount(valueOf(u), u.unit) : '평가값 없음'];
        return `<div class="tooltip-title">${esc(p.name)}</div><div class="tooltip-stat"><span>${esc(KIND[p.kind] || GROUP[f.layer.group][0])}</span><span>${p.assessed_year || p.source_year || ''}</span></div>
            <div class="tooltip-stat"><span>${esc(second[0])}</span><span>${esc(second[1])}</span></div>`;
    };
    const legendHtml = (c) => {
        if (!index) return '';
        const g = groupNow(c);
        const e = EDGES[fuel(c)];
        const u = { oil: 'MMBO', gas: 'BCFG' }[fuel(c)] || 't';
        const sw = (rgb, a, text) => `<span><i class="rm-sw" style="background:rgba(${rgb.join(',')},${a})"></i>${text}</span>`;
        const shown = g === 'dep' ? [] : areas(c, null);
        const parts = [];
        if (shown.some((f) => colour(f, c))) parts.push(RAMP.map((k, i) => sw(k, 1, i === 0 ? `${amount(e[0], u)} 미만` : `${amount(e[i - 1], u)}${i === 4 ? ' 이상' : '~'}`)).join(''));
        if (g === 'rank') parts.push(sw(RATED, 0.5, '상대적으로 높은 곳'), sw(RATED, 0.85, '그중 더 높은 곳'));
        if (g === 'est' && shown.some((f) => f.properties.rating)) parts.push(sw(RATED, 0.7, '높은 등급'), sw(RATED, 0.35, '그 밖의 등급'));
        if (g === 'est' && shown.some((f) => !colour(f, c) && !f.properties.rating)) parts.push('<span><i class="rm-sw rm-sw-empty"></i>평가값 없음</span>');
        if (g === 'focus') parts.push(sw(FOCUS, 0.5, '조사 대상 구역'));
        if (g === 'coal') parts.push(sw(COAL, 0.8, '석탄이 있는 곳(양 아님)'));
        if (g === 'dep' || withDeposits(c)) parts.push('<span><i class="rm-dot" style="--c:rgb(226,232,240)"></i>알려진 광상</span>');
        const title = ['est', 'shale'].includes(g) && e ? `미발견 ${GOOD[fuel(c)]} 추정 평균(구역 전체)` : `${GOOD[c]} ${GROUP[g][0]}`;
        return `<div class="rm-leg"><b>${title}</b>${parts.join('')}</div>`;
    };

    const licence = (l) => (/Open Government/.test(l.license) ? ` ${esc(l.license)}.` : /VLIZ|CC BY/.test(l.license) ? ` ${esc(l.license)}.` : '');
    const sourceHtml = (list, nameOf) => list.map((l) => `<p class="rm-small rm-dim">출처 <a href="${esc(l.source.url)}" target="_blank" rel="noopener">${esc(l.source.title)}</a> · ${esc(l.source.publisher)} ${esc(l.source.date)} · 평가 ${esc(l.assessed)}${/년|도\)?$/.test(l.assessed) ? '' : '년'}.
        ${Array.isArray(l.coverage) ? `다루는 나라: ${l.coverage.length > 12 ? `${l.coverage.length}개국` : l.coverage.map((x) => esc(nameOf(x))).join(', ')}. ` : ''}${esc(l.processing_ko || '')}.${licence(l)}</p>`).join('');
    const wait = '<p class="ec-empty">유망 구역을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    const pickHtml = (c) => {
        const now = groupNow(c);
        const all = groupsFor(c);
        return `${all.length > 1 ? `<div class="ec-filters rm-types" role="group" aria-label="자료 종류"><span class="rm-chip-l">자료</span>${all.map((g) => `<button type="button" class="ec-filter${g === now ? ' is-on' : ''}" data-rm-potkind="${g}" aria-pressed="${g === now}">${GROUP[g][0]}</button>`).join('')}</div>` : ''}
            ${now !== 'dep' && all.includes('dep') ? `<label class="rm-toggle"><input type="checkbox" data-rm-potdep ${overlay ? 'checked' : ''}> 알려진 광상 함께 표시</label>` : ''}`;
    };
    const placesOf = (f, nameOf) => {
        const iso = f.properties.iso3;
        return iso.length ? iso.slice(0, 4).map((x) => esc(nameOf(x))).join(', ') + (iso.length > 4 ? ' 등' : '') : '해상';
    };
    const shaleHtml = (c, iso, nameOf) => {
        const rows = iso && groupNow(c) === 'shale' ? (shale?.rows || []).filter((r) => r.iso3.includes(iso)) : [];
        const want = c === 'oil_gas' ? ['oil', 'gas'] : [c];
        const cell = (r, k) => { const x = r.resources.find((y) => y.commodity === k && y.measure === 'technically_recoverable'); return x ? amount(x.value * 1000, k === 'gas' ? 'BCFG' : 'MMBO') : '—'; };
        const t = index.tables.find((x) => x.key === 'shale_eia_2013');
        return !rows.length ? '' : `<details class="rm-refs"><summary>${esc(nameOf(iso))} 셰일층 ${rows.length}곳(경계 없는 표, ${esc(t.assessed)}년)</summary>
            <p class="rm-small rm-dim">기술적으로 회수할 수 있는 양의 추정입니다. 경제성은 따지지 않았고, 위의 구역과 조사 방법이 달라 비교하거나 더하지 않습니다.</p>
            <ul>${rows.map((r) => `<li><b>${esc(r.basin)}</b> · ${esc(r.formation)} <span class="rm-dim">${want.map((k) => `${GOOD[k]} ${cell(r, k)}`).join(' · ')}</span></li>`).join('')}</ul>
            <p class="rm-small rm-dim">출처 <a href="${esc(t.source.url)}" target="_blank" rel="noopener">${esc(t.source.title)}</a> · ${esc(t.source.publisher)}</p></details>`;
    };
    const listHtml = (c, iso, nameOf, limit) => {
        if (!ready(c)) return `${index ? pickHtml(c) : ''}${wait}`;
        if (index === null) return '<p class="ec-empty">유망 구역 자료를 불러오지 못했습니다.</p>';
        const g = groupNow(c);
        const k = fuel(c);
        const all = areas(c, iso);
        const order = (f) => base(main(f, k)) ?? (f.properties.rating ? (HIGH.includes(f.properties.rating.value) ? -1 : -2) : -3);
        const rows = [...all].sort((a, b) => order(b) - order(a) || a.properties.name.localeCompare(b.properties.name));
        const used = layersOf(c, g).filter((l) => !iso || all.some((f) => f.layer === l));
        const other = iso && !rows.length ? groupsFor(c).filter((x) => x !== g) : [];
        return `${pickHtml(c)}<p class="rm-summary">${iso ? `${esc(nameOf(iso))}${g === 'dep' ? '의' : '에 걸친'} ` : ''}<b>${GOOD[c]}</b> ${g === 'dep' ? '광상' : '구역'} <b>${rows.length.toLocaleString('ko-KR')}</b>곳</p>
            <p class="rm-status">${GROUP[g][1]}</p>${failed(c) ? '<p class="rm-small rm-dim">자료 일부를 불러오지 못했습니다.</p>' : ''}
            ${rows.length ? '' : `<p class="rm-small rm-dim">이 나라에 걸친 자료가 없습니다. 평가 대상이 아니었을 수 있습니다.${other.length ? ` 다른 자료도 확인해 보세요: ${other.map((x) => GROUP[x][0]).join(', ')}.` : ''}</p>`}
            <ol class="rm-rank">${rows.slice(0, limit).map((f, i) => `<li><button type="button" class="ec-country" data-rm-zone="${esc(f.id)}"><span class="rm-rank-n">${i + 1}</span>
                <span class="ec-name">${esc(f.properties.name)}<br><span class="rm-dim">${placesOf(f, nameOf)} · ${f.properties.assessed_year || f.properties.source_year || '연도 미상'}${KIND[f.properties.kind] && g !== 'dep' ? ` · ${KIND[f.properties.kind]}` : ''}${f.older ? ' · 새 평가와 겹침' : ''}</span></span>
                <span class="rm-count rm-count-pot">${esc(gist(f, c))}</span></button></li>`).join('')}</ol>
            ${rows.length > limit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${(rows.length - limit).toLocaleString('ko-KR')}곳 남음)</button>` : ''}
            ${['est', 'shale'].includes(g) && rows.some((f) => main(f, k)) ? `<p class="rm-small rm-dim">숫자는 미발견 추정량의 평균이고 구역 전체의 값입니다. 여러 나라에 걸친 구역은 나라별로 나누지 않습니다.${c === 'gas' ? ' 가스는 가스가 주인 구역에 있을 양을 먼저 보였습니다.' : c === 'oil_gas' ? ' 목록은 석유 기준입니다.' : ''}</p>` : ''}
            ${shaleHtml(c, iso, nameOf)}${sourceHtml(used.length ? used : layersOf(c, g), nameOf)}`;
    };
    const estimate = (u, f) => {
        const lo = u.p95 != null ? ['p95', 95] : u.p90 != null ? ['p90', 90] : null;
        const hi = u.p5 != null ? ['p5', 5] : u.p10 != null ? ['p10', 10] : null;
        const field = u.field_type && (f.layer.group === 'shale' ? CONTINUOUS : FIELD)[u.field_type];
        return `<div class="rm-kv"><span>${GOOD[u.commodity] || esc(u.commodity)}${field ? `<br><span class="rm-dim">${field}</span>` : ''}</span><span><b>${u.mean == null ? '추정값' : '평균'} ${amount(valueOf(u), u.unit)}</b>
            ${lo && hi ? `<br><span class="rm-dim">${lo[1]}% 확률로 ${amount(u[lo[0]], u.unit)} 이상, ${hi[1]}% 확률로 ${amount(u[hi[0]], u.unit)} 이상</span>` : ''}${u.method ? `<br><span class="rm-dim">${esc(u.method)}</span>` : ''}</span></div>`;
    };
    const kv = (a, b) => `<div class="rm-kv"><span>${a}</span><span>${b}</span></div>`;
    const depositHtml = (f) => {
        const p = f.properties;
        const src = f.layer.sources;
        return `${kv('품목', esc(goods(p.commodities)))}${p.deposit_type ? kv('유형(원문)', esc(p.deposit_type)) : ''}${kv('상태(원문)', p.status_raw ? esc(p.status_raw) : '원문에 없음')}
            <h4>규모와 품위 <span class="rm-tag">원문 표기 그대로</span></h4>
            ${p.amounts_raw.length ? p.amounts_raw.map((x) => `<p class="rm-small">${esc(x.text)} <span class="rm-dim">${esc(src[x.source].title_ko)}</span></p>`).join('') : '<p class="rm-small rm-dim">원문에 값이 없습니다(0이 아님).</p>'}
            <p class="rm-small rm-dim">자료마다 기준과 연도가 다르고 매장량으로 확인된 값이 아닐 수 있습니다. 서로 더하지 않습니다.</p>
            <p class="rm-small rm-src">자료: ${p.sources.map((s) => `<a href="${esc(src[s].url)}" target="_blank" rel="noopener">${esc(src[s].title_ko)}</a>`).join(', ')}</p>`;
    };
    const claimsHtml = (f, nameOf) => (f.claims.length ? `<h4>여러 나라가 걸린 바다</h4>${f.claims.map((x) => `<p class="rm-small">${x.status === 'joint' ? '공동 관리 해역' : '주장이 겹치는 해역'}: ${x.iso3.map((i) => esc(nameOf(i))).join(', ')} <span class="rm-dim">구역 면적의 ${n(x.share_percent)}%</span></p>`).join('')}<p class="rm-small rm-dim">법적 경계에 대한 판단이 아닙니다. 해역 자료: <a href="https://doi.org/10.14284/632" target="_blank" rel="noopener">Flanders Marine Institute(VLIZ) 2023</a> · CC BY.</p>` : '');
    const detailHtml = (f, c, nameOf) => {
        const p = f.properties;
        const g = f.layer.group;
        const quantified = ['est', 'shale'].includes(g);
        return `<div class="rm-detail"><p class="rm-type">${GROUP[g][0]}${KIND[p.kind] && KIND[p.kind] !== GROUP[g][0] ? ` · ${KIND[p.kind]}` : ''}</p><h3>${esc(p.name)}</h3><p class="rm-status">${GROUP[g][1]}</p>
            ${f.older ? '<p class="rm-small"><b>더 새로운 평가와 절반 넘게 겹치는 옛 평가입니다.</b> 원문이 대체했다고 적지 않아 함께 둡니다.</p>' : ''}
            ${g === 'dep' ? depositHtml(f) : ''}
            ${quantified ? `<h4>확인된 자원 <span class="rm-tag">이미 발견</span></h4>
            ${p.identified.length ? p.identified.map((x) => kv(GOOD[x.commodity] || esc(x.commodity), `<b>${amount(x.value, x.unit)}</b><br><span class="rm-dim">평가 당시 알려진 광상의 양</span>`)).join('') : '<p class="rm-small rm-dim">원문에 값이 없습니다(0이 아님).</p>'}
            <h4>미발견 추정량 <span class="rm-tag rm-tag-pot">추정</span></h4>
            ${p.undiscovered.length ? p.undiscovered.map((u) => estimate(u, f)).join('') : `<p class="rm-small rm-dim">평가값이 없습니다.${p.not_assessed ? ` ${esc(p.not_assessed)}` : ''}</p>`}
            <p class="rm-small rm-dim">두 값은 뜻이 달라 더하지 않습니다.${p.undiscovered.some((u) => u.field_type) ? ' 유전과 가스전의 양도 더하지 않고 나란히 적었습니다.' : ''}</p>` : ''}
            ${p.rating ? `<h4>${g === 'focus' ? '고른 이유' : g === 'rank' ? '모델 순위' : '정성 등급'} <span class="rm-tag">양이 아님</span></h4>${g === 'rank' ? '' : kv(g === 'focus' ? '광화 유형(원문)' : '등급', esc(p.rating.value))}
                <p class="rm-small">${esc(p.rating.definition_ko)}</p><p class="rm-small rm-dim">원문: ${esc(p.rating.definition)}</p>
                ${g === 'focus' ? kv('대상 품목', esc(goods(p.commodities))) + kv('생산이나 자원이 확인된 품목', p.rating.documented.length ? esc(goods(p.rating.documented)) : '원문에 없음') : ''}
                ${p.rating.identified_reported != null ? kv('발표된 매장량·자원량', p.rating.identified_reported ? '있음(값은 원문 참조)' : '없음') : ''}` : ''}
            ${g === 'coal' ? kv('석탄 종류(원문)', p.coal_rank ? esc(p.coal_rank) : '원문에 없음') + kv('지질 시대(원문)', p.geologic_age ? esc(p.geologic_age) : '원문에 없음') : ''}
            ${claimsHtml(f, nameOf)}
            ${kv(g === 'dep' ? '자료 연도' : '평가 연도', p.assessed_year || p.source_year || '원문에 없음')}
            ${kv(g === 'dep' ? '나라' : '걸친 나라', p.iso3.length ? p.iso3.map((x) => `<button type="button" class="rm-link" data-rm-iso="${x}">${esc(nameOf(x))}</button>`).join(', ') : String(f.id).includes('74400101') ? '남극(어느 나라 영토로도 표시하지 않음)' : '해상(어느 나라의 200해리에도 들지 않거나 원문에 표시 없음)')}
            ${p.source_url && g !== 'dep' ? `<p class="rm-small rm-src">출처: <a href="${esc(p.source_url)}" target="_blank" rel="noopener">원문 자료</a></p>` : ''}${sourceHtml([f.layer], nameOf)}</div>`;
    };
    window.ResourceMonitorPotential = { load, ready, layers, areaOf, find, tooltip, legendHtml, listHtml, detailHtml, bounds, extent, choose, setOverlay, group: groupNow, groups: groupsFor, areas };
})();
