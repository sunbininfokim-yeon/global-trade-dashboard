'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const window = {};
for (const file of ['card-format.js', 'freight-watch.js']) vm.runInNewContext(fs.readFileSync(path.resolve(__dirname, '../../New for anti', file), 'utf8'), { window });
const { cardHtml } = window.FreightWatch;
const row = { id: '1', title: 'Coal <b>freight</b>', title_ko: null, url: 'https://x.test/a', outlet: 'Outlet', date: '2026-12-29', kind: 'sea', direction: 'up', cites: [], cites_by_search: ['Argus'], commodities: ['thermal_coal'], countries: ['IDN'], wide: true };
const doc = {
    labels: { kind: { sea: '해상운임' }, direction: { up: '비용 상승' } }, credits: { r: { page_url: 'https://p.test', publisher_ko: '기관', basis_ko: '공공영역 자료' } },
    open_rates: [{ id: 'r', name_ko: '운임', unit_ko: '지수', commodities: ['thermal_coal'], countries: ['USA'], points: [['2026-10', 100], ['2026-11', 101]], status: 'failed' }], articles: [row],
};

test('an article shows outlet, link and that the quotation is only a search match', () => {
    const html = cardHtml(doc, 'thermal_coal', 'IDN');
    assert.match(html, /Argus 인용 기사 검색 결과/);
    assert.match(html, /이 품목 특정 아님/);
    assert.match(html, /Coal &lt;b&gt;/);
    assert.ok(!html.includes('생산자') && !html.includes('공공영역'));
});

test('an open series names its publisher, basis and a failed fetch', () => {
    const html = cardHtml(doc, 'thermal_coal', 'USA');
    assert.match(html, /101[\s\S]*\+1%[\s\S]*수집 실패[\s\S]*기관[\s\S]*공공영역 자료/);
});

test('nothing for another commodity', () => assert.equal(cardHtml(doc, 'gold', null), ''));
