const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char]);
const types = {
  diplomatic: '대사관·영사관',
  government: '기타 정부기관',
  civil_society: '시민단체·재단·협회',
  business: '기업',
  unknown: '유형 미확인',
};
const countryNames = {
  'KOREA, SOUTH': '한국', JAPAN: '일본', CHINA: '중국', TAIWAN: '대만', 'HONG KONG': '홍콩',
  unreported: '국가·지역 미기재',
};
const countryLabel = value => Object.hasOwn(countryNames, value) ? countryNames[value] : value;
const count = value => Number(value).toLocaleString('ko-KR');
const pageSize = 25;
const officialLink = value => {
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && url.hostname === 'efile.fara.gov' && !url.username && !url.password) {
      return `<a href="${esc(url.href)}" target="_blank" rel="noopener noreferrer">법무부 신고 ↗</a>`;
    }
  } catch { /* Some inventory rows lack a valid source link. */ }
  return '';
};

function entries(items) {
  if (!items.length) return '<p>조건에 맞는 외국 의뢰인 등록이 없습니다.</p>';
  return `<div class="lobby-table-wrap"><table>
    <thead><tr><th>외국 의뢰인</th><th>신고 국가·지역</th><th>기관 유형</th><th>등록 대리인</th><th>등록일</th><th>원문</th></tr></thead>
    <tbody>${items.map(row => `<tr>
      <td>${esc(row.principal_name)}</td><td>${esc(countryLabel(row.country))}</td>
      <td>${esc(types[row.principal_type] ?? types.unknown)}${row.principal_type !== 'unknown' ? '<small>명칭 기준</small>' : ''}</td>
      <td>${esc(row.registrant_name || '미기재')}</td><td>${esc(row.registered_on || '미기재')}</td><td>${officialLink(row.source_url)}</td>
    </tr>`).join('')}</tbody></table></div>`;
}

export function mountFaraPrincipals(root, navigate) {
  let active = true;
  let controller;
  let offset = 0;
  root.innerHTML = `<button type="button" data-fara-back>← 신고 검색</button>
    <h2>FARA 외국 의뢰인</h2>
    <p class="lobby-note">미 법무부 명부의 신고 국가·지역입니다. 유형은 명칭 기준이며 법적 지위는 원문에서 확인할 수 있습니다. 같은 의뢰인의 등록이 여러 건 있을 수 있습니다.</p>
    <form data-fara-form>
      <input name="q" type="search" maxlength="120" placeholder="외국 의뢰인 이름" aria-label="외국 의뢰인 이름">
      <select name="country" aria-label="신고 국가·지역"><option value="">모든 국가·지역</option></select>
      <select name="principal_type" aria-label="기관 유형"><option value="">모든 기관 유형</option>${Object.entries(types)
        .map(([value,label]) => `<option value="${value}">${label}</option>`).join('')}</select>
      <button>검색</button>
    </form>
    <p data-fara-types></p>
    <div data-fara-results role="status"></div>
    <div class="lobby-pages"><button type="button" data-fara-page="prev" disabled>이전</button>
      <span data-fara-page-label></span><button type="button" data-fara-page="next" disabled>다음</button></div>`;
  const form = root.querySelector('[data-fara-form]');
  const results = root.querySelector('[data-fara-results]');
  const prev = root.querySelector('[data-fara-page="prev"]');
  const next = root.querySelector('[data-fara-page="next"]');
  const load = async () => {
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const query = new URLSearchParams(new FormData(form));
    query.set('offset', String(offset));
    prev.disabled = next.disabled = true;
    results.textContent = '외국 의뢰인을 불러오는 중입니다.';
    try {
      const response = await fetch('/api/us/lobbying/fara/principals?' + query, { signal:request.signal });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '조회 실패');
      if (!active || request.signal.aborted) return;
      const country = form.elements.country;
      const selected = query.get('country');
      country.innerHTML = '<option value="">모든 국가·지역</option>' + data.countries
        .map(row => `<option value="${esc(row.country)}">${esc(countryLabel(row.country))} (${count(row.count)})</option>`).join('');
      country.value = selected;
      root.querySelector('[data-fara-types]').textContent = data.principal_types
        .map(row => `${types[row.principal_type] || types.unknown} ${count(row.count)}건`).join(' · ');
      results.innerHTML = `<p>검색 결과 ${count(data.total)}건</p>` + entries(data.items);
      const pages = Math.ceil(data.total / pageSize);
      root.querySelector('[data-fara-page-label]').textContent = pages ? `${Math.floor(offset / pageSize) + 1} / ${pages}` : '';
      prev.disabled = offset === 0;
      next.disabled = offset + pageSize >= data.total;
    } catch (error) {
      if (active && !request.signal.aborted) results.textContent = error.message;
    }
  };
  const click = event => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-fara-back')) navigate('lobbying');
    if (button.dataset.faraPage) {
      offset = Math.max(0, offset + (button.dataset.faraPage === 'next' ? pageSize : -pageSize));
      void load();
    }
  };
  const submit = event => {
    event.preventDefault();
    offset = 0;
    void load();
  };
  root.addEventListener('click', click);
  form.addEventListener('submit', submit);
  void load();
  return () => {
    active = false;
    controller?.abort();
    root.removeEventListener('click', click);
    form.removeEventListener('submit', submit);
  };
}
