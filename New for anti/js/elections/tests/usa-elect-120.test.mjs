import assert from 'node:assert/strict';
import test from 'node:test';
import { usaElect120Html } from '../country-explorer/special/usa-elect-120.js';

const elect = {
    as_of: '2026-12-02', policy_ko: '정책', archival_note_ko: '기록용',
    summary: {
        senate: {
            seats_total: 100, seats_up: 35, majority_threshold: 51,
            status_counts: { certified: 10, ap_call: 25 }, status_labels_ko: { certified: '주 인증', ap_call: 'AP 판정' },
            continuing_not_up: { DEM: 32, GOP: 31, IND: 2 }, composition_reported: { DEM: 54, GOP: 44, IND: 2 },
            composition_certified_only: { DEM: 39, GOP: 34, IND: 2 },
            projected_majority: { party: 'DEM', seats: 54, basis_ko: '보도 기준(AP 판정)', certified: false },
            flips_gained_by_party: { DEM: 9 }, incumbents_defeated_by_party: { GOP: 6 }, unresolved_seats: [],
        },
        house: {
            seats_up: 435, majority_threshold: 218, status_counts: { uncalled: 1 }, status_labels_ko: { uncalled: '미확정' },
            composition_reported: { DEM: 259, GOP: 173 }, composition_certified_only: {},
            projected_majority: { party: 'DEM', seats: 259, basis_ko: '보도 기준(AP 판정)' },
            unresolved_seats: [{ label: 'MN-1', call_status: 'uncalled', leader: { name: 'Jake Johnson', party: 'DEM' }, expected_resolution_date: '2026-12-08' }],
        },
        certification_overdue: [{ state: 'AL' }], certification_reported_unverified: { FL: {} },
    },
    seats: [
        { chamber: 'house', state: 'MN', district: '1', winner_name: null, leader: { name: 'Jake Johnson', party: 'DEM' },
            call_status: 'uncalled', call_status_label_ko: '미확정' },
        { chamber: 'house', state: 'AZ', district: '1', winner_name: 'Amish Shah', party: 'DEM', prior_party: 'GOP', flipped: true,
            call_status: 'ap_call', call_status_label_ko: 'AP 판정', call_source_url: 'https://example.com/call' },
    ],
    delegates: [{ state: 'DC', call_status: 'uncalled', reported_winner: { name: 'Robert C. White Jr.', party: 'DEM' } }],
};

test('120th members-elect block keeps AP calls, leaders and reports distinct from official results', () => {
    const html = usaElect120Html(elect, 'house', '2026-12-10');
    assert.match(html, /2027-01-03 개원 예정/);
    assert.match(html, /AP 판정/);
    assert.doesNotMatch(html, /확정 당선/);
    assert.match(html, /선두 Jake Johnson/);
    assert.match(html, /인증되지 않았다는 뜻은 아닙니다/);
    assert.match(html, /Robert C\. White Jr\. · 민주당<\/strong>\s*<span class="usa-elect-badge is-pending">보도/);
    assert.match(html, /보도 기준\(AP 판정\)/);
    assert.match(html, /2026-12-08 예정이었음 · <em>갱신 지연/);
});

test('senate independents are shown apart from the majority party and the block turns archival after opening day', () => {
    const live = usaElect120Html(elect, 'senate', '2026-12-10');
    assert.match(live, /민주당 54석 \/ 과반 51/);
    assert.match(live, /무소속 2석은 정당 의석과 따로/);
    const archived = usaElect120Html(elect, 'senate', '2027-01-03');
    assert.match(archived, /선거 결과 기록/);
    assert.match(archived, /기록용/);
    assert.equal(usaElect120Html(null, 'house', '2026-12-10'), '');
});
