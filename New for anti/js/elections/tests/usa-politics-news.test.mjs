import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { applyEopChart, usaExecutive } from '../country-explorer/special/usa-executive.js';
import { presidentVoiceHtml } from '../country-explorer/special/usa-president-voice.js';
import { xNewsItems, filterUsaPolitics, orderForPerson, politicsInstitution, relatedUsaPoliticsHtml, franceOfficeCards, socialAccountHtml, usaPoliticsItemHtml } from '../country-explorer/special/usa-politics-news.js';
import { usaPoliticsFocusSlot } from '../country-explorer/special/usa-politics-news.js';
import { foreignMeetingMatches, foreignPolicyMatches, regionCountryCodes, relatedForeignPlacesHtml } from '../country-explorer/special/usa-foreign-policy.js';
import { politicsOfficeView } from '../country-explorer/special/politics-office-view.js';

test('interest filters use headline evidence and compose with the news stream', () => {
    const item = (title, stream = 'news') => ({ title, stream });
    const caucusStory = item('Andrew Clyde elected chair of House Freedom Caucus');
    const rows = [
        caucusStory,
        item('State Freedom Caucus in Idaho elects chair'),
        { ...item('Congress debates government funding'), people: [{ id: 'andrew-clyde' }] },
        item('House Freedom Caucus releases statement', 'policy'),
    ];
    assert.deepEqual(filterUsaPolitics(rows, { stream: 'news', focus: 'house-hfc' }), [caucusStory]);
    assert.deepEqual(filterUsaPolitics(rows, { focus: 'toString' }), []);
    assert.match(usaPoliticsFocusSlot('house-hfc'), /data-news-focus="house-hfc"/);
    assert.equal(usaPoliticsFocusSlot('unknown'), '');
});

test('NY Senate and executive contests can find different headlines about the same person', () => {
    const senate = { title: 'Ocasio-Cortez announces 2028 US Senate bid after Schumer’s retirement' };
    const whiteHouse = { title: 'What AOC’s decision means for the 2028 presidential race' };
    const articles = [senate, whiteHouse, { title: 'Schumer urges Congress to pass funding bill' }];
    assert.deepEqual(filterUsaPolitics(articles, { focus: 'ny-senate-2028' }), [senate]);
    assert.deepEqual(filterUsaPolitics(articles, { focus: 'president-2028' }), [whiteHouse]);
});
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

test('the office overlay replaces a cabinet member and speaker by office identity', () => {
    const old = { iso3: 'USA', executive_live: { cabinet: [
        { portfolio_ko: '전쟁장관', name_en: 'Pete Hegseth', name_ko: '피트 헤그세스', party_abbr: 'REP' },
    ] } };
    const officials = { executive_institutions: { defense: { cabinet_roles: ['전쟁장관', '국방장관'] } },
        office_rosters: { us_cabinet: { offices: [{ office_id: 'cabinet:defense', name: 'Alex Morgan',
            portfolio_ko: '국방장관', source_url: 'https://www.whitehouse.gov/administration/cabinet/' }] },
        us_house: { offices: [{ office_id: 'house:speaker', name: 'New Speaker' }] } } };
    const view = politicsOfficeView(old, officials);
    assert.deepEqual(view.executive_live.cabinet.map(({ name_en }) => name_en), ['Alex Morgan']);
    assert.equal(view.executive_live.cabinet[0].party_abbr, undefined);
    assert.equal(view.politics_chamber_leaders.house[0].name, 'New Speaker');
});

test('the UK office cards add a new minister and use the current security adviser', () => {
    const country = { iso3: 'GBR', executive_live: { core: [{ name_en: 'Jonathan Powell' }] } };
    const data = {
        office_rosters: {
            government: { offices: [
                { id: 1267, name: 'Example PM', role: 'Prime Minister' },
                { id: 9999, name: 'Example Minister', role: 'Minister for Regional Delivery' },
            ] },
        },
        people_directory: { 'alex-morgan': {
            name: 'Alex Morgan', label: 'Alex Morgan',
            roles: [{ group: 'advisors', role: '국가안보보좌관' }],
        } },
    };
    const projected = politicsOfficeView(country, data).executive_live;
    assert.deepEqual(projected.core.map(({ name_en }) => name_en), ['Example PM', 'Alex Morgan']);
    assert.equal(projected.cabinet[0].name_en, 'Example Minister');
});

test('the UK briefing opens Powell and Bank of England routes without mixing in the Fed', () => {
    const snapshot = (iso) => JSON.parse(readFileSync(new URL(
        `../../../public/data/${iso}_politics_news_v1.json`, import.meta.url,
    )));
    const uk = snapshot('gbr');
    const us = snapshot('usa');
    assert.equal(politicsInstitution('GBR', 'office_pm'), 'no10');
    assert.equal(politicsInstitution('GBR', 'house'), 'commons');
    assert.equal(politicsInstitution('GBR', 'senate'), 'lords');
    const no10 = filterUsaPolitics(uk.items, { institution: 'no10', stream: 'policy' });
    assert.ok(no10.length);
    assert.ok(no10.every((row) => row.source_ids.includes('no10')));
    assert.equal(politicsInstitution('GBR', 'legislature'), 'parliament');
    assert.equal(politicsInstitution('GBR', 'factions'), 'party_leadership');
    assert.match(relatedUsaPoliticsHtml('government', 'GBR'), /data-news-institution="national_security"/);
    assert.match(relatedUsaPoliticsHtml('government', 'GBR'), /data-news-institution="bank_of_england"/);
    assert.match(relatedUsaPoliticsHtml('parliament', 'GBR'), /data-news-institution="shadow_cabinet"/);
    assert.match(relatedUsaPoliticsHtml('white_house'), /data-news-institution="federal_reserve"/);
    assert.ok(uk.executive_institutions.bank_of_england);
    assert.ok(us.executive_institutions.federal_reserve);
    assert.ok(uk.people_directory['jonathan-powell']);
    assert.ok(!us.people_directory['jonathan-powell'] && !uk.people_directory['jerome-powell']);
});

test('the official shadow roster and non-Powell advisors have individual news filters', () => {
    const { office_rosters, people_directory } = JSON.parse(readFileSync(new URL(
        '../../../public/data/gbr_politics_news_v1.json', import.meta.url,
    )));
    const people = Object.values(people_directory);
    assert.ok(office_rosters.government.offices.length);
    assert.ok(office_rosters.shadow.offices.length);
    for (const office of office_rosters.shadow.offices) {
        assert.ok(people.some((row) => row.names.includes(office.name)
            && row.roles.some((role) => role.group === 'shadow' && role.source_url === office.source_url)));
    }
    assert.ok(people.some((row) => row.roles.some((role) => role.group === 'advisors')));
    assert.ok(people.some((row) => row.roles.some((role) => role.group === 'parties')));
});

test('the UK briefing identifies person evidence from an article body', () => {
    const item = {
        title: 'Iran seeks mediation', url: 'https://example.org/article', publisher: 'Example',
        stream: 'news', kind: 'news', published_at: '2026-12-07T00:00:00Z',
        people: [{ id: 'jonathan-powell', match: 'role', basis: 'article', term: 'uk national security adviser' }],
        topics: [{ topic: 'security', evidence: [] }], institutions: ['national_security'],
    };
    assert.deepEqual(filterUsaPolitics([item], { stream: 'news', person: 'jonathan-powell', topic: 'security' }), [item]);
    const html = usaPoliticsItemHtml(item, { person_labels: { 'jonathan-powell': '조너선 파월' }, topic_labels: {} });
    assert.match(html, /조너선 파월 · 기사 원문 · 직책 uk national security adviser/);
});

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
    assert.match(html, /대통령·부통령·비서실[\s\S]*data-usa-president-voice[\s\S]*대통령 직속 위원회/);
});

test('the president panel shows only the president, translated first, with the original one hover away', () => {
    const html = presidentVoiceHtml({
        posts: [{ person: 'donald-trump', at: '2026-12-25T00:07:33+00:00', text: 'A <b>100%</b> Tariff', ko: '100% 관세', url: 'https://truthsocial.com/@realDonaldTrump/posts/1' },
            { person: 'stephen-miller', at: '2026-12-25T00:00:00+00:00', text: 'Miller post', url: 'https://x.com/StephenM/status/1' }],
        interviews: [{ person: 'donald-trump', kind: 'press', date: '2026-12-24', title: 'Press Gaggle', outlet: 'Roll Call', url: 'javascript:alert(1)' }],
    });
    assert.ok(html.includes('100% 관세') && html.includes('A &lt;b&gt;100%') && html.includes('12-25 09:07'));
    assert.match(html, /<details[^>]*data-usa-president-posts>\s*<summary>트럼프 소셜 게시물 1건/);
    assert.ok(!html.includes('Miller post') && !html.includes('javascript:'));
});

test('France links the president and prime minister cards and keeps gazette, releases and reporting filters distinct', () => {
    assert.equal(politicsInstitution('FRA', 'office_president'), 'elysee');
    assert.equal(politicsInstitution('FRA', 'office_pm'), 'matignon');
    assert.equal(politicsInstitution('FRA', 'house'), 'assembly');
    assert.equal(politicsInstitution('FRA', 'senate'), 'senate');
    assert.match(relatedUsaPoliticsHtml('parliament', 'FRA'), /data-news-institution="assembly"/);
    assert.match(relatedUsaPoliticsHtml('elysee', 'FRA'), /data-news-institution="jorf"/);
    const snapshot = {
        person_groups: { premiership: '총리' },
        office_rosters: { prime_minister: { offices: [{
            person_id: 'example-incumbent', group: 'premiership', name: 'Example Incumbent', role: '총리',
        }] } },
    };
    assert.match(franceOfficeCards(snapshot, 'matignon'), /Example Incumbent/);
    const rows = [
        { id: 'law', stream: 'policy', institutions: ['jorf'], topics: [{ topic: 'finance' }], people: [] },
        { id: 'coverage', stream: 'news', institutions: ['matignon'], topics: [{ topic: 'finance' }],
            people: [{ id: 'example-incumbent' }] },
    ];
    assert.deepEqual(filterUsaPolitics(rows, { stream: 'policy', institution: 'jorf' }).map(({ id }) => id), ['law']);
    assert.deepEqual(filterUsaPolitics(rows, { stream: 'news', person: 'example-incumbent' }).map(({ id }) => id), ['coverage']);
});

test('Fed search matches local labels and keeps official remarks outside the press view', () => {
    const rows = [
        { id: 'fed-statement', title: 'Monetary policy', stream: 'policy', institutions: ['federal_reserve'],
            kind: 'remarks', topics: [], people: [] },
        { id: 'fed-article', title: 'La Réserve fédérale annonce sa décision', stream: 'news',
            institutions: ['federal_reserve'], publisher: 'Le Figaro', kind: 'news', topics: [], people: [],
            press_perspective: 'right', press_source_url: 'https://example.org/publisher-evidence' },
        { id: 'local-bank', title: 'Bank of England decision', stream: 'news', institutions: ['bank_of_england'],
            kind: 'news', topics: [], people: [] },
    ];
    const filters = { stream: 'news', institution: 'federal_reserve', query: '미 연준', perspective: 'right' };
    assert.deepEqual(filterUsaPolitics(rows, filters).map(({ id }) => id), ['fed-article']);
    const data = { person_labels: {}, topic_labels: {} };
    assert.match(usaPoliticsItemHtml(rows[1], data), /Le Figaro · <a[^>]+>보수 성향/);
    assert.doesNotMatch(usaPoliticsItemHtml(rows[0], data), /성향/);
    assert.doesNotMatch(relatedUsaPoliticsHtml('government', 'GBR'), /data-news-preview="news"/);
});

test('headline matches lead and body-only mentions are labelled and listed last', () => {
    const rows = [
        { id: 'body', people: [{ id: 'pm', match: 'mention', basis: 'article', term: 'pm' }] },
        { id: 'head', people: [{ id: 'pm', match: 'mention', basis: 'headline', term: 'pm' }] },
        { id: 'mixed', people: [{ id: 'pm', basis: 'rss' }, { id: 'pm', basis: 'headline' }] },
    ];
    assert.deepEqual(orderForPerson(rows, 'pm').map((row) => row.id), ['head', 'mixed', 'body']);
    assert.deepEqual(orderForPerson(rows, '').map((row) => row.id), ['body', 'head', 'mixed']);
    const html = usaPoliticsItemHtml({ ...rows[0], title: 'Story', url: 'https://example.com/a', publisher: 'P', topics: [] },
        { person_labels: { pm: 'Andy Burnham' }, topic_labels: {} });
    assert.match(html, /usa-politics-weak-match">Andy Burnham · 본문 언급/);
});


test('US place drilldown separates a meeting counterpart from an existing market and route', () => {
    const geography = {
        countries: [{ code: 'TKM', role: 'counterpart' }, { code: 'CHN', role: 'route_or_market' },
            { code: 'RUS', role: 'mentioned' }],
        policy_regions: ['Central Asia', 'Asia'],
        related_regions: [{ region: 'Europe', role: 'route_or_market' }],
    };
    const matches = (kind, value) => foreignPolicyMatches(geography, { kind, value });
    assert.equal(matches('region', 'Central Asia'), true);
    assert.equal(matches('region', 'Europe'), false);
    assert.equal(matches('related-region', 'Europe'), true);
    assert.equal(matches('country', 'CHN'), false);
    assert.equal(matches('related-country', 'CHN'), true);
    assert.equal(matches('country', 'TKM'), true);
    const labels = { countries: { TKM: '투르크메니스탄', CHN: '중국', RUS: '러시아' }, regions: { Europe: '유럽' } };
    const related = relatedForeignPlacesHtml([{ foreign_policy: geography }], labels);
    assert.match(related, /data-foreign-kind="related-region" data-foreign-value="Europe"/);
    assert.match(related, /자료 속 언급/);
    assert.doesNotMatch(related, /투르크메니스탄/);
});

test('US article tags open the foreign policy view while related tags stay collapsed', () => {
    const row = { title: 'Foreign Affairs', topics: [], people: [], url: 'https://example.com',
        foreign_policy: { countries: [{ code: 'TKM', role: 'counterpart' }, { code: 'CHN', role: 'route_or_market' }],
            policy_regions: [], related_regions: [] } };
    const labels = { country: 'USA', topic_labels: {}, person_labels: {},
        foreign_policy_labels: { countries: { TKM: '투르크메니스탄', CHN: '중국' }, regions: {} } };
    const html = usaPoliticsItemHtml(row, labels);
    assert.match(html, /data-election-action="usa-foreign-policy"/);
    assert.match(html, /<details class="usa-politics-news-evidence">\s*<summary>관련 국가·지역<\/summary>/);
    assert.doesNotMatch(usaPoliticsItemHtml(row, { ...labels, country: 'FRA' }), /data-policy-geography/);
});

test('a country selected inside a policy region keeps its region filter', () => {
    const arctic = {
        countries: [{ code: 'CAN', role: 'counterpart' }],
        policy_regions: ['Arctic', 'Northern America'],
    };
    const trade = { ...arctic, policy_regions: ['Northern America'] };
    const selection = { kind: 'country', value: 'CAN', region: 'Arctic' };
    assert.equal(foreignPolicyMatches(arctic, selection), true);
    assert.equal(foreignPolicyMatches(trade, selection), false);
    assert.deepEqual(regionCountryCodes({ region_countries: { Arctic: ['CAN', 'FIN'] } }, 'Arctic', [
        { foreign_policy: arctic },
    ]), ['CAN', 'FIN']);
    assert.deepEqual(regionCountryCodes({ region_countries: { Space: [] } }, 'Space', [
        { foreign_policy: { countries: [{ code: 'ITA', role: 'counterpart' }, { code: 'CAN', role: 'mentioned' }],
            policy_regions: ['Space'] } },
    ]), ['ITA']);
});

test('foreign government meetings follow geographic filters and cancelled meetings leave the panel', () => {
    const meeting = { country: 'SRB', status: 'held', regions: ['Southern Europe', 'Europe'] };
    assert.equal(foreignMeetingMatches(meeting), true);
    assert.equal(foreignMeetingMatches(meeting, { kind: 'country', value: 'SRB', region: 'Southern Europe' }), true);
    assert.equal(foreignMeetingMatches(meeting, { kind: 'country', value: 'SRB', region: 'Central Asia' }), false);
    assert.equal(foreignMeetingMatches(meeting, { kind: 'region', value: 'Western Europe' }), false);
    assert.equal(foreignMeetingMatches({ ...meeting, status: 'cancelled' }), false);
});

test('reports about officials\' X posts join the feed as their own stream', () => {
    const data = { people_directory: { bessent: { names: ['Scott Bessent'] } }, office_rosters: { us_cabinet: { offices: [{ person_id: 'bessent', institutions: ['treasury'] }] } } };
    const article = { title: 'Truce extended', outlet: 'Reuters', date: '2026-12-23', url: 'https://r.example/1' };
    const items = xNewsItems({ stories: [{ id: 's', name: 'Scott Bessent', office: '재무장관', outlets: 5, post: null, articles: [article, { ...article, title: 'Other angle', outlet: 'CNBC' }] },
        { id: 't', name: 'No Roster', office: '차관', outlets: 1, post: null, articles: [article] }] }, data);
    assert.deepEqual(items.map((row) => row.id), ['s-0', 's-1', 't-0']);
    assert.deepEqual(items[0].people, [{ id: 'bessent' }]);
    assert.deepEqual(items[0].institutions, ['treasury']);
    assert.equal(items[0].others, 3);
    assert.equal(items[2].official, 'No Roster · 차관');
    assert.equal(filterUsaPolitics(items, { stream: 'x_news', person: 'bessent' }).length, 2);
    assert.match(usaPoliticsItemHtml(items[0], { person_labels: {}, topic_labels: {} }), /같은 내용 3곳 더 보도/);
});
