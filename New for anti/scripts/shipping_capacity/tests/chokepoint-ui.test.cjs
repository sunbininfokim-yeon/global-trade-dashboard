// Presentation regression tests. Public JSON is the source of every displayed
// production value; synthetic cases below only exercise missing-data handling.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const assetRoot = path.resolve(__dirname, '../../..');
const source = fs.readFileSync(path.join(assetRoot, 'shipping.js'), 'utf8');
const snapshot = JSON.parse(fs.readFileSync(path.join(assetRoot, 'public/data/shipping_capacity_v1.json'), 'utf8'));
let fetches = 0;
const context = vm.createContext({
  // Views read the path segment for deep links (shipSyncUrl); a bare list URL.
  window: { location: { pathname: '/shipping_chokepoints', search: '', hash: '' }, history: { replaceState() {}, pushState() {} } },
  document: { querySelector: () => null, addEventListener() {} },
  console,
  fetch() { fetches++; throw new Error('Unit render must not fetch a scenario grid or external data'); }
});
const marker = 'window.ShippingDashboard = { render, unmount, loadData: loadShippingData };';
assert.ok(source.includes(marker));
vm.runInContext(source.replace(marker, `${marker}
  window.__chokeTest = {normalizeSnapshot, latestOfficialCargo, officialVolumeChartData, publishedOfficialRows, publicationPeriod, renderChokepoints, renderObservedTypeComparison, typeSeries, typeChartOptions, scenarioPresetControls, trafficSummaryOf, renderTrafficComparisons, renderTrafficComposition, commodityOverviewTiles, renderCommodityOverview, chokepointCover, coverBadge, coverDetail};`), context);
const api = context.window.__chokeTest;
const normalized = api.normalizeSnapshot(snapshot);
const point = id => normalized.ui.chokepoints.find(row => row.id === id);
const rows = id => api.publishedOfficialRows(point(id).officialCargo);
const published = (id, category) => snapshot.official_cargo_monitor.chokepoints[id].reported_series
  .filter(row => row.cargo_category === category);
const latestPublished = (id, category) => published(id, category)
  .filter(row => Number.isFinite(row.value) && row.status !== 'not_reported')
  .sort((a, b) => b.period_end.localeCompare(a.period_end))[0];
const oilText = row => `${(row.value / 1e4).toLocaleString('ko-KR', {maximumFractionDigits: 0})}만 배럴/일`;
const plain = value => JSON.parse(JSON.stringify(value));
const renderList = () => {
  const root = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [] };
  api.renderChokepoints(normalized, root);
  return root.innerHTML;
};
const card = (html, id) => html.match(new RegExp(`<article[^>]*data-chokepoint="${id}"[\\s\\S]*?<\\/article>`))[0];

test('ship-type chart supports 3/6 months and 1/2 years from real published history', () => {
  const p = point('suez');
  const html = api.renderObservedTypeComparison(p);
  for (const [days, label] of [[90, '3개월'], [180, '6개월'], [365, '1년'], [730, '2년']]) {
    assert.match(html, new RegExp(`data-chokepoint-range="${days}"[^>]*>${label}`));
    const series = api.typeSeries(p, 'container', days);
    assert.equal(series.rows.length, days);
    assert.equal(series.rows.at(-1).date, p.live.metric_histories.container.history.at(-1).date);
    assert.equal(series.rows[0].date, p.live.metric_histories.container.history.at(-days).date);
  }
  const twoYears = api.typeSeries(p, 'container', 730);
  assert.equal(twoYears.rows[0].prior, null); // No invented third year.
  assert.ok(twoYears.hasPrior);
  assert.match(html, /실선 선택 기간/);
});

test('long ship-type range never pads missing history or fills unavailable prior-year values', () => {
  const p = {live:{metric_histories:{container:{history:[{date:'2026-10-01',value:5},{date:'2026-10-02',value:null}],year_ago:{values:[null,3]}}}}};
  const series = plain(api.typeSeries(p, 'container', 730));
  assert.equal(series.rows.length, 2);
  assert.equal(series.rows[0].prior, null);
  assert.equal(series.rows[1].value, null);
});

test('long-range axis uses unambiguous year-month ticks with mobile-safe density', () => {
  const options = api.typeChartOptions(['2024-10-05', '2025-10-05'], 730);
  assert.equal(options.scales.x.ticks.maxTicksLimit, 4);
  assert.equal(options.scales.x.ticks.callback(0), '2024-10');
  assert.equal(options.scales.x.ticks.callback(1), '2025-10');
  assert.equal(api.typeChartOptions([], 90).scales.x.ticks.maxTicksLimit, 8);
});

test('Hormuz main value is the latest official oil average, not a big -99% headline', () => {
  const html = card(renderList(), 'hormuz');
  const latest = api.latestOfficialCargo(point('hormuz'));
  const expected = latestPublished('hormuz', 'total_oil');
  assert.equal(latest.id, expected.id);
  assert.equal(latest.value, expected.value);
  assert.ok(html.includes(oilText(expected)));
  assert.ok(html.includes(api.publicationPeriod(expected)));
  assert.match(html, /전체 AIS 포착량 변화/);
  assert.match(html, /전년 같은 요일 7일/);
  assert.doesNotMatch(html, /<strong class="shipping-change[^>]*>-99%/);
});

test('Suez headline is all-ship AIS tonnes; SUMED oil is only a separate reference', () => {
  const html = card(renderList(), 'suez');
  const summary = api.trafficSummaryOf(point('suez'));
  const millions = (summary.current.value / 1e6).toFixed(2).replace('.', '\\.');
  assert.match(html, new RegExp(`<strong class="shipping-change[^>]*>${millions}M t/일`));
  assert.doesNotMatch(html, /<strong class="shipping-change[^>]*>[^<]*배럴\/일/);
  assert.ok(html.includes(`석유 참고 ${oilText(latestPublished('suez', 'total_oil'))}`));
  assert.match(html, /SUMED 포함/);
  // The top three ship types render in the engine's ranked order with its shares.
  const types = summary.ship_types.filter(row => Number.isFinite(row.current?.value)).slice(0, 3);
  for (let i = 1; i < types.length; i++) {
    assert.ok(html.indexOf(types[i - 1].label_ko) < html.indexOf(types[i].label_ko));
  }
  for (const row of types) assert.ok(html.includes(`${row.share_pct.toFixed(1)}%`));
  assert.doesNotMatch(html, /TEU/);
});

test('small comparisons render engine values without treating prior 28 days as a month', () => {
  const summary = api.trafficSummaryOf(point('suez'));
  const html = api.renderTrafficComparisons(summary);
  const pct = v => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`;
  const { week, month, year } = summary.comparisons;
  assert.ok(html.includes(`전주 <b>${pct(week.change_pct)}`));
  assert.ok(html.includes(`전월 <b>${pct(month.change_pct)}`));
  assert.ok(html.includes(`전년 <b>${pct(year.change_pct)}`));
  assert.ok(html.includes(`${week.baseline.start_date}~${week.baseline.end_date}`));
  const mutated = plain(summary);
  mutated.comparisons.week.change_pct = 123.4;
  assert.match(api.renderTrafficComparisons(mutated), /전주 <b>\+123\.4%/);
  assert.match(renderList(), /전월은 달 전체 평균이 아닙니다/);
});

test('unavailable comparisons and weights do not become synthetic zero percentages', () => {
  const summary = plain(api.trafficSummaryOf(point('suez')));
  summary.comparisons.week.status = 'zero_baseline';
  summary.comparisons.week.change_pct = null;
  assert.match(api.renderTrafficComparisons(summary), /전주 <b>—/);
  summary.ship_types.forEach(row => { row.share_pct = null; });
  summary.remaining_types_share_pct = null;
  assert.match(api.renderTrafficComposition(summary), /선종 비중 미산출/);
  assert.doesNotMatch(api.renderTrafficComposition(summary), /width:|0\.0%/);
  assert.equal(api.trafficSummaryOf({live: {}}), null);
});

test('list is compact and the AIS overview is initially closed', () => {
  const html = renderList();
  assert.match(html, /<details id="shipping-ais-overview"/);
  assert.doesNotMatch(html, /<details id="shipping-ais-overview"[^>]*\bopen\b/);
  assert.doesNotMatch(html, /최대 위축 통로|위험 · 전년 대비|정상 범위/);
  assert.match(html, /실제 석유 감소율·봉쇄율이 아닙니다/);
  assert.equal(fetches, 0);
});

test('official chart uses published period values and separates EIA from IEA', () => {
  const entries = published('hormuz', 'total_oil');
  const config = api.officialVolumeChartData(entries, 'total_oil');
  const dates = [...new Set(entries.map(row => row.period_start))].sort();
  assert.equal(config.unit, 'barrels_per_day');
  const publishers = [...new Set(entries.map(row => row.publisher))];
  assert.equal(config.datasets.length, publishers.length);
  for (const publisher of publishers) {
    const dataset = config.datasets.find(row => row.label.startsWith(publisher));
    const byDate = new Map(entries.filter(row => row.publisher === publisher).map(row => [row.period_start, row.value]));
    assert.deepEqual(plain(dataset.data), dates.map(date => Number.isFinite(byDate.get(date)) ? byDate.get(date) / 1e4 : null));
    assert.equal(dataset.showLine, [...byDate.values()].filter(Number.isFinite).length > 1);
    assert.equal(dataset.tension, 0);
    assert.equal(dataset.spanGaps, false);
  }
  assert.equal(config.labels.length, dates.length); // No daily disaggregation.
});

test('crude selection cannot reuse the IEA total-oil reference', () => {
  const latest = api.latestOfficialCargo(point('hormuz'), 'crude_condensate');
  assert.equal(latest.publisher, 'EIA');
  assert.equal(latest.value, latestPublished('hormuz', 'crude_condensate').value);
  const config = api.officialVolumeChartData(rows('hormuz'), 'crude_condensate');
  assert.equal(config.datasets.length, 1);
  assert.deepEqual(plain(config.datasets[0].data), published('hormuz', 'crude_condensate')
    .sort((a, b) => a.period_start.localeCompare(b.period_start)).map(row => row.value === null ? null : row.value / 1e4));
});

test('LNG retains its native unit and is never put on the oil axis', () => {
  const config = api.officialVolumeChartData(rows('hormuz'), 'lng');
  assert.equal(config.unit, 'billion_cubic_feet_per_day');
  assert.deepEqual(plain(config.datasets[0].data), published('hormuz', 'lng')
    .sort((a, b) => a.period_start.localeCompare(b.period_start)).map(row => row.value));
});

test('missing publication is a gap, not zero or an interpolated daily value', () => {
  const input = [{publisher: 'EIA', frequency: 'quarterly', geography_scope: 'strait_of_hormuz', cargo_category: 'total_oil', unit: 'barrels_per_day', period: '1Q26', period_start: '2026-01-01', value: null}];
  const config = api.officialVolumeChartData(input, 'total_oil');
  assert.deepEqual(plain(config.datasets[0].data), [null]);
  assert.equal(config.datasets[0].showLine, false);
});

test('geography and publication frequency are separate dataset identities', () => {
  const base = rows('hormuz').find(row => row.cargo_category === 'total_oil');
  const config = api.officialVolumeChartData([
    base,
    {...base, geography_scope: 'outside_hormuz'},
    {...base, frequency: 'monthly'}
  ], 'total_oil');
  assert.equal(config.datasets.length, 3);
});

test('Suez main card explicitly includes SUMED; tanker default matches Hormuz', () => {
  assert.match(card(renderList(), 'suez'), /SUMED 포함/);
  const comparison = api.renderObservedTypeComparison(point('hormuz'));
  assert.match(comparison, /data-chokepoint-metric="tanker"[^>]*aria-selected="true"/);
  assert.match(comparison, /data-chokepoint-metric="all"[^>]*aria-selected="false"/);
});

test('UI does not mutate the engine snapshot or send it to an AI service', () => {
  const before = JSON.stringify(snapshot);
  renderList();
  api.officialVolumeChartData(rows('hormuz'), 'total_oil');
  assert.equal(JSON.stringify(snapshot), before);
  assert.equal(fetches, 0);
});

test('detail keeps observation in three tabs; the simulator is its own screen', () => {
  // Official and AIS volumes share one tab; old /official and /ais links still land on it.
  assert.match(source, /const tabs = \[\['volume', '물동량'\], \['cargo', '컨테이너 화물'\], \['conditions', '통항 여건'\]\];/);
  assert.match(source, /\['official', 'ais'\]\.includes\(initialTab\) \? 'volume'/);
  assert.match(source, /<details id="shipping-choke-appendix"/);
  // A link replaces the old simulator tab, and old /<id>/simulator URLs redirect.
  assert.match(source, /data-open-simulator/);
  assert.match(source, /initialTab === 'simulator' && hasScenarios/);
  assert.match(source, /shipping_simulator: renderSimulator/);
});

test('simulator screen walks absorb -> service -> cascade -> fuel and redraws into a fresh node', () => {
  assert.match(source, /\['absorb', '① 선복 흡수·백로그'\],\s*\['service', '② 정기 서비스 \(TEU\)'\],\s*\['cascade', '③ 캐스케이딩·역내 아시아'\],\s*\['fuel', '④ 연료·탄소 비용'\]/);
  // Step ④ prices the engine's detour fuel; it never computes fuel itself.
  assert.match(source, /pane\.innerHTML = '<div><\/div>';\s*renderFuelCostInto\(data, pane\.firstElementChild, chokepointId\)/);
  assert.match(source, /option\.detour_fuel/);
  assert.match(source, /scope: fuel\.eu_regulation_scope/);
  // A grid that resolves after the reader switched steps must not overwrite it.
  assert.match(source, /pane\.innerHTML = '<div><\/div>';\s*renderScenarioSimulatorInto\(data, pane\.firstElementChild, chokepointId\)/);
});

test('shipping views are grouped into question tabs with sub-tabs', () => {
  const groups = source.match(/const VIEW_GROUPS = \[([\s\S]*?)\n  \];/)[1];
  assert.deepEqual(
    [...groups.matchAll(/label: '([^']+)'/g)].map(match => match[1]),
    ['화물 흐름', '초크포인트', '선대·항로', '탈탄소 규제 비용', '벙커(선박유)', '트레이딩 (데모)'],
  );
  for (const target of ['shipping_global', 'shipping_fleet', 'shipping_routes', 'shipping_arctic', 'shipping_chokepoints', 'shipping_intra_asia',
    'shipping_simulator', 'shipping_regcost', 'shipping_carbon', 'shipping_fueleu', 'shipping_netzero']) {
    assert.match(groups, new RegExp(`'${target}'`));
  }
});

test('simulator inputs match the selected preset rather than using Hormuz 80% everywhere', () => {
  const grid = JSON.parse(fs.readFileSync(path.join(assetRoot, 'public/data/shipping_capacity_scenario_grid_v1.json'), 'utf8')).ui_scenario_grid;
  for (const id of ['suez_50pct_28d', 'suez_100pct_28d', 'hormuz_effective_80pct_28d']) {
    const preset = normalized.ui.baseScenarios.find(row => row.id === id);
    assert.ok(preset, id);
    const controls = api.scenarioPresetControls(preset, grid.closure_pct_options, grid.duration_day_options);
    assert.equal(controls.closure, Math.round(preset.closure_fraction * 100));
    assert.equal(controls.duration, preset.duration_days);
  }
});

test('intra-Asia monitor reads its own artifact and keeps the model beside, not inside, it', () => {
  assert.match(source, /const INTRA_ASIA_URL = '\/public\/data\/intra_asia_shipping_v1\.json'/);
  assert.match(source, /shipping_intra_asia: renderIntraAsia/);
  // A missing file (before the first collection) is a waiting state, not an error page.
  assert.match(source, /첫 수집 대기/);
  assert.match(source, /entry\.status === 'stale_fallback'/);
});

test('trade mix (slow, Comtrade) is labelled against the fast PortWatch trend, never as current', () => {
  assert.match(source, /const TRADE_MIX_URL = '\/public\/data\/intra_asia_trade_mix_v1\.json'/);
  assert.match(source, /아래 상품 구성은 수개월 전 신고값입니다/);
  assert.match(source, /mirror_destination_imports_cif' \? '도착국 수입 신고\(미러\)'/);
  assert.match(source, /formatPeriod\(p\.period_from\)/);
});

test('flow map draws engine lanes and corridor exposure; the browser only picks and draws', () => {
  assert.match(source, /const LANES_URL = '\/public\/data\/intra_asia_lanes_v1\.json'/);
  // Lane geometry comes from the file (reversed for direction), never computed here.
  assert.match(source, /l\.a === leg\.a \? l\.path : \[\.\.\.l\.path\]\.reverse\(\)/);
  // China's north/south split and the TEU estimate come from the engine (legs, totals), not the browser.
  assert.match(source, /const legs = p => asArray\(p\.legs\)/);
  assert.match(source, /mix\.totals \|\| \{\}/);
  assert.match(source, /const corridors = asArray\(mix\.corridors\)/);
  assert.match(source, /monthly_container_core_usd_m/);
});

test('anomaly badge and Lunar New Year shading come from the engine flags', () => {
  assert.match(source, /a\.flag === 'unusual_low'/);
  assert.match(source, /a\.flag === 'holiday_affected'/);
  assert.match(source, /filter\(row => row\.lny\)/);
});

test('cascade step overlays the 2024 Red Sea backtest from its own artifact', () => {
  assert.match(source, /const BACKTEST_URL = '\/public\/data\/intra_asia_backtest_v1\.json'/);
  assert.match(source, /attachBacktest\(pane\)/);
  assert.match(source, /head\.model_comparison/);
});

test('trade mix map: outbound/inbound toggle, re-export note, closure panel from engine', () => {
  assert.match(source, /data-mix-direction="in"/);
  assert.match(source, /\['HKG', 'SGP'\]\.includes\(p\.origin\)/);
  assert.match(source, /asArray\(mix\.closures\)/);
});

test('cascade step: map with month slider, sources bar from engine pulled_by_donor_teu', () => {
  assert.match(source, /const CASCADE_LANES_URL = '\/public\/data\/cascade_lanes_v1\.json'/);
  assert.match(source, /bindCascadeMap\(pane, data\)/);
  assert.match(source, /row\.pulled_by_donor_teu/);
  assert.match(source, /data-cascade-month/);
});

test('chokepoint detail: container cargo tab from the global trade mix, loaded on open', () => {
  assert.match(source, /\['volume', '물동량'\], \['cargo', '컨테이너 화물'\], \['conditions', '통항 여건'\]/);
  assert.match(source, /if \(key === 'cargo'\) renderGlobalCargoInto\(pane, point\)/);
  assert.match(source, /const GLOBAL_MIX_URL = '\/public\/data\/global_trade_mix_v1\.json'/);
  // Flows come from the engine's legs and lanes; the browser only sums what crosses.
  assert.match(source, /asArray\(lane\.corridors\)\.includes\(point\.id\)/);
});

test('global container flow page reads the engine output and does not invent transshipment shares', () => {
  assert.match(source, /shipping_global: renderGlobalFlows/);
  const page = source.slice(source.indexOf('const renderGlobalFlowsInto'), source.indexOf('const renderGlobalFlows = '));
  assert.match(page, /loadGlobalMix\(\), loadGlobalLanes\(\)/);
  // Observed transits are shown next to the model, never folded into it.
  assert.match(page, /observed_check/);
  assert.doesNotMatch(page, /transship\w*_share|환적 비중 \$\{/);
  // Every shape is drawn one world-width either side, so a lane off one edge
  // (or a drag) wraps round; the default view is all routes, not one country.
  assert.match(source, /const GF_COPIES = \[-360, 0, 360\]/);
  assert.match(page, /let origin = ALL;/);
  assert.match(page, /bindPan/);
  // Major route toggles, the arctic one opening the Northern Sea Route module in place.
  assert.match(source, /const ROUTE_PICKS = \[/);
  assert.match(page, /window\.ShippingArctic\.render\(slot\)/);
  // A country's representative ports by cargo type, from the PortWatch collector.
  assert.match(source, /lazyJson\('\/public\/data\/country_ports_v1\.json'\)/);
  assert.match(page, /const portsPanel = \(\) =>/);
  // Ports close together on screen merge into one clickable badge with a box.
  assert.match(page, /const CLUSTER_PX = \d+/);
  assert.match(page, /data-gflow-portbox-close/);
  // Voyage fuel reuses the bunker module's engine and price assumptions.
  assert.match(page, /window\.ShippingBunker\?\.engine/);
  // Ocean trade lanes come from the engine, each direction separately.
  assert.match(page, /mix\.trade_lanes\?\.flows/);
  assert.match(page, /반대 방향/);
});

test('flow pages: a clicked lane opens its voyage box, with sailing days on every lane list', () => {
  const box = source.slice(source.indexOf('const renderGlobalFlowsInto'), source.indexOf('const renderBulkFlowsInto'));
  const bulk = source.slice(source.indexOf('const renderBulkFlowsInto'), source.indexOf('const renderGlobalFlows = '));
  for (const page of [box, bulk]) {
    assert.match(page, /\$\{voyageHtml\(\)\}/);
    assert.match(page, /통상 기간/);
    assert.match(page, /querySelector\('\.flow-voyage'\)\?\.scrollIntoView/);
  }
  // The benchmark-route and timecharter tables carry the days too.
  assert.equal(bulk.match(/평균 통상 편도/g).length, 2);
  // Bulk voyages, ships and port days come from the engine output, not the browser.
  assert.match(bulk, /mix\.port_days_per_round_trip/);
  assert.match(bulk, /row\.voyages \+= p\.voyages/);
  // Usual days carry a weather allowance, kept in one place for monthly data later.
  assert.match(source, /const seaMargin = \(lane, ship, month = isWeek\(\) \? 'week' : flowMonth, from = null\) =>/);
  // This week's file is used only while it is current.
  assert.match(source, /Date\.parse\(seaWeek\?\.valid_to \|\| ''\) > Date\.now\(\)/);
  assert.match(source, /lazyJson\('\/public\/data\/sea_state_monthly_v1\.json'\)/);
  assert.match(box, /linerMonthStrip\(/); // a liner's days are fixed: the months show fuel instead
  assert.match(bulk, /monthStrip\(/);
  // The container numbers are sailing arithmetic and say so.
  assert.match(box, /선사 운항표가 아닙니다/);
});

test('a liner keeps its days: weather, delays and detours turn into speed and fuel', () => {
  const start = source.indexOf('  const BOX_VOYAGE = '), end = source.indexOf('  const pctChange = ');
  assert.ok(start > 0 && end > start);
  const { linerCase, linerDays } = new Function('lazyJson', 'asArray', 'formatNumber',
    `${source.slice(start, end)}; return { linerCase, linerDays };`)(() => () => null, x => Array.isArray(x) ? x : [], String);
  const lane = { a: 'X', b: 'Y', distance_nm: 9600 }; // no wave data: flat 5%
  const near = (x, y) => assert.ok(Math.abs(x - y) < 1e-6, `${x} vs ${y}`);
  near(linerDays(lane), 25 * 1.05);
  const plan = linerCase(lane);
  near(plan.fuel, 1); near(plan.speedKn, 16);
  // Rougher sea, same days: fuel rises with the cube of the speed needed.
  near(linerCase(lane, { margin: 0.10 }).fuel, Math.pow(1.10 / 1.05, 3));
  // A day late: fewer days at sea, so fuel goes with the square of the speed.
  const late = linerCase(lane, { lateDays: 1 });
  near(late.days, 25.25); near(late.fuel, Math.pow(26.25 / 25.25, 2));
  // The fuel block prices the voyage at the speed made good, so both show the same tonnes.
  const madeGood = lane.distance_nm / (linerDays(lane) * 24);
  near(lane.distance_nm / (madeGood * 24) * 88, linerDays(lane) * 88);
  assert.match(source, /speedKn: madeGoodKn, burnPerSeaDay: mrvBurn, ecaSharePct/);
  // The Cape instead of Suez cannot be made up by speed.
  assert.equal(linerCase(lane, { extraNm: 3300 }).ok, false);
  assert.equal(linerCase({ ...lane, distance_nm: 300 }, { lateDays: 2 }).ok, false);
});

test('zooming a flow map keeps the point under the pointer and stays inside the world', () => {
  const start = source.indexOf('  const GF_MAX_ZOOM = '), end = source.indexOf('  const gfWrap = ', start);
  assert.ok(start > 0 && end > start);
  const GMAP = { W: 960, H: 450 };
  const zoom = new Function('GMAP', 'gY', `${source.slice(start, end)}; return gfZoomAt;`)(GMAP, y => y);
  const under = (v, x, y) => [v.lon0 + x / GMAP.W * 360 / v.k, v.ty + y / v.k];
  const near = (a, b) => a.forEach((v, i) => assert.ok(Math.abs(v - b[i]) < 1e-9, `${a} vs ${b}`));
  const full = { k: 1, ty: 0, lon0: -100 };
  const once = zoom(full, 2, 600, 200);
  assert.equal(once.k, 2);
  near(under(once, 600, 200), under(full, 600, 200));
  const twice = zoom(once, 1.5, 100, 300);
  near(under(twice, 100, 300), under(once, 100, 300));
  // Limits: never past the world's edge, never beyond the largest scale.
  const out = zoom(twice, 0.01, 0, 450);
  assert.deepEqual([out.k, out.ty], [1, 0]);
  assert.equal(zoom(full, 1000, 0, 0).k, 8);
});

test('both flow maps share the zoom and the country toggle', () => {
  assert.equal(source.match(/bindMapView\(mapEl, view, \{/g).length, 2);
  assert.match(source, /countryToggle\(sorted, groups, c => c\.lane_group, origin, openGroup, 'gflow'\)/);
  assert.match(source, /countryToggle\(sortedCountries, asArray\(mix\.groups\), c => c\.group, origin, openGroup, 'bflow'\)/);
  assert.equal(source.match(/gfView = GF_FULL;/g).length, 4); // start + after each of the three maps draws (container, bulk, Korean coal)
});

test('container view opens on the liner trades, and no view is preset to Korea', () => {
  // A plain top-N of port lanes is half intra-Asia; the opening map takes each trade's largest.
  assert.match(source, /const LINER_TRADES = ROUTE_PICKS\.filter\(x => x\.lanes\)/);
  for (const [a, b] of [['east_asia', 'north_america'], ['east_asia', 'europe'], ['europe', 'north_america'], ['europe', 'africa'], ['north_america', 'latin_america']]) {
    assert.match(source, new RegExp(`a: '${a}', b: '${b}', lanes: \\d`));
  }
  assert.doesNotMatch(source, /laneFlows\.slice\(0, 40\)/);
  assert.doesNotMatch(source, /iso: 'KOR'|\? 'KOR' :|id: 'kor_us'/);
});

test('Korean coal is shown port by port and says what the data cannot tell', () => {
  assert.match(source, /lazyJson\('\/public\/data\/korea_coal_v1\.json'\)/);
  assert.match(source, /어느 적재항에서 얼마가 한국으로 왔는지는 무료 공개 자료에 없어/);
  assert.match(source, /sea: 'kr_coal'/);
});

test('a country opens with exports and imports together, told apart by colour', () => {
  // Korea imports coal and exports none: a one-way default left its coal map empty.
  assert.equal((source.match(/let direction = 'both';/g) || []).length, 2);
  assert.match(source, /dirToggle\('bflow-direction', direction/);
  assert.match(source, /dirToggle\('gflow-direction', direction/);
  const [out, inn] = [...source.matchAll(/id: '(?:out|in)', name: '[^']+', short: '[^']+', color: '(#[0-9a-f]{6})'/g)].map(m => m[1]);
  assert.ok(out && inn && out !== inn);
});

test('widening the bulk map to every lane never drops a benchmark lane', () => {
  // Both views were cut at 45 lines, so "all lanes" lost the smaller benchmark ones.
  assert.match(source, /withFeatured = list => featuredOn\(\) \? list : \[\.\.\.list\.slice\(0, mapMax\(\)\), \.\.\.list\.slice\(mapMax\(\)\)\.filter\(r => featuredLanes\(\)\.has\(r\.key\)\)\]/);
  assert.match(source, /origin === ALL \? list : list\.slice\(0, mapMax\(\)\)/);
});

const insurance = JSON.parse(fs.readFileSync(path.join(assetRoot, 'public/data/shipping_insurance_v1.json'), 'utf8'));
// Synthetic circular: the live file changes with each JWLA, the rules do not.
const box = (w, s, e, n) => [[w, s], [e, s], [e, n], [w, n]];
const cover = (over = {}, id = 'x', coordinates = [5, 5]) => api.chokepointCover({
  corridors: [{ id: 'x', jwc_listed_areas: ['sea'] }, { id: 'calm', jwc_listed_areas: [] }],
  jwc: { areas: [{ id: 'sea', name_ko: '시험해 (남부)', listed: true, cover_tier: 2, polygon_basis: 'circular', sea_polygon: box(0, 0, 10, 10), signals: { ais: [{ chokepoint_id: 'tied' }] }, ...over }] }
}, { id, coordinates });

test('insurance badge: only linked listed areas, and strait vs adjoining sea stay apart', () => {
  const [inside] = cover();
  assert.equal(inside.direct, true);
  assert.match(api.coverBadge([inside]), /보험 2단계 · 추가 보험료/);
  assert.doesNotMatch(api.coverBadge([inside]), /이어지는/);
  // Outside the printed boundary, or only an approximate outline: the sea, not the strait.
  assert.equal(cover({}, 'x', [20, 20])[0].direct, false);
  assert.equal(cover({ polygon_basis: 'approx' })[0].direct, false);
  assert.match(api.coverBadge(cover({}, 'x', [20, 20])), /이어지는 시험해 기준/);
  assert.equal(cover({}, 'tied', [20, 20]).length, 1); // linked by the area's own AIS signal
  // No link, no longer listed, or no file at all: no badge.
  for (const none of [cover({}, 'calm'), cover({}, 'unknown'), cover({ listed: false }), plain(api.chokepointCover(null, { id: 'x' }))]) {
    assert.equal(none.length, 0);
    assert.equal(api.coverBadge(none), '');
  }
});

test('insurance detail carries area, step meaning, circular, source link and no rate', () => {
  for (const id of ['hormuz', 'suez', 'bab_el_mandeb', 'bosporus']) {
    const hits = api.chokepointCover(insurance, point(id));
    if (!hits.length) continue; // delisted in a later circular
    const html = api.coverDetail(insurance, point(id), hits);
    assert.ok(html.includes(hits[0].area.name_ko), id);
    assert.ok(html.includes(insurance.jwc.circular));
    assert.ok(html.includes(insurance.jwc.latest_pdf_url));
    assert.match(html, /단계의 뜻/);
    assert.match(html, /보험료율은 공개되지 않아/);
  }
  // The circular leaves Egyptian and Turkish waters out of its boundaries.
  for (const id of ['suez', 'bosporus']) for (const hit of api.chokepointCover(insurance, point(id))) assert.equal(hit.direct, false, id);
});

test('commodity tiles name the period of the headline, both ends of the line and every point', () => {
  const tiles = api.commodityOverviewTiles(point('hormuz'));
  const latest = latestPublished('hormuz', 'crude_condensate');
  const crude = tiles.find(tile => tile.key === 'crude_condensate');
  assert.ok(crude.period.startsWith(api.publicationPeriod(latest)));
  assert.match(crude.period, /평균 \(\d+~\d+월\)/);
  assert.equal(crude.end, api.publicationPeriod(latest));
  assert.equal(crude.points.length, published('hormuz', 'crude_condensate').length); // one point per publication, no daily fill
  const box7 = tiles.find(tile => tile.key === 'container');
  assert.match(box7.period, /^\d{4}\.\d\d\.\d\d~[\d.]+ · 최근 7일 평균$/);
  for (const tile of tiles) for (const item of tile.points) assert.match(item.period, /\d{4}/);
  const html = api.renderCommodityOverview(point('hormuz'));
  for (const tile of tiles) for (const text of [tile.period, tile.start, tile.end]) assert.ok(html.includes(text));
  assert.match(html, /서로 바로 비교할 수 없습니다/);
});

test('a period the publisher left blank is a gap in the tile, and a later blank is said', () => {
  const row = (q, value) => ({ publisher: 'EIA', frequency: 'quarterly', cargo_category: 'lng', unit: 'billion_cubic_feet_per_day', period: `${q}Q26`,
    period_start: `2026-0${q * 3 - 2}-01`, period_end: `2026-0${q * 3}-30`, value, status: value === null ? 'not_reported' : 'reported' });
  const tiles = rows => api.commodityOverviewTiles({ officialCargo: { reported_series: rows } });
  const [gap] = tiles([row(1, 2), row(2, null), row(3, 3)]);
  assert.deepEqual(plain(gap.points.map(item => item.value)), [2, null, 3]);
  assert.equal(gap.points[1].text, '미보고');
  const [late] = tiles([row(1, 2), row(2, 1), row(3, null)]);
  assert.equal(late.end, '2026년 2분기');
  assert.match(late.note, /2026년 3분기까지 이후 값은 미보고/);
});

test('card ship-type shares carry their seven-day window', () => {
  const { start_date: from, end_date: to } = api.trafficSummaryOf(point('suez')).ship_types[0].current;
  const html = api.renderTrafficComposition(api.trafficSummaryOf(point('suez')));
  assert.ok(html.includes(`선종 비중 (${from.replace(/-/g, '.')}~`));
  assert.ok(html.includes(to.slice(5).replace('-', '.')));
});
