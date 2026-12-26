import { regions, sectors, laws } from './laws.mjs?v=5';

const productSectors = {
  fuel: 'energy', metals: 'metals', steel: 'steel', cement: 'cement',
  concrete: 'cement', minerals: 'cement', chemicals: 'environment', shipping: 'environment',
};
const defaults = { energy: 'fuel', metals: 'metals', steel: 'steel', cement: 'cement', environment: 'chemicals' };

export function route(hash) {
  if (Object.hasOwn(productSectors, hash)) return { region: 'eu', sector: productSectors[hash], group: hash };
  const [place, topic] = hash.split('/');
  const region = Object.hasOwn(regions, place) ? place : 'eu';
  const sector = Object.hasOwn(sectors, topic) ? topic : 'energy';
  return { region, sector, group: region === 'eu' ? defaults[sector] : undefined };
}

function node(tag, text) {
  const item = document.createElement(tag);
  item.textContent = text;
  return item;
}

function external(label, url, title) {
  const link = node('a', label + ' ↗');
  link.href = url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.setAttribute('aria-label', title + ' ' + label + ' (새 창)');
  return link;
}

function navigation(id, entries, active, href) {
  const nav = document.getElementById(id);
  if (!nav.childElementCount) {
    for (const [key, [label, detail]] of Object.entries(entries)) {
      const a = node('a', label);
      if (id === 'sectors') a.append(node('small', detail));
      a.dataset.key = key;
      nav.append(a);
    }
  }
  for (const link of nav.children) {
    link.href = href(link.dataset.key);
    if (link.dataset.key === active) link.setAttribute('aria-current', 'true');
    else link.removeAttribute('aria-current');
  }
}

let versions;
let pending;
function updateLinks() {
  const status = document.getElementById('version-info');
  const links = document.querySelectorAll('#law-list [data-celex]');
  if (!links.length) return; // A national view may have opened during the request.
  let found = 0;
  for (const slot of links) {
    const { celex, title } = slot.dataset;
    const date = versions?.[celex];
    if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) continue;
    const id = '0' + celex.slice(1) + '-' + date.replaceAll('-', '');
    slot.replaceChildren(external('통합본 ' + date, 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:' + id, title));
    found++;
  }
  status.textContent = !versions ? 'EU 출판국에서 통합본 조회 중…'
    : (found ? 'EU 출판국 통합본 ' + found + '/' + links.length + '건 · 날짜는 통합본 기준일입니다.' : '통합본 정보를 불러오지 못했습니다.')
      + ' 최신 개정·시행 여부는 EUR-Lex 원문에서 확인하세요.';
}

async function loadVersions() {
  try {
    const res = await fetch('/api/europe/law-versions', { signal: AbortSignal.timeout(15000) });
    versions = res.ok ? (await res.json()).versions || {} : {};
  } catch {
    versions = {};
  } finally {
    pending = null;
    updateLinks();
  }
}

export function renderDirectory({ region, sector, group }) {
  navigation('regions', regions, region, key => '#' + key + '/' + sector);
  navigation('sectors', sectors, sector, key => '#' + region + '/' + key);
  const entries = laws[region].filter(law => law.sectors.includes(sector));
  const [country, publisher] = regions[region];
  document.getElementById('directory-title').textContent = country + ' · ' + sectors[sector][0] + ' 법령';
  const jump = document.getElementById('eu-link');
  jump.hidden = region === 'eu' && !group;
  jump.textContent = group ? '품목별 적용 여부·계산 ↓' : 'EU 공통 규제 보기 →';
  jump.href = group ? '#tools-title' : '#eu/' + sector;
  jump.onclick = group ? event => {
    event.preventDefault();
    document.getElementById('tools-title').focus({ preventScroll: true });
    document.getElementById('tools-title').scrollIntoView();
  } : null;
  document.getElementById('eu-tools').hidden = !group;
  document.getElementById('law-list').replaceChildren(...entries.map(law => {
    const li = document.createElement('li');
    const heading = node('strong', law.title);
    heading.append(node('small', law.reference));
    const actions = document.createElement('div');
    actions.append(external(law.url.endsWith('.pdf') ? '통합본 PDF' : '원문', law.url, law.title));
    if (law.celex) {
      const span = document.createElement('span');
      span.dataset.celex = law.celex;
      span.dataset.title = law.title;
      actions.append(span);
    }
    li.append(heading, node('span', typeof law.note === 'string' ? law.note : law.note[sector]), actions);
    return li;
  }));
  const status = document.getElementById('version-info');
  if (!entries.length) status.textContent = '등록된 법령이 없습니다. 규제 적용 여부는 별도 확인이 필요합니다.';
  else if (region === 'eu') {
    updateLinks();
    if (!pending && !Object.keys(versions || {}).length) pending = loadVersions();
  } else {
    status.textContent = publisher + '에서 현행 조문과 시행일을 확인하세요. ' +
      (region === 'uk' ? '영국은 EU와 별도 관할입니다.' : 'EU 공통 규제와 국내 이행법을 함께 확인하세요.');
  }
}
