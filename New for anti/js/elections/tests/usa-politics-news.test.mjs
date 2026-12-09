import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { applyEopChart, usaExecutive } from '../country-explorer/special/usa-executive.js';
import { filterUsaPolitics, relatedUsaPoliticsHtml, socialAccountHtml } from '../country-explorer/special/usa-politics-news.js';

const entries = [
    { id: 'release', stream: 'policy', group: 'white_house', institutions: ['white_house'], kind: 'briefing',
        people: [], topics: [{ topic: 'religion' }] },
    { id: 'record', stream: 'policy', group: 'congress', institutions: ['congress'], kind: 'congressional_record',
        people: [], topics: [{ topic: 'domestic' }] },
    { id: 'senate-story', stream: 'news', group: 'media', institutions: ['senate', 'congress'], kind: 'news',
        people: [{ id: 'witkoff' }], topics: [{ topic: 'security' }, { topic: 'religion' }] },
    { id: 'house-story', stream: 'news', group: 'media', institutions: ['house', 'congress'], kind: 'analysis',
        people: [], topics: [{ topic: 'domestic' }] },
    { id: 'legacy-speaker', group: 'congress', source_ids: ['speaker'], kind: 'statement',
        people: [], topics: [{ topic: 'domestic' }] },
];

const ids = (filters) => filterUsaPolitics(entries, filters).map(({ id }) => id);

test('major reports are scoped by institution and country using the published data', () => {
    const file = new URL('../../../public/data/usa_politics_news_v1.json', import.meta.url);
    const { items, major_reports } = JSON.parse(readFileSync(file));
    const cbo = filterUsaPolitics(major_reports, { stream: 'reports', institution: 'cbo', topic: 'finance' });
    assert.ok(cbo.some((row) => row.id === 'cbo-budget-economic-outlook-2026'));
    const dodChina = filterUsaPolitics(major_reports, { stream: 'reports', institution: 'defense', country: 'CHN' });
    assert.ok(dodChina.some((row) => row.id === 'dod-china-military-power-2025'));
    assert.deepEqual(filterUsaPolitics(items, { stream: 'reports' }), []);
    for (const chamber of ['house', 'senate']) {
        assert.match(relatedUsaPoliticsHtml(chamber), /data-news-stream="reports"[^>]*data-news-institution="cbo"/s);
    }
});

test('social posts keep the person and institution filters without appearing as policy or news', () => {
    const post = {
        id: 'truth-post', stream: 'social', group: 'social', institutions: ['white_house'],
        people: [{ id: 'trump' }], topics: [{ topic: 'trade' }],
    };
    const find = (stream) => filterUsaPolitics([...entries, post], {
        stream, institution: 'white_house', person: 'trump', topic: 'trade',
    });
    assert.deepEqual(find('social'), [post]);
    assert.deepEqual(find('policy'), []);
    assert.deepEqual(find('news'), []);
    assert.match(socialAccountHtml({ platform: 'truth', handle: 'realDonaldTrump' }), /https:\/\/truthsocial\.com\/@realDonaldTrump/);
    assert.match(socialAccountHtml({ platform: 'x', handle: 'SecWar' }), /https:\/\/x\.com\/SecWar/);
    assert.equal(socialAccountHtml({ platform: 'x', handle: 'example.com/elsewhere' }), '');
});

test('policy and media remain separate when filtering by institution', () => {
    assert.deepEqual(ids({ stream: 'policy', institution: 'white_house' }), ['release']);
    assert.deepEqual(ids({ stream: 'news', institution: 'senate' }), ['senate-story']);
    assert.deepEqual(ids({ stream: 'news', institution: 'house' }), ['house-story']);
    assert.deepEqual(ids({ stream: 'news', institution: 'congress' }), ['senate-story', 'house-story']);
    assert.deepEqual(ids({ stream: 'policy', institution: 'senate' }), ['record']);
    assert.deepEqual(ids({ stream: 'policy', institution: 'house' }), ['record', 'legacy-speaker']);
});

test('religion matches primary and secondary tags in the applicable stream', () => {
    assert.deepEqual(ids({ topic: 'religion', stream: 'policy' }), ['release']);
    assert.deepEqual(ids({ topic: 'religion', stream: 'news', person: 'witkoff' }), ['senate-story']);
    assert.deepEqual(ids({ topic: 'religion', stream: 'news', genre: 'analysis' }), []);
});

test('agency records appear under the executive and retain the exact institution filter', () => {
    const agencies = [
        { id: 'treasury', group: 'agencies', institutions: ['treasury'], kind: 'readout',
            people: [{ id: 'bessent' }], topics: [{ topic: 'finance' }] },
        { id: 'state', group: 'agencies', institutions: ['state_department'], kind: 'official_video',
            people: [{ id: 'rubio' }], topics: [{ topic: 'security' }] },
    ];
    const match = (filter) => filterUsaPolitics([...entries, ...agencies], filter).map(({ id }) => id);
    assert.deepEqual(match({ stream: 'policy', institution: 'white_house' }), ['release', 'treasury', 'state']);
    assert.deepEqual(match({ stream: 'policy', institution: 'treasury', group: 'agencies', person: 'bessent' }), ['treasury']);
    assert.deepEqual(match({ stream: 'policy', institution: 'state_department' }), ['state']);
    assert.deepEqual(match({ stream: 'news', institution: 'state_department' }), []);
});

test('the real executive roster exposes department and EOP institution actions at card level', () => {
    const data = (name) => JSON.parse(readFileSync(new URL(`../../../public/data/${name}.json`, import.meta.url)));
    const board = data('elections_board_v1');
    const directory = data('usa_politics_news_v1').executive_institutions;
    const usa = board.countries.find((row) => row.iso3 === 'USA');
    const chart = data('elections_us_eop_v1');
    applyEopChart(chart);
    const html = usaExecutive(usa);
    const offices = new Set(Object.values(directory).flatMap((row) => row.office_codes || []));
    const portfolios = new Set(Object.values(directory).flatMap((row) => row.cabinet_roles || []));
    for (const { abbr } of [...chart.councils, ...chart.offices]) {
        assert.ok(offices.has(abbr), abbr);
        assert.ok(html.includes(`data-usa-news-office="${abbr}"`), abbr);
    }
    for (const { portfolio_ko, name_en } of usa.executive_live.cabinet) {
        assert.ok(portfolios.has(portfolio_ko), portfolio_ko);
        assert.ok(html.includes(`data-usa-news-portfolio="${portfolio_ko}"`)
            || ['미국무역대표', '관리예산처장'].includes(portfolio_ko), portfolio_ko);
        assert.ok(html.includes(name_en), name_en);
    }
    assert.match(html, /usa-politics-cabinet-grid/);
});
