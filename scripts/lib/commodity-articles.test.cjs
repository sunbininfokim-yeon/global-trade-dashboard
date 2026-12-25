'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const app = path.resolve(__dirname, '../../New for anti');
const window = {};
vm.runInNewContext(fs.readFileSync(path.join(app, 'commodity-articles.js'), 'utf8'), { window, console });
const A = window.CommodityArticles;
const row = (o) => ({ id: 'a', kind: 'news', date: '2026-12-19', title: 'T', title_ko: null, url: 'https://example.org/a', agency: 'X', commodities: ['thermal_coal'], countries: ['CHL'], ...o });
const doc = (items) => ({ goods: { coal: ['thermal_coal', 'met_coal'], oil: ['oil', 'light_oils'], gas: ['gas'] }, effects: { decrease: '공급 감소' }, items });

test('resource menus read the trade commodities behind them', () => {
    const d = doc([row({}), row({ commodities: ['light_oils'], title: 'Oil' })]);
    assert.match(A.countryHtml('CHL', 'coal', d), /기사·발표 1건/);
    assert.match(A.countryHtml('CHL', 'oil_gas', d), /Oil/);
    assert.match(A.countryHtml('PER', 'coal', d), /모아 둔 기사가 없습니다/);
});

test('a linked facility opens from the country list and lists its own articles', () => {
    const d = doc([row({ facilities: [{ id: 'f1', name: 'Site', iso3: 'CHL' }], supply_effect: 'decrease' })]);
    assert.match(A.countryHtml('CHL', 'coal', d), /data-rm-fac="f1"/);
    assert.match(A.facilityHtml('f1', 'CHL', d), /공급 감소/);
    assert.equal(A.facilityHtml('f2', 'CHL', d), '');
});

test('text and links from the data are escaped', () => {
    const html = A.countryHtml('CHL', 'coal', doc([row({ title: '<img src=x>', url: 'javascript:alert(1)' })]));
    assert.ok(!html.includes('<img') && !html.includes('javascript:'));
});
