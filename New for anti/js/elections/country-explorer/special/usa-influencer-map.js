import { escapeHtml, personLinkHtml } from '../../ui.js';
import { influenceCases, recentFirst, stanceLabels } from './usa-influencers.js?v=4';
import { influenceFeedHtml } from './usa-politics-news.js?v=usgeo12';

// 사람이 원문을 확인한 날. 이날에서 180일이 지난 발언은 현재 입장처럼 보이지 않게 따로 표시한다.
export const CHECKED = '2026-12-26';
const OLD_AFTER = new Date(Date.parse(CHECKED) - 180 * 864e5).toISOString().slice(0, 10);
const FOR = new Set(['support', 'defend', 'praise', 'recommend', 'conditional']);
const AGAINST = new Set(['oppose', 'critique']);
const side = (stance) => FOR.has(stance) ? 'for' : AGAINST.has(stance) ? 'against' : 'rest';

// 논객과 정치인 한 쌍에는 가장 최근 입장만 남긴다.
export const campMap = (party) => {
    const latest = new Map();
    for (const row of influenceCases.filter((item) => item.party === party && item.race === '2028 대선').sort(recentFirst)) {
        for (const [ko, en] of row.voices) {
            const key = `${row.name}|${en}`;
            if (!latest.has(key)) latest.set(key, { ...row, ko, en, side: side(row.stance), old: row.source[1] < OLD_AFTER });
        }
    }
    const targets = new Map();
    for (const row of latest.values()) targets.set(row.name, [...(targets.get(row.name) || []), row]);
    return [...targets.values()].sort((a, b) => b.length - a.length);
};

const CNN = ['CNN · Yahoo 재게재', '2026-12-21', 'https://www.yahoo.com/news/politics/articles/demoralized-young-conservatives-divided-future-160234525.html'];
const STRAW_SOURCE = ['Fox News', '2026-12-21', 'https://www.foxnews.com/politics/vance-wins-turning-point-usa-americafest-2028-straw-poll-another-name-surges-since-last-year'];
const PRIMARY_GOP = ['Echelon Insights · Washington Free Beacon', '2026-06-09', 'https://freebeacon.com/wp-content/uploads/2026/07/Washington-Free-Beacon-June-2026-Likely-Republican-Primary-Voters-Survey-Topline-EXTERNAL.pdf'];
const EARLY_GOP = ['Jewish Insider', '2026-11-19', 'https://jewishinsider.com/2026/11/gop-2028-combat-antisemitsm-movement-carlson-fuentes-owens/'];
const NEWSWEEK = ['Newsweek', '2026-08-26', 'https://www.newsweek.com/democrats-are-fighting-a-war-over-a-man-most-voters-have-never-heard-of-12366860'];

export const camps = [
    {
        key: 'maga', party: 'GOP', label: 'MAGA·보수', lead: '밴스 우위 속 루비오 추격',
        summary: '이란 전쟁이 편을 가르고 있습니다. 칼슨은 밴스에게 우호적이고, 루머는 밴스를 공격하며 루비오를 감쌉니다. 푸엔테스는 밴스와 루비오를 모두 반대하고 매켄티를 띄웁니다.',
        rising: [
            ['존 매켄티', '전 백악관 인사국장 · 영상 인플루언서', '12월 18일 AmericaFest 황금시간대 연설. 트럼프 운동의 계승자를 자처하며 대선 출마를 준비하고 있다.', CNN],
            ['닉 푸엔테스', '극우 스트리머', '지지자에게 밴스 연설을 방해하라고 해 행사 내내 논란이 됐다.', CNN],
            ['로라 루머', '온라인 활동가', '트럼프와 가까운 전쟁 찬성파. 칼슨을 연일 공격하며 밴스와 루비오의 대리전 한쪽에 섰다.', ['Mother Jones', '2026-12-14', 'https://www.motherjones.com/politics/2026/12/jd-vance-marco-rubio-tucker-carlson-laura-loomer-maga-fighting/']],
            ['터커 칼슨', '정치 방송 진행자', '이란 전쟁을 놓고 백악관과 갈라섰다. 12월 23일 헤그세스 국방장관과 공개 충돌했다.', ['IBTimes', '2026-12-23', 'https://www.ibtimes.com/carlson-accuses-hegseth-iran-escalation-plan-3811231']],
        ],
        straw: {
            title: 'AmericaFest 참가자 모의투표',
            rows: [['JD 밴스', 44, 84], ['마코 루비오', 30, 5], ['론 디샌티스', 9, null], ['존 매켄티', 7, null]],
            note: '30세 미만은 밴스 46%, 루비오 22%였습니다. 65세 이상에서는 루비오가 10%p 앞섰습니다. 행사 참가자만 답해 공화당 유권자 전체를 대표하지 않습니다.',
            source: STRAW_SOURCE,
        },
        audience: [
            {
                title: '공화당 경선 투표 의향층', rows: [['조 로건', 58, 12], ['터커 칼슨', 43, 28], ['벤 샤피로', 41, 18], ['메긴 켈리', 39, 19], ['캔디스 오언스', 31, 25], ['닉 푸엔테스', 18, 15]],
                note: '6월 5~9일 · 1,121명 · 전국 온라인 조사', source: PRIMARY_GOP,
            },
            {
                title: '초기 경선 4개 주 공화당 유권자', rows: [['터커 칼슨', 30, 53], ['캔디스 오언스', 23, 49], ['닉 푸엔테스', 13, 25]],
                note: '11월 · 아이오와·뉴햄프셔·네바다·사우스캐롤라이나. 친이스라엘 단체가 의뢰한 조사입니다. MAGA 자칭 응답자만 보면 푸엔테스는 호감 22%, 비호감 23%였습니다.', source: EARLY_GOP,
            },
        ],
    },
    {
        key: 'left', party: 'DEM', label: '진보·민주', lead: 'AOC 상원행 뒤 후보 공백',
        summary: 'AOC가 12월 8일 대선 대신 상원을 택하면서 진보 논객이 함께 밀 후보가 사라졌습니다. 위거는 카나를 공개 지지했고, 파이커는 AOC의 선택을 아쉬워하며 아직 후보를 정하지 않았습니다.',
        rising: [
            ['제니퍼 웰치', "팟캐스트 'I've Had It' 진행자", '유튜브 구독자 180만 명. 당 지도부를 거세게 비판하며 온건한 2028년 후보에 반대한다. 공개 지지한 대선 후보는 확인하지 못했다.', ['Mediaite · Yahoo 재게재', '2026-12-14', 'https://www.yahoo.com/entertainment/articles/mediaite-most-influential-news-media-165618370.html']],
            ['하산 파이커', '진보 스트리머', '엘사예드의 미시간 상원 경선 승리를 도왔다. 유대인 관련 발언으로 민주당 지도부의 비판을 받았다.', NEWSWEEK],
            ['젱크 위거', 'The Young Turks 진행자', '2028년 후보를 가장 먼저 공개 지지한 진보 논객 중 하나다. 가자 전쟁을 집단학살로 부를 것을 후보 조건으로 내걸었다.', ['POLITICO · Yahoo 재게재', '2026-11-27', 'https://www.yahoo.com/news/politics/articles/cenk-uygur-goes-ro-khanna-000000257.html']],
        ],
        audience: [
            {
                title: '미시간 민주당 경선 투표 의향층', rows: [['하산 파이커', 13, 7]],
                note: 'Data for Progress 조사. 나머지 응답자는 평가할 만큼 알지 못한다고 답했습니다. 4월 Echelon 전국 조사에서는 민주당 성향 유권자 10명 중 6명이 그를 들어본 적 없다고 답했습니다.', source: NEWSWEEK,
            },
        ],
        gap: '위거, 웰치, 팟 세이브 아메리카의 진영 내 호감도 조사는 확인하지 못했습니다.',
    },
];

const sourceHtml = ([label, date, url]) => personLinkHtml(escapeHtml(`${label} · ${date}`), url);
const section = (title, body, note = '') => `<section class="elections-detail-section"><p class="section-title">${escapeHtml(title)}</p>${note ? `<p class="elections-panel-note">${escapeHtml(note)}</p>` : ''}${body}</section>`;

const stanceHtml = (row) => `<li><details class="us-influence-stance is-${row.side}"><summary><b>${escapeHtml(row.ko)}</b> <span>${escapeHtml(row.kind)}</span>
    <small>${escapeHtml(stanceLabels[row.stance])} · ${escapeHtml(row.source[1])}${row.old ? ' <em>이전 발언</em>' : ''}</small></summary>
    <p>${escapeHtml(row.evidence)}</p><p class="elections-panel-note">${escapeHtml(row.limit)}</p>${sourceHtml(row.source)}</details></li>`;
const targetHtml = (rows) => {
    const column = (key, label) => { const list = rows.filter((row) => row.side === key); return list.length ? `<div><p class="us-influence-side is-${key}">${label} ${list.length}</p><ul>${list.map(stanceHtml).join('')}</ul></div>` : ''; };
    return `<article class="us-influence-target" data-influence-map-target="${escapeHtml(rows[0].name)}"><h3>${escapeHtml(rows[0].target)}</h3><div class="us-influence-sides">
        ${column('for', '지지·우호')}${column('against', '반대·비판')}${column('rest', '전망')}</div></article>`;
};
const favorHtml = (poll) => `<div class="us-opinion-item"><p><b>${escapeHtml(poll.title)}</b></p><ul class="us-opinion-issues">${poll.rows.map(([name, good, bad]) => `<li><span>${escapeHtml(name)}</span>
    <span class="us-opinion-bar" role="img" aria-label="호감 ${good}%, 비호감 ${bad}%"><i class="is-for" style="width:${good}%"></i><i class="is-rest" style="width:${100 - good - bad}%"></i><i class="is-against" style="width:${bad}%"></i></span><b>${good} : ${bad}</b></li>`).join('')}</ul>
    <p class="elections-panel-note">${escapeHtml(poll.note)} ${sourceHtml(poll.source)}</p></div>`;
const strawHtml = (straw) => `<table class="us-opinion-table"><thead><tr><th>후보</th><th>2026년</th><th>2025년</th></tr></thead><tbody>${straw.rows.map(([name, now, before]) => `<tr><td>${escapeHtml(name)}</td><td>${now}%</td><td>${before === null ? '–' : `${before}%`}</td></tr>`).join('')}</tbody></table>
    <p class="elections-panel-note">${escapeHtml(straw.note)} ${sourceHtml(straw.source)}</p>`;

const campHtml = (camp) => `<p class="us-influence-summary">${escapeHtml(camp.summary)}</p>
    ${section('2028년 후보별 지지 구도', campMap(camp.party).map(targetHtml).join(''), '같은 논객의 발언은 가장 최근 것만 셉니다. 우호적 평가는 공식 지지와 다르므로 줄마다 유형을 표시했습니다. 날짜는 보도일입니다. 누르면 근거가 열립니다.')}
    ${camp.straw ? section(camp.straw.title, strawHtml(camp.straw)) : ''}
    ${section('요즘 주목받는 인물', camp.rising.map(([name, role, why, source]) => `<div class="us-opinion-item"><p><b>${escapeHtml(name)}</b> <span class="us-opinion-tag">${escapeHtml(role)}</span></p><p>${escapeHtml(why)}</p><p class="elections-panel-note">${sourceHtml(source)}</p></div>`).join(''))}
    ${section('진영 안에서의 호감도', camp.audience.map(favorHtml).join('') + (camp.gap ? `<p class="elections-panel-note">${escapeHtml(camp.gap)}</p>` : ''), '왼쪽이 호감, 오른쪽이 비호감입니다. 조사마다 대상이 달라 숫자를 서로 비교하지 않습니다.')}
    ${section('최근 기사', `<ul class="us-influence-news" data-influence-feed="${camp.key}"><li class="elections-panel-note">기사를 불러오는 중입니다.</li></ul>`, '제목에 이름이 나온 기사를 자동으로 모읍니다. 기사만으로 지지 여부를 바꾸지 않습니다.')}`;

export const influencerMapHtml = () => `<div class="us-opinion us-influence"><div class="us-opinion-tabs" role="tablist" aria-label="진영">${camps.map((camp, i) => `<button type="button" role="tab" id="us-influence-tab-${camp.key}" aria-controls="us-influence-panel-${camp.key}" aria-selected="${i === 0}" tabindex="${i === 0 ? 0 : -1}" data-influence-camp="${camp.key}"><b>${camp.label}</b><span>${camp.lead}</span></button>`).join('')}</div>
    ${camps.map((camp, i) => `<div role="tabpanel" id="us-influence-panel-${camp.key}" aria-labelledby="us-influence-tab-${camp.key}" data-influence-panel="${camp.key}"${i === 0 ? '' : ' hidden'}>${campHtml(camp)}</div>`).join('')}
    <p class="elections-panel-note">발언과 근거는 ${CHECKED}에 원문으로 확인했습니다. 기사 목록만 자동으로 바뀝니다. 과거 선거와 주별 경선 기록은 상원·하원 화면의 계파 아래에 있습니다.</p></div>`;

const VOICES = {
    maga: ['Tucker Carlson', 'Laura Loomer', 'Nick Fuentes', 'Megyn Kelly', 'Candace Owens', 'Steve Bannon', 'Erika Kirk', 'Ben Shapiro', 'John McEntee', 'Laura Ingraham'],
    left: ['Hasan Piker', 'Cenk Uygur', 'Jennifer Welch', 'Brian Tyler Cohen', 'Pod Save America', 'David Pakman', 'Joy Reid', 'Nomiki Konst'],
};
export const mountInfluencerMap = async (slot) => {
    if (!slot) return;
    for (const [id, file] of [['usa-opinion-polls-css', 'usa-opinion-polls.css?v=2'], ['usa-influencer-map-css', 'usa-influencer-map.css?v=1']]) {
        if (document.getElementById(id)) continue;
        const style = document.createElement('link');
        Object.assign(style, { id, rel: 'stylesheet', href: `/js/elections/country-explorer/special/${file}` });
        document.head.append(style);
    }
    const tabs = [...slot.querySelectorAll('[data-influence-camp]')];
    const show = (tab, focus) => {
        tabs.forEach((other) => { const on = other === tab; other.setAttribute('aria-selected', String(on)); other.tabIndex = on ? 0 : -1; });
        slot.querySelectorAll('[data-influence-panel]').forEach((panel) => { panel.hidden = panel.dataset.influencePanel !== tab.dataset.influenceCamp; });
        if (focus) tab.focus();
    };
    tabs.forEach((tab, i) => {
        tab.addEventListener('click', () => show(tab));
        tab.addEventListener('keydown', (event) => {
            if (!['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
            event.preventDefault(); show(tabs[(i + 1) % tabs.length], true);
        });
    });
    for (const list of slot.querySelectorAll('[data-influence-feed]')) {
        const names = VOICES[list.dataset.influenceFeed].map((name) => [name, name]);
        const html = await influenceFeedHtml(names).catch(() => null);
        if (!list.isConnected) return;
        list.innerHTML = html || `<li class="elections-panel-note">${html === null ? '기사를 불러오지 못했습니다.' : '최근 30일 기사 제목에서 이름을 찾지 못했습니다.'}</li>`;
    }
};
