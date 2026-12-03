import { faoRice, usRicePolicy, usRiceTrade } from './data.mjs';

const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, ch =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[ch]);
const sourceLink = (url, label) =>
  `<a href="${escapeHtml(url)}" rel="noopener noreferrer" target="_blank">${escapeHtml(label)} ↗</a>`;
const decimal = value => value.toLocaleString('ko-KR', {
  minimumFractionDigits: 1, maximumFractionDigits: 1,
});
const change = value => `${value > 0 ? '+' : ''}${decimal(value)}%`;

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
      reject(new Error('쌀 모니터 스타일을 불러오지 못했습니다.'));
    };
    document.head.appendChild(sheet);
  });
}

export function faoMarkup() {
  const { prices, balance } = faoRice;
  return `<section class="rice-monitor rice-monitor-compact" aria-label="FAO 쌀 가격·세계 수급">
    <h3 class="section-title">FAO 쌀 가격·세계 수급</h3>
    <div class="rice-monitor-box">
      <h4>국제 쌀 가격지수</h4>
      <p><strong>${decimal(prices.index)}p</strong> <span class="rice-monitor-up">전월 대비 ${change(prices.monthChangePct)}</span></p>
      <p class="rice-monitor-meta">${prices.month} 관측 · ${prices.released} 해설 발행</p>
      <p>${escapeHtml(prices.drivers)}</p>
      <p class="rice-monitor-links">${sourceLink(prices.source, 'FAO 가격 해설')}${sourceLink(prices.series, '수출국·품종별 가격')}</p>
    </div>
    <div class="rice-monitor-box">
      <h4>세계 쌀 수급 전망</h4>
      <dl class="rice-monitor-rows">${balance.rows.map(row => `<div>
        <dt>${escapeHtml(row.label)}</dt>
        <dd><b>${decimal(row.quantity)}백만 톤</b>${row.yearChangePct == null ? '' : ` <small>${change(row.yearChangePct)}</small>`}</dd>
      </div>`).join('')}</dl>
      <p class="rice-monitor-meta">FAO ${balance.released} 발표 · 정미 환산 · 등락률은 전년 기준</p>
      <p class="rice-monitor-links">${sourceLink(balance.source, 'FAO 수급표·원문')}<a href="/policy/us/rice-trade">미국 쌀 통상 →</a></p>
    </div>
  </section>`;
}

export function policyMarkup() {
  const trade = usRiceTrade;
  return `<div class="rice-monitor rice-monitor-policy">
    <header class="rice-monitor-heading"><h2>미국 쌀 통상</h2><a href="/rice">원자재 쌀 · FAO 가격과 수급 →</a></header>
    <section class="policy-block" aria-labelledby="rice-forecast">
      <h3 class="policy-block-title" id="rice-forecast">미국 쌀 수출입 전망</h3>
      <p class="rice-monitor-meta">USDA ERS ${trade.released} 발표 · ${trade.marketYear}</p>
      <div class="rice-monitor-grid">${trade.forecast.map(metric => `<div class="rice-monitor-box">
        <h4>${escapeHtml(metric.label)}</h4><p><strong>${escapeHtml(metric.value)}</strong></p>
        <p>${escapeHtml(metric.change)}</p>
      </div>`).join('')}</div>
      <p class="rice-monitor-meta">cwt는 100파운드입니다. USDA 수급표는 벼 환산 기준입니다.</p>
      <p class="rice-monitor-links">${sourceLink(trade.source, 'USDA Rice Outlook')}${sourceLink(trade.report, '수급표와 보고서 PDF')}</p>
    </section>
    <section class="policy-block" aria-labelledby="rice-reported">
      <h3 class="policy-block-title" id="rice-reported">보고된 수입·수출 동향</h3>
      <div class="rice-monitor-grid">${trade.reported.map(metric => `<div class="rice-monitor-box">
        <h4>${escapeHtml(metric.label)}</h4><p><strong>${escapeHtml(metric.value)}</strong></p>
        <p class="rice-monitor-meta">${escapeHtml(metric.period)}</p><p>${escapeHtml(metric.detail)}</p>
      </div>`).join('')}</div>
    </section>
    <section class="policy-block" aria-labelledby="rice-policy-events">
      <h3 class="policy-block-title" id="rice-policy-events">미국 쌀 정책 변경</h3>
      <ul class="rice-monitor-timeline">${usRicePolicy.map(event => `<li class="rice-monitor-box">
        <p class="rice-monitor-meta"><time datetime="${event.date}">${event.date}</time> · ${escapeHtml(event.category)} · ${escapeHtml(event.status)}</p>
        <h4>${escapeHtml(event.title)}</h4><p>${escapeHtml(event.effect)}</p>
        <p class="rice-monitor-links">${sourceLink(event.url, '공식 자료')}${event.supporting ? sourceLink(event.supporting, event.supportingLabel) : ''}</p>
      </li>`).join('')}</ul>
      <p class="rice-monitor-links">${sourceLink('https://hts.usitc.gov/search?query=1006', '미국 수입 관세 품목표 · HTS 1006')}</p>
    </section>
    <p class="rice-monitor-meta">공식 자료를 확인해 수록한 기준 자료 · 2026-12-03</p>
  </div>`;
}
