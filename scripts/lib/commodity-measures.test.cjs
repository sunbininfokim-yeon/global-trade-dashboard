'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const app = path.resolve(__dirname, '../../New for anti');
const doc = JSON.parse(fs.readFileSync(path.join(app, 'public/data/commodity_measures_v1.json'), 'utf8'));
const window = {};
for (const file of ['card-format.js', 'commodity-measures.js']) vm.runInNewContext(fs.readFileSync(path.join(app, file), 'utf8'), { window });
const { cardHtml, newsHtml } = window.CommodityMeasures;

test('country card shows ministry, stated ground and the auxiliary mark', () => {
    const html = cardHtml(doc, 'thermal_coal', 'CHN');
    assert.match(html, /국가광산안전감찰국/);
    assert.match(html, /명분 안전/);
    assert.ok(!html.includes('RKAB'));
    assert.match(cardHtml(doc, 'thermal_coal', 'RUS'), /보조 · 원문 확인 전/);
});

test('reading the original and confirming present force are shown apart', () => {
    const base = doc.measures.find((m) => m.id === 'chn-coal-safety-inspection');
    const draw = (basis, confirmed) => cardHtml({ ...doc, signals: [], agreements: [], measures: [{ ...base, confirmed, last_verified: '2026-12-24', sources: [{ ...base.sources[0], basis }] }] }, 'thermal_coal', 'CHN');
    assert.match(draw('official', true), /공식 확인 2026-12-24/);
    assert.match(draw('official', false), /공식 문서 확인 2026-12-24<\/span> · 현재 효력 미확인/);
    assert.ok(!draw('official', false).includes('원문 확인 전'));
    assert.match(draw('official_unread', false), /보조 · 원문 확인 전<\/span> · 현재 효력 미확인/);
});

test('supply factors are kept apart from government steps', () => {
    const html = cardHtml(doc, 'thermal_coal', 'AUS');
    assert.ok(html.indexOf('공급 변수 · 정부 조치 아님') < html.indexOf('철도·광산 파업'));
    assert.ok(!cardHtml(doc, 'thermal_coal', null).includes('철도·광산 파업'));
});

test('world card groups by country; nothing to say means no card', () => {
    const html = cardHtml(doc, 'nickel', null);
    assert.match(html, /인도네시아/);
    assert.equal(cardHtml(doc, 'no_such_item', null), '');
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

test('company pacts sit apart from government steps and name who left', () => {
    const soy = cardHtml(doc, 'soybeans', null);
    assert.match(soy, /기업 간 협약 · 탈퇴 기업/);
    assert.match(soy, /탈퇴 7곳/);
    assert.match(soy, /2026-01-05[\s\S]*카길/);
    assert.ok(soy.indexOf('생산 조절 조치 · 부처별') < soy.indexOf('기업 간 협약'));
    const copper = cardHtml(doc, 'copper', null);
    assert.ok(copper.indexOf('생산 조절 조치 · 부처별') < copper.indexOf('기업 간 협약'));
    assert.ok(!cardHtml(doc, 'copper', 'CHN').match(/탈퇴 [1-9]/), 'raising output is not leaving');
    assert.equal(cardHtml(doc, 'soybeans', 'USA'), '');
    const silver = cardHtml(doc, 'silver', 'MEX');
    assert.match(silver, /광산 심사 철회/);
    assert.ok(!silver.match(/탈퇴 [1-9]/), 'one mine leaving an audit is not a company leaving');
    for (const a of doc.agreements) assert.ok(!/undefined|null/.test(cardHtml(doc, a.commodities[0], a.iso3s[0])), a.id);
});

test('the key facts read without opening anything', () => {
    const visible = (html) => html.replace(/<details[\s\S]*?<\/details>/g, '');
    const soy = visible(cardHtml(doc, 'soybeans', null));
    for (const name of ['카길', '아마지', '2026-01-05', '날짜 미확인']) assert.ok(soy.includes(name), name);
    const coal = cardHtml(doc, 'thermal_coal', null);
    assert.match(coal, /cm-glance[\s\S]*공급 감소 \d+건/);
    assert.match(coal, /\d+건 더 보기/);
    const chn = visible(cardHtml(doc, 'thermal_coal', 'CHN'));
    assert.match(visible(cardHtml(doc, 'thermal_coal', 'RUS')), /원문 확인 전/);
    assert.match(soy, /원문 확인 전/);
    assert.match(chn, /산시성 류선위/);
    assert.ok(!chn.includes('명분'), 'reasons open on click');
});

test('no commodity menu is left without a card', () => {
    const items = ['light_oils', 'wheat', 'soybeans', 'soybean_meal', 'canola', 'cocoa', 'rubber', 'orange', 'orange_juice', 'biomass'];
    for (const c of items) assert.match(cardHtml({ ...doc, signals: [], agreements: [] }, c, null), /cm-item/, c);
});

test('the right pane keeps the articles behind a measure, coloured by direction', () => {
    const rus = newsHtml(doc, 'thermal_coal', 'RUS');
    assert.match(rus, /cm-edge-deferred[\s\S]*2026-12-02[\s\S]*블라디보스토크 1년, 나홋카 3년 연기/);
    assert.match(rus, /cm-edge-increase[\s\S]{0,260}2026-08-01/, 'a discount pushes supply up');
    assert.match(rus, /cm-edge-decrease[\s\S]{0,260}2026-10-01/, 'the rate rise of the same measure pushes it down');
    assert.equal(newsHtml(doc, 'thermal_coal', 'KOR'), '');
    assert.ok(!/undefined|null/.test(newsHtml(doc, 'thermal_coal', null)));
    const urls = [...rus.matchAll(/href="([^"]+)"/g)].map((m) => m[1]);
    assert.equal(new Set(urls).size, urls.length);
});

test('text and links from the data are escaped', () => {
    const bad = { ...doc, measures: [], signals: [{ iso3: 'CHL', country_ko: '<i>x</i>', commodities: ['copper'], date: '2026-12-19', title: '<img src=x>', url: 'javascript:alert(1)', agency: 'a', lever: 'suspension', grounds: ['safety'], supply_effect: 'decrease' }] };
    const html = cardHtml(bad, 'copper', null);
    assert.ok(!html.includes('<img') && !html.includes('<i>') && !html.includes('javascript:'));
});
