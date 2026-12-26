import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { usaOpinionPollsHtml, stateOpinionHtml, policyPollsFor, policyPollHtml } from '../country-explorer/special/usa-opinion-polls.js';

const data = JSON.parse(readFileSync(new URL('../../../public/data/usa_opinion_polls_v1.json', import.meta.url)));

test('opinion screen shows approval, states and policy, and says when loading failed', () => {
    const html = usaOpinionPollsHtml(data);
    for (const text of ['대통령 지지도', '분야별 대통령 평가', '주별 대통령 지지도', '법안·정책 여론', '2028년 대선 경선', '순위를 매기지 않습니다', 'CC BY 4.0']) assert.ok(html.includes(text), text);
    assert.doesNotMatch(html, /undefined|NaN|\[object/);
    assert.match(usaOpinionPollsHtml(null), /불러오지 못했습니다/);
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
    assert.deepEqual(policyPollsFor(data, { billId: '119-hr-185' }).map((r) => r.id), ['yougov-epstein2-override']);
    assert.deepEqual(policyPollsFor(data, { billId: '119-hr-99999' }), []);
    assert.deepEqual(policyPollsFor(data, {}), []);
    assert.ok(policyPollsFor(data, { area: 'Health' }).length >= 1);
    const stock = data.policy.find((r) => r.id === 'yougov-stock-trading');
    assert.match(policyPollHtml(stock, data), /관련 쟁점[\s\S]*관련 법안/);
});

test('poll text is escaped', () => {
    const row = { ...data.policy[0], title_ko: '<img src=x onerror=1>', source_url: 'javascript:alert(1)' };
    const html = policyPollHtml(row, data);
    assert.doesNotMatch(html, /<img|javascript:/);
});
