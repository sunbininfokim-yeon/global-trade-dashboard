import { escapeHtml, personLinkHtml } from '../../ui.js';

// The party describes the contest, never the creator's membership.
// Dates refer to publication, not necessarily the day of the statement.
const texas = ['Texas Tribune', '2026-02-06', 'https://www.texastribune.org/2026/02/06/texas-senate-democratic-primary-online-content-creators-influencers-crockett-talarico-allred/'];
const axios = ['Axios 인터뷰', '2026-09-18', 'https://www.axios.com/2026/09/18/hasan-piker-aoc-2028-axios-show'];
export const influenceCases = [
    {
        party: 'GOP', race: '2028 대선', target: '존 매켄티', name: 'John McEntee',
        voices: [['닉 푸엔테스', 'Nick Fuentes', '극우 스트리머']],
        kind: '후계자 호평',
        evidence: '트럼프 1기 백악관 인사국장을 지낸 매켄티가 2015년부터 트럼프를 도왔다며 MAGA의 후계자감으로 거론했다.',
        limit: '방송 발췌본만 확인했다. 정식 지지 선언이나 매켄티의 출마 여부는 이 영상으로 판단할 수 없다.',
        bio: 'https://trumpwhitehouse.archives.gov/wp-content/uploads/2020/06/July-1-2020-Report-FINAL.pdf#page=11',
        source: ['1stclassclips · 발췌 영상', '2026-12-10', 'https://x.com/1stclassclips/status/2130900215309959448'],
    },
    {
        party: 'GOP', race: '2028 대선', target: 'J.D. 밴스', name: 'JD Vance',
        voices: [['에리카 커크', 'Erika Kirk', 'Turning Point USA 대표']],
        kind: '공개 지지 선언',
        evidence: '보수 청년단체 행사인 AmericaFest 개막 연설에서 밴스를 차기 대통령으로 지지한다고 밝혔다.',
        limit: '단체 대표가 일찍 지지한 사례다. 행사 참가자 전체의 선호를 보여주지는 않는다.',
        source: ['CBS News', '2025-12-19', 'https://www.cbsnews.com/news/erika-kirk-endorses-jd-vance-for-president/'],
    },
    {
        party: 'GOP', race: '2026 텍사스 상원 결선 경선', target: '켄 팩스턴', name: 'Ken Paxton',
        voices: [['스티브 배넌', 'Steve Bannon', '팟캐스트 진행자'], ['로라 루머', 'Laura Loomer', '온라인 활동가']],
        kind: '경선 지지',
        evidence: '현직 존 코닌에게 도전한 팩스턴을 두 사람이 지지했다. 코닌 쪽에는 상원 원내대표 존 툰이 있었다.',
        limit: '온라인 논객과 원내 지도부의 선택이 갈린 사례다. 각 지지자가 득표에 미친 효과는 확인되지 않았다.',
        source: ['The New Yorker', '2026-05-26', 'https://www.newyorker.com/news/election-2026/texas-primary-runoffs-live-results'],
    },
    {
        party: 'DEM', race: '2028 대선', target: '알렉산드리아 오카시오코르테스 (AOC)', name: 'Alexandria Ocasio-Cortez',
        voices: [['하산 파이커', 'Hasan Piker', '진보 스트리머']],
        kind: '조건부 유세 의사',
        evidence: 'AOC가 대선에 출마하면 유세를 돕고 싶다고 인터뷰에서 밝혔다.',
        limit: '출마가 전제다. AOC 측이 유세 참여를 확정했다는 의미는 아니다.',
        source: axios,
    },
    {
        party: 'DEM', race: '2026 미시간 상원 경선', target: '압둘 엘사예드', name: 'Abdul El-Sayed',
        voices: [['하산 파이커', 'Hasan Piker', '진보 스트리머']],
        kind: '공동 유세',
        evidence: '파이커는 경선 때 엘사예드와 함께 유세했다.',
        limit: '이후 엘사예드는 파이커의 발언에 선을 긋고 본선 막판에는 함께 유세하지 않겠다고 밝혔다.',
        source: axios,
    },
    {
        party: 'DEM', race: '2026 텍사스 상원 경선', target: '제임스 탈라리코', name: 'James Talarico',
        voices: [['아르망 도말레프스키', 'Armand Domalewski', '정치 팟캐스트 진행자']],
        kind: '온라인 지지',
        evidence: '탈라리코를 지지하는 게시물을 올리고 상대 후보에 대한 비판을 둘러싼 논쟁에 참여했다.',
        limit: '같은 경선에서 부지는 크로켓을 지지했다. 온라인 논객 사이에서도 후보 선택이 갈렸다.',
        source: texas,
    },
    {
        party: 'DEM', race: '2026 텍사스 상원 경선', target: '재스민 크로켓', name: 'Jasmine Crockett',
        voices: [['크리스토퍼 부지', 'Christopher Bouzy', '소셜미디어 논객']],
        kind: '온라인 지지',
        evidence: '크로켓을 지지하며 탈라리코가 본선에서 흑인 유권자의 참여를 이끌 수 있는지 의문을 제기했다.',
        limit: '부지의 선거 전략 평가다. 실제 유권자 선호를 측정한 조사는 아니다.',
        source: texas,
    },
];

export function influenceHtml(party, personSlot) {
    const cases = influenceCases.filter(row => row.party === party);
    if (!cases.length) return '';
    const count = new Set(cases.flatMap(row => row.voices.map(([, name]) => name))).size;
    return `<details class="elections-disclosure" data-usa-influence="${party}">
        <summary>정치 인플루언서 ${count}명 · 주목한 인사 ${cases.length}명</summary>
        <p class="elections-panel-note">2026-12-15 검토 · 양원 공통 자료입니다. 정당은 대상 인물의 선거 기준이며 논객의 당적이나 계파 소속을 뜻하지 않습니다.</p>
        ${cases.map(({ voices, name, target, race, kind, evidence, limit, bio, source: [outlet, date, url] }) =>
            `<details class="elections-disclosure">
                <summary><strong>${voices.map(([ko]) => escapeHtml(ko)).join(' · ')} → ${escapeHtml(target)}</strong><br>
                    <small>${escapeHtml(race)} · ${escapeHtml(kind)}</small></summary>
                ${voices.map(([ko, en, role]) => `<p class="elections-panel-note">${escapeHtml(ko)} (${escapeHtml(en)}) · ${escapeHtml(role)}${personSlot(en)}</p>`).join('')}
                <strong>${escapeHtml(name)}</strong>${personSlot(name)}
                <p>${escapeHtml(evidence)}</p>
                <p class="elections-panel-note">${escapeHtml(limit)}</p>
                ${personLinkHtml(escapeHtml(outlet + ' · ' + date), url)}${bio ? ' · ' + personLinkHtml('백악관 인사 보고서', bio) : ''}
            </details>`).join('')}
    </details>`;
}
