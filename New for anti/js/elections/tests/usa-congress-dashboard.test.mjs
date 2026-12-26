import { influenceHeadlines } from '../country-explorer/special/usa-politics-news.js';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { influenceCases, influenceHtml, stateInfluenceHtml } from '../country-explorer/special/usa-influencers.js';
import { usaLegislature } from '../country-explorer/special/usa-legislature.js';
import { usaSections } from '../country-explorer/special/usa.js';

const member = (bioguideId, name, abbr, state, district) => ({
    bioguideId, name, abbr, state, state_abbr: state, district,
});
const country = {
    ui_ready: { congress: {
        summary: { house_by_party: { DEM: 2, GOP: 1 }, house_vacancies: 2, senate_by_party: { GOP: 4, DEM: 1 } },
        house_members: [member('H000001', 'One, House', 'DEM', 'CA', 1),
            member('H000002', 'Two, House', 'DEM', 'TX', 2), member('H000003', 'Three, House', 'GOP', 'TX', 3)],
        senate_members: [member('S000001', 'One, Senator', 'DEM', 'CA', null)],
        floor_leadership: [
            { chamber: 'house', office: 'speaker', name: 'Rep. House One', bioguide_id: 'H000001' },
            { chamber: 'senate', office: 'senate_minority_leader', name: 'Sen. Senator One', bioguide_id: 'S000001' },
        ],
    }},
    us_congress_dashboard: {
        rosters: {
            congress: 119,
            people: { H000001: { name: 'House One', official_url: 'https://official.house.gov/' } },
            chambers: {
                house: { factions: { DEM: [
                    { name_ko: 'Group A', kind: 'public_membership', member_ids: ['H000001', 'H000001', 'S000001'] },
                    { name_ko: 'Group B', kind: 'public_membership', member_ids: ['H000001'] },
                ] } },
                senate: { factions: { DEM: [
                    { name_ko: 'Voting segment', kind: 'voting_profile', member_ids: ['S000001'] },
                ] } },
            },
        },
        agenda: { milestones: [
            { title_ko: '예산기한', chambers: ['house'], date: '2026-12-11', url: 'https://www.govinfo.gov/' },
            { title_ko: '지난 일정', chambers: ['house'], date: '2026-11-20' },
            { title_ko: '상원 일정', chambers: ['senate'], date: '2026-12-01' },
        ] },
    },
};

test('USA political dashboard has separate chambers', () => {
    assert.deepEqual(usaSections.filter(([, id]) => ['senate', 'house'].includes(id)), [['상원', 'senate'], ['하원', 'house']]);
    assert.ok(!usaSections.some(([, id]) => ['legislature', 'factions'].includes(id)));
});

test('House shows both rows, official office links, overlapping factions and unmatched members', () => {
    const html = usaLegislature(country, 'house', { today: '2026-11-26' });
    assert.match(html, /원내 지도부[\s\S]*의석 분포[\s\S]*상임위[\s\S]*공석 · 주요 일정/);
    assert.match(html, /grid-template-columns:minmax\(0,1fr\)/);
    assert.match(html, /민주당<\/h3>[\s\S]*주별 분포[\s\S]*주요 당직자[\s\S]*계파 분류[\s\S]*공화당<\/h3>/);
    assert.match(html, /href="https:\/\/official\.house\.gov\/"[^>]*>House One/);
    assert.match(html, /Group A · 1명[\s\S]*House One[\s\S]*Group B · 1명[\s\S]*House One/);
    assert.match(html, /계파 미확인 · 1명[\s\S]*House Two/);
    assert.match(html, /예산기한/);
    assert.doesNotMatch(html, /상원 일정|지난 일정|Senator One/);
});

test('Senate voting groups do not count as documented affiliations', () => {
    const html = usaLegislature(country, 'senate', { today: '2026-11-26' });
    assert.match(html, /Voting segment · 1명[\s\S]*공개 계파·연대 미확인 · 1명/);
    assert.match(html, /상원 일정/);
    assert.doesNotMatch(html, /Group A|예산기한/);
});

test('both parties show sourced 120th House caucus appointments below their 119th rosters', () => {
    const snapshot = structuredClone(country);
    const rosters = JSON.parse(readFileSync(new URL('../../../public/data/usa_congress_dashboard_v1.json', import.meta.url)));
    snapshot.us_congress_dashboard.rosters = rosters;
    const appointments = rosters.chambers.house.incoming_factions.GOP.flatMap((group) => group.leaders);
    assert.ok(appointments.every((row) => rosters.people[row.bioguide_id] && row.source_url.startsWith('https://')));
    assert.equal(appointments.find((row) => row.bioguide_id === 'M001228')?.district_120, 'UT-03');
    const html = usaLegislature(snapshot, 'house');
    for (const label of ['민주당', '공화당']) {
        const card = html.split(`${label}</h3>`)[1].split('</article>')[0];
        assert.match(card, /계파 분류 · 119대[\s\S]*120대 코커스 인선[\s\S]*전체 회원 명단과 별도/);
    }
    assert.match(html, /의회 진보 코커스 · 지도부 1명 확인/);
    assert.match(html, /뉴민주연대 · 지도부 10명 확인/);
    assert.match(html, /블루독 연대 · 지도부 3명 확인/);
    assert.match(html, /WA-10[^<]*[\s\S]{0,900}Marilyn Strickland/);
    assert.match(html, /WA-08[^<]*[\s\S]{0,900}Kim Schrier/);
    assert.match(html, /href="https:\/\/2026mdmanual\.msa\.maryland\.gov\/[^"]+"[^>]*>Adrian Boafo</);
    assert.match(html, /하원 프리덤 코커스 · 지도부·이사회 2명 확인/);
    assert.match(html, /공화당 연구위원회 · 지도부·작업반 5명 확인/);
    assert.match(html, /서부 지역 코커스 · 지역·정책 연대 지도부 2명 확인/);
    assert.match(html, /UT-03[\s\S]*Celeste Maloy/);
    assert.doesNotMatch(usaLegislature(snapshot, 'senate'), /120대 코커스 인선/);
});

test('Senate official snapshot displays officers, independents and verified meetings within the term', () => {
    const snapshot = structuredClone(country);
    const { congress } = snapshot.ui_ready;
    congress.summary.senate_by_party = { GOP: 53, DEM: 45, IND: 2 };
    congress.senate_members.push(member('S000002', 'Two, Senator', 'IND', 'VT', null));
    congress.standing_committee_cards = { senate: [{
        system_code: 'ssap00', name: 'Appropriations', ranking_member: { bioguide: 'S000001', name: 'One, Senator', role_ko: '간사' },
    }] };
    const { rosters, agenda } = snapshot.us_congress_dashboard;
    rosters.people.S000002 = { name: 'Senator Two', official_url: 'https://official.senate.gov/' };
    rosters.chambers.senate.factions.DEM.push({
        name_ko: 'Named caucus', kind: 'named_cochairs', member_ids: ['S000001'],
    });
    rosters.chambers.senate.current = {
        checked_on: '2026-11-26', ends_before: '2027-01-03', vacancies: 0,
        leadership_url: 'https://www.senate.gov/senators/leadership.htm',
        seats_url: 'https://www.senate.gov/about/parties-leadership/party-division.shtml',
        standing_committee_roles: {
            ssap00: { bioguide_id: 'S000001', role_ko: '부위원장', source_url: 'https://www.appropriations.senate.gov/' },
        },
        independent_caucus: { member_ids: ['S000002'], party_abbr: 'DEM', source_url: 'https://www.senate.gov/' },
        leaders: [{ name: 'Senator Two', bioguide_id: 'S000002', title: '대외협력위원장', party_abbr: 'IND', caucus_party_abbr: 'DEM', featured: true },
          { name: 'Former member', bioguide_id: 'S000003', title: '위원장', party_abbr: 'DEM', featured: true }],
    };
    agenda.milestones.push({ date: '2026-12-01', chambers: ['senate'], kind: 'committee', title_ko: '상원 인준 청문회' });

    const html = usaLegislature(snapshot, 'senate', { today: '2026-11-26' });
    assert.ok(html.includes('의원 공석 · <strong>0석'));
    assert.match(html, /href="https:\/\/official\.senate\.gov\/"[^>]*>Senator Two/);
    assert.ok(html.includes('민주당 의원총회에 참여'));
    assert.ok(html.includes('상원 청문회·위원회 일정 1건'));
    assert.ok(html.includes('Named caucus · 확인 1명'));
    assert.match(html, /Appropriations[\s\S]*부위원장/);
    assert.ok(html.includes('자체 분류'));
    assert.doesNotMatch(html, /Former member/);
    const later = usaLegislature(snapshot, 'senate', { today: '2027-01-03' });
    assert.doesNotMatch(later, /상원 공식 의석·공석 집계|의원총회에 참여|상원 인준 청문회|부위원장/);
});

test('influence cases distinguish campaigning from praise and keep party rosters separate', () => {
    for (const chamber of ['house', 'senate']) {
        const html = usaLegislature(country, chamber);
        const [before, dem, gop, extra] = html.split('data-usa-influence=');
        assert.ok(before);
        assert.equal(extra, undefined);
        assert.match(dem, /^"DEM".*인플루언서 9명 · 정치인 7명/s);
        assert.match(dem, /AOC.*조건부 유세 의사.*엘사예드.*공동 유세/s);
        assert.doesNotMatch(dem, /푸엔테스/);
        assert.match(gop, /^"GOP".*인플루언서 11명 · 정치인 6명/s);
        assert.match(gop, /존 매켄티.*닉 푸엔테스.*후계자 호평.*발췌 영상/s);
        assert.match(gop, /밴스.*에리카 커크.*공개 지지 선언/s);
        assert.match(gop, /data-usa-news-person-name="John McEntee"/);
        assert.match(gop, /href="https:\/\/x.com\/1stclassclips\/status\/2130900215309959448"/);
        assert.doesNotMatch(gop, /파이커/);
    }
});

test('one politician card compares statements without converting forecasts to endorsements', () => {
    const html = influenceHtml('GOP', () => '');
    assert.equal(html.match(/data-influence-target="JD Vance"/g).length, 1);
    const vance = html.split('data-influence-target="JD Vance"')[1].split('</details>')[0];
    assert.match(vance, /전망.*벤 샤피로.*반대.*닉 푸엔테스.*지지·유세.*에리카 커크/s);
    assert.match(vance, /2026-11-04.*2026-11-03.*2025-12-19.*2025-12-16.*2025-03-19/s);
    assert.equal(vance.match(/data-stance="support"/g).length, 1);
    const index = html.split('인플루언서별로 보기')[1].split('</details>')[0];
    assert.match(index, /닉 푸엔테스.*존 매켄티.*밴스.*루비오/s);
    assert.equal(influenceHtml('IND', () => ''), '');
});

test('non-advocacy stays out of influencer totals and AOC presidential comments retain context', () => {
    const html = influenceHtml('DEM', () => '');
    assert.doesNotMatch(html.split('정치인별 발언')[0], /팩먼|팟 세이브/);
    assert.match(html, /뉴욕 연방상원 출마 발표.*조건부 유세 의사.*관련 해설 2건.*팩먼.*팟 세이브/s);
    assert.match(html, /대선 출마 권유.*선거 연도 미지정/s);
    for (const row of influenceCases) {
        const [outlet, date, url] = row.source;
        assert.ok(outlet && row.limit && row.evidence && row.voices.length);
        assert.equal(new URL(url).protocol, 'https:');
        assert.equal(new Date(date).toISOString().slice(0, 10), date);
        assert.ok(date <= '2026-12-26');
        const card = influenceHtml(row.party, () => '');
        assert.ok(card.includes('href="' + url + '"'));
        assert.doesNotMatch(card, /undefined/);
    }
});

test('state panels follow the contest, including cross-state creators and historical recommendations', () => {
    const tx = stateInfluenceHtml('TX');
    assert.match(tx, /Ken Paxton/);
    assert.match(tx, /Jasmine Crockett/);
    assert.match(tx, /James Talarico/);
    assert.doesNotMatch(tx, /Joe Rogan|Tom Steyer|대선 출마 권유/);
    assert.match(stateInfluenceHtml('CA'), /Tom Steyer.*Carlos Eduardo Espina.*10만 달러/s);
    assert.doesNotMatch(stateInfluenceHtml('KY'), /2024|Candace Owens/);
    assert.doesNotMatch(stateInfluenceHtml('NY'), /Hasan Piker/);
    assert.equal(stateInfluenceHtml('ID'), '');
    for (const row of influenceCases) {
        if (row.state) assert.ok(stateInfluenceHtml(row.state).includes(row.source[2]));
    }
});

test('related news requires both full names in one headline and never changes the reviewed stance', () => {
    const row = influenceCases.find(item => item.name === 'Tom Steyer');
    const title = 'Tom Steyer meets Carlos Eduardo Espina';
    const story = { stream: 'news', title, url: 'https://example.org/a' };
    const local = { ...story, title: '톰 스타이어와 카를로스 에두아르도 에스피나', url: 'https://example.org/b' };
    const items = [story, story, local, { ...story, stream: 'policy' },
        { ...story, url: 'javascript:void(0)' },
        { ...story, title: 'Tom Steyer', title_ko: 'Carlos Eduardo Espina', url: 'https://example.org/c' },
        { ...story, title: title + 's', url: 'https://example.org/d' }];
    assert.deepEqual(influenceHeadlines(items, row), [story, local]);
    assert.equal(row.stance, 'paid');
});
