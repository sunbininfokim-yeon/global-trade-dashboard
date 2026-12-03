import { agriculturePolicies, checkedOn, policyCategories, tradeOutlook } from './data.mjs?v=1';

const escapeHtml = value => String(value).replace(/[&<>"']/g, ch =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const externalLink = (url, label) =>
  `<a href="${escapeHtml(url)}" rel="noopener noreferrer" target="_blank">${escapeHtml(label)} ↗</a>`;
const number = (value, decimals) => value.toLocaleString('ko-KR', {
  minimumFractionDigits: decimals, maximumFractionDigits: decimals,
});

let stylePromise;
export function prepare() {
  return stylePromise ||= new Promise((resolve, reject) => {
    const sheet = document.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = new URL('./style.css?v=1', import.meta.url).href;
    sheet.onload = resolve;
    sheet.onerror = () => {
      stylePromise = null;
      sheet.remove();
      reject(new Error('농산물 정책 스타일을 불러오지 못했습니다.'));
    };
    document.head.appendChild(sheet);
  });
}

function policyItems(category) {
  return agriculturePolicies.filter(item => category === 'all' || item.category === category)
    .map(item => `<li class="ag-policy-card">
      <p class="ag-policy-meta"><time datetime="${escapeHtml(item.date)}">${escapeHtml(item.date)}</time> · ${escapeHtml(policyCategories[item.category])}</p>
      <h4>${escapeHtml(item.title)}</h4>
      <p class="ag-policy-status">${escapeHtml(item.status)}</p>
      <p class="ag-policy-meta">${escapeHtml(item.scope)}</p>
      <p>${escapeHtml(item.summary)}</p>
      <p class="ag-policy-links">${item.sources.map(({url,label}) => externalLink(url,label)).join('')}${item.casePath ? `<a href="${escapeHtml(item.casePath)}">USTR 사건 상세 →</a>` : ''}</p>
    </li>`).join('');
}

function tradeTable(label, rows) {
  return `<table class="ag-policy-trade-table">
    <caption>${label}</caption>
    <thead><tr><th scope="col">품목</th><th scope="col">2026 실적</th><th scope="col">2027 전망</th></tr></thead>
    <tbody>${rows.map(row => `<tr><th scope="row">${escapeHtml(row.label)}</th><td>${number(row.actual, 1)}</td><td>${number(row.forecast, 1)}</td></tr>`).join('')}</tbody>
  </table>`;
}

export function markup() {
  const trade = tradeOutlook;
  return `<article class="ag-policy">
    <header class="ag-policy-header"><h2>미국 농산물 정책</h2><p class="ag-policy-meta">공식 자료 확인 ${checkedOn} · 선별 수록</p></header>
    <section class="policy-block" aria-labelledby="ag-policy-changes">
      <h3 class="policy-block-title" id="ag-policy-changes">농산물 정책 변경</h3>
      <label class="ag-policy-filter">정책 분야 <select data-ag-policy-category aria-controls="ag-policy-events">
        <option value="all">전체</option>${Object.entries(policyCategories).map(([id,label]) => `<option value="${id}">${escapeHtml(label)}</option>`).join('')}
      </select></label>
      <ul class="ag-policy-grid" id="ag-policy-events" data-ag-policy-events>${policyItems('all')}</ul>
    </section>
    <section class="policy-block" aria-labelledby="ag-policy-trade">
      <h3 class="policy-block-title" id="ag-policy-trade">미국 농산물 수출입</h3>
      <p class="ag-policy-meta">USDA ${trade.released} 발표 · 미국 회계연도(전년 10월~해당 연도 9월) · 단위 10억 달러</p>
      <div class="ag-policy-grid">${tradeTable('수출', trade.exports)}${tradeTable('수입', trade.imports)}</div>
      <p class="ag-policy-meta">품목은 일부 수록했습니다. 2027 전망은 USDA가 11월 10일 당시의 정책을 기준으로 작성했습니다.</p>
      <p class="ag-policy-links">${externalLink(trade.source, 'USDA 농산물 교역 전망')}${externalLink(trade.report, '수출입 원자료 PDF')}<a href="/rice">원자재 쌀 · FAO 가격과 수급 →</a></p>
    </section>
  </article>`;
}

export function mount(root) {
  const controller = new AbortController();
  root.querySelector('[data-ag-policy-category]').addEventListener('change', event => {
    root.querySelector('[data-ag-policy-events]').innerHTML = policyItems(event.target.value);
  }, { signal: controller.signal });
  return () => controller.abort();
}
