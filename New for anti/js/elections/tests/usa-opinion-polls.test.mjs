import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { usaOpinionPollsHtml, stateOpinionHtml, policyPollsFor, policyPollHtml, policyLinkHtml, OPINION_SECTORS } from '../country-explorer/special/usa-opinion-polls.js';

const data = JSON.parse(readFileSync(new URL('../../../public/data/usa_opinion_polls_v1.json', import.meta.url)));

test('opinion screen splits into six sectors with one visible panel', () => {
    const html = usaOpinionPollsHtml(data);
    assert.deepEqual(OPINION_SECTORS.map(([, label]) => label), ['대통령', '정당·의회', '차기 대선', '주별', '법안·정책', '민심·현안']);
    assert.equal((html.match(/role="tabpanel"/g) || []).length, 6);
    assert.equal((html.match(/data-opinion-panel="[a-z]+" hidden/g) || []).length, 5);
    assert.match(usaOpinionPollsHtml(data, 'party'), /data-opinion-panel="president" hidden/);
    for (const text of ['직무 수행 지지도', '정당 호감도', '주자별 호감도', '2024년 경합주', '법안에 연결된 조사', '가장 중요한 현안', 'CC BY 4.0', 'CC BY-NC-ND 4.0']) assert.ok(html.includes(text), text);
    assert.doesNotMatch(html, /undefined|NaN|\[object/);
    assert.match(usaOpinionPollsHtml(null), /불러오지 못했습니다/);
});

test('polls without free-use permission carry a link and a reason but no figures', () => {
    assert.ok(data.policy_links.length);
    for (const row of data.policy_links) {
        const html = policyLinkHtml(row);
        assert.match(html, /원문에서 보기/); assert.doesNotMatch(html, /\d%/);
    }
    assert.ok(![...data.policy, ...data.national].some((row) => /yougov/i.test(row.pollster + row.source_url)));
});

test('too few pollsters means no average, not a zero', () => {
    const thin = { ...data, metrics: { ...data.metrics, president: { ...data.metrics.president, average: null, trend: [] } } };
    assert.match(usaOpinionPollsHtml(thin), /평균을 내지 않습니다/);
});

test('state card lists polls newest first and stays empty without data', () => {
    assert.match(stateOpinionHtml('NY', data), /Siena University[\s\S]*Marist/);
    assert.equal(stateOpinionHtml('WY', data), '');
});

test('policy polls attach only to linked bills or areas and mark related issues', () => {
    assert.deepEqual(policyPollsFor(data, { billId: '119-hr-1' }).map((r) => r.id), ['kff-obbba-2025-07']);
    assert.deepEqual(policyPollsFor(data, { billId: '119-hr-99999' }), []);
    assert.deepEqual(policyPollsFor(data, {}), []);
    assert.ok(policyPollsFor(data, { area: 'Health' }).length >= 1);
    const stock = data.policy.find((r) => r.id === 'marquette-stock-trading');
    assert.match(policyPollHtml(stock, data), /관련 쟁점[\s\S]*관련 법안/);
});

test('poll text is escaped', () => {
    const row = { ...data.policy[0], title_ko: '<img src=x onerror=1>', source_url: 'javascript:alert(1)' };
    const html = policyPollHtml(row, data);
    assert.doesNotMatch(html, /<img|javascript:/);
});

test('an undecided answer never becomes the front-runner headline', () => {
    const row = { ...data.primaries_2028.GOP[0], answers: [{ name: 'Not sure', pct: 40 }, { name: 'Marco Rubio', pct: 20 }] };
    const html = usaOpinionPollsHtml({ ...data, primaries_2028: { GOP: [row], DEM: [] } });
    assert.match(html, /차기 대선<\/b><span>루비오<\/span>/);
});
