const esc = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char]);
const types = {
  diplomatic: '대사관·영사관',
  government: '기타 정부기관',
  civil_society: '시민단체·재단·협회',
  business: '기업',
  unknown: '유형 미확인',
};
// DOJ inventory spellings -> Korean (the SQL directory already folds Great Britain/
// England/Scotland into United Kingdom and West Germany into Germany). Defunct
// states keep their own entry, marked 과거. Unlisted names stay in English.
const countryNames = {
  'KOREA, SOUTH': '한국', 'KOREA, NORTH': '북한', JAPAN: '일본', CHINA: '중국', TAIWAN: '대만', 'HONG KONG': '홍콩',
  MACAU: '마카오', MONGOLIA: '몽골', VIETNAM: '베트남', THAILAND: '태국', PHILIPPINES: '필리핀', INDONESIA: '인도네시아',
  MALAYSIA: '말레이시아', SINGAPORE: '싱가포르', CAMBODIA: '캄보디아', 'MYANMAR (BURMA)': '미얀마', INDIA: '인도',
  PAKISTAN: '파키스탄', BANGLADESH: '방글라데시', 'SRI LANKA': '스리랑카', NEPAL: '네팔', AFGHANISTAN: '아프가니스탄',
  KAZAKHSTAN: '카자흐스탄', UZBEKISTAN: '우즈베키스탄', AUSTRALIA: '호주', 'NEW ZEALAND': '뉴질랜드',
  'UNITED KINGDOM': '영국', IRELAND: '아일랜드', FRANCE: '프랑스',
  GERMANY: '독일', 'GERMAN DEMOCRATIC REPUBLIC': '동독(과거)',
  NETHERLANDS: '네덜란드', BELGIUM: '벨기에', LUXEMBOURG: '룩셈부르크', SWITZERLAND: '스위스', AUSTRIA: '오스트리아',
  ITALY: '이탈리아', SPAIN: '스페인', PORTUGAL: '포르투갈', GREECE: '그리스', SWEDEN: '스웨덴', NORWAY: '노르웨이',
  DENMARK: '덴마크', FINLAND: '핀란드', ICELAND: '아이슬란드', POLAND: '폴란드', CZECHIA: '체코', HUNGARY: '헝가리',
  ROMANIA: '루마니아', BULGARIA: '불가리아', SERBIA: '세르비아', CROATIA: '크로아티아', UKRAINE: '우크라이나',
  RUSSIA: '러시아', USSR: '소련(과거)', CZECHOSLOVAKIA: '체코슬로바키아(과거)', YUGOSLAVIA: '유고슬라비아(과거)',
  GEORGIA: '조지아', ARMENIA: '아르메니아', AZERBAIJAN: '아제르바이잔', TURKEY: '튀르키예', ISRAEL: '이스라엘',
  PALESTINE: '팔레스타인', LEBANON: '레바논', JORDAN: '요르단', SYRIA: '시리아', IRAQ: '이라크', IRAN: '이란',
  'SAUDI ARABIA': '사우디아라비아', 'UNITED ARAB EMIRATES': '아랍에미리트', QATAR: '카타르', KUWAIT: '쿠웨이트',
  BAHRAIN: '바레인', OMAN: '오만', YEMEN: '예멘', EGYPT: '이집트', MOROCCO: '모로코', ALGERIA: '알제리',
  TUNISIA: '튀니지', LIBYA: '리비아', NIGERIA: '나이지리아', GHANA: '가나', KENYA: '케냐', ETHIOPIA: '에티오피아',
  'SOUTH AFRICA': '남아프리카공화국', ANGOLA: '앙골라', 'CONGO, DEMOCRATIC REPUBLIC OF THE': '콩고민주공화국',
  CANADA: '캐나다', MEXICO: '멕시코', CUBA: '쿠바', HAITI: '아이티', 'DOMINICAN REPUBLIC': '도미니카공화국',
  JAMAICA: '자메이카', GUATEMALA: '과테말라', HONDURAS: '온두라스', 'EL SALVADOR': '엘살바도르', NICARAGUA: '니카라과',
  'COSTA RICA': '코스타리카', PANAMA: '파나마', COLOMBIA: '콜롬비아', VENEZUELA: '베네수엘라', ECUADOR: '에콰도르',
  PERU: '페루', BOLIVIA: '볼리비아', CHILE: '칠레', ARGENTINA: '아르헨티나', BRAZIL: '브라질', URUGUAY: '우루과이',
  PARAGUAY: '파라과이', 'UNITED STATES': '미국', INTERNATIONAL: '국제기구·다국적', UNKNOWN: '미상',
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
  return `<div class="lobby-table-wrap"><table class="lobby-fara-table">
    <thead><tr><th>외국 의뢰인</th><th>신고 국가·지역</th><th>기관 유형</th><th>등록 대리인</th><th>등록일</th><th>원문</th></tr></thead>
    <tbody>${items.map(row => `<tr>
      <td data-label="외국 의뢰인">${esc(row.principal_name)}</td><td data-label="국가·지역">${esc(countryLabel(row.country))}</td>
      <td data-label="유형">${esc(types[row.principal_type] ?? types.unknown)}${row.principal_type !== 'unknown' ? '<small>명칭 기준</small>' : ''}</td>
      <td data-label="등록 대리인">${esc(row.registrant_name || '미기재')}</td><td data-label="등록일">${esc(row.registered_on || '미기재')}</td><td data-label="원문">${officialLink(row.source_url)}</td>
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
      country.innerHTML = '<option value="">모든 국가·지역</option>' + [...data.countries].sort((a, b) => b.count - a.count)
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
