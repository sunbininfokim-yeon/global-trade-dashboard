import test from 'node:test';
import assert from 'node:assert/strict';
import { buildQuery, celexIds, parse, search, terms } from './search.mjs';
import { cacheKey } from './route.mjs';

const bindings = rows => async () => Response.json({ results: { bindings: rows.map(([celex, date, title, force]) => ({
  celex: { value: celex }, date: { value: date }, title: { value: title }, ...(force === undefined ? {} : { force: { value: force } }) })) } });

test('Korean trade terms become English groups; unknown words are reported, not dropped', () => {
  assert.deepEqual(parse('한국산 철강 반덤핑'), { groups: [['anti-dumping'], ['Korea'], ['steel']], unknown: [] });
  assert.deepEqual(parse('석탄 관련 법안').groups, [['coal']]);
  assert.deepEqual(parse('인도네시아 니켈').groups, [['Indonesia'], ['nickel']]);
  assert.deepEqual(parse('철강 우주선').unknown, ['우주선']);
  assert.deepEqual(parse('CBAM steel').groups, [['carbon border', '2023/956'], ['steel*']]);
});

test('act numbers work in old and new order', () => {
  assert.ok(celexIds('2023/956').includes('32023R0956'));
  assert.ok(celexIds('Regulation (EU) No 833/2014').includes('32014R0833'));
  assert.ok(celexIds('2003/87/EC').includes('32003L0087'));
  assert.deepEqual(celexIds('52021PC0805'), ['52021PC0805']);
  assert.equal(celexIds('steel'), null);
});

test('user text cannot leave the quoted search terms', () => {
  const query = buildQuery(parse(`steel' ) } DROP" \\ ?x <http://e.org> 석탄`));
  const inside = query.match(/bif:contains "([^"]*)" \./)[1];
  assert.match(inside, /^\((?:'[A-Za-z0-9*ü/ -]+'(?: OR )?)+\)(?: AND \((?:'[A-Za-z0-9*ü/ -]+'(?: OR )?)+\))*$/);
  assert.ok(!query.includes('e.org>'));
  for (const list of Object.values(terms)) for (const word of list) assert.match(word, /^[A-Za-z0-9ü/ -]+$/);
});

test('results keep force status, drop malformed rows and report further pages', async () => {
  const rows = [['32026R0001', '2026-01-02', 'Steel\u00a0act', '1'], ['32026R0002', '2026-01-01', 'Old', '0'],
    ['52026PC0003', '2026-01-01', 'Draft'], ['12026X1', '2026-01-01', 'Bad']];
  const data = await search(new URLSearchParams({ q: 'steel' }), bindings(rows));
  assert.deepEqual(data.entries.map(row => [row.id, row.force]), [['32026R0001', true], ['32026R0002', false], ['52026PC0003', null]]);
  assert.equal(data.entries[0].title, 'Steel act');
  assert.equal(data.more, false);
  const many = Array.from({ length: 31 }, (_, i) => ['32026R' + String(i + 1).padStart(4, '0'), '2026-01-01', 'x']);
  const paged = await search(new URLSearchParams({ q: 'steel' }), bindings(many));
  assert.equal(paged.entries.length, 30);
  assert.equal(paged.more, true);
});

test('unclear queries never reach the EU server, bad options are rejected', async () => {
  const fail = async () => { throw Error('must not fetch'); };
  assert.deepEqual((await search(new URLSearchParams({ q: '철강 우주선' }), fail)).unknown, ['우주선']);
  assert.deepEqual((await search(new URLSearchParams({ q: '' }), fail)).entries, []);
  assert.equal(await search(new URLSearchParams({ q: 'steel', kind: '__proto__' }), fail), null);
  assert.equal(await search(new URLSearchParams({ q: 'steel', page: '999' }), fail), null);
  // Free text would create unbounded KV entries, so searches rely on the edge fetch cache only.
  assert.equal(cacheKey(new URLSearchParams({ feed: 'search', q: 'steel' })), null);
});
