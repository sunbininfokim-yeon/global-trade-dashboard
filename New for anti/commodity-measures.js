/**
 * Government steps that move output, per commodity and country (trade map panel).
 *
 * Two layers, never mixed: hand-kept measures (who ordered it, on what stated
 * ground, with what lever) and headlines the engine picked by rule. A measure
 * whose original text nobody has read is marked auxiliary; so is every
 * headline. Export bans, quotas and duties are not here -- they live in the
 * export controls monitor only.
 *
 * Data: public/data/commodity_measures_v1.json
 * Engine: scripts/commodity_measures/measures.py
 */
(function () {
    'use strict';

    const URL_DATA = '/public/data/commodity_measures_v1.json';
    const HEADLINES = 3;
    const WORLD_ROWS = 5;
    const NEWS_ROWS = 4;
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const safeUrl = (v) => (/^https?:\/\//i.test(String(v || '')) ? String(v) : '');
    const link = (url, text) => (safeUrl(url) ? `<a href="${esc(safeUrl(url))}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>` : esc(text));

    let pending = null;
    let generation = 0;
    const load = () => {
        pending ||= fetch(URL_DATA, { cache: 'no-cache' }).then((r) => {
            if (!r.ok) throw Error('unavailable');
            return r.json();
        }).then((doc) => {
            if (doc.schema_version !== 'commodity_measures_v1') throw Error('schema');
            return doc;
        }).catch((error) => { pending = null; throw error; });
        return pending;
    };

    const BASIS = { official: '공식', official_unread: '정부 문서 · 원문 확인 전', reported: '보도' };
    const UNREAD = '<span class="cm-aux">보조 자료 · 원문 확인 전</span><br>';
    // An original can be read while its present force is still unknown.
    const wasRead = (m) => (m.sources || []).some((s) => s.basis === 'official');
    const ARROW = { increase: '↑', decrease: '↓', mixed: '↕', unclear: '·', deferred: '→' };
    const names = (table, keys) => (keys || []).map((k) => table?.[k] || k).join(' · ');

    const pill = (cls, text) => `<span class="cm-pill cm-${esc(cls)}">${esc(text)}</span>`;
    const effectPill = (row, labels) => pill(row.supply_effect, `${ARROW[row.supply_effect] || ''} ${labels.effect[row.supply_effect] || row.supply_effect}`);
    const sourcesHtml = (rows) => (rows || []).map((s) => `${link(s.url, s.label)} (${esc(BASIS[s.basis] || '')})`).join(' · ');

    /** What happened, by whom and why is readable at once; history and sources fold away. */
    function measureHtml(m, labels, withCountry) {
        const events = m.events || [];
        const last = events[0];
        return `<article class="cm-item cm-edge cm-edge-${esc(m.supply_effect)}">
            <div class="cm-top">${effectPill(m, labels)}${withCountry ? `<span class="cm-country">${esc(m.country_ko)}</span>` : ''}<b class="cm-name">${esc(m.name_ko)}</b></div>
            <p class="cm-text">${esc(m.summary_ko)}</p>
            ${last ? `<p class="cm-last"><span class="cm-when">최근 ${esc(last.date)}</span> ${link(last.url, last.title_ko)}</p>` : '<p class="cm-last">발동 기록 미조사</p>'}
            ${m.schedule?.length ? `<ul class="cm-next">${m.schedule.map((s) => `<li><span class="cm-when">예정</span> ${esc(s.date)} · ${esc(s.title_ko)}</li>`).join('')}</ul>` : ''}
            <p class="cm-meta">${esc([(m.issuers || []).join(' · '), `명분 ${names(labels.grounds, m.grounds)}`, labels.lever[m.lever], labels.scope[m.scope]].filter(Boolean).join(' · '))}</p>
            <details class="cm-more"><summary>${events.length > 1 ? `이력 ${events.length}건 · 출처` : '출처'}</summary>
                ${events.length > 1 ? `<ul class="cm-events">${events.map((e) => `<li>${effectPill({ supply_effect: e.supply_effect || m.supply_effect }, labels)} ${esc(e.date)} · ${link(e.url, e.title_ko)} <span class="cm-basis">${esc(BASIS[e.basis] || '')}</span></li>`).join('')}</ul>` : ''}
                <div class="cm-src">${m.confirmed ? `공식 확인 ${esc(m.last_verified)}` : `<span class="cm-aux">${wasRead(m) ? `공식 문서 확인 ${esc(m.last_verified)}` : '보조 · 원문 확인 전'}</span> · 현재 효력 미확인`}${m.effect_basis === 'editorial' ? ' · 공급 영향은 해석' : ''}${m.legal_basis ? ` · 근거 ${esc(m.legal_basis)}` : ''}<br>
                    현지 명칭 ${esc(m.name_local)}<br>출처 ${sourcesHtml(m.sources)}</div>
            </details>
        </article>`;
    }

    const capped = (rows, limit, unit) => rows.slice(0, limit).join('')
        + (rows.length > limit ? `<details class="cm-more cm-rest"><summary>${rows.length - limit}${unit} 더 보기</summary>${rows.slice(limit).join('')}</details>` : '');

    function headlinesHtml(rows, labels, withCountry) {
        if (!rows.length) return '';
        const one = (s) => `<li>${effectPill(s, labels)} ${esc(s.date)} ${withCountry ? `<b>${esc(s.country_ko)}</b> · ` : ''}${link(s.url, s.title_ko || s.title)}
            <span class="cm-basis">${esc([s.mine_wide ? '광산 전반 (이 품목 특정 아님)' : '', s.agency, names(labels.grounds, s.grounds), labels.lever[s.lever]].filter(Boolean).join(' · '))}</span></li>`;
        const rest = rows.slice(HEADLINES);
        return `<p class="cm-head">자동 탐지 기사 <span class="cm-aux">보조 · 제목만 보고 분류</span></p>
            <ul class="cm-events">${rows.slice(0, HEADLINES).map(one).join('')}</ul>
            ${rest.length ? `<details class="cm-more"><summary>${rest.length}건 더 보기</summary><ul class="cm-events">${rest.map(one).join('')}</ul></details>` : ''}`;
    }

    /** Company pacts: what was promised, who left. Never listed with government steps. */
    function pactHtml(a, labels, news) {
        const changes = [...(a.changes || [])].sort((x, y) => String(y.date || '').localeCompare(String(x.date || '')));
        const group = (type) => changes.filter((c) => c.type === type);
        const exits = group('exit').length;
        // One line per date, so companies that left together read together.
        const chips = (type) => {
            const byDate = new Map();
            group(type).forEach((c) => byDate.set(c.date || '날짜 미확인', [...(byDate.get(c.date || '날짜 미확인') || []), c]));
            const title = type === 'exit' ? `탈퇴 ${exits}곳` : labels.pact_change[type];
            return byDate.size ? `<div class="cm-move cm-move-${esc(type)}"><p class="cm-move-title">${esc(title)}</p>${[...byDate].map(([date, rows]) => `<div class="cm-chips"><span class="cm-when">${esc(date)}</span>${rows.map((c) => `<span class="cm-chip">${esc(c.company)}</span>`).join('')}</div>`).join('')}${type === 'exit' ? '' : [...new Set(group(type).map((c) => c.note_ko))].map((note) => `<p class="cm-meta">${esc(note)}</p>`).join('')}</div>` : '';
        };
        return `<article class="cm-item">
            <div class="cm-top">${pill(a.status, labels.pact_status[a.status])}<b class="cm-name">${esc(a.name_ko)}</b></div>
            <p class="cm-text"><span class="cm-key">약속</span> ${esc(a.promise_ko)}</p>
            ${['exit', 'site_exit', 'deviation', 'join'].map(chips).join('')}
            ${exits ? '' : '<p class="cm-meta">확인된 탈퇴 기업 없음</p>'}
            <p class="cm-text">${esc(a.summary_ko)}</p>
            ${news.length ? `<p class="cm-text"><b>탈퇴 관련 기사</b> <span class="cm-aux">보조 · 자동 탐지</span></p><ul class="cm-events">${news.slice(0, HEADLINES).map((n) => `<li>${esc(n.date)} ${link(n.url, n.title_ko || n.title)} <span class="cm-basis">${esc(n.agency)}</span></li>`).join('')}</ul>` : ''}
            <details class="cm-more"><summary>참여 기업 · 출처</summary>
                <p class="cm-text">${esc([labels.pact_kind[a.kind], a.since ? `${a.since}부터` : '', a.name_local].filter(Boolean).join(' · '))}</p>
                ${a.members?.length || a.member_note_ko ? `<p class="cm-text"><b>참여</b> ${esc([a.members?.join(', '), a.member_note_ko].filter(Boolean).join(' · '))}</p>` : ''}
                ${changes.length ? `<ul class="cm-events">${changes.map((c) => `<li><b>${esc(c.company)}</b> ${esc(labels.pact_change[c.type])} · ${link(c.url, c.note_ko)} <span class="cm-basis">${esc(BASIS[c.basis] || '')}</span></li>`).join('')}</ul>` : ''}
                <div class="cm-src"><span class="cm-aux">보조 · 원문 확인 전</span> 전체 명단이 아닐 수 있음<br>출처 ${sourcesHtml(a.sources)}</div>
            </details>
        </article>`;
    }

    /** The answer first: which way output is pushed, and how many companies left. */
    function glanceHtml(steps, pacts, labels) {
        const effects = ['decrease', 'increase', 'deferred', 'mixed', 'unclear'].map((key) => [key, steps.filter((m) => m.supply_effect === key).length]).filter(([, n]) => n);
        const left = pacts.reduce((n, a) => n + a.changes.filter((c) => c.type === 'exit').length, 0);
        const cells = [...effects.map(([key, n]) => pill(key, `${ARROW[key]} ${labels.effect[key]} ${n}건`)), left ? pill('collapsed', `협약 탈퇴 ${left}곳`) : ''].filter(Boolean);
        return cells.length ? `<div class="cm-glance">${cells.join('')}</div>` : '';
    }

    // Steel product menus (열연, 후판...) share the mills' measures; scrap is its own market.
    const ownKey = (commodity) => (commodity.startsWith('steel_') && commodity !== 'steel_scrap' ? 'steel' : commodity);

    /**
     * Right pane: the articles behind the measures, newest first, each coloured
     * by which way it pushes supply. The news window beside it forgets after 14
     * days; a decision still in force should not vanish with it.
     */
    function newsRows(doc, commodity, iso) {
        const own = ownKey(commodity);
        const mine = (row) => (row.commodities.includes(own) || row.commodities.includes(commodity)) && (!iso || row.iso3 === iso);
        const rows = [
            ...doc.measures.filter(mine).flatMap((m) => (m.events || []).map((e) => ({
                date: e.date, url: e.url, title: e.title_ko, country: m.country_ko, meta: `${m.name_ko} · ${BASIS[e.basis] || ''}`,
                supply_effect: e.supply_effect || m.supply_effect,
            }))),
            ...doc.signals.filter(mine).map((s) => ({
                date: s.date, url: s.url, title: s.title_ko || s.title, country: s.country_ko, supply_effect: s.supply_effect,
                meta: [s.mine_wide ? '광산 전반 (이 품목 특정 아님)' : '', s.agency, '자동 탐지'].filter(Boolean).join(' · '),
            })),
        ].sort((a, b) => b.date.localeCompare(a.date));
        const seen = new Set();
        return rows.filter((r) => !seen.has(r.url) && seen.add(r.url));
    }
    function newsHtml(doc, commodity, iso) {
        const { labels } = doc;
        const unique = newsRows(doc, commodity, iso);
        if (!unique.length) return '';
        const one = (r) => `<li class="cm-news cm-edge cm-edge-${esc(r.supply_effect)}">
            <div class="cm-top">${effectPill(r, labels)}<span class="cm-when">${esc(r.date)}</span>${iso ? '' : `<span class="cm-country">${esc(r.country)}</span>`}</div>
            ${link(r.url, r.title)}<span class="cm-meta">${esc(r.meta)}</span></li>`;
        const rest = unique.slice(NEWS_ROWS);
        return `<div class="cm-card cm-newsbox"><p class="section-title">정부 조치 관련 기사 ${unique.length}건</p>
            <p class="cm-meta"><i class="cm-dot cm-dot-increase"></i>공급 증가 <i class="cm-dot cm-dot-decrease"></i>공급 감소 <i class="cm-dot cm-dot-deferred"></i>제한 연기 · 방향은 해석</p>
            <ul class="cm-newslist">${unique.slice(0, NEWS_ROWS).map(one).join('')}</ul>
            ${rest.length ? `<details class="cm-more"><summary>${rest.length}건 더 보기</summary><ul class="cm-newslist">${rest.map(one).join('')}</ul></details>` : ''}</div>`;
    }

    /** '' when there is nothing or the file will not load: the reports panel stands without it. */
    const relatedNews = (commodity, iso) => load().then((doc) => newsHtml(doc, commodity, iso)).catch(() => '');

    /** Addresses already shown in that box, so the lists below do not repeat them. */
    const relatedUrls = (commodity, iso) => load().then((doc) => new Set(newsRows(doc, commodity, iso).map((r) => r.url))).catch(() => new Set());

    /** Card for one commodity; iso narrows it to one country. Empty string when there is nothing. */
    function cardHtml(doc, commodity, iso) {
        const { labels } = doc;
        const own = ownKey(commodity);
        const mine = (row) => (row.commodities.includes(own) || row.commodities.includes(commodity)) && (!iso || row.iso3 === iso);
        const measures = doc.measures.filter(mine)
            .sort((a, b) => String(b.events?.[0]?.date || '').localeCompare(String(a.events?.[0]?.date || '')));
        const signals = doc.signals.filter(mine);
        const pacts = (doc.agreements || []).filter((a) => a.commodities.includes(own) && (!iso || a.iso3s.includes(iso)));
        const pactsHtml = pacts.length ? `<p class="section-title cm-section">기업 간 협약 · 탈퇴 기업</p>
            <div class="stock-note">${UNREAD}정부 조치가 아니라 기업이 참여하는 자율 약속입니다.</div>
            ${pacts.map((a) => pactHtml(a, labels, (doc.agreement_news || []).filter((n) => n.agreement_ids.includes(a.id)))).join('')}` : '';
        if (!measures.length && !signals.length) return pactsHtml;
        const steps = measures.filter((m) => m.kind === 'government_measure');
        const factors = measures.filter((m) => m.kind === 'supply_factor');
        const body = capped(steps.map((m) => measureHtml(m, labels, !iso)), WORLD_ROWS, '건')
            + (iso && factors.length ? `<p class="cm-head">공급 변수 · 정부 조치 아님</p>${factors.map((m) => measureHtml(m, labels, false)).join('')}` : '');
        return `<p class="section-title">생산 조절 조치 · 부처별</p>
            ${glanceHtml(steps, pacts, labels)}
            <div class="stock-note">${steps.some((m) => !wasRead(m)) ? UNREAD : ''}정부가 내세운 명분과 수단입니다. 공급 방향은 해석입니다. 수출 규제는 수출통제 모니터에 있습니다.</div>
            ${body}${headlinesHtml(signals, labels, !iso)}${pactsHtml}`;
    }

    async function render(countryName = null) {
        const token = ++generation;
        const host = document.getElementById('news-content');
        if (!host || typeof currentCommodity === 'undefined' || !currentCommodity) return;
        host.querySelector('[data-commodity-measures]')?.remove();
        const commodity = currentCommodity;
        const iso = countryName ? countryCode(countryName) : null;
        let html;
        try {
            html = cardHtml(await load(), commodity, iso);
        } catch (_) {
            html = '<p class="section-title">생산 조절 조치</p><div class="stock-note">자료를 불러오지 못했습니다.</div>';
        }
        // The reader may have moved on while the file was loading.
        if (!html || token !== generation || currentCommodity !== commodity || (tradeFocusCountry || null) !== countryName) return;
        const slot = document.createElement('div');
        slot.dataset.commodityMeasures = '1';
        slot.className = 'stock-card cm-card';
        slot.innerHTML = html;
        host.appendChild(slot);
    }

    window.CommodityMeasures = { render, cardHtml, newsHtml, relatedNews, relatedUrls };
}());
