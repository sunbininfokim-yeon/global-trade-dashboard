import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

// Run from the repository with CPI_UI_FILE set to the patched source, or
// point to the isolated preview. No network calls or writes.
const src = readFileSync(process.env.CPI_UI_FILE || 'New for anti/macro.js', 'utf8');
const cut = (a, b) => {
    const start = src.indexOf(a);
    const end = src.indexOf(b, start + a.length);
    assert.ok(start >= 0 && end > start);
    return src.slice(start, end);
};
const renderer = cut('const MM_CPI_RELATION_TYPES', '// US CPI contributions:');
const selectHandler = cut("host.addEventListener('change'", "host.addEventListener('click'");
const escape = (s) => String(s).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const cpiMonth = '2026-10';
const item = (item_id, label_ko, bls_item_code, external_links = []) =>
    ({ item_id, label_ko, bls_item_code, mom_pct: 0.8, yoy_pct: null, mom_adjustment: 'NSA', external_links });
const testInput = () => ({
    focus: {
        reference_period: cpiMonth,
        source_feeds: {
            cpi_watch: { file: 'us_cpi_watch_v1.json', rows_path: ['external_prices'] },
            usda_promo: { file: 'us_cpi_food_watch_v1.json', rows_path: ['weekly_food_watch', 'retail_produce', 'rows'] },
        },
        groups: [
            { id: 'healthcare', basket: 'headline_and_core', rows: [
                item('hospital_services', '병원 서비스', 'SEMD01', [
                    { feed: 'cpi_watch', row_id: 'test_hospital_ppi', relationship: 'producer_price_context' },
                    { relationship: 'reference_only', label_ko: '<CMS>', source_url: 'javascript:alert(1)' },
                ]),
            ] },
            { id: 'grocery', basket: 'headline_only', rows: [
                item('potatoes', '감자', 'SEFL01', [{ feed: 'usda_promo', row_id: 'russet', relationship: 'promotion_sample_in_basket' }]),
            ] },
            { id: 'energy', basket: 'headline_only', rows: [
                item('fuel_oil', '난방유', 'SEHE01', [{ feed: 'cpi_watch', row_id: 'eia_heating_oil', relationship: 'same_product_different_sample' }]),
            ] },
        ],
    },
    watch: {
        briefing: { target_reference_period: '2026-11', release_date: '2026-12-10',
            hide_on_or_after_eastern: '2026-12-10', news_ids: ['eia_heating_oil'], headline_only_news_ids: ['eia_heating_oil'] },
        external_prices: [
            { id: 'test_hospital_ppi', label_ko: '병원 업종 PPI', source_url: 'https://fred.stlouisfed.org/series/PCU622110622110',
                observation: { status: 'observed', reference_period: '2026-10', mom_pct: 0.6245 } },
            { id: 'eia_heating_oil', label_ko: 'EIA 난방유', headline_only: true, source_url: 'https://www.eia.gov/',
                observation: { status: 'observed', reference_period: '2026-11', observed_on: '2026-11-30', usd_per_gallon: 5.271 } },
        ],
    },
    food: { weekly_food_watch: { retail_produce: { rows: [
        { id: 'russet', status: 'observed', unit: 'USD_per_5lb_bag', label_ko: '러셋 감자', source_url: 'https://www.ams.usda.gov/',
            observation: { report_date: '2026-11-27', price: 2.93, change_pct: 5.4 } },
    ] } } },
});

function ui({ indicatorId = 'cpi_yoy', selected = 'hospital_services', now = '2026-12-04T19:00:00Z', change } = {}) {
    const input = testInput();
    change?.(input);
    const chart = { indicatorId, cpiItemId: selected, view: 'movers' };
    const ind = { id: indicatorId, movers: { reference_period: cpiMonth,
        up: [{ id: 'mover-alias', bls_item_code: 'SEMD01', label_ko: '병원', mom_pct: 0.8, yoy_pct: null }], down: [] } };
    class FixedDate extends Date { constructor(...args) { args.length ? super(...args) : super(now); } }
    const doc = { relationships: [], items: [] };
    const render = runInNewContext(renderer + '\n({ mmMoversView, mmCpiWatchRail, mmCpiFocusGroups })', {
        Date: FixedDate, URL, MM_CHART: chart, MM_COUNTRY: { country: { iso3: 'USA' } },
        MM_CPI_WATCH: { internal: { monthly_focus: input.focus }, watch: input.watch, food: input.food },
        MM_CPI_WATCH_STARTED: true, MM_CPI_STRUCTURE: doc, finEsc: escape,
    });
    return { main: render.mmMoversView(ind), rail: render.mmCpiWatchRail(ind), chart, render, ind };
}

test('non-mover healthcare selection survives repaint and renders the PPI in its own right-rail card', () => {
    const x = ui();
    assert.equal(x.chart.cpiItemId, 'hospital_services');
    assert.match(x.main, /보건·의료/);
    assert.match(x.main, /value="hospital_services" selected/);
    assert.match(x.main, /BLS 2026-10.*\n?.*전월비 \+0\.80%/);
    assert.doesNotMatch(x.main, /병원 업종 PPI/);
    assert.match(x.rail, /병원 서비스 · 조사 자료/);
    assert.match(x.rail, /2026-10 전월비 \+0\.62% · 비계절조정/);
    assert.match(x.rail, /&lt;CMS&gt;/);
    assert.doesNotMatch(x.rail, /javascript:/);
});

test('a ranked item may resolve by official BLS code instead of its display ID', () => {
    const x = ui({ selected: 'mover-alias' });
    assert.match(x.rail, /병원 업종 PPI/);
    assert.match(x.main, /value="hospital_services" selected/);
});

test('core CPI never shows food or winter fuels, including legacy rail IDs', () => {
    const x = ui({ indicatorId: 'core_cpi_yoy', selected: 'fuel_oil' });
    assert.doesNotMatch(x.main, /value="(fuel_oil|potatoes)"/);
    assert.doesNotMatch(x.rail, /난방유|5\.271/);
    assert.match(x.rail, /병원 업종 PPI/);
});

test('fresh USDA ads keep their own date and unit; expired values disappear', () => {
    assert.match(ui({ selected: 'potatoes' }).rail, /2026-11-27 · 2\.93 달러\/5lb 봉지/);
    const stale = ui({ selected: 'potatoes', now: '2026-12-09T19:00:00Z' }).rail;
    assert.match(stale, /표시할 최신 관측 없음/);
    assert.doesNotMatch(stale, /2\.93 달러/);
});

test('a stale focus month is not shown next to the new BLS release', () => {
    const x = ui({ change: (i) => { i.focus.reference_period = '2026-09'; } });
    assert.doesNotMatch(x.main, /data-mm-cpi-focus-pick/);
    assert.doesNotMatch(x.rail, /병원 업종 PPI/);
});

test('headline-only winter fuel entries are not duplicated in the briefing', () => {
    const x = ui({ selected: 'hospital_services' });
    assert.equal(x.rail.match(/EIA 난방유/g)?.length, 1);
});

test('a selected winter-fuel observation appears once, under the item research', () => {
    const x = ui({ selected: 'fuel_oil' });
    assert.match(x.rail, /난방유 · 조사 자료/);
    assert.equal(x.rail.match(/EIA 난방유/g)?.length, 1);
    assert.match(x.rail, /5\.271/);
});

test('select change updates the CPI detail and restores keyboard focus', () => {
    const chart = { view: 'series' };
    let fn;
    let painted = 0;
    let focused = 0;
    class TestSelect {
        value = 'hospital_services';
        matches(s) { return s === '[data-mm-cpi-focus-pick]'; }
    }
    runInNewContext(selectHandler, {
        MM_CHART: chart, HTMLSelectElement: TestSelect, mmPaint: () => { painted += 1; },
        host: { addEventListener: (name, cb) => { assert.equal(name, 'change'); fn = cb; },
            querySelector: () => ({ focus: () => { focused += 1; } }) },
    });
    fn({ target: new TestSelect() });
    assert.equal(chart.cpiItemId, 'hospital_services');
    assert.equal(chart.view, 'movers');
    assert.equal(painted, 1);
    assert.equal(focused, 1);
});
