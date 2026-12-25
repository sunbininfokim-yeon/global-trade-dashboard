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
const row = (o) => ({ id: 'a', kind: 'news', type: 'issue', date: '2026-12-19', title: 'T', title_ko: null, url: 'https://example.org/a', agency: 'X', commodities: ['thermal_coal'], countries: ['CHL'], ...o });
const doc = (items) => ({ goods: { coal: ['thermal_coal', 'met_coal'], oil: ['oil', 'light_oils'], gas: ['gas'] }, effects: { decrease: '공급 감소' },
    types: { issue: '수급 이슈', outlook: '전망', status: '현황', price: '시황', other: '기타' }, items });
const view = (o) => ({ iso: 'CHL', key: 'coal', who: '칠레', what: '석탄', facility: null, ...o });

test('the pane reads the trade commodities behind a menu, for one country or the world', () => {
    const d = doc([row({}), row({ commodities: ['light_oils'], title: 'Oil row', countries: ['USA'] })]);
    assert.match(A.panelHtml(view({}), d), /수급 이슈<span>1/);
    assert.ok(!A.panelHtml(view({ key: 'oil_gas' }), d).includes('Oil row'));
    assert.match(A.panelHtml(view({ iso: null, key: 'oil_gas' }), d), /Oil row/);
    assert.match(A.panelHtml(view({ iso: 'PER' }), d), /모아 둔 자료가 없습니다/);
});

test('kinds are kept apart; supply events open first and an empty pick falls back', () => {
    const d = doc([row({ type: 'price', title: 'Price row' }), row({ title: 'Issue row', impact: 'tighter' })]);
    const first = A.panelHtml(view({}), d);
    assert.ok(first.includes('Issue row') && !first.includes('Price row'));
    assert.match(first, /↓ 공급 감소/);
    assert.ok(A.panelHtml(view({ type: 'price' }), d).includes('Price row'));
    assert.ok(A.panelHtml(view({ type: 'outlook' }), d).includes('Issue row'));
});

test('a chosen facility puts its own articles on top', () => {
    const d = doc([row({ type: 'price', facilities: [{ id: 'f1', name: 'Site', iso3: 'CHL' }] })]);
    assert.match(A.panelHtml(view({ facility: { id: 'f1', name: 'Site' } }), d), /Site 관련 1건/);
    assert.match(A.panelHtml(view({}), d), /data-rm-fac="f1"/);
    assert.ok(!A.panelHtml(view({ facility: { id: 'f2', name: 'Other' } }), d).includes('Other 관련'));
});

test('text and links from the data are escaped', () => {
    const html = A.panelHtml(view({}), doc([row({ title: '<img src=x>', url: 'javascript:alert(1)' })]));
    assert.ok(!html.includes('<img') && !html.includes('javascript:'));
});
