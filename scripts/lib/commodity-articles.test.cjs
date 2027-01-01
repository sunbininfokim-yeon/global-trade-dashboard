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
const doc = (items, events = []) => ({ generated_at: '2026-12-30T00:00:00Z', goods: { coal: ['thermal_coal', 'met_coal'], oil: ['oil', 'light_oils'], gas: ['gas'] }, effects: { decrease: '공급 감소' }, country_names: { WLD: '다른 나라', CHL: '칠레' },
    types: { issue: '수급 이슈', outlook: '전망', status: '현황', price: '시황', other: '기타' }, causes: { trade: '무역 조치' }, stages: { considered: '검토', ended: '해제·종료' }, events, items });
const view = (o) => ({ iso: 'CHL', key: 'coal', kind: null, who: '칠레', what: '석탄', site: null, ...o });
const event = (o) => ({ id: 'e1', name_ko: '수출 금지', stage: 'considered', cause: 'trade', countries: ['CHL'], last: '2026-12-19', effects: [{ where: 'CHL', side: 'supply', dir: 'up' }, { where: 'WLD', side: 'supply', dir: 'down' }], ...o });

test('the pane reads the trade commodities behind a menu, for one country or the world', () => {
    const d = doc([row({}), row({ commodities: ['light_oils'], title: 'Oil row', countries: ['USA'] })]);
    assert.match(A.panelHtml(view({}), d), /수급 이슈<span>1/);
    assert.ok(!A.panelHtml(view({ key: 'oil_gas' }), d).includes('Oil row'));
    assert.match(A.panelHtml(view({ iso: null, key: 'oil_gas' }), d), /Oil row/);
    assert.match(A.panelHtml(view({ iso: 'PER' }), d), /모아 둔 자료가 없습니다/);
});

test('the wider scope adds goods that have no menu, and says which goods each event is about', () => {
    const d = { ...doc([row({}), row({ title: 'Antimony row', commodities: ['antimony'], event: 'e1' }), row({ title: 'Elsewhere', countries: ['PER'] })], [event({ commodities: ['antimony'] })]), commodity_labels: { antimony: '안티모니' } };
    assert.ok(!A.panelHtml(view({}), d).includes('Antimony row'));
    const all = A.panelHtml(view({ all: true }), d);
    assert.ok(all.includes('Antimony row') && !all.includes('Elsewhere'));
    assert.match(all, /칠레 전체 품목 기사[\s\S]*안티모니/);
});

test('this week’s ungrouped news stands above the events, older below', () => {
    const html = A.panelHtml(view({}), doc([row({ event: 'e1' }), row({ title: 'Older loose' }), row({ title: 'Fresh loose', date: '2026-12-29' })], [event({})]));
    assert.match(html, /새로 들어온 기사[\s\S]*Fresh loose[\s\S]*사건별로 묶은 이슈[\s\S]*수출 금지[\s\S]*아직 묶지 않은 기사[\s\S]*Older loose/);
});

test('watched issues stand first, with their recent news or a plain word that there is none', () => {
    const topics = [{ id: 'a', iso3: ['CHL'], name_ko: '광산 파업', why_ko: '이유', commodities: ['thermal_coal'] }, { id: 'b', iso3: ['CHL'], name_ko: '조용한 이슈', why_ko: '이유', commodities: ['thermal_coal'] }, { id: 'c', iso3: ['PER'], name_ko: '남의 이슈', why_ko: '이유', commodities: ['thermal_coal'] }];
    const html = A.panelHtml(view({}), { ...doc([row({ topic: 'a', title: 'Strike row' }), row({ topic: 'a', title: 'Old row', date: '2026-11-01' })]), topics });
    assert.match(html, /챙겨 볼 이슈[\s\S]*광산 파업[\s\S]*1건 · 최근 2026-12-19[\s\S]*Strike row[\s\S]*조용한 이슈[\s\S]*최근 기사 없음[\s\S]*기사·보고서/);
    assert.ok(!html.includes('남의 이슈'));
});

test('an issue weighs what it means to the commodity on screen', () => {
    const w = (coal, oil) => ({ thermal_coal: { w: coal, why: '석탄 근거' }, oil: { w: oil, why: '원유 근거' } });
    const topics = [{ id: 'a', iso3: ['CHL'], name_ko: '이슈 가', why_ko: '', commodities: ['thermal_coal', 'oil'], weights: w(1, 3) }, { id: 'b', iso3: ['CHL'], name_ko: '이슈 나', why_ko: '', commodities: ['thermal_coal', 'oil'], weights: w(3, 1) }];
    const goods = ['thermal_coal', 'oil'];
    const d = { ...doc([row({ topic: 'a', event: 'e1', title: 'A', commodities: goods }), row({ topic: 'b', event: 'e2', title: 'B', commodities: goods }), row({ title: 'Plain fresh', date: '2026-12-30', commodities: goods }), row({ title: 'Core fresh', date: '2026-12-28', topic: 'b', commodities: goods })],
        [event({ id: 'e1', name_ko: '사건 가', topic: 'a', score: 5 }), event({ id: 'e2', name_ko: '사건 나', topic: 'b', score: 5 })]), topics };
    const coal = A.panelHtml(view({}), d), oil = A.panelHtml(view({ key: 'oil' }), d);
    assert.match(coal, /핵심<\/span> <b class="cm-name">이슈 나[\s\S]*석탄 근거[\s\S]*참고<\/span> <b class="cm-name">이슈 가[\s\S]*Core fresh[\s\S]*Plain fresh[\s\S]*사건 나[\s\S]*사건 가/);
    assert.match(oil, /핵심<\/span> <b class="cm-name">이슈 가[\s\S]*사건 가[\s\S]*사건 나/);
});

test('kinds are kept apart; supply events open first and an empty pick falls back', () => {
    const d = doc([row({ type: 'price', title: 'Price row' }), row({ title: 'Issue row', impact: 'tighter' })]);
    const first = A.panelHtml(view({}), d);
    assert.ok(first.includes('Issue row') && !first.includes('Price row'));
    assert.match(first, /↓ 공급 감소/);
    assert.ok(A.panelHtml(view({ type: 'price' }), d).includes('Price row'));
    assert.ok(A.panelHtml(view({ type: 'outlook' }), d).includes('Issue row'));
});

test('one event is one card, coloured for the reader’s side of the market', () => {
    const d = doc([row({ event: 'e1' }), row({ event: 'e1', title: 'Second' }), row({ title: 'Loose' })], [event({ size: '45 firms' })]);
    const home = A.panelHtml(view({}), d);
    assert.equal(home.split('<b class="cm-name">수출 금지').length, 2);
    assert.match(home, /검토[\s\S]*기사 2건/);
    assert.match(home, /cm-edge-increase/);
    assert.match(home, /다른 나라 공급 ↓/);
    assert.match(home, /규모: 45 firms/);
    assert.match(home, /아직 묶지 않은 기사[\s\S]*Loose/);
    assert.match(A.panelHtml(view({ iso: null }), d), /cm-edge-decrease/);
    assert.ok(!A.panelHtml(view({}), doc([row({ event: 'e1' })], [event({ stage: 'ended' })])).includes('cm-edge'));
});

test('a chosen site puts its own articles on top; power stations have their own list', () => {
    const d = doc([row({ type: 'price', commodities: ['gas'], facilities: [{ id: 'f1', name: 'Site', iso3: 'CHL', kind: 'power' }] })]);
    assert.match(A.panelHtml(view({ site: 'f1' }), d), /Site 기사 1건/);
    assert.match(A.panelHtml(view({ site: 'f2' }), d), /연결된 기사를 찾지 못했습니다/);
    assert.match(A.panelHtml(view({ kind: 'power' }), d), /data-ca-site="f1"/);
    assert.ok(!A.panelHtml(view({}), d).includes('data-ca-site'));
});

test('text and links from the data are escaped', () => {
    const html = A.panelHtml(view({}), doc([row({ title: '<img src=x>', url: 'javascript:alert(1)', event: 'e1' })], [event({ name_ko: '<b>x</b>' })]));
    assert.ok(!html.includes('<img') && !html.includes('javascript:') && !html.includes('<b>x'));
});

test('an export control shows its text apart from the news about it', () => {
    const d = doc([row({ id: 'x', kind: 'control', event: 'e1', title: '제목', summary_ko: '조치 본문', agency: '정부 고시' }), row({ event: 'e1', title: 'News' })], [event({})]);
    const html = A.panelHtml(view({}), d);
    assert.match(html, /수출통제 모니터 등재/);
    assert.match(html, /조치 내용[\s\S]*조치 본문[\s\S]*정부 고시/);
    assert.match(html, /기사 1건/);
});
