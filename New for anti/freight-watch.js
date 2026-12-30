/**
 * Transport-cost news for one commodity: sea freight, ports, rail, barges, and
 * local articles that quote the price publishers (Argus, McCloskey, Platts).
 *
 * Headline and link only. Numbers appear only for series that are free to
 * republish; a price quoted inside an article is never shown as our figure.
 *
 * Data: public/data/freight_watch_v1.json (scripts/freight_watch/freight.py)
 * Styles: commodity-measures.css
 */
(function () {
    'use strict';

    const URL_DATA = '/public/data/freight_watch_v1.json';
    const SHOWN = 4;
    const ARROW = { up: '↑', down: '↓', disrupted: '!', unclear: '·' };
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const link = (url, text) => (/^https?:\/\//i.test(String(url || '')) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>` : esc(text));

    let pending = null;
    let generation = 0;
    const load = () => {
        pending ||= fetch(URL_DATA, { cache: 'no-cache' }).then((r) => {
            if (!r.ok) throw Error('unavailable');
            return r.json();
        }).then((doc) => {
            if (doc.schema_version !== 'freight_watch_v1') throw Error('schema');
            return doc;
        }).catch((error) => { pending = null; throw error; });
        return pending;
    };

    const fmt = (v) => Number(v).toLocaleString('ko-KR', { maximumFractionDigits: 1 });

    function rateHtml(s, credits) {
        const [day, value] = s.points.at(-1);
        const before = s.points.at(-2)?.[1];
        const change = before ? ((value - before) / before) * 100 : null;
        const credit = credits[s.id] || {};
        return `<div class="cm-item"><div class="cm-top"><b class="cm-name">${esc(s.name_ko)}</b></div>
            <p class="cm-text"><b>${esc(fmt(value))}</b> ${esc(s.unit_ko)}${change == null ? '' : ` <span class="cm-basis">${Math.abs(change) < 0.05 ? '직전과 거의 같음' : `직전 대비 ${change > 0 ? '+' : ''}${esc(fmt(change))}%`}</span>`}</p>
            <p class="cm-meta">${esc(day)}${s.status === 'ok' ? '' : ' · 수집 실패, 마지막 확인값'} · ${link(credit.page_url, credit.publisher_ko)} · ${esc(credit.basis_ko)}</p></div>`;
    }

    function articleHtml(a, labels) {
        const quoted = [a.cites.length ? `${a.cites.join(', ')} 인용` : '', a.cites_by_search.length ? `${a.cites_by_search.join('·')} 인용 기사 검색 결과` : ''];
        return `<li class="cm-news cm-edge"><div class="cm-top"><span class="cm-pill">${esc(ARROW[a.direction])} ${esc(labels.direction[a.direction])}</span><span class="cm-when">${esc(a.date)}</span></div>
            ${link(a.url, a.title_ko || a.title)}<span class="cm-meta">${esc([a.outlet, ...quoted, a.wide ? '운송 전반 (이 품목 특정 아님)' : ''].filter(Boolean).join(' · '))}</span></li>`;
    }

    /** '' when there is nothing for this commodity (and country). */
    function cardHtml(doc, commodity, iso) {
        const own = commodity.startsWith('steel_') && commodity !== 'steel_scrap' ? 'steel' : commodity;
        const mine = (row) => (row.commodities.includes(commodity) || row.commodities.includes(own)) && (!iso || row.countries.includes(iso));
        const rates = doc.open_rates.filter(mine);
        const articles = doc.articles.filter(mine);
        if (!rates.length && !articles.length) return '';
        const groups = Object.entries(doc.labels.kind).map(([kind, name]) => [name, articles.filter((a) => a.kind === kind)]).filter(([, rows]) => rows.length);
        return `<p class="section-title">운송비 · 시세 인용 기사</p>
            <div class="stock-note"><span class="cm-aux">보조 자료 · 제목만 보고 분류</span><br>기사는 제목과 링크만 싣습니다. 기사에 인용된 유료 시세는 옮기지 않습니다.</div>
            ${rates.map((s) => rateHtml(s, doc.credits)).join('')}
            ${groups.map(([name, rows]) => `<p class="cm-head">${esc(name)} ${rows.length}건</p><ul class="cm-newslist">${rows.slice(0, SHOWN).map((a) => articleHtml(a, doc.labels)).join('')}</ul>
                ${rows.length > SHOWN ? `<details class="cm-more"><summary>${rows.length - SHOWN}건 더 보기</summary><ul class="cm-newslist">${rows.slice(SHOWN).map((a) => articleHtml(a, doc.labels)).join('')}</ul></details>` : ''}`).join('')}`;
    }

    async function render(countryName = null) {
        const token = ++generation;
        const host = document.getElementById('news-content');
        host?.querySelector('[data-freight-watch]')?.remove();
        if (!host || typeof currentCommodity === 'undefined' || !currentCommodity) return;
        const commodity = currentCommodity;
        let html;
        try {
            html = cardHtml(await load(), commodity, countryName ? countryCode(countryName) : null);
        } catch (_) {
            return; // Supplementary: the panel stands without it.
        }
        // The reader may have moved on while the file was loading.
        if (!html || token !== generation || currentCommodity !== commodity || (tradeFocusCountry || null) !== countryName) return;
        const slot = document.createElement('div');
        slot.dataset.freightWatch = '1';
        slot.className = 'stock-card cm-card';
        slot.innerHTML = html;
        host.appendChild(slot);
    }

    window.FreightWatch = { render, cardHtml };
}());
