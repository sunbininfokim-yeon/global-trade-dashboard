import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { usaSections } from '../country-explorer/special/usa.js';
import { districtElectionColor } from '../country-explorer/usa-district-map.js';
import { districtFocusHtml } from '../country-explorer/usa-state-dashboard.js';
import { publishedFederalSeats, publishedRaceOutcome } from '../data/election-overview.js';
import { mountUsaElectionResults, usaElectionResults } from '../country-explorer/special/usa-election-results.js';

const asset = (name) => JSON.parse(readFileSync(new URL(`../../../public/data/${name}.json`, import.meta.url)));
const results = asset('usa_state_executive_results_v1');
const governors = asset('usa_governors_dashboard_v1');
const calls = asset('usa_election_media_calls_v1');
const dec4Cases = {
    "schema": "usa_election_media_calls_v1",
    "cycle": 2026,
    "updated_at": "2026-12-04T09:16:36Z",
    "calls": [
        {
            "race_id": "USA:AK:senate",
            "status": "called",
            "winner": "Mary Peltola",
            "party": "DEM",
            "called_by": [
                "Alaska Public Media"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:13:02Z",
            "recorded_at": "2026-12-04T09:13:02Z",
            "source_url": "https://alaskapublic.org/news/politics/elections/2026-11-17/mary-peltola-wins-u-s-senate-seat-in-alaska/",
            "certification": {
                "source_url": "https://www.elections.alaska.gov/election-results/e/?id=26genr",
                "verified_on": "2026-12-04"
            }
        },
        {
            "race_id": "USA:LA:house:05",
            "status": "runoff",
            "winner": null,
            "party": null,
            "called_by": [
                "루이지애나주 CPRA"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:13:02Z",
            "recorded_at": "2026-12-04T09:13:02Z",
            "source_url": "https://coastal.la.gov/wp-content/uploads/2026/11/26.11.18_Fed-Update.pdf#page=7",
            "runoff_date": "2026-12-12",
            "runoff_candidates": [
                {
                    "name": "Patricia “Pat” Moore",
                    "party": "DEM"
                },
                {
                    "name": "Gabe Firment",
                    "party": "REP"
                }
            ]
        },
        {
            "race_id": "USA:LA:house:06",
            "status": "runoff",
            "winner": null,
            "party": null,
            "called_by": [
                "루이지애나주 CPRA"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:13:02Z",
            "recorded_at": "2026-12-04T09:13:02Z",
            "source_url": "https://coastal.la.gov/wp-content/uploads/2026/11/26.11.18_Fed-Update.pdf#page=7",
            "runoff_date": "2026-12-12",
            "runoff_candidates": [
                {
                    "name": "Chauna Banks",
                    "party": "DEM"
                },
                {
                    "name": "Blake Miguez",
                    "party": "REP"
                }
            ]
        },
        {
            "race_id": "USA:MI:house:04",
            "status": "called",
            "winner": "Sean McCann",
            "party": "DEM",
            "called_by": [
                "Michigan Public"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:16:36Z",
            "recorded_at": "2026-12-04T09:16:36Z",
            "source_url": "https://www.michiganpublic.org/politics-government/2026-11-04/sean-mccann-defeats-incumbent-congressman-bill-huizenga-in-4th-district"
        },
        {
            "race_id": "USA:MN:house:01",
            "status": "called",
            "winner": "Jake Johnson",
            "party": "DEM",
            "called_by": [
                "AP"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:13:02Z",
            "recorded_at": "2026-12-04T09:13:02Z",
            "source_url": "https://apnews.com/article/minnesota-house-recount-finstad-johnson-82cf2d0c9ab5acfe11a800e54cb0e369",
            "next_step": {
                "kind": "certification",
                "date": "2026-12-08",
                "source_url": "https://www.sos.mn.gov/about-the-office/news-room/first-results-from-recount-in-congressional-district-1-now-available/"
            },
            "recount": {
                "source_url": "https://electionresults.sos.mn.gov/Results/Recount/Index?ersElectionId=201&recountId=63&scenario=RecountStatewide",
                "as_of": "2026-12-03",
                "candidates": [
                    {
                        "name": "Jake Johnson",
                        "party": "DEM",
                        "votes": 163154,
                        "pct": 49.58
                    },
                    {
                        "name": "Brad Finstad",
                        "party": "REP",
                        "votes": 162837,
                        "pct": 49.49
                    }
                ],
                "margin_votes": 317
            }
        },
        {
            "race_id": "USA:MS:senate",
            "status": "called",
            "winner": "Scott Colom",
            "party": "DEM",
            "called_by": [
                "CBS News"
            ],
            "called_at": null,
            "call_time_status": "not_reported",
            "verified_at": "2026-12-04T09:13:02Z",
            "recorded_at": "2026-12-04T09:13:02Z",
            "source_url": "https://www.cbsnews.com/news/mississippi-2026-senate-scott-colom-cindy-hyde-smith/",
            "certification": {
                "source_url": "https://www.sos.ms.gov/Content/documents/Elections/results/Statewide%20Recapitulation%20Report2026.pdf#page=9",
                "verified_on": "2026-12-04"
            }
        }
    ]
};

test('the USA results block retains its route and separates the three national contest totals', () => {
    assert.deepEqual(usaSections.at(-1), ['선거 결과', 'race_progress']);
    const html = usaElectionResults(results, governors, calls);
    assert.match(html, /연방상원 · 선거 35석[\s\S]*?민주당 22석[\s\S]*?공화당 13석/);
    assert.match(html, /비선거 65석[\s\S]*?선거 후 전체 100석/);
    const house = publishedFederalSeats(calls, 'house', 435);
    assert.match(html, new RegExp(`연방하원 · 선거 435석[\\s\\S]*?민주당 ${house.DEM}석[\\s\\S]*?공화당 ${house.GOP}석`));
    assert.match(html, /주지사 · 선거 36곳[\s\S]*?민주당 24석[\s\S]*?공화당 12석/);
    assert.match(html, /취임 후 예상 · 50개 주[\s\S]*?민주당 30석[\s\S]*?공화당 20석/);
    assert.equal((html.match(/<option /g) || []).length, 50);
    assert.match(html, /43개 주 · 행정부·위원회 296석 · 승자 확인 296석/);
});

test('Texas results carry the independently elected finance officer and distinguish calls from a count lead', () => {
    const html = usaElectionResults(results, governors, calls);
    assert.match(html, /<option value="TX" selected>/);
    assert.match(html, /주 재정감독관[\s\S]*?Sarah Eckhardt[\s\S]*?Comptroller of Public Accounts[\s\S]*?5,014,496표/);
    assert.match(html, /주 검찰총장[\s\S]*?Nathan Johnson/);
    assert.match(html, /주 위원회·교육기관 9석/);
    assert.match(html, /8 선거구[\s\S]*?Dana Van De Walker[\s\S]*?tpr\.org[\s\S]*?공개 출처 승자 발표/);
    const counting = structuredClone(results);
    counting.states.TX.offices.find((row) => row.name === 'Dana Van De Walker').result_status = 'count_leader';
    const provisional = usaElectionResults(counting, governors, calls);
    assert.match(provisional, /승자 확인 295석/);
    assert.match(provisional, /8 선거구[\s\S]*?Dana Van De Walker[\s\S]*?주정부 개표 선두/);
    assert.match(html, /주 최고법원·형사항소법원 7석/);
    assert.match(html, /국무장관은 주지사가 임명/);
    assert.match(html, /인종·민족 <a[^>]+>라티나<\/a>/);
    assert.match(html, /인종·민족 미확인/);
});

test('state selector renders joint-ticket affiliation and state scope independently of governor party', () => {
    const select = { value: 'AZ', addEventListener(_name, callback) { this.change = callback; } };
    const panel = { innerHTML: '' };
    const root = {
        ownerDocument: { querySelector: () => ({}) },
        querySelector: (selector) => ({
            '[data-usa-results-state-select]': select,
            '[data-usa-results-state-panel]': panel,
        })[selector] || null,
    };
    mountUsaElectionResults(root, results, governors, calls);
    select.change();
    assert.match(panel.innerHTML, /John Giles[\s\S]*?정당 선호 없음[\s\S]*?주지사와 공동 후보/);
    select.value = 'WA';
    select.change();
    assert.match(panel.innerHTML, /2026년 주지사 선거 없음/);
    assert.match(panel.innerHTML, /전국 집계에 이 주의 2026년 주 행정부 선출직 선거가 없습니다/);
});

test('the state executive snapshot carries one sourced record per seat and sourced demographic fields', () => {
    const counts = new Map();
    for (const [state, result] of Object.entries(results.states)) {
        assert.ok(governors.states.some((row) => row.state === state));
        const seats = new Set();
        for (const row of result.offices) {
            const key = [row.office, row.district, row.seat_key].join(':');
            assert.ok(!seats.has(key), `${state} ${key}`);
            seats.add(key);
            assert.ok(results.offices[row.office], `${state} ${row.office}`);
            assert.match(row.result_url, /^https:\/\//);
            if (row.votes !== undefined) {
                assert.ok(Number.isInteger(row.votes));
                assert.match(row.vote_url, /^https:\/\//);
                assert.match(row.vote_as_of, /^2026-\d{2}-\d{2}$/);
            }
            for (const field of [row.profile?.gender, row.profile?.race_ethnicity].filter(Boolean)) {
                assert.ok(field.value);
                assert.match(field.source_url, /^https:\/\//);
            }
            counts.set(row.office, (counts.get(row.office) || 0) + 1);
        }
    }
    assert.equal(counts.get('attorney-general'), 30);
    assert.equal(counts.get('lieutenant-governor'), 31);
    assert.equal(counts.get('secretary-of-state'), 26);
});


test('House and Senate results reconcile with the named contests and keep the runoff separate', () => {
    assert.deepEqual(publishedFederalSeats(dec4Cases, 'house', 4), { DEM: 2, GOP: 0, IND: 0, runoff: 2, pending: 0 });
    assert.deepEqual(publishedFederalSeats(calls, 'senate', 35), { DEM: 22, GOP: 13, IND: 0, runoff: 0, pending: 0 });
    assert.equal(publishedFederalSeats(null, 'house', 435), null);
    const html = usaElectionResults(results, governors, dec4Cases);
    assert.match(html, /결선·인증 일정[\s\S]*?Jake Johnson[\s\S]*?12월 8일 인증 예정[\s\S]*?317표 차/);
    assert.match(html, /href="\/politics\/USA\/LA\?view=finance&amp;district=06"/);
    assert.match(html, /12월 12일 결선[\s\S]*?Chauna Banks[\s\S]*?Blake Miguez/);
});

test('the map and district detail consume the shared result even without a polling board', () => {
    const board = { races: {}, mediaCalls: dec4Cases };
    const now = Date.parse('2026-12-04T12:00Z');
    const color = (id) => districtElectionColor(id, null, board, null, 7, now);
    assert.deepEqual(color('USA:MN:house:01'), [37, 99, 235, 190]);
    assert.deepEqual(color('USA:LA:house:06'), [234, 179, 8, 200]);
    assert.equal(publishedRaceOutcome(board, 'USA:AK:senate')?.status, 'certified');
    assert.equal(publishedRaceOutcome(board, 'USA:MS:senate')?.winner, 'Scott Colom');
    assert.equal(publishedRaceOutcome(board, 'USA:MI:house:04')?.winner, 'Sean McCann');
    const focus = districtFocusHtml({ id: 'MN' }, '01', null, null, board, null, 7, { now });
    assert.match(focus, /Jake Johnson[\s\S]*?주 인증 대기[\s\S]*?317표 차/);
    const runoff = districtFocusHtml({ id: 'LA' }, '06', null, null, board, null, 7, { now });
    assert.match(runoff, /12월 12일 결선[\s\S]*?Chauna Banks[\s\S]*?Blake Miguez/);
    assert.doesNotMatch(runoff, /필요 시 12월 결선/);
});
