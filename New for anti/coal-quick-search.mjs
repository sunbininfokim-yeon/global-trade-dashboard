// 연료탄 빠른 검색: 필요 수입량 · 배송조건 · 비교조건을 넣고 [검색]을 누르면
// 공개 기준가격(FOB)으로 만든 대안을 순위로 보여 주고, 1위를 초록색으로 표시한다.
//
// 가격은 public/data/coal_prices_v1.json 그대로다 (인도네시아 HBA 등급별 정부
// 기준가, 세계은행 Pink Sheet 월평균). 석탄 선물 가격은 무료 출처가 없어 넣지
// 않았다. 해상운임 자료도 저장소에 없으므로, 운임은 사용자가 1,000해리당 단가를
// 넣을 때만 더하고 비워 두면 "운임 미포함"으로 FOB끼리 비교한다.

// Thermochemical kcal/kg to GJ per metric tonne as received.
const KCAL_KG_TO_GJ_T = 0.004184;
const DAY_MS = 86400000;
export const DEFAULT_SPEED = 12;
export const DEFAULT_PORT_DAYS = 3;

// Loading port to Gwangyang (KRKAN), nautical miles. Same reference voyages as
// coal-procurement.mjs (searoute-py 1.4.3 port coordinates, rounded to 10 nm).
const VOYAGES = {
    indonesia: { origin: '인도네시아', port: '발릭파판', nm: 2570 },
    australia: { origin: '호주', port: '뉴캐슬', nm: 4550 },
    south_africa: { origin: '남아공', port: '리처즈베이', nm: 7320 },
};

// Heat specification of each World Bank Pink Sheet series, from the Pink Sheet
// commodity definitions.
const WORLD_BANK_SPEC = {
    coal_australian: { voyage: 'australia', name: '호주 뉴캐슬', kcal: 6300, basis: 'GAR' },
    coal_south_african: { voyage: 'south_africa', name: '남아공 리처즈베이', kcal: 6000, basis: 'NAR' },
};

// GAR (gross as received) and NAR (net as received) differ by the latent heat
// of the coal's moisture and hydrogen. The trade rule of thumb is about 300
// kcal/kg (HBA's 6,322 GAR mirrors Newcastle 6,000 NAR); wetter low-rank coal
// can differ by more, so every converted value is labelled 근사 환산.
export const GAR_NAR_GAP_KCAL = 300;

export function kcalOnBasis(kcal, from, to) {
    if (from === to) return { kcal, converted: false };
    return { kcal: from === 'GAR' ? kcal - GAR_NAR_GAP_KCAL : kcal + GAR_NAR_GAP_KCAL, converted: true };
}

// Price nature, shown on every card: a government reference price and a
// market average are not the same kind of number.
const PRICE_NATURE = {
    government_reference: { label: '정부 기준가', note: '인도네시아 정부가 로열티 산정용으로 정한 가격. 실거래가가 아니며 시장가보다 낮을 수 있음' },
    market_average: { label: '시장 월평균', note: '세계은행 Pink Sheet 월평균 실제 시장가격' },
};

export const COMPARE = {
    gj_nar: '열량당 단가 (NAR 기준, USD/GJ)',
    gj_gar: '열량당 단가 (GAR 기준, USD/GJ)',
    landed: '톤당 비용 (FOB + 운임)',
    fastest: '가장 빠른 도착',
};

const isNum = (value) => typeof value === 'number' && Number.isFinite(value);

/** Every alternative the saved price file supports, newest price per series. */
export function buildAlternatives(data, pricingToday) {
    const alternatives = [];
    const latestHba = new Map();
    for (const period of data?.hba?.periods || []) {
        if (pricingToday && period.start > pricingToday) continue;
        for (const grade of period.grades || []) {
            const seen = latestHba.get(grade.name);
            if (!seen || period.end > seen.asOf) latestHba.set(grade.name, { grade, asOf: period.end, validFrom: period.start, url: period.url });
        }
    }
    for (const [name, { grade, asOf, validFrom, url }] of latestHba) {
        if (!isNum(grade.usd_per_t) || !isNum(grade.gar)) continue;
        alternatives.push({
            id: `hba:${name}`, voyage: 'indonesia', name: `인도네시아 ${name}`,
            fob: grade.usd_per_t, kcal: grade.gar, basis: 'GAR', asOf, validFrom, priceKind: 'HBA 기준가 (FOB)',
            nature: 'government_reference', sourceStatus: data.hba.status, url,
        });
    }
    for (const series of data?.worldbank?.series || []) {
        const spec = WORLD_BANK_SPEC[series.id];
        const last = (series.points || []).at(-1);
        if (!spec || !last || !isNum(last[1])) continue;
        alternatives.push({
            id: `wb:${series.id}`, voyage: spec.voyage, name: spec.name,
            fob: last[1], kcal: spec.kcal, basis: spec.basis, asOf: last[0], priceKind: '세계은행 월평균 (FOB)',
            nature: 'market_average', sourceStatus: data.worldbank.status, staleDays: data.stale_after_days?.worldbank ?? 80,
            url: data.worldbank.source_url,
        });
    }
    return alternatives;
}

const toDate = (iso) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
    const time = Date.parse(`${iso}T00:00:00Z`);
    return Number.isNaN(time) || isoDay(time) !== iso ? null : time;
};
const isoDay = (time) => new Date(time).toISOString().slice(0, 10);

function priceExclusion(row, today, pricingToday = today) {
    if (row.sourceStatus === 'error') return '가격 출처 갱신 실패 · 마지막 확인값';
    if (row.nature === 'government_reference') {
        const current = toDate(pricingToday);
        const start = toDate(row.validFrom);
        const end = toDate(row.asOf);
        if (current == null || start == null || end == null) return 'HBA 적용기간 미확인';
        if (current < start || current > end) return `HBA 적용기간 외 (만료일 ${row.asOf})`;
    }
    if (row.nature === 'market_average') {
        const current = toDate(today);
        const first = toDate(`${row.asOf}-01`);
        if (current == null || first == null) return '월평균 기준월 미확인';
        const month = new Date(first);
        const monthEnd = Date.UTC(month.getUTCFullYear(), month.getUTCMonth() + 1, 0);
        if (first > current || (current - monthEnd) / DAY_MS > row.staleDays) {
            return `최신 월평균 미확인 (마지막 ${row.asOf})`;
        }
    }
    return '';
}

/**
 * input: { tonnes, mode: 'depart'|'arrive', departDate, arriveBy, today,
 *          speed, portDays, compare, freightPer1000nm (null = 운임 미포함) }
 * returns { error } or { ranked, excluded, freightIncluded }
 */
export function searchAlternatives(alternatives, input) {
    const { tonnes, mode, speed, portDays, compare } = input;
    if (!isNum(tonnes) || tonnes <= 0) return { error: '필요 수입량을 0보다 큰 톤 수로 입력하세요.' };
    if (!isNum(speed) || speed <= 0) return { error: '선속(노트)은 0보다 커야 합니다.' };
    if (!isNum(portDays) || portDays < 0) return { error: '항만 작업·대기일은 0 이상이어야 합니다.' };
    if (!COMPARE[compare]) return { error: '비교조건을 선택하세요.' };
    const freightRate = input.freightPer1000nm;
    if (freightRate != null && (!isNum(freightRate) || freightRate < 0)) return { error: '운임 단가는 0 이상이어야 합니다.' };
    const today = toDate(input.today);
    let depart = null;
    let deadline = null;
    if (mode === 'depart') {
        depart = toDate(input.departDate);
        if (depart == null) return { error: '출발일을 입력하세요.' };
    } else if (mode === 'arrive') {
        deadline = toDate(input.arriveBy);
        if (deadline == null) return { error: '도착 기한을 입력하세요.' };
        if (today == null) return { error: '오늘 날짜를 확인할 수 없습니다.' };
    } else {
        return { error: '배송조건을 선택하세요.' };
    }

    const rows = alternatives.map((alt) => {
        const excluded = priceExclusion(alt, input.today, input.pricingToday);
        if (excluded) return { ...alt, excluded };
        const voyage = VOYAGES[alt.voyage];
        const days = voyage.nm / (24 * speed) + portDays;
        const freight = freightRate == null ? 0 : freightRate * voyage.nm / 1000;
        const perTonne = alt.fob + freight;
        // Per-GJ always on one basis: the chosen one for gj_*, NAR otherwise.
        const target = compare === 'gj_gar' ? 'GAR' : 'NAR';
        const heat = kcalOnBasis(alt.kcal, alt.basis, target);
        const gj = heat.kcal * KCAL_KG_TO_GJ_T;
        const row = {
            ...alt, origin: voyage.origin, port: voyage.port, nm: voyage.nm, days,
            freight: freightRate == null ? null : freight, perTonne, total: perTonne * tonnes,
            perGj: perTonne / gj, energyGj: gj * tonnes,
            compareBasis: target, compareKcal: heat.kcal, converted: heat.converted,
            natureLabel: PRICE_NATURE[alt.nature]?.label || '', natureNote: PRICE_NATURE[alt.nature]?.note || '',
        };
        if (mode === 'depart') {
            row.eta = isoDay(depart + Math.ceil(days) * DAY_MS);
        } else {
            const latest = deadline - Math.ceil(days) * DAY_MS;
            row.latestDepart = isoDay(latest);
            row.eta = isoDay(deadline);
            if (latest < today) row.excluded = `도착 기한까지 도달 불가 (최소 ${Math.ceil(days)}일 필요)`;
        }
        return row;
    });

    const key = {
        landed: (row) => row.perTonne,
        gj_gar: (row) => row.perGj,
        gj_nar: (row) => row.perGj,
        fastest: (row) => row.days,
    }[compare];
    const ranked = rows.filter((row) => !row.excluded).sort((a, b) => key(a) - key(b) || a.perTonne - b.perTonne);
    ranked.forEach((row, index) => { row.rank = index + 1; });
    return { ranked, excluded: rows.filter((row) => row.excluded), freightIncluded: freightRate != null };
}

// ----------------------------------------------------------------- 화면

const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (value, digits = 0) => (isNum(value) ? value.toLocaleString('ko-KR', { minimumFractionDigits: digits, maximumFractionDigits: digits }) : '—');
const money = (value) => (isNum(value) ? `$${fmt(value, value >= 1e6 ? 0 : 2)}` : '—');
const dayLabel = (iso) => (iso ? iso.replace(/^(\d{4})-(\d{2})-(\d{2})$/, '$1. $2. $3.') : '—');

const formHtml = (today) => `
    <p class="section-title">연료탄 빠른 검색 · 공개 기준가격 비교</p>
    <p class="cqs-note">인도네시아 에너지부 반월 고시와 세계은행 월평균을 자동 갱신합니다. <a href="https://www.ice.com/products/1137/globalCOAL-Newcastle-Coal-Futures/data" target="_blank" rel="noopener noreferrer">ICE 뉴캐슬 지연 선물 시세</a>는 거래소에서 확인할 수 있습니다.</p>
    <form class="cqs-form" novalidate>
        <label class="cqs-field">필요 수입량 (톤)
            <input name="tonnes" type="number" min="0" step="any" inputmode="decimal" value="50000" required>
        </label>
        <fieldset class="cqs-field cqs-mode">
            <legend>배송조건</legend>
            <label><input type="radio" name="mode" value="depart" checked> ① 출발 기준 (도착 예정일 계산)</label>
            <label><input type="radio" name="mode" value="arrive"> ② 도착 기준 (한국 도착 기한)</label>
        </fieldset>
        <label class="cqs-field" data-mode-field="depart">출발일
            <input name="departDate" type="date" value="${today}">
        </label>
        <label class="cqs-field" data-mode-field="arrive" hidden>한국(광양) 도착 기한
            <input name="arriveBy" type="date">
        </label>
        <label class="cqs-field">선속 (노트)
            <input name="speed" type="number" min="0" step="any" inputmode="decimal" value="${DEFAULT_SPEED}">
        </label>
        <label class="cqs-field">항만 작업·대기 (일)
            <input name="portDays" type="number" min="0" step="any" inputmode="decimal" value="${DEFAULT_PORT_DAYS}">
        </label>
        <label class="cqs-field">비교조건
            <select name="compare">${Object.entries(COMPARE).map(([id, label]) => `<option value="${id}">${esc(label)}</option>`).join('')}</select>
        </label>
        <label class="cqs-field">해상운임 가정 (USD/톤 · 1,000해리당, 선택)
            <input name="freight" type="number" min="0" step="any" inputmode="decimal" placeholder="비우면 운임 미포함">
        </label>
        <button type="submit" class="cqs-search">검색</button>
    </form>
    <div class="cqs-result" aria-live="polite"></div>`;

function resultHtml(result, compare, mode) {
    if (result.error) return `<p class="cqs-error">${esc(result.error)}</p>`;
    const { ranked, excluded, freightIncluded } = result;
    const top = ranked.slice(0, 3);
    if (!top.length) {
        return `<p class="cqs-error">조건을 만족하는 대안이 없습니다.</p>${excludedHtml(excluded)}`;
    }
    const best = top[0];
    const cards = top.map((row) => {
        const isBest = row === best;
        const when = mode === 'depart'
            ? `도착 예정 ${dayLabel(row.eta)}`
            : `늦어도 ${dayLabel(row.latestDepart)} 출항`;
        return `<li class="cqs-alt${isBest ? ' is-best' : ''}">
            <div class="cqs-alt-head"><b>대안 ${row.rank}</b><span>${natureTag(row)}${isBest ? ' <span class="cqs-badge">최적</span>' : ''}</span></div>
            <div class="cqs-alt-name">${esc(row.name)}</div>
            <div class="cqs-alt-grid">
                <span>톤당</span><strong>${money(row.perTonne)}${freightIncluded ? '' : ' <small>(FOB)</small>'}</strong>
                <span>총액</span><strong>${money(row.total)}</strong>
                <span>열량당</span><strong>$${fmt(row.perGj, 2)}/GJ <small>${heatLabel(row)}</small></strong>
                <span>배송</span><strong>${fmt(row.days, 1)}일 · ${when}</strong>
            </div>
            <div class="cqs-alt-note">${esc(row.port)}→광양 ${fmt(row.nm)}해리${row.freight == null ? '' : ` · 운임 ${money(row.freight)}/톤`} · ${esc(row.priceKind)} ${esc(row.asOf)}
                ${/^https:\/\//i.test(row.url || '') ? ` · <a href="${esc(row.url)}" target="_blank" rel="noopener noreferrer">원문</a>` : ''}</div>
        </li>`;
    }).join('');
    return `
        <p class="cqs-summary">비교조건 <b>${esc(COMPARE[compare])}</b> 기준 최적: <b class="cqs-green">${esc(best.name)}</b></p>
        <ol class="cqs-alts">${cards}</ol>
        ${rankingTable(ranked, compare)}
        ${ranked.some((row) => row.converted) ? `<p class="cqs-note">열량 기준이 다른 대안은 ${GAR_NAR_GAP_KCAL}kcal/kg 차이로 <b>근사 환산</b>했습니다(GAR − ${GAR_NAR_GAP_KCAL} ≈ NAR). 수분이 많은 저열량탄은 실제 차이가 더 클 수 있어, 계약 전 성적서의 NAR로 확인하세요.</p>` : ''}
        ${ranked.some((row) => row.nature === 'government_reference') ? '<p class="cqs-note"><b>정부 기준가</b>(인도네시아 HBA)는 로열티 산정용 가격이라 실거래가보다 낮을 수 있습니다. <b>시장 월평균</b>(세계은행)과 같은 성격의 숫자가 아니므로 순위 차이를 그대로 실제 가격 차이로 보지 마세요.</p>' : ''}
        ${compare === 'landed' ? '<p class="cqs-note">톤당 비교는 열량 차이를 반영하지 않아 저열량탄이 앞서기 쉽습니다. 연료 가치는 열량당 단가로 비교하세요.</p>' : ''}
        ${excludedHtml(excluded)}
         <p class="cqs-note">가격은 공개 기준가(FOB)이며 실제 견적이 아닙니다. ${freightIncluded ? '운임은 입력한 1,000해리당 단가 × 항로 거리로 단순 가정했습니다.' : '운임이 빠져 있어 먼 산지가 실제보다 유리하게 보일 수 있습니다.'} 현물 호가와 선물 가격은 순위에 반영하지 않습니다. 배송일 = 항로 거리 ÷ (24 × 선속) + 항만 작업·대기일.</p>`;
}

function natureTag(row) {
    if (!row.natureLabel) return '';
    const cls = row.nature === 'government_reference' ? 'is-gov' : 'is-market';
    return `<span class="cqs-nature ${cls}" title="${esc(row.natureNote)}">${esc(row.natureLabel)}</span>`;
}

function heatLabel(row) {
    const own = `${esc(row.basis)} ${fmt(row.kcal)}kcal`;
    return row.converted ? `${own} → ${esc(row.compareBasis)} 약 ${fmt(row.compareKcal)} (근사 환산)` : own;
}

// Every alternative that met the conditions, same-country grades included.
function rankingTable(ranked, compare) {
    if (ranked.length <= 1) return '';
    const value = (row) => (compare === 'landed' ? `${money(row.perTonne)}/톤`
        : compare === 'fastest' ? `${fmt(row.days, 1)}일` : `$${fmt(row.perGj, 2)}/GJ`);
    return `<details class="cqs-ranking" open><summary>전체 순위 ${ranked.length}개 (같은 나라 등급 포함)</summary>
        <table><tbody>${ranked.map((row) => `<tr class="${row.rank === 1 ? 'is-best' : ''}">
            <td>${row.rank}</td><td>${esc(row.name)} ${natureTag(row)}${row.converted ? ' <small>근사 환산</small>' : ''}</td><td>${value(row)}</td>
        </tr>`).join('')}</tbody></table></details>`;
}

function excludedHtml(excluded) {
    if (!excluded.length) return '';
    return `<details class="cqs-excluded"><summary>제외된 대안 ${excluded.length}개</summary><ul>${
        excluded.map((row) => `<li>${esc(row.name)} — ${esc(row.excluded)}</li>`).join('')}</ul></details>`;
}

const styles = `
    [data-coal-quick-search] { margin: 0 0 12px; }
    [data-coal-quick-search] [hidden] { display: none !important; }
    [data-coal-quick-search] .cqs-form { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px 12px; align-items: end; }
    [data-coal-quick-search] .cqs-field { display: grid; gap: 4px; font-size: 12px; color: #94a3b8; min-width: 0; }
    [data-coal-quick-search] .cqs-field input:not([type="radio"]), [data-coal-quick-search] .cqs-field select { width: 100%; box-sizing: border-box; padding: 6px 8px; background: #0f172a; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; font-size: 13px; }
    [data-coal-quick-search] .cqs-mode { grid-column: 1 / -1; border: 1px solid #334155; border-radius: 6px; padding: 6px 10px; display: flex; flex-wrap: wrap; gap: 6px 16px; }
    [data-coal-quick-search] .cqs-mode legend { padding: 0 4px; }
    [data-coal-quick-search] .cqs-mode label { color: #e2e8f0; font-size: 13px; display: inline-flex; align-items: center; gap: 6px; }
    [data-coal-quick-search] .cqs-search { grid-column: 1 / -1; padding: 9px; border-radius: 6px; border: 0; background: #0ea5e9; color: #fff; font-weight: 600; cursor: pointer; }
    [data-coal-quick-search] .cqs-alts { list-style: none; padding: 0; margin: 10px 0 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 8px; }
    [data-coal-quick-search] .cqs-alt { border: 1px solid #334155; border-radius: 8px; padding: 10px; background: rgba(15, 23, 42, 0.6); }
    [data-coal-quick-search] .cqs-alt.is-best { border-color: #22c55e; background: rgba(34, 197, 94, 0.12); box-shadow: 0 0 0 1px #22c55e inset; }
    [data-coal-quick-search] .cqs-alt-head { display: flex; justify-content: space-between; align-items: center; color: #e2e8f0; }
    [data-coal-quick-search] .cqs-badge { background: #22c55e; color: #052e16; font-size: 11px; font-weight: 700; padding: 1px 8px; border-radius: 999px; }
    [data-coal-quick-search] .cqs-alt-name { margin: 4px 0 6px; color: #f8fafc; font-size: 13px; }
    [data-coal-quick-search] .is-best .cqs-alt-name, [data-coal-quick-search] .cqs-green { color: #86efac; }
    [data-coal-quick-search] .cqs-alt-grid { display: grid; grid-template-columns: auto 1fr; gap: 2px 8px; font-size: 12px; color: #94a3b8; }
    [data-coal-quick-search] .cqs-alt-grid strong { color: #e2e8f0; font-weight: 600; text-align: right; }
    [data-coal-quick-search] .cqs-alt-note, [data-coal-quick-search] .cqs-note { font-size: 11px; color: #64748b; margin-top: 6px; }
    [data-coal-quick-search] .cqs-summary { margin: 10px 0 0; font-size: 13px; color: #cbd5e1; }
    [data-coal-quick-search] .cqs-error { color: #fca5a5; font-size: 13px; margin-top: 8px; }
    [data-coal-quick-search] .cqs-excluded { margin-top: 8px; font-size: 12px; color: #94a3b8; }
    [data-coal-quick-search] .cqs-nature { font-size: 10px; padding: 1px 6px; border-radius: 999px; border: 1px solid; white-space: nowrap; }
    [data-coal-quick-search] .cqs-nature.is-gov { color: #fbbf24; border-color: rgba(251, 191, 36, 0.5); }
    [data-coal-quick-search] .cqs-nature.is-market { color: #7dd3fc; border-color: rgba(125, 211, 252, 0.5); }
    [data-coal-quick-search] .cqs-ranking { margin-top: 10px; font-size: 12px; color: #cbd5e1; }
    [data-coal-quick-search] .cqs-ranking table { width: 100%; border-collapse: collapse; margin-top: 4px; }
    [data-coal-quick-search] .cqs-ranking td { padding: 4px; border-top: 1px solid #1e293b; vertical-align: top; }
    [data-coal-quick-search] .cqs-ranking td:first-child { width: 1.5em; color: #64748b; }
    [data-coal-quick-search] .cqs-ranking td:last-child { text-align: right; white-space: nowrap; }
    [data-coal-quick-search] .cqs-ranking tr.is-best td { color: #86efac; font-weight: 600; }
`;

const DATA_URL = '/public/data/coal_prices_v1.json';

function readForm(form, today) {
    const value = (name) => form.elements[name].value;
    const number = (name) => (value(name).trim() === '' ? NaN : Number(value(name)));
    const freight = value('freight').trim();
    return {
        tonnes: number('tonnes'), mode: form.querySelector('[name="mode"]:checked').value,
        departDate: value('departDate'), arriveBy: value('arriveBy'), today,
        speed: number('speed'), portDays: number('portDays'), compare: value('compare'),
        freightPer1000nm: freight === '' ? null : Number(freight),
    };
}

function mount(host) {
    const today = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10); // KST
    host.className = 'stock-card';
    host.innerHTML = formHtml(today);
    const css = document.createElement('style');
    css.textContent = styles;
    document.head.append(css);
    const form = host.querySelector('form');
    const out = host.querySelector('.cqs-result');
    form.addEventListener('change', (event) => {
        if (event.target.name !== 'mode') return;
        const mode = event.target.value;
        host.querySelectorAll('[data-mode-field]').forEach((el) => { el.hidden = el.dataset.modeField !== mode; });
    });
    let searchNumber = 0;
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const currentSearch = ++searchNumber;
        const now = Date.now();
        const input = readForm(form, isoDay(now + 9 * 3600 * 1000));
        input.pricingToday = isoDay(now + 7 * 3600 * 1000);
        out.innerHTML = '<p class="cqs-note">검색 중…</p>';
        try {
            const res = await fetch(DATA_URL, { cache: 'no-cache' });
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            const alternatives = buildAlternatives(await res.json(), input.pricingToday);
            if (currentSearch === searchNumber) {
                out.innerHTML = resultHtml(searchAlternatives(alternatives, input), input.compare, input.mode);
            }
        } catch (error) {
            if (currentSearch === searchNumber) {
                out.innerHTML = '<p class="cqs-error">석탄 기준가격을 불러오지 못했습니다.</p>';
            }
            console.warn('[coal quick search]', error);
        }
    });
}

function init() {
    const news = document.getElementById('news-content');
    const title = document.getElementById('current-view-title');
    if (!news || !title) return;
    const host = document.createElement('div');
    host.dataset.coalQuickSearch = '';
    host.hidden = true;
    // Above the detailed quote calculator when it is already mounted.
    (document.querySelector('[data-coal-procurement]') || news).before(host);
    const sync = () => {
        const visible = typeof currentCommodity !== 'undefined' && currentCommodity === 'thermal_coal'
            && (typeof tradeFocusCountry === 'undefined' || !tradeFocusCountry);
        if (visible && !host.firstChild) mount(host);
        host.hidden = !visible;
    };
    const observer = new MutationObserver(sync);
    observer.observe(news, { childList: true });
    observer.observe(title, { childList: true });
    sync();
}

if (typeof document !== 'undefined') init();
