import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { taiwanLegislatureScenario, taiwanLocalRows } from '../data/taiwan-politics.js';
import { taiwanPoliticsHtml, taiwanPoliticsOverview } from '../country-explorer/special/taiwan-politics.js';

const publicData = new URL('../../../public/data/', import.meta.url);
const load = (file) => JSON.parse(readFileSync(new URL(file, publicData)));
const data = load('twn_political_analysis_v1.json');
data.contest = load('elections_contests/twn-2026-local.json');

test('the 22 executive and council records join, and the council counts reconcile to CEC totals', () => {
    const rows = taiwanLocalRows(data);
    assert.equal(rows.length, 22);
    assert.equal(new Set(rows.map(({ district }) => district.id)).size, 22);

    const heads = {};
    const seats = {};
    for (const { council, winner } of rows) {
        assert.equal(Object.values(council.seats).reduce((sum, count) => sum + count, 0), council.total);
        heads[winner.party_abbr] = (heads[winner.party_abbr] || 0) + 1;
        for (const [party, count] of Object.entries(council.seats)) seats[party] = (seats[party] || 0) + count;
    }
    assert.deepEqual(heads, { KMT: 11, DPP: 10, IND: 1 });
    assert.deepEqual(seats, data.local.council_counts);
    assert.equal(Object.values(seats).reduce((sum, count) => sum + count, 0), 919);
});

test('a plurality and aggregated independents are not single-party majorities', () => {
    const rows = taiwanLocalRows(data);
    const get = (id) => rows.find(({ district }) => district.id === id);
    assert.equal(get('65000').winner.party_abbr, 'KMT');
    assert.equal(get('65000').council.seats.DPP, 31);
    assert.equal(get('65000').majority, 35);
    assert.equal(get('65000').majorityParty, undefined);
    assert.equal(get('66000').majority, 33);
    assert.equal(get('66000').majorityParty, undefined);
    assert.equal(get('64000').majorityParty, 'DPP');
    assert.equal(get('09020').majorityParty, undefined);
});

test('three DPP-to-KMT flips produce 57 seats only if the assigned districts hold by-elections', () => {
    const { legislature } = data;
    const winners = { 'chiayi-city': 'KMT', 'changhua-4': 'KMT', 'yunlin-2': 'KMT' };
    assert.deepEqual(taiwanLegislatureScenario(legislature), {
        seats: { KMT: 54, DPP: 51, TPP: 8, OTHER: 0 }, majority: 57,
    });
    assert.deepEqual(taiwanLegislatureScenario(legislature, winners), {
        seats: { KMT: 57, DPP: 48, TPP: 8, OTHER: 0 }, majority: 57,
    });
    assert.deepEqual(taiwanLegislatureScenario(legislature, winners, new Set(['yunlin-2'])), {
        seats: { KMT: 56, DPP: 49, TPP: 8, OTHER: 0 }, majority: 57,
    });
});

test('TPP or other winners and a lost Kinmen seat adjust the right party totals', () => {
    const { seats } = taiwanLegislatureScenario(data.legislature, { 'chiayi-city': 'TPP', kinmen: 'OTHER' });
    assert.deepEqual(seats, { KMT: 53, DPP: 50, TPP: 9, OTHER: 1 });
});

test('the country summary, both comparison rows and the scenario render from the same snapshot', () => {
    assert.match(taiwanPoliticsOverview(data), /국민당 11 · 민진당 10 · 무소속 1/);
    const html = taiwanPoliticsHtml(data);
    assert.match(html, /신베이시/);
    assert.match(html, /타이중시/);
    assert.match(html, /나머지 20개 시·현 보기/);
    assert.match(html, /윈린현 2구 보궐 실시 가정/);
    assert.match(html, /12월 7일 재검표 시작 예정/);
    assert.match(html, /보궐 승리 정당 가정/);
    assert.doesNotMatch(html, /undefined|NaN/);
    assert.match(taiwanPoliticsHtml({ ...data, contest: null }), /단체장 개표 자료를 불러오지 못했습니다/);
});
