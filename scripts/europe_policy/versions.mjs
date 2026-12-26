import { updates } from "./updates.mjs";
import { laws } from '../../New for anti/eu-policy/laws.mjs';

const ids = new Set(laws.eu.map(law => law.celex));
const queryFor = today => `PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
SELECT ?base (MAX(STR(?c)) AS ?latest) WHERE {
 VALUES ?id { ${[...ids].map(id => '<http://publications.europa.eu/resource/celex/' + id + '>').join(' ')} }
 ?work owl:sameAs ?id ; cdm:resource_legal_id_celex ?base .
 ?doc cdm:act_consolidated_based_on_resource_legal ?work ; cdm:resource_legal_id_celex ?c .
 FILTER(STRSTARTS(STR(?c),CONCAT("0",SUBSTR(STR(?base),2),"-")))
 FILTER(SUBSTR(STR(?c),12,8) <= "${today}")
} GROUP BY ?base`;

// Only fixed CELEX identifiers go upstream. Never proxy user-supplied URLs or queries.
export async function europeanVersions(request, get = fetch) {
  if (request.method !== 'GET') return new Response(null, { status: 405, headers: { Allow: 'GET' } });
  const params = new URL(request.url).searchParams;
  if (params.has('feed')) return updates(params, get);
  const url = new URL('https://publications.europa.eu/webapi/rdf/sparql');
  const query = queryFor(new Date().toISOString().slice(0, 10).replaceAll('-', ''));
  url.search = new URLSearchParams({ query, format: 'application/sparql-results+json' });
  try {
    const response = await get(url, {
      signal: AbortSignal.timeout(12000),
      cf: { cacheEverything: true, cacheTtlByStatus: { '200': 21600, '400-599': 0 } },
    });
    if (!response.ok) throw new Error('Publications Office unavailable');
    const versions = {};
    for (const row of (await response.json()).results.bindings) {
      const id = row.base?.value;
      const value = row.latest?.value;
      if (!ids.has(id) || !/^0\d{4}[LR]\d{4}-\d{8}$/.test(value)
          || value.slice(1, 10) !== id.slice(1)) continue;
      const date = value.slice(11, 15) + '-' + value.slice(15, 17) + '-' + value.slice(17);
      if (!Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0, 10) !== date
          || Date.parse(date) > Date.now()) continue;
      versions[id] = date;
    }
    if (!Object.keys(versions).length) throw new Error('Missing consolidation metadata');
    return Response.json({ versions }, { headers: { 'Cache-Control': 'public, max-age=300' } });
  } catch {
    return Response.json({ versions: {} }, { status: 503, headers: { 'Cache-Control': 'no-store' } });
  }
}
