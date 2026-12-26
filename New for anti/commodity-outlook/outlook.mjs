/**
 * 정책 › 원자재: pure selection and rendering (no DOM, no fetch), so node can test it.
 *
 * Data: public/data/commodity_outlooks_v1.json (kept by hand: report catalogue,
 * headline forecasts, sanctions aimed at a commodity, decarbonisation rules), commodity_reports_v1.json (4-hourly feed snapshot:
 * supplies newer editions and the release list) and commodity_measures_v1.json
 * (government steps). commodity_outlooks_auto_v1.json and commodity_outlooks_wasde_cmo_v1.json hold the EIA, USDA and World Bank figures a
 * workflow rewrites on each release, commodity_policy_news_v1.json the EU and
 * IMO headlines it collects. Export controls stay in their own monitor and are
 * filtered out here.
 */
export const TYPES = { forecast: '전망', statistics: '통계·분석', policy: '정책', sanctions: '제재', environment: '탈탄소·환경' };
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
// Policy filters: grounds of the shared measures file, themes of the hand-kept policies here.
export const SCOPES = { green: '환경·자원 보존', decarbon: '탈탄소', sanctions: '제재' };
const RELEASE_ROWS = 15;
const POLICY_ROWS = 10;
const NOTICE_ROWS = 8;
const BLOCK_REPORTS = 4;

export const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = (v) => (/^https?:\/\//i.test(String(v || '')) ? String(v) : '');
const link = (url, text) => (safeUrl(url) ? `<a href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(text)}</a>` : esc(text));
const about = (row) => (row.about_ko ? `<span class="type about">${esc(row.about_ko)}</span>` : '');
const day = (v) => String(v || '').slice(0, 10);
// Two menu entries, one market.
const own = (key) => (key === 'uranium_ore' ? 'uranium' : key.startsWith('steel_') ? 'steel' : key);

export const defaults = { sector: 'energy', commodity: '', institution: '', type: '', ground: '' };

/** Which issues the machine-read figures come from, for the line under the filters. */
export function autoStatus(doc, autos) {
    const issues = autos.filter(Boolean).flatMap((a) => Object.entries(a.reports)).map(([id, r]) => `${doc.institutions[doc.reports.find((x) => x.id === id).institution].name_ko} ${r.latest.edition}`);
    return [issues.length ? `자동 반영: ${issues.join(', ')}` : '', autos.includes(null) ? '일부 전망 수치를 불러오지 못했습니다' : ''].filter(Boolean).join(' · ');
}

/** The hand-kept document with the machine-read issues and figures laid over it. */
export function withAuto(doc, auto) {
    if (!auto) return doc;
    return {
        ...doc,
        reports: doc.reports.map((r) => (Object.hasOwn(auto.reports, r.id) ? { ...r, latest: auto.reports[r.id].latest, next_release: auto.reports[r.id].next_release } : r)),
        forecasts: [...auto.forecasts, ...doc.forecasts],
    };
}

export function parseState(search, doc) {
    const q = new URLSearchParams(search);
    const state = { ...defaults };
    const commodity = q.get('commodity');
    const home = doc.sectors.find((s) => s.commodities.includes(commodity));
    if (home) Object.assign(state, { sector: home.id, commodity });
    else if (doc.sectors.some((s) => s.id === q.get('sector'))) state.sector = q.get('sector');
    if (Object.hasOwn(doc.institutions, q.get('institution') || '')) state.institution = q.get('institution');
    if (Object.hasOwn(TYPES, q.get('type') || '')) state.type = q.get('type');
    if (Object.hasOwn(SCOPES, q.get('ground') || '')) state.ground = q.get('ground');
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

/** Inside a commodity the metrics always come in this order. */
const METRIC_ORDER = [/가격|요율/, /수요|필요량/, /생산|공급/, /과부족|재고/, /수출|수입/];
const metricRank = (name) => (METRIC_ORDER.findIndex((re) => re.test(name)) + METRIC_ORDER.length + 1) % (METRIC_ORDER.length + 1);

function forecastTable(doc, groups, items) {
    const reports = new Map(doc.reports.map((r) => [r.id, r]));
    const cell = (v, row, extra = '') => `<td class="num"><span class="period">${esc(v.period)}</span>${esc(isDelta(row) ? signed(v.value) : number(v.value))}${extra ? ` <span class="delta">(${esc(extra)})</span>` : ''}</td>`;
    const row = (f) => {
        const report = reports.get(f.report);
        const newer = latestEdition(report, items);
        const stale = newer?.auto && f.published && newer.published > f.published;
        return `<tr><th scope="row">${esc(doc.institutions[report.institution].name_ko)}<span class="sub">${esc(f.edition || report.name_ko)}${f.published ? ` · <time>${esc(f.published)}</time>` : ''}</span></th>
            ${cell(f.values[0], f)}${f.values[1] ? cell(f.values[1], f, change(f)) : '<td></td>'}
            <td class="src">${link(f.source_url, '출처')} <span class="basis ${esc(f.basis)}">${esc(BASIS[f.basis])}</span>${stale ? '<span class="warn">새 호가 나옴 · 이전 호 수치</span>' : ''}${f.note_ko ? `<span class="sub">${esc(f.note_ko)}</span>` : ''}</td></tr>`;
    };
    return `<table><thead class="sr-only"><tr><th scope="col">기관</th><th scope="col">첫 기간</th><th scope="col">다음 기간</th><th scope="col">출처</th></tr></thead>
        ${groups.map((rows) => `<tbody><tr class="metric"><th scope="rowgroup" colspan="4">${esc(rows[0].metric_ko)} <span class="unit">${esc(rows[0].unit)}</span></th></tr>${rows.map(row).join('')}</tbody>`).join('')}</table>`;
}

export function reportRows(doc, state, items = []) {
    const keys = scope(doc, state);
    return doc.reports
        .filter((r) => touches(keys, r.commodities) && (!state.institution || r.institution === state.institution) && (!state.type || r.type === state.type))
        .map((r) => ({ ...r, latest: latestEdition(r, items, keys) }))
        .sort((a, b) => String(b.latest?.published || '').localeCompare(String(a.latest?.published || '')));
}

function reportItem(doc, r, today) {
    const inst = doc.institutions[r.institution];
    const overdue = r.next_release && r.next_release < today && !(r.latest?.published?.slice(0, 7) >= r.next_release.slice(0, 7));
    const next = r.next_release ? (overdue ? `<span class="warn">${esc(r.next_release)} 새 호 예정일 지남</span>` : ` · 다음 ${esc(r.next_release)}`) : '';
    return `<li><p class="meta"><span class="type ${esc(r.type)}">${esc(TYPES[r.type])}</span>${about(r)}${esc(inst.name_ko)} <span class="en">${esc(inst.name)}</span> · ${esc(r.cadence_ko)}</p>
        <h4>${link(r.url, r.name_ko)}</h4><p>${esc(r.what_ko)}</p>
        <p class="latest">${r.latest ? `최신 ${link(r.latest.url, r.latest.edition)}${r.latest.published ? ` <time>${esc(r.latest.published)}</time>` : ''}` : '<span class="none">최신호 미확인</span>'}${next}</p></li>`;
}

/**
 * One block per commodity, in menu order: its figures (METRIC_ORDER) beside its reports. The
 * reports behind the figures come first, then the ones about the fewest other commodities.
 */
export function blocks(doc, state, items = []) {
    return scope(doc, state).map((key) => {
        const one = { ...state, commodity: key };
        const groups = forecastGroups(doc, one).sort((a, b) => metricRank(a[0].metric_ko) - metricRank(b[0].metric_ko));
        const cited = new Set(groups.flat().map((f) => f.report));
        const reports = reportRows(doc, one, items)
            .sort((a, b) => cited.has(b.id) - cited.has(a.id) || (cited.has(a.id) ? 0 : a.commodities.length - b.commodities.length));
        return { key, groups, reports };
    }).filter((b) => b.groups.length || b.reports.length);
}

export function blocksHtml(doc, state, items, today) {
    const rows = blocks(doc, state, items);
    if (!rows.length) return '<p class="empty">조건에 맞는 전망과 보고서가 없습니다.</p>';
    return rows.map(({ key, groups, reports }) => {
        const list = reports.map((r) => reportItem(doc, r, today));
        return `<article class="block" data-commodity="${esc(key)}"><header><h3>${esc(doc.commodity_labels[key])}</h3><p class="meta">전망 지표 ${groups.length}개 · 보고서 ${reports.length}개</p></header>
            <div class="figures">${groups.length ? forecastTable(doc, groups, items) : '<p class="empty">비교할 전망 수치가 아직 없습니다. 보고서에서 원문을 확인하세요.</p>'}</div>
            <div class="block-reports">${list.length ? more(list, state.commodity ? list.length : BLOCK_REPORTS, (html) => `<ul class="reports">${html}</ul>`) : '<p class="empty">조건에 맞는 보고서가 없습니다.</p>'}</div></article>`;
    }).join('');
}

/** EU and IMO headlines for what is on screen. */
export function noticeRows(doc, state, notices) {
    const keys = scope(doc, state);
    return state.ground === 'green' ? [] : notices.filter((n) => touches(keys, n.commodities) && (!state.ground || n.theme === state.ground));
}

const noticeItem = (n) => `<li><span class="when">${esc(n.date)}</span><span>${link(n.url, n.title_ko || n.title)}<span class="sub">${esc(n.agency_ko)}</span></span></li>`;

export function noticesHtml(doc, state, notices) {
    const rows = noticeRows(doc, state, notices);
    if (!rows.length) return '<p class="empty">이 조건에 맞는 발표가 없습니다.</p>';
    return more(rows.map(noticeItem), NOTICE_ROWS, (html) => `<ul class="news">${html}</ul>`);
}

export function policyRows(doc, measures, state) {
    const keys = scope(doc, state);
    const last = (m) => String(m.events?.[0]?.date || '');
    const inScope = (m) => !state.ground || (state.ground === 'green' ? !m.theme && m.grounds.some((g) => GREEN.includes(g)) : m.theme === state.ground);
    return [...measures.measures, ...(doc.policies || [])]
        .filter((m) => touches(keys, m.commodities) && inScope(m))
        .sort((a, b) => last(b).localeCompare(last(a)));
}

const more = (rows, limit, wrap) => wrap(rows.slice(0, limit).join('')) + (rows.length > limit ? `<details><summary>${rows.length - limit}건 더 보기</summary>${wrap(rows.slice(limit).join(''))}</details>` : '');

export function policiesHtml(doc, measures, state, today = '', notices = []) {
    const rows = policyRows(doc, measures, state);
    if (!rows.length) return '<p class="empty">이 조건에 정리된 조치가 없습니다.</p>';
    const { labels } = measures;
    return more(rows.map((m) => {
        const last = m.events?.[0];
        const tags = m.theme
            ? `<span class="type ${esc(m.theme)}">${esc(SCOPES[m.theme])}</span>${about(m)}`
            : `<span class="type">${esc(labels.effect[m.supply_effect])}</span>${esc(m.grounds.map((g) => labels.grounds[g]).join(' · '))} · `;
        const next = (m.upcoming || []).filter((u) => u.date >= today).map((u) => `<p class="meta">예정 ${esc(u.date)} ${esc(u.title_ko)}</p>`).join('');
        const check = m.theme ? `<span class="basis ${esc(m.basis)}">${esc(BASIS[m.basis])}</span>` : (m.confirmed ? '' : '<span class="basis reported">현재 효력 미확인</span>');
        // Announcements the hand-written summary does not know about yet.
        const fresh = m.theme ? notices.filter((n) => n.policies.includes(m.id) && n.date > (last?.date || '')).slice(0, 3) : [];
        const news = fresh.length ? `<div class="fresh"><p class="warn">요약 이후 새 발표</p><ul class="news">${fresh.map(noticeItem).join('')}</ul></div>` : '';
        return `<li><p class="meta"><b>${esc(m.country_ko)}</b> ${esc(m.issuers.join(' · '))}</p><h3>${esc(m.name_ko)}</h3>
            <p>${esc(m.summary_ko)}</p>
            <p class="meta">${tags}${esc(m.commodities.map((c) => doc.commodity_labels[own(c)] || '').filter((v, i, a) => v && a.indexOf(v) === i).join(' · '))}</p>
            <p class="last">${last ? `${esc(last.date)} ${link(last.url, last.title_ko)}` : '발동 기록 미조사'} ${check}</p>${next}${news}</li>`;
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
