/**
 * 정책 › 원자재: pure selection and rendering (no DOM, no fetch), so node can test it.
 *
 * Data: public/data/commodity_outlooks_v1.json (kept by hand: report catalogue
 * and headline forecasts), commodity_reports_v1.json (4-hourly feed snapshot:
 * supplies newer editions and the release list) and commodity_measures_v1.json
 * (government steps). Export controls stay in their own monitor and are
 * filtered out here.
 */
export const TYPES = { forecast: '전망', statistics: '통계', policy: '정책', environment: '에너지 전환·환경' };
const BASIS = { official: '원문 확인', reported: '원문 대조 전' };
// Publishers whose own releases are listed; news outlets in the same snapshot are not.
export const RELEASE_SOURCES = {
    us_eia_whats_new: 'eia', us_eia_press: 'eia', us_eia_today_in_energy: 'eia', id_esdm: 'minerba',
    int_worldbank_commodity_markets: 'worldbank', us_usgs_news: 'usgs', cl_cochilco: 'cochilco',
    int_ilzsg: 'ilzsg', int_worldsteel: 'worldsteel', int_wgc_press: 'wgc', int_silver_institute: 'silver',
    int_iai: 'iai', int_ita_tin: 'ita', int_cobalt_institute: 'cobalt', eu_eurofer_outlook: 'eurofer',
    us_usda_wasde: 'usda', us_fas_wmt_circulars: 'usda', us_ers_market_outlook: 'usda', br_conab: 'conab',
    int_fao_newsroom: 'fao', int_fao_rice_price_update: 'fao', my_mpob: 'mpob', int_anrpc: 'anrpc',
};
const GREEN = ['environment', 'water', 'resource'];
const RELEASE_ROWS = 15;
const POLICY_ROWS = 10;

export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = (v) => (/^https?:\/\//i.test(String(v || '')) ? String(v) : '');
const link = (url, text) => (safeUrl(url) ? `<a href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text));
const day = (v) => String(v || '').slice(0, 10);
// Two menu entries, one market.
const own = (key) => (key === 'uranium_ore' ? 'uranium' : key.startsWith('steel_') ? 'steel' : key);

export const defaults = { sector: 'energy', commodity: '', institution: '', type: '', ground: '' };

export function parseState(search, doc) {
    const q = new URLSearchParams(search);
    const state = { ...defaults };
    const commodity = q.get('commodity');
    const home = doc.sectors.find((s) => s.commodities.includes(commodity));
    if (home) Object.assign(state, { sector: home.id, commodity });
    else if (doc.sectors.some((s) => s.id === q.get('sector'))) state.sector = q.get('sector');
    if (Object.hasOwn(doc.institutions, q.get('institution') || '')) state.institution = q.get('institution');
    if (Object.hasOwn(TYPES, q.get('type') || '')) state.type = q.get('type');
    if (q.get('ground') === 'green') state.ground = 'green';
    return state;
}

export function stateQuery(state) {
    const q = new URLSearchParams();
    if (state.commodity) q.set('commodity', state.commodity);
    else if (state.sector !== defaults.sector) q.set('sector', state.sector);
    ['institution', 'type', 'ground'].forEach((k) => { if (state[k]) q.set(k, state[k]); });
    return q.size ? `?${q}` : '';
}

export const scope = (doc, state) => (state.commodity ? [state.commodity] : doc.sectors.find((s) => s.id === state.sector).commodities);
const touches = (keys, commodities) => (commodities || []).some((c) => keys.includes(own(c)));

/**
 * The newest edition known: the hand-kept one, or a later one the feed has seen.
 * Series issued per commodity (by_commodity) show the issue for the ones on screen.
 */
export function latestEdition(report, items, keys = null) {
    const kept = report.latest;
    if (!report.match) return kept;
    const re = new RegExp(report.match.title_re, 'i');
    const seen = items
        .filter((i) => i.source_id === report.match.source_id && re.test(i.title.original) && (!report.match.by_commodity || !keys || touches(keys, i.commodities)))
        .map((i) => ({ item: i, date: day(i.published_at) }))
        .sort((a, b) => b.date.localeCompare(a.date))[0];
    if (!seen || (kept?.published && seen.date <= kept.published)) return kept;
    return { edition: seen.item.title.original, published: (seen.item.published_precision === 'month' ? seen.date.slice(0, 7) : seen.date) || null, url: seen.item.url, auto: true };
}

const number = (v) => v.toLocaleString('ko-KR', { maximumFractionDigits: 2 });
const signed = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${number(Math.abs(v))}`;
const isDelta = (row) => /증감|과부족/.test(row.metric_ko);

/** '' unless both periods are known. Balances and growth rates get no percentage. */
export function change(row) {
    if (row.values.length < 2) return '';
    const [a, b] = row.values.map((v) => v.value);
    if (a == null || b == null || isDelta(row) || !a) return '';
    const pct = Math.round(((b - a) / a) * 1000) / 10;
    return `${signed(pct)}%`;
}

export function forecastGroups(doc, state) {
    const keys = scope(doc, state);
    const reports = new Map(doc.reports.map((r) => [r.id, r]));
    const groups = new Map();
    doc.forecasts
        .filter((f) => keys.includes(f.commodity) && (!state.institution || reports.get(f.report).institution === state.institution))
        .forEach((f) => {
            const id = `${f.commodity}|${f.metric_ko}|${f.unit}`;
            groups.set(id, [...(groups.get(id) || []), f]);
        });
    return [...groups.values()].sort((a, b) => keys.indexOf(a[0].commodity) - keys.indexOf(b[0].commodity));
}

export function forecastsHtml(doc, state, items = []) {
    const groups = forecastGroups(doc, state);
    if (!groups.length) return '<p class="empty">이 조건에 정리된 전망 수치가 없습니다. 아래 보고서에서 원문을 확인하세요.</p>';
    const reports = new Map(doc.reports.map((r) => [r.id, r]));
    const cell = (v, row, extra = '') => `<td class="num"><span class="period">${esc(v.period)}</span>${esc(isDelta(row) ? signed(v.value) : number(v.value))}${extra ? ` <span class="delta">(${esc(extra)})</span>` : ''}</td>`;
    const row = (f) => {
        const report = reports.get(f.report);
        const inst = doc.institutions[report.institution];
        const newer = latestEdition(report, items);
        const stale = newer?.auto && f.published && newer.published > f.published;
        return `<tr><th scope="row">${esc(inst.name_ko)}<span class="sub">${esc(f.edition || report.name_ko)}${f.published ? ` · <time>${esc(f.published)}</time>` : ''}</span></th>
            ${cell(f.values[0], f)}${f.values[1] ? cell(f.values[1], f, change(f)) : '<td></td>'}
            <td class="src">${link(f.source_url, '출처')} <span class="basis ${esc(f.basis)}">${esc(BASIS[f.basis])}</span>${stale ? '<span class="warn">새 호가 나옴 · 이전 호 수치</span>' : ''}${f.note_ko ? `<span class="sub">${esc(f.note_ko)}</span>` : ''}</td></tr>`;
    };
    return `<div class="cards">${groups.map((rows) => `<article class="forecast"><h3><span class="tag">${esc(doc.commodity_labels[rows[0].commodity])}</span>${esc(rows[0].metric_ko)} <span class="unit">${esc(rows[0].unit)}</span></h3>
        <table><thead class="sr-only"><tr><th scope="col">기관</th><th scope="col">첫 기간</th><th scope="col">다음 기간</th><th scope="col">출처</th></tr></thead><tbody>${rows.map(row).join('')}</tbody></table></article>`).join('')}</div>`;
}

export function reportRows(doc, state, items = []) {
    const keys = scope(doc, state);
    return doc.reports
        .filter((r) => touches(keys, r.commodities) && (!state.institution || r.institution === state.institution) && (!state.type || r.type === state.type))
        .map((r) => ({ ...r, latest: latestEdition(r, items, keys) }))
        .sort((a, b) => String(b.latest?.published || '').localeCompare(String(a.latest?.published || '')));
}

export function reportsHtml(doc, state, items, today) {
    const rows = reportRows(doc, state, items);
    if (!rows.length) return '<p class="empty">조건에 맞는 보고서가 없습니다.</p>';
    return `<ul class="reports">${rows.map((r) => {
        const inst = doc.institutions[r.institution];
        const overdue = r.next_release && r.next_release < today && !(r.latest?.published?.slice(0, 7) >= r.next_release.slice(0, 7));
        const next = r.next_release ? (overdue ? `<span class="warn">${esc(r.next_release)} 새 호 예정일 지남</span>` : `다음 ${esc(r.next_release)}`) : '';
        return `<li><div class="report-main"><p class="meta"><span class="type ${esc(r.type)}">${esc(TYPES[r.type])}</span>${esc(inst.name_ko)} <span class="en">${esc(inst.name)}</span></p>
            <h3>${link(r.url, r.name_ko)}</h3><p>${esc(r.what_ko)}</p><p class="meta">${esc(r.commodities.map((c) => doc.commodity_labels[c]).join(' · '))}</p></div>
            <div class="report-side"><p class="cadence">${esc(r.cadence_ko)}</p>${r.latest ? `<p>최신 ${link(r.latest.url, r.latest.edition)}${r.latest.published ? `<span class="sub">${esc(r.latest.published)}</span>` : ''}</p>` : '<p class="none">최신호 미확인</p>'}${next ? `<p class="sub">${next}</p>` : ''}</div></li>`;
    }).join('')}</ul>`;
}

export function policyRows(doc, measures, state) {
    const keys = scope(doc, state);
    const last = (m) => String(m.events?.[0]?.date || '');
    return measures.measures
        .filter((m) => touches(keys, m.commodities) && (!state.ground || m.grounds.some((g) => GREEN.includes(g))))
        .sort((a, b) => last(b).localeCompare(last(a)));
}

const more = (rows, limit, wrap) => wrap(rows.slice(0, limit).join('')) + (rows.length > limit ? `<details><summary>${rows.length - limit}건 더 보기</summary>${wrap(rows.slice(limit).join(''))}</details>` : '');

export function policiesHtml(doc, measures, state) {
    const rows = policyRows(doc, measures, state);
    if (!rows.length) return '<p class="empty">이 조건에 정리된 조치가 없습니다.</p>';
    const { labels } = measures;
    return more(rows.map((m) => {
        const last = m.events?.[0];
        return `<li><p class="meta"><b>${esc(m.country_ko)}</b> ${esc(m.issuers.join(' · '))}</p><h3>${esc(m.name_ko)}</h3>
            <p>${esc(m.summary_ko)}</p>
            <p class="meta"><span class="type">${esc(labels.effect[m.supply_effect])}</span>${esc(m.grounds.map((g) => labels.grounds[g]).join(' · '))} · ${esc(m.commodities.map((c) => doc.commodity_labels[own(c)] || '').filter((v, i, a) => v && a.indexOf(v) === i).join(' · '))}</p>
            <p class="last">${last ? `${esc(last.date)} ${link(last.url, last.title_ko)}` : '발동 기록 미조사'} ${m.confirmed ? '' : '<span class="basis reported">현재 효력 미확인</span>'}</p></li>`;
    }), POLICY_ROWS, (html) => `<ul class="policies">${html}</ul>`);
}

export function releaseRows(doc, state, items) {
    const keys = scope(doc, state);
    const seen = new Set();
    return items
        .filter((i) => Object.hasOwn(RELEASE_SOURCES, i.source_id) && !i.control && touches(keys, i.commodities))
        .filter((i) => !state.institution || RELEASE_SOURCES[i.source_id] === state.institution)
        .filter((i) => !seen.has(i.url) && seen.add(i.url))
        .sort((a, b) => day(b.published_at).localeCompare(day(a.published_at)));
}

export function releasesHtml(doc, state, items) {
    const rows = releaseRows(doc, state, items);
    if (!rows.length) return '<p class="empty">최근 12주 안에 수집된 발표가 없습니다. 자동 수집을 하지 않는 기관(OPEC, IEA, 호주 산업과학자원부 등)은 위 보고서 목록에서 직접 여세요.</p>';
    return more(rows.map((i) => `<li><span class="when">${esc(day(i.published_at) || '날짜 없음')}</span><span>${link(i.url, i.title.ko || i.title.original)}<span class="sub">${esc(i.agency_ko)}</span></span></li>`), RELEASE_ROWS, (html) => `<ul class="news">${html}</ul>`);
}
