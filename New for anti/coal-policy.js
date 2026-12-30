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
    const { esc, strong } = window.CardFormat;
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

    const figure = (x) => `${x.before_ko ? `<small>${esc(x.before_ko)}</small> ` : ''}${esc(x.value_ko)}${x.after_ko ? ` <small>${esc(x.after_ko)}</small>` : ''}`;
    const figuresHtml = (rows) => (rows?.length ? `<dl class="cm-figures">${rows.map((x) => `<div><dd>${figure(x)}</dd><dt>${esc(x.label_ko)}</dt></div>`).join('')}</dl>` : '');

    // A line each, earliest exit first; the sentence behind it opens on click.
    function regionsHtml(rows, labels) {
        const year = (row) => row.target_year || 9999;
        return [...new Set(rows.map((row) => row.region_ko))].map((region) => {
            const mine = rows.filter((row) => row.region_ko === region).sort((a, b) => (a.status === 'exited') - (b.status === 'exited') || year(a) - year(b));
            return `<details class="cm-region"><summary>${esc(region)} ${mine.length}개국</summary>
                ${mine.map((row) => `<details class="cm-row"><summary><b class="cm-name">${esc(row.country_ko)}</b>${pill(row, labels)}${row.figures?.length ? `<b class="cm-num">${figure(row.figures[0])}</b>` : ''}</summary>
                    <p class="cm-text">${strong(row.headline_ko)}</p>${figuresHtml(row.figures)}</details>`).join('')}</details>`;
        }).join('');
    }

    /** One country, or every researched country. Only the answer shows; the rest opens on click. */
    function cardHtml(doc, iso) {
        const rows = doc.countries.filter((row) => !iso || row.iso3 === iso);
        if (!rows.length) return '';
        const dates = [...new Set(rows.map((r) => r.as_of || doc.as_of))].sort();
        const note = `<p class="cm-meta"><span class="cm-aux">보조 자료 · 원문 확인 전</span> · ${esc([dates[0], dates.at(-1)].filter((d, i, a) => a.indexOf(d) === i).join(' ~ '))} 조사 기준</p>`;
        if (!iso) {
            const count = (...statuses) => rows.filter((r) => statuses.includes(r.status)).length;
            const [done, dated] = [count('exited'), count('legislated', 'announced')];
            return `<p class="section-title">국가별 석탄 로드맵</p>
                <div class="cm-glance"><span class="cm-pill cm-active">종료 완료 ${done}개국</span><span class="cm-pill cm-active">종료 연도 제시 ${dated}개국</span><span class="cm-pill">미정·후퇴·증설 ${rows.length - done - dated}개국</span></div>
                ${regionsHtml(rows, doc.labels)}${note}`;
        }
        const row = rows[0];
        return `<p class="section-title">석탄 로드맵 · ${esc(row.country_ko)}</p>
            <div class="cm-top">${pill(row, doc.labels)}</div>
            <p class="cm-text cm-lead">${strong(row.headline_ko)}</p>
            ${figuresHtml(row.figures)}
            <details class="cm-more"><summary>자세히 보기 · 출처 ${row.sources.length}건</summary>
                ${phasesHtml(row.phases)}
                ${row.points.map((p) => `<p class="cm-text"><span class="cm-key">${esc(p.label_ko)}</span> ${strong(p.text_ko)}</p>`).join('')}
                <div class="cm-src">${row.sources.map((s) => `${link(s.url, s.label)} (${esc(BASIS[s.basis] || '')})`).join('<br>')}</div>
                <p class="cm-meta">석탄 제재와 수출입 규제는 <a href="/export_controls">수출통제 모니터</a>에 있습니다.</p>
            </details>${note}`;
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
        const above = host.previousElementSibling;
        (above?.dataset.coalInventory ? above : host).before(slot);
        const leave = new MutationObserver(() => {
            if (slot.isConnected && currentCommodity === 'thermal_coal' && tradeFocusCountry === countryName) return;
            slot.remove();
            leave.disconnect();
        });
        leave.observe(host, { childList: true });
    }

    window.CoalPolicy = { render, cardHtml };
}());
