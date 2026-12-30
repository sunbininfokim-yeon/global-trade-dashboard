/* Coal reference prices for the thermal-coal trade view.
 *
 * Two official series, shown as what they are: Indonesia's HBA (a government
 * reference price set twice a month, four calorific grades) and the World
 * Bank's monthly Newcastle / Richards Bay averages. Neither is a futures
 * price and they are not comparable with each other, so they sit as separate
 * rows under one note instead of being merged into one number.
 * Data: public/data/coal_prices_v1.json (scripts/coal_prices/collect.py).
 */
(() => {
    let pending;
    let generation = 0;
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (v, digits = 2) => (typeof v === 'number' && Number.isFinite(v)
        ? v.toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—');
    const dayMs = 86400000;
    // Kept here, not in style.css: the rows are this module's own, and the
    // futures card's colours (#86efac / #fca5a5) are reused for up and down.
    if (!document.querySelector('style[data-coal-prices-style]')) {
        const css = document.createElement('style');
        css.dataset.coalPricesStyle = '1';
        css.textContent = `
            [data-coal-prices] details.stock-item > summary { list-style: none; }
            [data-coal-prices] details.stock-item > summary::-webkit-details-marker { display: none; }
            [data-coal-prices] details.stock-item > summary .nm::after { content: ' ▾'; color: #7dd3fc; font-size: 10px; }
            [data-coal-prices] details.stock-item:not([open]) > summary .nm::after { content: ' ▸'; }
            [data-coal-prices] .up { color: #86efac; }
            [data-coal-prices] .down { color: #fca5a5; }
            [data-coal-inventory] { overflow-wrap: anywhere; container-type: inline-size; }
            [data-coal-inventory] .stock-row { display: inline-grid; width: calc(100% - 16px); gap: 4px; grid-template-columns: minmax(0, 1fr) auto; }
            [data-coal-inventory] .stock-row .nm { white-space: normal; }
            [data-coal-inventory] .stock-note { color: #a8b7ca; }
            @container (max-width: 180px) {
                [data-coal-inventory] .stock-row { grid-template-columns: minmax(0, 1fr); }
                [data-coal-inventory] .spark2-wrap { display: none; }
            }`;
        document.head.appendChild(css);
    }
    const days = (iso) => (Date.now() - new Date(`${iso}T00:00:00Z`).getTime()) / dayMs;
    // Which country's screen shows which row. The world view shows them all.
    const COUNTRY_ROWS = { Indonesia: ['hba'], Australia: ['coal_australian'], 'South Africa': ['coal_south_african'] };
    const WB_LABEL = {
        coal_australian: '뉴캐슬 연료탄 (호주산) · 세계은행 월평균',
        coal_south_african: '리처즈베이 연료탄 (남아공산) · 세계은행 월평균',
    };
    // The Pink Sheet series are the two export benchmarks, f.o.b. at these ports.
    const WB_PORT = { coal_australian: '호주 뉴캐슬항', coal_south_african: '남아공 리처즈베이항' };

    // A line drawn across a hole in the history would invent the values in between,
    // so a chart only covers the unbroken stretch that ends at the latest reading.
    const trailingRun = (items, follows) => {
        let from = items.length - 1;
        while (from > 0 && follows(items[from - 1], items[from])) from -= 1;
        return items.slice(Math.max(from, 0));
    };
    const nextMonth = (a, b) => (Number(b.label.slice(0, 4)) * 12 + Number(b.label.slice(5, 7))) - (Number(a.label.slice(0, 4)) * 12 + Number(a.label.slice(5, 7))) === 1;
    const nextHalf = (a, b) => (new Date(`${b.label}T00:00:00Z`) - new Date(`${a.end}T00:00:00Z`)) / dayMs <= 3 && b.label > a.end;

    const monthLabel = (period) => `${period.slice(0, 4)}년 ${Number(period.slice(5, 7))}월`;
    const halfMonth = (start, end) => {
        const m = Number(start.slice(5, 7));
        const first = Number(start.slice(8, 10)) < 15;
        return `${start.slice(0, 4)}년 ${m}월 ${first ? '전반' : '후반'} (${start.slice(5).replace('-', '.')}–${end.slice(5).replace('-', '.')})`;
    };
    const staleNote = (stale) => (stale ? ' · <span style="color:#fcd34d">오래된 값 — 새 고시를 아직 읽지 못했습니다</span>' : '');
    const chartFor = (points, unit, label) => (typeof sparkChartHtml === 'function' && points.length > 1
        ? sparkChartHtml({ points, unit, formatValue: (v) => fmt(v), ariaLabel: label }) : '');

    // Indonesia's row. ICI4 (Argus/Coalindo, ~4,200 GAR) is a paid index with no
    // free source, so the row is the nearest official price, HBA II (4,100 GAR),
    // and says so rather than wearing the ICI4 name.
    function hbaRows(hba, staleAfter) {
        const periods = (hba?.periods || []).filter((p) => p.grades?.some((g) => g.name === 'HBA II'));
        if (!periods.length) {
            return `<div class="stock-item"><div class="stock-note">인도네시아 HBA II를 아직 읽지 못했습니다${hba?.error ? ` (${esc(hba.error)})` : ''}.</div></div>`;
        }
        const last = periods[periods.length - 1];
        const g = last.grades.find((x) => x.name === 'HBA II');
        const stale = days(last.end) > staleAfter || hba.status === 'error';
        const ended = days(last.end) > 0;
        const series = periods.map((p) => ({ label: p.start, end: p.end, value: p.grades.find((x) => x.name === 'HBA II').usd_per_t }));
        const gaps = series.some((pt, i) => i && !nextHalf(series[i - 1], pt));
        const up = (g.change_pct ?? 0) >= 0;
        const chg = g.change_pct == null ? '' : ` · 직전 고시 대비 <span class="${up ? 'up' : 'down'}">${up ? '+' : ''}${fmt(g.change_pct)}%</span>`;
        return `<details class="stock-item"><summary style="cursor:pointer;padding:6px 0"><span class="stock-row" style="display:inline-grid;width:calc(100% - 14px);grid-template-columns:minmax(0,1fr) auto"><span class="nm">인도네시아 HBA II · 4,100 GAR</span><span class="vl">$${fmt(g.usd_per_t)}<em>/톤</em></span></span>
            <span class="stock-note" style="display:block">${esc(halfMonth(last.start, last.end))} 고시${chg}${staleNote(stale)}${ended && !stale ? ' · 다음 고시는 아직 공개 문서에 없음' : ''}</span></summary>
            <div class="stock-note">※ ICI4(인도네시아 석탄지수 4, 약 4,200 GAR)와 가장 유사한 인도네시아 정부 기준가격입니다 ·
            <a style="color:#7dd3fc" href="${esc(last.url)}" target="_blank" rel="noopener noreferrer">${last.source_kind === 'official_release' ? '인도네시아 에너지부 공식 보도자료' : last.source_kind === 'press'
                ? `언론 보도${last.decree ? `(장관결정문 ${esc(last.decree)} 인용)` : ''}`
                : (last.decree ? `장관결정문 ${esc(last.decree)}` : '고시 원문')}</a></div>
            ${chartFor(series, ' $/톤', 'HBA II 고시 추이') || '<div class="stock-note">고시 이력이 쌓이는 중입니다.</div>'}
            ${periods.some((p) => p.source_kind === 'press') ? '<div class="stock-note">결정문 PDF를 읽지 못한 기간은 결정문을 인용한 언론 보도 값으로 채웠습니다(행마다 출처 링크는 데이터 파일에 있음).</div>' : ''}
            ${gaps ? '<div class="stock-note">빠진 반월이 있어 선은 확인된 고시끼리 이은 것입니다.</div>' : ''}
            ${periods[0].start < '2025-03-01' ? '<div class="stock-note">2025년 3월 전은 월 1회 고시(2025년 3월부터 반월 고시로 바뀌었고 산정 방식도 달라짐)입니다.</div>' : ''}
        </details>`;
    }

    function worldBankRow(series, staleAfter, status) {
        const pts = series.points || [];
        if (!pts.length) return '';
        const [period, value] = pts[pts.length - 1];
        const prev = pts.length > 1 ? pts[pts.length - 2][1] : null;
        const stale = days(`${period}-28`) > staleAfter;
        const pct = prev ? Math.round(((value - prev) / prev) * 1000) / 10 : null;
        const up = (pct ?? 0) >= 0;
        const history = trailingRun(pts.slice(-60).map(([label, v]) => ({ label, value: v })), nextMonth);
        return `<details class="stock-item"><summary style="cursor:pointer;padding:6px 0"><span class="stock-row" style="display:inline-grid;width:calc(100% - 14px);grid-template-columns:minmax(0,1fr) auto"><span class="nm">${esc(WB_LABEL[series.id] || series.label_ko)}</span><span class="vl">$${fmt(value)}<em>/톤</em></span></span>
            <span class="stock-note" style="display:block">${esc(monthLabel(period))} 평균${pct == null ? '' : ` · 전월 대비 <span class="${up ? 'up' : 'down'}">${up ? '+' : ''}${fmt(pct, 1)}%</span>`}${staleNote(stale || status === 'error')}</span></summary>
            <div class="stock-note">${WB_PORT[series.id] ? `${esc(WB_PORT[series.id])} 수출 기준(본선인도) · ` : ''}원자료 ‘${esc(series.source_name)}’${series.definition ? ` — ${esc(series.definition)}` : ''}</div>
            ${chartFor(history, ' $/톤', `${series.label_ko} 월평균 최근 ${history.length}개월`)}
        </details>`;
    }

    function getCoalData() {
        pending ||= fetch('/public/data/coal_prices_v1.json', { cache: 'no-cache' }).then((response) => {
            if (!response.ok) throw Error('unavailable');
            return response.json();
        }).catch((error) => { pending = null; throw error; });
        return pending;
    }

    function stockDayLabel(series, point) {
        if (point.date_kind === 'publication') return `${point.period} 발표 · 관측일 미공개`;
        return series.frequency === 'monthly' ? `${point.period.slice(0, 7)} 월말` : point.period;
    }

    function inventoryRow(series) {
        const points = series.observations || [];
        const last = points.at(-1);
        const header = `${esc(series.name)} · ${esc(series.scope)}`;
        if (!last) return `<p class="stock-note">${header} · 재고 자료를 확보하지 못했습니다.</p>`;
        const unit = ' 만 톤';
        const stock = (value) => fmt(value / 1e4, 1);
        const follows = series.frequency === 'daily'
            ? (a, b) => Date.parse(b.label) - Date.parse(a.label) === dayMs
            : nextMonth;
        const ordered = series.frequency === 'announcement' ? [] : trailingRun(
            points.map((point) => ({label: point.period, value: point.tonnes})), follows,
        );
        const previous = ordered.at(-2);
        const change = previous && previous.value > 0 ? (last.tonnes / previous.value - 1) * 100 : null;
        const deltaLabel = series.frequency === 'daily' ? '전일' : '전월';
        const stale = days(last.period) > series.stale_days;
        const status = series.status === 'error' ? ' · 수집 실패 · 마지막 확인값'
            : stale ? ' · 최신 공표 확인 필요' : '';
        const availability = last.coverage_days != null ? ` · 발표 기준 사용 가능 ${fmt(last.coverage_days, 0)}일`
            : last.norm_pct != null ? ` · CEA 적정 재고 기준의 ${fmt(last.norm_pct, 0)}%` : '';
        const link = last.source_url || series.source_url;
        const chart = typeof sparkChartHtml === 'function' && ordered.length > 1
            ? sparkChartHtml({points: ordered, unit, formatValue: stock, ariaLabel: `${series.name} 석탄 재고 추이`}) : '';
        return `<details class="stock-item">
            <summary style="cursor:pointer;padding:6px 0">
                <span class="stock-row" style="display:inline-flex;justify-content:space-between;width:calc(100% - 18px)">
                    <span class="nm">${esc(series.name)}</span><span class="vl">${last.approximate ? '약 ' : ''}${stock(last.tonnes)}<em style="font-size:12px;font-weight:700;color:#e2e8f0">${unit}</em></span>
                </span>
                <span class="stock-note" style="display:block">${esc(series.scope)} · ${esc(stockDayLabel(series, last))}${availability}${status}</span>
            </summary>
            <p class="stock-note">${change == null ? '' : `${deltaLabel} 대비 ${change > 0 ? '+' : ''}${fmt(change, 1)}% · `}
                ${series.note ? `${esc(series.note)} · ` : ''}<a href="${esc(link)}" style="color:#7dd3fc" target="_blank" rel="noopener noreferrer">${esc(series.source)}</a>
            </p>${chart}
        </details>`;
    }

    function initInventory() {
        const news = document.getElementById('news-content');
        const title = document.getElementById('current-view-title');
        if (!news || !title) return;
        const slot = document.createElement('div');
        slot.dataset.coalInventory = '1';
        slot.className = 'stock-card';
        slot.hidden = true;
        news.before(slot);
        let selectedKey;
        async function sync() {
            const thermal = typeof currentCommodity !== 'undefined' && currentCommodity === 'thermal_coal';
            const country = thermal && typeof tradeFocusCountry !== 'undefined' ? tradeFocusCountry : null;
            const key = thermal ? (country ? countryCode(country) : '') : null;
            if (key === selectedKey) return;
            selectedKey = key;
            slot.hidden = !thermal;
            if (!thermal) return;
            // One country's stocks sit above its trade; the world list is background, so it goes last.
            if (country) news.before(slot); else news.after(slot);
            slot.textContent = '석탄 재고를 불러오는 중…';
            try {
                const data = await getCoalData();
                if (key !== selectedKey) return;
                const series = (data.inventory?.series || []).filter((row) => !key || row.country === key);
                // Nothing to say for this country: no card.
                slot.hidden = !series.length;
                slot.innerHTML = `<p class="section-title">발전소 석탄 재고</p>
                    ${series.map(inventoryRow).join('')}
                    <div class="stock-note">기준일과 조사 범위는 국가마다 다릅니다. 항만·광산 재고는 포함하지 않습니다.</div>`;
                if (typeof wireSparkCharts === 'function') wireSparkCharts(slot);
            } catch (_) {
                if (key === selectedKey) slot.textContent = '석탄 재고를 불러오지 못했습니다.';
            }
        }
        // Retain the card while the trade map replaces its own news content.
        const observer = new MutationObserver(sync);
        observer.observe(news, {childList: true});
        observer.observe(title, {childList: true});
        sync();
    }

    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', initInventory, {once: true});
    else initInventory();

    async function render(countryName = null) {
        const token = ++generation;
        if (typeof currentCommodity === 'undefined' || currentCommodity !== 'thermal_coal') return;
        const host = document.getElementById('news-content');
        if (!host) return;
        host.querySelector('[data-coal-prices]')?.remove();
        // A country screen only gets the price that is that country's own.
        const key = countryName ? (typeof resolveCountry === 'function' ? resolveCountry(countryName)?.label : null) : null;
        const wanted = countryName ? (COUNTRY_ROWS[key] || COUNTRY_ROWS[countryName] || []) : ['hba', 'coal_australian', 'coal_south_african'];
        if (!wanted.length) return;
        const slot = document.createElement('div');
        slot.dataset.coalPrices = '1';
        slot.className = 'stock-card';
        slot.textContent = '석탄 기준가격을 불러오는 중…';
        // World view: right under the futures card, whose note says there is no free
        // futures price -- this is what stands in for it.
        const anchor = countryName ? null : host.querySelector('#futures-slot');
        if (anchor) anchor.after(slot); else host.appendChild(slot);
        try {
            const data = await getCoalData();
            if (token !== generation || !slot.isConnected || currentCommodity !== 'thermal_coal' || (tradeFocusCountry || null) !== countryName) return;
            if (data.schema_version !== 'coal_prices_v1') throw Error('schema');
            const stale = data.stale_after_days || {};
            const wb = data.worldbank || {};
            const parts = [];
            if (wanted.includes('hba')) parts.push(hbaRows(data.hba, stale.hba ?? 24));
            (wb.series || []).filter((s) => wanted.includes(s.id)).forEach((s) => parts.push(worldBankRow(s, stale.worldbank ?? 80, wb.status)));
            if (!parts.length) { slot.remove(); return; }
            const link = (href, text) => `<a style="color:#7dd3fc" href="${esc(href)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
            const sources = [];
            if (wanted.includes('hba') && data.hba?.source_url) sources.push(link(data.hba.source_url, '인도네시아 ESDM'));
            if (parts.length > (wanted.includes('hba') ? 1 : 0) && wb.source_url) sources.push(`${link(wb.source_url, 'World Bank Pink Sheet')} (CC BY 4.0)`);
            slot.innerHTML = `<p class="section-title">석탄 기준가격 · 선물가 아님</p>
                <div class="stock-note">공식 기준가격과 월평균 지수입니다. 실시간 시세가 아니며, 열량·산정 방식이 달라 서로 직접 비교할 수 없습니다.</div>
                ${parts.join('')}
                <div class="stock-note">출처 · ${sources.join(' · ')}</div>`;
            if (typeof wireSparkCharts === 'function') wireSparkCharts(slot);
        } catch (_) {
            if (slot.isConnected) slot.textContent = '석탄 기준가격을 불러오지 못했습니다.';
        }
    }
    window.CoalPrices = { render };
})();

// The calculator shares the coal entry point, but its availability does not
// depend on a successful reference-price or Comtrade request.
import('./coal-procurement.mjs?v=5').catch((error) => {
    console.warn('[coal procurement] calculator unavailable', error);
}).finally(() => {
    // Quick search sits above the detailed calculator, so load it second.
    import('./coal-quick-search.mjs?v=3').catch((error) => {
        console.warn('[coal quick search] unavailable', error);
    });
});
