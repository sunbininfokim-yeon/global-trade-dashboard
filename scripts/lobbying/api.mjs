import { positionFromEvidence } from './positions.mjs';
import { cases } from './cases.mjs';
import { THEMES, DIMENSIONS, truncate } from './cards.mjs';

const SELECT = 'record_id,source,kind,source_url,source_date,registrant_name,client_name,title,country_raw,country_codes,related_countries,topics,text_state,updated_at';
const TOPICS = new Set(['supply_chain','mining','agriculture','semiconductors','data_centers','steel']);
const TYPES = new Set(['bill','public_law','executive_order','regulation']);
const json = (body, status=200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type':'application/json; charset=utf-8', 'Cache-Control':'public, max-age=60' }
});
const identity = value => /^[a-zA-Z0-9:_-]{1,200}$/.test(value || '');
const bounded = (value, fallback, max) => Math.min(max, Math.max(0, Number.isSafeInteger(Number(value)) && value !== null ? Number(value) : fallback));

const FILING_ID = /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i;
const names = list => (Array.isArray(list) ? list : []);

// Only what the detail page shows; the official page has the rest.
export function slimFiling(row) {
  const amount = row.expenses ?? row.income;
  return {
    filing_year: row.filing_year, period: row.filing_period, type: row.filing_type_display,
    client: row.client?.name ?? null, client_about: row.client?.general_description ?? null, registrant: row.registrant?.name ?? null,
    amount: amount == null || amount === '' ? null : Number(amount), in_house: row.expenses != null || row.client?.name === row.registrant?.name,
    foreign_entities: names(row.foreign_entities).map(e => ({name: e.name, country: e.country ?? null})),
    activities: names(row.lobbying_activities).map(a => ({
      code: a.general_issue_code ?? null, issue: a.general_issue_code_display ?? null, description: a.description ?? '',
      agencies: names(a.government_entities).map(g => g.name).filter(Boolean),
      lobbyists: names(a.lobbyists).map(l => [l.lobbyist?.first_name, l.lobbyist?.last_name].filter(Boolean).join(' ')).filter(Boolean),
    })),
  };
}

// The full filing, read from lda.gov when someone opens it. A filing never
// changes (amendments get a new id), so KV keeps it a week: lda.gov allows only
// 15 anonymous requests a minute.
async function officialFiling(env, id) {
  const key = 'lobby:filing:v1:' + id;
  const cached = await env.API_CACHE?.get(key, 'json').catch(() => null);
  if (cached) return json(cached);
  const headers = {Accept: 'application/json'};
  if (env.LDA_API_KEY) headers.Authorization = 'Token ' + env.LDA_API_KEY;
  let res;
  try {
    res = await fetch(`https://lda.gov/api/v1/filings/${id}/`, {headers, signal: AbortSignal.timeout(10000)});
  } catch {
    return json({error: '공식 사이트가 응답하지 않습니다.'}, 502);
  }
  if (res.status === 404) return json({error: '공식 사이트에서 이 신고서를 찾지 못했습니다.'}, 404);
  if (res.status === 429) return json({error: '공식 사이트 요청 한도에 걸렸습니다. 1분쯤 뒤 다시 시도해 주세요.'}, 503);
  if (!res.ok) return json({error: '공식 사이트가 응답하지 않습니다.'}, 502);
  const row = await res.json().catch(() => null);
  if (String(row?.filing_uuid).toLowerCase() !== id) return json({error: '공식 사이트의 응답을 읽지 못했습니다.'}, 502);
  const filing = slimFiling(row);
  await env.API_CACHE?.put(key, JSON.stringify(filing), {expirationTtl: 604800}).catch(() => {});
  return json(filing);
}

// Bills named in a filing whose title was confirmed (lobby_bill_filings).
async function filingBills(env, read, id) {
  const links = await read(env, 'lobby_bill_filings', new URLSearchParams({record_id: `eq.${id}`, match: 'eq.verified', select: 'bill_id', limit: '100'}).toString());
  const ids = links.map(l => l.bill_id).filter(identity);
  return ids.length ? read(env, 'bills', new URLSearchParams({bill_id: `in.(${ids.join(',')})`, select: 'bill_id,title', order: 'bill_id', limit: '100'}).toString()) : [];
}

export async function handleLobbying(request, env, read, rpc, embedQuery) {
  if (request.method !== 'GET') return json({error:'Method not allowed'},405);
  const url = new URL(request.url), q = url.searchParams;
  const path = url.pathname.replace(/^\/api\/us\/lobbying\/?/, '').replace(/\/$/,'');
  try {
    if (path === 'fara/principals') {
      const country = (q.get('country') || '').trim();
      const principalType = (q.get('principal_type') || '').trim();
      const term = (q.get('q') || '').trim();
      if (country.length > 120 || term.length > 120) return json({error:'검색 조건은 120자 이내로 입력해 주세요.'},400);
      if (principalType && !['diplomatic','government','civil_society','business','unknown'].includes(principalType)) {
        return json({error:'Invalid principal type'},400);
      }
      const filters = { country, principal_type:principalType, q:term,
        limit:Math.max(1,bounded(q.get('limit'),25,50)), offset:bounded(q.get('offset'),0,100000) };
      return json(await rpc(env,'lobby_fara_principal_directory',{p_filters:filters}));
    }
    if (path === 'positions') {
      const type = q.get('policy_type');
      const id = q.get('policy_id');
      const source = q.get('source') || '';
      if (!TYPES.has(type) || !identity(id)) return json({error:'Invalid policy identity'},400);
      if (source && !['lda','fara'].includes(source)) return json({error:'Invalid source'},400);
      const limit = Math.max(1,bounded(q.get('limit'),25,50));
      const offset = bounded(q.get('offset'),0,100000);
      const result = await rpc(env,'lobby_policy_position_evidence',{
        p_type:type, p_id:id, p_source:source, p_offset:offset, p_limit:limit,
      });
      return json({policy_type:type,policy_id:id,
        items:result.evidence.slice(0,limit).map(positionFromEvidence),
        offset,has_more:result.evidence.length>limit});
    }
    if (path === 'explore') {
      const filters = {};
      const choices = {
        source: ['fara', 'lda'],
        principal_kind: ['government', 'political_party', 'public_body', 'state_owned_company', 'private_company', 'nonprofit', 'individual', 'unknown'],
        branch: ['legislative', 'executive', 'judicial', 'state_local', 'media', 'other', 'unknown'],
      };
      for (const [name, values] of Object.entries(choices)) {
        if (!q.has(name)) continue;
        if (!values.includes(q.get(name))) return json({error: 'Invalid ' + name}, 400);
        filters[name] = q.get(name);
      }
      if (q.has('country')) {
        if (!/^[A-Z]{2}$/.test(q.get('country'))) return json({error: 'Invalid country'}, 400);
        filters.country = q.get('country');
      }
      if (q.has('record_id')) {
        if (!identity(q.get('record_id'))) return json({error: 'Invalid record'}, 400);
        filters.record_id = q.get('record_id');
      }
      filters.q = (q.get('q') || '').trim();
      if (filters.q.length > 300) return json({error: '검색어는 300자 이내로 입력해 주세요.'}, 400);
      filters.limit = Math.max(1, bounded(q.get('limit'), 25, 50));
      filters.offset = bounded(q.get('offset'), 0, 1000000);
      if (q.has('recipient')) {
        if (!q.get('recipient').trim() || q.get('recipient').length > 300) return json({error: 'Invalid recipient'}, 400);
        filters.recipient = q.get('recipient');
      }
      const semantic = q.get('mode') === 'semantic' && Boolean(filters.q);
      if (semantic && !embedQuery) return json({error: '의미 검색 연결을 확인해 주세요.'}, 503);
      const embedding = semantic ? await embedQuery(env, filters.q) : null;
      return json(await rpc(env, 'lobby_explore', {p_filters: filters, p_embedding: embedding}));
    }
    if (path === 'cards') {
      // LDA+FARA activity cards (lobby_card_search). Separate from US policy and
      // Indonesia search; bills connect only through confirmed explicit links.
      const filters = {};
      if (q.has('source')) {
        if (!['fara', 'lda'].includes(q.get('source'))) return json({error: 'Invalid source'}, 400);
        filters.source = q.get('source');
      }
      if (q.has('theme')) {
        if (!Object.hasOwn(THEMES, q.get('theme'))) return json({error: 'Invalid theme'}, 400);
        filters.theme = q.get('theme');
      }
      if (q.has('country')) {
        if (!/^[A-Z]{2}$/.test(q.get('country'))) return json({error: 'Invalid country'}, 400);
        filters.country = q.get('country');
      }
      if (q.has('target')) {
        const target = q.get('target').trim();
        if (!target || target.length > 200) return json({error: 'Invalid target'}, 400);
        filters.target = target;
      }
      for (const name of ['year_from', 'year_to']) {
        if (!q.has(name)) continue;
        const year = Number(q.get(name));
        if (!Number.isInteger(year) || year < 2000 || year > 2100) return json({error: 'Invalid ' + name}, 400);
        filters[name] = year;
      }
      if (q.has('policy_id') || q.has('policy_type')) {
        if (!TYPES.has(q.get('policy_type')) || !identity(q.get('policy_id'))) return json({error: 'Invalid policy identity'}, 400);
        filters.policy_type = q.get('policy_type');
        filters.policy_id = q.get('policy_id');
      }
      const text = (q.get('q') || '').trim();
      if (text.length > 300) return json({error: '검색어는 300자 이내로 입력해 주세요.'}, 400);
      const semantic = q.get('mode') === 'semantic' && Boolean(text);
      if (text && !semantic) filters.q = text;
      filters.limit = Math.max(1, bounded(q.get('limit'), 25, 50));
      filters.offset = bounded(q.get('offset'), 0, 100000);
      if (semantic && !embedQuery) return json({error: '의미 검색 연결을 확인해 주세요.'}, 503);
      // The query vector is 1536-dim; its MRL prefix matches the stored 768-dim card vectors.
      const embedding = semantic ? JSON.stringify(truncate(await embedQuery(env, text), DIMENSIONS)) : null;
      return json(await rpc(env, 'lobby_card_search', {p_filters: filters, p_embedding: embedding}));
    }
    if (path === 'bills') {
      // Bills ranked by number of lobbying clients, or the bills one client named.
      const client = (q.get('client') || '').trim();
      if (client.length > 120) return json({error:'기업명은 120자 이내로 입력해 주세요.'},400);
      return json(await rpc(env,'lobby_top_bills',{p_client:client,
        p_offset:bounded(q.get('offset'),0,100000), p_limit:Math.max(1,bounded(q.get('limit'),25,50))}));
    }
    if (path.startsWith('bills/')) {
      const id = path.slice(6);
      if (!/^\d{3}-[a-z]{1,7}-\d{1,5}$/.test(id)) return json({error:'Invalid bill'},400);
      return json(await rpc(env,'lobby_bill_money',{p_bill_id:id,
        p_offset:bounded(q.get('offset'),0,100000), p_limit:Math.max(1,bounded(q.get('limit'),25,100))}));
    }
    if (path === 'cases') return json({items:cases});
    if (path.startsWith('cases/')) {
      const item = cases.find(c=>c.case_id===path.slice(6));
      return item ? json(item) : json({error:'사안을 찾을 수 없습니다.'},404);
    }
    if (path === 'coverage') return json(await rpc(env,'lobby_coverage',{}));
    if (path.startsWith('filings/')) {
      const id = path.slice(8).toLowerCase();
      return FILING_ID.test(id) ? await officialFiling(env, id) : json({error:'Invalid filing ID'},400);
    }
    if (path.startsWith('records/')) {
      const id=decodeURIComponent(path.slice(8));
      if (!identity(id)) return json({error:'Invalid record ID'},400);
      const filter=new URLSearchParams({record_id:`eq.${id}`,limit:'1'});
      const [rows,activities,links,bills]=await Promise.all([
        read(env,'lobby_records',new URLSearchParams({...Object.fromEntries(filter),select:`${SELECT},pages,body_sha256,text_error,filing_year:raw_payload->>filing_year,filing_period:raw_payload->>filing_period,income:raw_payload->>income,expenses:raw_payload->>expenses`}).toString()),
        read(env,'lobby_activities',new URLSearchParams({record_id:`eq.${id}`,select:'activity_id,grain,description,issue_code,government_entities,topics,evidence',limit:'200'}).toString()),
        read(env,'lobby_policy_links',new URLSearchParams({record_id:`eq.${id}`,select:'target_type,target_id,raw_reference,resolution_status,evidence',limit:'200'}).toString()),
        // Extra: the page still opens without it.
        id.startsWith('lda:') ? filingBills(env,read,id).catch(() => []) : []
      ]);
      return rows[0] ? json({record:rows[0],activities,links,bills}) : json({error:'아직 수집하지 않은 문서입니다.'},404);
    }
    if (path !== '' && path !== 'records') return json({error:'Unknown endpoint'},404);
    const filter=new URLSearchParams({select:SELECT,kind:'eq.document',order:'source_date.desc.nullslast,record_id.asc'});
    const limit=Math.max(1,bounded(q.get('limit'),25,50)), offset=bounded(q.get('offset'),0,1000000);
    filter.set('limit',String(limit+1)); filter.set('offset',String(offset));
    if (q.has('source')) {
      if (!['fara','lda'].includes(q.get('source'))) return json({error:'Invalid source'},400);
      filter.set('source',`eq.${q.get('source')}`);
    }
    if (q.has('country')) {
      const country=q.get('country');
      if (!/^[A-Z]{2}$/.test(country)) return json({error:'Invalid country'},400);
      filter.set('or',`(country_codes.cs.{${country}},related_countries.cs.{${country}})`);
    }
    if (q.has('topic')) {
      if (!TOPICS.has(q.get('topic'))) return json({error:'Invalid topic'},400);
      filter.set('topics',`cs.{${q.get('topic')}}`);
    }
    if (q.has('q')) {
      const term=q.get('q').trim();
      if (term.length>120 || !/^[\p{L}\p{N}\s._-]+$/u.test(term)) return json({error:'검색어는 문자·숫자로 입력해 주세요.'},400);
      filter.set('search_vector',`plfts(simple).${term}`);
    }
    if (q.has('policy_id') || q.has('policy_type')) {
      if (!TYPES.has(q.get('policy_type')) || !identity(q.get('policy_id'))) return json({error:'Invalid policy identity'},400);
      const links=await read(env,'lobby_policy_links',new URLSearchParams({select:'record_id',
        target_type:`eq.${q.get('policy_type')}`,target_id:`eq.${q.get('policy_id')}`,resolution_status:'eq.confirmed',limit:'1000'}).toString());
      const ids=[...new Set(links.map(l=>l.record_id).filter(identity))];
      if (!ids.length) return json({items:[],has_more:false,offset,link_status:'confirmed_only'});
      filter.set('record_id',`in.(${ids.join(',')})`);
    }
    const rows=await read(env,'lobby_records',filter.toString());
    return json({items:rows.slice(0,limit),has_more:rows.length>limit,offset,
      note:'원문 목록과 본문 확보 상태가 다릅니다. 검색 결과 없음은 로비가 없다는 뜻이 아닙니다.'});
  } catch (error) {
    // Do not expose DB diagnostics/keys to public clients.
    console.error('Lobbying read failed', {name:error.name});
    return json({error:'로비 데이터를 불러오지 못했습니다. 수집·DB 연결 상태를 확인해 주세요.'},503);
  }
}
