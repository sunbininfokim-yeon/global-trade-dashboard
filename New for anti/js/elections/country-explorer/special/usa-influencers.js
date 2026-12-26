import { escapeHtml, personLinkHtml } from '../../ui.js';

// The party describes the contest, never the creator's membership.
// Each source dates the publication, except broadcast excerpts labeled 방송일.
const broadcast = (show, date) => [show + ' 방송일 · Media Matters 발췌', date,
    'https://www.mediamatters.org/jd-vance/right-wing-media-figures-set-stage-who-they-want-gop-ticket-2028'];
const vance = { party: 'GOP', race: '2028 대선', target: 'J.D. 밴스', name: 'JD Vance' };
const rubio = { party: 'GOP', race: '2028 대선', target: '마코 루비오', name: 'Marco Rubio' };
const aoc = { party: 'DEM', target: '알렉산드리아 오카시오코르테스 (AOC)', name: 'Alexandria Ocasio-Cortez' };
const talarico = { party: 'DEM', target: '제임스 탈라리코', name: 'James Talarico' };
const fuentes = ['닉 푸엔테스', 'Nick Fuentes', '극우 스트리머'];
const kelly = ['메긴 켈리', 'Megyn Kelly', '방송 진행자'];
const bouzy = ['크리스토퍼 부지', 'Christopher Bouzy', '소셜미디어 논객'];
const texas = ['Texas Tribune', '2026-02-06', 'https://www.texastribune.org/2026/02/06/texas-senate-democratic-primary-online-content-creators-influencers-crockett-talarico-allred/'];
const axios = ['Axios 인터뷰', '2026-09-18', 'https://www.axios.com/2026/09/18/hasan-piker-aoc-2028-axios-show'];
export const influenceCases = [
    {
        party: 'GOP', race: '2028 대선', target: '존 매켄티', name: 'John McEntee',
        voices: [fuentes],
        stance: 'praise', kind: '후계자 호평',
        evidence: '트럼프 1기 백악관 인사국장을 지낸 매켄티가 2015년부터 트럼프를 도왔다며 MAGA의 후계자감으로 거론했다.',
        limit: '방송 발췌본만 확인했다. 정식 지지 선언이나 매켄티의 출마 여부는 이 영상으로 판단할 수 없다.',
        bio: 'https://trumpwhitehouse.archives.gov/wp-content/uploads/2020/06/July-1-2020-Report-FINAL.pdf#page=11',
        source: ['1stclassclips · 발췌 영상', '2026-12-10', 'https://x.com/1stclassclips/status/2130900215309959448'],
    },
    {
        ...vance,
        voices: [['에리카 커크', 'Erika Kirk', 'Turning Point USA 대표']],
        stance: 'support', kind: '공개 지지 선언',
        evidence: '보수 청년단체 행사인 AmericaFest 개막 연설에서 밴스를 차기 대통령으로 지지한다고 밝혔다.',
        limit: '단체 대표가 일찍 지지한 사례다. 행사 참가자 전체의 선호를 보여주지는 않는다.',
        source: ['CBS News', '2025-12-19', 'https://www.cbsnews.com/news/erika-kirk-endorses-jd-vance-for-president/'],
    },
    {
        state: 'TX', party: 'GOP', race: '2026 텍사스 상원 결선 경선', target: '켄 팩스턴', name: 'Ken Paxton',
        voices: [['스티브 배넌', 'Steve Bannon', '팟캐스트 진행자'], ['로라 루머', 'Laura Loomer', '온라인 활동가']],
        stance: 'support', kind: '경선 지지',
        evidence: '현직 존 코닌에게 도전한 팩스턴을 두 사람이 지지했다. 코닌 쪽에는 상원 원내대표 존 툰이 있었다.',
        limit: '온라인 논객과 원내 지도부의 선택이 갈린 사례다. 각 지지자가 득표에 미친 효과는 확인되지 않았다.',
        source: ['The New Yorker', '2026-05-26', 'https://www.newyorker.com/news/election-2026/texas-primary-runoffs-live-results'],
    },
    {
        ...aoc, race: '2028 대선',
        voices: [['하산 파이커', 'Hasan Piker', '진보 스트리머']],
        stance: 'conditional', kind: '조건부 유세 의사',
        evidence: 'AOC가 대선에 출마하면 유세를 돕고 싶다고 인터뷰에서 밝혔다.',
        limit: '9월의 조건부 발언이다. 이후 발표된 뉴욕 상원 선거에 대한 지원으로 해석할 수 없다.',
        source: axios,
    },
    {
        state: 'MI', party: 'DEM', race: '2026 미시간 상원 경선', target: '압둘 엘사예드', name: 'Abdul El-Sayed',
        voices: [['하산 파이커', 'Hasan Piker', '진보 스트리머']],
        stance: 'support', kind: '공동 유세',
        evidence: '파이커는 경선 때 엘사예드와 함께 유세했다.',
        limit: '이후 엘사예드는 파이커의 발언에 선을 긋고 본선 막판에는 함께 유세하지 않겠다고 밝혔다.',
        source: axios,
    },
    {
        state: 'TX', ...talarico, race: '2026 텍사스 상원 경선',
        voices: [['아르망 도말레프스키', 'Armand Domalewski', '정치 팟캐스트 진행자']],
        stance: 'support', kind: '온라인 지지',
        evidence: '탈라리코를 지지하는 게시물을 올리고 상대 후보에 대한 비판을 둘러싼 논쟁에 참여했다.',
        limit: '같은 경선에서 부지는 크로켓을 지지했다. 온라인 논객 사이에서도 후보 선택이 갈렸다.',
        source: texas,
    },
    {
        state: 'TX', party: 'DEM', race: '2026 텍사스 상원 경선', target: '재스민 크로켓', name: 'Jasmine Crockett',
        voices: [bouzy],
        stance: 'support', kind: '온라인 지지',
        evidence: '크로켓을 지지하며 탈라리코가 본선에서 흑인 유권자의 참여를 이끌 수 있는지 의문을 제기했다.',
        limit: '부지의 선거 전략 평가다. 실제 유권자 선호를 측정한 조사는 아니다.',
        source: texas,
    },
    {
        ...vance, voices: [fuentes], stance: 'oppose', kind: '대선 출마 반대',
        evidence: '2028년 선거에 밴스와 루비오 모두 나서지 못하게 해야 한다고 주장했다.',
        limit: '푸엔테스의 정치적 요구다. 법적으로 출마가 제한됐다는 뜻은 아니다.',
        source: broadcast('America First', '2026-11-03'),
    },
    {
        ...vance, voices: [['벤 샤피로', 'Ben Shapiro', '데일리 와이어 진행자']],
        stance: 'forecast', kind: '후보 지명에 회의적',
        evidence: '트럼프의 지지를 얻으면서 동시에 그와 정책적으로 거리를 둬야 하는 딜레마를 짚었다.',
        limit: '경선 전망에 관한 발언이다. 밴스에 대한 지지 철회나 다른 후보 지지로 분류하지 않았다.',
        source: broadcast('Friendly Fire', '2026-11-04'),
    },
    {
        ...vance, voices: [kelly], stance: 'praise', kind: '차기 대통령감 호평',
        evidence: '부통령 관저 행사에서 본 대인관계와 언론 대응을 들어 밴스를 48대 대통령감으로 평가했다.',
        limit: '2025년 당시 인물 평가다. 이후의 경선 지지 선언은 별도 확인이 필요하다.',
        source: ['메긴 켈리 본인 글', '2025-12-16', 'https://www.megynkelly.com/2025/12/16/megyn-kelly-details-christmas-party-with-jd-vance/'],
    },
    {
        ...vance, voices: [['터커 칼슨', 'Tucker Carlson', '정치 방송 진행자']],
        stance: 'praise', kind: '후계자 호평',
        evidence: '트럼프의 정치적 유산을 계승하고 확장할 수 있는 공화당 인물로 밴스를 유일하게 꼽았다.',
        limit: '2025년 3월 인터뷰 당시 평가다. 현재까지 입장이 유지됐다고 단정할 수 없다.',
        source: ['Mediaite · VINCE 인터뷰', '2025-03-19', 'https://www.mediaite.com/media/podcasts/tucker-carlson-says-theres-only-one-person-in-gop-that-can-continue-trump-legacy-in-2028/'],
    },
    {
        ...rubio, voices: [fuentes], stance: 'oppose', kind: '대선 출마 반대',
        evidence: '밴스와 함께 루비오도 차기 대선에서 배제해야 한다고 주장했다.',
        limit: '밴스 항목과 같은 방송의 발언이다. 출마 자격에 대한 공식 판정과는 무관하다.',
        source: broadcast('America First', '2026-11-03'),
    },
    {
        ...rubio, voices: [['래리 엘더', 'Larry Elder', '보수 라디오 진행자']],
        stance: 'forecast', kind: '후보 지명 예상',
        evidence: '히스패닉 유권자에게 다시 다가갈 수 있다는 이유로 밴스보다 루비오의 후보 지명 가능성을 높게 봤다.',
        limit: '진행자의 예측이다. 유권자 조사나 공식 지지 선언으로 집계하지 않는다.',
        source: broadcast('The Larry Elder Show', '2026-11-06'),
    },
    {
        party: 'GOP', race: '2028 대선', target: '론 디샌티스', name: 'Ron DeSantis',
        voices: [kelly], stance: 'critique', kind: '외교 노선 비판',
        evidence: '디샌티스가 네오콘 성향의 외교 노선을 완화하지 않으면 대선 경쟁력이 낮을 것이라고 평가했다.',
        limit: '노선 변경을 전제로 한 비판이다. 출마 자체에 반대한다는 발언과 구분했다.',
        source: broadcast('The Megyn Kelly Show', '2026-11-04'),
    },
    {
        state: 'KY', party: 'GOP', race: '2026 켄터키 하원 4구 경선', target: '토머스 매시', name: 'Thomas Massie',
        voices: [['일론 머스크', 'Elon Musk', '기업인 · X 소유주']],
        stance: 'pledge', kind: '지원 약속 이후',
        evidence: '머스크는 2025년 지원을 약속했다. 이듬해 4월 매시는 더 이상 도움을 기대하지 않는다고 말했다.',
        limit: '4월 27일 보도 시점까지의 경과다. 실제 기부액이나 최종 독립지출 내역은 이 발언으로 확인할 수 없다.',
        source: ['Axios · 매시 인터뷰', '2026-04-27', 'https://www.axios.com/2026/04/27/elon-musk-thomas-massie-gop-primary'],
    },
    {
        party: 'GOP', race: '2024 대선 부통령 후보', target: '토머스 매시', name: 'Thomas Massie',
        voices: [['캔디스 오언스', 'Candace Owens', '보수 팟캐스트 진행자']],
        stance: 'recommend', kind: '러닝메이트 교체 제안',
        evidence: '반전 노선을 이유로 트럼프의 러닝메이트를 밴스에서 매시로 바꾸자고 제안했다.',
        limit: '2024년 대선 당시 제안이다. 2026년 하원 경선이나 2028년 대선 지지로 옮겨 세지 않는다.',
        source: ['Candace 방송 · Media Matters 발췌', '2024-09-16', 'https://www.mediamatters.org/candace-owens/candace-owens-says-donald-trump-should-replace-jd-vance-his-running-mate-rep-thomas'],
    },
    {
        ...talarico, race: '선거 연도 미지정', voices: [['조 로건', 'Joe Rogan', '팟캐스트 진행자']],
        stance: 'recommend', kind: '대선 출마 권유',
        evidence: '탈라리코와 중산층 문제 등을 논의한 뒤 대통령에 출마해 보라고 권했다.',
        limit: '2025년 대담 중 나온 권유다. 텍사스 상원 경선 지지나 특정 대선의 지지 선언과 구분했다.',
        source: ['Texas Tribune', '2025-09-05', 'https://www.texastribune.org/2025/09/05/james-talarico-texas-senate-democrat-2026/'],
    },
    {
        state: 'TX', ...talarico, race: '2026 텍사스 상원 경선', voices: [bouzy],
        stance: 'critique', kind: '본선 경쟁력 비판',
        evidence: '크로켓을 지지한 부지는 탈라리코가 흑인 유권자의 투표 참여를 이끌 수 있을지 의문을 제기했다.',
        limit: '크로켓 항목과 같은 발언이다. 흑인 유권자의 실제 지지율을 보여주는 조사는 아니다.',
        source: texas,
    },
    {
        state: 'TX', party: 'DEM', race: '2026 텍사스 상원 경선', target: '재스민 크로켓', name: 'Jasmine Crockett',
        voices: [['조이 리드', 'Joy Reid', '정치 방송 진행자']],
        stance: 'link', kind: '캠프 지원 링크 게시',
        evidence: '크로켓과의 인터뷰를 공개하면서 방송 설명에 시청자가 선거운동을 지원할 수 있는 캠프 주소를 실었다.',
        limit: '프로그램이 게시한 지원 안내다. 진행자 개인의 기부나 정식 지지 선언 여부는 확인하지 못했다.',
        source: ['The Joy Reid Show', '2025-12-11', 'https://www.joyannreid.com/p/jasmines-running-and-trump-is-crashing'],
    },
    {
        state: 'NC', party: 'DEM', race: '2026 노스캐롤라이나 상원', target: '로이 쿠퍼', name: 'Roy Cooper',
        voices: [['브라이언 타일러 코언', 'Brian Tyler Cohen', '정치 유튜버']],
        stance: 'link', kind: '캠프 지원 링크 게시',
        evidence: '쿠퍼의 상원 출마 발표 인터뷰 영상 설명에 쿠퍼를 지원하는 링크를 함께 게시했다.',
        limit: '지원 안내가 확인되는 사례다. 영상 조회 수를 후원금이나 득표로 환산할 수 없다.',
        source: ['Brian Tyler Cohen · 영상 설명', '2025-07-28', 'https://www.youtube.com/watch?v=sM2Q6oJtwxY'],
    },
    {
        state: 'NY', ...aoc, race: '2028 뉴욕 상원', voices: [['데이비드 팩먼', 'David Pakman', '정치 방송 진행자']],
        stance: 'coverage', kind: '상원 출마 해설',
        evidence: 'AOC의 뉴욕 상원 출마 발표가 민주당 대선 구도에 갖는 의미를 다뤘다.',
        limit: '해설만 확인했다. 상원 선거 지지 선언으로 분류하지 않았다.',
        source: ['David Pakman · 방송 설명', '2026-12-08', 'https://www.youtube.com/watch?v=rVAcKqyfYVU'],
    },
    {
        state: 'NY', ...aoc, race: '2028 대선·뉴욕 상원', voices: [['팟 세이브 아메리카', 'Pod Save America', '정치 팟캐스트']],
        stance: 'coverage', kind: '진로 토론',
        evidence: '슈머가 재출마하지 않겠다고 밝힌 뒤 진행자들이 AOC의 상원과 대선 출마 선택지를 비교했다.',
        limit: '방송 차원의 토론이다. 진행자들에게 동일한 지지 의사를 부여하지 않았다.',
        source: ['Crooked Media · 회차 소개', '2026-12-08', 'https://www.crooked.com/podcast/which-way-aoc/'],
    },
    {
        state: 'CA', party: 'DEM', race: '2026 캘리포니아 주지사 경선', target: '톰 스타이어', name: 'Tom Steyer',
        voices: [['카를로스 에두아르도 에스피나', 'Carlos Eduardo Espina', '스페인어권 영상 제작자']],
        stance: 'paid', kind: '공개 지지 · 캠프 지급 기록',
        evidence: '텍사스에서 활동하는 에스피나는 스타이어를 공개 지지했다. 캘매터스는 캠프가 그에게 10만 달러를 지급했다고 보도했다.',
        limit: '에스피나는 영상 게시 외 업무에 대한 보수라고 설명했다. 영상 한 편당 지급액은 확인되지 않았다.',
        source: ['CalMatters', '2026-05-19', 'https://calmatters.org/politics/2026/05/california-governor-race-influencers/'],
    },
];

const stanceLabels = {
    paid: '캠프 지급 기록', support: '지지·유세', oppose: '반대', critique: '비판', praise: '호평', recommend: '추천',
    forecast: '전망', conditional: '조건부', pledge: '지원 약속', link: '지원 안내', coverage: '해설',
};

const recentFirst = (a, b) => b.source[1].localeCompare(a.source[1]);

function sourceHtml({ source: [label, date, url] }) {
    return personLinkHtml(escapeHtml(label + ' · ' + date), url);
}

function caseHtml(row, personSlot) {
    const { voices, race, kind, evidence, limit, bio, stance } = row;
    return `<div data-stance="${stance}" style="border-top:1px solid #94a3b833;padding:9px 0">
        <strong>${escapeHtml(kind)}</strong> · ${escapeHtml(race)}
        ${voices.map(([ko, en, role]) => `<p class="elections-panel-note">${escapeHtml(ko)} (${escapeHtml(en)}) · ${escapeHtml(role)}${personSlot(en)}</p>`).join('')}
        <p>${escapeHtml(evidence)}</p>
        <p class="elections-panel-note">${escapeHtml(limit)}</p>
        ${sourceHtml(row)}${bio ? ' · ' + personLinkHtml('백악관 인사 보고서', bio) : ''}
        <div class="elections-panel-note" data-influence-news="${influenceCases.indexOf(row)}"></div>
    </div>`;
}

function targetHtml(rows, personSlot) {
    const { name, target } = rows[0];
    // Keep commentary apart from advocacy, including in the collapsed preview.
    const opinions = rows.filter(row => row.stance !== 'coverage');
    const coverage = rows.filter(row => row.stance === 'coverage');
    const summary = (opinions.length ? opinions : coverage).map(row => `<span style="display:block;margin:4px 0">
        <span style="color:#cbd5e1">${stanceLabels[row.stance]}</span> · ${row.voices.map(([ko]) => escapeHtml(ko)).join(' · ')}
        <small> (${row.source[1].slice(0, 4)})</small></span>`).join('');
    return `<details class="elections-disclosure" data-influence-target="${escapeHtml(name)}">
        <summary><strong>${escapeHtml(target)}</strong>${summary}</summary>
        <p>${escapeHtml(name)}${personSlot(name)}</p>
        ${name === aoc.name ? `<p>12월 8일 뉴욕 연방상원 출마 발표 · ${personLinkHtml('AP 보도', 'https://apnews.com/article/0f3eb6e13ac03d44ccf60da3d29a751c')}</p>` : ''}
        ${opinions.map(row => caseHtml(row, personSlot)).join('')}
        ${coverage.length ? `<details class="elections-disclosure">
            <summary>관련 해설 ${coverage.length}건 · 지지 집계 제외</summary>
            ${coverage.map(row => caseHtml(row, personSlot)).join('')}
        </details>` : ''}
    </details>`;
}

function groupTargets(rows) {
    const targets = new Map();
    for (const row of rows) {
        if (!targets.has(row.name)) targets.set(row.name, []);
        targets.get(row.name).push(row);
    }
    return Array.from(targets.values(), records => records.sort(recentFirst));
}

export function influenceHtml(party, personSlot) {
    const rows = influenceCases.filter(row => row.party === party);
    if (!rows.length) return '';
    const targets = groupTargets(rows);
    const voices = new Map();
    for (const row of rows) {
        if (row.stance === 'coverage') continue;
        for (const [ko, en] of row.voices) {
            if (!voices.has(en)) voices.set(en, { ko, records: [] });
            voices.get(en).records.push(row);
        }
    }

    return `<details class="elections-disclosure" data-usa-influence="${party}" style="overflow-wrap:anywhere">
        <summary>정치 인플루언서 ${voices.size}명 · 정치인 ${targets.length}명</summary>
        <p class="elections-panel-note">2026-12-15 검토 · 양원 공통 자료입니다. 정치인의 소속 정당 기준이며 연도는 보도·방송 시점입니다. 해설만 한 인물은 인원에서 제외합니다.</p>
        <p class="elections-panel-note">${party === 'GOP' ? '전국 대선 논쟁과 주별 경선 발언을 함께 봅니다.' : '유세 참여와 캠프 지원 링크 게시, 선거 해설을 구분합니다.'} 발언 카드에는 두 이름이 함께 나온 기사를, 인플루언서 목록에는 논객별 기사를 표시합니다.</p>
        <details class="elections-disclosure">
            <summary>인플루언서별로 보기</summary>
            ${Array.from(voices, ([en, { ko, records }]) => `<div><p><strong>${escapeHtml(ko)}</strong><br>
                ${records.sort(recentFirst).map(row => escapeHtml(row.target + ' · ' + row.kind)).join('<br>')}</p>
                <div class="elections-panel-note" data-influence-voice="${escapeHtml(en)}"></div></div>`).join('')}
        </details>
        <p class="elections-party-card-label">정치인별 발언과 근거</p>
        ${targets.map(records => targetHtml(records, personSlot)).join('')}
    </details>`;
}

export function stateInfluenceHtml(state) {
    const rows = influenceCases.filter(row => row.state === state);
    if (!rows.length) return '';
    const targets = groupTargets(rows);
    return `<details class="elections-disclosure" data-state-influence="${escapeHtml(state)}" style="overflow-wrap:anywhere">
        <summary>이 주의 선거와 인플루언서 · 정치인 ${targets.length}명</summary>
        <p class="elections-panel-note">선거가 열린 지역을 기준으로 모았습니다. 인물별 발언과 캠프의 활동을 펼쳐 보세요.</p>
        ${targets.map(records => targetHtml(records, () => '')).join('')}
    </details>`;
}
