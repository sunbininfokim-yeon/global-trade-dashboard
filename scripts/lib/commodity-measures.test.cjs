'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const app = path.resolve(__dirname, '../../New for anti');
const doc = JSON.parse(fs.readFileSync(path.join(app, 'public/data/commodity_measures_v1.json'), 'utf8'));
const window = {};
vm.runInNewContext(fs.readFileSync(path.join(app, 'commodity-measures.js'), 'utf8'), { window });
const { cardHtml } = window.CommodityMeasures;

test('country card shows ministry, stated ground and the auxiliary mark', () => {
    const html = cardHtml(doc, 'thermal_coal', 'CHN');
    assert.match(html, /국가광산안전감찰국/);
    assert.match(html, /명분 안전/);
    assert.match(html, /보조 · 원문 확인 전/);
    assert.ok(!html.includes('RKAB'));
});

test('supply factors are kept apart from government steps', () => {
    const html = cardHtml(doc, 'thermal_coal', 'AUS');
    assert.ok(html.indexOf('공급 변수 · 정부 조치 아님') < html.indexOf('철도·광산 파업'));
    assert.ok(!cardHtml(doc, 'thermal_coal', null).includes('철도·광산 파업'));
});

test('world card groups by country; nothing to say means no card', () => {
    const html = cardHtml(doc, 'nickel', null);
    assert.match(html, /인도네시아/);
    assert.equal(cardHtml(doc, 'wheat', null), '');
    assert.equal(cardHtml(doc, 'thermal_coal', 'KOR'), '');
});

test('a postponed limit shows as deferred with the dates still ahead', () => {
    const html = cardHtml(doc, 'thermal_coal', 'RUS');
    assert.match(html, /→ 제한 연기/);
    assert.ok(html.indexOf('2028-01-01 · 블라디보스토크') < html.indexOf('2030-01-01 · 나홋카'));
    assert.match(html, /최근 2026-12-02/);
});

test('steel products show the steel measures, scrap does not', () => {
    assert.match(cardHtml(doc, 'steel_hrc', 'CHN'), /조강 생산 감축/);
    assert.equal(cardHtml({ ...doc, signals: [] }, 'steel_scrap', 'CHN'), '');
});

test('every measure draws in its country card', () => {
    for (const m of doc.measures) {
        for (const c of m.commodities) {
            const html = cardHtml(doc, c, m.iso3);
            assert.ok(html.includes(m.name_ko.replace('&', '&amp;')), `${m.id} ${c}`);
            assert.ok(!/undefined|\[object|null/.test(html), m.id);
        }
    }
});

test('text and links from the data are escaped', () => {
    const bad = { ...doc, measures: [], signals: [{ iso3: 'CHL', country_ko: '<i>x</i>', commodities: ['copper'], date: '2026-12-19', title: '<img src=x>', url: 'javascript:alert(1)', agency: 'a', lever: 'suspension', grounds: ['safety'], supply_effect: 'decrease' }] };
    const html = cardHtml(bad, 'copper', null);
    assert.ok(!html.includes('<img') && !html.includes('<i>') && !html.includes('javascript:'));
});
