/**
 * National coal roadmaps for the thermal-coal trade view: when coal power
 * ends, if it does, and what the country plans for output.
 *
 * Kept apart from commodity-measures.js: a roadmap is a plan, a measure is a
 * step already taken. Sanctions stay in the export controls monitor.
 * Nothing is drawn for a country nobody has looked at.
 *
 * Data: public/data/coal_policy_v1.json (kept by hand). Styles: commodity-measures.css
 */
(function () {
    'use strict';

    const URL_DATA = '/public/data/coal_policy_v1.json';
    const TONE = { legislated: 'active', announced: 'active', exited: 'active', retreat: 'weakened' };
    const BASIS = { official: '공식', official_unread: '정부 문서 · 원문 확인 전', reported: '보도' };
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const link = (url, text) => (/^https?:\/\//i.test(String(url || '')) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>` : esc(text));

    let pending = null;
    let generation = 0;
    const load = () => {
        pending ||= fetch(URL_DATA, { cache: 'no-cache' }).then((r) => {
            if (!r.ok) throw Error('unavailable');
            return r.json();
        }).then((doc) => {
            if (doc.schema_version !== 'coal_policy_v1') throw Error('schema');
            return doc;
        }).catch((error) => { pending = null; throw error; });
        return pending;
    };

    const pill = (row, labels) => `<span class="cm-pill cm-${esc(TONE[row.status] || 'neutral')}">${esc([row.target_year, labels[row.status]].filter(Boolean).join(' · '))}</span>`;

    function phasesHtml(rows) {
        if (!rows.length) return '';
        const max = Math.max(...rows.map((p) => p.units));
        return `<ul class="cm-phases">${rows.map((p) => `<li><span class="cm-when">${esc(p.period)}</span>
            <span class="cm-bar" style="width:${Math.round((p.units / max) * 45)}%"></span><b>${esc(p.units)}기</b>
            <span class="cm-basis">${esc(p.note_ko)}</span></li>`).join('')}</ul>`;
    }

    // Countries still burning coal get a line each, earliest exit first; the ones that are done share one.
    function regionsHtml(rows, labels) {
        const regions = [...new Set(rows.map((row) => row.region_ko))];
        const year = (row) => row.target_year || 9999;
        return regions.map((region) => {
            const mine = rows.filter((row) => row.region_ko === region).sort((a, b) => year(a) - year(b));
            const done = mine.filter((row) => row.status === 'exited');
            return `<details class="cm-region" open><summary>${esc(region)} ${mine.length}개국</summary>
                ${done.length ? `<div class="cm-chips cm-exited"><span class="cm-when">${esc(labels.exited)}</span>${done.map((row) => `<span class="cm-chip">${esc([row.country_ko, row.target_year].filter(Boolean).join(' '))}</span>`).join('')}</div>` : ''}
                ${mine.filter((row) => row.status !== 'exited').map((row) => `<article class="cm-item"><div class="cm-top">${pill(row, labels)}<b class="cm-name">${esc(row.country_ko)}</b></div>
                    <p class="cm-text">${esc(row.headline_ko)}</p></article>`).join('')}</details>`;
        }).join('');
    }

    /** One country in full, or every researched country in one line each. */
    function cardHtml(doc, iso) {
        const rows = doc.countries.filter((row) => !iso || row.iso3 === iso);
        if (!rows.length) return '';
        const dates = [...new Set(rows.map((r) => r.as_of || doc.as_of))].sort();
        const note = `<div class="stock-note"><span class="cm-aux">보조 자료 · 원문 확인 전</span><br>${esc([dates[0], dates.at(-1)].filter((d, i, a) => a.indexOf(d) === i).join(' ~ '))} 조사 기준</div>`;
        if (!iso) {
            return `<p class="section-title">국가별 석탄 로드맵</p>${note}
                ${regionsHtml(rows, doc.labels)}
                <p class="cm-meta">국가를 누르면 단계별 계획과 출처가 나옵니다. 조사한 ${rows.length}개국만 실었습니다.</p>`;
        }
        const row = rows[0];
        return `<p class="section-title">석탄 로드맵 · ${esc(row.country_ko)}</p>${note}
            <article class="cm-item"><div class="cm-top">${pill(row, doc.labels)}</div>
                <p class="cm-text"><b>${esc(row.headline_ko)}</b></p>
                ${phasesHtml(row.phases)}
                <details class="cm-more"><summary>세부 계획 · 출처 ${row.sources.length}건</summary>
                ${row.points.map((p) => `<p class="cm-text"><span class="cm-key">${esc(p.label_ko)}</span> ${esc(p.text_ko)}</p>`).join('')}
                <p class="cm-meta">석탄 제재와 수출입 규제는 <a href="/export_controls">수출통제 모니터</a>에 있습니다.</p><div class="cm-src">${row.sources.map((s) => `${link(s.url, s.label)} (${esc(BASIS[s.basis] || '')})`).join('<br>')}</div></details>
            </article>`;
    }

    async function render(countryName = null) {
        const token = ++generation;
        const host = document.getElementById('news-content');
        document.querySelector('[data-coal-policy]')?.remove();
        if (!host || typeof currentCommodity === 'undefined' || currentCommodity !== 'thermal_coal') return;
        let html;
        try {
            html = cardHtml(await load(), countryName ? countryCode(countryName) : null);
        } catch (_) {
            html = '<p class="section-title">석탄 로드맵</p><div class="stock-note">자료를 불러오지 못했습니다.</div>';
        }
        // The reader may have moved on while the file was loading.
        if (!html || token !== generation || currentCommodity !== 'thermal_coal' || (tradeFocusCountry || null) !== countryName) return;
        const slot = document.createElement('div');
        slot.dataset.coalPolicy = '1';
        slot.className = 'stock-card cm-card';
        slot.innerHTML = html;
        // The world list is long, so it stays below the rankings.
        if (!countryName) return void host.insertBefore(slot, host.querySelector('[data-commodity-measures]'));
        // On a country screen the roadmap opens the panel, above stocks and trade
        // figures. That is outside #news-content, so it has to leave with the view.
        (host.parentNode.querySelector('[data-coal-inventory]') || host).before(slot);
        const leave = new MutationObserver(() => {
            if (slot.isConnected && currentCommodity === 'thermal_coal' && tradeFocusCountry === countryName) return;
            slot.remove();
            leave.disconnect();
        });
        leave.observe(host, { childList: true });
    }

    window.CoalPolicy = { render, cardHtml };
}());
