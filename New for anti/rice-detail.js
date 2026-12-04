/* Rice by kind on the rice trade view, under the world balance card.
 *
 * scripts/rice/build.py -> public/data/rice_v1.json (monthly, Actions):
 *   quality FAO FPMA export quotes for every rice FAO tracks, by quality tier
 *   prices  World Bank Pink Sheet grades (Thai 5% / 25% / A.1 broken, Viet 5%)
 *   spreads broken discount, Thai vs Viet 5%
 *   forms   world exports by HS 6-digit form (paddy / brown / milled / broken)
 *   korea   Korea's imports by form and supplier
 */
(() => {
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const pct = (v) => (v == null ? '' : `<span style="color:${v >= 0 ? '#86efac' : '#fdba74'}">${v >= 0 ? '+' : ''}${v.toFixed(1)}%</span>`);
    const usd = (v) => `$${Math.round(v).toLocaleString('en-US')}`;
    const month = (m) => { const [y, mm] = String(m).split('-'); return `${y}년 ${Number(mm)}월`; };
    const kt = (v) => `${Math.round(v).toLocaleString('ko-KR')}천 t`;
    const ton = (v) => (v >= 10000 ? kt(v / 1000) : `${Math.round(v).toLocaleString('ko-KR')} t`);
    let pending;
    let generation = 0;

    if (!document.querySelector('style[data-rice-style]')) {
        const css = document.createElement('style');
        css.dataset.riceStyle = '1';
        css.textContent = `
            [data-rice] .gb-line { display:flex; justify-content:space-between; gap:8px; font-size:13px; color:#e2e8f0; padding:5px 0; border-top:1px solid rgba(255,255,255,0.06); }
            [data-rice] details.gb-fold > summary { list-style:none; cursor:pointer; display:flex; justify-content:space-between; align-items:center; margin-top:10px; }
            [data-rice] details.gb-fold > summary::-webkit-details-marker { display:none; }
            [data-rice] details.gb-fold > summary .chev { color:#94a3b8; transition:transform .15s; }
            [data-rice] details.gb-fold[open] > summary .chev { transform:rotate(90deg); }
            [data-rice] .rc-bar { height:4px; border-radius:2px; background:rgba(56,189,248,0.55); margin:-2px 0 4px; }`;
        document.head.appendChild(css);
    }

    function load() {
        pending ||= fetch('/public/data/rice_v1.json', { cache: 'no-cache' })
            .then((r) => (r.ok ? r.json() : null)).catch(() => null);
        return pending;
    }

    // Each grade's 36 months on one shared scale, so the gaps read directly.
    const COLORS = { thai5: '#38bdf8', thai25: '#a78bfa', thai_a1: '#fdba74', viet5: '#86efac' };
    function chart(prices) {
        const keys = Object.keys(prices).filter((k) => prices[k].series?.length > 1);
        if (!keys.length) return '';
        const all = keys.flatMap((k) => prices[k].series.map((p) => p.usd_t));
        const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1, w = 300, h = 70;
        const months = prices[keys[0]].series.map((p) => p.month);
        const x = (m) => {
            const i = months.indexOf(m);
            return (i < 0 ? 0 : i) / (months.length - 1) * w;
        };
        const lines = keys.map((k) => {
            const pts = prices[k].series.map((p) => `${x(p.month).toFixed(1)},${(h - 4 - (p.usd_t - lo) / span * (h - 8)).toFixed(1)}`).join(' ');
            return `<polyline points="${pts}" fill="none" stroke="${COLORS[k] || '#cbd5e1'}" stroke-width="1.6" vector-effect="non-scaling-stroke"/>`;
        }).join('');
        return `<svg viewBox="0 0 ${w} ${h}" width="100%" height="${h}" preserveAspectRatio="none" style="display:block;margin:6px 0 2px;">${lines}</svg>
            <div class="stock-note" style="display:flex;justify-content:space-between;"><span>${esc(month(months[0]))}</span><span>${usd(lo)} ~ ${usd(hi)}</span><span>${esc(month(months[months.length - 1]))}</span></div>`;
    }

    // The Pink Sheet chart runs a month ahead of FAO; folded under the table.
    function pricesFold(doc) {
        const inner = pricesHtml(doc);
        if (!inner || !doc.quality?.tiers?.length) return inner;
        return `<details class="gb-fold"><summary><span class="trade-rank-group-head" style="margin:0;">주요 4등급 추이·가격차 (세계은행, 최신 월)</span><span class="chev">›</span></summary>${inner}</details>`;
    }

    function pricesHtml(doc) {
        const p = doc.prices || {};
        const keys = Object.keys(p);
        if (!keys.length) return '';
        const last = p[keys[0]].month;
        const rows = keys.map((k) => {
            const g = p[k];
            return `<div class="gb-line"><span><span style="color:${COLORS[k] || '#cbd5e1'};">●</span> ${esc(g.label_ko)}</span>
                <span><b>${usd(g.usd_t)}</b> <span class="stock-note">전월 ${pct(g.mom_pct)} · 전년 ${pct(g.yoy_pct)} · 5년 평균 대비 ${pct(g.vs_5y_pct)}</span></span></div>`;
        }).join('');
        const sp = Object.values(doc.spreads || {}).map((s) => `<div class="gb-line"><span>${esc(s.label_ko)}</span><span>${usd(s.usd_t)} <span class="stock-note">5년 평균 ${usd(s.avg_5y_usd_t)}</span></span></div>`).join('');
        return `<p class="trade-rank-group-head">쌀 종류별 수출 가격 (${esc(month(last))}, USD/t)</p>
            ${rows}
            ${chart(p)}
            ${sp}
            <div class="stock-note" style="margin-top:4px;">${esc(doc.price_source_ko || '')}</div>`;
    }

    // Price by quality: a short list of benchmark rices on top (q.headline),
    // then one folded block per tier (향미, 자포니카, 상품, 중품, 찐쌀, 찹쌀,
    // 싸라기), dearest first, each line with its gap to Thai 5%.
    function qualityHtml(q) {
        if (!q?.tiers?.length) return '';
        const gap = (v) => (v == null || v === 0 ? '' : ` <span class="stock-note">태국5% ${v > 0 ? '+' : '−'}$${Math.abs(v).toLocaleString('en-US')}</span>`);
        const chg = (i) => (i.mom_pct == null && i.yoy_pct == null ? ''
            : ` <span class="stock-note">${i.mom_pct != null ? `전월 ${pct(i.mom_pct)}` : ''}${i.mom_pct != null && i.yoy_pct != null ? ' · ' : ''}${i.yoy_pct != null ? `전년 ${pct(i.yoy_pct)}` : ''}</span>`);
        const line = (i, tag) => `<div class="gb-line" title="${esc(i.source_name)}"><span>${esc(i.label_ko)}${tag ? ` <span class="stock-note">${esc(tag)}</span>` : ''}${i.month !== q.month ? ` <span class="stock-note">${esc(month(i.month))}</span>` : ''}</span>
                <span><b>${usd(i.usd_t)}</b>${gap(i.vs_thai5_usd)}${chg(i)}</span></div>`;
        const all = q.tiers.flatMap((t) => t.items.map((i) => ({ ...i, tier_ko: t.short_ko || t.label_ko })));
        const top = (q.headline || []).map((l) => all.find((i) => i.label_ko === l)).filter(Boolean);
        const folds = q.tiers.map((t) => {
            const p = t.items.map((i) => i.usd_t);
            const range = p.length > 1 ? `${usd(Math.min(...p))}~${usd(Math.max(...p))}` : usd(p[0]);
            return `<details class="gb-fold" style="margin-top:2px;"><summary><span style="font-size:12px;color:#cbd5e1;">${esc(t.label_ko)} <span class="stock-note">${t.items.length}종 · ${range}</span></span><span class="chev">›</span></summary>
                ${t.items.map((i) => line(i)).join('')}${t.note_ko ? `<div class="stock-note" style="margin-top:2px;">${esc(t.note_ko)}</div>` : ''}</details>`;
        }).join('');
        return `<p class="trade-rank-group-head">품질별 쌀 가격 (${esc(month(q.month))}, USD/t)</p>
            ${top.map((i) => line(i, i.tier_ko)).join('')}
            <div class="stock-note" style="margin:8px 0 0;">등급별 전체 보기</div>
            ${folds}
            <div class="stock-note" style="margin-top:6px;">${esc(q.source_ko)}${q.note_ko ? `. ${esc(q.note_ko)}` : ''}</div>`;
    }

    function formsHtml(f) {
        if (!f?.forms?.length) return '';
        const body = f.forms.map((x) => {
            const ex = x.exporters.map((e) => `${esc(e.name_ko)} ${e.share_pct}%`).join(' · ');
            return `<div class="gb-line"><span>${esc(x.label_ko)} <span class="stock-note">HS ${esc(x.hs)}</span></span><span><b>${kt(x.kt)}</b> <span class="stock-note">${x.share_of_trade_pct}%</span></span></div>
                <div class="rc-bar" style="width:${Math.max(2, x.share_of_trade_pct)}%;"></div>
                <div class="stock-note">${ex}</div>`;
        }).join('');
        const yrs = f.years.length > 1 ? `${f.years[0]}~${f.years[f.years.length - 1]}년` : `${f.years[0]}년`;
        return `<details class="gb-fold"><summary><span class="trade-rank-group-head" style="margin:0;">형태별 세계 수출 (${esc(yrs)})</span><span class="chev">›</span></summary>
            ${body}
            <div class="stock-note" style="margin-top:4px;">${esc(f.note_ko)}</div></details>`;
    }

    function koreaHtml(k) {
        if (!k?.partners?.length) return '';
        const partners = k.partners.map((p) => `<div class="gb-line"><span>${esc(p.name_ko)}</span><span>${p.share_pct}% <span class="stock-note">${ton(p.t)}</span></span></div>`).join('');
        const forms = k.forms.map((x) => `<div class="gb-line"><span>${esc(x.label_ko)}</span><span>${ton(x.t)} <span class="stock-note">${x.share_pct}% · ${x.partners.slice(0, 3).map((p) => `${esc(p.name_ko)} ${p.share_pct}%`).join(', ')}</span></span></div>`).join('');
        const q = k.trq;
        const trq = q ? `<p class="trade-rank-group-head" style="margin-top:8px;">의무수입 물량 (TRQ, 연 ${ton(q.total_t)}, 관세 ${q.in_pct}% · 밖은 ${q.out_pct}%)</p>
            ${q.countries.map((c) => `<div class="gb-line"><span>${esc(c.name_ko)} <span class="stock-note">${c.share_pct}%</span></span><span>${ton(c.quota_t)} <span class="stock-note">${k.year}년 실제 ${ton(c.import_t)}${c.fill_pct != null ? ` (${c.fill_pct}%)` : ''}</span></span></div>`).join('')}
            <div class="gb-line"><span>나라 무관 (글로벌)</span><span>${ton(q.global_t)}</span></div>
            <div class="stock-note" style="margin-top:4px;">${esc(q.note_ko)}</div>
            <p class="trade-rank-group-head" style="margin-top:8px;">${k.year}년 수입 공급국</p>` : '';
        return `<details class="gb-fold"><summary><span class="trade-rank-group-head" style="margin:0;">한국 쌀 수입 (${k.year}년 ${ton(k.total_t)}${q ? ` · 의무수입 ${ton(q.total_t)}의 ${q.fill_pct}%` : ''})</span><span class="chev">›</span></summary>
            ${trq}${partners}
            <p class="trade-rank-group-head" style="margin-top:8px;">형태별</p>
            ${forms}
            <div class="stock-note" style="margin-top:4px;">${esc(k.source_ko)}. 한국 쌀 수입은 대부분 저율관세할당(TRQ) 물량입니다.</div></details>`;
    }

    async function render() {
        const token = ++generation;
        const host = document.getElementById('news-content');
        host?.querySelector('[data-rice]')?.remove();
        if (typeof currentCommodity === 'undefined' || currentCommodity !== 'rice') return;
        const doc = await load();
        if (token !== generation || currentCommodity !== 'rice' || !doc) return;
        const html = qualityHtml(doc.quality) + pricesFold(doc) + formsHtml(doc.forms) + koreaHtml(doc.korea);
        if (!html) return;
        const card = host?.querySelector('.trade-focus-card');
        if (!card) return;
        const slot = document.createElement('div');
        slot.dataset.rice = '1';
        slot.className = 'stock-card';
        slot.style.marginBottom = '10px';
        slot.innerHTML = html;
        // Under the world balance card when it is there (it may land later:
        // it also goes right after #futures-slot, so it ends up above this).
        const anchor = card.querySelector('[data-grain]') || card.querySelector('#futures-slot');
        if (anchor) anchor.after(slot); else card.prepend(slot);
    }

    window.RiceDetail = { render };
})();
