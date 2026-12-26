// Title search over the EU Publications Office metadata: acts in sector 3 and Commission proposals.
// Titles are searched in English, so Korean trade terms are translated from a fixed list.
export const terms = {
  '탄소국경조정': ['carbon border', '2023/956'], '탄소국경': ['carbon border', '2023/956'], '배출권거래': ['emission trading', 'allowance trading', 'emissions trading'],
  '배출권': ['emission allowances', 'allowance trading', 'emissions trading'], '온실가스': ['greenhouse gas'], '산업배출': ['industrial emissions'],
  '배출': ['emission', 'emissions'], '탄소': ['carbon'], '이산화탄소': ['carbon dioxide', 'CO2'], '메탄': ['methane'], '기후': ['climate'],
  '반덤핑': ['anti-dumping'], '상계관세': ['countervailing', 'anti-subsidy'], '세이프가드': ['safeguard'], '관세할당': ['tariff quota', 'tariff quotas'],
  '관세': ['customs', 'tariff', 'duty', 'duties'], '쿼터': ['quota', 'quotas'], '보조금': ['subsidy', 'subsidies', 'State aid'], '제재': ['restrictive measures'],
  '원산지': ['origin'], '자유무역협정': ['free trade agreement'], '수입': ['import', 'imports'], '수출': ['export', 'exports'], '통관': ['customs'],
  '철스크랩': ['scrap'], '스크랩': ['scrap'], '철강': ['steel'], '강관': ['tubes', 'pipes'], '열연': ['hot-rolled', 'hot rolled'],
  '냉연': ['cold-rolled', 'cold rolled'], '스테인리스': ['stainless'], '철광석': ['iron ore'], '선철': ['pig iron'],
  '알루미늄': ['aluminium'], '구리': ['copper'], '아연': ['zinc'], '니켈': ['nickel'], '리튬': ['lithium'], '핵심원자재': ['critical raw materials'], '희토류': ['rare earth', 'rare earths', 'critical raw materials'],
  '비철금속': ['non-ferrous'], '금속': ['metal', 'metals'], '석탄': ['coal'], '코크스': ['coke'], '석유': ['petroleum', 'oil'], '원유': ['crude oil'],
  '천연가스': ['natural gas'], '가스': ['gas'], '전력': ['electricity'], '전기': ['electricity', 'electrical'], '에너지효율': ['energy efficiency'], '에너지': ['energy'],
  '수소': ['hydrogen'], '원자력': ['nuclear'], '재생에너지': ['renewable'], '태양광': ['photovoltaic', 'solar'], '풍력': ['wind'], '바이오연료': ['biofuel', 'biofuels'],
  '배터리': ['battery', 'batteries'], '시멘트': ['cement'], '콘크리트': ['concrete'], '건설제품': ['construction products'], '화학물질': ['chemical', 'chemicals'],
  '비료': ['fertiliser', 'fertilisers'], '플라스틱': ['plastic', 'plastics'], '포장재': ['packaging'], '포장': ['packaging'], '폐기물': ['waste'], '환경': ['environment', 'environmental'],
  '물': ['water'], '산림벌채': ['deforestation'], '공급망실사': ['due diligence'], '실사': ['due diligence'], '강제노동': ['forced labour'], '지속가능성': ['sustainability'],
  '해운': ['maritime', 'shipping'], '선박': ['ship', 'ships', 'vessels'], '항만': ['port', 'ports'], '항공': ['aviation', 'air transport'], '전기차': ['electric vehicle', 'electric vehicles'], '자동차': ['vehicle', 'vehicles', 'cars'],
  '반도체': ['semiconductor', 'semiconductors'], '식품': ['food'], '농산물': ['agricultural products'], '밀': ['wheat'], '옥수수': ['maize'], '설탕': ['sugar'], '대두': ['soya', 'soybean'],
  '한국산': ['Korea'], '한국': ['Korea'], '중국산': ['China'], '중국': ['China'], '러시아산': ['Russia', 'Russian'], '러시아': ['Russia', 'Russian'], '우크라이나': ['Ukraine'],
  '미국': ['United States'], '일본': ['Japan'], '인도네시아': ['Indonesia'], '인도': ['India'], '튀르키예': ['Turkey', 'Türkiye'], '베트남': ['Vietnam', 'Viet Nam'], '벨라루스': ['Belarus'], '이란': ['Iran'],
};
const acronyms = { cbam: ['carbon border', '2023/956'], ets: ['emission allowance', 'allowance trading', 'emissions trading'], reach: ['REACH'], ppwr: ['packaging'],
  eudr: ['deforestation'], cra: ['cyber resilience'], crma: ['critical raw materials'], fta: ['free trade agreement'], csddd: ['due diligence'], csrd: ['sustainability reporting'] };
const keys = Object.keys(terms).sort((a, b) => b.length - a.length);
const stop = new Set(['the', 'of', 'and', 'or', 'on', 'in', 'to', 'for', 'a', 'an', 'eu', 'act', 'law', 'regulation', 'directive', 'decision']);
// Endings and generic words that carry no search meaning once the terms above are taken out.
const filler = /^(?:법|법안|법률|법령|규정|규제|지침|결정|제도|제|조치|관련|산|및|의|에|을|를|이|가|은|는|와|과|대|대한)*$/;

const pad = value => String(value).padStart(4, '0');
export function celexIds(text) {
  const direct = text.toUpperCase().match(/^(?:3\d{4}[RLD]\d{4}|5\d{4}PC\d{4})$/);
  if (direct) return [direct[0]];
  const pair = text.match(/(?<!\d)(\d{1,4})\/(\d{1,4})(?!\d)/);
  if (!pair) return null;
  const ids = [];
  const year = value => (value.length === 2 && Number(value) >= 52 ? 1900 + Number(value) : Number(value));
  for (const [y, n] of [[pair[1], pair[2]], [pair[2], pair[1]]]) {
    if (y.length !== 4 && y.length !== 2) continue;
    if (year(y) < 1952 || year(y) > 2099) continue;
    for (const kind of ['R', 'L', 'D']) ids.push('3' + year(y) + kind + pad(n));
  }
  return ids.length ? ids : null;
}

// Returns { ids } | { groups, unknown }. Each group is a list of alternatives; groups are ANDed.
export function parse(input) {
  const text = String(input || '').normalize('NFC').trim().slice(0, 100);
  const ids = celexIds(text);
  if (ids) return { ids };
  const groups = [], unknown = [];
  let korean = text.replace(/[^\p{Script=Hangul}\s]+/gu, ' ');
  for (const key of keys) {
    if (!korean.includes(key)) continue;
    // One-letter words such as 물 or 밀 would match inside other words.
    if (key.length === 1 && !korean.split(/\s+/).includes(key)) continue;
    korean = korean.replaceAll(key, ' ');
    groups.push(terms[key]);
  }
  for (const rest of korean.split(/\s+/)) if (rest && !filler.test(rest)) unknown.push(rest);
  for (const word of text.match(/[A-Za-z][A-Za-z0-9-]*[A-Za-z0-9]/g) || []) {
    const lower = word.toLowerCase();
    if (stop.has(lower)) continue;
    groups.push(acronyms[lower] || [lower.length >= 4 && !lower.includes('-') ? lower + '*' : lower]);
  }
  return { groups: groups.slice(0, 6), unknown };
}

const kinds = { all: '^(3[0-9]{4}[RLD][0-9]{4}|5[0-9]{4}PC[0-9]{4})$', R: '^3[0-9]{4}R[0-9]{4}$', L: '^3[0-9]{4}L[0-9]{4}$', D: '^3[0-9]{4}D[0-9]{4}$', PC: '^5[0-9]{4}PC[0-9]{4}$' };
const SIZE = 30;

// Every value placed in the query comes from a fixed list or from [A-Za-z0-9-] words.
export function buildQuery({ ids, groups }, { kind = 'all', force = false, since = '', page = 0 } = {}) {
  const match = ids
    ? 'VALUES ?celex { ' + ids.map(id => '"' + id + '"^^xsd:string').join(' ') + ' }'
    : `?e cdm:expression_title ?title . ?title bif:contains "${groups.map(list => '(' + list.map(word => "'" + word + "'").join(' OR ') + ')').join(' AND ')}" .`;
  return `PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?celex ?date ?title ?force WHERE {
 ${match}
 ?w cdm:resource_legal_id_celex ?celex ; cdm:work_date_document ?date .
 ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?title .
 ${force ? '?w cdm:resource_legal_in-force ?force . FILTER(str(?force) IN ("1","true"))' : 'OPTIONAL { ?w cdm:resource_legal_in-force ?force }'}
 FILTER(regex(str(?celex),"${kinds[kind]}"))
 ${since ? 'FILTER(?date >= "' + since + '"^^xsd:date)' : ''}
} ORDER BY DESC(?date) DESC(?celex) LIMIT ${SIZE + 1} OFFSET ${page * SIZE}`;
}

export async function search(params, get, now = new Date()) {
  const kind = params.get('kind') || 'all', years = params.get('years') || '', page = Number(params.get('page') || 0);
  if (!Object.hasOwn(kinds, kind) || !['', '1', '5', '10'].includes(years) || !Number.isInteger(page) || page < 0 || page > 20) return null;
  const parsed = parse(params.get('q'));
  const used = parsed.ids || parsed.groups.map(list => list.map(word => word.replace('*', '')).join(' / '));
  const unknown = parsed.unknown || [];
  // A partly understood query would silently return a broader answer, so ask for better words instead.
  if (!used.length || unknown.length) return { used, unknown, entries: [], more: false };
  const since = years ? new Date(Date.UTC(now.getUTCFullYear() - Number(years), now.getUTCMonth(), now.getUTCDate())).toISOString().slice(0, 10) : '';
  const url = new URL('https://publications.europa.eu/webapi/rdf/sparql');
  url.search = new URLSearchParams({
    query: buildQuery(parsed, { kind, force: params.get('force') === '1', since, page }), format: 'application/sparql-results+json',
  });
  const response = await get(url, {
    signal: AbortSignal.timeout(20000), redirect: 'manual',
    cf: { cacheEverything: true, cacheTtlByStatus: { '200': 21600, '400-599': 0 } },
  });
  if (!response.ok) throw Error('Publications Office unavailable');
  const rows = (await response.json()).results.bindings;
  const entries = new Map();
  for (const row of rows.slice(0, SIZE)) {
    const id = row.celex?.value, date = row.date?.value, title = row.title?.value?.replace(/\s+/g, ' ').trim();
    if (!/^(?:3\d{4}[RLD]|5\d{4}PC)\d{4}$/.test(id) || !/^\d{4}-\d{2}-\d{2}$/.test(date) || !title || entries.has(id)) continue;
    const flag = row.force?.value;
    entries.set(id, { id, date, title: title.slice(0, 650), force: id[0] === '5' || flag === undefined ? null : ['1', 'true'].includes(flag) });
  }
  return { used, unknown, entries: [...entries.values()], more: rows.length > SIZE };
}
