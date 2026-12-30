import { search } from './search.mjs';
const cbam = 'https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/price-cbam-certificates_en';
const taric = 'https://ec.europa.eu/taxation_customs/dds2/taric/';
const keywords = {
  energy: 'coal|petroleum|natural gas|electricity|energy|methane|crude oil|hydrogen',
  environment: 'environment|emission|carbon border|pollut|waste|climate|REACH Regulation',
  metals: 'aluminium|aluminum|copper|zinc|nickel|bauxite|critical raw materials',
  steel: 'steel|iron ore|pig iron|ferrous scrap',
  renewables: 'renewable|solar|wind power|wind turbine|photovoltaic|biofuel',
  cement: 'cement|clinker|concrete',
};
const iso = date => date.toISOString().slice(0, 10);
const plain = html => html.replace(/<script[\s\S]*?<\/script>/gi, '').replace(/<[^>]+>/g, ' ')
  .replace(/&nbsp;|&#160;/g, ' ').replace(/\s+/g, ' ').trim();

export function prices(html) {
  const values = {};
  for (const table of html.match(/<table\b[\s\S]*?<\/table>/gi) || []) {
    if (!plain(table).includes('Quarter of application')) continue;
    for (const row of table.match(/<tr\b[\s\S]*?<\/tr>/gi) || []) {
      const match = plain(row).match(/^Q([1-4]) 2026 \d{1,2} [A-Za-z]+ 20(?:26|27) (\d{1,4}[.,]\d{2})$/);
      if (match) values['q' + match[1]] = Number(match[2].replace(',', '.'));
    }
  }
  if (!Object.keys(values).length) throw Error('No 2026 prices');
  return { values, source: cbam };
}

async function recent(read, now) {
  const start = iso(new Date(now.getTime() - 29 * 86400000));
  const query = `PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
SELECT DISTINCT ?id ?date ?title WHERE {
 ?w cdm:work_date_document ?date ; cdm:resource_legal_id_celex ?id .
 FILTER (?date >= "${start}"^^xsd:date && ?date <= "${iso(now)}"^^xsd:date)
 FILTER (regex(str(?id),"^3[0-9]{4}[RLD][0-9]{4}$"))
 ?e cdm:expression_belongs_to_work ?w ; cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ; cdm:expression_title ?title .
 FILTER(regex(str(?title),"${Object.values(keywords).join("|")}","i"))
} ORDER BY DESC(?date) LIMIT 150`;
  const url = new URL('https://publications.europa.eu/webapi/rdf/sparql');
  url.search = new URLSearchParams({query, format:'application/sparql-results+json'});
  const rows = JSON.parse(await read(url)).results.bindings;
  if (!Array.isArray(rows)) throw Error('Missing query results');
  const entries = new Map();
  for (const row of rows) {
    const id = row.id?.value, date = row.date?.value, title = row.title?.value?.replace(/\s+/g, ' ');
    if (!/^3\d{4}[RLD]\d{4}$/.test(id) || !/^\d{4}-\d{2}-\d{2}$/.test(date)
        || date < start || date > iso(now) || !title) continue;
    if (/list of (?:individuals .*?serve as )?arbitrators|feed additives? for/i.test(title)) continue;
    const sectors = Object.keys(keywords).filter(key => new RegExp('\\b(?:' + keywords[key] + ')', 'i').test(title));
    if (sectors.length) entries.set(id, {id, date, title: title.slice(0, 650), sectors});
  }
  if (rows.length && !rows.some(row => row.id?.value && row.date?.value && row.title?.value)) throw Error('Unexpected metadata');
  return { start, entries: [...entries.values()] };
}

function single(text, regex) {
  const matches = [...text.matchAll(regex)];
  return matches.length === 1 ? Number(matches[0][1]) : null;
}

async function duties(read, code, now) {
  const day = iso(now).replaceAll('-', '');
  const source = taric + 'measures.jsp?Lang=en&Taric=' + code + '&Area=KR&Expand=true&SimDate=' + day;
  const page = await read(source);
  const frames = [...page.matchAll(/src=['"](measures_details\.jsp\?[^'"]+)['"]/g)];
  const frame = frames.find(match => match[1].includes('FrameId=taric_' + code + '_'));
  if (!frame) throw Error('Not a leaf code');
  const url = new URL(frame[1].replaceAll('&amp;', '&'), taric);
  if (url.searchParams.get('Area') !== 'KR' || url.searchParams.get('SimDate') !== day
      || url.searchParams.get('Taric') !== code) throw Error('Wrong TARIC context');
  const html = await read(url);
  const text = plain(html);
  const kr = text.split('Korea, Republic of (South Korea) (KR)')[1]?.split('All third countries')[0] || '';
  const base = single(text.split('Korea, Republic of (South Korea) (KR)')[0], /Third country duty \([\d -]+\) : (\d+(?:\.\d+)?) %(?! [+/])/g);
  const preference = single(kr, /Tariff preference \([\d -]+\) : (\d+(?:\.\d+)?) %(?! [+/])/g);
  const result = { source, code, date: iso(now), base, preference };
  if (code === '3906909017') {
    const sid = html.match(/C766:[\s\S]{0,1500}?measures_conditions\.jsp\?MeasureSid=(\d+)/)?.[1];
    const other = single(kr, /Definitive anti-dumping duty \([\d -]+\) : (\d+(?:\.\d+)?) % [^:]{1,90}Additional Code C999:/g);
    if (sid && other !== null && kr.includes('Additional Code C766: LG Chem Ltd')) {
      const conditions = plain(await read(taric + 'measures_conditions.jsp?MeasureSid=' + sid + '&Lang=en&LangDescr=&SimDate=' + day));
      const invoice = single(conditions, /D 008 Apply the amount of the action \(see components\) (\d+(?:\.\d+)?) %/g);
      if (invoice !== null && conditions.includes('D008 Invoice with a signed declaration')) {
        result.sap = { c766: invoice, c999: other };
      }
    }
  }
  return result;
}

export async function updates(params, get, now = new Date()) {
  const feed = params.get('feed'), code = params.get('code');
  const signal = AbortSignal.timeout(27000);
  async function read(url) {
    // Workers reject redirect: 'error'; 'manual' leaves a 3xx, which is not ok.
    const response = await get(url, { signal, redirect: 'manual' });
    if (!response.ok) throw Error('Source unavailable');
    return response.text();
  }
  try {
    let data;
    if (feed === 'recent') data = await recent(read, now);
    else if (feed === 'cbam') data = prices(await read(cbam));
    else if (feed === 'taric' && /^(?:25|27|38|39|72|73|74|76|79)\d{8}$/.test(code)) data = await duties(read, code, now);
    else if (feed === 'search') {
      data = await search(params, get, now);
      if (!data) return new Response(null, {status:400});
    }
    else return new Response(null, {status:400});
    return Response.json(data, { headers: { 'Cache-Control': 'public, max-age=900' } });
  } catch {
    return Response.json({ unavailable:true }, {status:503, headers:{'Cache-Control':'no-store'}});
  }
}
