// 해운 › 그림자 선대: CREA 상세가 원자료와 맞는지, 나라별 화면이 없는 수치를 만들지 않는지.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../../..');
const json = name => JSON.parse(fs.readFileSync(path.join(root, 'public/data', name), 'utf8'));
const source = fs.readFileSync(path.join(root, 'shipping.js'), 'utf8');
const marker = 'window.ShippingDashboard = { render, unmount, loadData: loadShippingData };';
assert.ok(source.includes(marker));
const context = vm.createContext({
  window: { location: { pathname: '/', search: '', hash: '' }, history: { replaceState() {}, pushState() {} } },
  document: { querySelector: () => null, addEventListener() {} }, console, Intl,
  fetch() { throw new Error('no fetch in unit tests'); }
});
vm.runInContext(source.replace(marker, `${marker}\nwindow.__sf = { sfCreaDetail, sfCreaDetailHtml, sfCreaCats, sfCreaPanel, sfCountryView };`), context);
const api = context.window.__sf;
const sf = json('shadow_fleet_v1.json');
const data = { sf, hot: json('shadow_hotspots_v1.json'), hotAuto: json('shadow_hotspots_auto_v1.json'), flows: json('shadow_origin_flows_v1.json'), reports: json('shadow_origin_reports_v1.json') };
const sum = o => Object.values(o).reduce((a, b) => a + b, 0);

test('every month and cargo: groups add up to the source total', () => {
  for (const m of sf.crea.months) for (const [cargo, tonnes] of Object.entries(m.tonnes)) {
    const all = api.sfCreaDetail(sf.crea.months, cargo, m.month);
    assert.equal(all.rows.length, Object.keys(tonnes).length);
    assert.ok(Math.abs(all.total - sum(tonnes)) < 1e-3);
    const groups = api.sfCreaCats(sf.crea.months, cargo).reduce((a, [k]) => a + api.sfCreaDetail(sf.crea.months, cargo, m.month, k).picked.t, 0);
    assert.ok(Math.abs(groups - sum(tonnes)) < 1e-3, `${m.month} ${cargo}`);
  }
});

test('other lists its countries; month-on-month needs the month before', () => {
  const months = [{ month: '2026-01', tonnes: { crude_oil: { IN: 100, EG: 10, SY: 5 } } }, { month: '2026-02', tonnes: { crude_oil: { IN: 50, EG: 20, '?': 3 } } }, { month: '2026-04', tonnes: { crude_oil: { IN: 1 } } }];
  const d = api.sfCreaDetail(months, 'crude_oil', '2026-02', 'other');
  assert.deepEqual([...d.rows.filter(r => r.picked).map(r => r.iso)], ['EG', '?']);
  assert.equal(d.picked.t, 23); assert.equal(d.picked.prev, 15);
  assert.equal(d.gone[0][0], 'SY');
  const html = api.sfCreaDetailHtml(months, 'crude_oil', '2026-02', 'other');
  assert.match(html, /이집트/); assert.match(html, /도착지 미상/); assert.match(html, /\+100%/);
  assert.equal(api.sfCreaDetail(months, 'crude_oil', '2026-04').prevTotal, null);   // March is missing, not zero
  assert.match(api.sfCreaDetailHtml(months, 'crude_oil', '2026-04', 'all'), /전월 자료 없음/);
});

test('bars are operable by keyboard and touch', () => {
  const html = api.sfCreaPanel(sf, 'crude_oil');
  assert.match(html, /class="sf-stack-seg"[^>]*role="button"[^>]*aria-label="/);
  assert.match(html, /class="sf-stack-month"/);
});

test('Iran, Venezuela and North Korea: own figures, sources, no shadow share', () => {
  for (const [key, label, count] of [['iran', '이란', sf.sanctions.by_program.iran], ['venezuela', '베네수엘라', sf.sanctions.by_program.venezuela], ['north_korea', '북한', sf.sanctions.by_program.north_korea]]) {
    const html = api.sfCountryView(key, data);
    assert.ok(html.includes(`${count.toLocaleString('ko-KR')}척`));
    assert.match(html, /통계가 아[니닙]/);
    assert.match(html, new RegExp(`${label} 관련 해역`));
    assert.match(html, /추정하지 않았고/);
    assert.doesNotMatch(html, /KSE INSTITUTE|data-sf-crea|undefined|NaN/);
  }
});

test('EIA months replace the hand-copied EIA rows; missing files do not break the page', () => {
  const flows = { ...data.flows, eia: { ...data.flows.eia, months: [{ month: '2026-07', kbd: 701 }, { month: '2026-08', kbd: 655 }], status: 'ok' } };
  const html = api.sfCountryView('venezuela', { ...data, flows });
  assert.match(html, /공식 월별 통계\)/); assert.match(html, /하루 65\.5만 배럴/);
  assert.doesNotMatch(html, /월별 통계 수집 전/);
  for (const key of ['russia', 'iran', 'venezuela', 'north_korea']) assert.doesNotMatch(api.sfCountryView(key, { sf, hot: null, hotAuto: null, flows: null, reports: null }), /undefined|NaN/);
});
