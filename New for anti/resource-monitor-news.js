// 자원 모니터 › 시장 기사 (window.ResourceMonitorNews)
//
// Data: resource_news_v1.json, picked by hand from open web search: articles by,
// or citing, the price reporting agencies (Argus, Platts, Fastmarkets, SMM ...).
//
// Only a link, our own one-line summary and who is cited. No article text and no
// price table. A figure is printed only from an article whose page was opened
// (`verified`); the rest carry 원문 미확인 and no figure.
(() => {
    let items;   // undefined = loading, null = failed
    let collected = '';
    let pending = null;
    const FIRST = 3;
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const load = () => {
        pending = pending || fetch('/public/data/resource_news_v1.json', { cache: 'no-cache' })
            .then((r) => { if (!r.ok) throw new Error(`news ${r.status}`); return r.json(); })
            .then((d) => { items = d.items; collected = d.collected; })
            .catch((e) => { console.error('[ResourceNews]', e); items = null; });
        return pending;
    };
    const dateKo = (d) => {
        if (!d) return '날짜 미확인';
        const [y, m, day] = d.split('-').map(Number);
        return `${y}. ${m}.${day ? ` ${day}.` : ''}`;
    };
    /** One article. The rail layer's articles have the same shape. */
    const rowHtml = (x) => `<li class="rm-news">
        <a href="${esc(x.url)}" target="_blank" rel="noopener" title="${esc(x.title)}">${esc(x.title_ko || x.title)}</a>
        <span class="rm-news-s">${esc(x.summary_ko)}</span>
        ${x.verified ? (x.figures || []).map((f) => `<span class="rm-news-s">${esc(f.label)} <b>${esc(f.value)} ${esc(f.unit)}</b> (${esc(f.as_of)}${f.agency ? `, ${esc(f.agency)}` : ''})</span>`).join('') : ''}
        <span class="rm-dim">${x.agency && x.agency !== x.outlet ? `${esc(x.agency)} 인용, ` : ''}${esc(x.outlet)} · ${dateKo(x.date)}${x.verified ? '' : ' · 원문 미확인'}</span></li>`;
    const pick = (commodity, { segment, iso } = {}) => (items || []).filter((x) => (commodity === 'oil_gas' ? x.commodities.some((c) => c === 'oil' || c === 'gas') : x.commodities.includes(commodity))
        && (!segment || x.segments.includes(segment)) && (!iso || x.countries.includes(iso)));
    /** Articles for a commodity, one supply-risk segment of it, or one country. Empty when there are none. */
    const listHtml = (commodity, where, label) => {
        if (items === null) return '<p class="rm-small rm-dim">시장 기사를 불러오지 못했습니다.</p>';
        const list = pick(commodity, where);
        if (!list.length) return '';
        const rest = list.slice(FIRST);
        return `<section class="rm-sec rm-news-sec"><h4>${esc(label)} 시장 기사</h4>
            <ul class="rm-news-l">${list.slice(0, FIRST).map(rowHtml).join('')}</ul>
            ${rest.length ? `<details class="rm-refs"><summary>${rest.length}건 더 보기</summary><ul class="rm-news-l">${rest.map(rowHtml).join('')}</ul></details>` : ''}
            <p class="rm-small rm-dim">가격 조사기관이 냈거나 조사기관을 인용한 기사입니다(${dateKo(collected)} 수집).${list.some((x) => !x.verified) ? ' 원문 미확인은 제목과 검색 결과만 보고 요약했다는 뜻입니다. 이런 기사의 수치는 싣지 않습니다.' : ''} 유료 기사는 일부만 보일 수 있습니다.</p></section>`;
    };
    window.ResourceMonitorNews = { load, ready: () => items !== undefined, listHtml, rowHtml, pick };
})();
