import { agriculturePolicies, checkedOn, cropNames, policyCategories, tradeOutlook } from './data.mjs?v=2';
import { stateCheckedOn, stateNames, statePolicies, stateTrade } from './states.mjs?v=2';

const escapeHtml = value => String(value).replace(/[&<>"']/g, ch =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const externalLink = (url, label) =>
  `<a href="${escapeHtml(url)}" rel="noopener noreferrer" target="_blank">${escapeHtml(label)} ↗</a>`;
const sourceLinks = sources => sources.map(({ url, label }) => externalLink(url, label)).join('');
const number = (value, decimals) => value.toLocaleString('ko-KR', {
  minimumFractionDigits: decimals, maximumFractionDigits: decimals,
});

let stylePromise;
let activeCrop = 'all';
export function prepare() {
  return stylePromise ||= new Promise((resolve, reject) => {
    const sheet = document.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = new URL('./style.css?v=2', import.meta.url).href;
    sheet.onload = resolve;
    sheet.onerror = () => {
      stylePromise = null;
      sheet.remove();
      reject(new Error('농산물 정책 스타일을 불러오지 못했습니다.'));
    };
    document.head.appendChild(sheet);
  });
}

const matchesCrop = (item, crop) => crop === 'all' || item.crops?.includes(crop);
const noPolicies = '<li class="ag-policy-meta">선택한 조건에 해당하는 수록 정책 없음</li>';

function policyItems(category, crop) {
  return agriculturePolicies.filter(item => (category === 'all' || item.category === category) && matchesCrop(item, crop))
    .map(item => `<li class="ag-policy-card">
      <p class="ag-policy-meta"><time datetime="${escapeHtml(item.date)}">${escapeHtml(item.date)}</time> · ${escapeHtml(policyCategories[item.category])}</p>
      <h4>${escapeHtml(item.title)}</h4>
      <p class="ag-policy-status">${escapeHtml(item.status)}</p>
      <p class="ag-policy-meta">${escapeHtml(item.scope)}</p>
      <p>${escapeHtml(item.summary)}</p>
      <p class="ag-policy-links">${sourceLinks(item.sources)}${item.casePath ? `<a href="${escapeHtml(item.casePath)}">USTR 사건 상세 →</a>` : ''}</p>
    </li>`).join('') || noPolicies;
}

function tradeTable(label, rows) {
  return `<table class="ag-policy-trade-table">
    <caption>${label}</caption>
    <thead><tr><th scope="col">품목</th><th scope="col">2026 실적</th><th scope="col">2027 전망</th></tr></thead>
    <tbody>${rows.map(row => `<tr><th scope="row">${escapeHtml(row.label)}</th><td>${number(row.actual, 1)}</td><td>${number(row.forecast, 1)}</td></tr>`).join('') || '<tr><td colspan="3">선택 품목의 별도 수치 미수록</td></tr>'}</tbody>
  </table>`;
}

function federalTrade(crop) {
  return tradeTable('수출', tradeOutlook.exports.filter(row => matchesCrop(row, crop)))
    + tradeTable('수입', tradeOutlook.imports.filter(row => matchesCrop(row, crop)));
}

function federalMarkup(crop) {
  const trade = tradeOutlook;
  return `<section class="policy-block" aria-labelledby="ag-policy-changes">
      <h3 class="policy-block-title" id="ag-policy-changes">농산물 정책 변경</h3>
      <label class="ag-policy-filter">정책 분야 <select data-ag-policy-category aria-controls="ag-policy-events">
        <option value="all">전체</option>${Object.entries(policyCategories).map(([id,label]) => `<option value="${id}">${escapeHtml(label)}</option>`).join('')}
      </select></label>
      <ul class="ag-policy-grid" id="ag-policy-events" data-ag-policy-events>${policyItems('all', crop)}</ul>
    </section>
    <section class="policy-block" aria-labelledby="ag-policy-trade">
      <h3 class="policy-block-title" id="ag-policy-trade">미국 농산물 수출입</h3>
      <p class="ag-policy-meta">USDA ${trade.released} 발표 · 미국 회계연도(전년 10월~해당 연도 9월) · 단위 10억 달러</p>
      <div class="ag-policy-grid" data-ag-policy-trade>${federalTrade(crop)}</div>
      <p class="ag-policy-meta">품목은 일부 수록했습니다. 2027 전망은 USDA가 11월 10일 당시의 정책을 기준으로 작성했습니다.</p>
      <p class="ag-policy-links">${externalLink(trade.source, 'USDA 농산물 교역 전망')}${externalLink(trade.report, '수출입 원자료 PDF')}<a href="/rice">원자재 쌀 · FAO 가격과 수급 →</a></p>
    </section>`;
}

function stateContent(state, crop) {
  const forState = row => (state === 'all' || row.state === state) && matchesCrop(row, crop);
  const { production, shipments } = stateTrade;
  const cards = statePolicies.filter(forState).map(item => `<li class="ag-policy-card">
    <p class="ag-policy-meta">${escapeHtml(stateNames[item.state])}</p>
    <h4>${escapeHtml(item.title)}</h4>
    <dl class="ag-policy-fields">
      <div><dt>영향 품목</dt><dd>${escapeHtml(item.product)}</dd></div>
      <div><dt>적용 조건</dt><dd>${escapeHtml(item.applies)}</dd></div>
      <div><dt>시행·소송</dt><dd>${escapeHtml(item.status)}</dd></div>
      <div><dt>${item.nextDate ? '공고 일정' : '후속 확인'}</dt><dd>${item.nextDate ? `<time datetime="${escapeHtml(item.nextDate)}">${escapeHtml(item.next)}</time>` : escapeHtml(item.next)}</dd></div>
    </dl>
    <p class="ag-policy-links">${sourceLinks(item.sources)}</p>
    ${item.federal ? `<details class="ag-policy-federal"><summary>연방 조치와의 관계</summary><p>${escapeHtml(item.federal.text)}</p><p class="ag-policy-links">${sourceLinks(item.federal.sources)}</p></details>` : ''}
  </li>`).join('');

  return `<ul class="ag-policy-grid">${cards || noPolicies}</ul>
    <section class="policy-block" aria-labelledby="ag-state-trade">
      <h3 class="policy-block-title" id="ag-state-trade">주별 농산물 교역</h3>
      <div class="ag-policy-grid">
        <div class="ag-policy-trade-group"><table class="ag-policy-trade-table" aria-describedby="ag-state-production-basis">
          <caption>생산지 기준 수출 추정치</caption>
          <thead><tr><th scope="col">주·품목</th><th scope="col">백만 달러</th></tr></thead>
          <tbody>${production.rows.filter(forState).map(row => `<tr><th scope="row">${escapeHtml(stateNames[row.state])} · ${escapeHtml(row.product)}</th><td>${number(row.millions, 1)}</td></tr>`).join('') || '<tr><td colspan="2">선택한 조건의 수출 추정치 미수록</td></tr>'}</tbody>
        </table><p class="ag-policy-meta" id="ag-state-production-basis">${escapeHtml(production.period)} · USDA 농가 판매수입 기반 연간 추정치</p>
        <p class="ag-policy-links">${externalLink(production.source, '생산지 기준 CSV')}</p></div>
        <div class="ag-policy-trade-group"><table class="ag-policy-trade-table" aria-describedby="ag-state-shipment-basis">
          <caption>수출 출발주·수입 목적주 기준 교역 사례</caption>
          <thead><tr><th scope="col">주·품목</th><th scope="col">교역 방향·국가</th><th scope="col">백만 달러</th></tr></thead>
          <tbody>${shipments.rows.filter(forState).map(row => `<tr><th scope="row">${escapeHtml(stateNames[row.state])} · ${escapeHtml(row.product)}</th><td>${escapeHtml(row.direction)} · ${escapeHtml(row.partner)}</td><td>${number(row.dollars / 1e6, 1)}</td></tr>`).join('') || '<tr><td colspan="3">선택한 조건의 교역 사례 미수록</td></tr>'}</tbody>
        </table><p class="ag-policy-meta" id="ag-state-shipment-basis">${escapeHtml(shipments.period)} · Census 기반 USDA 통계 · 품목·교역국 선별</p>
        <p class="ag-policy-links">${externalLink(shipments.exports, '수출 CSV')}${externalLink(shipments.imports, '수입 CSV')}</p></div>
      </div>
      <p class="ag-policy-links">${externalLink(stateTrade.documentation, 'USDA 집계 기준')}</p>
    </section>`;
}

function statesMarkup(crop) {
  return `<section class="policy-block" aria-labelledby="ag-state-policies">
    <h3 class="policy-block-title" id="ag-state-policies">주별 규정과 시행 현황</h3>
    <label class="ag-policy-filter">주 선택 <select data-ag-state-select aria-controls="ag-state-content">
      <option value="all">전체</option>${Object.entries(stateNames).map(([code, name]) => `<option value="${code}">${escapeHtml(name)}</option>`).join('')}
    </select></label>
    <div id="ag-state-content" data-ag-state-content>${stateContent('all', crop)}</div>
  </section>`;
}

export function markup(section) {
  const isStates = section === 'states';
  return `<article class="ag-policy">
    <header class="ag-policy-header"><h2>미국 농산물 정책</h2><p class="ag-policy-meta">공식 자료 확인 ${isStates ? stateCheckedOn : checkedOn} · 선별 수록</p></header>
    <nav class="ag-policy-sections" aria-label="농산물 정책 적용 범위">
      <button type="button" data-view="agriculture" aria-pressed="${!isStates}">연방</button>
      <button type="button" data-view="agriculture" data-id="states" aria-pressed="${isStates}">주별</button>
    </nav>
    <label class="ag-policy-filter">작물 <select data-ag-crop>
      <option value="all">전체</option>${Object.entries(cropNames).map(([id,label]) => `<option value="${id}"${id === activeCrop ? ' selected' : ''}>${escapeHtml(label)}</option>`).join('')}
    </select></label>
    ${isStates ? statesMarkup(activeCrop) : federalMarkup(activeCrop)}
  </article>`;
}

export function mount(root, section) {
  const controller = new AbortController();
  const isStates = section === 'states';
  const selector = root.querySelector(isStates ? '[data-ag-state-select]' : '[data-ag-policy-category]');
  const content = root.querySelector(isStates ? '[data-ag-state-content]' : '[data-ag-policy-events]');
  const cropSelector = root.querySelector('[data-ag-crop]');
  const tradeContent = isStates ? null : root.querySelector('[data-ag-policy-trade]');
  const render = isStates ? stateContent : policyItems;
  const renderPolicies = () => { content.innerHTML = render(selector.value, activeCrop); };
  selector.addEventListener('change', renderPolicies, { signal: controller.signal });
  cropSelector.addEventListener('change', () => {
    activeCrop = cropSelector.value;
    renderPolicies();
    if (tradeContent) tradeContent.innerHTML = federalTrade(activeCrop);
  }, { signal: controller.signal });
  return () => controller.abort();
}
