/**
 * 공용 기사 묶음 (window.CommodityArticles)
 *
 * Right pane of the resource monitor: every article and report about the place,
 * commodity or site chosen on the left, sorted by kind of news. Supply issues are
 * shown as events, each with its headlines folded under it.
 *
 * Data: commodity_articles_v1.json, joined by scripts/commodity_articles/build.py from
 * what the reports, facility-news and measures steps collected. Add a source to one of
 * those; a screen must not read a news file of its own.
 */
(function () {
    'use strict';
    const URL_DATA = '/public/data/commodity_articles_v1.json';
    const SHOWN = 12;
    const EVENTS_SHOWN = 8;
    const FRESH_DAYS = 7;
    const TOPIC_DAYS = 14;
    const TOPICS_SHOWN = 6;
    const KIND = { official: '기관 자료', news: '뉴스', measure: '조치 이력', control: '수출통제' };
    const TYPE_ORDER = ['issue', 'outlook', 'status', 'price', 'other'];
    const NOTE = {
        issue: '생산 중단, 사고, 쿼터, 관세처럼 공급·수요·교역을 바꾸는 일을 사건별로 묶었습니다.', outlook: '앞으로의 수급과 가격 예측', status: '이미 집계된 생산, 재고, 교역 수치와 정기 보고서',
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
    const goodsOf = (d, key) => new Set((key === 'oil_gas' ? ['oil', 'gas'] : [key]).flatMap((k) => d.goods[k] || [k]));
    /** Articles for the view: a commodity, or the power stations / ports it asks for. */
    function rowsFor(d, v) {
        if (v.all) return d.items.filter((r) => !v.iso || r.countries.includes(v.iso));
        const goods = goodsOf(d, v.key);
        return d.items.filter((r) => {
            if (v.iso && !r.countries.includes(v.iso)) return false;
            const site = v.kind && r.facilities?.some((f) => f.kind === v.kind && (!v.iso || f.iso3 === v.iso));
            return v.kind === 'power' ? site : site || r.commodities.some((c) => goods.has(c));
        });
    }
    const link = (r) => {
        const title = esc(r.title_ko || r.title);
        return /^https?:\/\//.test(r.url) ? `<a href="${esc(r.url)}" target="_blank" rel="noopener noreferrer" title="${esc(r.title)}">${title}</a>` : title;
    };
    const more = (rows, first, one, wrap) => `${wrap(rows.slice(0, first).map(one).join(''))}${rows.length > first ? `<details class="cm-more"><summary>${rows.length - first}건 더 보기</summary>${wrap(rows.slice(first).map(one).join(''))}</details>` : ''}`;

    function sitesHtml(r, iso) {
        const seen = new Set();
        const sites = (r.facilities || []).filter((f) => (!iso || f.iso3 === iso) && !seen.has(f.name) && seen.add(f.name));
        return sites.slice(0, 3).map((f) => `<button type="button" class="ec-filter" data-ca-site="${esc(f.id)}">${esc(f.name)}</button>`).join('');
    }
    function rowHtml(d, r, iso) {
        const [impact, impactKo] = IMPACT[r.impact] || [];
        const edge = r.supply_effect || impact;
        const effect = r.supply_effect ? `<span class="cm-pill cm-${esc(r.supply_effect)}">${ARROW[r.supply_effect] || ''} ${esc(d.effects[r.supply_effect] || r.supply_effect)}</span>`
            : impact ? `<span class="cm-pill cm-${impact}">${impactKo}</span>` : '';
        return `<li class="cm-news${edge ? ` cm-edge cm-edge-${esc(edge)}` : ''}">
            <div class="cm-top">${effect}<span class="cm-when">${esc(r.date || '날짜 미확인')}</span><span class="cm-country">${KIND[r.kind] || ''}</span></div>
            ${link(r)}${r.summary_ko ? `<span class="cm-meta">${esc(r.summary_ko)}</span>` : ''}<span class="cm-meta">${esc(r.agency)}${r.unread ? ' · 원문 미확인' : ''}${r.topic ? ` · ${esc((d.topics || []).find((t) => t.id === r.topic)?.name_ko || '')}` : ''}</span>${sitesHtml(r, iso)}</li>`;
    }
    const listHtml = (d, rows, iso) => more(rows, SHOWN, (r) => rowHtml(d, r, iso), (x) => `<ul class="cm-newslist">${x}</ul>`);

    const place = (d, v, iso) => v.nameOf && !['WLD', 'EUU'].includes(iso) ? v.nameOf(iso) : d.country_names[iso] || iso;
    /** Which way supply moves for the reader's country, else for buyers elsewhere, else as told. */
    const mainEffect = (e, iso) => {
        const s = (e.effects || []).filter((x) => x.side === 'supply');
        return s.find((x) => x.where === iso) || s.find((x) => x.where === 'WLD') || s[0];
    };
    function eventHtml(d, e, rows, v) {
        const lead = e.stage === 'ended' ? null : mainEffect(e, v.iso);
        const edge = lead ? (lead.dir === 'down' ? 'decrease' : 'increase') : null;
        const effects = (e.effects || []).map((x) => `<span class="cm-pill cm-${x.side === 'supply' ? (x.dir === 'down' ? 'decrease' : 'increase') : 'active'}">${esc(place(d, v, x.where))} ${x.side === 'supply' ? '공급' : '수요'} ${x.dir === 'down' ? '↓' : '↑'}</span>`).join('');
        const control = rows.find((r) => r.kind === 'control');
        const news = rows.filter((r) => r !== control);
        const one = (r) => `<li><span class="cm-when">${esc(r.date)}</span> ${link(r)} <span class="cm-basis">${esc(r.agency)}</span></li>`;
        const site = rows.find((r) => r.facilities?.length);
        return `<article class="cm-news${edge ? ` cm-edge cm-edge-${edge}` : ''}">
            <div class="cm-top"><span class="cm-pill">${esc(d.stages[e.stage])}</span><b class="cm-name">${esc(e.name_ko)}</b></div>
            <span class="cm-meta">${esc([v.all ? e.commodities.slice(0, 3).map((c) => d.commodity_labels?.[c] || c).join('·') : '', v.iso ? '' : e.countries.map((c) => place(d, v, c)).join('·'), d.causes[e.cause], e.size ? `제목에 적힌 규모: ${e.size}` : '', control ? '수출통제 모니터 등재' : '', e.told ? `최근 보도는 ‘${d.stages[e.told]}’` : '', control && !news.length ? `시작 ${e.last}` : `최근 ${e.last}`].filter(Boolean).join(' · '))}</span>
            ${effects ? `<div class="cm-top">${effects}</div>` : ''}${site ? sitesHtml(site, v.iso) : ''}
            ${control ? `<details class="cm-more"><summary>조치 내용</summary><p class="cm-text">${esc(control.summary_ko)}</p><p class="cm-meta">${control.basis === 'reported' ? '보도 기준 · ' : ''}출처 ${link({ ...control, title: control.agency, title_ko: null })}</p></details>` : ''}
            ${news.length ? `<details class="cm-more"><summary>기사 ${news.length}건</summary><ul class="cm-events">${news.map(one).join('')}</ul></details>` : ''}</article>`;
    }
    const LEVEL = { 3: ['핵심', 'cm-decrease'], 2: ['중요', 'cm-active'], 1: ['참고', ''] };
    /** How much an issue matters to the goods on screen: { w: 1-3, why }, the highest where several are shown. */
    function weigh(d, id, v) {
        const t = (d.topics || []).find((x) => x.id === id);
        const goods = goodsOf(d, v.key);
        return Object.entries(t?.weights || {}).filter(([c]) => v.all || goods.has(c)).map(([, x]) => x).sort((a, b) => b.w - a.w)[0] || { w: 0, why: '' };
    }
    function issuesHtml(d, rows, v) {
        const byEvent = new Map();
        for (const r of rows) if (r.event) byEvent.set(r.event, [...(byEvent.get(r.event) || []), r]);
        // The stored score counts any watched issue as one point; here it counts for what it means to these goods.
        const rank = (e) => e.score + (e.topic ? weigh(d, e.topic, v).w - 1 : 0);
        const events = d.events.filter((e) => byEvent.has(e.id)).map((e) => [rank(e), e]).sort((a, b) => b[0] - a[0]).map((x) => x[1]);
        const loose = rows.filter((r) => !byEvent.has(r.event));
        // Events rank by importance, so news not yet grouped would sink below them all: this week's comes first.
        const since = new Date(Date.parse(d.generated_at) - FRESH_DAYS * 864e5).toISOString().slice(0, 10);
        const fresh = loose.filter((r) => r.date >= since).map((r) => [r.topic ? weigh(d, r.topic, v).w : 0, r]).sort((a, b) => b[0] - a[0] || b[1].date.localeCompare(a[1].date)).map((x) => x[1]);
        const rest = loose.filter((r) => r.date < since);
        return `${fresh.length ? `<p class="cm-head">새로 들어온 기사</p>${listHtml(d, fresh, v.iso)}${events.length ? '<p class="cm-head">사건별로 묶은 이슈</p>' : ''}` : ''}${events.length ? more(events, EVENTS_SHOWN, (e) => eventHtml(d, e, byEvent.get(e.id), v), (x) => x) : ''}
            ${rest.length ? `${events.length || fresh.length ? '<p class="cm-head">아직 묶지 않은 기사</p>' : ''}${listHtml(d, rest, v.iso)}` : ''}`;
    }

    /** What the trade watches here: each issue with its latest news, and plainly when there is none. */
    function topicsHtml(d, v) {
        const goods = goodsOf(d, v.key);
        const since = new Date(Date.parse(d.generated_at) - TOPIC_DAYS * 864e5).toISOString().slice(0, 10);
        const all = (d.topics || []).filter((t) => (!v.iso || t.iso3.includes(v.iso)) && (v.all || t.commodities.some((c) => goods.has(c))))
            .map((t) => ({ ...t, rows: d.items.filter((r) => r.topic === t.id && r.kind !== 'control' && r.date >= since) }))
            .map((t) => ({ ...t, level: weigh(d, t.id, v) }))
            .sort((a, b) => !!b.rows.length - !!a.rows.length || b.level.w - a.level.w || b.rows.length - a.rows.length);
        if (!all.length) return '';
        const one = (t) => `<details class="cm-more"><summary>${LEVEL[t.level.w] ? `<span class="cm-pill ${LEVEL[t.level.w][1]}">${LEVEL[t.level.w][0]}</span> ` : ''}<b class="cm-name">${esc(t.name_ko)}</b> <span class="cm-basis">${esc([v.iso ? '' : t.iso3.slice(0, 3).map((c) => place(d, v, c)).join('·'), t.rows.length ? `${t.rows.length}건 · 최근 ${t.rows[0].date}` : '최근 기사 없음'].filter(Boolean).join(' · '))}</span></summary>
            <p class="cm-meta">${esc(t.why_ko)}${t.level.why ? ` 비중 근거: ${esc(t.level.why)}.` : ''}</p>${t.rows.length ? `<ul class="cm-events">${t.rows.slice(0, SHOWN).map((r) => `<li><span class="cm-when">${esc(r.date)}</span> ${link(r)} <span class="cm-basis">${esc(r.agency)}</span></li>`).join('')}</ul>` : ''}</details>`;
        return `<div class="cm-card"><p class="section-title">${esc(v.who)} 챙겨 볼 이슈</p><p class="cm-meta">업계가 주로 보는 이슈와 최근 ${TOPIC_DAYS}일 기사입니다. 핵심·중요·참고는 이 품목 공급에 미치는 크기이며, 일부는 판단입니다.</p>${more(all, TOPICS_SHOWN, one, (x) => x)}</div>`;
    }

    /** v: { iso, key, kind: 'power' | 'port' | null, type, site: id | null, who, what, nameOf } */
    function panelHtml(v, d = doc) {
        const title = `<p class="section-title">${esc(v.who)} ${v.all ? '전체 품목' : esc(v.what)} 기사·보고서</p>`;
        if (!d) return `<div class="cm-card">${title}${failed ? '<p class="rm-small rm-dim">기사를 불러오지 못했습니다.</p>' : '<p class="ec-empty">기사를 불러오는 중…</p>'}</div>`;
        const rows = rowsFor(d, v);
        const count = (t) => rows.filter((r) => r.type === t).length;
        const type = v.type && count(v.type) ? v.type : TYPE_ORDER.find(count) || TYPE_ORDER[0];
        const shown = rows.filter((r) => r.type === type);
        const own = v.site ? d.items.filter((r) => r.facilities?.some((f) => f.id === v.site)) : [];
        const siteName = own[0]?.facilities.find((f) => f.id === v.site).name;
        return `${topicsHtml(d, v)}<div class="cm-card">${v.site ? `<p class="section-title">${own.length ? `${esc(siteName)} 기사 ${own.length}건` : '이 시설 기사'}</p>
                ${own.length ? listHtml(d, own, '-') : '<p class="rm-small rm-dim">연결된 기사를 찾지 못했습니다. 소식이 없다는 뜻은 아닙니다.</p>'}` : ''}
            ${title}
            <div class="ec-filters" role="group" aria-label="품목 범위">${[['', v.what], ['1', '전체 품목']].map(([k, name]) => `<button type="button" class="ec-filter${!!k === !!v.all ? ' is-on' : ''}" aria-pressed="${!!k === !!v.all}" data-ca-all="${k}">${esc(name)}</button>`).join('')}</div>
            <div class="ec-filters" role="group" aria-label="기사 종류">${TYPE_ORDER.map((t) => `<button type="button" class="ec-filter${t === type ? ' is-on' : ''}" aria-pressed="${t === type}" data-ca-type="${t}"${count(t) ? '' : ' disabled'}>${esc(d.types[t])}<span>${count(t)}</span></button>`).join('')}</div>
            <p class="cm-meta">${NOTE[type]}</p>
            ${!shown.length ? '<p class="rm-small rm-dim">모아 둔 자료가 없습니다. 소식이 없다는 뜻은 아닙니다.</p>' : type === 'issue' ? issuesHtml(d, shown, v) : listHtml(d, shown, v.iso)}
            <p class="rm-small rm-dim">제목만 보고 자동으로 나누고 묶은 결과라 틀릴 수 있습니다. 진행 단계와 공급 방향은 해석입니다. 원문을 확인하세요.</p></div>`;
    }

    let host = null; // { el, view(): v, pick(siteId) }
    let picked = null;
    let allFor = null; // the commodity whose view was widened to all; choosing another narrows it again
    let last = '';
    /** Repaint when what is chosen on the left has changed. */
    function paint() {
        if (!host) return;
        const v = { ...host.view(), type: picked };
        const chosen = `${v.key}|${v.kind || ''}`;
        if (allFor !== chosen) allFor = null;
        v.all = !!allFor;
        const now = JSON.stringify([v.iso, v.key, v.kind, v.site, v.all, picked, !!doc, failed]);
        if (now === last) return;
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
                else if (b?.dataset.caAll !== undefined) { const v = host.view(); allFor = b.dataset.caAll ? `${v.key}|${v.kind || ''}` : null; paint(); }
                else if (b?.dataset.caSite) host?.pick(b.dataset.caSite);
            });
        }
        if (!doc) load().then(paint);
    }
    const unmount = () => { host = null; };
    window.CommodityArticles = { mount, unmount, paint, panelHtml };
}());
