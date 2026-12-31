// Who lobbies on a bill and how large their filings are (/api/us/lobbying/bills).
// LDA reports one amount per filing, never per bill, so amounts are always
// labelled as the whole filing's, next to how many bills that filing names.
import { compareLeaf } from './compare.mjs';
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const count = value => Number(value || 0).toLocaleString('ko-KR');
const PAGE = 25;
// Congress.gov lists this one only by its procedural title.
const NICKNAMES = {'119-hr-1': 'One Big Beautiful Bill Act (예산조정법)'};

export function money(value) {
  if (value == null) return '금액 미기재';
  const n = Number(value);
  if (n >= 1e8) return `${(n / 1e8).toFixed(1).replace(/\.0$/, '')}억 달러`;
  if (n >= 1e4) return `${Math.round(n / 1e4).toLocaleString('ko-KR')}만 달러`;
  return `${n.toLocaleString('ko-KR')}달러`;
}
export const billLabel = id => {
  const [, type, number] = String(id).split('-');
  return ({hr:'H.R.', s:'S.'}[type] || String(type).toUpperCase()) + ' ' + number;
};

function clientRow(c) {
  const amounts = [
    c.in_house_amount != null ? `자체 신고 ${money(c.in_house_amount)}` : '',
    c.outside_amount != null ? `대행사 신고 ${money(c.outside_amount)}` : ''].filter(Boolean);
  const bills = c.min_bills === c.max_bills ? `${count(c.min_bills)}건` : `${count(c.min_bills)}~${count(c.max_bills)}건`;
  const firms = c.firms || [];
  return `<tr>
    <td data-label="의뢰인"><button type="button" class="lobby-link" data-client="${esc(c.client_name)}">${esc(c.client_name)}</button>${c.client_country && c.client_country !== 'US' ? `<small>${esc(c.client_country)}</small>` : ''}</td>
    <td data-label="신고 총액">${`<span>${amounts.length ? amounts.map(esc).join('<br>') : '금액 미기재'}</span>`}</td>
    <td data-label="함께 적은 법안">${bills}</td>
    <td data-label="대행사">${firms.length ? esc(firms.slice(0, 3).join(', ')) + (firms.length > 3 ? ` 외 ${count(firms.length - 3)}곳` : '') : '직접 로비'}</td>
    <td data-label="신고"><button type="button" class="lobby-link" data-record="${esc(c.record_id)}">${count(c.filings)}건 · 최근 신고서</button></td></tr>`;
}

export function billMoneyMarkup(data, offset = 0) {
  if (!data.clients) return `<h3>이 법안에 로비한 기업·단체</h3><p>2025년 이후 LDA 신고서에서 이 법안을 명시한 곳을 찾지 못했습니다. 로비가 없었다는 뜻은 아닙니다.</p>` +
    (data.number_only ? `<p class="lobby-note">번호만 같은 신고 ${count(data.number_only)}건은 제목이 확인되지 않아 뺐습니다.</p>` : '');
  return `<h3>이 법안에 로비한 기업·단체 ${count(data.clients)}곳</h3>
    <p class="lobby-note">금액은 이 법안에만 쓴 돈이 아니라 <strong>이 법안을 적은 신고서들의 총액</strong>입니다. 미국 제도상 법안별 금액은 신고하지 않습니다.
      자체 신고액에는 대행사에 준 돈이 포함될 수 있어 두 금액을 더하면 안 됩니다. LDA 2025년 신고분부터입니다.</p>
    <div class="lobby-table-wrap"><table class="lobby-money-table"><thead><tr><th>의뢰인</th><th>신고 총액</th><th>함께 적은 법안</th><th>대행사</th><th>신고</th></tr></thead>
      <tbody>${(data.items || []).map(clientRow).join('')}</tbody></table></div>
    ${pagesMarkup(offset, data.clients)}
    ${data.number_only ? `<p class="lobby-note">번호는 같지만 제목이 확인되지 않은 신고 ${count(data.number_only)}건은 뺐습니다(이전 의회의 같은 번호일 수 있음).</p>` : ''}
    <div class="lobby-browse-tools"><button type="button" data-compare-policy>입장 비교</button></div>`;
}

const pagesMarkup = (offset, total) => total <= PAGE ? '' : `<div class="lobby-pages">
  <button type="button" data-turn="-1"${offset === 0 ? ' disabled' : ''}>이전</button><span>${Math.floor(offset / PAGE) + 1} / ${Math.ceil(total / PAGE)}</span>
  <button type="button" data-turn="1"${offset + PAGE >= total ? ' disabled' : ''}>다음</button></div>`;

async function get(path, signal) {
  const res = await fetch('/api/us/lobbying/' + path, {signal});
  const data = await res.json();
  if (!res.ok) throw Error(data.error || '조회 실패');
  return data;
}

export function mountBillMoney(root, navigate, billId) {
  let controller = null, offset = 0;
  const load = async () => {
    controller?.abort(); controller = new AbortController();
    if (!offset) root.innerHTML = '<h3>이 법안에 로비한 기업·단체</h3><p role="status">조회 중입니다.</p>';
    try {
      root.innerHTML = billMoneyMarkup(await get(`bills/${encodeURIComponent(billId)}?offset=${offset}&limit=${PAGE}`, controller.signal), offset);
    } catch (error) {
      if (error.name !== 'AbortError') root.innerHTML = '<h3>이 법안에 로비한 기업·단체</h3><p>로비 자료를 불러오지 못했습니다.</p>';
    }
  };
  const click = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.turn) { offset = Math.max(0, offset + PAGE * Number(b.dataset.turn)); void load(); }
    else if (b.dataset.client) navigate('lobbying', 'bills:' + new URLSearchParams({client: b.dataset.client}));
    else if (b.dataset.record) navigate('lobbying', b.dataset.record);
    else if (b.hasAttribute('data-compare-policy')) navigate('lobbying', compareLeaf('bill', billId));
  };
  root.addEventListener('click', click);
  void load();
  return () => { controller?.abort(); root.removeEventListener('click', click); };
}

export function topBillsMarkup(data, client, offset = 0) {
  if (!data.total) return `<p>${client ? '이 이름으로 법안을 명시한 신고를 찾지 못했습니다. 영문 이름으로 검색해 보세요.' : '아직 연결된 법안이 없습니다.'}</p>`;
  return `<p>법안 ${count(data.total)}건 · ${client ? '신고 많은 순' : '로비한 기업·단체 많은 순'}</p>
    <ol class="lobby-bill-list" start="${offset + 1}">${data.items.map(b => `<li><button type="button" class="lobby-link" data-policy="${esc(b.bill_id)}">${esc(NICKNAMES[b.bill_id] || b.title)}</button>
      <small>${esc(billLabel(b.bill_id))} · ${client ? '' : `기업·단체 ${count(b.clients)}곳 · `}신고 ${count(b.filings)}건${b.sponsor ? ` · 발의 ${esc(b.sponsor)}` : ''}</small></li>`).join('')}</ol>${pagesMarkup(offset, data.total)}`;
}

export function mountTopBills(root, navigate, initial = new URLSearchParams()) {
  let controller = null, offset = 0;
  const client = (initial.get('client') || '').slice(0, 120);
  root.innerHTML = `<button type="button" data-home>← 로비 탐색</button><h2>${client ? esc(client) + '이(가) 로비한 법안' : '법안별 로비'}</h2>
    <p class="lobby-note">LDA 신고서에 적힌 법안 번호와 제목을 119대 의회 법안과 대조해 연결했습니다(2025년 신고분부터). 법안을 누르면 누가 얼마 규모로 로비했는지 나옵니다.</p>
    <form data-client-form><input name="client" type="search" maxlength="120" value="${esc(client)}" placeholder="기업명으로 찾기 (영문, 예: Coupang)" aria-label="기업명"><button>찾기</button></form>
    <div data-top-bills role="status"></div>`;
  const load = async () => {
    controller?.abort(); controller = new AbortController();
    const target = root.querySelector('[data-top-bills]');
    target.textContent = '조회 중입니다.';
    try {
      target.innerHTML = topBillsMarkup(await get('bills?' + new URLSearchParams({client, offset, limit: PAGE}), controller.signal), client, offset);
    } catch (error) { if (error.name !== 'AbortError') target.textContent = error.message; }
  };
  const click = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.hasAttribute('data-home')) navigate('lobbying');
    else if (b.dataset.policy) navigate('bill', b.dataset.policy);
    else if (b.dataset.turn) { offset = Math.max(0, offset + PAGE * Number(b.dataset.turn)); void load(); }
  };
  const submit = e => {
    e.preventDefault();
    const value = String(new FormData(e.target).get('client') || '').trim();
    navigate('lobbying', value ? 'bills:' + new URLSearchParams({client: value}) : 'bills');
  };
  root.addEventListener('click', click); root.addEventListener('submit', submit);
  void load();
  return () => { controller?.abort(); root.removeEventListener('click', click); root.removeEventListener('submit', submit); };
}
