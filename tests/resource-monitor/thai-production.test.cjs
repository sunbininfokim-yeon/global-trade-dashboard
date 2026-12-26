// Thailand: the DMF file groups rows by name, and one name holds rows of several
// blocks. Only the rows reviewed as this one field (block_refs.csv_records) may
// reach its page. Pailin: 75 of 232.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
global.fetch = async (url) => ({ ok: true, json: async () => read(url.replace('/public/data/', '')) });
require('../../New for anti/resource-monitor-detail.js');
const X = window.ResourceMonitorDetail;
const PRODUCTS = { oil: 'thoil_v1', gas: 'thgas_v1', cond: 'thcond_v1' };
const PAILIN = 'ไพลิน';

test.before(() => Promise.all(Object.values(PRODUCTS).map((f) => X.load(`energy_production/${f}.json`))));

for (const [product, file] of Object.entries(PRODUCTS)) {
    test(`${product}: seven fields, 607 reviewed rows, split months left out`, () => {
        const d = read(`energy_production/${file}.json`);
        const refs = Object.entries(d.block_refs);
        assert.equal(refs.length, 7);
        let linked = 0;
        let drawn = 0;
        for (const [name, ref] of refs) {
            const rows = d.groups[name].filter((r) => ref.csv_records.includes(r[5]));
            assert.equal(rows.length, ref.csv_records.length, name);
            assert.deepEqual([...new Set(rows.map((r) => r[2]))], [ref.block], `${name} is one block`);
            linked += rows.length;
            const series = X.thaiGroupSeries(product, name, ref.csv_records);
            assert.equal(series.length, 1, `${name} is one line`);
            // Every point is a reviewed row, and a month with two rows has none.
            const months = new Map();
            for (const r of rows) months.set(r[0], [...(months.get(r[0]) || []), Number(r[1])]);
            for (const [m, v] of series[0].points) assert.deepEqual(months.get(m), [v], `${name} ${m}`);
            drawn += series[0].points.length;
        }
        assert.equal(linked, 607);
        assert.equal(drawn, 597);
    });

    test(`${product}: Pailin takes 75 of the 232 rows under its name`, () => {
        const d = read(`energy_production/${file}.json`);
        assert.equal(d.groups[PAILIN].length, 232);
        const [series] = X.thaiGroupSeries(product, PAILIN, d.block_refs[PAILIN].csv_records);
        assert.equal(series.points.length, 75);
        assert.match(series.title, /B12\/27/);
    });

    test(`${product}: the four fields matched by name keep all their rows`, () => {
        const d = read(`energy_production/${file}.json`);
        const names = Object.keys(d.field_refs);
        assert.equal(names.length, 4);
        for (const name of names) {
            const blocks = new Set(d.groups[name].map((r) => r[2] || ''));
            assert.equal(X.thaiGroupSeries(product, name).length, blocks.size, name);
        }
    });
}

test('the Pailin page shows its own block and no other', async () => {
    const manifest = await X.load('resource_monitor/manifest.json');
    const id = read('energy_production/thgas_v1.json').block_refs[PAILIN].id;
    const field = read('resource_monitor/countries/THA.json').find((f) => f.id === id);
    const titles = [...X.facilitySeriesHtml(manifest, field, 0).matchAll(/<div class="rm-nat-head"><span>([^<]+)</g)].map((m) => m[1]);
    assert.deepEqual(titles, [`원유 · ${PAILIN} (B12/27)`, `천연가스 · ${PAILIN} (B12/27)`, `콘덴세이트 · ${PAILIN} (B12/27)`]);
});
