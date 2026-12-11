/* Steel desk: the cards a steel trading house needs on the steel screens
 * (원자재 › 철강, 2026-12-10).
 *
 * Four cards, all built from data the dashboard already has -- nothing here
 * is a price assessment or a hand-typed figure:
 *
 *  1. 통관 단가     USD per tonne = declared customs value ÷ net weight, per
 *                  exporter, from the same Comtrade routes the map draws
 *                  (data.js fetchComtradeArcs). Values mix FOB (exporter
 *                  reports) and CIF (importer mirrors), grades are not
 *                  separated, so it is a level, not a quote -- the card says so.
 *  2. 조달·판로 검색  pick a country and a quantity: who sold this product into
 *                  it and at what unit value (구매처), or where it sold to and
 *                  at what unit value (판로). Third-country deals are just a
 *                  different country in the same box.
 *  3. 통상규제       US anti-dumping cases from the curated catalogue the tariff
 *                  simulator uses (policy-simulator/antidumping-catalog.mjs --
 *                  official notices only), plus the trade-remedy headlines the
 *                  report pipeline filed under this product.
 *  4. 수요·시황 보고서 official reports and news the pipeline filed under the
 *                  product and under 철강 종합 (worldsteel, demand, output).
 *
 * Different products are never added together, and a product's tonnes are
 * added across its own HS lines only (all of them are steel by weight).
 */
(() => {
    const KEYS = ['steel', 'steel_hrc', 'steel_crc', 'steel_coated', 'steel_plate', 'steel_long',
        'steel_pipe', 'steel_stainless', 'steel_semi', 'steel_scrap'];
    const isSteel = (key) => KEYS.includes(key);
    // HS 72 as a whole mixes pig iron, ferro-alloys and scrap: one USD/t over
    // all of it would mean nothing, so the hub skips the unit-value cards.
    const hasUnitValue = (key) => isSteel(key) && key !== 'steel';

    // Curated US AD cases (policy-simulator catalogue) that cover a product.
    // The catalogue's scope text decides what is in a case, not this map; the
    // map only says which case to show on which screen.
    const AD_CASES = {
        steel: ['A-580-883', 'A-580-897'],
        steel_hrc: ['A-580-883'],
        steel_plate: ['A-580-883'],
        steel_pipe: ['A-580-897'],
    };
    const AD_IMPORTER = 'USA';
    const AD_EXPORTER = 'South Korea';
    const CATALOG_URL = '/policy-simulator/antidumping-catalog.mjs';
    const SIMULATOR_URL = '/policy/us/simulator';

    // Trade-remedy wording in the languages the steel feeds publish in.
    const REMEDY_RE = /anti-?dumping|countervailing|safeguard|section\s*232|tariff[- ]rate quota|import quota|quotas?\b|\bCBAM\b|carbon border|trade remed|\bduty\b|\bduties\b|tariffs?\b|반덤핑|상계관세|세이프가드|긴급수입제한|관세|쿼터|할당|탄소국경|反倾销|反补贴|保障措施|关税|反ダンピング|セーフガード/i;

    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const num = (v, digits = 0) => (typeof v === 'number' && Number.isFinite(v)
        ? v.toLocaleString('ko-KR', { maximumFractionDigits: digits, minimumFractionDigits: digits }) : '—');
    const usdM = (usd) => (usd >= 1e9 ? `$${num(usd / 1e9, 1)}B` : `$${num(usd / 1e6, usd >= 1e8 ? 0 : 1)}M`);
    const tonnes = (t) => (t >= 1e6 ? `${num(t / 1e6, 2)}백만 t` : t >= 1e3 ? `${num(t / 1e3, 0)}천 t` : `${num(t, 0)} t`);
    const ko = (name) => (typeof resolveCountry === 'function' ? resolveCountry(name)?.label : null) || name;

    // ---- pure helpers (tested in tests/comtrade/steel.test.mjs) ----------

    /** A route's tonnes, summed over the product's own HS lines; null when any
     *  line left its weight blank (a partial weight is never a total). */
    function routeTonnes(arc) {
        if (!arc || arc.weightPartial) return null;
        const kg = Object.values(arc.weightByHs || {}).reduce((a, b) => a + (Number(b) || 0), 0);
        return kg > 0 ? kg / 1000 : null;
    }

    /** name -> totals for one side of the routes. Unit value only counts the
     *  routes that carry a weight, in both the dollars and the tonnes. */
    function aggregate(arcs, side) {
        const out = new Map();
        for (const a of arcs || []) {
            const name = side === 'source' ? a.sourceName : a.targetName;
            if (!name) continue;
            const row = out.get(name) || { name, usd: 0, usdWeighed: 0, t: 0, routes: 0 };
            const t = routeTonnes(a);
            row.usd += a.usdValue || 0;
            row.routes += 1;
            if (t) { row.t += t; row.usdWeighed += a.usdValue || 0; }
            out.set(name, row);
        }
        for (const row of out.values()) row.unit = row.t > 0 ? row.usdWeighed / row.t : null;
        return [...out.values()];
    }

    function worldUnit(arcs) {
        let usd = 0, t = 0;
        for (const a of arcs || []) {
            const w = routeTonnes(a);
            if (w) { usd += a.usdValue || 0; t += w; }
        }
        return t > 0 ? { usd, t, unit: usd / t } : null;
    }

    /** Suppliers into `importer`, cheapest unit value first. */
    function rankSuppliers(arcs, importer, { qty = 0, minT = 0 } = {}) {
        const rows = aggregate((arcs || []).filter((a) => a.targetName === importer), 'source')
            .filter((r) => r.unit && r.t >= minT)
            .sort((a, b) => a.unit - b.unit || b.t - a.t);
        return rows.map((r, i) => ({ ...r, rank: i + 1, estimate: qty > 0 ? qty * r.unit : null }));
    }

    /** Markets for `exporter`, best realised unit value first. */
    function rankMarkets(arcs, exporter, { qty = 0, minT = 0 } = {}) {
        const rows = aggregate((arcs || []).filter((a) => a.sourceName === exporter), 'target')
            .filter((r) => r.unit && r.t >= minT)
            .sort((a, b) => b.unit - a.unit || b.t - a.t);
        return rows.map((r, i) => ({ ...r, rank: i + 1, estimate: qty > 0 ? qty * r.unit : null }));
    }

    /** The catalogue case's current deposit (latest final with an effective
     *  date) and anything newer that is only preliminary. */
    function caseStatus(caseRow) {
        const segs = caseRow?.segments || [];
        const finals = segs.filter((s) => s.stage === 'final' && s.cash_deposit_effective)
            .sort((a, b) => String(b.cash_deposit_effective).localeCompare(String(a.cash_deposit_effective)));
        const current = finals[0] || null;
        const pending = segs.filter((s) => s.stage === 'preliminary'
            && (!current || String(s.por_end) > String(current.por_end)));
        return { current, pending };
    }

    const isRemedy = (item) => REMEDY_RE.test(`${item?.title?.original || ''} ${item?.title?.ko || ''}`);

    // ---- data -----------------------------------------------------------

    let catalogPending;
    const loadCatalog = () => (catalogPending ||= import(CATALOG_URL)
        .then((m) => m.AD_CATALOG || null)
        .catch(() => { catalogPending = null; return null; }));

    const reportCache = new Map();
    function loadReports(key) {
        if (!reportCache.has(key)) {
            reportCache.set(key, fetch(`/api/commodity-reports?commodity=${encodeURIComponent(key)}&limit=60`)
                .then((r) => (r.ok ? r.json() : null))
                .then((doc) => (Array.isArray(doc?.items) ? doc.items : []))
                .catch(() => { reportCache.delete(key); return []; }));
        }
        return reportCache.get(key);
    }

    const jsonCache = new Map();
    const loadJson = (name) => {
        if (!jsonCache.has(name)) {
            jsonCache.set(name, fetch(`/public/data/${name}`, { cache: 'no-cache' })
                .then((r) => (r.ok ? r.json() : null)).catch(() => { jsonCache.delete(name); return null; }));
        }
        return jsonCache.get(name);
    };
    const loadMeasures = () => loadJson('steel_trade_measures_v1.json');
    const loadOutput = () => loadJson('steel_output_v1.json');
    const loadCn = () => loadJson('steel_cn_v1.json');
    const loadHealth = () => loadJson('steel_health_v1.json');
    const loadAssoc = () => loadJson('steel_assoc_v1.json');
    const loadStainless = () => loadJson('steel_stainless_v1.json');

    /** "수집 12/15" per source, orange when the collector has gone stale. */
    async function freshness(ids) {
        const h = await loadHealth();
        const parts = ids.map((id) => {
            const v = h?.sources?.[id];
            if (!v) return '';
            const day = v.last_success ? `${Number(v.last_success.slice(5, 7))}/${Number(v.last_success.slice(8, 10))}` : '없음';
            const short = v.label.replace(/\s*\(.*\)$/, '');
            return v.stale ? `<span style="color:#fdba74" title="${esc(v.last_error || '')}">${esc(short)} 마지막 수집 ${day} · 수집 중단</span>`
                : `${esc(short)} ${day}`;
        }).filter(Boolean);
        return parts.length ? `<p class="st-note">수집: ${parts.join(' · ')}</p>` : '';
    }

    /** US AD/CVD cases (Federal Register) for a product; the hub sees them all. */
    function casesFor(doc, key, { inForce = true } = {}) {
        return (doc?.cases || []).filter((c) => (key === 'steel' || c.key === key) && (!inForce || c.in_force !== false));
    }

    /** Duty types in force on exporter -> USA for this product, e.g. "AD/CVD". */
    function usDutyOn(doc, key, exporter) {
        const duties = new Set();
        for (const c of casesFor(doc, key)) if (c.country === exporter && (c.jurisdiction || 'US') === 'US') c.duty.split('/').forEach((d) => duties.add(d));
        return [...duties].sort().join('/');
    }

    // ---- styles -----------------------------------------------------------

    if (typeof document !== 'undefined' && !document.querySelector('style[data-steel-style]')) {
        const css = document.createElement('style');
        css.dataset.steelStyle = '1';
        css.textContent = `
            [data-steel-desk] { display: grid; gap: 10px; margin: 10px 0; overflow-wrap: anywhere; }
            [data-steel-desk] .st-card { border: 1px solid #334155; border-radius: 8px; background: #111827; padding: 10px; color: #e2e8f0; font-size: 12px; }
            [data-steel-desk] .st-card > summary { cursor: pointer; color: #bae6fd; font-weight: 700; font-size: 13px; }
            [data-steel-desk] .st-head { color: #bae6fd; font-weight: 700; font-size: 13px; margin: 0 0 6px; }
            [data-steel-desk] .st-note { color: #94a3b8; font-size: 11px; line-height: 1.45; margin: 4px 0; }
            [data-steel-desk] .st-line { display: flex; justify-content: space-between; gap: 8px; padding: 4px 0; border-top: 1px solid rgba(255,255,255,.06); }
            [data-steel-desk] .st-line b { color: #f8fafc; }
            [data-steel-desk] .st-big { font-size: 18px; font-weight: 700; color: #f8fafc; }
            [data-steel-desk] form { display: grid; gap: 6px; margin-top: 6px; }
            [data-steel-desk] .st-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; }
            [data-steel-desk] .st-row3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
            [data-steel-desk] label { display: grid; gap: 2px; color: #cbd5e1; font-size: 11px; }
            [data-steel-desk] input, [data-steel-desk] select { width: 100%; box-sizing: border-box; background: #0b1220; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 5px 6px; font-size: 12px; }
            [data-steel-desk] .st-modes { display: flex; gap: 10px; flex-wrap: wrap; border: 0; padding: 0; margin: 0; }
            [data-steel-desk] .st-modes label { display: inline-flex; gap: 4px; align-items: center; font-size: 12px; }
            [data-steel-desk] .st-modes input { width: auto; }
            [data-steel-desk] button[type=submit] { background: #0369a1; color: #fff; border: 0; border-radius: 6px; padding: 7px; font-weight: 700; cursor: pointer; }
            [data-steel-desk] table { width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 11.5px; }
            [data-steel-desk] th, [data-steel-desk] td { padding: 4px 3px; text-align: right; border-top: 1px solid rgba(255,255,255,.06); }
            [data-steel-desk] th:nth-child(2), [data-steel-desk] td:nth-child(2) { text-align: left; }
            [data-steel-desk] th { color: #94a3b8; font-weight: 600; }
            [data-steel-desk] tr.st-best td { color: #86efac; font-weight: 700; }
            [data-steel-desk] .st-flag { display: inline-block; margin-left: 4px; padding: 0 4px; border-radius: 4px; background: #7c2d12; color: #fed7aa; font-size: 10px; font-weight: 700; }
            [data-steel-desk] .st-case { border-top: 1px solid rgba(255,255,255,.08); padding-top: 6px; margin-top: 6px; }
            [data-steel-desk] a { color: #7dd3fc; }
            [data-steel-desk] ul.st-reports { list-style: none; margin: 0; padding: 0; }
            [data-steel-desk] .st-tablewrap { overflow-x: auto; }
            [data-steel-desk] td, [data-steel-desk] th { white-space: nowrap; }
            [data-steel-desk] td.st-wrap, [data-steel-desk] th.st-wrap { white-space: normal; text-align: left; }
            [data-steel-desk] table.st-dense { font-size: 10.5px; table-layout: auto; }
            [data-steel-desk] .st-card { max-width: 100%; box-sizing: border-box; min-width: 0; }
            [data-steel-desk] { min-width: 0; max-width: 100%; }
            [data-steel-desk] table.st-dense td, [data-steel-desk] table.st-dense th { padding: 4px 2px; }`;
        document.head.appendChild(css);
    }

    // ---- cards ------------------------------------------------------------

    function unitCard(key, arcs, focus) {
        const world = worldUnit(arcs);
        if (!world) {
            return `<div class="st-card"><p class="st-head">통관 단가 (USD/t)</p>
                <p class="st-note">이 품목의 노선에 순중량 신고가 없어 단가를 계산하지 않았습니다.</p></div>`;
        }
        const side = focus ? null : 'source';
        let rows;
        let title;
        if (focus) {
            const out = aggregate(arcs.filter((a) => a.sourceName === focus), 'target').filter((r) => r.unit);
            const inn = aggregate(arcs.filter((a) => a.targetName === focus), 'source').filter((r) => r.unit);
            const line = (r) => `<div class="st-line"><span>${esc(ko(r.name))} <span class="st-note">${tonnes(r.t)}</span></span><span><b>$${num(r.unit)}</b>/t</span></div>`;
            const top = (list) => list.sort((a, b) => b.t - a.t).slice(0, 5).map(line).join('');
            return `<div class="st-card"><p class="st-head">${esc(ko(focus))} 통관 단가 (USD/t)</p>
                ${out.length ? `<p class="st-note">수출 상대국별 · 물량 상위 5</p>${top(out)}` : ''}
                ${inn.length ? `<p class="st-note">수입 공급국별 · 물량 상위 5</p>${top(inn)}` : ''}
                ${out.length || inn.length ? '' : '<p class="st-note">이 나라 노선에는 순중량 신고가 없습니다.</p>'}
                <p class="st-note">세계 평균 $${num(world.unit)}/t · 신고 금액 ÷ 순중량 · 수출국 신고(FOB)와 수입국 신고(CIF)가 섞이고 강종·규격 차이를 반영하지 않습니다.</p></div>`;
        }
        rows = aggregate(arcs, side).filter((r) => r.unit).sort((a, b) => b.t - a.t).slice(0, 8);
        title = '주요 수출국 통관 단가 (USD/t)';
        return `<div class="st-card"><p class="st-head">${title}</p>
            <div class="st-line"><span>세계 평균 <span class="st-note">${tonnes(world.t)} · ${usdM(world.usd)}</span></span><span class="st-big">$${num(world.unit)}<span class="st-note">/t</span></span></div>
            ${rows.map((r) => `<div class="st-line"><span>${esc(ko(r.name))} <span class="st-note">${tonnes(r.t)}</span></span><span><b>$${num(r.unit)}</b>/t <span class="st-note">${r.unit >= world.unit ? '+' : ''}${num((r.unit / world.unit - 1) * 100, 0)}%</span></span></div>`).join('')}
            <p class="st-note">신고 금액 ÷ 순중량, 같은 연도 노선만. 수출국 신고(FOB)와 수입국 신고(CIF)가 섞이고 강종·규격·두께 차이를 반영하지 않아 오퍼 가격이 아닙니다. 국가 간 수준 비교와 추세 확인용입니다.</p></div>`;
    }

    function searchCard(key, arcs) {
        const names = [...new Set(arcs.flatMap((a) => [a.sourceName, a.targetName]))]
            .sort((a, b) => ko(a).localeCompare(ko(b), 'ko'));
        const dflt = names.includes('South Korea') ? 'South Korea' : names[0];
        const opts = names.map((n) => `<option value="${esc(n)}"${n === dflt ? ' selected' : ''}>${esc(ko(n))}</option>`).join('');
        return `<details class="st-card" open data-steel-search>
            <summary>조달·판로 빠른 검색</summary>
            <form>
                <fieldset class="st-modes">
                    <label><input type="radio" name="st-mode" value="buy" checked> 구매처 찾기 (이 나라로 들여오기)</label>
                    <label><input type="radio" name="st-mode" value="sell"> 판로 찾기 (이 나라에서 내보내기)</label>
                </fieldset>
                <div class="st-row">
                    <label>기준국 <select name="country">${opts}</select></label>
                    <label>물량 (t) <input name="qty" type="number" min="0" step="100" value="10000"></label>
                </div>
                <div class="st-row">
                    <label>최소 거래 실적 (t) <input name="min" type="number" min="0" step="100" value="1000"></label>
                    <label>표시 개수 <select name="top"><option>5</option><option selected>10</option><option>20</option></select></label>
                </div>
                <button type="submit">검색</button>
            </form>
            <div data-steel-result></div>
            <p class="st-note">삼국간 거래는 기준국을 도착국(구매처 찾기)이나 출발국(판로 찾기)으로 바꾸면 됩니다. 단가는 해당 노선의 통관 단가이고 운임·관세·품질 차이는 넣지 않았습니다.</p>
        </details>`;
    }

    function resultHtml(key, arcs, form, measures = null) {
        const mode = form.querySelector('input[name=st-mode]:checked')?.value || 'buy';
        const f = form.elements;
        const country = f.namedItem('country').value;
        const qty = Math.max(0, Number(f.namedItem('qty').value) || 0);
        const minT = Math.max(0, Number(f.namedItem('min').value) || 0);
        const top = Number(f.namedItem('top').value) || 10;
        const rows = (mode === 'buy' ? rankSuppliers : rankMarkets)(arcs, country, { qty, minT }).slice(0, top);
        if (!rows.length) {
            return `<p class="st-note">${esc(ko(country))}${mode === 'buy' ? '로 들어온' : '에서 나간'} 노선 중 최소 실적 ${num(minT)} t 이상이고 순중량이 신고된 것이 없습니다. 최소 실적을 낮춰 보세요.</p>`;
        }
        const flagged = (name) => {
            const exporter = mode === 'buy' ? name : country;
            const importer = mode === 'buy' ? country : name;
            if (importer !== AD_IMPORTER) return '';
            const duty = measures ? usDutyOn(measures, key, exporter)
                : ((AD_CASES[key] || []).length && exporter === AD_EXPORTER ? 'AD' : '');
            return duty ? `<span class="st-flag" title="미국 ${duty} 부과·조사 대상 (Federal Register 공고) · 아래 통상규제 표 참고">${duty}</span>` : '';
        };
        const best = mode === 'buy' ? '최저 단가' : '최고 단가';
        return `<p class="st-note">${esc(ko(country))} ${mode === 'buy' ? '구매처' : '판로'} · ${best} 순 · 초록 = 1위</p>
            <div class="st-tablewrap"><table>
                <thead><tr><th>#</th><th>${mode === 'buy' ? '공급국' : '도착국'}</th><th>실적</th><th>단가</th><th>${qty ? `${num(qty)} t 환산` : '금액'}</th></tr></thead>
                <tbody>${rows.map((r) => `<tr class="${r.rank === 1 ? 'st-best' : ''}">
                    <td>${r.rank}</td><td>${esc(ko(r.name))}${flagged(r.name)}</td><td>${tonnes(r.t)}</td>
                    <td>$${num(r.unit)}</td><td>${r.estimate != null ? usdM(r.estimate) : usdM(r.usd)}</td></tr>`).join('')}</tbody>
            </table></div>`;
    }

    function wireSearch(slot, key, arcs) {
        const form = slot.querySelector('[data-steel-search] form');
        const out = slot.querySelector('[data-steel-result]');
        if (!form || !out) return;
        let measures = null;
        const run = () => { out.innerHTML = resultHtml(key, arcs, form, measures); };
        form.addEventListener('submit', (e) => { e.preventDefault(); run(); });
        form.addEventListener('change', run);
        run();
        loadMeasures().then((doc) => { if (doc && slot.isConnected) { measures = doc; run(); } });
    }

    async function worldRemedyCard(key) {
        const doc = await loadMeasures();
        if (!doc) return '<div class="st-card"><p class="st-head">세계 통상규제 표</p><p class="st-note">통상규제 표를 아직 만들지 못했습니다 (수집기 주 1회 갱신).</p></div>';
        const active = casesFor(doc, key);
        const revoked = casesFor(doc, key, { inForce: false }).length - active.length;
        // A product screen's cases mostly share one product name; it goes in
        // the row's tooltip there and only gets its own column on the hub.
        const hub = key === 'steel';
        const day = (d) => `${d.slice(2, 4)}.${d.slice(5, 7)}.${d.slice(8, 10)}`;
        const history = (c) => [c.product_en, ...(c.notices || []).map((n) => `${n.date} ${n.stage_ko}`)].join('\n');
        const row = (c) => `<tr title="${esc(history(c))}"><td class="st-wrap">${esc(ko(c.country))}</td>${hub ? `<td class="st-wrap">${esc(c.product_en)}</td>` : ''}<td>${({ EU: 'EU', KR: '한국' })[c.jurisdiction] || 'USA'} ${c.duty === 'REVIEW' ? '재심' : esc(c.duty)}</td>
            <td class="st-wrap">${esc(c.latest.stage_ko)}</td><td><a href="${esc(c.latest.url)}" target="_blank" rel="noopener noreferrer">${day(c.latest.date)}</a></td></tr>`;
        const table = (list) => `<div class="st-tablewrap"><table class="st-dense"><thead><tr><th class="st-wrap">원산지</th>${hub ? '<th class="st-wrap">품목</th>' : ''}<th>조치</th><th class="st-wrap">최근 단계</th><th>공고일</th></tr></thead>
            <tbody>${list.map(row).join('')}</tbody></table></div>`;
        const byCountry = {};
        for (const c of active) byCountry[c.country] = (byCountry[c.country] || 0) + 1;
        const top = Object.entries(byCountry).sort((a, b) => b[1] - a[1]).slice(0, 8)
            .map(([c, n]) => `${esc(ko(c))} ${n}`).join(' · ');
        const measures = (doc.measures || []).filter((m) => (m.keys || []).includes(key));
        const portals = doc.portals || [];
        const fresh = await freshness(['us_fr', 'eu_tron', 'kr_ktc']);
        return `<div class="st-card"><p class="st-head">세계 통상규제 표</p>${fresh}
            <p class="st-note">미국 상무부 반덤핑(AD)·상계관세(CVD) — Federal Register 공고 ${num(doc.notice_count)}건에서 정리${doc.eu_source?.case_count ? ` · EU 진행 중 조사 ${doc.eu_source.case_count}건 (TRON, SG = 세이프가드)` : ''}${doc.kr_source?.case_count ? ` · 한국 무역위원회 ${doc.kr_source.case_count}건` : ''} · ${esc(String(doc.generated_at || '').slice(0, 10))} 기준</p>
            ${active.length ? `<p class="st-note">진행·부과 중 ${active.length}건${revoked ? ` (철회 ${revoked}건 제외)` : ''} · 원산지별: ${top}</p>
                ${table(active.slice(0, 10))}
                ${active.length > 10 ? `<details><summary class="st-note" style="cursor:pointer">나머지 ${active.length - 10}건 보기</summary>${table(active.slice(10))}</details>` : ''}`
                : '<p class="st-note">이 품목으로 분류된 미국 사건 공고가 없습니다.</p>'}
            <p class="st-note">세율은 업체·재심 기간마다 달라 싣지 않았습니다. 공고일을 누르면 원문이 열립니다.</p>
            ${measures.length ? `<p class="st-head" style="margin-top:8px">품목 전반에 걸린 제도</p>
                ${measures.map((m) => `<div class="st-line" style="display:block"><b>${esc(m.jurisdiction)} · ${esc(m.name)}</b>
                    <div class="st-note">${esc(m.what_ko)} <a href="${esc(m.url)}" target="_blank" rel="noopener noreferrer">원문</a></div></div>`).join('')}` : ''}
            <details style="margin-top:6px"><summary class="st-note" style="cursor:pointer">나라별 공식 조회처 (EU·한국·영국·캐나다·호주·베트남·WTO)</summary>
                ${portals.map((p) => `<div class="st-line"><span>${esc(p.jurisdiction)}</span><span><a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">${esc(p.body)}</a></span></div>`).join('')}
            </details></div>`;
    }

    function spark(values, wide = false) {
        const v = values.filter((x) => typeof x === 'number');
        if (v.length < 3) return '';
        const w = wide ? 300 : 36, h = wide ? 40 : 16, lo = Math.min(...v), hi = Math.max(...v), span = hi - lo || 1;
        const pts = v.map((x, i) => `${(i / (v.length - 1) * w).toFixed(1)},${(h - 2 - (x - lo) / span * (h - 4)).toFixed(1)}`).join(' ');
        return `<svg viewBox="0 0 ${w} ${h}" width="${wide ? '100%' : w}" height="${h}" preserveAspectRatio="none" aria-hidden="true" style="vertical-align:middle;display:${wide ? 'block' : 'inline'}"><polyline points="${pts}" fill="none" stroke="#7dd3fc" stroke-width="1.3" vector-effect="non-scaling-stroke"/></svg>`;
    }

    /** name -> monthly Mt oldest first, from every release that lists the country. */
    function outputSeries(doc) {
        const out = {};
        for (const rel of [...(doc?.releases || [])].reverse()) {
            for (const c of rel.countries || []) (out[c.name] ||= []).push(c.mt);
        }
        return out;
    }

    /** CISA homepage charts: CSPI level/MoM/YoY, key-mill crude steel YoY only. */
    // Which association figures belong on which product screen (2026-12-11,
    // user: "필요한 것만"). 철강 종합 shows everything.
    // CISA's weekly 8-item table covers rebar, wire rod, angles, plate, HRC,
    // CRC, galvanized and seamless pipe -- not stainless, semis or scrap.
    const CN_KEYS = new Set(['steel_hrc', 'steel_crc', 'steel_coated', 'steel_plate', 'steel_long', 'steel_pipe']);
    const JP_ROWS = {
        steel_hrc: ['hr_wide_strip'], steel_crc: ['cr_wide_strip'], steel_coated: ['galvanized', 'tinplate'],
        steel_plate: ['heavy_plate'], steel_long: ['bars_light'], steel_pipe: ['welded_pipe', 'seamless_pipe'],
        steel_scrap: ['eaf'],
    };
    const BR_LINES = {
        steel_hrc: ['production.flat', 'imports.flat'], steel_crc: ['production.flat', 'imports.flat'],
        steel_coated: ['production.flat', 'imports.flat'], steel_plate: ['production.flat', 'imports.flat'],
        steel_long: ['production.long', 'imports.long'], steel_semi: ['production.slabs', 'exports.slabs'],
    };
    const BR_LABEL = {
        'production.crude_steel': ['조강 생산'], 'production.flat': ['판재 생산'], 'production.long': ['봉형강 생산'],
        'production.slabs': ['판매용 슬래브 생산'], 'exports.slabs': ['슬래브 수출'], 'exports.total_kt': ['수출 물량'],
        'exports.total_usd_m': ['수출 금액', '백만 달러'], 'imports.total_kt': ['수입 물량'], 'imports.flat': ['판재 수입'],
        'imports.long': ['봉형강 수입'],
    };
    const BR_ALL = ['production.crude_steel', 'production.flat', 'production.long', 'production.slabs', 'exports.total_kt', 'exports.total_usd_m', 'imports.total_kt'];

    async function cnCard(key = 'steel') {
        if (key !== 'steel' && !CN_KEYS.has(key)) return '';
        const doc = await loadCn();
        const p = doc?.cspi;
        if (!p) return '';
        const pts = p.points || [];
        const last = p.latest, prev = pts[pts.length - 2];
        const mom = prev ? (last.value / prev.value - 1) * 100 : null;
        const pct = (v) => (v == null ? '—' : `<span style="color:${v >= 0 ? '#86efac' : '#fca5a5'}">${v > 0 ? '+' : ''}${num(v, 1)}%</span>`);
        const ym = (m) => `${m.slice(0, 4)}년 ${Number(m.slice(5, 7))}월`;
        // Key-mill crude steel is industry-wide: 철강 종합 only.
        const crude = key === 'steel' ? doc.key_crude_steel?.latest : null;
        const fresh = await freshness(['cisa']);
        return `<div class="st-card"><p class="st-head">중국 철강 지표 (중국강철공업협회)</p>
            <div class="st-line"><span>철강재 종합가격지수 CSPI <span class="st-note">${ym(last.month)}</span></span><span><span class="st-big">${num(last.value, 2)}</span> 전월 ${pct(mom)} · 전년 ${pct(last.yoy_pct)}</span></div>
            ${spark(pts.map((x) => x.value), true)}
            ${(doc.weekly_prices || []).length ? `<details style="margin:6px 0"><summary class="st-note" style="cursor:pointer;color:#bae6fd">이번 주 품목별 가격표 (협회 원본 이미지)</summary>
                ${doc.weekly_prices.map((w) => `<p class="st-note" style="margin-top:6px"><b>${esc(w.label_ko)}</b> · ${esc(w.date)} · <a href="${esc(w.article_url)}" target="_blank" rel="noopener noreferrer">원문</a></p>
                    <a href="${esc(w.image_url)}" target="_blank" rel="noopener noreferrer"><img src="${esc(w.image_url)}" alt="${esc(w.title)}" loading="lazy" referrerpolicy="no-referrer" style="width:100%;height:auto;border-radius:6px;background:#fff"></a>`).join('')}
                <p class="st-note">철근·선재·열연·냉연·후판·도금 등 품목별 중국 내수 가격(위안/t)과 지수입니다. 협회가 표를 이미지로만 공개해 숫자를 옮기지 않고 원본을 그대로 보여 줍니다.</p></details>` : ''}
            ${crude ? `<div class="st-line"><span>중점 통계기업 조강 <span class="st-note">${ym(crude.month)}</span></span><span>전년 같은 달 대비 ${pct(crude.yoy_pct)}</span></div>` : ''}
            <p class="st-note">CSPI = 중국 국내 철강재 가격지수(1994년 4월=100), 최근 ${pts.length}개월. 중국 내수 가격 흐름이라 수출 오퍼와는 다릅니다. 조강은 협회 차트의 단위가 응답에 없어 증감률만 표시합니다. <a href="${esc(doc.source?.url || '')}" target="_blank" rel="noopener noreferrer">협회 홈페이지</a></p>${fresh}</div>`;
    }

    /** Japan (JISF) and Brazil (Aço Brasil) monthly workbooks, as published. */
    async function assocCard(key = 'steel') {
        const doc = await loadAssoc();
        if (!doc?.japan && !doc?.brazil) return '';
        const hub = key === 'steel';
        const pct = (v) => (v == null ? '—' : `<span style="color:${v >= 0 ? '#86efac' : '#fca5a5'}">${v > 0 ? '+' : ''}${num(v, 1)}%</span>`);
        const ym = (m) => `${m.slice(0, 4)}년 ${Number(m.slice(5, 7))}월`;
        let jp = '';
        if (doc.japan?.latest) {
            const L = doc.japan.latest;
            const order = hub ? ['crude_steel', 'eaf', 'heavy_plate', 'hr_wide_strip', 'cr_wide_strip', 'galvanized', 'tinplate', 'welded_pipe', 'seamless_pipe', 'h_beams', 'bars_light'] : (JP_ROWS[key] || []);
            const rows = order.filter((k) => L.rows[k]).map((k) => {
                const r = L.rows[k];
                return `<tr><td class="st-wrap">${esc(r.label_ko)}</td><td>${num(r.kt, 0)}</td><td>${pct(r.mom_pct)}</td><td>${pct(r.yoy_pct)}</td><td>${pct(r.ytd_yoy_pct)}</td></tr>`;
            }).join('');
            if (rows) jp = `<p class="st-note" style="margin-top:4px"><b>일본</b> · ${ym(L.month)} · 천 t · <a href="${esc(doc.japan.url)}" target="_blank" rel="noopener noreferrer">일본철강연맹</a></p>
                <div class="st-tablewrap"><table class="st-dense"><thead><tr><th class="st-wrap">품목</th><th>생산</th><th>전월비</th><th>전년비</th><th>누적비</th></tr></thead><tbody>${rows}</tbody></table></div>`;
        }
        let br = '';
        if (doc.brazil?.series) {
            const S = doc.brazil.series;
            const line = (key, label, unit = '천 t') => {
                const pts = S[key];
                if (!pts?.length) return '';
                const last = pts[pts.length - 1], year = pts.find((p) => p.month === `${Number(last.month.slice(0, 4)) - 1}${last.month.slice(4)}`);
                const yoy = year?.value ? (last.value / year.value - 1) * 100 : null;
                return `<div class="st-line"><span>${label}</span><span><b>${num(last.value, 0)}</b> ${unit} · 전년 ${pct(yoy)} ${spark(pts.map((p) => p.value))}</span></div>`;
            };
            const lines = (hub ? BR_ALL : (BR_LINES[key] || [])).map((k) => line(k, ...(BR_LABEL[k] || [k]))).join('');
            if (lines) br = `<p class="st-note" style="margin-top:8px"><b>브라질</b> · ${ym(doc.brazil.month)} · <a href="${esc(doc.brazil.url)}" target="_blank" rel="noopener noreferrer">Aço Brasil</a></p>${lines}`;
        }
        if (!jp && !br) return '';
        const fresh = await freshness([...(jp ? ['jisf'] : []), ...(br ? ['aco_brasil'] : [])]);
        const title = jp && br ? '일본·브라질 철강 통계' : jp ? '일본 철강 통계' : '브라질 철강 통계';
        return `<div class="st-card"><p class="st-head">${title} (협회 월간)</p>${jp}${br}
            <p class="st-note">각 협회 월간 엑셀 값 그대로입니다. 일본 비율은 협회가 낸 전월·전년 대비 지수에서 100을 뺀 값, 브라질 전년비는 같은 달 값끼리 비교했습니다.</p>${fresh}</div>`;
    }

    /** worldstainless quarterly melt shop production by region (stainless screen only). */
    const SS_REGION = { Asia: '아시아', China: '└ 중국', EU: 'EU', USA: 'USA', Others: '기타', Total: '세계 합계' };
    const ssPeriod = (p) => String(p || '').replace(/^Q(\d)-Q(\d) (\d{4})$/, '$3년 $1~$2분기').replace(/^Q(\d) (\d{4})$/, '$2년 $1분기');
    async function stainlessCard() {
        const doc = await loadStainless();
        const rel = doc?.releases?.[0];
        if (!rel?.rows?.length) return '';
        const pct = (v) => (v == null ? '—' : `<span style="color:${v >= 0 ? '#86efac' : '#fca5a5'}">${v > 0 ? '+' : ''}${num(v, 1)}%</span>`);
        const q = rel.quarter, ytd = rel.ytd !== rel.quarter ? rel.ytd : null;
        const hist = (doc.releases || []).slice().reverse();
        const rows = rel.rows.map((r) => {
            const trend = hist.map((h) => h.rows?.find((x) => x.region === r.region)?.kt?.[h.quarter]).filter((v) => v != null);
            const total = r.region === 'Total';
            return `<tr${total ? ' style="font-weight:600"' : ''}><td class="st-wrap" style="text-align:left">${esc(SS_REGION[r.region] || r.region)}</td>
                <td>${num(r.kt[q], 0)}</td><td>${pct(r.yoy_pct[q])}</td>${ytd ? `<td>${num(r.kt[ytd], 0)}</td><td>${pct(r.yoy_pct[ytd])}</td>` : ''}${hist.length > 1 ? `<td>${spark(trend)}</td>` : ''}</tr>`;
        }).join('');
        const fresh = await freshness(['worldstainless']);
        return `<div class="st-card"><p class="st-head">스테인리스 조강 생산 · ${esc(ssPeriod(q))}</p>
            <div class="st-tablewrap"><table class="st-dense"><thead><tr><th class="st-wrap">지역</th><th>${esc(ssPeriod(q).replace(/^\d{4}년 /, ''))}</th><th>전년비</th>${ytd ? `<th>누적</th><th>누적비</th>` : ''}${hist.length > 1 ? '<th>추이</th>' : ''}</tr></thead><tbody>${rows}</tbody></table></div>
            <p class="st-note">단위 천 t · 제강(멜트숍) 기준 · 누적 = ${esc(ssPeriod(ytd || q))}${rel.others_note ? ` · 기타 = ${esc(rel.others_note.split(/,\s*/).map((c) => ko(c)).join(', '))}` : ''} · 세계스테인리스협회 분기 발표 표 그대로${rel.published ? ` (${esc(rel.published)} 발표)` : ''} · <a href="${esc(rel.url || doc.source?.feed || '')}" target="_blank" rel="noopener noreferrer">발표 원문</a></p>${fresh}</div>`;
    }

    async function outputCard() {
        const doc = await loadOutput();
        const rel = doc?.releases?.[0];
        if (!rel) return '<div class="st-card"><p class="st-head">국가별 조강 생산</p><p class="st-note">세계철강협회 월간 생산 자료를 아직 받지 못했습니다 (수집기 주 1회 갱신).</p></div>';
        const series = outputSeries(doc);
        const fresh = await freshness(['worldsteel']);
        const [y, m] = rel.month.split('-');
        const pct = (v) => (v == null ? '—' : `<span style="color:${v >= 0 ? '#86efac' : '#fca5a5'}">${v > 0 ? '+' : ''}${num(v, 1)}%</span>`);
        const rows = rel.countries.map((c, i) => `<tr><td>${i + 1}</td><td style="text-align:left">${esc(ko(c.name))}${c.estimated ? '<span class="st-note">*</span>' : ''}</td>
            <td>${num(c.mt, 1)}</td><td>${pct(c.yoy_pct)}</td><td>${num(c.ytd_mt, 1)}</td><td>${pct(c.ytd_yoy_pct)}</td><td>${spark(series[c.name] || [])}</td></tr>`).join('');
        const regions = (rel.regions || []).map((r) => `${esc(r.name)} ${num(r.mt, 1)} (${r.yoy_pct > 0 ? '+' : ''}${num(r.yoy_pct, 1)}%)`).join(' · ');
        return `<div class="st-card"><p class="st-head">국가별 조강 생산 · ${y}년 ${Number(m)}월</p>
            ${rel.world ? `<div class="st-line"><span>세계 (${rel.world.countries}개국)</span><span><b>${num(rel.world.mt, 1)} Mt</b> ${pct(rel.world.yoy_pct)} <span class="st-note">1~${Number(m)}월 ${num(rel.world.ytd_mt, 1)} Mt ${pct(rel.world.ytd_yoy_pct)}</span></span></div>` : ''}
            <div class="st-tablewrap"><table class="st-dense"><thead><tr><th>#</th><th class="st-wrap">국가</th><th>${Number(m)}월</th><th>전년비</th><th>누적</th><th>누적비</th><th>추이</th></tr></thead><tbody>${rows}</tbody></table></div>
            ${regions ? `<p class="st-note">지역별 (Mt): ${regions}</p>` : ''}
            <p class="st-note">단위 Mt(백만 t) · 누적 = 1~${Number(m)}월 · * 세계철강협회 추정 · 세계철강협회 월간 발표의 상위 10개국 표 그대로 · 순위는 연초 누적 기준 · 추이는 최근 ${doc.releases.length}개월 중 상위 10위에 든 달만 · <a href="${esc(rel.url)}" target="_blank" rel="noopener noreferrer">발표 원문</a></p>${fresh}</div>`;
    }

    async function remedyCard(key) {
        const ids = AD_CASES[key] || [];
        const [catalog, items, hub] = await Promise.all([
            ids.length ? loadCatalog() : Promise.resolve(null),
            loadReports(key),
            key === 'steel' ? Promise.resolve([]) : loadReports('steel'),
        ]);
        const cases = (catalog?.cases || []).filter((c) => ids.includes(c.case_id));
        const caseHtml = cases.map((c) => {
            const { current, pending } = caseStatus(c);
            const names = Object.fromEntries((c.companies || []).map((co) => [co.id, co.name]));
            const doc = (id) => catalog.documents?.[id];
            const rates = (seg, n = 4) => (seg?.rates || []).slice(0, n)
                .map((r) => `${esc(names[r.company_id] || r.company_id)} ${esc(r.deposit_rate_pct ?? r.margin_pct)}%`).join(' · ');
            const link = (seg) => (doc(seg.document_id)?.url ? ` <a href="${esc(doc(seg.document_id).url)}" target="_blank" rel="noopener noreferrer">공고</a>` : '');
            return `<div class="st-case">
                <div><b>미국 반덤핑 ${esc(c.case_id)}</b> · ${esc(c.product)} · 한국산 · 명령 ${esc(c.order_date)}</div>
                ${current ? `<div class="st-note">현재 예치 (${esc(current.cash_deposit_effective)} 발효, 조사기간 ${esc(current.por_start)}~${esc(current.por_end)}): ${rates(current)}${(current.rates || []).length > 4 ? ` 외 ${current.rates.length - 4}곳` : ''}${link(current)}</div>` : ''}
                ${pending.map((p) => `<div class="st-note">예비결과 (예치 미적용, 조사기간 ${esc(p.por_start)}~${esc(p.por_end)}): ${rates(p)}${link(p)}</div>`).join('')}
            </div>`;
        }).join('');
        const seen = new Set();
        const news = [...items, ...hub].filter((it) => isRemedy(it) && !seen.has(it.url || it.id) && seen.add(it.url || it.id))
            .sort((a, b) => String(b.published_at || '').localeCompare(String(a.published_at || '')))
            .slice(0, 6);
        const row = typeof reportRowHtml === 'function' ? reportRowHtml
            : (it) => `<li><a href="${esc(it.url)}" target="_blank" rel="noopener noreferrer">${esc(it.title?.ko || it.title?.original)}</a></li>`;
        return `<div class="st-card"><p class="st-head">확인된 반덤핑 세율 · 통상규제 소식</p>
            ${caseHtml || (ids.length ? '<p class="st-note">반덤핑 카탈로그를 불러오지 못했습니다.</p>' : '<p class="st-note">이 품목은 확인된 공식 공고 카탈로그(미국 반덤핑)에 아직 사건이 없습니다.</p>')}
            ${cases.length ? `<p class="st-note">${esc(catalog.coverage_note || '')} <a href="${SIMULATOR_URL}">관세 시뮬레이터 › 반덤핑</a>에서 회사별로 계산할 수 있습니다. 232조·상계관세는 포함하지 않은 세율입니다.</p>` : ''}
            <p class="st-head" style="margin-top:8px">통상규제 소식</p>
            ${news.length ? `<ul class="st-reports">${news.map(row).join('')}</ul>` : '<p class="st-note">최근 수집된 통상규제 소식이 없습니다.</p>'}
            <p class="st-note">기관 보고서·뉴스 수집기가 이 품목과 철강 종합에 붙인 항목 중 반덤핑·세이프가드·관세·쿼터·CBAM을 언급한 제목만 모았습니다.</p></div>`;
    }

    async function reportsCard(key) {
        const [items, hub] = await Promise.all([loadReports(key), key === 'steel' ? Promise.resolve([]) : loadReports('steel')]);
        const seen = new Set();
        const all = [...items, ...hub].filter((it) => !isRemedy(it) && !seen.has(it.url || it.id) && seen.add(it.url || it.id));
        const official = all.filter((it) => it.publisher_type !== 'news')
            .sort((a, b) => (b.importance || 0) - (a.importance || 0)).slice(0, 5);
        const news = all.filter((it) => it.publisher_type === 'news')
            .sort((a, b) => String(b.published_at || '').localeCompare(String(a.published_at || ''))).slice(0, 5);
        const row = typeof reportRowHtml === 'function' ? reportRowHtml
            : (it) => `<li><a href="${esc(it.url)}" target="_blank" rel="noopener noreferrer">${esc(it.title?.ko || it.title?.original)}</a></li>`;
        if (!official.length && !news.length) {
            return `<div class="st-card"><p class="st-head">철강 수요·시황 보고서</p><p class="st-note">아직 수집된 보고서가 없습니다. 보고서 수집기는 4시간마다 갱신됩니다.</p></div>`;
        }
        return `<div class="st-card"><p class="st-head">철강 수요·시황 보고서</p>
            ${official.length ? `<p class="st-note">기관 보고서 (중요도 순)</p><ul class="st-reports">${official.map(row).join('')}</ul>` : ''}
            ${news.length ? `<p class="st-note">시황 뉴스 (최신순)</p><ul class="st-reports">${news.map(row).join('')}</ul>` : ''}
            <p class="st-note">세계철강협회 조강 생산·단기 수요 전망과 철강 수요·생산 뉴스. 국가를 누르면 오른쪽 기관 보고서 패널에 그 나라 보고서가 뜹니다.</p></div>`;
    }

    // ---- landed cost ------------------------------------------------------

    /** Customs value basis: the US values imports at transaction (≈FOB)
     *  value; Korea, the EU and most others at CIF. */
    const dutyBasis = (destination) => (destination === 'USA' ? 'FOB' : 'CIF');

    /** Per-tonne landed cost. Rates in percent, money in USD per tonne. */
    function landedCost({ fob, freight = 0, insurancePct = 0, mfnPct = 0, remedyPct = 0, extraPct = 0, other = 0, destination = '' }) {
        const cfr = fob + freight;
        const insurance = cfr * insurancePct / 100;
        const cif = cfr + insurance;
        const base = dutyBasis(destination) === 'FOB' ? fob : cif;
        const mfn = base * mfnPct / 100;
        const remedy = base * remedyPct / 100;
        const extra = base * extraPct / 100;
        const landed = cif + mfn + remedy + extra + other;
        return { cfr, insurance, cif, base, mfn, remedy, extra, other, landed };
    }

    /** FOB per tonne to prefill: the origin->destination route's unit value,
     *  else the origin's average over all its export routes. */
    function suggestedFob(arcs, origin, destination) {
        const route = aggregate((arcs || []).filter((a) => a.sourceName === origin && a.targetName === destination), 'source')[0];
        if (route?.unit) return { value: route.unit, basis: 'route' };
        const all = aggregate((arcs || []).filter((a) => a.sourceName === origin), 'source')[0];
        return all?.unit ? { value: all.unit, basis: 'origin' } : null;
    }

    function landedCard(key, arcs) {
        const exporters = aggregate(arcs, 'source').filter((r) => r.unit).sort((a, b) => b.t - a.t).map((r) => r.name);
        const all = [...new Set(arcs.flatMap((a) => [a.sourceName, a.targetName]))].sort((a, b) => ko(a).localeCompare(ko(b), 'ko'));
        const opt = (list, sel) => list.map((n) => `<option value="${esc(n)}"${n === sel ? ' selected' : ''}>${esc(ko(n))}</option>`).join('');
        const origin = exporters.find((n) => n !== 'South Korea') || exporters[0];
        const dest = all.includes('South Korea') ? 'South Korea' : all[0];
        const field = (name, label, value = '', step = 'any', title = '') => `<label${title ? ` title="${esc(title)}"` : ''}>${label} <input name="${name}" type="number" min="0" step="${step}" value="${value}"></label>`;
        // Compact (2026-12-11, user: "도착가 계산기는 줄이자"): one duty box for
        // MFN + AD/CVD + 232, no insurance box, breakdown folded.
        return `<details class="st-card" data-steel-landed>
            <summary>도착가 계산기</summary>
            <form>
                <div class="st-row">
                    <label>원산지 <select name="origin">${opt(exporters, origin)}</select></label>
                    <label>도착지 <select name="dest">${opt(all, dest)}</select></label>
                </div>
                <div class="st-row3">${field('qty', '물량 t', 10000, 100)}${field('fob', 'FOB $/t', '', 'any', '그 노선의 통관 단가로 자동 입력 (없으면 원산지 수출 평균)')}${field('freight', '운임 $/t', 0)}</div>
                <div class="st-row3">${field('duty', '관세 합계 %', 0, 'any', '기본관세 + 반덤핑·상계 + 232조 등 추가관세')}${field('other', '부대비용 $/t', 0, 'any', '보험·하역·통관 등')}${field('fx', '원/달러', '')}</div>
            </form>
            <div data-steel-landed-out></div>
        </details>`;
    }

    function wireLanded(slot, key, arcs) {
        const box = slot.querySelector('[data-steel-landed]');
        if (!box) return;
        const form = box.querySelector('form');
        const out = box.querySelector('[data-steel-landed-out]');
        const f = form.elements;
        const val = (n) => Math.max(0, Number(f.namedItem(n).value) || 0);
        let fobBasis = '';
        const prefill = () => {
            const s = suggestedFob(arcs, f.namedItem('origin').value, f.namedItem('dest').value);
            f.namedItem('fob').value = s ? Math.round(s.value) : '';
            fobBasis = s ? (s.basis === 'route' ? '노선 통관 단가' : '원산지 수출 평균') : '';
        };
        const run = () => {
            const dest = f.namedItem('dest').value;
            const fob = val('fob');
            if (!fob) { out.innerHTML = '<p class="st-note">FOB 단가를 넣으면 계산합니다.</p>'; return; }
            const r = landedCost({ fob, freight: val('freight'), mfnPct: val('duty'), other: val('other'), destination: dest });
            const qty = val('qty'), fx = val('fx');
            const total = qty ? ` · ${num(qty)} t <b>${usdM(r.landed * qty)}</b>${fx ? ` ≈ ${num(r.landed * qty * fx / 1e8, 1)}억 원` : ''}` : '';
            out.innerHTML = `<div class="st-line"><span>도착가</span><span><span class="st-big">$${num(r.landed, 1)}</span><span class="st-note">/t</span>${total}</span></div>
                <details><summary class="st-note" style="cursor:pointer">계산 내역</summary>
                    <p class="st-note">FOB $${num(fob, 1)}${fobBasis ? ` (${fobBasis})` : ''} + 운임 = CFR $${num(r.cfr, 1)} · 관세 ${num(val('duty'), 1)}% × 과세가격(${dutyBasis(dest)}) $${num(r.base, 1)} = $${num(r.mfn, 1)} · 부대비용 $${num(r.other, 1)}${fx ? ` · 톤당 ${num(r.landed * fx)}원` : ''}<br>
                    과세가격은 미국 FOB, 그 밖은 CIF 기준. 관세율·운임은 계약·세번·업체별로 달라 직접 넣으세요 (통상규제 표 참고).</p></details>`;
        };
        f.namedItem('origin').addEventListener('change', () => { prefill(); run(); });
        f.namedItem('dest').addEventListener('change', () => { prefill(); run(); });
        form.addEventListener('input', run);
        form.addEventListener('submit', (e) => e.preventDefault());
        prefill();
        run();
    }

    // ---- mount ------------------------------------------------------------

    let generation = 0;
    async function render(countryName = null) {
        const token = ++generation;
        const key = typeof currentCommodity !== 'undefined' ? currentCommodity : null;
        const host = typeof document !== 'undefined' ? document.getElementById('news-content') : null;
        if (!host) return;
        host.querySelectorAll('[data-steel-desk]').forEach((el) => el.remove());
        if (!isSteel(key)) return;
        const arcs = window.TradeData?.[key]?.arcs || [];
        const priced = hasUnitValue(key) && arcs.length;

        // Layout (2026-12-11, user order): futures → unit value → crude steel
        // by country → China → Japan/Brazil → trade remedies, reports → the
        // exporter/importer ranking → procurement search → landed-cost
        // calculator last. The cards above the ranking go in an "upper" slot
        // right under the futures card; the tools go after the ranking.
        let anchor = countryName ? null : host.querySelector('#futures-slot');
        if (priced) {
            const price = document.createElement('div');
            price.dataset.steelDesk = 'price';
            price.innerHTML = unitCard(key, arcs, countryName);
            if (anchor) anchor.after(price); else host.appendChild(price);
            anchor = anchor ? price : null;
        }
        // World view only: on a country the right-hand reports panel already
        // carries that country's reports, and the remedy card is per product.
        if (countryName) return;
        const slot = document.createElement('div');
        slot.dataset.steelDesk = 'upper';
        slot.innerHTML = '<div data-steel-async><p class="st-note">조강·통상규제·보고서를 불러오는 중…</p></div>';
        if (anchor) anchor.after(slot); else host.prepend(slot);
        if (priced) {
            const tools = document.createElement('div');
            tools.dataset.steelDesk = 'tools';
            tools.innerHTML = searchCard(key, arcs) + landedCard(key, arcs);
            host.appendChild(tools);
            wireSearch(tools, key, arcs);
            wireLanded(tools, key, arcs);
        }

        // Crude steel by country is an industry-wide number: 철강 종합 only
        // (2026-12-11, user). Product screens lead with their unit value.
        const parts = await Promise.all([key === 'steel' ? outputCard() : '', key === 'steel_stainless' ? stainlessCard() : '', cnCard(key), assocCard(key), worldRemedyCard(key), remedyCard(key), reportsCard(key)]).catch(() => []);
        if (token !== generation || !slot.isConnected || currentCommodity !== key) return;
        const box = slot.querySelector('[data-steel-async]');
        if (box) box.outerHTML = parts.join('') || '<p class="st-note">통상규제·보고서를 불러오지 못했습니다.</p>';
        slot.querySelectorAll('.rpt-more').forEach((btn) => btn.addEventListener('click', () => {
            const p = btn.previousElementSibling;
            const open = btn.getAttribute('aria-expanded') === 'true';
            p?.classList.toggle('is-clamped', open);
            btn.setAttribute('aria-expanded', String(!open));
            btn.textContent = open ? '요약 더보기' : '접기';
        }));
    }

    window.SteelDesk = {
        render,
        isSteel,
        _internal: { KEYS, routeTonnes, aggregate, worldUnit, rankSuppliers, rankMarkets, caseStatus, isRemedy, AD_CASES, casesFor, usDutyOn, outputSeries, landedCost, dutyBasis, suggestedFob },
    };
})();
