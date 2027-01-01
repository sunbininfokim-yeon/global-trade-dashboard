// One LDA filing. The stored summary opens at once; the full filing is read from
// lda.gov (/api/us/lobbying/filings/<id>) when the page is opened. If the
// official site does not answer, the stored summary and its link stay.
import { agencyLabel } from './agencies.mjs';
import { money, billLabel } from './bills.mjs?v=1';
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const officialUrl = value => { try { const u = new URL(value); return u.protocol === 'https:' ? u.href : ''; } catch { return ''; } };
const PERIODS = {first_quarter:'1분기', second_quarter:'2분기', third_quarter:'3분기', fourth_quarter:'4분기', mid_year:'상반기', year_end:'하반기'};
const ISSUES = {AGR:'농업', AUT:'자동차', AVI:'항공', BAN:'은행', BUD:'예산', CHM:'화학', CPI:'컴퓨터', CPT:'저작권·특허', CSP:'소비자 안전', DEF:'국방',
  EDU:'교육', ENG:'에너지·원자력', ENV:'환경', FIN:'금융', FOO:'식품', FOR:'외교', FUE:'연료·가스·석유', GOV:'정부', HCR:'의료', HOM:'국토안보', IMM:'이민',
  LBR:'노동', MAN:'제조업', MAR:'해운', MMM:'메디케어', NAT:'천연자원', PHA:'제약', SCI:'과학기술', TAX:'세금', TEC:'통신', TRA:'교통', TRD:'무역', TRU:'트럭·운송', UTI:'공공요금', WAS:'폐기물'};
const issueLabel = (code, fallback) => code ? `${ISSUES[code] || fallback || '신고 이슈'} (${code})` : fallback || '신고 이슈';

function activity(title, description, agencies, lobbyists = []) {
  return `<article><h3>${esc(title)}</h3><p class="lobby-text">${esc(description || '설명 미기재')}</p>
    <p class="lobby-note">접촉 기관: ${agencies.length ? agencies.map(a => esc(agencyLabel(a))).join(' · ') : '미기재'}${lobbyists.length ? ` · 로비스트: ${esc(lobbyists.join(', '))}` : ''}</p></article>`;
}

export function headMarkup({record: r}) {
  const link = officialUrl(r.source_url);
  const when = r.filing_year ? `${esc(r.filing_year)}년${PERIODS[r.filing_period] ? ' ' + PERIODS[r.filing_period] : ''} 신고` : esc(r.title);
  return `<button type="button" data-home>← 로비 탐색</button><h2>${esc(r.client_name || r.registrant_name)}</h2>
    <p class="lobby-note">${when} · 제출 ${esc(r.source_date || '날짜 미확인')}${link ? ` · <a href="${esc(link)}" target="_blank" rel="noopener noreferrer">공식 원문 ↗</a>` : ''}</p>`;
}

export const loadingMarkup = `<p>미국 공식 사이트(lda.gov)에서 신고서를 불러오는 중입니다.</p>
  <div class="lobby-skeleton"></div><div class="lobby-skeleton"></div><div class="lobby-skeleton"></div>`;

const billsMarkup = bills => bills?.length ? `<h3>연결된 법안</h3><ol class="lobby-bill-list">${bills.map(b =>
  `<li><button type="button" class="lobby-link" data-policy="${esc(b.bill_id)}">${esc(b.title)}</button><small>${esc(billLabel(b.bill_id))}</small></li>`).join('')}</ol>` : '';

export function filingMarkup(filing, bills = []) {
  const fact = (label, value) => `<div><small>${label}</small><b>${esc(value)}</b></div>`;
  return `<div class="lobby-facts">${fact('신고 총액', money(filing.amount))}${fact('신고 방식', filing.in_house ? '직접 로비' : `대행 ${filing.registrant || '미기재'}`)}
      ${fact('이슈', `${filing.activities.length}개`)}${fact('연결된 법안', `${bills.length}건`)}</div>
    <p class="lobby-note">총액은 신고서 전체 금액입니다. 법안·이슈별 금액은 신고하지 않습니다.</p>
    ${filing.foreign_entities.length ? `<p>해외 이해관계자: ${filing.foreign_entities.map(e => esc(e.name) + (e.country ? ` (${esc(e.country)})` : '')).join(' · ')}</p>` : ''}
    ${billsMarkup(bills)}
    <h3>신고된 활동</h3>${filing.activities.length ? filing.activities.map(a => activity(issueLabel(a.code, a.issue), a.description, a.agencies, a.lobbyists)).join('') : '<p>이 신고서에는 활동 내용이 없습니다.</p>'}
    <p class="lobby-note">lda.gov에서 불러온 내용입니다.</p>`;
}

export function failedMarkup(message, data) {
  const link = officialUrl(data.record.source_url);
  return `<p role="alert">${esc(message)} 저장된 요약을 보여 드립니다.</p>
    <div class="lobby-browse-tools"><button type="button" data-retry>다시 시도</button>${link ? `<a class="lobby-browse-tile" href="${esc(link)}" target="_blank" rel="noopener noreferrer">공식 원문 열기 ↗</a>` : ''}</div>
    ${billsMarkup(data.bills)}
    <h3>저장된 요약</h3>${(data.activities || []).map(a => activity(issueLabel(a.issue_code), a.description, (a.government_entities || []).map(g => g.name))).join('') || '<p>저장된 활동 내용이 없습니다.</p>'}`;
}

// Navigation buttons (data-home, data-policy) are handled by view.mjs.
export function mountFiling(root, data) {
  let controller = null;
  root.innerHTML = headMarkup(data) + '<div data-filing></div>';
  const body = root.querySelector('[data-filing]');
  const load = async () => {
    controller?.abort(); const own = controller = new AbortController();
    body.setAttribute('role', 'status');
    body.innerHTML = loadingMarkup;
    try {
      const res = await fetch('/api/us/lobbying/filings/' + data.record.record_id.slice(4), {signal: own.signal});
      const filing = await res.json().catch(() => ({}));
      if (!res.ok) throw Error(filing.error || '공식 사이트에서 불러오지 못했습니다.');
      body.removeAttribute('role');
      body.innerHTML = filingMarkup(filing, data.bills);
    } catch (error) {
      if (own.signal.aborted) return;
      body.removeAttribute('role');
      body.innerHTML = failedMarkup(error instanceof TypeError ? '공식 사이트에서 불러오지 못했습니다.' : error.message, data);
    }
  };
  const click = e => { if (e.target.closest('[data-retry]')) void load(); };
  root.addEventListener('click', click);
  void load();
  return () => { controller?.abort(); root.removeEventListener('click', click); };
}
