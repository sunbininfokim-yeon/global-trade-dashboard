import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { validateIsraelBoard } from '../data/israel-analysis.js';
import { daysUntil, validateOutlook } from '../data/israel-outlook.js';
import { israelAnalysisHtml } from '../country-explorer/special/israel-analysis.js';

const read = (name) => JSON.parse(readFileSync(new URL(`../../../public/data/${name}`, import.meta.url), 'utf8'));
const board = read('israel_election_analysis_v1.json');
const outlook = board.government_outlook;

test('published outlook leads the screen with the dissolution deadline', () => {
    validateIsraelBoard(board, read('israel_election_analysis_status_v1.json'), '2026-12-30');
    const html = israelAnalysisHtml(board, { today: '2026-12-30' });
    assert.ok(html.indexOf('id="israel-breakup"') < html.indexOf('id="israel-current-government"'));
    assert.match(html, /2027년 5월 10일<\/strong><small>D-131/);
    assert.match(html, /2027년 8월 3일/);
    assert.doesNotMatch(html, /undefined|NaN|\[object/);
});

test('past checkpoints dim and the next one moves forward', () => {
    const html = israelAnalysisHtml(board, { today: '2027-03-07' });
    assert.equal((html.match(/data-past/g) || []).length, 4);
    assert.match(html, /data-next>\s*<time datetime="2027-03-20"/);
    assert.equal(daysUntil('2027-03-06', '2027-03-07'), -1);
});

test('a probability, a missing source or a future review is refused', () => {
    for (const change of [(d) => { d.collapse_probability = 0.5; }, (d) => { d.routes[0].source_ids = ['none']; }, (d) => { d.reviewed_on = '2027-01-01'; }]) {
        const copy = structuredClone(outlook);
        change(copy);
        assert.throws(() => validateOutlook(copy, '2026-12-30'));
    }
});

test('the country summary names the same prime minister as the analysis', () => {
    const country = read('elections_board_v1.json').countries.find((row) => row.iso3 === 'ISR');
    assert.equal(country.head.name_ko, board.government_stability.prime_minister_ko);
    assert.equal(country.executive_live.core[0].name_ko, country.head.name_ko);
    assert.equal(read('election_records/ISR.json').offices[0].incumbent.name_ko, country.head.name_ko);
    assert.equal(read('personnel/ISR.json').prime_minister.name_ko, country.head.name_ko);
    assert.equal(read('personnel/ISR.json').knesset_26.named_on_the_same_page, undefined);
    assert.equal(Object.values(country.legislature_live.summary.by_party_abbr).reduce((a, b) => a + b, 0), 120);
});
