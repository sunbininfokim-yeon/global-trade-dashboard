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
    const HEADLINES = 5;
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
    const ARROW = { increase: '↑', decrease: '↓', mixed: '↕', unclear: '·', deferred: '→' };
    const names = (table, keys) => (keys || []).map((k) => table?.[k] || k).join(' · ');

    const badges = (row, labels) => `<span class="cm-badge">${esc(labels.lever[row.lever] || row.lever)}</span>
        <span class="cm-badge">${esc(labels.scope[row.scope] || row.scope)}</span>
        <span class="cm-badge cm-${esc(row.supply_effect)}">${esc(ARROW[row.supply_effect] || '')} ${esc(labels.effect[row.supply_effect] || row.supply_effect)}</span>`;

    function measureHtml(m, labels, open) {
        const events = m.events || [];
        const last = events[0];
        const who = (m.issuers || []).join(' · ');
        return `<details class="cm-item"${open ? ' open' : ''}>
            <summary><b>${esc(m.name_ko)}</b> <span class="cm-local">${esc(m.name_local)}</span>
                <span class="cm-when">${last ? `최근 ${esc(last.date)}` : '발동 기록 미조사'}</span>
                <span class="cm-who">${esc([who, `명분 ${names(labels.grounds, m.grounds)}`, `${ARROW[m.supply_effect]} ${labels.effect[m.supply_effect]}`].filter(Boolean).join(' · '))}</span></summary>
            <div class="cm-badges">${badges(m, labels)}</div>
            <p class="cm-text">${esc(m.summary_ko)}</p>
            ${events.length ? `<ul class="cm-events">${events.map((e) => `<li>${esc(e.date)} · ${link(e.url, e.title_ko)} <span class="cm-basis">${esc(BASIS[e.basis] || '')}</span></li>`).join('')}</ul>` : ''}
            ${m.schedule?.length ? `<p class="cm-text">예정</p><ul class="cm-events">${m.schedule.map((s) => `<li>${esc(s.date)} · ${esc(s.title_ko)}</li>`).join('')}</ul>` : ''}
            <div class="cm-src">${m.confirmed ? `공식 확인 ${esc(m.last_verified)}` : '<span class="cm-aux">보조 · 원문 확인 전</span> 현재 효력 미확인'}
                ${m.effect_basis === 'editorial' ? ' · 공급 영향은 해석' : ''}${m.legal_basis ? ` · 근거 ${esc(m.legal_basis)}` : ''}<br>
                출처 ${(m.sources || []).map((s) => `${link(s.url, s.label)} (${esc(BASIS[s.basis] || '')})`).join(' · ')}</div>
        </details>`;
    }

    function headlinesHtml(rows, labels, withCountry) {
        if (!rows.length) return '';
        const one = (s) => `<li>${esc(s.date)} ${withCountry ? `<b>${esc(s.country_ko)}</b> · ` : ''}${link(s.url, s.title_ko || s.title)}
            <span class="cm-basis">${esc([s.agency, names(labels.grounds, s.grounds), labels.lever[s.lever], labels.effect[s.supply_effect]].filter(Boolean).join(' · '))}</span></li>`;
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
        const rows = (type) => (group(type).length ? `<p class="cm-text"><b>${esc(labels.pact_change[type])}</b></p><ul class="cm-events">${group(type).map((c) => `<li>
            <b>${esc(c.company)}</b> · ${esc(c.date || '날짜 미확인')} · ${link(c.url, c.note_ko)} <span class="cm-basis">${esc(BASIS[c.basis] || '')}</span></li>`).join('')}</ul>` : '');
        return `<details class="cm-item">
            <summary><b>${esc(a.name_ko)}</b> <span class="cm-local">${esc(a.name_local)}</span>
                <span class="cm-who">${esc([labels.pact_kind[a.kind], labels.pact_status[a.status], exits ? `탈퇴 ${exits}곳` : '확인된 탈퇴 없음'].join(' · '))}</span></summary>
            <p class="cm-text">약속: ${esc(a.promise_ko)}${a.since ? ` (${esc(a.since)}~)` : ''}</p>
            <p class="cm-text">${esc(a.summary_ko)}</p>
            ${['exit', 'site_exit', 'deviation', 'join'].map(rows).join('')}
            ${a.members?.length || a.member_note_ko ? `<p class="cm-text"><b>참여</b> ${esc([a.members?.join(', '), a.member_note_ko].filter(Boolean).join(' · '))}</p>` : ''}
            ${news.length ? `<p class="cm-text"><b>탈퇴 관련 기사</b> <span class="cm-aux">보조 · 자동 탐지</span></p><ul class="cm-events">${news.slice(0, HEADLINES).map((n) => `<li>${esc(n.date)} ${link(n.url, n.title_ko || n.title)} <span class="cm-basis">${esc(n.agency)}</span></li>`).join('')}</ul>` : ''}
            <div class="cm-src"><span class="cm-aux">보조 · 원문 확인 전</span> 전체 명단이 아닐 수 있음<br>출처 ${a.sources.map((s) => `${link(s.url, s.label)} (${esc(BASIS[s.basis] || '')})`).join(' · ')}</div>
        </details>`;
    }

    /** Card for one commodity; iso narrows it to one country. Empty string when there is nothing. */
    function cardHtml(doc, commodity, iso) {
        const { labels } = doc;
        // Steel product menus (열연, 후판...) share the mills' measures; scrap is its own market.
        const own = commodity.startsWith('steel_') && commodity !== 'steel_scrap' ? 'steel' : commodity;
        const mine = (row) => (row.commodities.includes(own) || row.commodities.includes(commodity)) && (!iso || row.iso3 === iso);
        const measures = doc.measures.filter(mine)
            .sort((a, b) => String(b.events?.[0]?.date || '').localeCompare(String(a.events?.[0]?.date || '')));
        const signals = doc.signals.filter(mine);
        const pacts = (doc.agreements || []).filter((a) => a.commodities.includes(own) && (!iso || a.iso3s.includes(iso)));
        const pactsHtml = pacts.length ? `<p class="section-title cm-section">기업 간 협약 · 탈퇴 기업</p>
            <div class="stock-note">정부 조치가 아니라 기업이 스스로 맺은 약속입니다.</div>
            ${pacts.map((a) => pactHtml(a, labels, (doc.agreement_news || []).filter((n) => n.agreement_ids.includes(a.id)))).join('')}` : '';
        if (!measures.length && !signals.length) return pactsHtml;
        const steps = measures.filter((m) => m.kind === 'government_measure');
        const factors = measures.filter((m) => m.kind === 'supply_factor');
        let body;
        if (iso) {
            body = steps.map((m, i) => measureHtml(m, labels, i === 0)).join('')
                + (factors.length ? `<p class="cm-head">공급 변수 · 정부 조치 아님</p>${factors.map((m) => measureHtml(m, labels, false)).join('')}` : '');
        } else {
            const byCountry = new Map();
            steps.forEach((m) => byCountry.set(m.country_ko, [...(byCountry.get(m.country_ko) || []), m]));
            body = [...byCountry].map(([country, rows]) => `<p class="cm-head">${esc(country)}</p>${rows.map((m) => measureHtml(m, labels, false)).join('')}`).join('');
        }
        return `<p class="section-title">생산 조절 조치 · 부처별</p>
            <div class="stock-note">안전·환경 등 정부가 내세운 명분과 수단입니다. 실제 의도를 판단하지 않습니다. 수출 규제는 수출통제 모니터에 있습니다.</div>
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

    window.CommodityMeasures = { render, cardHtml };
}());
