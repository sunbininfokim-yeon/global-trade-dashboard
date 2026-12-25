/**
 * 공용 기사 묶음 (window.CommodityArticles)
 *
 * One pool for the trade screens and the resource monitor, written by
 * scripts/commodity_articles/build.py from the reports, news and government
 * steps already collected. The resource monitor must not grow a collector of
 * its own: add a source to scripts/commodity_reports and it shows in both.
 */
(function () {
    'use strict';
    const URL_DATA = '/public/data/commodity_articles_v1.json';
    const SHOWN = 12;
    const KIND = { official: '기관 자료', news: '뉴스', measure: '조치 이력' };
    const ARROW = { increase: '↑', decrease: '↓', mixed: '↕', unclear: '·', deferred: '→' };
    let doc = null;
    let failed = false;
    let pending = null;

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const load = () => {
        pending ||= fetch(URL_DATA, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw Error('unavailable'); return r.json(); })
            .then((d) => { if (d.schema_version !== 'commodity_articles_v1') throw Error('schema'); doc = d; failed = false; })
            .catch((e) => { console.warn('[commodity-articles]', e); failed = true; pending = null; });
        return pending;
    };
    /** Article commodities behind one resource-monitor menu. */
    const goodsOf = (d, key) => (key === 'oil_gas' ? ['oil', 'gas'] : [key]).flatMap((k) => d.goods[k] || [k]);
    const forCountry = (d, iso, key) => {
        const goods = new Set(goodsOf(d, key));
        return d.items.filter((r) => r.countries.includes(iso) && r.commodities.some((c) => goods.has(c)));
    };
    const forFacility = (d, id) => d.items.filter((r) => r.facilities?.some((f) => f.id === id));

    function rowHtml(d, r, iso, chips) {
        const seen = new Set();
        const sites = chips ? (r.facilities || []).filter((f) => f.iso3 === iso && !seen.has(f.name) && seen.add(f.name)) : [];
        const effect = r.supply_effect ? `<span class="cm-pill cm-${esc(r.supply_effect)}">${ARROW[r.supply_effect] || ''} ${esc(d.effects[r.supply_effect] || r.supply_effect)}</span>` : '';
        const title = esc(r.title_ko || r.title);
        return `<li class="cm-news${r.supply_effect ? ` cm-edge cm-edge-${esc(r.supply_effect)}` : ''}">
            <div class="cm-top">${effect}<span class="cm-when">${esc(r.date)}</span><span class="cm-country">${KIND[r.kind] || ''}</span></div>
            ${/^https?:\/\//.test(r.url) ? `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer">${title}</a>` : title}
            <span class="cm-meta">${esc(r.agency)}</span>${sites.map((f) => `<button type="button" class="ec-filter" data-rm-fac="${esc(f.id)}">${esc(f.name)}</button>`).join('')}</li>`;
    }
    function listHtml(d, rows, iso, chips) {
        const one = (r) => rowHtml(d, r, iso, chips);
        const rest = rows.slice(SHOWN);
        return `<ul class="cm-newslist">${rows.slice(0, SHOWN).map(one).join('')}</ul>${rest.length ? `<details class="cm-more"><summary>${rest.length}건 더 보기</summary><ul class="cm-newslist">${rest.map(one).join('')}</ul></details>` : ''}`;
    }
    const waiting = () => (failed ? '<p class="rm-small rm-dim">기사를 불러오지 못했습니다.</p>' : '<p class="ec-empty">기사를 불러오는 중…</p>');

    /** Country tab of the resource monitor. */
    function countryHtml(iso, key, d = doc) {
        const rows = d ? forCountry(d, iso, key) : [];
        return `<section class="rm-sec"><h4>기사·발표${d ? ` ${rows.length}건` : ''}</h4>
            ${!d ? waiting() : rows.length ? listHtml(d, rows, iso, true) : '<p class="rm-small rm-dim">모아 둔 기사가 없습니다. 소식이 없다는 뜻은 아닙니다.</p>'}
            <p class="rm-small rm-dim">무역 화면과 같은 자료입니다. 공급 방향은 해석입니다. 수출 규제 공고는 수출통제 모니터에 있습니다.</p></section>`;
    }
    /** Facility page. Nothing linked means no section. */
    function facilityHtml(id, iso, d = doc) {
        const rows = d ? forFacility(d, id) : [];
        return rows.length ? `<section class="rm-sec"><h4>이 시설 관련 기사 ${rows.length}건</h4>${listHtml(d, rows, iso, false)}
            <p class="rm-small rm-dim">제목의 이름, 국가, 품목이 모두 맞을 때만 자동으로 연결합니다.</p></section>` : '';
    }
    window.CommodityArticles = { load, ready: () => !!doc, countryHtml, facilityHtml };
}());
