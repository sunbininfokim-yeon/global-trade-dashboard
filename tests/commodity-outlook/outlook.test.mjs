import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import * as o from '../../New for anti/commodity-outlook/outlook.mjs';

const read = (p) => readFileSync(new URL(`../../New for anti/${p}`, import.meta.url), 'utf8');
const hand = JSON.parse(read('public/data/commodity_outlooks_v1.json'));
const auto = JSON.parse(read('public/data/commodity_outlooks_auto_v1.json'));
const crops = JSON.parse(read('public/data/commodity_outlooks_wasde_cmo_v1.json'));
const doc = [auto, crops].reduce(o.withAuto, hand);
const measures = JSON.parse(read('public/data/commodity_measures_v1.json'));
const { items } = JSON.parse(read('public/data/commodity_reports_v1.json'));
const notices = JSON.parse(read('public/data/commodity_policy_news_v1.json')).items;
const st = (patch) => ({ ...o.defaults, ...patch });

test('catalogue is consistent and every commodity key is one the feed tags', () => {
    const keys = doc.sectors.flatMap((s) => s.commodities);
    const known = JSON.parse(read('scripts/commodity_reports/config/commodities.json')).commodities;
    keys.forEach((k) => { assert.ok(doc.commodity_labels[k], k); assert.ok(Object.hasOwn(known, k), k); });
    const ids = doc.reports.map((r) => r.id);
    assert.equal(new Set(ids).size, ids.length);
    doc.reports.forEach((r) => {
        assert.ok(doc.institutions[r.institution] && o.TYPES[r.type], r.id);
        r.commodities.forEach((c) => assert.ok(keys.includes(c), `${r.id} ${c}`));
        assert.match(r.url, /^https:/);
        if (r.match) new RegExp(r.match.title_re);
    });
    doc.forecasts.forEach((f) => {
        assert.ok(ids.includes(f.report) && keys.includes(f.commodity));
        assert.ok([1, 2].includes(f.values.length));
        assert.ok(['official', 'reported'].includes(f.basis));
        assert.match(f.source_url, /^https:/);
        assert.ok(f.values.every((v) => Number.isFinite(v.value)));
    });
});

test('USDA and World Bank figures come only from their machine-read file', () => {
    const own = ['usda-wasde', 'wb-cmo'];
    assert.deepEqual(Object.keys(crops.reports).sort(), own);
    assert.ok(hand.forecasts.every((f) => !own.includes(f.report)));
    own.forEach((id) => assert.ok(crops.forecasts.filter((f) => f.report === id).length >= 10));
    assert.match(o.autoStatus(doc, [auto, crops]), /^자동 반영: 미 에너지정보청 .+호, 세계은행 .+호, 미 농무부 .+호$/);
    assert.match(o.autoStatus(doc, [auto, null]), /불러오지 못했습니다$/);
});

test('EIA figures come only from the machine-read file', () => {
    assert.ok(hand.forecasts.every((f) => f.report !== 'eia-steo'));
    assert.ok(auto.forecasts.length >= 6 && auto.forecasts.every((f) => f.report === 'eia-steo'));
    assert.equal(doc.reports.find((r) => r.id === 'eia-steo').latest.edition, auto.forecasts[0].edition);
    assert.equal(o.withAuto(hand, null), hand);
});

test('a later edition in the feed replaces the kept one and flags old figures', () => {
    const steo = doc.reports.find((r) => r.id === 'eia-steo');
    const next = { source_id: 'us_eia_whats_new', title: { original: 'Short-Term Energy Outlook' }, published_at: '2099-01-12T05:00:00Z', url: 'https://www.eia.gov/outlooks/steo/', commodities: ['oil'] };
    assert.equal(o.latestEdition(steo, []), steo.latest);
    assert.equal(o.latestEdition(steo, [next]).published, '2099-01-12');
    assert.equal(o.latestEdition(steo, [{ ...next, published_at: '2020-01-01' }]), steo.latest);
    assert.match(o.blocksHtml(doc, st({ commodity: 'oil' }), [next], '2026-12-26'), /이전 호 수치/);
    assert.doesNotMatch(o.blocksHtml(doc, st({ commodity: 'oil' }), [], '2026-12-26'), /이전 호 수치/);
});

test('change: percentage for levels, none for balances, growth or missing values', () => {
    const row = (metric_ko, a, b) => ({ metric_ko, values: [{ value: a }, { value: b }] });
    assert.equal(o.change(row('가격', 100, 90)), '−10%');
    assert.equal(o.change(row('정련 구리 과부족', 100, 300)), '');
    assert.equal(o.change(row('수요 증감', -2, 2)), '');
    assert.equal(o.change(row('가격', null, 2)), '');
});

test('overdue release is announced until an edition from that date arrives', () => {
    const only = { ...doc, forecasts: [], reports: doc.reports.filter((r) => r.id === 'eia-steo').map((r) => ({ ...r, next_release: '2027-01-12' })) };
    assert.match(o.blocksHtml(only, st({}), [], '2027-01-20'), /예정일 지남/);
    assert.doesNotMatch(o.blocksHtml(only, st({}), [], '2027-01-01'), /예정일 지남/);
    const wasde = { ...doc, forecasts: [], reports: doc.reports.filter((r) => r.id === 'usda-wasde').map((r) => ({ ...r, next_release: '2027-01-12' })) };
    const issue = { source_id: 'us_usda_wasde', title: { original: 'WASDE (January 2027)' }, published_at: '2027-01-01', published_precision: 'month', url: 'https://x.test/', commodities: ['wheat'] };
    assert.doesNotMatch(o.blocksHtml(wasde, st({ sector: 'grains' }), [issue], '2027-01-20'), /예정일 지남/);
});

test('a series issued per commodity shows the issue for the chosen commodity', () => {
    const fas = doc.reports.find((r) => r.id === 'usda-fas');
    const issue = (name, date) => ({ source_id: 'us_fas_wmt_circulars', title: { original: `${name}: World Markets and Trade` }, published_at: date, url: 'https://x.test/', commodities: [name] });
    assert.match(o.latestEdition(fas, [issue('coffee', '2026-12-16'), issue('cotton', '2026-12-10')], ['cotton']).edition, /cotton/);
});

test('export controls never appear among releases', () => {
    const rows = doc.sectors.flatMap((s) => o.releaseRows(doc, st({ sector: s.id }), items));
    assert.ok(rows.length > 0);
    assert.ok(rows.every((r) => !r.control && o.RELEASE_SOURCES[r.source_id]));
});

test('policy filter: green keeps environment, water and resource grounds only', () => {
    const all = o.policyRows(doc, measures, st({ sector: 'metals' }));
    const green = o.policyRows(doc, measures, st({ sector: 'metals', ground: 'green' }));
    assert.ok(green.length && green.length < all.length);
    assert.ok(green.every((m) => m.grounds.some((g) => ['environment', 'water', 'resource'].includes(g))));
});

test('sanctions and decarbonisation rules are filtered on their own', () => {
    const pick = (patch) => o.policyRows(doc, measures, st(patch));
    ['sanctions', 'decarbon'].forEach((ground) => {
        const rows = pick({ sector: 'energy', ground });
        assert.ok(rows.length > 0 && rows.every((m) => m.theme === ground));
        assert.equal(o.parseState(`?ground=${ground}`, doc).ground, ground);
    });
    assert.ok(pick({ sector: 'energy', ground: 'green' }).every((m) => !m.theme));
    const keys = doc.sectors.flatMap((s) => s.commodities);
    doc.policies.forEach((m) => {
        assert.ok(o.SCOPES[m.theme] && m.commodities.every((c) => keys.includes(c)), m.id);
        assert.match(m.events[0].url, /^https:/);
        assert.ok([...m.events, ...m.upcoming].every((e) => /^\d{4}-\d\d-\d\d$/.test(e.date)), m.id);
    });
});

test('a scheduled step is listed until its date has passed', () => {
    const html = (today) => o.policiesHtml(doc, { measures: [], labels: measures.labels }, st({ commodity: 'gas', ground: 'sanctions' }), today);
    assert.match(html('2026-12-31'), /예정 2027-01-01/);
    assert.doesNotMatch(html('2027-01-02'), /예정 2027-01-01/);
});

test('Russia is covered inside the commodities, not as a sector', () => {
    const about = (commodity) => o.reportRows(doc, st({ commodity })).filter((r) => r.about_ko === '러시아').length;
    ['oil', 'gas', 'thermal_coal', 'nickel', 'wheat'].forEach((c) => assert.ok(about(c) > 0, c));
    assert.equal(doc.sectors.length, 5);
});

test('blocks: every figure and report of a sector is in the block of its commodity', () => {
    doc.sectors.forEach((s) => {
        const rows = o.blocks(doc, st({ sector: s.id }), items);
        const order = s.commodities.filter((c) => rows.some((b) => b.key === c));
        assert.deepEqual(rows.map((b) => b.key), order);
        const figures = rows.flatMap((b) => b.groups.flat());
        assert.equal(figures.length, doc.forecasts.filter((f) => s.commodities.includes(f.commodity)).length);
        const shown = new Set(rows.flatMap((b) => b.reports.map((r) => r.id)));
        assert.deepEqual([...shown].sort(), o.reportRows(doc, st({ sector: s.id }), items).map((r) => r.id).sort());
    });
});

test('metrics come in one order and the reports behind them first', () => {
    const [oil] = o.blocks(doc, st({ commodity: 'oil' }), []);
    const names = oil.groups.map((g) => g[0].metric_ko);
    const at = (re) => names.findIndex((n) => re.test(n));
    assert.ok(at(/가격/) === 0 && at(/수요/) > at(/수출가격/) && at(/생산/) > at(/장기 전망/), names.join());
    const cited = new Set(oil.groups.flat().map((f) => f.report));
    assert.ok(oil.reports.slice(0, cited.size).every((r) => cited.has(r.id)));
});

test('EU and IMO headlines: filed under known policies, no export controls, newest shown on the policy', () => {
    const ids = doc.policies.map((p) => p.id);
    const config = JSON.parse(read('scripts/commodity_outlooks/config/policy_news.json'));
    config.topics.forEach((t) => { assert.ok(t.policy === null || ids.includes(t.policy), t.id); t.commodities.forEach((c) => assert.ok(doc.commodity_labels[c], c)); });
    assert.ok(notices.length > 0 && notices.every((n) => /^https:/.test(n.url) && !/export control|dual-use/i.test(n.title)));
    const later = { ...notices[0], policies: ['eu-cbam'], commodities: ['steel'], theme: 'decarbon', date: '2099-01-01', title: 'later CBAM step', title_ko: null };
    const html = (list) => o.policiesHtml(doc, { measures: [], labels: measures.labels }, st({ commodity: 'steel', ground: 'decarbon' }), '', list);
    assert.match(html([later]), /새 발표[\s\S]*later CBAM step/);
    assert.doesNotMatch(html([{ ...later, date: '2020-01-01' }]), /later CBAM step/);
    assert.equal(o.noticeRows(doc, st({ commodity: 'steel', ground: 'sanctions' }), [later]).length, 0);
});

test('address keeps the selection and ignores unknown values', () => {
    const state = st({ sector: 'metals', commodity: 'copper', institution: 'cochilco', type: 'forecast' });
    assert.deepEqual(o.parseState(o.stateQuery(state), doc), state);
    assert.deepEqual(o.parseState('?commodity=nope&institution=constructor&type=toString', doc), o.defaults);
});

test('markup escapes data and refuses non-http links', () => {
    const bad = [{ source_id: 'cl_cochilco', commodities: ['copper'], title: { original: '<img src=x>' }, url: 'javascript:alert(1)', agency_ko: 'x' }];
    const html = o.releasesHtml(doc, st({ sector: 'metals', commodity: 'copper' }), bad);
    assert.doesNotMatch(html, /<img|javascript:/);
});
