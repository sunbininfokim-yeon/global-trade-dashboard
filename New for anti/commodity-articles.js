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
    const TYPE_ORDER = ['issue', 'outlook', 'status', 'price', 'other'];
    const NOTE = {
        issue: '생산 중단, 사고, 쿼터, 관세처럼 공급·수요·교역을 바꾸는 일', outlook: '앞으로의 수급과 가격 예측', status: '이미 집계된 생산, 재고, 교역 수치와 정기 보고서',
        price: '가격 움직임과 시장 분위기', other: '투자, 탐사, 기술, 행사 등 수급에 바로 영향이 없는 소식',
    };
    const IMPACT = { tighter: ['decrease', '↓ 공급 감소'], looser: ['increase', '↑ 공급 증가'] };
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
        const [impact, impactKo] = IMPACT[r.impact] || [];
        const edge = r.supply_effect || impact;
        const effect = !r.supply_effect && impact ? `<span class="cm-pill cm-${impact}">${impactKo}</span>` : r.supply_effect ? `<span class="cm-pill cm-${esc(r.supply_effect)}">${ARROW[r.supply_effect] || ''} ${esc(d.effects[r.supply_effect] || r.supply_effect)}</span>` : '';
        const title = esc(r.title_ko || r.title);
        return `<li class="cm-news${edge ? ` cm-edge cm-edge-${esc(edge)}` : ''}">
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

    /**
     * Right pane of the resource monitor: one list per kind of news, supply events first.
     * v: { iso, key, type, facility: { id, name } | null, who, what }
     */
    function panelHtml(v, d = doc) {
        const goods = d && new Set(goodsOf(d, v.key));
        const rows = !d ? [] : v.iso ? forCountry(d, v.iso, v.key) : d.items.filter((r) => r.commodities.some((c) => goods.has(c)));
        const count = (t) => rows.filter((r) => r.type === t).length;
        const type = v.type && count(v.type) ? v.type : TYPE_ORDER.find(count) || TYPE_ORDER[0];
        const shown = rows.filter((r) => r.type === type);
        const site = d && v.facility ? forFacility(d, v.facility.id) : [];
        return `<div class="cm-card"><p class="section-title">${esc(v.who)} ${esc(v.what)} 기사·보고서</p>
            ${!d ? waiting() : `${site.length ? `<p class="cm-head">${esc(v.facility.name)} 관련 ${site.length}건</p>${listHtml(d, site, v.iso, false)}` : ''}
            <div class="ec-filters" role="group" aria-label="기사 종류">${TYPE_ORDER.map((t) => `<button type="button" class="ec-filter${t === type ? ' is-on' : ''}" aria-pressed="${t === type}" data-ca-type="${t}"${count(t) ? '' : ' disabled'}>${esc(d.types[t])}<span>${count(t)}</span></button>`).join('')}</div>
            <p class="cm-meta">${NOTE[type]}</p>
            ${shown.length ? listHtml(d, shown, v.iso, !!v.iso) : '<p class="rm-small rm-dim">모아 둔 자료가 없습니다. 소식이 없다는 뜻은 아닙니다.</p>'}
            <p class="rm-small rm-dim">제목만 보고 자동으로 나눈 결과라 틀릴 수 있습니다. 공급 방향은 해석입니다. 수출 규제 공고는 수출통제 모니터에 있습니다.</p>`}</div>`;
    }

    let host = null; // { el, view(): v, pick(facilityId) }
    let picked = null;
    let last = '';
    /** Repaint when the country, commodity or facility on the left has changed. */
    function paint(force = false) {
        if (!host) return;
        const v = { ...host.view(), type: picked };
        const now = JSON.stringify([v.iso, v.key, v.facility?.id, picked, !!doc, failed]);
        if (now === last && !force) return;
        last = now;
        host.el.innerHTML = panelHtml(v);
        host.el.closest('.right-pane')?.scrollTo?.(0, 0);
    }
    function mount(el, view, pick) {
        host = { el, view, pick };
        last = '';
        if (!el.dataset.wired) {
            el.dataset.wired = '1';
            el.addEventListener('click', (e) => {
                const b = e.target.closest('button');
                if (b?.dataset.caType) { picked = b.dataset.caType; paint(); }
                else if (b?.dataset.rmFac) host?.pick(b.dataset.rmFac);
            });
        }
        if (!doc) load().then(() => paint());
    }
    const unmount = () => { host = null; };
    window.CommodityArticles = { mount, unmount, paint, panelHtml };
}());
