import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { midtermStateHtml } from '../country-explorer/special/usa-midterm-analysis.js';

const asset = (name) => JSON.parse(readFileSync(new URL(`../../../public/data/${name}.json`, import.meta.url)));
const analysis = asset('usa_midterm_analysis_v1');
const rows = Object.values(analysis.states).flatMap((state) => state.races);
const races = new Map(rows.map((row) => [row.race_id, row]));
const find = (region, number) => races.get(`USA:${region}:house:${number}`);

test('state analysis preserves the 50-state voting-seat universe and sourcing', () => {
    assert.equal(Object.keys(analysis.states).length, 50);
    assert.equal(races.size, 506);
    assert.equal(rows.filter((row) => row.office === 'house').length, 435);
    assert.equal(rows.filter((row) => row.office === 'senate').length, 35);
    assert.equal(rows.filter((row) => row.office === 'governor').length, 36);
    assert.equal(Object.values(analysis.states).filter((row) => row.redrawn).length, 9);
    for (const state of Object.values(analysis.states)) {
        const seats = state.races.filter((row) => row.office === 'house').length;
        assert.equal(Object.values(state.house.before).reduce((sum, count) => sum + count, 0), seats);
        assert.equal(Object.values(state.house.won).reduce((sum, count) => sum + count, state.house.pending), seats);
        if (state.redrawn) assert.ok(state.races.every((row) => row.office !== 'house' || !row.prior));
    }
});

test('California comparison uses the original pre-leaner USC release and recorded vote shares', () => {
    for (const [district, toplines] of [['22', [52, 41]], ['48', [48, 40]]]) {
        const row = find('CA', district);
        assert.deepEqual(row.poll.toplines, toplines);
        assert.match(row.poll.source_url, /^https:\/\/dornsife\.usc\.edu\//);
        assert.equal(row.poll.field_end, '2026-10-28');
        assert.ok(Math.abs(row.poll.gap_pp - (row.margin_pp - row.poll.margin_pp)) < .001);
    }
    assert.match(midtermStateHtml(analysis, 'CA'), /선거구 지도 변경/);
    assert.match(midtermStateHtml(analysis, 'CA'), /USC Democracy and Fair Elections Lab/);
    assert.match(midtermStateHtml(analysis, 'CA'), /FEC 슈퍼팩/);
});

test('recounts, unopposed seats and ranked polls preserve their vote denominators', () => {
    const mn = find('MN', '01');
    assert.equal(mn.return.status, 'recount');
    assert.equal(mn.candidates[0].votes - mn.candidates[1].votes, 317);
    assert.equal(mn.margin_pp, 0.09);
    const fl = find('FL', '10');
    assert.equal(fl.uncontested, true);
    assert.equal(fl.candidates.length, 1);
    assert.equal(fl.candidates[0].pct, null);
    assert.equal(races.get('USA:AK:senate').poll_status, 'ranked_choice');
    assert.equal(races.get('USA:AK:senate').poll, null);
});

test('a changed call hides the outdated race comparison and preserves the new shared result', () => {
    const race = find('CA', '22');
    const calls = { calls: [{ race_id: race.race_id, status: 'called', winner: 'Updated winner' }] };
    const panel = midtermStateHtml(analysis, 'CA', calls);
    const markup = panel.slice(panel.indexOf(`data-midterm-race="${race.race_id}`)).split('</details>', 1)[0];
    assert.match(markup, /재집계 필요/);
    assert.doesNotMatch(markup, /당선자 기준 조사 격차|캠프 총수입/);
    assert.doesNotMatch(panel, /순증감/);
});

test('an unchanged Republican call accepts REP from the source and GOP from the analysis', () => {
    const race = find('KY', '02');
    assert.equal(race.winner.party, 'GOP');
    const calls = { calls: [{ race_id: race.race_id, status: 'called', winner: race.winner.name, party: 'REP' }] };
    const panel = midtermStateHtml(analysis, 'KY', calls);
    const markup = panel.slice(panel.indexOf(`data-midterm-race="${race.race_id}"`)).split('</details>', 1)[0];
    assert.match(markup, /득표차/);
    assert.match(markup, /캠프 총수입/);
    assert.doesNotMatch(markup, /재집계 필요/);
    assert.match(panel, /순증감/);
});

test('the Pennsylvania caucus results recognize the official PA-08 incumbent by either name', () => {
    const district = find('PA', '08');
    assert.equal(district.prior.id, 'B001327');
    assert.equal(district.candidates[1].name, 'Rob Bresnahan');
    const groups = analysis.states.PA.factions.house.filter((group) =>
        group.outcomes.some((row) => row.name === district.prior.name));
    assert.ok(groups.length > 0);
    for (const group of groups) {
        assert.equal(group.outcomes.find((row) => row.name === district.prior.name).outcome, 'lost');
    }
});
