import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import { route } from '../../New for anti/eu-policy/directory.mjs';
import { laws, regions, sectors } from '../../New for anti/eu-policy/laws.mjs';
import { europeanVersions } from './versions.mjs';

const source = name => readFileSync(new URL('../../New for anti/eu-policy/' + name, import.meta.url), 'utf8');
const { euProducts, productRegulations } = vm.runInNewContext(
  source('products.js') + '\n' + source('regulations.js') + '\n({ euProducts, productRegulations })',
);

test('every country and sector has an official source and only EU routes show EU tools', () => {
  const host = { eu: 'eur-lex.europa.eu', de: 'www.gesetze-im-internet.de', fr: 'www.legifrance.gouv.fr', pl: 'eli.gov.pl', uk: 'www.legislation.gov.uk' };
  for (const region of Object.keys(regions)) {
    for (const sector of Object.keys(sectors)) {
      const view = route(region + '/' + sector);
      assert.equal(view.region, region);
      assert.equal(view.sector, sector);
      if (region !== 'eu' || sector === 'renewables') assert.equal(view.group, undefined);
      else assert.ok(euProducts[view.group]);
      const rows = laws[region].filter(row => row.sectors.includes(sector));
      assert.ok(rows.length);
      for (const row of rows) {
        assert.ok(typeof row.note === 'string' ? row.note : row.note[sector]);
        assert.equal(new URL(row.url).origin, 'https://' + host[region]);
      }
    }
  }
  for (const group of Object.keys(euProducts)) assert.equal(route(group).group, group);
  assert.equal(route('__proto__/constructor').group, 'fuel');
});

const request = new Request('https://example.org/api/europe/law-versions?query=ignore-me');
const binding = (base, latest) => ({ base: { value: base }, latest: { value: latest } });
test('query is fixed and the response is restricted to matching, valid past dates', async () => {
  const response = await europeanVersions(request, async url => {
    assert.equal(url.origin, 'https://publications.europa.eu');
    const query = url.searchParams.get('query');
    assert.ok(!query.includes('ignore-me'));
    for (const entry of laws.eu) assert.ok(query.includes(entry.celex));
    return Response.json({ results: { bindings: [
      binding('32023R0956', '02023R0956-20251020'),
      binding('32024R1787', '02023R0956-20251020'),
      binding('32014R0833', '02014R0833-20991231'),
      binding('32014R0833', '02014R0833-20250231'),
      binding('32014R0833', 'https://example.org/'),
      binding('32000R9999', '02000R9999-20250101'),
    ] } });
  });
  assert.deepEqual(await response.json(), { versions: { '32023R0956': '2025-10-20' } });
});

test('source failure or unavailable data never yields a false version or success', async () => {
  for (const get of [() => new Response('', { status: 429 }), () => Response.json({results: {bindings: []}}),
    () => new Response('html'), () => { throw new Error('timeout'); }]) {
    const response = await europeanVersions(request, get);
    assert.equal(response.status, 503);
    assert.equal(response.headers.get('Cache-Control'), 'no-store');
  }
  assert.equal((await europeanVersions(new Request(request, { method: 'POST' }), assert.fail)).status, 405);
});

function rule(group, code, key, params = {}) {
  const product = euProducts[group].items.find(item => item.code === code);
  return productRegulations(product, product, { annualMass: null, ...params }).find(row => row.key === key);
}

test('coal trade is separate from fuel burned to produce cement', () => {
  for (const code of ['2701 11', '2701 12']) {
    assert.equal(rule('fuel', code, 'cbam').status, 'none');
    assert.equal(rule('fuel', code, 'methane').status, 'check');
    assert.equal(rule('fuel', code, 'methane', { kiln: true }).status, 'none');
    for (const [origin, status] of [['russia','applies'], ['transit','check'], ['other','none'], ['','check']]) {
      const result = rule('fuel', code, 'sanctions', { origin });
      assert.equal(result.status, status);
      assert.match(result.title, /제3i조/);
    }
  }
});

test('unwrought aluminium exception does not spill into profiles or the CBAM exemption', () => {
  const ingot = rule('metals', '7601', 'sanctions', { origin: 'russia' });
  assert.equal(ingot.status, 'check');
  assert.match(ingot.text, /EU 전체 수입 한도 5만 t/);
  assert.doesNotMatch(rule('metals', '7604', 'sanctions', { origin: 'russia' }).text, /5만/);
  for (const [group, code] of [['metals','7601'], ['steel','7208'], ['cement','2523 29 00']]) {
    assert.equal(rule(group, code, 'cbam', { annualMass: 50 }).status, 'none');
    assert.equal(rule(group, code, 'cbam', { annualMass: 50.01 }).status, 'applies');
  }
  assert.equal(rule('steel','7204','cbam', { annualMass: 51 }).status, 'none');
});
