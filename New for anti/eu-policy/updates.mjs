async function feed(name) {
  const response = await fetch('/api/europe/law-versions?feed=' + name, {signal: AbortSignal.timeout(30000)});
  if (!response.ok) throw Error('Unavailable');
  return response.json();
}

let recentRequest;
export async function showRecent({region, sector}) {
  const box = document.querySelector('#recent');
  box.hidden = region !== 'eu';
  if (box.hidden) return;
  const list = box.querySelector('ul');
  const summary = box.querySelector('summary');
  list.replaceChildren();
  summary.textContent = '최근 30일 · EU 신규·개정 법령 조회 중…';
  box.dataset.sector = sector;
  try {
    const {entries} = await (recentRequest ??= feed('recent'));
    if (box.dataset.sector !== sector) return;
    const rows = entries.filter(row => row.sectors.includes(sector));
    summary.textContent = '최근 30일 · EU 신규·개정 법령 후보 ' + rows.length + '건';
    for (const row of rows) {
      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:' + encodeURIComponent(row.id);
      a.target = '_blank';
      a.rel = 'noreferrer';
      a.textContent = row.title + ' ↗';
      li.append(row.date + ' · ', a);
      list.append(li);
    }
  } catch {
    recentRequest = null;
    summary.textContent = '신규 법령 조회 실패 · EUR-Lex에서 확인하세요';
  }
}

export async function loadPrices(quarter, prices, recalculate) {
  const note = document.querySelector('#price-source');
  try {
    const {values} = await feed('cbam');
    if (!Object.keys(values).length) throw Error('Missing prices');
    for (const option of quarter.options) {
      const price = values[option.value];
      if (!Number.isFinite(price)) continue;
      prices[option.value] = price;
      option.textContent = option.value.slice(1) + '분기 · €' + price.toFixed(2);
    }
    note.textContent = 'EU 집행위 2026년 공표 가격 조회 완료 · ' + Object.keys(values).length + '개 분기';
    recalculate();
  } catch {
    note.textContent = '가격 조회 실패 · 기존 2026년 공표값으로 예시 계산합니다.';
  }
}

export function tariffLookup(rate, recalculate, setSap) {
  const code = document.querySelector('#taric-code');
  const result = document.querySelector('#taric-result');
  const lookup = document.querySelector('#taric-lookup');
  const sapNote = document.querySelector('#sap-source');
  let prefix, revision = 0;
  function clear() {
    revision++;
    result.replaceChildren();
    rate.value = '';
    recalculate();
  }
  code.addEventListener('input', clear);
  async function query(sap) {
    const target = sap ? sapNote : result;
    const value = sap ? '3906909017' : code.value.trim();
    if (!/^\d{10}$/.test(value) || !value.startsWith(prefix)) {
      target.textContent = '선택 품목 ' + prefix + '로 시작하는 TARIC 10자리가 필요합니다.';
      return;
    }
    const current = revision;
    target.textContent = 'TARIC 조회 중…';
    try {
      const data = await feed('taric&code=' + value);
      if (current !== revision && !sap) return;
      if (data.code !== value) throw Error('Mismatch');
      if (sap) {
        if (!data.sap) throw Error('Invoice conditions unavailable');
        sapNote.textContent = data.date + ' · TARIC 반덤핑 C766 ' + data.sap.c766 + '% / C999 ' + data.sap.c999 + '%';
        setSap(data.sap);
        return;
      }
      const link = document.createElement('a');
      link.href = 'https://ec.europa.eu/taxation_customs/dds2/taric/measures.jsp?Lang=en&Area=KR&Expand=true&Taric=' + value;
      link.textContent = 'TARIC ' + data.date + ' ↗';
      link.target = '_blank';
      link.rel = 'noreferrer';
      target.replaceChildren(link);
      for (const [key, label] of [['base','일반'],['preference','한국산 특혜']]) {
        if (!Number.isFinite(data[key])) continue;
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = label + ' ' + data[key] + '% 적용';
        button.onclick = () => { rate.value = data[key]; recalculate(); };
        target.append(button);
      }
      if (!target.querySelector('button')) target.append(' 단일 종가세율 미확인');
    } catch {
      if (sap) sapRequested = false;
      if (sap || current === revision) target.textContent = '세율 미확인 · TARIC에서 직접 확인하세요.';
    }
  }
  lookup.onclick = () => { clear(); query(false); };
  let sapRequested = false;
  return product => {
    clear();
    prefix = product.sapDuty ? '3906909017' : product.code.split('/')[0].replace(/\D/g, '');
    code.value = prefix;
    if (product.sapDuty && !sapRequested) {
      sapRequested = true;
      query(true);
    }
  };
}
