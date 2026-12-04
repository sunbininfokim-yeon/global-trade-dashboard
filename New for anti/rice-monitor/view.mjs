import { faoRice } from './data.mjs';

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
    sheet.href = new URL('./style.css?v=2', import.meta.url).href;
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
      <p class="rice-monitor-links">${sourceLink(balance.source, 'FAO 수급표·원문')}<a href="/policy/us/agriculture">미국 농산물 정책 →</a></p>
    </div>
  </section>`;
}
