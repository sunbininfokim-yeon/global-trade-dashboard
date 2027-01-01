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
        latin_america: ['latin_america_supply', 'latin_primary'], russia: ['russia_supply'], oceania: ['oceania_supply'], cis_central_asia: [],
        ukraine: [], mongolia: [], north_america: ['port_cargo'], northeast_asia: ['northeast_asia_supply'], south_asia: [], saudi_arabia: [], europe: [],
    };
    const REGION_MONTHLY = {
        mena: ['mena_sea_steo_v1', 'mena_sea_monthly_v1'], southeast_asia: ['mena_sea_steo_v1', 'mena_sea_monthly_v1'],
        africa: ['africa_monthly_v1'], latin_america: ['latin_monthly_v1'], russia: ['russia_monthly_v1'], oceania: ['oceania_monthly_v1'],
        cis_central_asia: ['cis_monthly_v1'], ukraine: ['ukr_mng_monthly_v1'], mongolia: ['ukr_mng_monthly_v1'],
        northeast_asia: ['northeast_asia_monthly_v1'],
        north_america: ['north_america_monthly_v1'], south_asia: ['south_asia_monthly_v1'], saudi_arabia: [], europe: ['europe_monthly_v1'],
    };
    const REGION_WELLS = {
        mena: ['mena_sea'], southeast_asia: ['mena_sea'], africa: ['IHFC'], russia: ['IHFC'], latin_america: ['latin_america'], oceania: ['oceania'],
        cis_central_asia: ['cis'], ukraine: ['ukr_mng'], mongolia: ['ukr_mng'], north_america: [], northeast_asia: ['northeast_asia'], south_asia: ['south_asia'], saudi_arabia: [], europe: ['europe'],
    };
    // National statistics offices' own monthly files (states / provinces inside).
    const DOMESTIC = { USA: 'usa_domestic_v1', CAN: 'can_domestic_v1', MEX: 'mex_domestic_v1' };
    // Eurostat and Sodir, one small file per country. No file for the United Kingdom and Kosovo (reuse terms).
    for (const iso of 'ALB AUT BEL BGR BIH CYP CZE DEU DNK ESP EST FIN FRA GRC HRV HUN IRL ISL ITA LTU LUX LVA MKD MLT MNE NLD NOR POL PRT ROU SRB SVK SVN SWE TUR'.split(' ')) DOMESTIC[iso] = `europe_domestic/${iso}`;
    const domesticPath = (iso) => (DOMESTIC[iso] ? `energy_production/${DOMESTIC[iso]}.json` : null);
    const TH = { oil: 'thoil_v1', gas: 'thgas_v1', cond: 'thcond_v1' };
    const supplyPath = (manifest, key) => (manifest?.[key] ? RM + manifest[key] : null);
    const wellIndexes = (manifest, iso) => {
        const dirs = regionsOf(manifest, iso).flatMap((r) => REGION_WELLS[r] || []);
        if (iso === 'BRA') dirs.push('BRA');
        if (iso === 'COL' || iso === 'VEN') dirs.push('SGC');
        if (iso === 'THA') dirs.push('THA');
        return [...new Set(dirs)];
    };

    const pathsFor = (manifest, iso, commodity) => {
        const regs = regionsOf(manifest, iso);
        const p = [supplyPath(manifest, 'prospects'), ...regs.flatMap((r) => REGION_FILES[r] || []).map((k) => supplyPath(manifest, k))];
        if (isEnergy(commodity)) {
            p.push('energy_production/monthly_v1.json');
            for (const r of regs) for (const f of REGION_MONTHLY[r] || []) p.push(`energy_production/${f}.json`);
            if (iso === 'BRA') p.push('energy_production/BRA_states_v1.json');
            if (iso === 'MEX') p.push('energy_production/north_america_monthly_v1.json');
            if (iso === 'THA') for (const f of Object.values(TH)) p.push(`energy_production/${f}.json`);
            for (const d of wellIndexes(manifest, iso)) p.push(`wells/${d}/index.json`);
        }
        p.push(domesticPath(iso));
        if (iso === 'MEX') p.push(supplyPath(manifest, 'port_cargo'));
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

    // ---- domestic statistics (United States, Canada, Mexico) -------------
    // Own definitions and units, so each stays its own card. `part` = one grade
    // of a total that is already shown.
    const DOM = {
        oil_state: { ko: '원유(미국 국내 통계)', unit: '천 배럴/일', kind: 'oil' },
        gas_dry: { ko: '건성 천연가스', unit: '백만 입방피트/월', kind: 'gas' },
        gas_marketed: { ko: '시장 출하 천연가스(액체분 포함)', unit: '백만 입방피트/월', kind: 'gas', note: '건성 가스보다 범위가 넓어 서로 더하지 않습니다.' },
        coal_month: { ko: '석탄', unit: '천 쇼트톤/월', kind: 'coal', note: '최근 몇 달은 광산 조사로 바뀌기 전의 EIA 추정치일 수 있습니다.' },
        coal_state: { ko: '석탄 광산 생산', unit: '쇼트톤/년' },
        uranium: { ko: '우라늄 정광(U3O8)', unit: '백만 파운드/년' },
        oil_total: { ko: '원유 생산 합계(역청·합성원유 포함)', unit: 'm³/월', kind: 'oil' },
        oil_light: { ko: '경질·중질(中質) 원유', unit: 'm³/월', kind: 'oil', part: true },
        oil_heavy: { ko: '중질(重質) 원유', unit: 'm³/월', kind: 'oil', part: true },
        oil_bitumen: { ko: '비개질 역청(오일샌드)', unit: 'm³/월', kind: 'oil', part: true },
        oil_synthetic: { ko: '합성원유', unit: 'm³/월', kind: 'oil', part: true },
        oil_condensate: { ko: '콘덴세이트(원유 합계에 없음)', unit: 'm³/월', kind: 'oil', part: true },
        oil_pentanes: { ko: '펜탄 플러스(원유 합계에 없음)', unit: 'm³/월', kind: 'oil', part: true },
        gas_marketable: { ko: '판매 가능 천연가스', unit: '천 m³/월', kind: 'gas' },
        coal_total: { ko: '석탄', unit: '천 톤/월', kind: 'coal' },
        mx_gold: { ko: '금', unit: 'kg/월' }, mx_silver: { ko: '은', unit: 'kg/월' }, mx_lead: { ko: '납', unit: '톤/월' }, mx_copper: { ko: '구리', unit: '톤/월' },
        mx_zinc: { ko: '아연', unit: '톤/월' }, mx_coal: { ko: '비점결탄', unit: '톤/월' }, mx_iron_ore: { ko: '철광석 펠릿', unit: '톤/월' },
        mx_manganese: { ko: '망간', unit: '톤/월' }, mx_graphite: { ko: '흑연', unit: '톤/월' },
        eu_crude: { ko: '원유 국내 생산(Eurostat)', unit: '천 톤/월', kind: 'oil', note: '무게 단위라 EIA의 배럴 값과 비교하거나 더하지 않습니다.' },
        eu_gas: { ko: '천연가스 국내 생산(Eurostat)', unit: '백만 m³/월', kind: 'gas' },
        eu_hard_coal: { ko: '경질탄 국내 생산(Eurostat)', unit: '천 톤/월', kind: 'coal', note: '갈탄과 열량이 달라 더하지 않습니다.' },
        eu_brown_coal: { ko: '갈탄 국내 생산(Eurostat)', unit: '천 톤/월', kind: 'coal' },
        no_oil: { ko: '원유 판매 가능량(노르웨이 Sodir)', unit: '백만 Sm³/월', kind: 'oil', note: '노르웨이 대륙붕 전체입니다. 다른 출처와 정의·단위가 달라 더하지 않습니다.' },
        no_gas: { ko: '천연가스 판매 가능량(노르웨이 Sodir)', unit: '십억 Sm³/월', kind: 'gas', note: '노르웨이 대륙붕 전체입니다. 다른 출처와 정의가 달라 더하지 않습니다.' },
        no_ngl: { ko: '천연가스액 판매 가능량(노르웨이 Sodir)', unit: '백만 Sm³/월', kind: 'oil', part: true },
        no_condensate: { ko: '콘덴세이트 판매 가능량(노르웨이 Sodir)', unit: '백만 Sm³/월', kind: 'oil', part: true },
    };
    const DOM_AREA = { USA: '주', CAN: '주·준주' };
    const domesticSeries = (iso, commodity) => (peek(domesticPath(iso))?.series || [])
        .filter((s) => (commodity === 'oil_gas' ? s.commodity === 'oil' || s.commodity === 'gas' : s.commodity === commodity));
    const periodAt = (item, i, monthly) => (monthly ? mLabel(mIndex(item.start) + i) : String(Number(item.start) + i));
    const areaPoints = (s, area) => {
        const item = s.areas[area];
        return (item?.values || []).map((v, i) => [periodAt(item, i, s.frequency === 'M'), v]).filter(([, v]) => v != null);
    };
    const domesticSource = (iso, s) => {
        const x = peek(domesticPath(iso))?.sources?.[s.source];
        return x ? `${x.dataset}(${x.collected} 수집)` : s.source;
    };
    const domesticCard = (iso, s) => {
        const d = DOM[s.key] || {};
        const hidden = s.withheld?.[s.national]?.length;
        const note = [d.note, s.note_ko, s.preliminary_from ? `${s.preliminary_from}부터 잠정치입니다.` : '', hidden ? `출처가 공개하지 않은 달 ${hidden}개는 비워 두었습니다(0이 아님).` : ''].filter(Boolean).join(' ');
        return { key: `dom-${s.key}`, kind: d.kind, color: COLOR[d.kind] || '#94a3b8', title: d.ko || s.basis, unit: d.unit || s.unit, source: domesticSource(iso, s), note: note || null, points: areaPoints(s, s.national) };
    };
    /** Latest value of every state or province. Suppressed is said, not zero. */
    const domesticAreasHtml = (iso, s) => {
        const names = [...new Set([...Object.keys(s.areas), ...Object.keys(s.withheld || {})])].filter((a) => a !== s.national);
        if (!names.length) return '';
        const d = DOM[s.key] || {};
        const all = areaPoints(s, s.national);
        const latest = all[all.length - 1][0];
        const rows = names.map((a) => {
            const pts = areaPoints(s, a);
            const hit = pts.find(([p]) => p === latest);
            const last = pts[pts.length - 1];
            const hidden = s.withheld?.[a]?.includes(latest);
            return [a, hit ? hit[1] : null, hidden ? '출처 비공개(0이 아님)' : last ? `자료 없음 · 마지막 ${last[0]} ${fmt(last[1])}` : '자료 없음'];
        }).sort((a, b) => (b[1] ?? -1) - (a[1] ?? -1) || a[0].localeCompare(b[0]));
        return `<details class="rm-table"><summary>${DOM_AREA[iso] || '지역'}별 ${esc(d.ko || s.basis)} · ${latest}</summary><div class="rm-table-box"><table class="rm-metrics"><thead><tr><th>${DOM_AREA[iso] || '지역'}</th><th>${esc(d.unit || s.unit)}</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${esc(r[0])}</td><td class="rm-num">${r[1] == null ? `<span class="rm-dim">${esc(r[2])}</span>` : fmt(r[1])}</td></tr>`).join('')}</tbody></table></div>
            <p class="rm-small rm-dim">출처 ${esc(domesticSource(iso, s))}</p></details>`;
    };
    const domesticAnnualHtml = (iso, s) => {
        const d = DOM[s.key] || {};
        const pts = areaPoints(s, s.national);
        const last = pts[pts.length - 1];
        const rows = [...pts.map(([y, v]) => [y, fmt(v)]), ...(s.withheld?.[s.national] || []).map((y) => [y, '출처 비공개(W)'])].sort((a, b) => (a[0] < b[0] ? 1 : -1));
        return `<div class="rm-nat"><div class="rm-nat-head"><span>${esc(d.ko || s.basis)}</span><span class="rm-nat-v">${fmt(last[1])} <em>${esc(d.unit || s.unit)}</em> <small>${last[0]}</small></span></div>
            ${s.withheld?.[s.national] ? `<p class="rm-small">${s.withheld[s.national].map(esc).join(', ')}년은 출처가 비공개(W)로 두었습니다. 0이 아닙니다.</p>` : ''}
            <div class="rm-small rm-dim">연간 · 출처 ${esc(domesticSource(iso, s))}</div>${tableHtml(['연도', d.unit || s.unit], rows)}${domesticAreasHtml(iso, s)}</div>`;
    };
    const domesticMinesHtml = (iso, commodity) => {
        const m = commodity === 'coal' ? peek(domesticPath(iso))?.coal_mines : null;
        if (!m) return '';
        return `<details class="rm-table"><summary>석탄광별 생산량 ${m.year} · 상위 50곳 / 생산 ${fmt(m.producing)}곳</summary><div class="rm-table-box"><table class="rm-metrics"><thead><tr><th>광산(운영사)</th><th>쇼트톤</th></tr></thead><tbody>${m.rows.slice(0, 50).map((r) => `<tr><td>${esc(r[1])}<br><span class="rm-dim">${esc(r[5])} · ${esc(r[2])}</span></td><td class="rm-num">${fmt(r[6])}</td></tr>`).join('')}</tbody></table></div>
            <p class="rm-small rm-dim">출처에 좌표가 없어 지도와 시설 목록에는 연결하지 않았습니다. 출처 ${esc(domesticSource(iso, { source: m.source }))}</p></details>`;
    };
    const domesticTables = (iso, commodity) => domesticSeries(iso, commodity).map((s) => (s.frequency === 'A' ? domesticAnnualHtml(iso, s) : domesticAreasHtml(iso, s))).join('') + domesticMinesHtml(iso, commodity);
    /** Coal and metals, for the countries with a monthly national file. */
    const domesticOnlyHtml = (iso, commodity, months) => {
        if (!DOMESTIC[iso]) return '';
        const doc = peek(domesticPath(iso));
        if (doc === undefined) return '<section class="rm-sec"><h4>국내 통계</h4><p class="rm-small rm-dim">불러오는 중…</p></section>';
        const list = domesticSeries(iso, commodity);
        if (!list.length) return doc === null ? '<section class="rm-sec"><h4>국내 통계</h4><p class="rm-small rm-warn">국내 통계 파일을 불러오지 못했습니다.</p></section>' : '';
        const monthly = list.filter((s) => s.frequency === 'M');
        return `<section class="rm-sec"><h4>${monthly.length ? '월간 생산량' : '국내 통계'} <span class="rm-tag">국가 합계</span></h4>
            ${monthly.length ? rangeHtml(months) : ''}${monthly.map((s) => seriesCard(domesticCard(iso, s), months)).join('')}${domesticTables(iso, commodity)}</section>`;
    };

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
            for (const [f, node] of [['mena_sea_steo_v1', get('mena_sea_steo_v1')], ['africa_monthly_v1', get('africa_monthly_v1')?.steo], ['cis_monthly_v1', get('cis_monthly_v1')?.steo], ['north_america_monthly_v1', get('north_america_monthly_v1')?.steo]]) {
                const c = node?.countries?.[iso];
                if (c) push({ key: `steo-${f}`, kind: 'oil', title: '원유(STEO)', unit: c.unit === 'million barrels per day' ? '백만 배럴/일' : c.unit, source: `${EIA} 단기 에너지 전망 · 실적 구간만`, note: `${c.last_historical}까지 실적입니다. 그 뒤 전망 구간은 그리지 않습니다. 위 시계열과 정의·단위가 달라 잇거나 더하지 않습니다.`, points: pointsOf(c.history).filter(([p]) => p <= c.last_historical) });
            }
            if (iso === 'BRA') push({ key: 'anp-oil', kind: 'oil', title: '원유(ANP 월보)', unit: '배럴/일', source: '브라질 석유청(ANP) 월간 생산 보고', points: pointsOf(Object.fromEntries(Object.entries(latin?.BRA?.monthly?.months || {}).map(([k, v]) => [k, v.oil]))) });
        }
        if (wantGas && iso === 'BRA') push({ key: 'anp-gas', kind: 'gas', title: '천연가스(ANP 월보)', unit: '천 m³/일', source: '브라질 석유청(ANP) 월간 생산 보고', points: pointsOf(Object.fromEntries(Object.entries(latin?.BRA?.monthly?.months || {}).map(([k, v]) => [k, v.gas]))) });
        const tw = iso === 'TWN' ? get('northeast_asia_monthly_v1')?.official?.TWN : null;
        for (const [k, kind, on, title] of [['crude', 'oil', wantOil, '원유 자체 생산(정부 통계)'], ['natural_gas', 'gas', wantGas, '천연가스 자체 생산(정부 통계)']]) {
            if (tw && on) push({ key: `tw-${k}`, kind, title, unit: '천 석유환산톤/월', source: '대만 경제부 에너지서 월간 에너지 공급', note: '에너지 환산 단위라 EIA의 배럴 값과 비교하거나 더하지 않습니다.', points: pointsOf(tw.series[k]) });
        }
        const extra = [];
        for (const s of domesticSeries(iso, commodity)) if (s.frequency === 'M') (DOM[s.key]?.part ? extra : out).push(domesticCard(iso, s));
        const seen = new Set();
        const addX = (title, node, note) => {
            const pts = pointsOf(node?.countries?.[iso]);
            if (!pts.length || seen.has(title)) return;
            seen.add(title);
            extra.push({ key: `x-${title}`, kind: 'oil', title, unit: '천 배럴/일', source: `${EIA} 국제 석유 월간`, note, points: pts });
        };
        for (const n of [get('mena_sea_monthly_v1'), get('africa_monthly_v1')?.ngpl, get('latin_monthly_v1'), get('oceania_monthly_v1'), get('russia_monthly_v1')?.ngpl, get('cis_monthly_v1')?.ngpl, get('ukr_mng_monthly_v1')?.ngpl, get('north_america_monthly_v1')?.ngpl, get('northeast_asia_monthly_v1')?.ngpl, get('south_asia_monthly_v1')?.ngpl, get('europe_monthly_v1')?.ngpl]) {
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
        if (iso === 'USA') return 'United States of America'; // rig_count_v1.json key
        if (iso === 'CAN') return 'Canada';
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
    // records: the CSV record numbers (last column) reviewed as this one field;
    // the same group name also holds rows of other blocks.
    const thaiGroupSeries = (product, name, records) => {
        const d = peek(`energy_production/${TH[product]}.json`);
        const only = records && new Set(records);
        const rows = d?.groups?.[name]?.filter((r) => !only || only.has(r[5]));
        if (!rows) return [];
        const by = new Map();
        for (const r of rows) {
            const k = r[2] || '';
            if (!by.has(k)) by.set(k, []);
            const v = r[1] == null || r[1] === '' ? NaN : Number(String(r[1]).replace(/,/g, ''));
            if (Number.isFinite(v)) by.get(k).push([r[0], v]);
        }
        const out = [];
        for (const [block, all] of by) {
            // Two rows for one month in one block (e.g. 23 days and 7 days): the
            // source gives no monthly figure, so that month stays empty.
            const seen = new Map();
            for (const [m] of all) seen.set(m, (seen.get(m) || 0) + 1);
            const split = [...seen].filter(([, n]) => n > 1).map(([m]) => m).sort();
            const pts = all.filter(([m]) => seen.get(m) === 1).sort((a, b) => (a[0] < b[0] ? -1 : 1));
            if (!pts.length) continue;
            const note = [d.rate_basis ? '' : '일 단위인지 월 단위인지 출처에 적혀 있지 않습니다.', split.length ? `${split.join(', ')}은 출처에 값이 두 개라 비웠습니다.` : ''].filter(Boolean).join(' ');
            const ko = { oil: '원유', gas: '천연가스', cond: '콘덴세이트' }[product];
            out.push({ key: `th-${product}-${name}-${block}`, kind: product === 'gas' ? 'gas' : 'oil', title: `${ko} · ${name.trim()}${block ? ` (${block})` : ''}`, unit: d.unit === 'barrels' ? '배럴(출처 표기)' : d.unit, source: '태국 광물연료국(DMF)', note: note || null, points: pts });
        }
        return out;
    };

    const RANGES = [[36, '3년'], [120, '10년'], [0, '전체']];
    const rangeHtml = (months) => `<div class="rm-ranges" role="group" aria-label="기간">${RANGES.map(([n, l]) => `<button type="button" class="rm-range${months === n ? ' is-on' : ''}" data-rm-range="${n}" aria-pressed="${months === n}">${l}</button>`).join('')}</div>`;

    const nationalMonthlyHtml = (manifest, iso, commodity, months) => {
        if (!isEnergy(commodity)) return domesticOnlyHtml(iso, commodity, months);
        const paths = pathsFor(manifest, iso, commodity);
        if (paths.some((p) => peek(p) === undefined)) return '<section class="rm-sec"><h4>월간 생산량</h4><p class="rm-small rm-dim">월간 자료를 불러오는 중…</p></section>';
        const { main, extra } = monthlySeries(manifest, iso, commodity);
        const failed = peek('energy_production/monthly_v1.json') === null;
        const missing = [];
        if (commodity !== 'gas' && !main.some((s) => s.kind === 'oil')) missing.push('원유');
        if (commodity !== 'oil' && !main.some((s) => s.kind === 'gas')) missing.push('천연가스');
        return `<section class="rm-sec"><h4>월간 생산량 <span class="rm-tag">국가 합계 · 실적</span></h4>
            ${main.length || extra.length ? rangeHtml(months) : ''}
            ${main.map((s) => seriesCard(s, months)).join('')}
            ${failed ? '<p class="rm-small rm-warn">월간 자료 파일을 불러오지 못했습니다.</p>' : missing.length ? `<p class="rm-small rm-dim">월간 ${missing.join('·')} 생산량은 확보하지 못했습니다(미확보 · 0이 아님).</p>` : ''}
            ${extra.length ? `<details class="rm-refs"><summary>${iso === 'CAN' ? '세부 유종·관련 액체' : '관련 액체 생산량'} ${extra.length}종</summary>${extra.map((s) => seriesCard(s, months)).join('')}</details>` : ''}
            ${statesHtml(iso, commodity)}${domesticTables(iso, commodity)}</section>`;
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
                const sum = peek(`wells/${dir}/index.json`)?.summaries?.[iso];
                if (sum) out.push({ key: 'summary', label: sum.label_ko, count: sum.count, paths: [], blocked: sum.note_ko });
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
            const g = iso === 'RUS' ? supply(manifest, 'russia_supply')?.rare_earth_geology
                : (supply(manifest, 'latin_america_supply')?.countries?.[iso] || supply(manifest, 'northeast_asia_supply')?.countries?.[iso])?.rare_earth_geology;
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
            if (d.owners_raw) rows.push([y, '지분', [].concat(d.owners_raw).map((x) => esc(String(x).replace(/<null>/g, ''))).join('<br>'), srcName(manifest, 'africa_gis')]);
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
        const e = f.detail?.eia_refinery;
        if (e) {
            const kv = (k, v) => `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>`;
            const cap = (v) => (v == null ? '출처에 없음' : `${fmt(v)} <em>배럴/일</em>`);
            return `<h4>미국 정유소 조사 <span class="rm-tag">${esc(e.as_of)} 기준</span></h4>${e.listed ? `
                ${kv('운영 회사', esc(e.company))}${kv('모기업', esc(e.corporation))}${kv('소재지', `${esc(e.site)}, ${esc(e.state)}`)}
                ${kv('가동 가능 용량', cap(e.capacity.operable))}${kv('가동 중 용량', cap(e.capacity.operating))}${e.capacity.idle != null ? kv('쉬는 용량', cap(e.capacity.idle)) : ''}
                <p class="rm-small rm-dim">원유 상압증류 설비 용량이며 처리량이나 생산량이 아닙니다. 위 처리용량과는 조사 시점이 다를 수 있습니다.` : '<p class="rm-small">이 시점의 가동 가능 정유소 목록에 없습니다. 폐쇄·전환 여부와 시점은 출처에 적혀 있지 않습니다.'} 출처 ${esc(srcName(manifest, e.source_key))}</p>`;
        }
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
                const links = [...Object.entries(d?.field_refs || {}).filter(([, id]) => id === f.id).map(([n]) => [n]),
                    ...Object.entries(d?.block_refs || {}).filter(([, r]) => r.id === f.id).map(([n, r]) => [n, r.csv_records])];
                for (const [n, records] of links) for (const s of thaiGroupSeries(p, n, records)) out.push(seriesCard(s, months));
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

    // ---- export: ports and sea lanes ------------------------------------
    // Three separate things, kept apart on screen:
    //  - ports: IMF PortWatch yearly tonnes by ship type (whole port, all goods);
    //  - destinations: UN Comtrade annual tonnes per country pair;
    //  - lanes: searoute paths between representative ports (a model).
    // No source here says which port a given mine or field uses, so a facility
    // only gets straight-line distances.
    const PORTS = 'country_ports_v1.json';
    const MIX = 'bulk_trade_mix_v1.json';
    const LANES = 'bulk_lanes_v1.json';
    const BILATERAL = 'commodity_trade_bilateral_v1/';
    const SHIP_KO = { dry_bulk: '벌크선', tanker: '탱커', container: '컨테이너선' };
    const shipKinds = (c) => (isEnergy(c) ? ['tanker'] : ['coal', 'iron_ore', 'bauxite', 'manganese', 'chromium'].includes(c) ? ['dry_bulk'] : ['dry_bulk', 'container']);
    const SEGMENTS = { oil_gas: ['crude', 'products', 'lng', 'lpg'], oil: ['crude', 'products'], gas: ['lng', 'lpg'], coal: ['coal'], iron_ore: ['iron_ore'], bauxite: ['bauxite'] };
    const SEG_KO = { crude: '원유', products: '석유제품', lng: 'LNG', lpg: 'LPG', coal: '석탄', iron_ore: '철광석', bauxite: '보크사이트' };
    const LANE_KO = { ...SEG_KO, wheat: '밀', corn: '옥수수', soybean: '대두' };
    const HS = { copper: [['2603', '구리 광석·정광'], ['7403', '정련 구리']], nickel: [['7502', '니켈 괴']], cobalt: [['8105', '코발트 제품']], aluminum: [['7601', '알루미늄 괴']], manganese: [['2602', '망간 광석']], graphite: [['2504', '천연 흑연']] };
    const tons = (t) => {
        if (t == null) return '—';
        if (t >= 1e8) return `${(t / 1e8).toLocaleString('ko-KR', { maximumFractionDigits: 2 })}억 톤`;
        if (t >= 1e4) return `${(t / 1e4).toLocaleString('ko-KR', { maximumFractionDigits: t >= 1e6 ? 0 : 1 })}만 톤`;
        return `${Math.round(t).toLocaleString('ko-KR')}톤`;
    };

    // Weather targets a specific dry bulk terminal, even on a grouped route marker.
    const WX = 'port_weather_v1.json';
    const SCORE = 'port_score_v1.json';
    const WX_LEVELS = ['영향 낮음', '주의', '어려움', '중단 위험'];
    const WX_COLORS = [[45, 212, 191], [250, 204, 21], [251, 146, 60], [251, 85, 100]];
    const WX_FACTORS = { high_wind: '최근 상위 5% 풍속', high_wave: '최근 상위 5% 파고', swell:'너울 한도 초과', wind: '강풍', gust: '돌풍', fog: '시정 저하', wave: '높은 파도', period: '긴 파주기',
        berth_wind: '접안 풍속 기준 초과', berth_visibility: '접안 시정 기준 미달', load_wind: '하역 풍속 기준 초과' };
    const wxEnabled = (seg) => seg === 'weather' || seg === 'coal' || seg === 'iron_ore';
    const wxTime = (t) => new Date((t + 32400) * 1000).toISOString().slice(5, 13).replace('-', '/').replace('T', ' ') + '시';
    const wxLevel = (n) => (Number.isInteger(n) && WX_LEVELS[n]) || '판단 보류';
    const wxBadge = (n) => `<b class="rm-wx-grade" data-level="${WX_LEVELS[n] ? n : 'na'}">${wxLevel(n)}</b>`;
    // Hours are for now and the next 24. A coming day is one calendar day in KST, shown as
    // its worst level. A gap can hide a bad hour, so a day with gaps is never called calm;
    // a bad hour that is there counts.
    const wxDay = (rows, t, day, k = 5) => {
        const first = 24 - new Date((t + 32400) * 1000).getUTCHours() + (day - 1) * 24;
        const part = rows.slice(first, first + 24);
        const seen = part.map((r) => r?.[k]).filter(Number.isInteger);
        const level = seen.length ? Math.max(...seen) : null;
        if (level === null || (level < 2 && seen.length < 24)) return { level: null };
        return { level, most: seen.filter((v) => v >= 2).length >= 12, row: part.find((r) => r?.[k] === level) };
    };
    const wxDate = (t, day) => wxTime(t + day * 86400).slice(0, 5);
    const wxDayBadge = (d) => d.level >= 2
        ? `<b class="rm-wx-grade" data-level="${d.level}">${wxLevel(d.level)}<small>${d.most ? '하루 대부분' : '일부 시간'}</small></b>` : wxBadge(d.level);
    const wxColor = (n) => WX_COLORS[n] ? [...WX_COLORS[n], 245] : [100, 116, 139, 220];
    const wxLegend = () => WX_LEVELS.map((v, i) => wxBadge(i)).join('') + wxBadge(null);
    const wxHour = () => Math.floor(Date.now() / 3600000);
    const reloadWeather = async () => {
        const old = peek(WX);
        done.delete(WX);
        if (!await load(WX) && old) done.set(WX, old); // the age guard still applies
        const score = peek(SCORE);
        done.delete(SCORE);
        if (!await load(SCORE) && score) done.set(SCORE, score);
        const cargo = peek(CARGO_WX);
        done.delete(CARGO_WX);
        if (!await load(CARGO_WX) && cargo) done.set(CARGO_WX, cargo);
    };
    const weather = (p, seg) => {
        if (!wxEnabled(seg)) return null;
        const file = peek(WX);
        if (file?.schema !== 'port_weather_v1' || !file.ports) return null;
        const site = p.rep ? Object.values(file.ports).find((s) => s?.lane === p.portid) : file.ports[p.portid];
        return site ? siteWeather(site) : null;
    };
    const siteWeather = (site) => {
        const index = wxHour() - site.start / 3600;
        const valid = Number.isInteger(index) && index >= 0 && index < 30 && Array.isArray(site.hours);
        const rows = valid ? site.hours.slice(index) : [];
        return { site, rows, now: rows[0], t: wxHour() * 3600 };
    };
    const portAge = (stamp, hours) => {
        const age = Date.now() - Date.parse(stamp);
        return age >= 0 && age < hours * 3600000;
    };
    const dayRecent = (d, days) => portAge(d + 'T00:00:00Z', days * 24);
    const portSignals = (s) => {
        const report = s.report;
        const recent = report && dayRecent(report.day, 4);
        const increase = !!(recent && !report.comparison && report.stats?.label === '정박 증가');
        const visit = (Date.now()<Date.parse('2026-12-31T22:00:00Z') || s.portnet?.version===2) && portAge(s.portnet?.at, 30) && portAge(s.portnet?.issued, 36) ? s.portnet : null;
        const conflict = visit?.overlaps?.find(x => Date.parse(x.eta) > Date.now() && Date.parse(x.etd) > Date.parse(x.eta));
        const activity = s.activity;
        const current = dayRecent(activity?.end, 15);
        const slow = !!(current && activity?.benchmark && activity.label === '동반 둔화');
        return { report, recent, increase, visit, conflict, activity, current, slow };
    };
    const shortDate = (d) => esc(d?.slice(5, 10).replace('-', '/'));
    const currentNotices = s => {
        const now = Date.now();
        const valid = (x) => !x.end || Date.parse(x.end) > now;
        const events = portAge(s.winter?.at, 30) ? s.winter.events.filter(x => valid(x) ||
            (x.kind === 'closed' && portAge(x.end,30))) : [];
        const active = events.filter(x => valid(x) && Date.parse(x.start) <= now);
        const storms = portAge(s.cyclone?.at, 30) ? s.cyclone.events.filter(x => valid(x) && portAge(x.at,30)) : [];
        const title = active.some(x => x.kind === 'closed') ? '동절기 공지 · 항만 폐쇄' :
            active.some(x => x.kind === 'suspension') ? '동절기 지원 중단 공지' :
            storms.length ? '주변 열대저기압 확인' : active.length ? '쇄빙 지원 조건 적용' : events.some(e => e.kind==='closed' && !valid(e)) ? '폐쇄 공지 종료 · 재개 미확인' : '';
        return {title, events, storms};
    };
    const operations = (s) => {
        const {title,events,storms} = currentNotices(s);
        const info = [];
        const terminal = s.terminal;
        if (terminal) {
            const links = Object.entries(terminal.sources).filter(([,url]) => url.startsWith('https://'))
                .map(([label,url]) => '<a target="_blank" rel="noopener" href="'+esc(url)+'">'+esc(label)+'</a>');
            info.push(esc(terminal.scope) + (terminal.berths ? ' · 선석 ' + terminal.berths + '개' : '') +
                '<br>' + esc(terminal.detail) + ' ' + links.join(' · '));
        }
        if (s.lane === 'lane:AUS_NEW') info.push('<a href="https://www.portauthoritynsw.com.au/media/sl5lmg5s/vessel-arrival-system-rules.pdf#page=6" target="_blank" rel="noopener">뉴캐슬 입항 순번제</a>는 항해 중인 선박도 포함할 수 있습니다. 실제 순번과 <a href="https://pwcs.com.au/case-studies/hunter-valley-coal-chain" target="_blank" rel="noopener">철도 반입</a>은 미확인입니다.');
        if (s.lane === 'lane:AUS_PHE' && s.limits?.url) info.push('<a target="_blank" rel="noopener" href="' + esc(s.limits.url.split('#')[0]) + '#page=5">출항 B16 기준</a> · 실측과 선박별 출항 가능 시각은 미확인입니다.');
        if (s.winter) {
            const labels = {ice:'쇄빙 지원 조건',suspension:'동절기 지원 중단',closed:'항만 폐쇄'};
            info.push('<a href="https://meri.digitraffic.fi/api/winter-navigation/v2/locations" target="_blank" rel="noopener">Fintraffic 동절기 공지</a> ' +
                esc(s.winter.code) + ' · ' + sourceTime(s.winter.at) + ' · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>');
            if (!events.length) info.push(portAge(s.winter.at,30) ? '조회된 적용·예정 조건 없음 · 개항 여부 별도 확인' : '공지 조회 기한 만료');
            for (const e of events) info.push((Date.parse(e.start)>Date.now()?'예정 · ':'') + labels[e.kind] + ' ' + esc(e.detail) + '<br>' +
                sourceTime(e.start) + '부터 ' + (e.end ? sourceTime(e.end) + '까지' : '종료 시각 미정'));
        }
        if (s.cyclone) {
            info.push('<a href="https://www.gdacs.org/xml/rss.xml" target="_blank" rel="noopener">GDACS 열대저기압</a> · ' + sourceTime(s.cyclone.at) +
                (portAge(s.cyclone.at,30) ? ' · 반경 500km 내 유효한 발표 지점 ' + storms.length + '건 · 항만 통제 여부 별도 확인' : ' · 자료 만료'));
            for (const e of storms) info.push('<a target="_blank" rel="noopener" href="https://www.gdacs.org/report.aspx?eventtype=TC&amp;eventid=' +
                esc(e.id) + '">' + esc(e.name) + '</a> · ' + esc(e.km) + 'km · ' + sourceTime(e.at));
        }
        if (!info.length) return '';
        return '<details class="rm-port-observation"' + (title ? ' open' : '') + '><summary>' + (title || '선석·운영 참고자료') +
            '</summary><p>' + info.join('</p><p>') + '</p></details>';
    };
    const forecastChecks = r => {
        const replay = r.replay || [];
        const confirmed = r.verification?.metrics || [];
        if (!replay.length && !confirmed.length) return '';
        const scores = (series, historical) => series.map(x => '<p>' + esc(x.day) + '일 후 · ' + esc(x.through) +
            '까지 ' + esc(x.n) + '건' + (x.n < 12 ? ' · 표본 축적 중' :
                '<br>평균 절대오차 ' + esc(x.mae) + '척 · 최근 척수 유지 시 ' + esc(x.baseline) + '척' +
                (historical ? '<br>예상 범위 안에 든 관측 ' + esc(x.hits) + '건' : '')) + '</p>').join('');
        return '<details><summary>예측 오차 확인</summary>' +
            (replay.length ? '<p>과거 일보 검증 · 예측일 전날까지의 자료로 다시 계산했습니다. 목표일 일보가 있는 전망만 대조했습니다.</p>' + scores(replay,true) : '') +
            '<p>발표 후 대조' + (confirmed.length ? '</p>' + scores(confirmed,false) : ' · 아직 일치하는 목표일 일보가 없습니다.</p>') + '</details>';
    };
    const coalOutlook = r => {
        if (!r || r.comparison) return '';
        if (!dayRecent(r.day,4)) return forecastChecks(r);
        const today = new Date(Date.now()+32400000).toISOString().slice(0,10);
        const rows = (r.forecast || []).filter(x => x.as_of === today && x.observed === r.day && x.n >= 12 && x.mae < x.baseline);
        if (!rows.length) return forecastChecks(r);
        const trend = rows.every(x=>x.trend===rows[0].trend) ? rows[0].trend : '기간별 차이';
        return '<details class="rm-port-observation"><summary>정박선 전망 · ' + esc(trend) + '<br>' +
            rows.map(x => esc(x.day)+'일 후 '+esc(x.estimate)+'척').join(' / ') +
            '</summary><p>관측 ' + esc(r.day) + ' · ' + esc(r.scope) + ' · 실제 대기선 수와 다릅니다.</p>' +
            rows.map(x => '<p>' + esc(x.target) + ' · ' + esc(x.trend) + ' · ' + esc(x.low) + '~' + esc(x.high) + '척' +
                (x.comparison?.used ? ' · 물량 보정 적용' : '') + '</p>').join('') +
            '<p>최근 10회 중앙값과 마지막 관측치를 결합했습니다. 범위는 과거 절대오차의 80백분위로 계산합니다.</p>' + forecastChecks(r) + '</details>';
    };
    const wxContext = (s,t) => {
        const lines = [];
        const n = s.norm;
        if (n && (n.wind != null || n.wave != null)) lines.push('직전 28일 상위 5% 경계 · ' + esc(n.end) + ' UTC 종료<br>풍속 ' +
            wxValue(n.wind,'m/s') + ' · 파고 ' + wxValue(n.wave,'m') + '<br>풍속 6 m/s 또는 파고 1 m부터 해당 경계를 넘으면 최소 주의로 표시합니다.');
        const x = s.extra;
        if (x) {
            const i = (t-s.start)/3600;
            const a = x.values.slice(i,i+24);
            const full = a.length===24 && a.every(Number.isFinite);
            if (x.field==='swell_wave_height') lines.unshift('주 너울 ' + wxValue(a[0],'m') + ' · 24시간 최대 ' + wxValue(full ? Math.max(...a) : null,'m'));
            if (x.field==='sea_level_height_msl') lines.unshift('평균해수면 대비 ' + wxValue(a[0],'m') +
                (full ? ' · 24시간 범위 ' + Math.min(...a) + '~' + Math.max(...a) + ' m' : '') + ' · 항해용 조위표와 다릅니다.');
            if (x.field==='temperature_2m') lines.unshift('기온 ' + wxValue(a[0],'°C') + (full ? ' · 24시간 중 영하 '+a.filter(v=>v<0).length+'시간' : '') + ' · 해빙·결빙 여부 미확인');
            if (x.field==='precipitation') {
                const next = x.values.slice(i+1,i+25);
                lines.unshift('향후 24시간 누적 강수 ' + wxValue(next.length===24 && next.every(Number.isFinite) ? Math.round(next.reduce((a,b)=>a+b,0)*10)/10 : null,'mm') + ' · 작업 제한 여부 별도 확인');
            }
            lines.push('Open-Meteo ' + (['swell_wave_height','sea_level_height_msl'].includes(x.field) ? '자동 선택 해양 모델' : 'GFS') +
                ' · 항만에서 ' + wxValue(x.grid[2],'km') + ' 떨어진 격자');
        }
        return lines.length ? '<details><summary>'+(x ? lines[0].split(' · ')[0] : '최근 28일과 비교')+'</summary><p>'+lines.join('</p><p>')+'</p></details>' : '';
    };
    const futureMoves = m => m?.events && portAge(m.at,30) ?
        m.events.filter(([t]) => t*1000 >= Date.now()) : [];
    const lineupLive = r => r && !r.fallback && portAge(r.at,30) &&
        (r.kind==='appa' ? portAge(r.observed,30) : r.kind==='santos' && portAge(r.latest,48));
    const lineupNote = r => '건화물 외항 '+esc(r.anchor)+'척'+(r.stats?' · '+esc(r.stats.label):'');
    const lineupDetail = r => {
        if (!r) return '';
        const appa=r.kind==='appa', live=lineupLive(r);
        const link=/^https:\/\/(www\.appaweb\.appa\.pr\.gov\.br|www\.portodesantos\.com\.br)\//.test(r.url)
            ? ' · <a target="_blank" rel="noopener" href="'+esc(r.url)+'">원문</a>' : '';
        const title=live ? lineupNote(r) : '외항 명단 · 과거 기록';
        const source=appa ? '파라나과 항만청 · 기준 '+sourceTime(r.observed)
            : '산투스 항만청 · 명단 내 최근 건화물 도착 '+sourceTime(r.latest);
        const sizes=Object.entries(r.sizes).map(([k,n])=>esc(k)+' '+esc(n)+'척');
        const stats=r.stats ? '비슷한 시각 '+esc(r.stats.n)+'일 중앙값 '+esc(r.stats.base)+'척'
            : '평소와 비교할 표본 수집 중 · 이전 '+esc(r.days)+'일';
        const elapsed=r.daysOffshore!=null ? '도착 후 경과 중앙값 '+esc(r.daysOffshore)+'일'
            : '도착 시각 표본 부족';
        return '<details class="rm-port-observation"><summary>'+title+'</summary><p>'+source+
            '<br>'+(r.fallback?'갱신 실패 · 이전 수집 ':'수집 ')+sourceTime(r.at)+link+'</p><p>'+
            (appa?'전 선종 접안 '+esc(r.inside)+'척 · 외항 '+esc(r.offshore)+'척<br>곡물·비료 등 ':'품목이 명시된 ')+
            '건화물 외항 '+esc(r.anchor)+'척'+(sizes.length?'<br>DWT 기준 · '+sizes.join(' / '):'')+
            '<br>'+stats+'</p><p>'+elapsed+'<br>시각 확인 '+esc(r.timed)+'척 중 7일 이상 '+esc(r.over7)+'척</p>'+
            (appa ? '<p>해당 건화물 작업 선석 '+esc(r.used)+'곳'+(r.arrivalToBerth!=null ?
                '<br>접안 중인 '+esc(r.pairs)+'척의 도착~접안 중앙값 '+esc(r.arrivalToBerth)+'일':'')+'</p>' : '')+
            '<p>도착 이후 경과시간에는 운항·작업 준비도 포함될 수 있습니다. 앞으로 기다릴 시간은 알 수 없습니다.</p></details>';
    };
    const pressureNames = ['판단 보류','원활','정상','주의','혼잡','심각'];
    const queueObserved = s => {
        const q=s.queue;
        if (!q?.live || !Number.isInteger(q.count) || q.count<0 || !portAge(peek(WX)?.checked_at,30)) return false;
        if (s.report) return !s.report.comparison && s.report.day===q.day && dayRecent(q.day,4) ? true : false;
        if (s.bulletin || s.movements?.day || s.regional?.day) return dayRecent(q.day,2) ? true : false;
        if (s.lineup && !lineupLive(s.lineup)) return false;
        if (s.regional && !regionalLive(s.regional)) return false;
        if (s.aisSource && (!portAge(s.radar?.at,30) || !s.radar.bulk || s.radar.unclassifiedAnchor)) return false;
        return true;
    };
    const queueGrade = s => {
        const grade = s.queue?.grade;
        return Number.isInteger(grade) && grade > 0 && pressureNames[grade] && queueObserved(s) ? grade : 0;
    };
    const observationReason = s => {
        const q=s.queue;
        if (s.report?.comparison) return '원문 집계 불일치';
        if (s.aisSource) {
            if (!portAge(s.radar?.at,30)) return s.radar?'AIS 관측 기한 경과':'AIS 정박 표본 대기';
            if (s.radar?.unclassifiedAnchor) return '정박선 선종 확인 필요';
            if (!s.radar?.bulk) return '확인된 벌크선 부족';
        }
        if (!q?.day && (s.movements?.fallback || s.regional?.fallback || s.lineup?.fallback || s.bulletin?.fallback)) return '원천 갱신 실패';
        if (!q?.day && s.regional?.kind==='durban') return '부두 재항 명단만 확보';
        if (!q?.day) return s.activity?.flow?'현재 대기 자료 부족':'정박·대기 관측 필요';
        if (!portAge(peek(WX)?.checked_at,30)) return '전체 수집 기한 경과';
        if (!q.live && q.day && !dayRecent(q.day,4)) return '과거 기록 '+shortDate(q.day);
        if (!q.live) return '최신 관측 필요';
        if (s.report && !dayRecent(q.day,4)) return '일보 유효기간 경과';
        if ((s.bulletin || s.movements?.day || s.regional?.day) && !dayRecent(q.day,2)) return '명단 유효기간 경과';
        if ((s.lineup && !lineupLive(s.lineup)) || (s.regional && !regionalLive(s.regional))) return '집계 시각 확인 필요';
        if (!Number.isInteger(q.count) || q.count<0) return '정박 척수 확인 필요';
        return q.n<30?'비교 표본 '+q.n+'/30일':'표본 변동 부족';
    };
    const evidenceDetail = s => {
        const q=s.queue, g=queueGrade(s), d=s.radar, a=s.activity;
        const reason=q?'자료 확인':'판단 보류 · '+observationReason(s);
        const src = s.report?'석탄 일보':s.bulletin?'항만청 일보':
            s.lineup?'정박 명단':s.movements?.anchor!=null?'항만 정박 명단':
            s.regional?.anchor!=null?'정박 명단':s.regional?.stock!=null?'재항 명단':s.aisSource?'벌크선 AIS 표본':'';
        const rows=[];
        const when=q?.day || s.movements?.day || s.regional?.day || s.bulletin?.day;
        if (s.iso==='RUS' && !s.aisSource && !q && !src) rows.push('이 항만의 대기선 명단과 벌크선 AIS 정박 자료가 필요합니다.');
        if (src) rows.push(esc(src)+(when?' · '+esc(when):'')+
            (queueObserved(s)?' · 기준 '+esc(q.count)+'척':''));
        if (s.aisSource && d && portAge(d.at,30)) {
            rows.push('목적지 일치 화물선 '+esc(d.cargo)+'척 중 벌크선 '+esc(d.bulk)+'척<br>벌크 정박 '+esc(d.anchor)+'척 · 선종 미분류 정박 '+esc(d.unclassifiedAnchor)+'척');
        }
        if (q?.day) {
            rows.push('직전 90일 비교 표본 '+esc(q.n)+'일'+(q.n<30?' · 최소 '+(30-q.n)+'일 더 필요':'')+
                (q.cuts?' · 혼잡 '+esc(q.cuts[2])+'척부터':''));
        }
        if (s.portnet && portSignals(s).visit) rows.push('기항 일정과 출항 신고 · '+sourceTime(s.portnet.issued));
        if (s.movements?.events || s.regional?.windows) rows.push('선박 일정은 예정 시각 기준입니다.');
        const daily=a?.dailyBulk;
        if (daily && daily.previous?.length===8) {
            const sorted=daily.previous.slice().sort((a,b)=>a-b);
            const mid=(sorted[3]+sorted[4])/2;
            rows.push('IMF PortWatch · '+esc(a.end)+' 종료 7일간 건화물 기항 '+esc(daily.week)+'회'+
                (s.activityCheck==='failed'?' · 이전 수집':'')+
                '<br>직전 8주 주간 중앙값 '+mid+'회 · 28일 중 기항한 날 '+daily.days+'일'+
                '<br>마지막 기항 기록 '+(daily.last?esc(daily.last):'63일 내 기록 없음')+
                '<br>기항 감소만으로 정박 사유나 대기시간을 판단할 수 없습니다.');
        }
        if (!rows.length && !q) return '';
        return '<details class="rm-port-observation"><summary>혼잡도 근거 · '+(g?'등급 산정 가능':esc(reason))+'</summary>'+
            rows.map(x=>'<p>'+x+'</p>').join('')+
            (q?'<p>같은 범위에서 30일 이상 척수를 관측하고 값이 세 종류 이상일 때 등급을 계산합니다.</p>':'')+'</details>';
    };
    const localReports = s => {
        const orders=s.iceNotices, group=s.saWeekly;
        let html='';
        if (orders?.items?.length) {
            const labels={introduce:'빙해 운항 제한 도입',end:'빙해 운항 제한 종료 관련',review:'빙해 운항 기준 변경'};
            const rows=orders.items.filter(x=>/^https:\/\/ampvanino\.ru\/wp-content\/uploads\/20\d\d\/\d\d\/[\w-]+\.pdf$/.test(x.url));
            if (rows.length) html+='<details class="rm-port-observation"><summary>바니노 항만장 공지 · '+esc(rows.map(x=>x.day).sort().pop())+(orders.fallback?' · 갱신 보류':'')+'</summary>'+
                rows.map(x=>'<p>'+esc(x.day)+' · '+esc(x.zone)+'구역 · '+esc(labels[x.action]||'원문 확인')+' · <a href="'+esc(x.url)+'" target="_blank" rel="noopener">제'+esc(x.number)+'호</a></p>').join('')+
                '<p>공고 제목 기준입니다. 선박별 적용일과 쇄빙선 동행 조건은 공문에서 확인하세요. <a href="https://ampvanino.ru/vanino/rasporyazheniya-kapitana-porta/" target="_blank" rel="noopener">항만청 목록</a> · 확인 '+sourceTime(orders.at)+'</p></details>';
        }
        const archive=(group?.rows||[]).filter(x=>/^https:\/\/ewc\.org\.za\/wp-content\/uploads\/20\d\d\/\d\d\/BUSA-Cargo-Movement-Update-20\d\d-\d\d-\d\d\.pdf$/i.test(x.url));
        if (!archive.length) return html;
        const terminal=archive[archive.length-1].terminal, coal=terminal==='RBCT';
        const heading={RBCT:'리처즈베이 석탄터미널',MPT:'더반 다목적 터미널',PECT:'포트엘리자베스 컨테이너 터미널'}[terminal];
        if (!heading) return html;
        const unique=Array.from(new Map(archive.map(x=>[x.day,x])).values()).sort((a,b)=>b.day.localeCompare(a.day));
        const latest=unique[0];
        const value=x=>coal?'석탄 약 '+(x.coal/10000).toLocaleString('ko-KR')+'만 톤/일':'정박 '+esc(x.anchorage)+'일 · 접안 '+esc(x.berth)+'일';
        const current=!group.fallback && dayRecent(latest.day,10) && portAge(group.at,30);
        html+='<details class="rm-port-observation"><summary>'+esc(heading)+' · '+esc(latest.day)+(current?'':' · 과거 기록')+'</summary>'+
            '<p>'+(coal?'주간 일평균 석탄 처리량':'터미널별 평균 정박·접안 기간 · SAAFF의 AIS 집계')+'</p>'+
            unique.map(x=>'<p><a href="'+esc(x.url)+'" target="_blank" rel="noopener">'+esc(x.day)+'</a> · '+value(x)+'</p>').join('')+
            '<p>이 터미널의 과거 실적입니다. 현재 벌크선 혼잡 등급에서는 제외합니다.<br>SAAFF / BUSA · EWC · '+(group.fallback?'이전 수집 ':'확인 ')+sourceTime(group.at)+'</p></details>';
        return html;
    };
    const queueTag = s => {
        const g=queueGrade(s);
        return g ? '<span class="rm-queue-grade" data-pressure="'+g+'">혼잡도 '+pressureNames[g]+(s.queue.jump?' · 급증':'')+' · '+shortDate(s.queue.day)+'</span>' :
            (s.iso==='RUS' || s.iso==='ZAF' ? '<small class="rm-small rm-dim">혼잡 보류 · '+esc(observationReason(s))+'</small>' : '');
    };
    const bulletinDetail = b => {
        if (!b) return '';
        const fresh=!b.fallback && dayRecent(b.day,2) && portAge(b.at,30);
        const source={paradip:'파라디프 항만청',bahia:'바이아블랑카 항만권',sept:'셉틸 항만청'}[b.kind];
        const link=/^https:\/\/(paradipport\.gov\.in|puertobahiablanca\.com|www\.portsi\.com)\//.test(b.url) ?
            ' · <a target="_blank" rel="noopener" href="'+esc(b.url)+'">원문 PDF</a>':'';
        const svc=b.kind==='paradip'?b.service:null;
        const actual=svc?'<br>전일 접안 '+(svc.total??'미확인')+' · 출항 '+(svc.departures??'미확인')+' (전 선종, 척)'+
            (svc.status==='matched'?'<br>MV 접안 '+svc.mv+'척 · 복수 선석 '+svc.ambiguous+'척'+
                '<details><summary>선석별 접안 기록</summary>'+Object.entries(svc.codes).map(([code,n])=>'<p>'+esc(code)+' · '+esc(n)+'척</p>').join('')+
                '<p>복수 선석은 MV 총계에 한 번만 포함합니다. 항만 일보 기준 06시 집계입니다.</p></details>':
                '<br>선석별 실적 보류 · '+({missing:'접안 총계 미확인',mismatch:'접안 총계 불일치'}[svc.status]||'표 판독 미완료')):'';
        const body=b.kind==='paradip'?'대기 명단 중 화물량이 있는 MV '+esc(b.anchor)+'척 · 석탄 '+esc(b.coal)+'척<br>작업 준비 완료 '+esc(b.ready)+'척 · 미완료 '+esc(b.anchor-b.ready)+'척'+
                (Number.isInteger(b.expected3)?'<br>기준일 포함 3일간 입항 예정 MV '+b.expected3+'척 · 대기선 집계와 별도':''):
            b.kind==='bahia'?'정박 명단 '+esc(b.anchor)+'건 · 곡물 '+esc(b.grain)+'건<br>로살레스 포함 항만권 집계입니다.':
            '표 기준일부터 7일간 철광석 선적 일정 '+esc(b.ore)+'건 · 실제 접안 여부는 미확인입니다.';
        return '<details class="rm-port-observation"><summary>'+source+' · '+esc(b.day)+(fresh?'':' · 과거 기록')+
            '</summary><p>'+body+'</p>'+ (actual?'<div>'+actual+'</div>':'')+'<p>'+(b.fallback?'갱신 실패 · 이전 수집 ':'수집 ')+sourceTime(b.at)+link+'</p></details>';
    };
    const durbanAis = d => {
        if (!d || !Number.isInteger(d.ageMinutes) || d.ageMinutes<0) return '';
        const age=d.ageMinutes>=1440?Math.floor(d.ageMinutes/1440)+'일':d.ageMinutes>=60?Math.floor(d.ageMinutes/60)+'시간':d.ageMinutes+'분';
        const show=!d.fallback && d.ageMinutes<60 && portAge(d.at,1) &&
            [d.anchored,d.quay,d.moving].every(n=>Number.isInteger(n) && n>=0);
        return '<details class="rm-port-observation"><summary>더반 보조 AIS · '+(show?'수집 당시 정박 '+d.anchored+'척':'최신 집계 보류')+
            '</summary><p>'+ (d.fallback?'갱신 실패 · 이전 확인 ':'확인 ')+sourceTime(d.at)+' · 당시 전체 자료의 마지막 수신 약 '+age+' 전'+
            (show?'<br>접안 '+d.quay+'척 · 이동 '+d.moving+'척':'')+
            '<br>여러 선종을 포함해 벌크 혼잡도 산정에서 제외합니다. <a href="https://dues.co.za/vessel-finder" target="_blank" rel="noopener">Dues</a></p></details>';
    };
    const serviceReview = q => {
        const names={scheduled:'입항 일정',combined:'입항 일정과 접안 실적',counts:'대기 척수',keep:'직전 값 유지',silent:'경보 없음'};
        return (q.verification||[]).map(m=>{
            const t=m.service;
            const report=t?.scores ? Object.entries(t.scores).map(([key,row])=>
                '<p><b>'+esc(names[key])+'</b> · 적중 '+row.confirmed+'건 · 오경보 '+row.false+'건 · 놓침 '+row.missed+'건 (심각 '+row.severeMissed+'건) · 벌점 '+row.cost+'점'+
                '<br>혼잡 진입일과 겹친 경보 '+row.entered.hits+'/'+row.entered.cases+'건 · 급증일과 겹친 경보 '+row.jumped.hits+'/'+row.jumped.cases+'건</p>').join(''):'';
            return '<details><summary>'+m.h+'일 후 관측 · 혼잡 진입 '+m.entered.cases+'/'+m.entered.n+'건 · 급증 '+m.jumped.cases+'/'+m.jumped.n+'건</summary>'+
                '<p>진입은 예측 당시 혼잡 기준을 전날 밑돌다가 목표일에 넘거나 도달한 경우입니다. 급증은 목표일의 일일 증가 기준으로 확인합니다.</p>'+
                (t?'<p>접안 실적 결합 시험 · 발행 '+t.issued+'건 중 같은 표본 '+t.paired+'건 비교 · 입력 부족 '+t.unavailable+'건 · 정정 제외 '+t.corrected+'건 · 기한 경과 미수신 '+t.overdue+'건</p>'+report:'')+'</details>';
        }).join('');
    };
    const forecastAudit = q => {
        const reasons={sample:'등급 검증 30건 필요',coverage:'관측 확보율 80% 미만',error:'직전 척수 유지 대비 오차 개선 필요',
            grade:'등급 적중률 50% 미만',events:'실제 혼잡 5건 필요',recall:'혼잡 감지율 50% 미만',
            precision:'경보 적중률 50% 미만',cost:'경보 벌점 개선 필요'};
        return (q.auditWindows||[]).map(x=>{
            const hold=(x.blockers||[]).map(k=>reasons[k]).filter(Boolean);
            return '<p><b>'+esc(x.h)+'일 후 · 등급 검증 '+esc(x.graded)+'건</b>'+
                (x.nextTarget?'<br>다음 대조일 '+esc(x.nextTarget)+' · 관측 대기 '+esc(x.awaiting)+'건':'')+
                (x.late?'<br>미수신 '+esc(x.late)+'건':'')+(x.excluded?' · 정정 제외 '+esc(x.excluded)+'건':'')+
                '<br>'+(hold.length?'공개 보류 · '+hold.join(' · '):'검증 기준 충족')+'</p>';
        }).join('');
    };
    const queueDetail = (s,evidence) => {
        const q=s.queue, grade=queueGrade(s);
        if (!q) return evidence ? '' : '<p class="rm-small rm-dim">혼잡도 판단 보류 · '+esc(observationReason(s))+'</p>';
        const today=new Date(Date.now()+32400000).toISOString().slice(0,10);
        const pending=q.records.filter(r=>!r.excluded && r.actual==null);
        const excluded=q.records.filter(r=>r.excluded).length;
        const issued=pending.filter(r=>r.target>=today).length;
        const reason=grade?'':' · '+esc(observationReason(s));
        const percent=(hit,n)=>n?Math.round(hit*100/n)+'% ('+hit+'/'+n+')':'표본 없음';
        const adjusted=a=>{
            if (!a?.original) return '';
            const before=a.original;
            const pair=k=>before[k]+' → '+a[k];
            return '<p><b>평소 혼잡 빈도로 보정 · 같은 '+a.n+'건 비교</b>'+
                '<br>오경보 '+pair('false')+'건 · 적중 '+pair('confirmed')+'건'+
                '<br>놓침 '+pair('missed')+'건 · 심각 놓침 '+pair('severeMissed')+'건'+
                '<br>벌점 '+pair('cost')+'점 · 경보 없음 '+a.silent+'점'+
                '<br>직전 90일 혼잡 빈도를 반영한 시험입니다. 실제 알림은 보류합니다.</p>';
        };
        const trials=m=>Object.entries(m.trials||{}).map(([key,t])=>
            '<details><summary>시험 경보 · '+(key==='scheduled'?'입항 일정 포함':'척수만 사용')+' · '+t.n+'건</summary>'+
            '<p>적중 '+t.confirmed+'건 · 오경보 '+t.false+'건 · 놓침 '+t.missed+'건 (심각 '+t.severeMissed+'건)'+
            '<br>같은 표본의 벌점 · 시험 '+t.cost+'점 / 기존 예측 '+t.point+'점 / 직전 값 유지 '+t.persistence+'점 / 경보 없음 '+t.silent+'점</p>'+adjusted(t.adjusted)+'</details>').join('');
        const events=(q.jumps||[]).filter(x=>!x.excluded).slice().reverse();
        const observed=events.filter(x=>Number.isInteger(x.actual));
        const followed=observed.filter(x=>x.actual>=x.busy).length;
        const review=events.length?'<details><summary>급증 다음 날 · '+observed.length+'/'+events.length+'건 확인</summary>'+
            '<p>급증 당시의 혼잡 기준을 그대로 적용합니다. 다음 날 혼잡 이상 '+followed+'건 · 기준 미만 '+(observed.length-followed)+'건</p>'+
            events.slice(0,6).map(x=>'<p>'+esc(x.day)+' · '+x.count+'척 (전일 대비 +'+x.delta+'척)'+
                '<br>'+esc(x.target)+' · '+(Number.isInteger(x.actual)?x.actual+'척 · '+(x.actual>=x.busy?'혼잡 이상':'혼잡 기준 미만'):
                    x.target<today?'관측 미수신':'관측 대기')+' · 혼잡 기준 '+x.busy+'척</p>').join('')+'</details>':'';
        const scores=rows=>rows.map(m=>'<p><b>'+m.h+'일 후 · '+m.n+'건</b> · '+esc(m.through)+'까지'+
            '<br>척수 평균 절대오차 '+m.mae+'척 · 직전 값 유지 '+m.baseline+'척'+
            '<br>등급 일치 '+percent(m.hits,m.graded)+' · 방향 일치 '+percent(m.direction,m.n)+
            '<br>혼잡 이상 경보 '+m.alarms+'건 · 적중 '+m.confirmed+'건 · 오경보 '+(m.alarms-m.confirmed)+'건 · 놓침 '+m.missed+'건'+
            (m.cost!=null?'<br>심각 놓침 '+m.severeMissed+'건 · 벌점 '+m.cost+'점 · 직전 값 유지 '+m.persistence+'점 · 경보 없음 '+m.silent+'점'+
                (m.missing?'<br>기한 경과 후 미수신 '+m.missing+'건':''):'')+'</p>'+trials(m)).join('');
        const checks=q.records.filter(r=>r.actual!=null && !r.excluded).sort((a,b)=>b.target.localeCompare(a.target)).slice(0,6);
        const outlook=(q.outlook||[]).filter(x=>x.issued===today && grade);
        const top=outlook.length?outlook.map(x=>x.h+'일 후 '+pressureNames[x.grade]).join(' · '):'향후 등급은 사후 검증 기준 충족 전까지 보류합니다.';
        const verified=q.metrics.length?scores(q.metrics):'<p>목표일과 일치하는 사후 관측이 아직 없습니다.</p>';
        return '<details class="rm-port-observation"><summary>혼잡도 추정 · '+pressureNames[grade]+reason+(grade && q.jump?' · 전일 대비 '+q.jump.delta+'척 급증':'')+
            '</summary><p>'+esc(q.scope)+(q.count!=null?'<br>'+esc(q.day)+(q.latest?' 등급 산정 고정 표본 ':' 기준 ')+esc(q.count)+'척'+
                (q.latest?(q.fixedAt?' · '+sourceTime(q.fixedAt):' · 최초 시각 미확인')+'<br>최근 관측 '+q.latest.count+'척 · '+sourceTime(q.latest.at):''):'')+
            (q.base!=null?'<br>직전 90일 중 '+esc(q.n)+'일 중앙값 '+esc(q.base)+'척':'')+
            (grade && q.jump?'<br>직전 90일 중 연속 관측 '+q.jump.pairs+'쌍 · 하루 증가폭 상위 10% 기준 '+q.jump.threshold+'척 이상 (최소 2척)':'')+
            (q.cuts?'<br>주의 '+q.cuts[1]+'척 · 혼잡 '+q.cuts[2]+'척 · 심각 '+q.cuts[3]+'척부터':'')+
            '<br>평소 대비 척수로 추정합니다. 실제 지연시간은 별도 확인이 필요합니다.</p><p>'+top+'</p>'+
            review+'<details><summary>예측 사후 검증 · 관측 대기 '+issued+'건</summary>'+
            '<p>최근 90일 목표일 기준 · 기한 경과 후 미수신 '+(pending.length-issued)+'건 · 제외 '+excluded+'건</p>'+forecastAudit(q)+verified+serviceReview(q)+
            checks.map(r=>'<p>'+esc(r.issued)+' 예측 → '+esc(r.target)+'<br>'+r.h+'일 후 예상 '+r.estimate+'척 · 관측 '+r.actual+'척</p>').join('')+
            '<p>같은 항만·같은 집계의 목표일 관측만 대조합니다. 경보는 혼잡·심각 단계입니다.</p>'+
            '<p>시험 벌점은 오경보 1점, 혼잡 놓침 3점, 심각 놓침 5점입니다. 낮을수록 좋습니다. 시험 경보는 실제 알림에 쓰지 않습니다.</p>'+
            '<details><summary>미래 등급 표시 조건</summary><p>기간별 검증 30건 이상, 직전 값 유지보다 낮은 평균 절대오차, 등급 적중률 50% 이상이 필요합니다. 실제 혼잡 이상이 5건 이상이고, 경보 중 맞힌 비율과 실제 혼잡 중 감지한 비율이 모두 50% 이상이어야 합니다. 기한이 지난 예측을 포함해 관측 확인율 80% 이상이고, 직전 값 유지와 경보를 내지 않는 경우보다 벌점이 낮아야 합니다.</p></details></details>'+
            (q.replay?.length?'<details><summary>과거 자료 재검증 · 별도 집계</summary><p>당일 이전 자료로 당시 예측을 재현했습니다. 원문 발표 지연과 사후 수정은 복원하지 못합니다.</p>'+scores(q.replay)+'</details>':'')+'</details>';
    };
    const countryCoverage = data => {
        if (!data.coverage) return '';
        const names={CHN:'중국',AUS:'호주',RUS:'러시아',ZAF:'남아공',BRA:'브라질',IDN:'인도네시아'};
        const rows=Object.entries(names).map(([iso,name])=>{
            const values=data.coverage[iso];
            if (!values) return '';
            const [n,wx,flow,ops,stations,seen]=values;
            const members=Object.values(data.ports||{}).filter(s=>s.iso===iso);
            const eligible=members.filter(queueGrade).length;
            const fresh=members.filter(queueObserved).length;
            return '<p>'+name+' '+n+'곳 · 선박 운영자료 '+ops+'/'+n+'곳 ('+Math.round(100*ops/n)+'%)'+
                (members.length===n?'<br>유효한 대기·정박 관측 '+fresh+'곳 · 혼잡 등급 '+eligible+'곳':'')+'<br>접안 기상 '+wx+' · 기항 통계 '+flow+' · 인근 관측 '+seen+'/'+stations+'</p>';
        });
        return '<details><summary>6개국 항만별 자료 확보율</summary>'+rows.join('')+
            '<p>검사 당시 유효한 자료입니다. 선박 운영자료는 정박 명단·일정·출항 신고·벌크선 AIS 중 하나 이상입니다. 인근 관측은 지정 관측소가 있는 항만만 집계합니다.</p></details>';
    };
    const coverageDetail = s => {
        const h=s.coverage?.history;
        if (!h?.length) return '';
        const row=h[h.length-1], met=s.station;
        const labels=['접안 기상','건화물 기항 통계','선박 운영자료'];
        const ratios=labels.map((label,i)=>label+' '+h.filter(v=>v[i+1]).length+'/'+h.length+'일');
        const at=met && portAge(met.at,2);
        const air=met ? '<p><a href="https://aviationweather.gov/data/metar/?ids='+esc(met.code)+'" target="_blank" rel="noopener">NOAA METAR '+esc(met.code)+'</a> · 항만에서 '+esc(met.km)+' km'+
            '<br>'+sourceTime(met.at)+(at?'':' · 과거 관측')+(met.backup?' · 개별 조회':'')+
            '<br>공항 풍속 '+esc(met.wind)+' m/s'+(met.visibilityKm!=null?' · 시정 약 '+esc(met.visibilityKm)+' km'+(met.lowerBound?' 이상':''):'')+
            (met.forecast!=null?'<br>가까운 정시 항만 예보 풍속 '+esc(met.forecast)+' m/s':'')+
            '<br>공항과 부두의 조건이 달라 접안 등급에는 반영하지 않습니다.</p>' :
            (s.coverage.station?'<p>유효한 인근 관측 없음</p>':'');
        const check=s.activityCheck==='direct'?'HDX 국가별 경로로 복구':s.activityCheck==='failed'?'HDX 갱신 실패 · 기준일 확인':'';
        return '<details class="rm-port-observation"><summary>수집 당시 자료 '+(row[1]+row[2]+row[3])+'/3종'+
            (!row[3]?' · 선박 운영자료 부족':'')+'</summary><p>'+esc(row[0])+' 기준 · 최근 7일 중 검사한 '+h.length+'일<br>'+ratios.join('<br>')+
            (check?'<br>'+check:'')+'</p>'+air+'</details>';
    };
    const sourceAudit = data => {
        const audit=data?.audit;
        if (!audit) return '';
        const f=audit.feeds, b=audit.berth;
        const line=(label,x)=>label+' · 유효 '+x.live+' / 만료 '+x.stale+' / 실패 '+x.failed;
        return '<details class="rm-port-observation"><summary>수집 당시 접안 기상 평가 가능 '+b[0]+' / '+Object.keys(data.ports).length+'곳</summary>'+
            '<p>검사 '+sourceTime(data.checked_at)+'<br>3일 후 '+b[3]+'곳 · 5일 후 '+b[5]+'곳 · 7일 후 '+b[7]+'곳</p><p>'+
            line('브라질 외항 명단',f.lineup)+'<br>'+line('호주·남아공 선박 일정',f.movements)+'<br>'+
            line('지역별 운영 자료',f.regional)+(f.bulletin?'<br>'+line('항만청 PDF',f.bulletin):'')+'</p><p>자료별 수집 결과로, 한 항만에 여러 자료가 있을 수 있습니다.</p>'+countryCoverage(data)+'</details>';
    };
    const regionalLive = r => r && !r.fallback && portAge(r.at,30) &&
        (!r.observed || portAge(r.observed,30)) && (!r.day || dayRecent(r.day, r.kind==='inaport' ? 4 : 2));
    const berthWindows = r => r.windows.filter(([,end])=>end*1000>Date.now());
    const regionalNote = r => {
        if (!regionalLive(r)) return '';
        if (r.kind==='geraldton') return '정박 '+esc(r.anchor)+'척 · 철광석 '+esc(r.ore)+'척';
        if (r.kind==='qships') return '벌크선 정박 '+esc(r.anchor)+'척';
        if (r.kind==='southern') return '벌크선 정박 '+esc(r.anchor)+'척'+(r.stats?' · '+esc(r.stats.label):'');
        if (r.kind==='santos' && berthWindows(r).length) return '산투스 접안 예정표';
        if (r.kind==='inaport') return r.coal?.label ? '석탄선 체류 '+esc(r.coal.days)+'일 · '+esc(r.coal.label) : '7일간 국제항로 출항 '+esc(r.n)+'건';
        if (r.kind==='portmis') return '재항 벌크선 '+esc(r.stock)+'척 · 정박 '+esc(r.waiting)+'척';
        if (r.kind==='saldanha') return '내항 정박 '+esc(r.anchor)+'척';
        if (r.kind==='portelizabeth') return '항만 정박 '+esc(r.anchor)+'척';
        if (r.kind==='durban') return '메이던 부두 재항 '+esc(r.inside)+'척';
        return '';
    };
    const regionalDetail = r => {
        if (!r) return '';
        const live=regionalLive(r);
        const time=t=>sourceTime(new Date(t*1000).toISOString()).slice(5);
        const link = /^https:\/\/(www\.midwestports\.com\.au|www\.southernports\.com\.au|qships\.tmr\.qld\.gov\.au|new\.portmis\.go\.kr|www\.portodesantos\.com\.br|monitoring-inaportnet\.dephub\.go\.id|africaports\.co\.za|ampvanino\.ru)\//.test(r.url) ?
            ' · <a target="_blank" rel="noopener" href="'+esc(r.url)+'">원문</a>' : '';
        let title=regionalNote(r), body;
        if (r.kind==='geraldton') {
            title ||= '제럴턴 선박 명단';
            body='Mid West Ports · 원문 갱신 '+sourceTime(r.observed)+'<br>재항 확인 '+esc(r.inside)+'척 · 정박 '+esc(r.anchor)+'척'+
                (r.unidentified?'<br>선박번호 미기재 재항 '+esc(r.unidentified)+'행은 제외':'')+
                '<br>정박 중 철광석 '+esc(r.ore)+'척 · 밀 '+esc(r.wheat)+'척<br>정박 사유와 실제 대기시간은 미확인입니다.';
        } else if (r.kind==='qships') {
            title ||= '퀸즐랜드 재항 명단';
            body='퀸즐랜드 해사안전청 QSHIPS · 명단 기준 '+sourceTime(r.observed)+
                '<br>벌크선 정박 '+esc(r.anchor)+'척 · 접안 '+esc(r.inside)+'척'+
                (r.unknown?'<br>선종을 확인하지 못한 정박선 '+esc(r.unknown)+'척은 제외':'')+
                (r.elapsed!=null?'<br>정박 중인 벌크선의 도착 후 경과 중앙값 '+esc(r.elapsed)+'일':'')+
                '<br>정박 사유와 앞으로 기다릴 시간은 확인되지 않습니다.';
        } else if (r.kind==='portmis') {
            title ||= '한국 재항 벌크선';
            const cargo=[['fuel','연료(석탄 등)'],['ore','광석·슬래그'],['grain','곡물·사료'],['other','기타·미기재']]
                .filter(([k])=>r.cargo?.[k]).map(([k,name])=>name+' '+esc(r.cargo[k])+'척');
            body='해양수산부 PORT-MIS · 외항 벌크선 1만 GT 이상'+'<br>재항 '+esc(r.stock)+'척 중 정박지 '+esc(r.waiting)+'척'+
                (cargo.length?'<br>신고 화물 · '+cargo.join(' / '):'')+
                (r.stay!=null?'<br>최근 30일 출항선의 입항~출항 중앙값 '+esc(r.stay)+'일 ('+esc(r.stays)+'척)':'')+
                '<br>정박 사유와 앞으로 기다릴 시간은 확인되지 않습니다.';
        } else if (r.kind==='southern') {
            title ||= '서호주 벌크선 일정';
            const due=r.due.filter(t=>t*1000>=Date.now() && t*1000<Date.now()+7*86400000);
            const plan=r.plans.find(t=>t*1000>=Date.now());
            body='Southern Ports · 벌크선 재항 '+esc(r.inside)+'척 · 정박 '+esc(r.anchor)+'척'+
                (live && due.length ? '<br>7일 내 입항 예정 '+due.length+'척' : '')+
                (live && plan ? '<br>정박선 중 가장 빠른 접안 예정 '+time(plan) : '')+
                '<br>정박 사유는 확인되지 않습니다.'+
                (r.stats ? '<br>비슷한 시각 '+esc(r.stats.n)+'일 중앙값 '+esc(r.stats.base)+'척' :
                '<br>평소와 비교할 표본 부족 · 이전 '+esc(r.days)+'일 확보');
        } else if (r.kind==='santos') {
            title ||= '산투스 접안 예정표 만료';
            body='산투스 항만청 · 재접안 제외, 건화물은 품목이 확인된 건만 집계합니다. 진행 중인 시간대에는 이미 접안한 선박이 포함될 수 있습니다.'+
                (live ? berthWindows(r).map(([start,end,n,dry])=>'<br>'+time(start).slice(0,-4)+' ~ '+time(end)+
                '<br>전체 '+esc(n)+'건 중 건화물 확인 '+esc(dry)+'건').join('') : '');
        } else if (r.kind==='inaport') {
            title ||= '국제항로 출항 기록';
            const sizes=Object.entries(r.sizes).map(([k,n])=>esc(k)+' '+esc(n)+'건');
            body='인도네시아 교통부 Inaportnet · '+esc(r.start)+' ~ '+esc(r.end)+
                '<br>국제항로 신고 중 AIS 출항 시각이 있는 전 선종 '+esc(r.n)+'건'+
                '<br>DWT 기준 · '+sizes.join(' / ')+'<br>마지막 표본 '+esc(r.day)+' · 대기시간은 확인되지 않습니다.'+
                (r.coal?.days!=null?'<br><b>석탄선 체류 '+esc(r.coal.days)+'일</b> · 최근 7일 출항 '+esc(r.coal.n)+'척의 신고 도착~출항 중앙값'+
                (r.coal.label?'<br>직전 '+esc(r.coal.weeks)+'주 중앙값 '+esc(r.coal.base)+'일 · '+esc(r.coal.label):'<br>평소와 비교할 기록 부족')+
                '<br>2만 톤 이상 실은 벌크선 기준이며 대기와 선적 시간을 합친 값입니다.':'');
        } else if (r.kind==='ice') {
            title='바니노 해빙 공지 · '+esc(r.day);
            body='항만청 게시 목록에서 확인한 최근 공지일입니다. 쇄빙선 지원 및 운항 제한은 원문 확인이 필요합니다.';
        } else {
            const label={saldanha:'살다냐베이 접안',durban:'메이던 다목적 부두 재항',portelizabeth:'망간 부두 접안'}[r.kind];
            if (!label) return '';
            title='Africa Ports · '+esc(r.day);
            body=label+' '+esc(r.inside)+'척'+(r.anchor!=null?'<br>'+(r.kind==='saldanha'?'내항':'항만 전체')+
                ' 정박 '+esc(r.anchor)+'척 · 대기 사유 미확인':'');
        }
        return '<details class="rm-port-observation"><summary>'+title+(live?'':' · 과거 기록')+
            '</summary><p>'+body+'</p><p>'+(r.fallback?'갱신 실패 · 이전 수집 ':'수집 ')+sourceTime(r.at)+link+'</p></details>';
    };
    const movementDetail = (s, w) => {
        const m=s.movements;
        if (!m) return '';
        const link = /^https:\/\/(www\.portauthoritynsw\.com\.au|africaports\.co\.za)\//.test(m.url) ?
            '<a target="_blank" rel="noopener" href="'+esc(m.url)+'">원문</a>' : '';
        const checked = (m.fallback ? '갱신 실패 · 이전 수집 ' : '수집 ') + sourceTime(m.at) + ' · '+link;
        if (m.day) {
            const historical = !dayRecent(m.day,2) || m.fallback;
            return '<details class="rm-port-observation"><summary>RBCT 선석표 · '+esc(m.day)+(historical?' 과거 기록':'')+
                '</summary><p>Africa Ports · 석탄 터미널 6개 선석 중 선박 기재 '+esc(m.listed.length)+'곳'+
                (m.listed.length ? ' ('+m.listed.map(esc).join(', ')+')' : '')+
                (m.today!=null ? '<br>당일 접안 예정 '+esc(m.today)+'곳' : '')+
                (m.within24!=null ? '<br>24시간 내 접안 예정 '+esc(m.within24)+'곳' : '')+
                (m.anchor!=null ? '<br>항만 정박 명단 '+esc(m.anchor)+'척 · 석탄선 외 선종 포함' : '')+
                '<br>예정표 간 중복이 가능하며 미기재 선석의 가용 여부는 미확인입니다.</p><p>'+checked+'</p></details>';
        }
        const rows=futureMoves(m);
        if (!rows.length) return '<p class="rm-small">NSW 벌크선 일정 만료 · '+checked+'</p>';
        const upcoming=rows.filter(([t])=>t*1000 < Date.now()+86400000);
        const arrivals=upcoming.filter(x=>x[1]).length;
        const summary = upcoming.length ? '24시간 내 입항 '+arrivals+'건 · 출항 '+(upcoming.length-arrivals)+'건' : '다음 벌크선 일정';
        const item=([t,inbound,berth])=>{
            const level=w.rows[Math.floor(t/3600)-Math.floor(w.t/3600)]?.[5];
            return '<p>'+sourceTime(new Date(t*1000).toISOString()).slice(5)+' · '+esc(berth)+' · '+(inbound?'입항':'출항')+
                (inbound && level>=2 ? ' · 접안 기상 '+wxBadge(level) : '')+'</p>';
        };
        return '<details class="rm-port-observation"><summary>'+(m.fallback?'이전 일정 · ':'')+summary+'</summary><p>NSW 항만청 · 벌크선 예정표<br>'+checked+
            '</p>'+rows.slice(0,5).map(item).join('')+
            (rows.length>5?'<details><summary>이후 일정 '+(rows.length-5)+'건</summary>'+rows.slice(5).map(item).join('')+'</details>':'')+
            (m.plans?.length?'<details><summary>선석별 예정 체류시간</summary><p>수집 시점부터 7일간 같은 선박과 선석의 입출항 예정 시각을 짝지어 중앙값을 계산했습니다. 실제 하역시간과 다를 수 있습니다.</p>'+
            m.plans.map(x=>'<p>'+esc(x.berth)+' · '+esc(x.hours)+'시간 · '+esc(x.n)+'건</p>').join('')+'</details>':'')+'</details>';
    };
    const oldVisits = site => {
        const ref=site.visitReference;
        if (!ref) return '';
        return '<details class="rm-port-observation"><summary>핀란드 기항 자료 전환 · 이전 실적</summary><p>v1 원천 '+sourceTime(ref.issued)+' · 집계 '+sourceTime(ref.at)+
            ' · 당시 56일 출항 '+esc(ref.departures56)+'건<br>'+(site.portnet?.version===2?'v2 집계 기간 '+site.portnet.coverageDays+'일 / 168일':'v2 기항 자료 대기')+
            '</p>'+berthDetail(ref)+'</details>';
    };
    const berthGroups = visit => {
        const groups=new Map();
        for (const r of visit?.turnover || []) {
            if (r.size==='전체' || r.size==='미상' || r.n<4) continue;
            if (!groups.has(r.size)) groups.set(r.size, {berths:new Set(), visits:0});
            const group=groups.get(r.size);
            const berth=JSON.stringify([r.area,r.berth]);
            if (group.berths.has(berth)) continue;
            group.berths.add(berth);
            group.visits+=r.n;
        }
        return groups;
    };
    const berthDetail = v => {
        if (!v?.turnover?.length) return '';
        const groups=berthGroups(v);
        const bySize=Array.from(groups,([size,g])=>'<p>'+esc(size)+' DWT · 실적 선석 '+g.berths.size+'개'+
            '<br>168일 출항 '+g.visits+'회 · 일평균 '+(g.visits/168).toFixed(2)+'회</p>').join('');
        const lines=v.turnover.map(x=>'<p>'+esc(x.area)+' / '+esc(x.berth)+' · '+esc(x.size)+(x.size==='전체'?'':' DWT')+
            '<br>출항 '+esc(x.n)+'회 · 하루 '+esc(x.daily)+'회 · 체류 중앙값 '+esc(x.hours)+'시간</p>');
        return '<details class="rm-port-observation"><summary>선석별 실제 출항 빈도·체류시간</summary><p>Portnet · 집계일 기준 168일 단일 선석 신고 중 입출항 시각이 모두 있는 4건 이상 집계입니다. 체류는 입항부터 출항까지입니다. 선형 미확인은 전체에만 포함합니다.</p>'+
            (bySize?'<b>선박 크기별 실적</b>'+bySize+'<p>한 선석이 여러 크기의 선박을 받으면 각 구간에 포함됩니다. 선석별 4건 미만은 집계에서 제외합니다.</p>':'')+lines.join('')+'</details>';
    };
    const portNote = (s) => {
        const {report, recent, visit, conflict, activity, current} = portSignals(s);
        if (conflict) return '동일 선석 일정 겹침';
        const b=s.bulletin;
        if (b && !b.fallback && dayRecent(b.day,2) && portAge(b.at,30)) {
            if (b.kind==='bahia') return '항만권 정박 '+esc(b.anchor)+'건 · 곡물 '+esc(b.grain)+'건';
            if (b.kind==='paradip') return '준비 완료 대기선 '+esc(b.ready)+'척';
            if (b.kind==='sept') return '7일간 철광석 선적 일정 '+esc(b.ore)+'건';
        }
        const next=futureMoves(s.movements)[0];
        if (next && !s.movements.fallback) return '벌크선 '+(next[1]?'입항':'출항')+' 예정 '+sourceTime(new Date(next[0]*1000).toISOString()).slice(5);
        if (lineupLive(s.lineup)) return lineupNote(s.lineup);
        const note=regionalNote(s.regional);
        if (note) return note;
        if (recent) return shortDate(report.day) + ' · ' + (report.comparison ? '집계 불일치' :
            (report.stats?.label || '정박') + ' ' + esc(report.count) + '척');
        if (s.radar?.anchor && portAge(s.radar.at,30)) return sourceTime(s.radar.at).slice(5,10).replace('-','/') + ' · AIS ' + esc(s.radar.stats?.label || '벌크 정박') + ' ' + esc(s.radar.anchor) + '척';
        if (visit) return (visit.coverageDays < 7 ? '연초 이후 출항 ' : '최근 7일 출항 ') + esc(visit.departures7) + '건';
        if (current && activity.benchmark) return shortDate(activity.end) + ' · 활동 ' + esc(activity.label);
        return '최근 비교자료 부족';
    };
    const reportLink = (ref, label) => '<a target="_blank" rel="noopener" href="https://coal.mysteel.com/a/' + esc(ref) + '.html">' + esc(label) + '</a>';
    const portHistory = (s) => {
        const {report:r, recent, visit:v, conflict, activity:a, current} = portSignals(s);
        const paragraphs = [];
        if (r) {
            paragraphs.push(reportLink(r.ref, 'Mysteel ' + r.day) + ' · ' + esc(r.scope) + ' ' + esc(r.count) + '척' +
                (!recent ? ' · 과거 기록' : '') + (r.comparison ? ' · ' + reportLink(r.comparison, '다른 집계') + '와 불일치로 보류' :
                r.stats ? ' · 직전 4주 같은 요일 중앙값 ' + esc(r.stats.base) + '척 · ' + esc(r.stats.increaseAt) + '척부터 증가' : ' · 직전 4주 같은 요일 비교 표본 부족'));
        }
        const f = r?.flow;
        if (f && !r.comparison) {
            const fields = [[f.inbound, '반입', '만 톤'],[f.volume, '처리', '만 톤'],[f.stock, '재고', '만 톤'],[f.due,'입항 예정','척']];
            const text = fields.filter(([value])=>Number.isFinite(value)).map(([value,label,u])=>label+' '+wxValue(value,u));
            if (r.inboundReview) text.push('반입량 검토 중 · 전일 재고와 수급 차이');
            if (text.length) paragraphs.push(esc(r.day)+' · '+text.join(' · '));
        }
        const radar = s.radar;
        if (radar && portAge(radar.at,30)) {
            const bands = Object.entries(radar.buckets).map(([label,n])=>esc(label)+' '+esc(n)+'척');
            const stats = radar.stats;
            paragraphs.push('AIS 표본 · 목적지 일치 화물선 '+esc(radar.cargo)+'척' +
                (radar.bulk ? ' 중 벌크 확인 '+esc(radar.bulk)+'척 · 이 중 정박 '+esc(radar.anchor)+'척' : ' · 확인된 벌크선 표본 없음') +
                (bands.length ? '<br>DWT 기준 · '+bands.join(' / ') : '') +
                (radar.otherAnchor ? '<br>그 외 선종 정박 '+esc(radar.otherAnchor)+'척' : '') +
                '<br>선종 미분류 정박 '+esc(radar.unclassifiedAnchor)+'척 · 대기 여부 미확인');
            const repeated=radar.repeat;
            if (repeated && radar.anchor) {
                paragraphs.push('반복 정박 관측 '+esc(repeated.matched)+'/'+esc(radar.anchor)+'척'+
                    (repeated.matched?'<br>첫 관측 후 24시간 이상 '+esc(repeated.over24)+'척 · 48시간 이상 '+esc(repeated.over48)+'척'+
                    '<br>첫 관측부터 최장 '+(repeated.longest===0?'1시간 미만':esc(repeated.longest)+'시간'):' · 비교 가능한 직전 표본 부족')+
                    '<br>같은 항만에서 30시간 이내 간격으로 정박이 확인된 선박입니다. 관측 사이에 이동했을 수 있습니다.');
            }
            if (radar.unclassifiedAnchor) paragraphs.push('선종 미확인 정박선이 있어 평소 대비 증감을 보류합니다.');
            else if (stats) paragraphs.push('같은 시간대 '+esc(stats.n)+'일 중앙값 '+esc(stats.base)+'척 · '+esc(stats.label));
            else if (radar.days != null) paragraphs.push('비교 가능한 같은 시간대 표본 '+esc(radar.days)+'일 · 최소 14일, 중앙값 3척부터 비교');
        } else if (s.aisSource) {
            paragraphs.push(!s.aisSource.at ? 'AIS 수집 실패 · 판단 보류' :
                portAge(s.aisSource.at,30) ? 'AIS 목적지·위치 일치 표본 없음 · 정박 척수 미확인' : 'AIS 표본 만료 · 판단 보류');
        }
        if (s.aisSource || radar) paragraphs.push('<a target="_blank" rel="noopener" href="https://www.digitraffic.fi/en/marine-traffic/">Fintraffic / Digitraffic</a> AIS 집계 · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · 반경 2~45km에서 정박 신고와 속력 1kt 이하를 함께 확인합니다.');
        if (v) {
            paragraphs.push('Portnet ' + wxTime(Date.parse(v.at)/1000) + ' KST 집계 · ' + (v.coverageDays < 56 ? '연초 이후 출항 ' : '56일 출항 ') + esc(v.departures56) +
                '건 · 향후 입항 예정 누적 ' + v.windows.map(x => esc(x.days) + '일 ' + esc(x.due) + '건').join(' / '));
            if (conflict) paragraphs.push(esc(conflict.berth) + ' 선석 · 입항 예정 ' + wxTime(Date.parse(conflict.eta)/1000) +
                ' · 기존 선박 출항 예정 ' + wxTime(Date.parse(conflict.etd)/1000) + ' KST · 변경 가능');
            paragraphs.push('<a href="https://www.digitraffic.fi/en/marine-traffic/" target="_blank" rel="noopener">Fintraffic / Digitraffic</a> ' + (v.version===2 ? 'v2 건화물선 신고분' : '선종 60 신고분') + ' 가공 · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>');
        }
        if (a) {
            const b = a.benchmark;
            if (a.flow) paragraphs.push(esc(a.end)+' 종료 28일간 건화물 기항 '+esc(a.flow.calls)+'회 · 일평균 '+esc(a.flow.daily)+'회 · 앞선 56일 일평균 '+esc(a.flow.priorDaily)+'회<br>항만 전체 기항 통계입니다. '+(a.flow.calls===0?'관측 누락 가능성이 있습니다.':'개별 선석의 처리 능력은 미확인입니다.'));
            paragraphs.push('<a target="_blank" rel="noopener" href="https://data.humdata.org/dataset/' + esc(a.slug) + '">IMF PortWatch / HDX</a> · ' +
                esc(a.end) + ' 종료' + (!current ? ' · 과거 기록' : '') + ' · 건화물 ' + esc(a.label));
            if (b) paragraphs.push(esc(b.span) + '주 기항 ' + esc(b.count) + '회 (' + esc(b.calls.pct) + '%) · 선적·양하 추정 합계 ' +
                wxValue(Math.round(b.tons/1000), '천 톤') + ' (' + esc(b.volume.pct) + '%) · ' +
                (b.span === 4 ? '앞선 8주의 4주 환산 평균' : '앞선 8주 중앙값') + ' 대비');
        }
        if (!paragraphs.length) return '';
        return '<details class="rm-port-observation"><summary>' + ((s.regional || s.lineup || s.bulletin) && a ? '건화물 기항·물량 추이' : portNote(s)) + ' · 근거</summary><p>' +
            paragraphs.join('</p><p>') + '</p><p>정박선과 접안 대기선은 다를 수 있습니다. 활동 둔화나 일정 중복으로 실제 지연을 확정하지 않습니다.</p></details>';
    };
    const localLimits = (s, r) => {
        if (!s.limits || !r?.[8]) return '';
        const {title, note, url, rules} = s.limits;
        const lines = rules.map(([name, rule], i) => '<p>' + esc(name) + ' · ' +
            (['해당 없음','주의','기준 이탈','적색'][r[8][i]] || '미확인') + ' · ' + esc(rule) + '</p>');
        return '<details><summary>' + esc(title) + ' 기준</summary>' + lines.join('') + '<p>' + esc(note) +
            ' <a href="' + esc(url) + '" target="_blank" rel="noopener">원문</a></p></details>';
    };
    // Compare independent observations at the same point. No weather-to-capacity factor.
    const portWatch = (w) => {
        if (!w?.now || w.site.fallback || w.t !== wxHour() * 3600) return null;
        const {report, increase, visit, activity, slow} = portSignals(w.site);
        const rows = w.rows.slice(0, 24);
        const high = i => rows[i]?.[5] === 2 || rows[i]?.[5] === 3;
        const first = rows.findIndex((_, i) => high(i));
        if (first < 0) return null;
        const signal = (rank, title, reason, i) => ({ rank, title, reason, factors: wxReasons(rows[i], w.site),
            at: wxTime(w.t + i * 3600), level: wxLevel(rows[i][5]) });
        if (!visit?.fallback) {
            for (const x of visit?.overlaps || []) {
                const eta = Date.parse(x.eta);
                const offset = eta / 3600000 - wxHour();
                const i = Math.round(offset);
                if (!(eta > Date.now() && eta < Date.parse(x.etd) && offset >= 0 && offset < 24)) continue;
                // Two-hour scheduling margin on either side, clipped to the forecast window.
                const near = [i, i-1, i+1, i-2, i+2].find(j => j >= 0 && j < 24 && Math.abs(j - offset) <= 2 && high(j));
                if (near != null) return signal(3, '선석 일정·기상 확인',
                    esc(x.berth) + ' 선석의 입항 예정 시각(' + new Date(eta + 32400000).toISOString().slice(5,16).replace('T',' ').replace('-','/') +
                    ' KST)이 기존 선박 출항보다 빠릅니다. 입항 예정 시각에서 2시간 이내에 접안 위험 예보가 있습니다.', near);
            }
        }
        if (increase && dayRecent(report.day, 2)) {
            return signal(2, '정박 증가·기상 확인',
                esc(report.day) + ' ' + esc(report.scope) + ' 정박 ' + esc(report.count) +
                '척 · 같은 요일 기준 ' + esc(report.stats.increaseAt) + '척 이상입니다. 실제 대기 여부는 미확인입니다.', first);
        }
        if (slow && !report?.comparison) {
            return signal(1, '과거 활동 둔화·기상 확인',
                esc(activity.end) + ' 종료 ' + esc(activity.benchmark.span) +
                '주간 건화물 기항과 물량이 함께 감소했습니다. 현재 혼잡 여부는 미확인입니다.', first);
        }
        return null;
    };
    const portWatchHtml = (signal) => signal ?
        `<div class="rm-wx-spell"><b>${signal.title}</b><br>${signal.at} KST · 접안 ${signal.level}${signal.factors ? '<br>위험 요인 · ' + signal.factors : ''}
        <p>${signal.reason}</p><small>두 자료를 함께 검토하세요. 원인과 지연시간은 추정하지 않습니다.</small></div>` : '';
    const wxTip = (p, seg) => {
        const w = weather(p, seg);
        if (!w) return '';
        return `<div class="tooltip-stat"><span>${esc(w.site.name)} · 접안</span><span>${wxLevel(w.now?.[5])}</span></div>
            <div class="tooltip-stat"><span>하역 · 바람 영향</span><span>${wxLevel(w.now?.[6])}</span></div>`;
    };
    // Compare the same local hour, never the last available forecast or a weekly maximum.
    const wxPorts = () => Object.entries(peek(WX)?.ports || {}).map(([portid, site]) =>
        ({ portid, name: site.name, coordinates: site.point }));
    const pressureBadge = s => {
        const g=queueGrade(s);
        if (!g) return '<b class="rm-pressure" data-grade="0">보류</b>';
        return '<b class="rm-pressure" data-grade="'+g+'"><span class="rm-reader">혼잡도 '+
            pressureNames[g]+(s.queue.jump?' · 급증':'')+'</span><span aria-hidden="true">'+pressureNames[g]+'</span></b>';
    };
    const portCountry = {CHN:'중국',AUS:'호주',RUS:'러시아',ZAF:'남아공',BRA:'브라질',IDN:'인도네시아',
        FIN:'핀란드',KOR:'한국',JPN:'일본',IND:'인도',CAN:'캐나다',USA:'미국',NLD:'네덜란드',
        ARG:'아르헨티나',SWE:'스웨덴',COL:'콜롬비아',MOZ:'모잠비크',PER:'페루'};
    const portListRow = ({p,w,watch}) => {
        const s=w.site, g=queueGrade(s), country=portCountry[s.iso]||s.iso||'';
        const alert=currentNotices(s).title || (watch ? '<strong>'+watch.title+' · '+watch.at+'</strong>' : '');
        const note=queueObserved(s)
            ? shortDate(s.queue.day)+' · '+esc(s.queue.scope)+' '+esc(s.queue.count)+'척'+(s.queue.jump?' · 급증':'')
            : portNote(s);
        const hint=alert || note;
        return `<button class="rm-port-row" type="button" data-rm-wport="${esc(p.portid)}" data-rm-wiso="${esc(s.iso)}"
            data-port-search="${esc([s.name,country,s.iso,s.aisSource?.code].join(' '))}" data-port-risk="${w.now?.[5]>=2}" data-port-grade="${g}">
            <span class="rm-port-place"><b>${esc(s.name)}</b><small>${esc(country)}${s.fallback?' · 이전 예보':''}</small></span>
            ${wxBadge(w.now?.[5])}${wxDayBadge(wxDay(w.rows, w.t, 7))}${pressureBadge(s)}
            <small class="rm-port-context">${hint}</small></button>`;
    };
    // How often the forecasts came true (port_score.py). Counts, never a percentage of a handful.
    const scoreDay = (since, lead) => shortDate(new Date(Date.parse(since) + lead * 86400000).toISOString()) + '부터';
    const scoreOf = (hit, n) => n ? esc(n)+'번 중 '+esc(hit)+'번' : '없었음';
    const scoreTable = (head, rows) => '<table class="rm-metrics"><thead><tr>'+head.map(h=>'<th>'+h+'</th>').join('')+
        '</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(c=>'<td>'+c+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
    const windScore = (rows, since) => scoreTable(['발표','평균 오차','같은 색','주의 이상 맞힘'], [1,3,5,7].map(d=>{
        const r=rows.find(x=>x.lead===d);
        return r ? [d+'일 전', r.error.toFixed(1)+' m/s', scoreOf(r.same,r.n), scoreOf(r.hits,r.events)] : [d+'일 전', scoreDay(since,d), '—', '—'];
    }));
    const stageScore = (rows, since) => scoreTable(['발표','같은 색','어려움 이상 맞힘','헛경보'], [3,5,7].map(d=>{
        const r=rows.find(x=>x.lead===d);
        return r ? [d+'일 전', scoreOf(r.same,r.n), scoreOf(r.hits,r.events), esc(r.false)+'번'] : [d+'일 전', scoreDay(since,d), '—', '—'];
    }));
    const callScore = c => {
        const part=(g,label)=>{
            if (!g?.days || g.usual<30) return '';
            const pct=Math.round((g.calls/g.usual-1)*100);
            return '<p>'+label+' '+esc(g.days)+'일 · 벌크선 입항 '+esc(g.calls)+'척<br>평온한 날 기준이면 '+esc(Math.round(g.usual))+'척 → <b>'+
                (pct ? Math.abs(pct)+'% '+(pct<0?'적음':'많음') : '차이 없음')+'</b></p>';
        };
        const body=part(c?.rough,'어려움 이상이 '+esc(c?.roughHours)+'시간 넘은 날')+part(c?.partly,'그보다 짧았던 날');
        return body && '<b>날씨가 나쁜 날 실제 입항</b>'+body+'<small>항만 '+esc(c.ports)+'곳 · '+esc(c.through)+
            '까지. IMF 하루 단위 입항이라 접안 지연 시간은 알 수 없고, 줄어든 이유가 모두 날씨는 아닐 수 있습니다. 날씨는 지난 예보 모형 값입니다.</small>';
    };
    const queueScore = rows => rows?.length ? '<b>혼잡도 · 7일 뒤 척수</b>'+scoreTable(['항만','평균 오차','지금 척수 유지','범위 안'], rows.map(r=>{
        const x=r.replay.find(v=>v.day===7);
        return [esc(r.name), x?x.mae.toFixed(1)+'척':'—', x?x.baseline.toFixed(1)+'척':'—', x?scoreOf(x.hits,x.n):'—'];
    }))+'<small>과거 일보로 다시 돌려 본 결과입니다. 실제 발표한 예측은 '+
        (rows.some(r=>r.live.length)?'항만을 눌러 확인하세요.':shortDate(rows.map(r=>r.next).filter(Boolean).sort()[0])+'부터 채점합니다.')+'</small>' : '';
    const scoreCard = () => {
        const f=peek(SCORE);
        if (f?.schema !== 'port_score_v1' || !f.since) return '';
        return `<details class="rm-score"><summary>예측이 얼마나 맞았나</summary>
            <b>풍속 · 관측소 실측과 비교</b>${windScore(f.wind,f.since)}
            <small>항만 근처 관측소 ${esc(f.stations)}곳을 하루 한 번 비교합니다. 돌풍·파고는 실측이 없어 빠집니다.</small>
            <b>접안 색 · 당일 예보와 비교</b>${stageScore(f.stage,f.since)}
            <small>24시간 중 가장 나쁜 색끼리 비교합니다. 파고 실측이 없어 당일 예보를 정답으로 봅니다.</small>
            ${callScore(f.calls)}${queueScore(f.queue)}</details>`;
    };
    const portScore = portid => {
        const f=peek(SCORE), own=f?.schema==='port_score_v1' && f.ports?.[portid];
        if (!own) return '';
        return `<section class="rm-port-card">${portHeading('이 항만의 예보 성적',esc(shortDate(f.since))+' 이후')}
            ${own.wind.length?'<b>풍속 · 관측소 실측과 비교</b>'+windScore(own.wind,f.since):''}
            ${own.stage.length?'<b>접안 색 · 당일 예보와 비교</b>'+stageScore(own.stage,f.since):''}</section>`;
    };
    const portList = ranked => {
        const count=ranked.length;
        const signals=ranked.filter(x=>x.watch).length;
        const risky=ranked.filter(x=>x.w.now?.[5]>=2).length;
        const graded=ranked.filter(x=>queueGrade(x.w.site)).length;
        const stat=(key,label,n)=>`<button type="button" data-rm-port-filter="${key}" aria-pressed="${key==='all'}"><span>${label}</span><b>${n}</b><small>곳</small></button>`;
        return `<section class="rm-wx rm-board" aria-label="주요 항만 현황">
            <header class="rm-harbor-head"><b>주요 항만 현황</b><time>${wxTime(wxHour()*3600)} KST</time></header>
            <div class="rm-port-filters" role="group" aria-label="항만 필터">
                ${stat('all','전체 항만',count)}${stat('risk','접안 위험',risky)}${stat('grade','혼잡 등급 확인',graded)}
            </div>
            ${scoreCard()}
            <label class="rm-port-find"><svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/><path d="m12 12 5 5"/></svg>
                <input type="search" aria-label="국가 또는 항만 검색" placeholder="국가 또는 항만 검색" data-rm-port-search autocomplete="off">
                <output aria-live="polite">${count}곳</output></label>
            <p class="rm-small rm-dim">현재는 지금 시각, 7일 후는 그날(${wxDate(wxHour() * 3600, 7)}) 가장 나쁜 단계입니다.</p>
            <div class="rm-board-head"><b>항만</b><span>현재 접안</span><span>7일 후 하루</span><span>혼잡도</span></div>
            <div class="rm-port-rows">${ranked.map(portListRow).join('')}</div>
            <div class="rm-ports-empty" hidden>일치하는 항만이 없습니다.<button type="button" data-rm-port-filter="reset">필터 초기화</button></div>
            <footer>${signals?'24시간 내 함께 볼 신호 '+signals+'곳 · ':''}혼잡도 보류 사유는 항만을 눌러 확인하세요.
            <details><summary>자료 확보율과 수집 시각</summary>Open-Meteo 수집 · ${sourceTime(peek(WX)?.collected_at)}${sourceAudit(peek(WX))}</details>
            <a target="_blank" rel="noopener" href="https://open-meteo.com/">Open-Meteo</a> · NOAA GFS / ECMWF WAM / Météo-France MFWAM · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></footer></section>`;
    };
    const wxSummary = (ports, seg) => {
        if (!wxEnabled(seg)) return '';
        if (peek(WX) === undefined) return '<p class="rm-small">항만 기상 예보를 불러오는 중…</p>';
        if (!peek(WX)) return '<p class="rm-small rm-dim">항만 기상 예보를 확인할 수 없습니다.</p>';
        const sites = ports.map((p) => ({ p, w: weather(p, seg) })).filter(({ w }) => w);
        const all = seg === 'weather';
        if (all) {
            for (const item of sites) item.watch = portWatch(item.w);
        }
        const ranked = sites.sort((a, b) => (b.watch?.rank || 0) - (a.watch?.rank || 0)
            || (b.w.now?.[5] ?? -1) - (a.w.now?.[5] ?? -1)
            || (wxDay(b.w.rows, b.w.t, 7).level ?? -1) - (wxDay(a.w.rows, a.w.t, 7).level ?? -1));
        if (all) return portList(ranked);
        const row = ({ p, w }) => `<button class="rm-wx-link" type="button" data-rm-wport="${esc(p.portid)}" data-rm-wiso="${esc(p.iso3)}">
            <span>${esc(w.site.name)}${w.site.fallback ? ' · 이전 예보' : ''}${queueTag(w.site)}<small class="rm-port-note">${currentNotices(w.site).title || portNote(w.site)}</small></span>${wxBadge(w.now?.[5])}${wxDayBadge(wxDay(w.rows, w.t, 7))}</button>`;
        return `<div class="rm-wx rm-wx-list"><div class="rm-wx-top"><b>주요 항만 접안 전망 · ${sites.length}곳</b><span>${wxTime(wxHour() * 3600)} KST</span></div>
            <div class="rm-small rm-dim">Open-Meteo 수집 · ${sourceTime(peek(WX)?.collected_at)}</div>
            <div class="rm-wx-link rm-dim"><span>항만 · 최근 관측</span><span>현재</span><span>7일 후 하루</span></div>
            ${ranked.slice(0, 3).map(row).join('')}
            ${ranked.length > 3 ? `<details><summary>대상 항만 ${ranked.length}곳 모두 보기</summary>${ranked.slice(3).map(row).join('')}</details>` : ''}
            <p class="rm-small rm-dim">7일 후는 그날 가장 나쁜 단계입니다. 기상 영향 추정 · 실제 허가는 항만 공지 확인<br><a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a> NOAA GFS · ECMWF WAM / Météo-France MFWAM 가공 · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p></div>`;
    };
    const sourceTime = (stamp) => {
        const ms = Date.parse(stamp);
        return Number.isFinite(ms) ? new Date(ms+32400000).toISOString().slice(0,16).replace('T',' ') + ' KST' : '시각 미확인';
    };
    const sourceDates = s => {
        const a = s.activity, v = s.portnet, aisAt = s.radar?.at || s.aisSource?.at;
        const weatherDate = s.fallback ? '이전 예보 · 시작 ' + wxTime(s.start) + ' KST' :
            '수집 ' + sourceTime(peek(WX)?.collected_at);
        return `<div class="rm-small rm-dim rm-port-date">Open-Meteo · ${weatherDate}
            ${s.report ? '<br>Mysteel · 일보 ' + esc(s.report.day) : ''}
            ${aisAt ? '<br>발트해 AIS · 원천 갱신 ' + sourceTime(aisAt) + (portAge(aisAt,30) ? '' : ' · 만료') : ''}
            ${v ? (v.version===2 ? '<br>Fintraffic v2 · 조회 자료 최종 변경 ' : '<br>Portnet · 원천 갱신 ') + sourceTime(v.issued) + (portSignals(s).visit ? '' : ' · 만료') : ''}
            ${a ? '<br>IMF PortWatch / HDX · 통계 종료 ' + esc(a.end) + ' · ' + Math.floor((Date.now()-Date.parse(a.end+'T00:00:00Z')+32400000)/86400000) + '일 전' : ''}</div>`;
    };
    const wxReasons = (r, site) => {
        if (!r || r[5] == null) return '';
        const labels = {swell:[9,'m'],high_wind:[0,'m/s'],high_wave:[3,'m'],wind:[0,'m/s'],gust:[1,'m/s'],fog:[2,'m'],wave:[3,'m'],period:[4,'초']};
        const reasons = (r[7] || []).filter(k => WX_FACTORS[k] && k !== 'load_wind').map(k => {
            const info = labels[k];
            return WX_FACTORS[k] + (info ? ' ' + wxValue(r[info[0]],info[1]) : '');
        });
        for (const [i, level] of (r[8] || []).entries()) {
            const rule = site?.limits?.rules?.[i];
            if (level > 0 && rule) reasons.push(esc(rule[0]) + (level === 1 ? ' 주의' : ' 기준 도달'));
        }
        return reasons.join(' · ');
    };
    const wxValue = (v, unit) => Number.isFinite(v) ? `${v.toLocaleString('ko-KR')} ${unit}` : '—';
    const wxValues = ([wind, gust, vis, hs, period]) => `<div class="rm-wx-values">
        <span>유의파고 <b>${wxValue(period ? hs : null, 'm')}</b></span><span>파주기 <b>${wxValue(period || null, '초')}</b></span>
        <span>풍속 <b>${wxValue(wind, 'm/s')}</b></span><span>돌풍 <b>${wxValue(gust, 'm/s')}</b></span>
        <span>시정 <b>${wxValue(vis, 'm')}</b></span></div>`;
    const wxOutlook = (rows, t, site) => {
        const days = [1, 2, 3, 4, 5, 6, 7].map((day) => {
            const berth = wxDay(rows, t, day), cargo = wxDay(rows, t, day, 6);
            const name = `<span data-rm-forecast-day="${day}">${day}일 후 <small>${wxDate(t, day)}</small></span>`;
            const worst = berth.level === null ? cargo : berth;
            if (worst.level === null) return `<div class="rm-wx-link">${name}${wxBadge(null)}${wxBadge(null)}</div>`;
            return `<details class="rm-wx-day"><summary class="rm-wx-link">${name}${wxDayBadge(berth)}${wxDayBadge(cargo)}</summary>
                <div>${worst.level ? '그날 가장 나쁠 때' + (worst === cargo ? ' (하역)' : '') : '하루 내내 영향 낮음'}${wxReasons(worst.row, site) ? '<br>' + wxReasons(worst.row, site) : ''}</div>
                ${wxValues(worst.row)}
            </details>`;
        });
        return `<div class="rm-wx-outlook"><div class="rm-wx-link rm-dim"><span>날짜별 가장 나쁜 단계</span><span>접안</span><span>하역(바람)</span></div>
            ${days.join('')}<p class="rm-small rm-dim">날짜는 한국 시간 0~24시입니다. 누르면 그날 가장 나쁠 때의 예보가 표시됩니다.</p></div>`;
    };
    // Report an uninterrupted difficult spell. A gap is not evidence of recovery.
    const wxSpell = (rows, t, site) => {
        const start = rows.findIndex((r) => r[5] >= 2);
        if (start < 0) return '';
        let end = start;
        while (end < rows.length && rows[end][5] >= 2) end++;
        const stop = end === rows.length ? '24시간 뒤에도 이어짐' : wxTime(t + end * 3600) + ' 전까지' + (rows[end][5] == null ? ' · 이후 판단 보류' : '');
        const peak = rows.slice(start, end).reduce((a, b) => b[5] > a[5] ? b : a);
        return `<div class="rm-wx-spell">접안 차질 예상 구간 · ${wxBadge(peak[5])}<br>${wxTime(t + start * 3600)}부터 ${stop}<br>${wxReasons(peak, site)}</div>`;
    };
    const portMetric = (label,value,unit='') =>
        `<div><span>${label}</span><b>${esc(value)}<small>${unit}</small></b></div>`;
    const portHeading = (title,meta='') => `<header class="rm-harbor-head"><b>${title}</b><small>${meta}</small></header>`;
    // Straight to the source's own page for this port: the same grid cells and models we read.
    const wxSources = (s) => {
        const open = (path, cell, hourly, model) => Array.isArray(cell) && cell.slice(0, 2).every(Number.isFinite)
            ? 'https://open-meteo.com/en/docs' + path + '?latitude=' + cell[1] + '&longitude=' + cell[0] + '&hourly=' + hourly +
                '&models=' + model + '&timezone=Asia%2FTokyo&forecast_days=8' : null;
        const air = open('', s.air_grid, 'wind_speed_10m,wind_gusts_10m,visibility', 'gfs_global');
        const code = /^[A-Z0-9]{4}$/.test(s.station?.code) ? s.station.code : null;
        const links = [
            [air && air + '&wind_speed_unit=ms#api_response', '바람·시정 예보'],
            [open('/marine-weather-api', s.sea_grid, 'wave_height,wave_period', s.waveModel === 'meteofrance_wave' ? 'meteofrance_wave' : 'ecmwf_wam'), '파도 예보', '#api_response'],
            [code && 'https://aviationweather.gov/data/metar/?ids=' + code + '&decoded=1', '근처 관측소 실측'],
        ].filter(([url]) => url).map(([url, label, hash = '']) => '<a href="' + esc(url + hash) + '" target="_blank" rel="noopener">' + label + ' ↗</a>');
        return links.length ? '<div class="rm-wx-src"><span>이 항만 날씨 원본</span>' + links.join('') + '<small>Open-Meteo' + (code ? ' · 미국 항공기상센터' : '') + '</small></div>' : '';
    };
    const portBoard = (w, products) => {
        const {site:s,now,t,rows}=w;
        const state=(title,badge)=>`<div><span>${title}</span>${badge}</div>`;
        const cols=now?[
            ['풍속',now[0],'m/s'],['파고',now[4]?now[3]:null,'m'],['돌풍',now[1],'m/s']
        ].map(([title,v,unit])=>portMetric(title,Number.isFinite(v)?+v.toFixed(2):'—',Number.isFinite(v)?unit:'')).join(''):'';
        const reason=now && wxReasons(now,s);
        const warning=currentNotices(s).title;
        return `<section class="rm-wx rm-brief">
            ${portHeading(esc(s.name),esc(portCountry[s.iso]||s.iso))}
            <div class="rm-brief-time">${wxTime(t)} KST · ${s.fallback?'이전 예보':'기상 예보'}</div>
            ${warning?'<strong class="rm-board-alert">'+warning+'</strong>':''}
            <div class="rm-conditions">${state('접안 기상',wxBadge(now?.[5]))}${state('하역 바람',wxBadge(now?.[6]))}${state('혼잡도',pressureBadge(s))}</div>
            ${reason?'<div class="rm-board-alert">'+reason+'</div>':''}
            ${now?`<div class="rm-port-stats">${cols}</div>
            <div class="rm-time-title">접안 예보 <small>+1일부터 그날 가장 나쁜 단계</small></div>
            <div class="rm-day-map">${[0,1,2,3,4,5,6,7].map(day=>{
                const d=day ? wxDay(rows,t,day) : null, r=d ? d.row || wxDay(rows,t,day,6).row : rows[0], value=d ? d.level : r?.[5];
                const label=day?'+'+day+'일':'현재';
                const text=['낮음','주의','어려움','위험'][value]||'보류';
                const title=label+' · '+wxLevel(value);
                const body=label+'<i></i><em>'+text+'</em>';
                if (!r || (r[5]==null && r[6]==null)) return `<span data-wx="na">${body}</span>`;
                return `<button type="button" data-wx="${esc(value??'na')}" title="${title}"
                    aria-label="${title} · 수치 보기" data-rm-wday="${day}">${body}</button>`;
            }).join('')}</div>`:''}
            ${products?'<div class="rm-cargo-groups">'+products.split(' · ').map(x=>'<span>'+x+'</span>').join('')+'</div>':''}
            ${wxSources(s)}
        </section>`;
    };
    const smallBars = (values,labels,unit) => {
        const max=Math.max(...values,1);
        return '<div class="rm-sample-bars">'+values.map((v,i)=>
            `<span title="${esc(labels[i])} · ${esc(v)}${unit}"><b>${esc(v)}</b><i style="height:${100*v/max}%"></i><small>${esc(labels[i])}</small></span>`
        ).join('')+'</div>';
    };
    const aisPanel = s => {
        const r=s.radar;
        if (!s.aisSource || !r || !portAge(r.at,30) || !r.bulk) return '';
        const x=r.repeat;
        const counts=Object.entries(r.buckets||{});
        const max=Math.max(1,...counts.map(([,n])=>n));
        return `<section class="rm-port-card">
            ${portHeading('벌크선 정박',sourceTime(r.at).slice(5))}
            <div class="rm-port-stats">${portMetric('정박 확인',r.anchor,'척')}${portMetric('반복 관측',x?.matched??'—',x?'척':'')}${portMetric('선종 미확인',r.unclassifiedAnchor,'척')}</div>
            ${counts.length?`<div class="rm-time-title">정박선 크기 <small>재화중량 · DWT</small></div>
                ${counts.map(([k,n])=>`<div class="rm-meter"><span>${esc(k)}</span><i><b style="width:${100*n/max}%"></b></i><strong>${esc(n)}척</strong></div>`).join('')}`:''}
            ${x?.matched?`<div class="rm-repeats"><div>첫 관측 이후<b>최장 ${x.longest===0?'1시간 미만':esc(x.longest)+'시간'}</b></div>
                <div>24시간 이상<b>${esc(x.over24)}척</b></div><div>48시간 이상<b>${esc(x.over48)}척</b></div></div>
                <small>반복 확인한 시각 기준입니다. 관측 사이에 이동했을 수 있습니다.</small>`:''}
            </section>`;
    };
    // Who counted the ships and when, next to the count itself.
    const QUEUE_HOSTS = {
        'qships.tmr.qld.gov.au':'퀸즐랜드 해사안전청 QSHIPS', 'coal.mysteel.com':'마이스틸 석탄 일보',
        'paradipport.gov.in':'파라디프 항만청 일보', 'puertobahiablanca.com':'바이아블랑카 항만 정박 명단',
        'www.portodesantos.com.br':'산투스 항만청 정박 명단', 'www.appaweb.appa.pr.gov.br':'파라나과 항만청 선박 명단',
        'new.portmis.go.kr':'해양수산부 PORT-MIS',
        'www.southernports.com.au':'Southern Ports 선박 일정', 'www.midwestports.com.au':'Mid West Ports 선박 명단',
        'africaports.co.za':'Africa Ports 선박 명단', 'www.digitraffic.fi':'Fintraffic AIS'
    };
    const queueSource = s => {
        const q=s.queue;
        if (!q) return '';
        const feed=s.report || s.bulletin || [s.lineup,s.movements,s.regional].find(x=>x?.anchor!=null || x?.stock!=null) || (s.aisSource && s.radar);
        if (!feed) return '';
        const url=feed===s.report ? 'https://coal.mysteel.com/a/'+feed.ref+'.html' :
            feed===s.radar ? 'https://www.digitraffic.fi/en/marine-traffic/' : feed.url;
        const host=/^https:\/\/([a-z0-9.-]+)\//.exec(url||'')?.[1], name=QUEUE_HOSTS[host];
        if (!name) return '';
        const ago=stamp=>{
            const h=Math.floor((Date.now()-Date.parse(stamp))/3600000);
            return !(h>=0)?'':h<1?' (1시간 이내)':h<48?' ('+h+'시간 전)':' ('+Math.floor(h/24)+'일 전)';
        };
        const stamp=feed.observed || (feed===s.radar && feed.at);
        const when=stamp ? '자료 기준 <b>'+sourceTime(stamp)+'</b>'+ago(stamp) :
            feed.day ? '자료 기준일 <b>'+esc(feed.day)+'</b>' : '원문에 기준 시각 없음';
        const kept=q.latest && q.fixedAt && q.latest.count!==q.count ?
            '<br>기준 관측 '+esc(q.count)+'척은 '+sourceTime(q.fixedAt)+' 집계 · 최근 '+esc(q.latest.count)+'척' : '';
        return '<div class="rm-wx-src rm-queue-src"><span>척수 출처</span><a href="'+esc(url)+'" target="_blank" rel="noopener">'+name+' ↗</a>'+
            '<small>'+when+(queueObserved(s)?'':' · 과거 기록')+
            (feed.at && feed!==s.radar?'<br>'+(feed.fallback?'갱신 실패 · 이전 수집 ':'수집 ')+sourceTime(feed.at)+(stamp || feed.day?'':ago(feed.at)):'')+
            (feed===s.report?' · 원문 확인 후 반영':' · 매일 오전 갱신')+kept+'</small></div>';
    };
    const queuePanel = s => {
        const q=s.queue, g=queueGrade(s), live=queueObserved(s);
        const history=live ? (q.samples||[]).filter(x=>x[0]<=q.day && Number.isInteger(x[1])).slice(-10) : [];
        const observed=history.length>1 && history[history.length-1][0]===q.day;
        const count=live ? `<div class="rm-port-stats">${portMetric('기준 관측',q.count,'척')}${portMetric('90일 중앙값',q.base??'—',q.base!=null?'척':'')}${portMetric('비교 표본',q.n,'일')}</div>`:'';
        const why=g ? '' : observationReason(s);
        const today=new Date(Date.now()+32400000).toISOString().slice(0,10);
        const outlook=(q?.outlook||[]).filter(x=>g && x.issued===today);
        const windows=q?.auditWindows||[];
        const horizons=windows.map(x=>{
            const future=outlook.find(r=>r.h===x.h);
            const stage=future?esc(pressureNames[future.grade]):(x.blockers?.length?'검증 중':'예측 대기');
            const next=x.nextTarget ? shortDate(x.nextTarget)+' 대조' : x.late ? '미수신 '+esc(x.late)+'건' : '대조 완료';
            return `<div><b>${esc(x.h)}일 후</b><strong>${stage}</strong><span>${next}</span>
                <progress value="${Math.min(x.graded,30)}" max="30" aria-label="${esc(x.h)}일 후 검증 표본"></progress>
                <small>${esc(x.graded)} / 30건</small></div>`;
        }).join('');
        const activity=s.activity?.dailyBulk;
        const activityChart=!live && activity?.previous?.length===8 ?
            `<div class="rm-time-title">주간 건화물 기항 <small>IMF · ${esc(s.activity.end)} 종료</small></div>
            ${smallBars([...activity.previous].reverse().concat(activity.week),['-8주','-7주','-6주','-5주','-4주','-3주','-2주','-1주','최근'],'회')}
            <small>주별 기항 횟수 · 대기선 수는 별도 관측이 필요합니다.</small>`:'';
        return `<section class="rm-port-card">
            ${portHeading('혼잡도',live?esc(q.day)+' 기준':'등급 보류 사유')}
            <div class="rm-pressure-head">${pressureBadge(s)}<span>${g?esc(q.scope):esc(why)}</span></div>
            ${count}
            ${observed?`<div class="rm-time-title">최근 ${history.length}회 관측 <small>단위 · 척</small></div>
                ${smallBars(history.map(x=>x[1]),history.map(x=>shortDate(x[0])),'척')}`:''}
            ${g && q.cuts?`<div class="rm-cut-row">${[1,2,3,4,5].map(i=>'<span data-grade="'+i+'" class="rm-pressure'+(g===i?' rm-current':'')+'">'+pressureNames[i]+'</span>').join('')}</div>
                 <small>혼잡 ${esc(q.cuts[2])}척부터 · 심각 ${esc(q.cuts[3])}척부터</small>`:''}
            ${live && !g && q.n<30?`<progress value="${q.n}" max="30" aria-label="혼잡도 비교 표본"></progress><small>최소 ${30-q.n}일 추가 관측 필요</small>`:''}
            ${queueSource(s)}
            ${activityChart}
            ${horizons?`<div class="rm-audit-strip"><b>혼잡도 전망</b><div>${horizons}</div>
                <small>검증 표본은 기간별 최소 30건입니다. 항만별 조건은 아래 산정 근거에서 확인하세요.</small></div>`:''}
            </section>`;
    };
    const berthCard = visit => {
        const grouped = berthGroups(visit);
        if (!grouped.size) return '';
        return `<section class="rm-port-card">${portHeading('선박 크기별 실적','최근 168일 · Portnet')}
            ${Array.from(grouped,([size,{berths,visits:n}])=>{
                return `<b>${esc(size)} DWT</b><div class="rm-port-stats">${portMetric('실적 선석',berths.size,'개')}${portMetric('출항',n,'회')}${portMetric('일평균 출항',(n/168).toFixed(2),'회')}</div>`;
            }).join('')}
            <small>단일 선석 실적 4건 이상 · 구간별 선석 중복 가능</small></section>`;
    };
    const wxDetails = (p, seg) => {
        if (!wxEnabled(seg)) return '';
        const w = weather(p, seg);
        if (!w) return '<p class="rm-small rm-dim">이 지점의 접안 기상 자료가 없습니다.</p>';
        const { site, rows: available, now, t } = w;
        const rows = available.slice(0, 8 * 24);
        const groups = { 'Mineral Products':'광물류', 'Metals':'금속류', 'Vegetable Products':'식물성 제품', 'Chemical & Allied Industries':'화학제품', 'Wood & Wood Products':'목재류', 'Prepared Foodstuffs & Beverages':'식품·음료' };
        const products = (site.groups || []).map(g => groups[g] || g).map(esc).join(' · ');
        const evidence=evidenceDetail(site);
        const board=portBoard(w,products);
        const facts = `<div class="rm-wx rm-port-sources"><details><summary>운영 자료 및 산정 근거</summary>${queueDetail(site,evidence)}${evidence}${localReports(site)}${durbanAis(site.durbanSample)}${bulletinDetail(site.bulletin)}${lineupDetail(site.lineup)}${movementDetail(site,w)}${regionalDetail(site.regional)}${berthDetail(portSignals(site).visit)}${oldVisits(site)}${operations(site)}${portHistory(site)}${coalOutlook(site.report)}${coverageDetail(site)}${sourceDates(site)}</details></div>`;
        const dashboard=board+(seg==='weather'?portWatchHtml(portWatch(w)):'')+aisPanel(site)+queuePanel(site)+(seg==='weather'?portScore(p.portid):'')+berthCard(portSignals(site).visit);
        if (!now) return `${dashboard}<p class="rm-banner">${esc(site.name)} · 최신 기상 자료 부족으로 접안·하역 판단 보류</p>${facts}`;
        const [, , , , period, berth] = now;
        const soon = rows.slice(0, 24);
        const next = soon.findIndex((r, i) => i > 0 && r[5] !== berth);
        const local = site.lane === 'lane:RUS_PAC';
        const rule = t < Date.parse('2027-02-28T14:00Z') / 1000
            ? ['https://base.garant.ru/12185244/53f89421bbdaf741eb2d1ecc4ddb4c33/', '제70·107·109조']
            : ['https://base.garant.ru/414849072/', '제70·111·113조'];
        return `${dashboard}<div class="rm-wx rm-port-meteo">
            <div class="rm-wx-top"><b>접안·하역 상세 예보</b><span>${wxTime(t)} KST</span></div>
            ${site.fallback ? '<p class="rm-banner">갱신 실패 · 이전 예보 사용</p>' : ''}
            ${!period ? '<p class="rm-small">유효한 파주기 자료가 없습니다.</p>' : ''}
            ${localLimits(site, now)}
            <details data-rm-hourly><summary>현재 수치와 24시간 시간별 예보</summary>
            ${wxValues(now)}
            ${soon.map((r,i) => `<div class="rm-wx-link"><span>${wxTime(t+i*3600)}</span>${wxBadge(r[5])}${wxBadge(r[6])}</div><small>풍속 ${wxValue(r[0],'m/s')} · 파고 ${wxValue(r[4] ? r[3] : null,'m')}${r.length > 9 ? ' · 너울 ' + wxValue(r[9],'m') : ''}</small>`).join('')}</details>
            ${wxOutlook(rows, t, site)}
            ${wxContext(site,t)}
            ${next > 0 ? `<p class="rm-small">다음 접안 단계 변화　${wxTime(t + next * 3600)} ${wxBadge(soon[next][5])}</p>` : ''}
            ${wxSpell(soon, t, site)}
            <p class="rm-small">항만 인근 예보입니다. 실제 접안 허가·작업 중단 여부는 항만 당국과 터미널에 확인하세요.</p>
            <details><summary>판정 기준과 출처</summary>
            ${local ? `<p>보스토치니 일반 수역의 접안 풍속 14 m/s 초과 또는 시정 926 m 미만, 일반 하역 풍속 15 m/s 초과 예보는 각각 중단 위험으로 표시합니다. 특수 수역·부유식 크레인은 제외합니다. <a href="${rule[0]}" target="_blank" rel="noopener">항만 규정 ${rule[1]}</a></p>` : ''}
            <p>공통 추정 단계는 주의·어려움·중단 위험 순으로 풍속 8/11/17.2 m/s, 돌풍 12/17/24 m/s, 유의파고 1.25/2.5/4 m 이상 또는 시정 5/2/1 km 미만 중 가장 높은 단계입니다. 하역은 풍속과 돌풍만 평가합니다.</p>
            <p>파주기 10초 이상이면 파고 1 m부터 주의, 1.5 m부터 어려움입니다. 바람과 파도가 모두 주의 이상이면 최소 어려움입니다. 공통 단계는 자체 추정치입니다. 조류·조석·결빙·선박 제원·예선·선석 차폐는 반영하지 않습니다.</p>
            <p>예보 시작 ${wxTime(site.start)} KST · 항만에서 바람 격자까지 ${esc(site.air_grid?.[2])} km, 파랑 격자까지 ${esc(site.sea_grid?.[2])} km. <a href="https://open-meteo.com/" target="_blank" rel="noopener">Open-Meteo</a> 제공 NOAA GFS · ${site.waveModel==='meteofrance_wave' ? '<a href="https://doi.org/10.48670/moi-00017" target="_blank" rel="noopener">Météo-France MFWAM · Copernicus Marine</a> (대체 파랑 격자)' : 'ECMWF WAM'} 예보 가공 · <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a></p></details>
            </div>${facts}`;
    };

    // The full port list is written by the weekly PortWatch job; until it
    // exists the per-country top ports are all there is.
    const loadPorts = async () => {
        const top = await load(PORTS);
        if (top?.resource_ports) await load(top.resource_ports);
        // Depths are optional: asked for once, not on every country.
        await Promise.all([peek(WX) === undefined ? load(WX) : null, loadAll([MIX, LANES]), peek(LIMITS) === undefined ? load(LIMITS) : null, peek(SCORE) === undefined ? load(SCORE) : null, peek(CARGO_WX) === undefined ? load(CARGO_WX) : null, peek(TERMINALS) === undefined ? load(TERMINALS) : null]);
    };
    const portFile = () => (peek(PORTS)?.resource_ports && peek(peek(PORTS).resource_ports)) || peek(PORTS);
    const portsComplete = () => !!(peek(PORTS)?.resource_ports && peek(peek(PORTS).resource_ports));
    let portCache = { file: null, all: [] };
    const allPorts = () => {
        const file = portFile();
        if (file && portCache.file !== file) {
            portCache = { file, all: (file.countries || []).flatMap((c) => c.ports.filter((p) => p.coordinates).map((p) => ({ ...p, iso3: c.iso3 }))) };
        }
        return file ? portCache.all : [];
    };
    const portExport = (p, kinds) => kinds.reduce((s, k) => s + (p.year?.[k]?.export_t || 0), 0);
    // ---- what is loaded where, by commodity -------------------------------
    // bulk_trade_mix splits each country pair's reported tonnes over the loading and
    // unloading ports it knows, and bulk_lanes has the sea path of every such leg. So
    // every port drawn for a commodity has a tonnage of that commodity and lanes of its
    // own. The split is an estimate: no public record says which port a cargo used.
    // PortWatch counts ships, not cargoes, and cannot tell coal from iron ore; it is
    // used only where there is no such split (copper, nickel ...), and says so.
    const legCache = new Map(); // segment -> legs, dropped when either file changes
    let legFiles = null;
    const legsOf = (seg) => {
        const mix = peek(MIX);
        const L = peek(LANES);
        if (!mix || !L || !LANE_KO[seg]) return [];
        if (legFiles?.mix !== mix || legFiles?.L !== L) { legFiles = { mix, L, ports: new Map(L.ports.map((q) => [q.id, q])), lanes: new Map(L.lanes.map((l) => [l.key, l])) }; legCache.clear(); }
        if (!legCache.has(seg)) {
            const by = new Map();
            for (const p of mix.pairs) {
                if (p.segment !== seg || !(p.sea_t > 0)) continue;
                for (const x of p.mix?.length ? p.mix : [p]) {
                    const lane = legFiles.lanes.get(x.lane);
                    const from = legFiles.ports.get(x.from_port);
                    // Some legs name only the lane; its other end is the unloading port.
                    const to = legFiles.ports.get(x.to_port || (lane?.a === x.from_port ? lane?.b : lane?.a));
                    if (!lane || !from || !to) continue;
                    const key = `${x.from_port}>${x.lane}>${p.origin}>${p.destination}`;
                    const leg = by.get(key) || { key, lane, from, to, origin: p.origin, destination: p.destination, year: p.year, t: 0 };
                    leg.t += x.sea_t;
                    by.set(key, leg);
                }
            }
            legCache.set(seg, [...by.values()].sort((a, b) => b.t - a.t));
        }
        return legCache.get(seg);
    };
    const laneId = (p) => `lane:${p.id}`;
    /** Ports that load a segment (or any of several), largest first, with estimated tonnes. */
    const cargoPorts = (segs, iso) => {
        const by = new Map();
        for (const seg of segs) for (const g of legsOf(seg)) {
            if (iso && g.origin !== iso) continue;
            const p = by.get(g.from.id) || { portid: laneId(g.from), name: g.from.port_ko, iso3: g.from.iso3, coordinates: g.from.coordinates, rep: true, members: [...new Set(Object.values(g.from.portwatch || {}).flat())], cargo: [], _t: 0 };
            if (!p.cargo.includes(seg)) p.cargo.push(seg);
            p._t += g.t;
            by.set(g.from.id, p);
        }
        return [...by.values()].sort((a, b) => b._t - a._t);
    };
    const repPorts = () => cargoPorts(Object.keys(SEG_KO));
    /** Sea-borne exports of a segment per country, largest first, with the main buyer. */
    const exportRank = (seg) => {
        const by = new Map();
        for (const p of peek(MIX)?.pairs || []) {
            if (p.segment !== seg || !(p.sea_t > 0)) continue;
            const r = by.get(p.origin) || { iso: p.origin, t: 0, to: [], years: new Set() };
            r.t += p.sea_t;
            r.years.add(p.year);
            r.to.push(p);
            by.set(p.origin, r);
        }
        return [...by.values()].map((r) => ({ ...r, top: r.to.sort((a, b) => b.sea_t - a.sea_t)[0], ports: cargoPorts([seg], r.iso).length })).sort((a, b) => b.t - a.t);
    };
    const portsFor = (iso, commodity, seg) => {
        if (SEGMENTS[commodity]) return cargoPorts(seg ? [seg] : SEGMENTS[commodity], iso);
        const kinds = shipKinds(commodity);
        return allPorts().filter((p) => p.iso3 === iso && portExport(p, kinds) > 0).map((p) => ({ ...p, _t: portExport(p, kinds) })).sort((a, b) => b._t - a._t);
    };
    const findPort = (id) => allPorts().find((p) => p.portid === id) || repPorts().find((p) => p.portid === id);
    const LANDLOCKED = new Set('AFG AND ARM AUT AZE BDI BFA BLR BOL BTN BWA CAF CHE CZE ETH HUN KAZ KGZ LAO LIE LSO LUX MDA MKD MLI MNG MWI NER NPL PRY RWA SMR SRB SSD SVK SWZ TCD TJK TKM UGA UZB VAT XKX ZMB ZWE'.split(' '));
    const kmBetween = (a, b) => {
        const r = Math.PI / 180;
        const h = Math.sin((b[1] - a[1]) * r / 2) ** 2 + Math.cos(a[1] * r) * Math.cos(b[1] * r) * Math.sin((b[0] - a[0]) * r / 2) ** 2;
        return 12742 * Math.asin(Math.sqrt(h));
    };
    // PortWatch register sectors (HS sections).
    const INDUSTRY_KO = {
        'Mineral Products': '광물·연료', 'Vegetable Products': '곡물·식물성 생산품', 'Chemical & Allied Industries': '화학', 'Wood & Wood Products': '목재·펄프',
        Metals: '금속', 'Prepared Foodstuffs & Beverages': '가공식품·음료', 'Plastics, Rubber, Leather': '플라스틱·고무·가죽', 'Stone & Glass': '석재·유리',
        'Machinery & Electrical Equipment': '기계·전기', 'Textiles & Footwear': '섬유·신발', 'Vehicles & Equipment': '차량·운송장비',
    };
    const cargoLine = (p) => {
        const named = p.rep ? [] : [...new Set((peek(LIMITS)?.ports?.[p.portid]?.official || []).map((o) => o.cargo).filter(Boolean))].map((c) => CARGO_KO[c] || c);
        const l = p.rep ? p.cargo.map((s) => SEG_KO[s]) : (p.industries || []).map((x) => INDUSTRY_KO[x] || x);
        return `${named.length ? `<span class="rm-dim">전용 선석 ${named.map(esc).join(', ')}</span>` : ''}${l.length ? `<span class="rm-dim">${p.rep ? '취급 화물' : '주요 품목군'} ${l.map(esc).join(', ')}</span>` : ''}`;
    };
    // ---- ships: what calls, and what cannot get in ----------------------
    // Observed: PortWatch calls and tonnes per call, by ship type. The average
    // mixes ship sizes and part cargoes, so it names a size, not a fleet.
    const LIMITS = 'port_limits_v1.json';
    const TERMINALS = 'port_terminals_v1.json';
    const ALL_SHIPS = { ...SHIP_KO, general_cargo: '일반 화물선', roro: '로로선' };
    const SIZE = {
        dry_bulk: [[113000, '케이프사이즈급', '15~20만 DWT'], [64000, '파나막스급', '7~8.5만 DWT'], [42500, '수프라막스급', '5~6.5만 DWT'], [20000, '핸디사이즈급', '2.5~4만 DWT'], [0, '소형선급', '2.5만 DWT 미만']],
        // Under Aframax the tanker group also holds product, chemical and gas carriers.
        tanker: [[190000, 'VLCC급', '30만 DWT'], [104000, '수에즈막스급', '15만 DWT'], [60000, '아프라막스급', '8~12만 DWT']],
    };
    const perCall = (v) => (v?.calls ? (v.export_t + v.import_t) / v.calls : 0);
    const sizeOf = (type, avg) => (avg > 0 && SIZE[type]?.find(([min]) => avg >= min)) || null;
    const mainShip = (p, kinds = Object.keys(ALL_SHIPS)) => kinds.map((k) => [k, p.year?.[k]]).filter(([, v]) => v?.calls).sort((a, b) => (b[1].export_t + b[1].import_t) - (a[1].export_t + a[1].import_t))[0] || null;
    const shipLine = (p, kinds) => {
        const m = p.rep ? null : mainShip(p, kinds);
        if (!m) return '';
        const avg = perCall(m[1]);
        return `<span class="rm-dim">${ALL_SHIPS[m[0]]} ${fmt(m[1].calls)}회 · 회당 평균 ${tons(avg)}${sizeOf(m[0], avg) ? ` (${sizeOf(m[0], avg)[1]})` : ''}</span>`;
    };
    const shipsHtml = (p) => {
        const rows = Object.keys(ALL_SHIPS).map((k) => [k, p.year?.[k]]).filter(([, v]) => v?.calls).sort((a, b) => b[1].calls - a[1].calls);
        if (!rows.length) return '';
        const all = rows.reduce((s, [, v]) => s + v.calls, 0);
        return `<h4>들어오는 배 <span class="rm-tag">최근 1년 실적</span></h4><ul class="rm-dest">${rows.map(([k, v]) => {
            const avg = perCall(v);
            const z = sizeOf(k, avg);
            return `<li><span class="rm-dest-h"><b>${ALL_SHIPS[k]}</b><span>${fmt(v.calls)}회 · ${(v.calls / all * 100).toFixed(v.calls / all < 0.1 ? 1 : 0)}%</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, v.calls / rows[0][1].calls * 100).toFixed(1)}%"></i></span>
                <span class="rm-dim">${avg ? `회당 평균 ${tons(avg)}` : '화물 추정 없음'}${z ? ` · ${z[1]}(${z[2]})` : ''} · 수출 ${tons(v.export_t)} · 수입 ${tons(v.import_t)}</span></li>`;
        }).join('')}</ul><p class="rm-small rm-dim">크기는 입항 1회당 평균 화물로 본 등급입니다. 큰 배와 작은 배, 일부만 실은 배가 섞인 평균이라 개별 선박 크기가 아닙니다. 탱커에는 가스선이 섞여 있어 6만 톤 미만은 등급을 붙이지 않았습니다.</p>`;
    };

    // Limits. Two sources that must not be read alike:
    //  - port documents (13 ports): per berth, so a class gets in if any one
    //    berth takes its draft, deadweight, length and beam;
    //  - World Port Index: port-wide, partly old and at odds with itself. It
    //    gives a reference verdict only where its own figures agree and the
    //    link to the port is firm, and never against the ships that do call.
    const DEPTH_KO = { channel: '진입 수로', anchorage: '정박지', cargo_pier: '화물 부두', oil_terminal: '유조선 터미널', lng_terminal: 'LNG 터미널' };
    const CARGO_KO = { coal: '석탄', iron_ore: '철광석', grain: '곡물', lng: 'LNG', oil: '원유·석유제품', crude: '원유', products: '석유제품', ngl: '천연가스액(NGL)' };
    const BAND = 1.524; // depths marked `coded` are the shallow edge of a 5-foot band
    const DEEPEST = 23.2; // the last band has no lower edge
    const DOUBT = new Set(['wpi_contradiction', 'implausible_wpi_value', 'wpi_port_shared', 'wpi_vs_official']);
    let doubtCache = { file: null, ids: new Set() };
    const doubted = (file, id) => {
        if (doubtCache.file !== file) doubtCache = { file, ids: new Set((file.review || []).filter((r) => DOUBT.has(r.code)).map((r) => r.portid)) };
        return doubtCache.ids.has(id);
    };
    const ITEM = { max_draft: '흘수', depth: '수심', max_dwt: '재화중량', max_loa: '길이', max_beam: '폭' };
    const itemText = (k, v) => `${ITEM[k]} ${fmt(v)}${k === 'max_dwt' ? '톤' : 'm'}`;
    const berthsOf = (L) => {
        const by = new Map();
        for (const o of L.official || []) {
            if (o.waterway) continue;
            if (!by.has(o.terminal)) by.set(o.terminal, { name: o.terminal, ships: o.ships || null, cargo: o.cargo, scope: o.scope, as_of: o.as_of, url: o.url, tidal: false, v: {} });
            const b = by.get(o.terminal);
            b.v[o.item] = o.value;
            if (o.tidal) b.tidal = true;
        }
        return [...by.values()];
    };
    const misfit = (c, v) => {
        const out = [];
        const draft = v.max_draft ?? v.depth;
        if (draft && c.draft_m > draft) out.push(`흘수 ${fmt(c.draft_m)}m`);
        if (v.max_loa && c.loa_m > v.max_loa) out.push(`길이 ${fmt(c.loa_m)}m`);
        if (v.max_beam && c.beam_m > v.max_beam) out.push(`폭 ${fmt(c.beam_m)}m`);
        if (v.max_dwt && c.dwt > v.max_dwt) out.push(`재화중량 ${fmt(c.dwt)}톤`);
        return out;
    };
    const wpiLimit = (L, family) => {
        const d = L.depth_m || {};
        const key = family === 'tanker' ? (d.oil_terminal ? 'oil_terminal' : 'cargo_pier') : 'cargo_pier';
        const mv = L.max_vessel || {};
        let draft = mv.draft_m || null;
        if (!draft && d[key]) draft = L.coded?.includes(key) ? (d[key] >= DEEPEST ? null : d[key] + BAND) : d[key];
        const v = {};
        if (draft) v.max_draft = draft;
        if (mv.length_m) v.max_loa = mv.length_m;
        if (mv.beam_m) v.max_beam = mv.beam_m;
        return draft ? { v, draft, from: mv.draft_m ? `최대 흘수 ${fmt(mv.draft_m)}m` : `${DEPTH_KO[key]} 수심 ${fmt(d[key])}m${L.coded?.includes(key) ? ' 이상' : ''}` } : null;
    };
    /** Tankers may load at an offshore terminal whose limit is not the harbour's. */
    const offshoreLimit = (L) => {
        const mv = L.max_vessel_offshore || {};
        if (!mv.draft_m) return null;
        const v = { max_draft: mv.draft_m };
        if (mv.length_m) v.max_loa = mv.length_m;
        if (mv.beam_m) v.max_beam = mv.beam_m;
        return { v, draft: mv.draft_m, from: `해상 터미널 최대 흘수 ${fmt(mv.draft_m)}m` };
    };
    const FAMILY = { dry_bulk: 'dry', tanker: 'tanker' };
    /** { official, no:[{c,why}], ok:[c], basis } or null when no verdict is due. */
    const verdict = (file, p, L, family) => {
        const classes = (file.vessel_classes || []).filter((c) => c.family === family && c.draft_m).sort((a, b) => b.draft_m - a.draft_m);
        const berths = berthsOf(L).filter((b) => b.ships?.includes(family));
        const whole = berths.filter((b) => b.scope === 'port').map((b) => b.v);
        const each = berths.filter((b) => b.scope !== 'port' && (b.v.max_draft || b.v.depth));
        const caps = whole.some((v) => v.max_draft || v.depth);
        if (each.length || caps) {
            const rows = classes.map((c) => {
                const port = whole.flatMap((v) => misfit(c, v));
                const best = each.map((b) => misfit(c, b.v)).sort((a, b) => a.length - b.length)[0] || [];
                return { c, why: [...new Set([...port, ...best])] };
            });
            return { official: true, no: rows.filter((r) => r.why.length), ok: rows.filter((r) => !r.why.length).map((r) => r.c), tidal: berths.some((b) => b.tidal), basis: berths.some((b) => b.v.max_draft) ? '항만 공식 문서' : '항만 공식 문서의 부두 수심(흘수 한도는 적혀 있지 않음)' };
        }
        if (L.official?.length || doubted(file, p.portid) || !L.match || !(L.match.locode === true || L.match.manual || L.match.km <= 10)) return null;
        // A class gets in if either the harbour or the offshore terminal takes it.
        const lims = [wpiLimit(L, family), family === 'tanker' ? offshoreLimit(L) : null].filter(Boolean).sort((a, b) => b.draft - a.draft);
        if (!lims.length) return null;
        const rows = classes.map((c) => ({ c, why: lims.map((l) => misfit(c, l.v)).sort((a, b) => a.length - b.length)[0] }));
        return { official: false, no: rows.filter((r) => r.why.length), ok: rows.filter((r) => !r.why.length).map((r) => r.c), basis: lims.map((l) => l.from).join(' · ') };
    };
    // GEM coal and LNG terminals within a few km. Capacity is per phase and is
    // never added up; it is not the port's throughput or anyone's output.
    const TERM_CARGO = { coal: '석탄', lng: 'LNG' };
    const TERM_DIR = { export: '수출', import: '수입', domestic: '국내' };
    const TERM_STATUS = { operating: '가동', construction: '건설 중', proposed: '계획', mothballed: '가동 중단', idled: '가동 중단' };
    const TERM_UNIT = { 'Mt/y': '백만톤/년', mtpa: '백만톤/년', 'bcm/y': '십억㎥/년', 'bcf/d': '십억ft³/일', 'MMcf/d': '백만ft³/일', MMSCMD: '백만㎥/일', 't/h': '톤/시간' };
    const terminalsHtml = (p) => {
        const file = peek(TERMINALS);
        const list = file?.ports?.[p.portid];
        if (!list?.length) return '';
        const used = [...new Set(list.map((t) => t.source))].map((k) => file.sources[k]);
        return `<h4>석탄·LNG 터미널 <span class="rm-tag">${file.max_km}km 안</span></h4>
            ${list.map((t) => `<div class="rm-term"><b>${esc(t.name)}</b> <span class="rm-dim">${TERM_CARGO[t.cargo]} · ${fmt(t.km)}km${t.accuracy === 'approximate' ? ' · <span class="rm-warn">위치 근사</span>' : ''}</span>
                <table class="rm-metrics"><thead><tr><th>단계</th><th>상태</th><th>처리용량</th></tr></thead><tbody>${t.units.map((u) => `<tr><td>${esc(u.name === 'Expansion' ? '증설' : u.name || '본 시설')}${u.direction.length ? ` <span class="rm-dim">${u.direction.map((d) => TERM_DIR[d]).join('·')}</span>` : ''}${u.handles && u.handles !== 'Coal' ? '<br><span class="rm-dim">석탄 외 화물도 취급</span>' : ''}</td><td>${TERM_STATUS[u.status_raw] || esc(u.status_raw)}</td><td class="rm-num">${u.capacity ? `${fmt(u.capacity.value)} <em>${esc(TERM_UNIT[u.capacity.unit] || u.capacity.unit)}</em>` : '<span class="rm-dim">미확보</span>'}</td></tr>`).join('')}</tbody></table></div>`).join('')}
            <p class="rm-small rm-dim">처리할 수 있는 용량이며 실제 물량이나 생산량이 아닙니다. 단계별 용량은 더하지 않습니다. 가까운 터미널을 거리로 이은 것이라 이 항만 소속이라는 확인은 아닙니다. 출처 ${used.map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> ${esc(s.release)}`).join(', ')} · CC BY 4.0</p>`;
    };
    const limitsHtml = (p) => {
        const head = '<h4>수심과 선박 제한</h4>';
        const file = peek(LIMITS);
        const L = file?.ports?.[p.portid];
        if (!L) return `${head}<p class="rm-small rm-dim">이 항만의 수심과 선박 제한을 확보하지 못했습니다(제한이 없다는 뜻이 아님).</p>`;
        const mix = new Map((peek(MIX)?.classes || []).map((c) => [c.id, c]));
        const ko = (c) => mix.get(c.id)?.class_ko || c.id;
        const kv = (k, v) => `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>`;
        const out = [];
        for (const [type, family] of Object.entries(FAMILY)) {
            const v = p.year?.[type];
            if (!v || v.calls < 12) continue;
            const r = verdict(file, p, L, family);
            if (!r) continue;
            const avg = perCall(v);
            const cargo = (list) => list.map((c) => mix.get(c.id)?.cargo_t).filter(Boolean);
            // Largest cargo the limit allows; with no class inside it, well under the smallest class outside it.
            const room = cargo(r.ok).length ? Math.max(...cargo(r.ok)) : cargo(r.no.map((x) => x.c)).length ? Math.min(...cargo(r.no.map((x) => x.c))) * 0.7 : Infinity;
            const bigger = r.no.length && avg > room * 1.15;
            if (bigger && !r.official) {
                out.push(kv(SHIP_KO[type], `<span class="rm-warn">판단 보류</span> — 세계 항만 목록의 값(${esc(r.basis)})보다 큰 배가 실제로 들어옵니다(회당 평균 ${tons(avg)}).`));
                continue;
            }
            out.push(kv(SHIP_KO[type], `${r.no.length ? `만재로 들어가기 어려움: <b>${r.no.map((x) => `${ko(x.c)}(${x.why.join(', ')})`).join(', ')}</b><br>` : '비교한 선형은 모두 기준 안입니다.<br>'}${r.ok.length ? `기준 안에서 가장 큰 배: <b>${ko(r.ok[0])}</b>` : '비교한 선형 중 만재로 들어갈 수 있는 배가 없습니다.'}
                ${bigger ? `<br>실제 평균은 회당 ${tons(avg)}으로 더 큽니다. 큰 배가 짐을 덜 싣고 들어오는 것으로 볼 수 있습니다.` : ''}<br><span class="rm-dim">${r.official ? `근거 ${r.basis}${r.tidal ? ' · 만조 이용 조건 포함' : ''}` : `참고 판정 · 세계 항만 목록 ${esc(r.basis)}`}</span>`));
        }
        for (const r of file.review || []) if (r.portid === p.portid && r.code === 'official_condition' && r.reason_ko) out.push(`<p class="rm-small rm-warn">조건: ${esc(r.reason_ko)}</p>`);
        const berths = berthsOf(L);
        const ways = (L.official || []).filter((o) => o.waterway);
        if (berths.length || ways.length) {
            const row = (b) => `<tr><td>${esc(b.name)}${b.cargo ? `<br><b>${esc(CARGO_KO[b.cargo] || b.cargo)}</b>` : ''}</td><td>${Object.entries(b.v).map(([k, v]) => itemText(k, v)).join('<br>')}${b.tidal ? '<br><span class="rm-dim">만조 이용</span>' : ''}</td><td class="rm-dim">${esc(b.as_of || '')}${b.url ? `<br><a href="${esc(b.url)}" target="_blank" rel="noopener">원문</a>` : ''}</td></tr>`;
            out.push(`<table class="rm-metrics"><thead><tr><th>선석·취급 상품</th><th>한도</th><th>기준</th></tr></thead><tbody>${berths.map(row).join('')}${ways.map((o) => `<tr><td>${esc(o.terminal)}<br><span class="rm-dim">수로</span></td><td>${itemText(o.item, o.value)}</td><td class="rm-dim">${esc(o.as_of || '')}</td></tr>`).join('')}</tbody></table>`);
        }
        const d = Object.entries(DEPTH_KO).filter(([k]) => L.depth_m?.[k]);
        const mv = L.max_vessel || {};
        const m = [['length_m', '길이'], ['beam_m', '폭'], ['draft_m', '흘수']].filter(([k]) => mv[k]);
        const off = L.max_vessel_offshore || {};
        const mo = [['length_m', '길이'], ['beam_m', '폭'], ['draft_m', '흘수']].filter(([k]) => off[k]);
        const wpi = [d.length ? kv('수심', d.map(([k, t]) => `${t} ${fmt(L.depth_m[k])}m${L.coded?.includes(k) ? ' 이상' : ''}`).join('<br>')) : '', m.length ? kv('최대 선박', m.map(([k, t]) => `${t} ${fmt(mv[k])}m`).join(' · ')) : '', mo.length ? kv('해상 터미널 최대 선박', mo.map(([k, t]) => `${t} ${fmt(off[k])}m`).join(' · ')) : ''].join('');
        if (wpi) {
            const warn = doubted(file, p.portid) ? '<p class="rm-small rm-warn">이 항만은 목록의 값이 서로 맞지 않거나 항만 문서와 달라 판정에 쓰지 않았습니다.</p>' : '';
            out.push(berths.length ? `<details class="rm-table"><summary>세계 항만 목록 값</summary>${wpi}${warn}</details>` : wpi + warn);
        }
        if (L.wpi_parts?.length) {
            const depths = (e) => Object.entries(DEPTH_KO).filter(([k]) => e.depth_m?.[k]).map(([k, t]) => `${t} ${fmt(e.depth_m[k])}m${e.coded?.includes(k) ? ' 이상' : ''}`).join('<br>');
            out.push(L.wpi_parts.map((e) => kv(esc(e.wpi_name), depths(e) || '값 없음')).join('') + '<p class="rm-small rm-dim">세계 항만 목록이 이 항만을 여러 구역으로 나눠 적어 구역별로 보여줍니다. 구역마다 달라 선박 판정은 하지 않습니다.</p>');
        }
        const s = file.sources?.wpi;
        return `${head}${out.join('') || '<p class="rm-small rm-dim">출처에 수심이나 선박 제한 값이 없습니다.</p>'}
            <p class="rm-small rm-dim">선형별 대표 제원(만재)과 비교한 참고 자료입니다. 짐을 덜 싣거나 만조를 이용하면 더 큰 배도 들어갈 수 있습니다. 항해용으로 쓸 수 없습니다.${s ? ` 출처 <a href="${esc(s.terms_url || s.url)}" target="_blank" rel="noopener">NGA World Port Index</a> ${esc(s.release || '')}` : ''}</p>`;
    };
    const portsNote = () => (portsComplete() ? '' : ' 항만 자료가 나라마다 선종별 상위 3곳 정도라, 더 가까운 항만이 빠졌을 수 있습니다.');

    const nearestPortsHtml = (f, commodity, nameOf) => {
        const head = '<h4>가까운 수출 항만 <span class="rm-tag">직선거리</span></h4>';
        if (peek(PORTS) === undefined) return `${head}<p class="rm-small rm-dim">불러오는 중…</p>`;
        const L = f.location || {};
        if (!Number.isFinite(L.lon) || !f.geo_check) return `${head}<p class="rm-small rm-dim">시설 좌표가 없어 거리를 재지 않습니다.</p>`;
        const kinds = shipKinds(commodity);
        const own = portsFor(f.country_iso3, commodity);
        if (!own.length && !(LANDLOCKED.has(f.country_iso3) && portsComplete())) {
            return `${head}<p class="rm-small rm-dim">${LANDLOCKED.has(f.country_iso3) ? '바다가 없는 나라입니다. 이웃 나라 항만 목록이 아직 불완전해 표시하지 않습니다.' : SEGMENTS[commodity] ? '이 나라에서 이 품목이 배로 나가는 물량이 확인되지 않았습니다.' : '이 나라의 항만 자료를 확보하지 못했습니다(항만이 없다는 뜻이 아님).'}</p>`;
        }
        const pool = own.length ? own : SEGMENTS[commodity] ? cargoPorts(SEGMENTS[commodity]) : allPorts().filter((p) => portExport(p, kinds) > 0).map((p) => ({ ...p, _t: portExport(p, kinds) }));
        // A few hundred tonnes a year is a passing call, not an export port.
        const real = pool.filter((p) => p.rep || p._t >= 1e4);
        const near = (real.length ? real : pool).map((p) => ({ p, km: kmBetween([L.lon, L.lat], p.coordinates) })).sort((a, b) => a.km - b.km).slice(0, 3);
        if (!near.length) return `${head}<p class="rm-small rm-dim">항만 자료를 확보하지 못했습니다.</p>`;
        return `${head}${own.length ? '' : `<p class="rm-small">바다가 없는 나라라 다른 나라 항만에서 찾았습니다.</p>`}
            <table class="rm-metrics"><thead><tr><th>항만</th><th>거리</th><th>${SEGMENTS[commodity] ? '추정 선적량(연)' : '항만 전체 수출(연)'}</th></tr></thead><tbody>${near.map(({ p, km }) => `<tr><td><button type="button" class="rm-link" data-rm-port="${esc(p.portid)}">${esc(p.name)}</button>${own.length ? '' : ` <span class="rm-dim">${esc(nameOf(p.iso3))}</span>`}${shipLine(p, kinds) ? `<br>${shipLine(p, kinds)}` : ''}</td><td class="rm-num">${fmt(Math.round(km))} km</td><td class="rm-num">${tons(p._t)}${p.rep ? '' : ` <em>${kinds.map((k) => SHIP_KO[k]).join('·')}</em>`}</td></tr>`).join('')}</tbody></table>
            <p class="rm-small rm-dim">이 시설이 실제로 쓰는 항만은 출처에 없습니다. 거리순으로 보여줄 뿐이며, 연 수출 1만 톤 미만 항만은 뺐습니다.${L.setting === 'offshore' ? ' 해상 시설은 항만을 거치지 않고 배에 바로 싣기도 합니다.' : ''}${SEGMENTS[commodity] ? ' 이 품목을 싣는 것으로 추정되는 항만만 비교했습니다.' : portsNote()}</p>`;
    };

    /** Where a loading port's cargo goes, one block per commodity it loads. */
    const outboundHtml = (p, seg, nameOf) => {
        const order = [...p.cargo].sort((a, b) => (b === seg) - (a === seg));
        return order.map((s) => {
            const legs = legsOf(s).filter((g) => laneId(g.from) === p.portid);
            const by = {};
            for (const g of legs) by[g.destination] = (by[g.destination] || 0) + g.t;
            const rows = Object.entries(by).sort((a, b) => b[1] - a[1]);
            const total = rows.reduce((a, r) => a + r[1], 0);
            const list = `<ul class="rm-dest">${rows.slice(0, 8).map(([iso, t]) => `<li><span class="rm-dest-h"><b>${esc(nameOf(iso))}</b><span>${tons(t)} · ${(t / total * 100).toFixed(1)}%</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, t / rows[0][1] * 100).toFixed(1)}%"></i></span></li>`).join('')}</ul>`;
            return s === seg || order.length === 1 ? `<h4>${SEG_KO[s]} 행선지 <span class="rm-tag">추정 ${tons(total)}</span></h4>${list}` : `<details class="rm-refs"><summary>${SEG_KO[s]} 행선지 · 추정 ${tons(total)}</summary>${list}</details>`;
        }).join('') + `<p class="rm-small rm-dim">${LOAD_NOTE} 출처 UN Comtrade 가공</p>`;
    };
    const portHtml = (p, facilities, commodity, seg, nameOf = (x) => x) => {
        const real = p.rep ? allPorts().filter((q) => q.iso3 === p.iso3 && p.members.includes(q.name)) : [];
        const near = facilities.filter((f) => Number.isFinite(f.location?.lon) && f.geo_check)
            .map((f) => ({ f, km: kmBetween([f.location.lon, f.location.lat], p.coordinates) })).sort((a, b) => a.km - b.km).slice(0, 10);
        return `<div class="rm-detail"><p class="rm-type"><i class="rm-dot rm-dot-port"></i>항만</p><h3>${esc(p.name)}</h3>
            ${portGlance(p, nameOf)}
            ${!p.rep && weather(p, 'weather') ? `<details class="rm-refs"><summary>날씨·혼잡도 자세히</summary>${wxDetails(p, 'weather')}</details>` : wxDetails(p, seg || commodity)}
            ${p.industries?.length ? `<div class="rm-kv"><span>주요 취급 품목군</span><span>${p.industries.map((x) => esc(INDUSTRY_KO[x] || x)).join(', ')}<br><span class="rm-dim">교역 비중 상위 순, 수출입 합산</span></span></div>` : ''}
            ${p.rep ? `${outboundHtml(p, seg, nameOf)}${p.members.length ? `<div class="rm-kv"><span>묶인 항만</span><span>${p.members.map(esc).join(', ')}</span></div>` : ''}
            ${real.map((q) => `<details class="rm-refs"><summary>${esc(q.name)} 입항 선박·시설·수심</summary>${shipsHtml(q)}${terminalsHtml(q)}${limitsHtml(q)}<p class="rm-small rm-dim">배의 흘수로 추정한 항만 전체 물량입니다. 출처 IMF PortWatch</p></details>`).join('')}`
            : `<p class="rm-small rm-dim">최근 1년, 배의 흘수로 추정한 항만 전체 물량입니다. 선택한 품목의 수출량이 아닙니다. 출처 IMF PortWatch · ${esc(String(portFile()?.generated_at || '').slice(0, 10))}</p>${shipsHtml(p)}${terminalsHtml(p)}${limitsHtml(p)}`}
            <h4>가까운 시설 <span class="rm-tag">직선거리</span></h4>
            ${near.length ? `<ul class="rm-facs">${near.map(({ f, km }) => `<li><button type="button" class="rm-fac" data-rm-fac="${esc(f.id)}"><span class="rm-fac-main"><span class="rm-fac-name">${esc(f.name)}</span><span class="rm-fac-sub">${fmt(Math.round(km))} km${f.operator ? ` · ${esc(f.operator)}` : ''}</span></span></button></li>`).join('')}</ul>` : '<p class="rm-small rm-dim">이 품목의 시설이 없습니다.</p>'}
            <p class="rm-small rm-dim">가깝다는 뜻이며, 이 항만으로 수출한다는 확인은 아닙니다.</p></div>`;
    };

    // Partner codes are UN M49; Comtrade uses its own for a few.
    const M49 = { 842: 'US', 699: 'IN', 757: 'CH', 579: 'NO', 251: 'FR', 490: 'TW' };
    let koNames = null;
    try { koNames = new Intl.DisplayNames(['ko'], { type: 'region' }); } catch (_) { /* old browser */ }
    const partnerName = (code) => {
        if (code === '490') return '기타 아시아(대만 포함)';
        try {
            const a2 = M49[code] || new Intl.Locale(Intl.getCanonicalLocales(`und-${String(code).padStart(3, '0')}`)[0]).region;
            return /^[A-Z]{2}$/.test(a2) ? koNames.of(a2) : `코드 ${code}`;
        } catch (_) { return `코드 ${code}`; }
    };
    const bilateralEntries = (iso, commodity) => {
        const idx = peek(`${BILATERAL}index.json`);
        return (HS[commodity] || []).map(([hs, ko]) => {
            const e = (idx?.entries || []).filter((x) => x.reporter_iso3 === iso && x.hs === hs && x.flows.includes('X') && x.frequency === 'M').sort((a, b) => (a.period < b.period ? 1 : -1))[0];
            return e ? { hs, ko, period: e.period, path: BILATERAL + e.path } : null;
        }).filter(Boolean);
    };

    const loadTrade = async (iso, commodity) => {
        await Promise.all([loadPorts(), SEGMENTS[commodity] ? loadAll([MIX, LANES]) : null, HS[commodity] ? load(`${BILATERAL}index.json`) : null]);
        await loadAll(bilateralEntries(iso, commodity).map((e) => e.path));
    };
    const tradeReady = (commodity) => peek(PORTS) !== undefined && (!SEGMENTS[commodity] || (peek(MIX) !== undefined && peek(LANES) !== undefined)) && (!HS[commodity] || peek(`${BILATERAL}index.json`) !== undefined);

    const pairsFor = (iso, seg) => (peek(MIX)?.pairs || []).filter((p) => p.origin === iso && p.segment === seg).sort((a, b) => b.t - a.t);
    const segmentsFor = (iso, commodity) => (SEGMENTS[commodity] || []).filter((s) => pairsFor(iso, s).length);
    const unwrap = (path) => {
        let off = 0;
        return path.map(([x, y], i) => {
            if (i) { const d = x - path[i - 1][0]; if (d > 180) off -= 360; else if (d < -180) off += 360; }
            return [x + off, y];
        });
    };
    /** Sea lanes of a segment: of the world, one country, one loading port, or one strait. */
    const lanesOut = (seg, { iso, port, strait, limit = 40 } = {}) => {
        const by = new Map();
        for (const g of legsOf(seg)) {
            if ((iso && g.origin !== iso) || (port && laneId(g.from) !== port) || (strait && !(g.lane.corridors || []).includes(strait))) continue;
            const key = `${g.from.id}>${g.lane.key}`;
            const x = by.get(key);
            if (x) x.t += g.t; else by.set(key, { ...g, t: g.t });
        }
        const top = [...by.values()].sort((a, b) => b.t - a.t).slice(0, limit);
        const max = Math.max(1, top[0]?.t || 0);
        return top.map((g) => ({ path: unwrap(g.lane.a === g.from.id ? g.lane.path : g.lane.path.slice().reverse()), from: g.from, to: g.to, corridors: g.lane.corridors || [], w: (iso || port ? 1.2 : 0.7) + 5 * Math.sqrt(g.t / max),
            pair: { segment: seg, origin: g.origin, destination: g.destination, year: g.year, sea_t: g.t, distance_nm: g.lane.distance_nm } }));
    };
    const lanesFor = (iso, seg, port) => (seg ? lanesOut(seg, { iso, port, limit: port ? 25 : 30 }) : []);
    const corridorKo = (id) => peek(LANES)?.corridors?.find((c) => c.id === id)?.name_ko || id;

    // ---- one port at a glance: weather, queue, cargo, lanes ---------------
    // Which representative port of the lane model a PortWatch port belongs to, where the
    // model names it or its own harbour. A port that is not here has no lane data.
    const LANE_NODE = {
        port154: 'CHN_TJ', port1297: 'CHN_TJ', port1266: 'CHN_TS', port1195: 'CHN_TS', port1069: 'CHN_QD', port1070: 'CHN_QD', port1105: 'CHN_RZ', port632: 'CHN_RZ',
        port644: 'CHN_LYG', port824: 'CHN', port1426: 'CHN_ZJ', port339: 'CHN_ZJ', port1188: 'CHN_YZ', port1253: 'CHN_YZ', port133: 'CHN_LN', port273: 'CHN_LN',
        port2401: 'CHN_GZ', port2112: 'CHN_GZ', port1404: 'CHN_FJ', port432: 'KOR', port915: 'KOR_POH', port1067: 'KOR_DJN', port494: 'KOR_INC', port1309: 'KOR_DHE',
        port608: 'KOR_KUN', port1338: 'KOR_ULS', port846: 'JPN_OIT', port364: 'JPN_SET', port752: 'JPN_SET', port578: 'JPN', port548: 'JPN_KSM', port883: 'IND_E',
        port1367: 'IND_VIZ', port599: 'IND_KRI', port534: 'IND_KRI', port540: 'IND_MUN', port1114: 'NLD', port779: 'RUS_MUR', port959: 'AUS_KEM', port391: 'AUS_KWI',
        port311: 'ZAF_DUR', port1160: 'BRA_SAN', port885: 'BRA_PNG', port1104: 'BRA_RIG', port1350: 'CAN_W', port1021: 'CAN_PRR', port1075: 'CAN_QUE', port812: 'USA_NOLA',
        port1108: 'ARG', port1048: 'ARG_BBL', port1077: 'ARG_BBL', port868: 'SWE_BAL',
    };
    // The container list marks its own representative ports with `rep`, so the id decides.
    const isNode = (p) => p.portid.startsWith('lane:');
    const laneNode = (p) => {
        const nodes = peek(LANES)?.ports || [];
        if (isNode(p)) return nodes.find((n) => laneId(n) === p.portid) || null;
        const known = allPorts().find((q) => q.portid === p.portid);
        return nodes.find((n) => n.id === LANE_NODE[p.portid])
            || nodes.find((n) => known && n.iso3 === known.iso3 && Object.values(n.portwatch || {}).flat().includes(known.name)) || null;
    };
    const TANKER = ['crude', 'products', 'lng', 'lpg'];
    /** What the lanes of a shared representative port can be for this one: coal leaves the
     *  Baltic node from Ust-Luga and oil from Primorsk. */
    const laneSegs = (p, node) => {
        const all = Object.keys(LANE_KO);
        if (isNode(p)) return all;
        const name = allPorts().find((q) => q.portid === p.portid)?.name;
        const kinds = Object.entries(node.portwatch || {}).filter(([, names]) => names.includes(name)).map(([k]) => k);
        return kinds.length ? all.filter((s) => kinds.includes(TANKER.includes(s) ? 'tanker' : 'dry_bulk')) : all;
    };
    /** Sea lanes of one port, both ways, largest first. */
    const portLanes = (p, limit = 24) => {
        const node = p && laneNode(p);
        if (!node) return [];
        const rows = laneSegs(p, node).flatMap((seg) => legsOf(seg).filter((g) => g.from.id === node.id || g.to.id === node.id).map((g) => ({ ...g, seg, out: g.from.id === node.id })));
        rows.sort((a, b) => b.t - a.t);
        const max = Math.max(1, rows[0]?.t || 0);
        return rows.slice(0, limit).map((g) => ({ path: unwrap(g.lane.path), out: g.out, from: g.from, to: g.to, corridors: g.lane.corridors || [], w: 1.2 + 5 * Math.sqrt(g.t / max), ko: LANE_KO[g.seg],
            pair: { segment: g.seg, origin: g.origin, destination: g.destination, year: g.year, sea_t: g.t, distance_nm: g.lane.distance_nm } }));
    };
    const portSites = (p) => {
        const file = peek(WX);
        if (file?.schema !== 'port_weather_v1') return [];
        if (!isNode(p)) return file.ports[p.portid] ? [file.ports[p.portid]] : [];
        const own = allPorts().filter((q) => q.iso3 === p.iso3 && p.members.includes(q.name)).map((q) => file.ports[q.portid]);
        const same = Object.entries(LANE_NODE).filter(([, node]) => `lane:${node}` === p.portid).map(([id]) => file.ports[id]);
        return [...new Set([...own, ...same, ...Object.values(file.ports).filter((s) => s.lane === p.portid)])].filter(Boolean);
    };
    const CARGO_WX = 'cargo_weather_v1.json';
    const cargoWeatherNode = (p) => {
        const file = peek(CARGO_WX);
        const node = file?.schema === 'cargo_weather_v1' && laneNode(p);
        const site = node && file.ports[laneId(node)];
        const at = site ? wxHour() - site.start / 3600 : -1;
        return at >= 0 && at < 30 && site.hours[at]?.[0] != null ? { name: node.port_ko, row: site.hours[at] } : null;
    };
    const glanceWeather = (p, site) => {
        if (site) {
            const { rows, now, t } = siteWeather(site);
            if (now?.[5] != null) {
                const worst = [1, 2, 3, 4, 5, 6, 7].map((day) => ({ day, level: wxDay(rows, t, day)?.level })).filter((x) => x.level != null).sort((a, b) => b.level - a.level || a.day - b.day)[0];
                return `${wxBadge(now[5])} 바람 ${wxValue(now[0], 'm/s')} · 파고 ${wxValue(now[4] ? now[3] : null, 'm')}${now[5] && wxReasons(now, site) ? `<small>이유 · ${wxReasons(now, site)}</small>` : ''}${worst ? `<small>${worst.level ? `7일 안 가장 나쁜 날 ${esc(wxDate(t, worst.day))} · ${wxLevel(worst.level)}` : '7일 동안 영향 낮음'}</small>` : ''}`;
            }
        }
        // A loading port of the lane model is asked at its representative point; a port in it says so.
        const own = window.ResourceMonitorContainers?.weather?.(p)?.rows?.[0];
        const node = !own && cargoWeatherNode(p);
        const values = own || node?.row;
        if (values) return `바람 ${wxValue(values[0], 'm/s')} · 파고 ${Number.isFinite(values[4]) ? wxValue(values[4], 'm') : '없음'}<small>${node ? `「${esc(node.name)}」 앞바다 예보 · ` : ''}접안 기준이 확인되지 않아 단계는 매기지 않습니다.</small>`;
        return site ? '<span class="rm-dim">지금 예보를 받지 못했습니다.</span>' : '<span class="rm-dim">이 항만은 아직 날씨를 수집하지 않습니다.</span>';
    };
    const glanceQueue = (site) => {
        if (!site) return '<span class="rm-dim">공개된 대기·정박 자료를 확보하지 못했습니다.</span>';
        const q = site.queue;
        if (queueGrade(site)) return `${pressureBadge(site)} ${esc(q.count)}척<small>${esc(q.scope.split(' · ').pop())} · 90일 중앙값 ${esc(q.base)}척 · ${esc(q.day)}</small>`;
        const note = regionalNote(site.regional);
        return `${note ? `${note}<small>등급 없음 · ${esc(observationReason(site))}</small>` : `<span class="rm-dim">등급 없음 · ${esc(observationReason(site))}</span>`}`;
    };
    /** What the port handles: the register's sectors, and tonnes by ship type over a year. */
    const glanceCargo = (p) => {
        const own = isNode(p) ? allPorts().filter((q) => q.iso3 === p.iso3 && p.members.includes(q.name)) : allPorts().filter((q) => q.portid === p.portid);
        const goods = [...new Set(own.flatMap((q) => q.industries || []))].slice(0, 3).map((x) => INDUSTRY_KO[x] || x);
        const by = Object.keys(ALL_SHIPS).map((k) => {
            const sum = (f) => own.reduce((s, q) => s + (q.year?.[k]?.[f] || 0), 0);
            return { k, in: sum('import_t'), out: sum('export_t') };
        }).map((x) => ({ ...x, t: x.in + x.out })).filter((x) => x.t > 0).sort((a, b) => b.t - a.t);
        const all = by.reduce((s, x) => s + x.t, 0);
        const way = (x) => (x.in > 2 * x.out ? '수입 위주' : x.out > 2 * x.in ? '수출 위주' : '수출입 비슷');
        const lanes = isNode(p) ? p.cargo.map((s) => SEG_KO[s]) : [];
        const head = lanes.length ? `${lanes.map(esc).join(', ')} 선적` : goods.map(esc).join(', ');
        if (!head && !by.length) return '<span class="rm-dim">취급 화물 자료 없음</span>';
        return `${head || '품목군 자료 없음'}${by.length ? `<small>최근 1년 물량 · ${by.slice(0, 3).filter((x) => x.t >= all / 100).map((x) => `${ALL_SHIPS[x.k]} ${(x.t / all * 100).toFixed(0)}%(${way(x)})`).join(', ')}</small>` : ''}`;
    };
    const glanceLanes = (p, nameOf) => {
        const node = laneNode(p);
        const rows = portLanes(p, 400);
        if (!rows.length) return '<span class="rm-dim">항로 자료 없음</span>';
        const line = (out) => {
            const by = new Map();
            for (const g of rows) if (g.out === out) { const k = `${nameOf(out ? g.pair.destination : g.pair.origin)} ${g.ko}`; by.set(k, (by.get(k) || 0) + g.pair.sea_t); }
            const top = [...by].sort((a, b) => b[1] - a[1]).slice(0, 3);
            return top.length ? `<span><i class="rm-sw" style="background:rgb(${LANE_COLORS[out ? 'out' : 'in'].join(',')})"></i>${out ? '나가는' : '들어오는'} 화물 · ${top.map(([k, t]) => `${esc(k)} ${tons(t)}`).join(', ')}</span>` : '';
        };
        return `<span class="rm-glance-lanes">${line(false)}${line(true)}</span><small>${isNode(p) ? '' : `대표 항만 「${esc(node.port_ko)}」 기준 · `}나라 사이 교역 통계를 항만별로 나눈 추정(연간)</small>`;
    };
    const LANE_COLORS = { out: [56, 148, 245], in: [250, 190, 60] };
    const portGlance = (p, nameOf = (x) => x, { lanes = true, title = '', bulk = true } = {}) => {
        // The levels and the queue are those of bulk terminals: a container berth gets values only.
        const sites = bulk ? portSites(p) : [];
        const many = sites.length > 1;
        const ready = peek(PORTS) !== undefined && peek(LANES) !== undefined && peek(MIX) !== undefined;
        const wait = '<span class="rm-dim">불러오는 중…</span>';
        const row = (k, v) => `<div class="rm-glance-row"><span>${k}</span><div>${v}</div></div>`;
        const each = (f) => (sites.length ? sites : [null]).map((s) => `<div>${many ? `<b>${esc(s.name)}</b> ` : ''}${f(s)}</div>`).join('');
        return `<section class="rm-wx rm-port-card rm-glance">${title ? portHeading(esc(title), '한눈에 보기') : ''}
            ${row('날씨', each((s) => glanceWeather(p, s)))}${row('혼잡도', bulk ? each(glanceQueue) : '<span class="rm-dim">컨테이너선 대기 자료 없음</span>')}${row('주요 화물', ready ? glanceCargo(p) : wait)}${lanes ? row('항로', ready ? glanceLanes(p, nameOf) : wait) : ''}</section>`;
    };

    const LOAD_NOTE = '나라 사이 교역량(공식 통계)을 선적항 비율로 나눈 추정이며 항만이 발표한 실적이 아닙니다.';
    const exportsHtml = (iso, commodity, seg, nameOf) => {
        if (!tradeReady(commodity)) return '<p class="rm-small rm-dim">수출 자료를 불러오는 중…</p>';
        const segs = segmentsFor(iso, commodity);
        const out = [];
        if (segs.length > 1) out.push(`<div class="ec-filters rm-types" role="group" aria-label="수출 품목">${segs.map((s) => `<button type="button" class="ec-filter${s === seg ? ' is-on' : ''}" data-rm-segment="${s}">${SEG_KO[s]}</button>`).join('')}</div>`);
        if (seg && segs.includes(seg)) {
            const list = pairsFor(iso, seg);
            const total = list.reduce((s, p) => s + p.t, 0);
            const top = list.slice(0, 12);
            const lanes = lanesFor(iso, seg);
            const byDest = new Map(lanes.slice().reverse().map((l) => [l.pair.destination, l])); // the largest leg wins
            const hidden = (peek(MIX).hidden_exports || []).find((h) => h.segment === seg && h.reporter === iso);
            out.push(`<section class="rm-sec"><h4>수출 상대국 · ${SEG_KO[seg]} <span class="rm-tag">연간 물동량</span></h4>
                <p class="rm-small">확인된 상대국 ${list.length}곳 합계 <b>${tons(total)}</b></p>
                <ul class="rm-dest">${top.map((p) => {
                    const l = byDest.get(p.destination);
                    const via = l ? l.corridors.map(corridorKo).join(', ') : '';
                    return `<li><span class="rm-dest-h"><b>${esc(nameOf(p.destination))}</b><span>${tons(p.t)} · ${(p.t / total * 100).toFixed(1)}%</span></span>
                        <span class="rm-dest-bar"><i style="width:${Math.max(1, p.t / list[0].t * 100).toFixed(1)}%"></i></span>
                        <span class="rm-dim">${p.year}년 ${p.basis === 'origin_exports' ? '수출국 신고' : '수입국 신고'}${p.distance_nm && l ? ` · 약 ${fmt(p.distance_nm)}해리` : ''}${via ? ` · ${esc(via)}` : ''}${p.sea_t > 0 ? '' : ` · 해상 아님${p.sea_note_ko ? `(${esc(p.sea_note_ko)})` : ''}`}</span></li>`;
                }).join('')}</ul>
                <p class="rm-small rm-dim">${lanes.length ? '지도의 항로는 나라 사이 교역량을 선적항과 하역항 비율로 나눠 계산한 추정이며 실제 운항 기록이 아닙니다. 선 굵기는 물동량입니다.' : '바다로 나가는 물량이 확인되지 않아 항로는 그리지 않았습니다.'}
                ${hidden ? ` 수출국이 상대국을 밝히지 않은 물량 ${tons(hidden.t)}이 따로 있습니다.` : ''} 출처 UN Comtrade</p></section>`);
        } else if (SEGMENTS[commodity]) {
            out.push('<section class="rm-sec"><h4>수출 상대국</h4><p class="rm-small rm-dim">이 나라의 상대국별 수출 물동량을 확보하지 못했습니다(미확보 · 0이 아님).</p></section>');
        }
        for (const e of bilateralEntries(iso, commodity)) {
            const rows = (peek(e.path)?.flows?.X?.rows || []).filter((r) => r.partner !== '0' && r.metrics.net_weight_kg >= 1000).sort((a, b) => b.metrics.net_weight_kg - a.metrics.net_weight_kg);
            if (!rows.length) continue;
            const m = rows[0].metrics.net_weight_kg;
            out.push(`<section class="rm-sec"><h4>수출 상대국 · ${e.ko} <span class="rm-tag">${e.period.slice(0, 4)}-${e.period.slice(4)} 한 달</span></h4>
                <ul class="rm-dest">${rows.slice(0, 8).map((r) => `<li><span class="rm-dest-h"><b>${esc(partnerName(r.partner))}</b><span>${tons(r.metrics.net_weight_kg / 1000)}</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, r.metrics.net_weight_kg / m * 100).toFixed(1)}%"></i></span></li>`).join('')}</ul>
                <p class="rm-small rm-dim">HS ${e.hs} 총중량이며 금속 함량이 아닙니다. 한 달 자료라 연간으로 늘려 읽지 마세요. 출처 UN Comtrade</p></section>`);
        }
        if (!SEGMENTS[commodity] && !bilateralEntries(iso, commodity).length) out.push('<section class="rm-sec"><h4>수출 상대국</h4><p class="rm-small rm-dim">이 나라·품목의 상대국별 수출 자료를 확보하지 못했습니다(미확보 · 0이 아님).</p></section>');
        const known = !!SEGMENTS[commodity];
        const ports = portsFor(iso, commodity, seg);
        const kinds = shipKinds(commodity);
        const max = Math.max(1, ports[0]?._t || 0);
        out.push(`<section class="rm-sec"><h4>${known ? `${SEG_KO[seg] || ''} 선적 항만` : '수출 항만'} <span class="rm-tag">${known ? '추정 선적량' : `${kinds.map((k) => SHIP_KO[k]).join('·')} 기준`}</span></h4>
            ${ports.length ? `<ul class="rm-dest">${ports.slice(0, 15).map((p) => `<li><span class="rm-dest-h"><button type="button" class="rm-link" data-rm-port="${esc(p.portid)}">${esc(p.name)}</button><span>${tons(p._t)}</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, p._t / max * 100).toFixed(1)}%"></i></span>${known ? '' : `${shipLine(p, kinds)}${cargoLine(p)}`}</li>`).join('')}</ul>
            <p class="rm-small rm-dim">${known ? `${LOAD_NOTE} 항만을 누르면 그 항만에서 나가는 항로만 남습니다. 출처 UN Comtrade 가공` : `최근 1년 항만 전체 수출 추정량입니다. 다른 화물도 들어 있어 이 품목의 수출량이 아닙니다. 어느 항만에서 이 품목을 싣는지 자료가 없어 항로도 그리지 않습니다.${portsNote()} 출처 IMF PortWatch`}</p>`
            : `<p class="rm-small rm-dim">${known ? '이 나라에서 배로 나가는 물량이 확인되지 않았습니다(0이라는 뜻이 아님).' : '이 나라의 항만 자료를 확보하지 못했습니다(항만이 없다는 뜻이 아님).'}</p>`}</section>`);
        return out.join('');
    };

    // ---- cargo reported for a port by commodity --------------------------
    // USACE counts loaded and unloaded short tons per port and commodity. This is
    // the port's own cargo, unlike PortWatch's whole-port estimate above it.
    const FLOW_KO = { export: '수출', import: '수입', domestic_out: '국내 반출', domestic_in: '국내 반입' };
    const USACE_KO = {
        'Coal & Lignite': '석탄·갈탄', 'Coal Coke': '코크스', 'Crude Petroleum': '원유', Gasoline: '휘발유', Kerosene: '등유·항공유', 'Distillate Fuel Oil': '경유·난방유',
        'Residual Fuel Oil': '중유', 'Naphtha & Solvents': '나프타·용제', 'Petroleum Coke': '석유 코크스', 'Hydrocarbon & Petrol Gases, Liquefied and Gaseous': 'LNG·LPG 등 가스',
        'Iron Ore': '철광석', 'Copper Ore': '구리 광석', 'Aluminum Ore': '보크사이트 등 알루미늄 광석', 'Manganese Ore': '망간 광석', 'Pig Iron': '선철', 'I&S Primary Forms': '철강 반제품',
        'I&S Plates & Sheets': '강판', 'I&S Bars & Shapes': '봉강·형강', 'I&S Pipe & Tube': '강관', 'Primary I&S NEC': '기타 1차 철강', Copper: '구리 금속', Aluminum: '알루미늄 금속',
    };
    const shortTons = (v) => `${v >= 1e4 ? `${(v / 1e4).toLocaleString('ko-KR', { maximumFractionDigits: v >= 1e6 ? 0 : 1 })}만` : fmt(v)} 쇼트톤`;
    const cargoFits = (c, commodity) => (commodity === 'oil_gas' ? c.related === 'oil' || c.related === 'gas' : c.related === commodity);
    const CARGO_NOTE = '미국 육군공병단 항만별 화물 통계(2023년). 1쇼트톤 = 0.907톤. 통과 화물은 뺐습니다. PortWatch 추정치와 기간·정의가 달라 비교하거나 더하지 않습니다.';
    const HELD_KO = { license_pending: '자료는 있으나 이용 조건을 확인하지 못해 싣지 않았습니다', source_unavailable: '공식 자료 사이트가 자동 접속을 막아 확보하지 못했습니다', no_ports_in_source: '출처에 항만이 없습니다' };
    const portCargoHtml = (manifest, p) => {
        const doc = supply(manifest, 'port_cargo');
        if (!doc || !(p.iso3 in doc.coverage)) return '';
        const head = '<div class="rm-detail"><h4>품목별 물량 <span class="rm-tag">이 항만</span></h4>';
        const item = doc.ports[p.portid];
        if (!item) {
            const held = doc.held.find((h) => h.portid === p.portid)?.reason || (p.iso3 === 'USA' ? null : doc.coverage[p.iso3]);
            return `${head}<p class="rm-small rm-dim">${HELD_KO[held] || '이 항만과 같은 단위의 품목별 통계를 찾지 못했습니다'}(0이 아님).</p></div>`;
        }
        const table = (a) => {
            const by = new Map();
            for (const c of item.cargo) if (c.area === a.code) by.set(c.cargo_raw, { ...by.get(c.cargo_raw), [c.flow]: c.value });
            const rows = [...by].sort((x, y) => Math.max(...Object.values(y[1])) - Math.max(...Object.values(x[1])));
            return `${item.areas.length > 1 ? `<p class="rm-small"><b>${esc(a.name)}</b></p>` : ''}${rows.length ? `<table class="rm-metrics"><tbody>${rows.map(([k, v]) => `<tr><td>${esc(USACE_KO[k] || k)}</td><td>${Object.keys(FLOW_KO).filter((f) => v[f]).map((f) => `${FLOW_KO[f]} <b>${shortTons(v[f])}</b>`).join('<br>')}</td></tr>`).join('')}</tbody></table>` : '<p class="rm-small rm-dim">이 통계에 에너지·광물 화물 기록이 없습니다.</p>'}`;
        };
        return `${head}${item.areas.map(table).join('')}<p class="rm-small rm-dim">${CARGO_NOTE}</p></div>`;
    };
    /** Export tab: which ports load the selected commodity. */
    const portCargoListHtml = (manifest, iso, commodity) => {
        const doc = supply(manifest, 'port_cargo');
        if (!doc || !(iso in doc.coverage) || iso === 'GRL') return '';
        const wrap = (b) => `<section class="rm-sec"><h4>항만별 품목 물량 <span class="rm-tag">품목 실적</span></h4>${b}</section>`;
        if (doc.coverage[iso] !== 'ok') return wrap(`<p class="rm-small rm-dim">${HELD_KO[doc.coverage[iso]]}(0이 아님).</p>`);
        const labels = new Map();
        for (const [pid, p] of Object.entries(doc.ports)) for (const c of p.cargo) {
            if (c.flow !== 'export' && c.flow !== 'domestic_out') continue;
            if (!cargoFits(c, commodity)) continue;
            if (!labels.has(c.cargo_raw)) labels.set(c.cargo_raw, []);
            labels.get(c.cargo_raw).push({ pid, name: p.areas.find((a) => a.code === c.area).name, ...c });
        }
        if (!labels.size) return wrap('<p class="rm-small rm-dim">이 품목으로 분류된 화물이 통계에 없습니다.</p>');
        const sum = (l) => l.reduce((n, c) => Math.max(n, c.value), 0);
        return wrap([...labels].sort((a, b) => sum(b[1]) - sum(a[1])).map(([k, l], i) => {
            const top = l.filter((c) => c.value >= 1000).sort((a, b) => b.value - a.value).slice(0, 10);
            return top.length ? `<details class="rm-refs"${i ? '' : ' open'}><summary>${esc(USACE_KO[k] || k)}</summary><ul class="rm-dest">${top.map((c) => `<li><span class="rm-dest-h"><button type="button" class="rm-link" data-rm-port="${esc(c.pid)}">${esc(c.name)}</button><span>${FLOW_KO[c.flow]} ${shortTons(c.value)}</span></span><span class="rm-dest-bar"><i style="width:${Math.max(1, c.value / top[0].value * 100).toFixed(1)}%"></i></span></li>`).join('')}</ul></details>` : '';
        }).join('') + `<p class="rm-small rm-dim">${CARGO_NOTE}</p>`);
    };

    window.ResourceMonitorDetail = {
        portCargoHtml, portCargoListHtml, hasDomestic: (iso, commodity) => domesticSeries(iso, commodity).length > 0,
        weather, portWatch, wxSummary, wxDetails, wxPorts, wxTip, wxEnabled, wxLegend, wxColor, wxHour, reloadWeather,
        portGlance, portLanes, LANE_COLORS, loadPorts, loadTrade, portFile, allPorts, cargoPorts, exportRank, lanesOut, portsFor, findPort, portsReady: () => peek(PORTS) !== undefined && peek(LANES) !== undefined && peek(MIX) !== undefined, nearestPortsHtml, portHtml, exportsHtml, segmentsFor, lanesFor, _verdict: (p, family) => { const f = peek(LIMITS); const L = f?.ports?.[p.portid]; return L ? verdict(f, p, L, family) : null; }, tons, SEG_KO, SHIP_KO, shipKinds,
        load, loadAll, peek, pathsFor, supply, regionsOf, isEnergy,
        nationalMonthlyHtml, compareHtml, rigLabel, monthlySeries, tableHtml,
        wellSets, wellsReady, wellRows, wellClass, wellZoom, wellHtml, WELL_CLASS,
        STAGE_KO, stagesOf, areasFor, outlinesFor, refPoints, projectsHtml, areasHtml, AREA_KIND,
        historyHtml, registryHtml, facilitySeriesHtml, thaiGroupSeries,
        onChartMove, clearHover, resetCharts: () => charts.clear(),
    };
})();
