// 자원 모니터 › 시설별 뉴스와 나라 정책 (window.ResourceMonitorFacilityNews)
//
// facility_news_v1.json (scripts/facility_news, daily): headline, link, outlet and
// date tied to one mine / field / plant / power station / port.
// commodity_measures_v1.json: government measures. They belong to a country and a
// commodity, not to a site, and the heading says so.
//
// Export controls and sanctions stay in 수출통제 모니터: measures that mention them are skipped.
(() => {
    let news;      // undefined = loading, null = failed
    let measures;
    let pending = null;
    const bySite = new Map();
    const FIRST = 4;
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const get = (p) => fetch(`/public/data/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });
    const load = () => {
        pending = pending || Promise.all([
            get('facility_news_v1.json').then((d) => {
                news = d;
                for (const x of d.items) for (const id of x.facilities) bySite.set(id, [...(bySite.get(id) || []), x]);
            }).catch((e) => { console.error('[FacilityNews]', e); news = null; }),
            get('commodity_measures_v1.json').then((d) => { measures = d; }).catch((e) => { console.error('[FacilityNews] measures', e); measures = null; }),
        ]);
        return pending;
    };
    const TOPIC = { accident: '사고', labor: '노동', output: '생산', investment: '투자', ownership: '지분', permit: '허가', environment: '환경', price_trade: '거래' };
    const dateKo = (d) => d.split('-').map(Number).join('. ') + '.';
    const rowHtml = (x, sites = []) => `<li class="rm-news"><a href="${esc(x.url)}" target="_blank" rel="noopener" title="${esc(x.title)}">${esc(x.title_ko || x.title)}</a>
        ${sites.slice(0, 3).map((id) => `<button type="button" class="rm-link rm-news-f" data-rm-nsite="${esc(id)}">${esc(news.sites[id][0])}</button>`).join('')}${sites.length > 3 ? `<span class="rm-dim">외 ${sites.length - 3}곳 · </span>` : ''}
        <span class="rm-dim">${TOPIC[x.topic] ? `${TOPIC[x.topic]} · ` : ''}${esc(x.outlet)} · ${dateKo(x.date)}</span></li>`;
    const more = (rows) => (rows.length > FIRST ? `<details class="rm-refs"><summary>${rows.length - FIRST}건 더 보기</summary><ul class="rm-news-l">${rows.slice(FIRST).join('')}</ul></details>` : '');
    const NOTE = '제목은 기계 번역이며 제목만 보고 시설과 연결했습니다. 내용은 원문을 확인하세요.';

    const siteHtml = (id) => {
        if (news === undefined) return '<h4>이 시설 뉴스</h4><p class="rm-small rm-dim">불러오는 중…</p>';
        if (news === null) return '<h4>이 시설 뉴스</h4><p class="rm-small rm-dim">뉴스를 불러오지 못했습니다.</p>';
        const rows = (bySite.get(id) || []).map((x) => rowHtml(x));
        return `<h4>이 시설 뉴스 <span class="rm-tag rm-tag-fac">이 시설만</span></h4>${rows.length
            ? `<ul class="rm-news-l">${rows.slice(0, FIRST).join('')}</ul>${more(rows)}<p class="rm-small rm-dim">${NOTE}</p>`
            : '<p class="rm-small rm-dim">연결된 기사를 찾지 못했습니다(소식이 없다는 뜻은 아닙니다).</p>'}`;
    };

    // Resource-monitor commodity -> names the measures file uses.
    const ALSO = { coal: ['thermal_coal', 'met_coal'], uranium_ore: ['uranium_ore', 'uranium'], oil: ['oil', 'light_oils'] };
    const CONTROLS = /수출 ?(?:금지|통제|제한|규제|쿼터|할당|허가|중단|관세)|제재/;
    const LEVELS = { in_force: '시행 중', needs_review: '확인 중' };
    const policyHtml = (iso, goods, nameOf) => {
        const want = new Set(goods.flatMap((c) => ALSO[c] || [c]));
        const rows = (measures?.measures || []).filter((m) => m.iso3 === iso && m.commodities.some((c) => want.has(c)) && !CONTROLS.test(`${m.name_ko} ${m.summary_ko}`));
        if (!rows.length) return '';
        return `<h4>${esc(nameOf(iso))}의 관련 정책 <span class="rm-tag">나라 단위</span></h4>
            ${rows.map((m) => {
                const e = m.events?.[0];
                return `<details class="rm-refs"><summary>${esc(m.name_ko)} <span class="rm-dim">${esc(measures.labels.lever[m.lever] || '')}${LEVELS[m.status] ? ` · ${LEVELS[m.status]}` : ''}</span></summary>
                    <p class="rm-small">${esc(m.summary_ko)}</p>${e ? `<p class="rm-small rm-dim">최근: <a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.title_ko)}</a> · ${esc(e.date || '')}${e.basis === 'reported' ? ' · 보도' : ''}</p>` : ''}
                    <p class="rm-small rm-dim">확인일 ${esc(m.last_verified || '미상')}</p></details>`;
            }).join('')}
            <p class="rm-small rm-dim">나라와 품목에 대한 정책이며 이 시설에 적용된다고 확인한 것은 아닙니다.</p>`;
    };

    /** Latest site news for a country or the world: pick(site) says which sites count. */
    const latestHtml = (title, pick) => {
        if (!news) return '';
        const rows = [];
        for (const x of news.items) {
            const sites = x.facilities.filter((id) => news.sites[id] && pick(news.sites[id]));
            if (sites.length) rows.push(rowHtml(x, sites));
            if (rows.length >= 24) break;
        }
        return rows.length ? `<section class="rm-sec rm-news-sec"><h4>${esc(title)}</h4><ul class="rm-news-l">${rows.slice(0, FIRST).join('')}</ul>${more(rows)}<p class="rm-small rm-dim">${NOTE}</p></section>` : '';
    };
    const count = (id) => (bySite.get(id) || []).length;
    const site = (id) => news?.sites[id];
    window.ResourceMonitorFacilityNews = { load, ready: () => news !== undefined && measures !== undefined, siteHtml, policyHtml, latestHtml, count, site };
})();
