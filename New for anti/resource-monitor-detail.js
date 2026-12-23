// 자원 모니터 상세 자료 -- lazy loaders and HTML for the parts that sit next to
// the facility records: monthly national series, individual wells, prospects /
// offshore areas, dated ownership history.
//
// resource-monitor.js owns state, map and events; this file only turns the
// published JSON into series, point lists and HTML. Everything is reached from
// resource_monitor/manifest.json (file keys, regional_detail) and matched by
// ISO3 or facility id -- never by country name.
//
// Rules kept here:
//  - series with different definitions or units are drawn separately, never
//    summed, joined or converted;
//  - STEO outlook months are not drawn (history only);
//  - a missing month is a gap in the line, a reported 0 is drawn as 0;
//  - ownership without a source year is labelled as such, older records go
//    under 과거 기록 and never replace the current owner line.
(() => {
    const BASE = '/public/data/';
    const RM = 'resource_monitor/';
    const pending = new Map();
    const done = new Map(); // path -> data, or null when the file failed

    const load = (path) => {
        if (done.get(path)) return Promise.resolve(done.get(path));
        if (!pending.has(path)) {
            pending.set(path, fetch(BASE + path, { cache: 'no-cache' })
                .then((r) => { if (!r.ok) throw new Error(`${path} ${r.status}`); return r.json(); })
                .then((d) => { done.set(path, d); return d; })
                .catch((err) => { console.error('[ResourceMonitor] load failed', path, err); done.set(path, null); return null; })
                .finally(() => pending.delete(path)));
        }
        return pending.get(path);
    };
    const peek = (path) => done.get(path);
    const loadAll = (paths) => Promise.all(paths.filter((p) => done.get(p) === undefined || done.get(p) === null).map(load));

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (v) => {
        if (v == null || !Number.isFinite(Number(v))) return '—';
        const n = Number(v);
        return Math.abs(n) >= 100 ? Math.round(n).toLocaleString('ko-KR') : n.toLocaleString('ko-KR', { maximumFractionDigits: 3 });
    };

    // ---- which files a country needs ------------------------------------
    const regionsOf = (manifest, iso) => {
        const out = Object.entries(manifest?.regional_detail || {}).filter(([, list]) => list.includes(iso)).map(([k]) => k);
        if (iso === 'SAU' && !out.includes('mena')) out.push('mena'); // listed under country_summary.additional_countries
        return out;
    };
    const isEnergy = (c) => c === 'oil_gas' || c === 'oil' || c === 'gas';

    const REGION_FILES = {
        mena: ['mena_sea_supply'], southeast_asia: ['mena_sea_supply'], africa: ['africa_supply'],
        latin_america: ['latin_america_supply', 'latin_primary'], russia: ['russia_supply'], oceania: ['oceania_supply'],
    };
    const REGION_MONTHLY = {
        mena: ['mena_sea_steo_v1', 'mena_sea_monthly_v1'], southeast_asia: ['mena_sea_steo_v1', 'mena_sea_monthly_v1'],
        africa: ['africa_monthly_v1'], latin_america: ['latin_monthly_v1'], russia: ['russia_monthly_v1'], oceania: ['oceania_monthly_v1'],
    };
    const REGION_WELLS = {
        mena: ['mena_sea'], southeast_asia: ['mena_sea'], africa: ['IHFC'], russia: ['IHFC'], latin_america: ['latin_america'], oceania: ['oceania'],
    };
    const TH = { oil: 'thoil_v1', gas: 'thgas_v1', cond: 'thcond_v1' };
    const supplyPath = (manifest, key) => (manifest?.[key] ? RM + manifest[key] : null);
    const wellIndexes = (manifest, iso) => {
        const dirs = regionsOf(manifest, iso).flatMap((r) => REGION_WELLS[r]);
        if (iso === 'BRA') dirs.push('BRA');
        if (iso === 'COL' || iso === 'VEN') dirs.push('SGC');
        if (iso === 'THA') dirs.push('THA');
        return [...new Set(dirs)];
    };

    const pathsFor = (manifest, iso, commodity) => {
        const regs = regionsOf(manifest, iso);
        const p = [supplyPath(manifest, 'prospects'), ...regs.flatMap((r) => REGION_FILES[r]).map((k) => supplyPath(manifest, k))];
        if (isEnergy(commodity)) {
            p.push('energy_production/monthly_v1.json');
            for (const r of regs) for (const f of REGION_MONTHLY[r]) p.push(`energy_production/${f}.json`);
            if (iso === 'BRA') p.push('energy_production/BRA_states_v1.json');
            if (iso === 'THA') for (const f of Object.values(TH)) p.push(`energy_production/${f}.json`);
            for (const d of wellIndexes(manifest, iso)) p.push(`wells/${d}/index.json`);
        }
        return [...new Set(p.filter(Boolean))];
    };
    const supply = (manifest, key) => (manifest?.[key] ? peek(RM + manifest[key]) : null) || null;

    // ---- series ---------------------------------------------------------
    const COLOR = { oil: '#338ced', gas: '#e76624', rig: '#00a888' };
    const pointsOf = (months, at = 0) => Object.entries(months || {})
        .map(([m, row]) => [m, Array.isArray(row) ? row[at] : row])
        .filter(([, v]) => v != null && Number.isFinite(Number(v)))
        .map(([m, v]) => [m, Number(v)])
        .sort((a, b) => (a[0] < b[0] ? -1 : 1));

    const EIA = '미국 에너지정보청(EIA)';
    /** Monthly national series for one country; each entry keeps its own basis and unit. */
    const monthlySeries = (manifest, iso, commodity) => {
        const out = [];
        const push = (s) => { if (s.points.length) out.push(s); };
        const get = (f) => peek(`energy_production/${f}.json`);
        const wantOil = commodity !== 'gas';
        const wantGas = commodity !== 'oil';
        const latin = supply(manifest, 'latin_primary');
        if (wantOil) {
            const m = get('monthly_v1');
            push({ key: 'eia', kind: 'oil', title: '원유(리스 콘덴세이트 포함)', unit: '천 배럴/일', source: `${EIA} 국제 석유 월간`, points: pointsOf(m?.countries?.[iso]) });
            for (const [f, node] of [['mena_sea_steo_v1', get('mena_sea_steo_v1')], ['africa_monthly_v1', get('africa_monthly_v1')?.steo]]) {
                const c = node?.countries?.[iso];
                if (c) push({ key: `steo-${f}`, kind: 'oil', title: '원유(STEO)', unit: c.unit === 'million barrels per day' ? '백만 배럴/일' : c.unit, source: `${EIA} 단기 에너지 전망 · 실적 구간만`, note: `${c.last_historical}까지 실적입니다. 그 뒤 전망 구간은 그리지 않습니다. 위 시계열과 정의·단위가 달라 잇거나 더하지 않습니다.`, points: pointsOf(c.history).filter(([p]) => p <= c.last_historical) });
            }
            if (iso === 'BRA') push({ key: 'anp-oil', kind: 'oil', title: '원유(ANP 월보)', unit: '배럴/일', source: '브라질 석유청(ANP) 월간 생산 보고', points: pointsOf(Object.fromEntries(Object.entries(latin?.BRA?.monthly?.months || {}).map(([k, v]) => [k, v.oil]))) });
        }
        if (wantGas && iso === 'BRA') push({ key: 'anp-gas', kind: 'gas', title: '천연가스(ANP 월보)', unit: '천 m³/일', source: '브라질 석유청(ANP) 월간 생산 보고', points: pointsOf(Object.fromEntries(Object.entries(latin?.BRA?.monthly?.months || {}).map(([k, v]) => [k, v.gas]))) });
        const extra = [];
        const seen = new Set();
        const addX = (title, node, note) => {
            const pts = pointsOf(node?.countries?.[iso]);
            if (!pts.length || seen.has(title)) return;
            seen.add(title);
            extra.push({ key: `x-${title}`, kind: 'oil', title, unit: '천 배럴/일', source: `${EIA} 국제 석유 월간`, note, points: pts });
        };
        for (const n of [get('mena_sea_monthly_v1'), get('africa_monthly_v1')?.ngpl, get('latin_monthly_v1'), get('oceania_monthly_v1'), get('russia_monthly_v1')?.ngpl]) {
            addX('천연가스액(NGPL)', n, '가스 처리 과정에서 나온 액체입니다. 원유나 천연가스 생산량이 아닙니다.');
        }
        const ru = get('russia_monthly_v1');
        addX('원유·NGPL·기타 액체 합(출처 집계)', ru?.crude_ngpl_other);
        addX('석유·기타 액체 총계(출처 집계)', ru?.total_petroleum_liquids);
        return { main: out, extra };
    };

    // ---- line chart -----------------------------------------------------
    // One series, one axis. Charts that share `group` move their crosshair
    // together (rig count above, production below).
    const charts = new Map();
    let chartSeq = 0;
    const W = 320;
    const PAD = { l: 38, r: 8, t: 8, b: 16 };
    const mIndex = (m) => Number(m.slice(0, 4)) * 12 + Number(m.slice(5, 7)) - 1;
    const mLabel = (i) => `${Math.floor(i / 12)}-${String((i % 12) + 1).padStart(2, '0')}`;
    const niceMax = (v) => {
        if (!(v > 0)) return 1;
        const p = 10 ** Math.floor(Math.log10(v));
        return [1, 1.5, 2, 3, 4, 5, 6, 8, 10].map((k) => k * p).find((x) => x >= v * 0.999) || v;
    };
    const tick = (v) => (v >= 10000 ? `${(v / 1000).toLocaleString('ko-KR', { maximumFractionDigits: 1 })}K` : v.toLocaleString('ko-KR', { maximumFractionDigits: 3 }));

    const clip = (points, months) => {
        if (!months || !points.length) return points;
        const from = mIndex(points[points.length - 1][0]) - months + 1;
        return points.filter(([m]) => mIndex(m) >= from);
    };

    const chartSvg = (s, { height = 104, domain = null, group = null } = {}) => {
        const pts = s.points;
        const id = `rmc${chartSeq += 1}`;
        const x0 = domain ? domain[0] : mIndex(pts[0][0]);
        const x1 = domain ? domain[1] : mIndex(pts[pts.length - 1][0]);
        const max = niceMax(Math.max(...pts.map((p) => p[1])));
        const X = (i) => PAD.l + (x1 === x0 ? 0.5 : (i - x0) / (x1 - x0)) * (W - PAD.l - PAD.r);
        const Y = (v) => PAD.t + (1 - v / max) * (height - PAD.t - PAD.b);
        let d = '';
        let prev = null;
        for (const [m, v] of pts) {
            const i = mIndex(m);
            // A month the source does not have breaks the line.
            d += `${prev !== null && i - prev === 1 ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`;
            prev = i;
        }
        const lone = pts.filter(([m], k) => {
            const i = mIndex(m);
            return (k === 0 || i - mIndex(pts[k - 1][0]) !== 1) && (k === pts.length - 1 || mIndex(pts[k + 1][0]) - i !== 1);
        });
        const last = pts[pts.length - 1];
        const years = [];
        const y0 = Math.ceil(x0 / 12);
        const y1 = Math.floor(x1 / 12);
        const step = Math.max(1, Math.ceil((y1 - y0 + 1) / 5));
        for (let y = y0; y <= y1; y += step) years.push(y);
        charts.set(id, { pts: new Map(pts.map(([m, v]) => [mIndex(m), v])), x0, x1, X, Y, unit: s.unit, title: s.title, height, group });
        return `<div class="rm-chart" data-rmc="${id}"${group ? ` data-rmc-group="${group}"` : ''}>
            <svg viewBox="0 0 ${W} ${height}" role="img" aria-label="${esc(s.title)} ${esc(pts[0][0])}–${esc(last[0])}, 최근 ${fmt(last[1])} ${esc(s.unit)}">
                ${[0, max / 2, max].map((v) => `<line class="rm-c-grid" x1="${PAD.l}" x2="${W - PAD.r}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}"/><text class="rm-c-t" x="${PAD.l - 4}" y="${(Y(v) + 3).toFixed(1)}" text-anchor="end">${tick(v)}</text>`).join('')}
                ${years.map((y) => `<text class="rm-c-t" x="${X(y * 12).toFixed(1)}" y="${height - 4}" text-anchor="${X(y * 12) > W - 24 ? 'end' : 'middle'}">${y}</text>`).join('')}
                <path d="${d}" fill="none" stroke="${s.color || COLOR[s.kind]}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>
                ${lone.map(([m, v]) => `<circle cx="${X(mIndex(m)).toFixed(1)}" cy="${Y(v).toFixed(1)}" r="2" fill="${s.color || COLOR[s.kind]}"/>`).join('')}
                <circle class="rm-c-end" cx="${X(mIndex(last[0])).toFixed(1)}" cy="${Y(last[1]).toFixed(1)}" r="4" fill="${s.color || COLOR[s.kind]}"/>
                <g class="rm-c-hover" visibility="hidden"><line class="rm-c-cross" y1="${PAD.t}" y2="${height - PAD.b}"/><circle class="rm-c-end" r="4" fill="${s.color || COLOR[s.kind]}"/></g>
            </svg><div class="rm-c-tip" hidden></div></div>`;
    };

    const tableHtml = (cols, rows, label = '표로 보기') => `<details class="rm-table"><summary>${label}</summary><div class="rm-table-box"><table class="rm-metrics"><thead><tr>${cols.map((c) => `<th>${esc(c)}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td${i ? ' class="rm-num"' : ''}>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;

    const seriesCard = (s, months) => {
        const pts = clip(s.points, months);
        const last = pts[pts.length - 1];
        const head = `<div class="rm-nat-head"><span>${esc(s.title)}</span><span class="rm-nat-v">${fmt(last[1])} <em>${esc(s.unit)}</em> <small>${last[0]}</small></span></div>`;
        const src = `<div class="rm-small rm-dim">출처 ${esc(s.source)} · ${pts[0][0]}–${last[0]}${s.note ? ` · ${esc(s.note)}` : ''}</div>`;
        if (s.points.every((p) => p[1] === 0)) {
            return `<div class="rm-nat">${head}<p class="rm-small">출처가 전 기간 <b>0으로 보고</b>했습니다(자료 미확보가 아님).</p>${src}</div>`;
        }
        return `<div class="rm-nat">${head}${chartSvg({ ...s, points: pts })}${src}${tableHtml(['월', s.unit], pts.slice().reverse().map(([m, v]) => [m, fmt(v)]))}</div>`;
    };

    /** Pointer over a chart: crosshair + value in it and in its group. */
    const onChartMove = (e) => {
        const el = e.target.closest?.('[data-rmc]');
        if (!el) { clearHover(e.currentTarget); return; }
        const c = charts.get(el.dataset.rmc);
        const box = el.querySelector('svg').getBoundingClientRect();
        if (!c || !box.width) return;
        const vx = (e.clientX - box.left) / box.width * W;
        const i = Math.round(c.x0 + (vx - PAD.l) / (W - PAD.l - PAD.r) * (c.x1 - c.x0));
        const idx = Math.max(c.x0, Math.min(c.x1, i));
        const peers = c.group ? [...e.currentTarget.querySelectorAll(`[data-rmc-group="${c.group}"]`)] : [el];
        if (!c.group) clearHover(e.currentTarget, el);
        for (const p of peers) {
            const k = charts.get(p.dataset.rmc);
            if (!k) continue;
            const v = k.pts.get(idx);
            const g = p.querySelector('.rm-c-hover');
            const x = k.X(idx);
            g.setAttribute('visibility', 'visible');
            const ln = g.querySelector('line');
            ln.setAttribute('x1', x); ln.setAttribute('x2', x);
            const dot = g.querySelector('circle');
            dot.setAttribute('visibility', v == null ? 'hidden' : 'inherit');
            if (v != null) { dot.setAttribute('cx', x); dot.setAttribute('cy', k.Y(v)); }
            const tip = p.querySelector('.rm-c-tip');
            tip.hidden = false;
            tip.innerHTML = `<span>${mLabel(idx)}</span> <b>${v == null ? '자료 없음' : `${fmt(v)} ${esc(k.unit)}`}</b>`;
            tip.classList.toggle('is-left', x > W / 2);
        }
    };
    const clearHover = (root, keep) => {
        for (const p of root?.querySelectorAll?.('[data-rmc]') || []) {
            if (p === keep) continue;
            p.querySelector('.rm-c-hover')?.setAttribute('visibility', 'hidden');
            const t = p.querySelector('.rm-c-tip');
            if (t) t.hidden = true;
        }
    };

    // ---- rig count against production -----------------------------------
    const rigLabel = (manifest, iso, fallback) => {
        for (const key of ['mena_sea_supply']) {
            const r = supply(manifest, key)?.rig_keys;
            if (r && iso in r) return r[iso];
        }
        for (const key of ['oceania_supply', 'latin_america_supply']) {
            const c = supply(manifest, key)?.countries?.[iso];
            if (c) return c.rig_key;
        }
        if (iso === 'RUS' && supply(manifest, 'russia_supply')?.rig_count?.status === 'not_covered') return null;
        return fallback;
    };

    const compareHtml = (manifest, iso, commodity, rig, label, months) => {
        const kind = commodity === 'gas' ? 'gas' : 'oil';
        const base = rig?.by_country?.[label];
        const split = rig?.by_country_drill_for?.[label]?.[kind];
        const prod = monthlySeries(manifest, iso, kind).main[0];
        const word = kind === 'gas' ? '가스' : '원유';
        const wrap = (body) => `<section class="rm-sec"><h4>리그 수와 생산량 비교 <span class="rm-tag">국가 합계</span></h4>${body}</section>`;
        if (!base?.length || !split) return wrap(`<p class="rm-small rm-dim">Baker Hughes 자료에 이 나라의 ${word} 리그 구분이 없어 비교하지 않습니다(미확보 · 0이 아님).</p>`);
        if (!prod) return wrap(`<p class="rm-small rm-dim">이 나라의 월간 ${word} 생산량을 확보하지 못해 비교하지 않습니다. 연간 값은 월간 리그 수와 섞지 않습니다.</p>`);
        const rigPts = base.map((p, i) => [p.period, split[i]]).filter((p) => p[1] != null && Number.isFinite(Number(p[1])));
        const end = Math.max(mIndex(rigPts[rigPts.length - 1][0]), mIndex(prod.points[prod.points.length - 1][0]));
        const start = Math.max(end - (months || 9999) + 1, Math.min(mIndex(rigPts[0][0]), mIndex(prod.points[0][0])));
        const from = Math.max(start, mIndex(rigPts[0][0]), mIndex(prod.points[0][0]));
        const domain = [from, end];
        const inD = (l) => l.filter(([m]) => mIndex(m) >= from && mIndex(m) <= end);
        const a = inD(rigPts);
        const b = inD(prod.points);
        if (a.length < 2 || b.length < 2) return wrap('<p class="rm-small rm-dim">두 자료가 겹치는 기간이 짧아 비교하지 않습니다.</p>');
        const group = `cmp${chartSeq}`;
        const saudi = iso === 'SAU' ? ' 2024-01의 리그 수 급증은 출처의 집계 방식 변경이며 실제 시추 급증이 아닙니다.' : '';
        const rows = [];
        const am = new Map(a);
        const bm = new Map(b);
        for (let i = end; i >= from; i -= 1) rows.push([mLabel(i), fmt(am.get(mLabel(i))), fmt(bm.get(mLabel(i)))]);
        return wrap(`<div class="rm-nat">
            <div class="rm-c-name"><i style="background:${COLOR.rig}"></i>${word} 시추 리그 수 (기)</div>
            ${chartSvg({ title: `${word} 시추 리그 수`, unit: '기', color: COLOR.rig, points: a }, { height: 84, domain, group })}
            <div class="rm-c-name"><i style="background:${COLOR[kind]}"></i>${esc(prod.title)} (${esc(prod.unit)})</div>
            ${chartSvg({ ...prod, points: b }, { height: 84, domain, group })}
            <div class="rm-small rm-dim">같은 달끼리 위아래로 맞췄습니다. 단위가 달라 축을 겹치지 않았고, 리그 수로 생산량을 추정하지 않습니다.${saudi} 출처 Baker Hughes · ${esc(prod.source)}</div>
            ${tableHtml(['월', '리그(기)', prod.unit], rows)}</div>`);
    };

    // Brazil: reported monthly volume by state, land and sea apart.
    const statesHtml = (iso, commodity) => {
        if (iso !== 'BRA') return '';
        const d = peek('energy_production/BRA_states_v1.json');
        if (!d) return '';
        const use = Object.values(d.series).filter((s) => (s.product === 'PETRÓLEO' ? commodity !== 'gas' : commodity !== 'oil'));
        return use.map((s) => {
            const rows = [];
            let latest = '';
            for (const bySide of Object.values(s.states)) for (const mm of Object.values(bySide)) for (const m of Object.keys(mm)) if (m > latest) latest = m;
            for (const [st, bySide] of Object.entries(s.states)) for (const [side, mm] of Object.entries(bySide)) {
                rows.push([st, side === 'MAR' ? '해상' : '육상', mm[latest] ? mm[latest][0] : null]);
            }
            rows.sort((a, b) => (b[2] ?? -1) - (a[2] ?? -1));
            const unit = s.unit === '1000 m³' ? '천 m³' : s.unit;
            return `<details class="rm-table"><summary>주별 ${s.product === 'PETRÓLEO' ? '원유' : '천연가스'} 생산량 · ${latest} (${unit}/월)</summary>
                <div class="rm-table-box"><table class="rm-metrics"><thead><tr><th>주</th><th>구분</th><th>${unit}</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${esc(r[0])}</td><td>${r[1]}</td><td class="rm-num">${r[2] == null ? '자료 없음' : fmt(r[2])}</td></tr>`).join('')}</tbody></table></div>
                <p class="rm-small rm-dim">출처 브라질 석유청(ANP) · 월 물량이며 위 일평균 값과 단위가 다릅니다.</p></details>`;
        }).join('');
    };

    // Thailand: DMF source groups. One line per source row group and block.
    const thaiGroupSeries = (product, name) => {
        const d = peek(`energy_production/${TH[product]}.json`);
        const rows = d?.groups?.[name];
        if (!rows) return [];
        const by = new Map();
        for (const r of rows) {
            const k = r[2] || '';
            if (!by.has(k)) by.set(k, []);
            const v = r[1] == null || r[1] === '' ? NaN : Number(String(r[1]).replace(/,/g, ''));
            if (Number.isFinite(v)) by.get(k).push([r[0], v]);
        }
        const out = [];
        for (const [block, pts] of by) {
            pts.sort((a, b) => (a[0] < b[0] ? -1 : 1));
            // Two rows for one month in one block: the source does not say
            // which is right, so that line is not drawn.
            if (!pts.length || new Set(pts.map((p) => p[0])).size !== pts.length) continue;
            const ko = { oil: '원유', gas: '천연가스', cond: '콘덴세이트' }[product];
            out.push({ key: `th-${product}-${name}-${block}`, kind: product === 'gas' ? 'gas' : 'oil', title: `${ko} · ${name.trim()}${block ? ` (${block})` : ''}`, unit: d.unit === 'barrels' ? '배럴(출처 표기)' : d.unit, source: '태국 광물연료국(DMF)', note: d.rate_basis ? null : '일 단위인지 월 단위인지 출처에 적혀 있지 않습니다.', points: pts });
        }
        return out;
    };

    const nationalMonthlyHtml = (manifest, iso, commodity, months) => {
        if (!isEnergy(commodity)) return '';
        const paths = pathsFor(manifest, iso, commodity);
        if (paths.some((p) => peek(p) === undefined)) return '<section class="rm-sec"><h4>월간 생산량</h4><p class="rm-small rm-dim">월간 자료를 불러오는 중…</p></section>';
        const { main, extra } = monthlySeries(manifest, iso, commodity);
        const ranges = [[36, '3년'], [120, '10년'], [0, '전체']];
        const failed = peek('energy_production/monthly_v1.json') === null;
        const missing = [];
        if (commodity !== 'gas' && !main.some((s) => s.kind === 'oil')) missing.push('원유');
        if (commodity !== 'oil' && !main.some((s) => s.kind === 'gas')) missing.push('천연가스');
        return `<section class="rm-sec"><h4>월간 생산량 <span class="rm-tag">국가 합계 · 실적</span></h4>
            ${main.length || extra.length ? `<div class="rm-ranges" role="group" aria-label="기간">${ranges.map(([n, l]) => `<button type="button" class="rm-range${months === n ? ' is-on' : ''}" data-rm-range="${n}" aria-pressed="${months === n}">${l}</button>`).join('')}</div>` : ''}
            ${main.map((s) => seriesCard(s, months)).join('')}
            ${failed ? '<p class="rm-small rm-warn">월간 자료 파일을 불러오지 못했습니다.</p>' : missing.length ? `<p class="rm-small rm-dim">월간 ${missing.join('·')} 생산량은 확보하지 못했습니다(미확보 · 0이 아님).</p>` : ''}
            ${extra.length ? `<details class="rm-refs"><summary>관련 액체 생산량 ${extra.length}종</summary>${extra.map((s) => seriesCard(s, months)).join('')}</details>` : ''}
            ${statesHtml(iso, commodity)}</section>`;
    };

    // ---- wells ----------------------------------------------------------
    // class of a well for colour: 'live' only when the source's own status
    // says producing/active at its snapshot; 'hist' for old exploration sites.
    const LIVE = new Set(['PRODUZINDO', 'PRODUZINDO E INJETANDO', 'ACTIVE', 'PRODUCING HYDROCARBONS', 'PRODUCTOR']);
    const WELL_CLASS = {
        live: { ko: '출처 표기 생산·활동', color: [0, 168, 136] },
        other: { ko: '그 밖·상태 미상', color: [148, 163, 184] },
        hist: { ko: '과거 탐사 시추 지점', color: [152, 135, 239] },
    };
    const wellSets = (manifest, iso) => {
        const out = [];
        const add = (key, label, dir, names, asOf, cls) => {
            const idx = peek(`wells/${dir}/index.json`);
            const hit = Object.entries(idx?.shards || {}).filter(([k]) => names(k));
            if (hit.length) out.push({ key, label, asOf, cls, paths: hit.map(([k]) => `wells/${dir}/${k}`), count: hit.reduce((s, [, n]) => s + n, 0) });
        };
        for (const dir of wellIndexes(manifest, iso)) {
            if (dir === 'BRA') add('bra', '브라질 석유청 유정', 'BRA', () => true, '2026-03 상태 기준');
            else if (dir === 'SGC') add('sgc', '콜롬비아 지질조사국 유정', 'SGC', (k) => k.startsWith(`${iso}/`), '2022-10 기록');
            else if (dir === 'IHFC') add('hist', '과거 탐사 시추 지점', 'IHFC', (k) => k === `${iso}.json`, '현재 상태 미상', 'hist');
            else if (dir === 'THA') {
                const idx = peek('wells/THA/index.json');
                if (idx) out.push({ key: 'tha', label: '태국 DMF 시추 등록부', count: Object.values(idx.shards).reduce((s, n) => s + n, 0), paths: [], blocked: '좌표 기준계가 확인되지 않아 지도에 표시하지 않습니다' });
            } else {
                add('hist', '과거 탐사 시추 지점', dir, (k) => k === `${iso}/ihfc.json`, '현재 상태 미상', 'hist');
                add('active', '정부 유정 목록(활동 표기)', dir, (k) => k.startsWith(`${iso}/active`), '수집 시점 표기');
                add('other', '정부 유정 목록(그 밖)', dir, (k) => k.startsWith(`${iso}/other`), '수집 시점 표기');
                add('inventory', '정부 유정 목록', dir, (k) => k.startsWith(`${iso}/inventory`), '수집 시점 표기');
                const named = peek(`wells/${dir}/index.json`)?.named_wells;
                if (named?.path?.startsWith(`${iso}/`)) out.push({ key: 'named', label: '명칭 확인 시추공(USGS)', asOf: '2022년 자료', cls: 'hist', paths: [`wells/${dir}/${named.path}`], count: named.count });
            }
        }
        if (iso === 'ECU') {
            const w = supply(manifest, 'latin_primary')?.ECU?.wells;
            if (w?.length) out.push({ key: 'ecu', label: '살리나스 지역 유정 표본', asOf: '2026-04 자료 · 전국 목록 아님', inline: w, paths: [], count: w.length });
        }
        return out;
    };
    const wellsReady = (set) => (set.inline || set.paths.every((p) => Array.isArray(peek(p))));
    const wellRows = (set) => (set.inline || set.paths.flatMap((p) => peek(p) || []));
    const wellClass = (w, set) => set.cls || (LIVE.has(w.status_raw) ? 'live' : 'other');
    /** Zoom at which a set is drawn: long lists wait for a closer view. */
    const wellZoom = (set) => (set.count > 1000 ? 5 : 3.5);

    const wellHtml = (w, set, months) => {
        const kv = (k, v) => `<div class="rm-kv"><span>${k}</span><span>${v == null || v === '' ? '<span class="rm-dim">출처에 없음</span>' : esc(v)}</span></div>`;
        const idx = w.id?.startsWith('anp:') ? peek('wells/BRA/index.json') : null;
        const cards = [];
        if (idx) {
            const defs = [[1, '원유', 'm³/월', 'oil'], [2, '콘덴세이트', 'm³/월', 'oil'], [3, '수반가스', '천 m³/월', 'gas'], [4, '비수반가스', '천 m³/월', 'gas']];
            for (const [at, title, unit, kind] of defs) {
                const points = pointsOf(w.volumes, at);
                if (points.some((p) => p[1] > 0)) cards.push(seriesCard({ title, unit, kind, points, source: 'ANP 유정별 월 물량(2024년 이후)' }, months));
            }
            for (const [at, title, unit, kind] of [[1, '원유 일평균', '배럴/일', 'oil'], [2, '천연가스 일평균', '천 m³/일', 'gas']]) {
                const points = pointsOf(w.monthly, at);
                if (points.some((p) => p[1] > 0)) cards.push(seriesCard({ title, unit, kind, points, source: 'ANP 2023년 일평균', note: '월 물량과 단위가 달라 이어 붙이지 않습니다.' }, 0));
            }
        }
        const refs = w.references?.length ? w.references.join(', ') : null;
        return `<div class="rm-detail">
            <p class="rm-type"><span class="rm-dot" style="--c:rgb(${WELL_CLASS[wellClass(w, set)].color.join(',')})"></span>개별 시추공 · ${esc(set.label)}</p>
            <h3>${esc(w.name || w.id)}</h3>
            ${kv('상태(원문)', w.status_raw)}${kv('자료 시점', set.asOf)}${kv('유형(원문)', w.type_raw)}${kv('운영사', w.operator)}${kv('유전', w.field)}
            ${kv('위치', `${fmt(w.location?.lat)}, ${fmt(w.location?.lon)}${w.location?.setting === 'offshore' ? ' · 해상' : ''}`)}
            <h4>유정 생산량 <span class="rm-tag rm-tag-fac">이 유정만</span></h4>
            ${cards.length ? cards.join('') : '<p class="rm-small rm-dim">이 유정의 생산량은 확보하지 못했습니다(0이 아님).</p>'}
            <p class="rm-small rm-src">${refs ? `근거 문헌 ${esc(refs)}<br>` : ''}<span class="rm-dim">ID ${esc(w.id)}</span></p></div>`;
    };

    // ---- prospects, reference points, offshore areas --------------------
    const STAGE_KO = { discovered: '발견·미개발', 'in-development': '개발 중', proposed: '제안·계획', mothballed: '장기 휴지', shelved: '보류' };
    const stagesOf = (manifest, iso) => {
        const by = supply(manifest, 'prospects')?.countries?.[iso]?.by_stage || {};
        const map = new Map();
        for (const [st, ids] of Object.entries(by)) for (const id of ids) map.set(id, [...(map.get(id) || []), st]);
        return map;
    };
    const areasFor = (manifest, iso) => Object.entries(supply(manifest, 'prospects')?.areas || {})
        .filter(([, a]) => a.parties?.includes(iso)).map(([id, a]) => ({ id, ...a }));
    const AREA_KIND = { joint_regime: '공동개발구역', exploration_block: '탐사 광구', tender_area: '입찰 대상 구역' };
    const outlinesFor = (manifest) => supply(manifest, 'mena_sea_supply')?.field_outlines || {};

    /** Geological / deposit points that are not operating facilities. */
    const refPoints = (manifest, iso, commodity) => {
        const out = [];
        const hit = (c) => (isEnergy(commodity) ? (commodity === 'oil_gas' ? c === 'oil' || c === 'gas' : c === commodity) : c === commodity);
        if (iso === 'AUS') {
            for (const m of supply(manifest, 'prospects')?.australia_minerals || []) {
                if ((m.commodities || []).some(hit)) out.push({ id: m.id, name: m.name, location: m.location, kind: { deposit: '광상(미개발)', development: '개발 단계', care: '관리·휴지' }[m.stage] || m.stage, raw: `${m.status_raw} · ${m.commodities_raw}`, source: '호주 지구과학청(GA)' });
            }
        }
        const usgs = supply(manifest, 'mena_sea_supply')?.usgs_observations || [];
        for (const u of usgs) if (u.country_iso3 === iso && hit(u.commodity)) out.push({ id: u.id, name: u.name, location: u.location, kind: { Exploration: '탐사 지점', Deposits: '광상', Development: '개발 지점' }[u.layer] || u.layer, raw: [u.status_raw, u.source_year].filter(Boolean).join(' · '), source: 'USGS' });
        if (commodity === 'rare_earths') {
            const g = iso === 'RUS' ? supply(manifest, 'russia_supply')?.rare_earth_geology : supply(manifest, 'latin_america_supply')?.countries?.[iso]?.rare_earth_geology;
            for (const [id, p] of Object.entries(g?.points || {})) out.push({ id: `ree:${id}`, name: p.name, location: p.location, kind: { Deposit: '광상', Showing: '징후', Occurrence: '산출지' }[p.category_raw] || p.category_raw, raw: p.production_raw, source: 'USGS 희토류 산출지 DB(2018)' });
        }
        return out;
    };
    const refProjects = (manifest, iso, commodity) => {
        const af = supply(manifest, 'africa_supply');
        const pick = (l) => (l || []).filter((p) => p.country_iso3 === iso && (p.commodity === commodity || (isEnergy(commodity) && ['oil', 'gas'].includes(p.commodity))));
        return { projects: pick(af?.projects), events: pick(af?.events), output: (af?.reported_output || []).filter((o) => o.country_iso3 === iso && o.metrics.some((m) => m.commodity === commodity)) };
    };

    const areasHtml = (manifest, iso, commodity) => {
        if (!isEnergy(commodity)) return '';
        const list = areasFor(manifest, iso);
        const src = manifest?.sources || {};
        return `<section class="rm-sec"><h4>해상 광구·공동개발구역</h4>${list.length ? `<ul class="rm-areas">${list.map((a) => `<li><b>${esc(a.name)}</b> <span class="rm-dim">${AREA_KIND[a.kind] || esc(a.kind)}</span>
            ${a.geometry ? '' : '<br><span class="rm-warn">확인된 경계 좌표가 없어 지도에 그리지 않습니다.</span>'}
            ${a.treaty_url ? ` · <a href="${esc(a.treaty_url)}" target="_blank" rel="noopener">조약 원문</a>` : ''}${a.reference_url ? ` · <a href="${esc(a.reference_url)}" target="_blank" rel="noopener">참고</a>` : ''}
            <span class="rm-cite-text">${esc(src[a.source_key]?.dataset || '')}</span></li>`).join('')}</ul><p class="rm-small rm-dim">참고용 경계이며 법적 경계가 아닙니다.</p>`
            : '<p class="rm-small rm-dim">이 나라의 해상 광구 경계는 확보하지 못했습니다(광구가 없다는 뜻이 아님).</p>'}</section>`;
    };

    const EVENT_KO = { construction_started: '착공', infill_drilling: '추가 시추', production_started: '생산 시작', inactive: '비활동', interruption: '중단', commissioned: '가동 개시', expansion: '확장', mining_started: '채굴 시작' };
    const projectsHtml = (manifest, iso, commodity) => {
        const { projects, events, output } = refProjects(manifest, iso, commodity);
        if (!projects.length && !events.length && !output.length) return '';
        return `<section class="rm-sec"><h4>보고서에 나온 프로젝트 <span class="rm-tag">좌표 없음 · 지도 미표시</span></h4><ul class="rm-areas">
            ${projects.map((p) => `<li><b>${esc(p.name)}</b> · ${esc(p.operator || '운영사 미상')} · ${esc(p.stage_raw)} <span class="rm-dim">(${esc(p.publication)} USGS)</span></li>`).join('')}
            ${events.map((e) => `<li><b>${esc(e.name)}</b> · ${esc(EVENT_KO[e.event] || e.event)} · ${esc(e.participant || '')} <span class="rm-dim">(${e.year} USGS 연감)</span></li>`).join('')}
            ${output.map((o) => `<li><b>${esc(o.name)}</b> <span class="rm-dim">${o.scope === 'combined' ? '여러 광산 합산 보고' : '운영사 단위 보고'}</span>${o.metrics.filter((m) => m.commodity === commodity).map((m) => `<br>${m.year} ${esc(m.basis)} ${fmt(m.value)} ${esc(m.unit)}`).join('')}</li>`).join('')}</ul></section>`;
    };

    // ---- facility: ownership with dates ---------------------------------
    const share = (o) => `${esc(o.name)}${o.share_pct != null ? ` ${fmt(o.share_pct)}%` : ''}`;
    const srcName = (manifest, key) => { const s = manifest?.sources?.[key]; return s ? `${s.dataset}${s.release ? ` (${s.release})` : ''}` : key; };

    const historyHtml = (manifest, f) => {
        const d = f.detail || {};
        const rows = []; // [when, what, who, source]
        for (const h of d.equity_history || []) rows.push([h.year, '지분', h.owners.map(share).join('<br>'), srcName(manifest, h.source_key)]);
        for (const h of d.owner_history || []) rows.push([h.year, '소유', esc(h.owners_raw || h.operators_raw || ''), h.title || srcName(manifest, h.source_key)]);
        for (const h of d.operator_history || []) rows.push([h.year, '운영', esc(h.operator), srcName(manifest, h.source_key)]);
        if (d.operator_raw || d.owners_raw) {
            // The source dates the location, not the ownership.
            const y = d.location_year ? `연도 미상(위치 ${d.location_year})` : null;
            if (d.operator_raw) rows.push([y, '운영', esc(d.operator_raw), srcName(manifest, 'africa_gis')]);
            if (d.owners_raw) rows.push([y, '지분', [].concat(d.owners_raw).map(esc).join('<br>'), srcName(manifest, 'africa_gis')]);
        }
        const r = d.historical_refinery;
        if (r) {
            if (r.operator) rows.push([r.year, '운영', esc(r.operator), `${srcName(manifest, r.source_key)}`]);
            if (r.interests?.length) rows.push([r.year, '지분', r.interests.map(share).join('<br>'), srcName(manifest, r.source_key)]);
        }
        const lat = supply(manifest, 'latin_primary');
        const issuer = lat?.refinery_equity?.issuer_disclosures?.[f.id];
        if (issuer) rows.push([issuer.year, '공시', `${esc(issuer.owner)}${issuer.ownership === 'wholly_owned' ? ' 단독 소유(출처 표현)' : ''}${issuer.share_pct != null ? ` ${fmt(issuer.share_pct)}%` : ''}`, srcName(manifest, issuer.source_key)]);
        const corp = lat?.corporate_history?.[f.id];
        if (corp) {
            if (corp.review_year) rows.push([corp.review_year, '거래 심사', `${esc(corp.company)} · 인수자 ${esc(corp.buyer || '')}`, srcName(manifest, corp.source_key)]);
            else rows.push([String(corp.reported || '').slice(0, 7) || null, '회사 지분', (corp.shareholders || []).map(share).join('<br>') || esc(corp.company), srcName(manifest, corp.source_key)]);
            const s = corp.subsequent_event;
            if (s) rows.push([String(s.effective).slice(0, 7), '회사 지분', `${esc(s.shareholder)} ${s.share_pct != null ? `${fmt(s.share_pct)}%` : ''}`, srcName(manifest, s.source_key)]);
        }
        if (!rows.length) return '';
        const uniq = new Map(rows.map((r) => [r.join('|'), r]));
        rows.splice(0, rows.length, ...uniq.values());
        rows.sort((a, b) => String(b[0] ?? '').localeCompare(String(a[0] ?? '')));
        return `<h4>연도별 운영·소유 기록 <span class="rm-tag">해당 시점 기준</span></h4>
            <table class="rm-metrics"><thead><tr><th>시점</th><th>구분</th><th>내용</th><th>출처</th></tr></thead><tbody>${rows.map((x) => `<tr><td>${x[0] ? esc(x[0]) : '연도 미상'}</td><td>${x[1]}</td><td>${x[2]}</td><td class="rm-dim">${esc(x[3] || '')}</td></tr>`).join('')}</tbody></table>
            <p class="rm-small rm-dim">각 시점의 기록입니다. 현재 소유관계로 읽지 마세요.</p>`;
    };

    /** Official registry rows for this facility (Brazil concessions, refinery groups). */
    const registryHtml = (manifest, f) => {
        const lat = supply(manifest, 'latin_primary');
        const c = lat?.BRA?.concessions?.fields?.[f.id];
        const g = lat?.BRA?.refinery_groups?.sites?.[f.id];
        let out = '';
        if (c) {
            out += `<h4>광권 지분 <span class="rm-tag">브라질 석유청 등록</span></h4>
                <div class="rm-kv"><span>등록 운영사</span><span>${esc(c.operator_raw || '출처에 없음')}</span></div>
                <div class="rm-kv"><span>참여사</span><span>${(c.participants || []).map((p) => `${esc(p.name)} ${p.share_pct != null ? `${fmt(p.share_pct)}%` : '지분율 미공개'}${p.operator ? ' (운영)' : ''}`).join('<br>') || '출처에 없음'}</span></div>
                <p class="rm-small rm-dim">기준 ${esc(manifest?.sources?.anp_participants?.release || '')} · ${esc(srcName(manifest, 'anp_participants'))}</p>`;
        }
        if (g) out += `<div class="rm-kv"><span>소속 그룹</span><span>${esc(g.group_raw)} <span class="rm-dim">지분율 미공개 · ${esc(srcName(manifest, lat.BRA.refinery_groups.source_key))}</span></span></div>`;
        return out;
    };

    /** Monthly / quarterly output published for this one facility. */
    const facilitySeriesHtml = (manifest, f, months) => {
        const out = [];
        const lat = supply(manifest, 'latin_primary');
        const cu = f.country_iso3 === 'CHL' ? lat?.CHL?.copper : null;
        for (const s of Object.values(cu?.series || {})) {
            if (s.id === f.id) out.push(seriesCard({ title: `구리(${s.label})`, unit: '천 톤(구리 함량)/월', kind: 'oil', points: pointsOf(s.months), source: srcName(manifest, cu.source_key) }, months));
        }
        if (f.country_iso3 === 'THA') {
            for (const p of Object.keys(TH)) {
                const d = peek(`energy_production/${TH[p]}.json`);
                const names = [...Object.entries(d?.field_refs || {}).filter(([, id]) => id === f.id).map(([n]) => n),
                    ...Object.entries(d?.block_refs || {}).filter(([, r]) => r.id === f.id).map(([n]) => n)];
                for (const n of names) for (const s of thaiGroupSeries(p, n)) out.push(seriesCard(s, months));
            }
        }
        if (f.country_iso3 === 'ARG' && lat?.lithium) {
            const L = lat.lithium;
            for (const [name, p] of Object.entries(L.annual?.projects || {})) {
                if (p.facility_id !== f.id) continue;
                const rows = Object.entries(p.years).map(([y, v]) => [y, v.value == null ? '자료 없음' : fmt(v.value)]);
                if (L.issuer_quarterly?.project === name) for (const [q, v] of Object.entries(L.issuer_quarterly.periods)) rows.push([`${q} (운영사 공시, t)`, fmt(v.value)]);
                out.push(`<div class="rm-nat"><div class="rm-nat-head"><span>리튬 · 프로젝트 전체</span><span class="rm-nat-v"><em>연간은 톤 LCE</em></span></div><table class="rm-metrics"><tbody>${rows.map((r) => `<tr><td>${esc(r[0])}</td><td class="rm-num">${r[1]}</td></tr>`).join('')}</tbody></table><p class="rm-small rm-dim">출처 ${esc(srcName(manifest, L.annual.source_key))} · 연간과 분기는 출처가 달라 더하지 않습니다.</p></div>`);
            }
        }
        return out.length ? `<h4>기간별 생산량 <span class="rm-tag rm-tag-fac">이 시설만</span></h4>${out.join('')}` : '';
    };

    window.ResourceMonitorDetail = {
        load, loadAll, peek, pathsFor, supply, regionsOf, isEnergy,
        nationalMonthlyHtml, compareHtml, rigLabel, monthlySeries, tableHtml,
        wellSets, wellsReady, wellRows, wellClass, wellZoom, wellHtml, WELL_CLASS,
        STAGE_KO, stagesOf, areasFor, outlinesFor, refPoints, projectsHtml, areasHtml, AREA_KIND,
        historyHtml, registryHtml, facilitySeriesHtml,
        onChartMove, clearHover, resetCharts: () => charts.clear(),
    };
})();
