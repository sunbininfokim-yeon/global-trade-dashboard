import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { campMap, camps, influencerMapHtml } from '../country-explorer/special/usa-influencer-map.js';
import { usaSections } from '../country-explorer/special/usa.js';

const find = (party, name, voice) => campMap(party).flat().find((row) => row.name === name && row.en === voice);

test('each voice appears once per contender with its latest statement', () => {
    for (const party of ['GOP', 'DEM']) {
        const keys = campMap(party).flat().map((row) => `${row.name}|${row.en}`);
        assert.equal(new Set(keys).size, keys.length);
        assert.ok(campMap(party).flat().every((row) => row.race === '2028 대선'));
    }
    assert.equal(find('GOP', 'JD Vance', 'Nick Fuentes').source[1], '2026-12-21');
    assert.equal(find('GOP', 'JD Vance', 'Tucker Carlson').source[1], '2026-12-23');
    // 9월에 조건부로 돕겠다던 말보다 상원 선택에 대한 최근 비판이 앞선다.
    assert.equal(find('DEM', 'Alexandria Ocasio-Cortez', 'Hasan Piker').side, 'against');
});

test('praise, forecasts and defenses are not counted as endorsements, and old ones are marked', () => {
    assert.equal(find('GOP', 'JD Vance', 'Tucker Carlson').stance, 'praise');
    assert.equal(find('GOP', 'Marco Rubio', 'Laura Loomer').stance, 'defend');
    assert.equal(find('GOP', 'JD Vance', 'Ben Shapiro').side, 'rest');
    assert.equal(find('GOP', 'JD Vance', 'Erika Kirk').old, true);
    assert.equal(find('DEM', 'Ro Khanna', 'Cenk Uygur').stance, 'support');
    assert.equal(find('DEM', 'Ro Khanna', 'Hasan Piker'), undefined);
});

test('the map renders both camps with sources and valid percentages', () => {
    const html = influencerMapHtml();
    assert.ok(usaSections.some(([, key]) => key === 'influencers'));
    assert.equal((html.match(/role="tabpanel"/g) || []).length, 2);
    assert.match(html, /MAGA·보수.*진보·민주/s);
    assert.doesNotMatch(html, /undefined|NaN|\[object|yougov/i);
    for (const camp of camps) {
        for (const [, , , source] of camp.rising) assert.equal(new URL(source[2]).protocol, 'https:');
        for (const poll of camp.audience) for (const [, good, bad] of poll.rows) assert.ok(good + bad <= 100);
    }
});

test('the news collector follows both camps', () => {
    const config = JSON.parse(readFileSync(new URL('../../../scripts/election_watch/config/usa_politics_news_sources.json', import.meta.url)));
    const query = (id) => config.sources.find((source) => source.id === id).query;
    for (const name of ['Laura Loomer', 'Nick Fuentes', 'John McEntee']) assert.ok(query('us-right-influencer-news').includes(name));
    for (const name of ['Hasan Piker', 'Cenk Uygur', 'Jennifer Welch']) assert.ok(query('us-left-influencer-news').includes(name));
});
