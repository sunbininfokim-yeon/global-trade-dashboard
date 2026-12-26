import { escapeHtml } from '../../ui.js';
import { loadUsOpinionPolls } from '../../data/opinion-poll-service.js';

const STATE_KO = { AL: '앨라배마', AK: '알래스카', AZ: '애리조나', AR: '아칸소', CA: '캘리포니아', CO: '콜로라도', CT: '코네티컷', DE: '델라웨어', FL: '플로리다', GA: '조지아', HI: '하와이', ID: '아이다호', IL: '일리노이', IN: '인디애나', IA: '아이오와', KS: '캔자스', KY: '켄터키', LA: '루이지애나', ME: '메인', MD: '메릴랜드', MA: '매사추세츠', MI: '미시간', MN: '미네소타', MS: '미시시피', MO: '미주리', MT: '몬태나', NE: '네브래스카', NV: '네바다', NH: '뉴햄프셔', NJ: '뉴저지', NM: '뉴멕시코', NY: '뉴욕', NC: '노스캐롤라이나', ND: '노스다코타', OH: '오하이오', OK: '오클라호마', OR: '오리건', PA: '펜실베이니아', RI: '로드아일랜드', SC: '사우스캐롤라이나', SD: '사우스다코타', TN: '테네시', TX: '텍사스', UT: '유타', VT: '버몬트', VA: '버지니아', WA: '워싱턴', WV: '웨스트버지니아', WI: '위스콘신', WY: '와이오밍' };
const NAME_KO = { 'JD Vance': 'JD 밴스', 'Marco Rubio': '마코 루비오', 'Ron DeSantis': '론 디샌티스', 'Robert F. Kennedy Jr.': '로버트 F. 케네디 주니어', 'Ted Cruz': '테드 크루즈', 'Tucker Carlson': '터커 칼슨', 'Donald Trump Jr.': '도널드 트럼프 주니어', 'Donald Trump': '도널드 트럼프', 'Nikki Haley': '니키 헤일리', 'Vivek Ramaswamy': '비벡 라마스와미', 'Glenn Youngkin': '글렌 영킨', 'Brian Kemp': '브라이언 켐프', 'Thomas Massie': '토머스 매시', 'Josh Hawley': '조시 홀리', 'Rand Paul': '랜드 폴', 'Kamala Harris': '카멀라 해리스', 'Gavin Newsom': '개빈 뉴섬', 'Pete Buttigieg': '피트 부티지지', 'Jon Ossoff': '존 오소프', 'Mark Kelly': '마크 켈리', 'Cory Booker': '코리 부커', 'Alexandria Ocasio-Cortez': '오카시오코르테스', 'Josh Shapiro': '조시 셔피로', 'Andy Beshear': '앤디 버시어', 'JB Pritzker': 'JB 프리츠커', 'Bernie Sanders': '버니 샌더스', 'Gretchen Whitmer': '그레천 휘트머', 'Wes Moore': '웨스 무어', 'Ruben Gallego': '루벤 가예고', 'Someone else': '다른 사람', Other: '다른 사람', Undecided: '미정', Unsure: '미정', 'Not sure': '미정', "I don't know enough about them yet": '잘 모름', 'Abdul El-Sayed': '압둘 엘사예드', 'Chris Christie': '크리스 크리스티' };
const NOT_A_PERSON = new Set(['미정', '잘 모름', '다른 사람']);
const nameKo = (name) => NAME_KO[name] || name;
const RELATION_KO = { bill: '법안을 직접 물음', provision: '법안의 핵심 조항', issue: '관련 쟁점' };
const DAY = 86400000;

const safeUrl = (url) => { try { const u = new URL(url); return u.protocol === 'https:' ? u.href : ''; } catch { return ''; } };
const link = (label, url) => {
    const href = safeUrl(url);
    return href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)} ↗</a>` : escapeHtml(label);
};
const num = (value) => Number.isFinite(value) ? String(Math.round(value * 10) / 10) : '–';
const net = (row) => { const v = Math.round((row.approve - row.disapprove) * 10) / 10; return `${v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v)}`; };
const period = (row) => row.date_basis === 'reported' ? `${row.end} 보도` : row.start === row.end ? row.end : `${row.start} ~ ${row.end.slice(row.start.slice(0, 4) === row.end.slice(0, 4) ? 5 : 0)}`;
const meta = (row, populations) => [period(row), populations?.[row.population], Number.isFinite(row.n) ? `${row.n.toLocaleString('ko-KR')}명` : ''].filter(Boolean).join(' · ');
const oldNote = (row, asOf, days = 120) => (Date.parse(asOf) - Date.parse(row.end)) / DAY > days ? ' <span class="us-opinion-old">오래된 조사</span>' : '';

const splitBar = (row) => `<div class="us-opinion-bar" role="img" aria-label="지지 ${num(row.approve)}%, 반대 ${num(row.disapprove)}%">
    <i class="is-for" style="width:${Math.min(100, row.approve)}%"></i><i class="is-rest" style="width:${Math.max(0, 100 - row.approve - row.disapprove)}%"></i><i class="is-against" style="width:${Math.min(100, row.disapprove)}%"></i></div>`;

export const answersHtml = (answers, basis) => `<ul class="us-opinion-answers">${answers.map((a) => `<li>
    <span>${escapeHtml(a.label_ko)}</span><span class="us-opinion-track"><i class="is-${['for', 'against', 'dem', 'gop'].includes(a.side) ? a.side : 'rest'}" style="width:${Math.max(0, Math.min(100, a.pct))}%"></i></span><strong>${num(a.pct)}%</strong></li>`).join('')}</ul>${basis === 'by_party' ? '<p class="elections-panel-note">지지층별 찬성률입니다. 서로 더하지 않습니다.</p>' : ''}`;

const trendHtml = (points) => {
    if (!points || points.length < 3) return '';
    const W = 320; const H = 96; const lo = 20; const hi = 75;
    const x = (i) => 6 + i * ((W - 12) / (points.length - 1));
    const y = (v) => H - 6 - ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (H - 12);
    const line = (key) => points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)} ${y(p[key]).toFixed(1)}`).join('');
    const first = points[0]; const last = points[points.length - 1];
    return `<figure class="us-opinion-trend"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${escapeHtml(`${first.date} 지지 ${first.approve}% 반대 ${first.disapprove}%, ${last.date} 지지 ${last.approve}% 반대 ${last.disapprove}%`)}">
        <line x1="0" x2="${W}" y1="${y(50)}" y2="${y(50)}" class="is-mid"/><path d="${line('disapprove')}" class="is-against"/><path d="${line('approve')}" class="is-for"/></svg>
        <figcaption><span>${escapeHtml(first.date.slice(0, 7))}</span><span>점선 50%</span><span>${escapeHtml(last.date.slice(0, 7))}</span></figcaption></figure>`;
};

const pollRows = (rows, populations) => rows.map((row) => `<tr><td>${link(row.pollster, row.source_url)}${row.partisan ? ' <span class="us-opinion-old">정당·후보 의뢰</span>' : ''}<small>${escapeHtml(meta(row, populations))}</small></td>
    <td>${num(row.approve)}%</td><td>${num(row.disapprove)}%</td><td>${net(row)}</td></tr>`).join('');
const pollTable = (rows, populations) => `<table class="us-opinion-table"><thead><tr><th>기관 · 조사 기간</th><th>지지</th><th>반대</th><th>차이</th></tr></thead><tbody>${pollRows(rows, populations)}</tbody></table>`;

const metricHtml = (title, metric, data) => {
    const avg = metric?.average;
    return `<section class="elections-detail-section"><p class="section-title">${escapeHtml(title)}</p>
        ${avg ? `<div class="us-opinion-head"><div><span>지지</span><strong class="is-for">${num(avg.approve)}%</strong></div><div><span>반대</span><strong class="is-against">${num(avg.disapprove)}%</strong></div><div><span>차이</span><strong>${net(avg)}</strong></div></div>
            ${splitBar(avg)}<p class="elections-panel-note">최근 ${avg.window_days}일, ${avg.pollsters}개 기관의 최신 조사 단순 평균 · 지지 범위 ${num(avg.range.approve[0])}~${num(avg.range.approve[1])}%</p>${trendHtml(metric.trend)}`
        : '<p class="elections-panel-note">최근 조사 기관이 적어 평균을 내지 않습니다. 개별 조사만 표시합니다.</p>'}
        ${metric?.polls?.length ? `<details class="elections-disclosure"><summary>개별 조사 ${metric.polls.length}건</summary>${pollTable(metric.polls, data.populations)}</details>` : ''}</section>`;
};

const section = (title, body, note = '') => body ? `<section class="elections-detail-section"><p class="section-title">${escapeHtml(title)}</p>${note ? `<p class="elections-panel-note">${escapeHtml(note)}</p>` : ''}${body}</section>` : '';
const pick = (data, sector, topic) => data.national.filter((row) => row.sector === sector && row.topic === topic);
const sourceLine = (row, data) => `<p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p>`;
const questionHtml = (row, data, titled = true) => `<div class="us-opinion-item">${titled ? `<p><b>${escapeHtml(row.label_ko)}</b></p>` : ''}${answersHtml(row.answers)}${sourceLine(row, data)}</div>`;
const PARTY = { DEM: ['민주당', 'is-dem'], GOP: ['공화당', 'is-gop'] };
const partyMark = (party) => PARTY[party] ? `<span class="us-opinion-party ${PARTY[party][1]}">${PARTY[party][0]}</span>` : '';

// 같은 기관이 같은 때 물은 줄끼리 묶는다. 기관이 다르면 대상과 문항이 달라 한 표에 섞지 않는다.
const byRelease = (rows) => [...rows.reduce((map, row) => {
    const key = `${row.pollster}|${row.end}`;
    return map.set(key, [...(map.get(key) || []), row]);
}, new Map()).values()];
const splitRows = (rows, data, showParty = false) => byRelease(rows).map((group) => `<div class="us-opinion-item"><ul class="us-opinion-issues">${group.map((row) => {
    const pair = { approve: row.answers[0].pct, disapprove: row.answers[1].pct };
    return `<li><span>${showParty ? partyMark(row.party) : ''}${escapeHtml(row.label_ko)}</span>${splitBar(pair)}<b>${num(pair.approve)} : ${num(pair.disapprove)}</b></li>`;
}).join('')}</ul>${sourceLine(group[0], data)}</div>`).join('');

const contendersHtml = (data) => {
    const rows = pick(data, 'next', 'contender_favorability');
    if (!rows.length) return '';
    const table = (party) => {
        const list = rows.filter((row) => row.party === party).sort((a, b) => b.answers[0].pct - a.answers[0].pct);
        return list.length ? `<div><p class="elections-section-heading">${partyMark(party)}</p><table class="us-opinion-table"><thead><tr><th>인물</th><th>호감</th><th>비호감</th><th>인지도</th></tr></thead><tbody>${list.map((row) => `<tr><td title="${escapeHtml(row.name)}">${escapeHtml(row.label_ko)}</td><td>${num(row.answers[0].pct)}%</td><td>${num(row.answers[1].pct)}%</td><td>${num(row.known_pct)}%</td></tr>`).join('')}</tbody></table></div>` : '';
    };
    return section('주자별 호감도', `<div class="us-opinion-two">${table('GOP')}${table('DEM')}</div>${sourceLine(rows[0], data)}`, '인지도는 호감이든 비호감이든 의견을 밝힌 사람의 비율입니다. 출마를 선언하지 않은 인물도 있습니다.');
};

const primaryHtml = (data) => {
    const block = (party, label) => {
        const rows = data.primaries_2028?.[party] || [];
        if (!rows.length) return '';
        const item = (row) => `<div class="us-opinion-item">${answersHtml(row.answers.map((a) => ({ label_ko: nameKo(a.name), pct: a.pct, side: 'neutral' })))}<p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p></div>`;
        return `<div><p class="elections-section-heading">${label}</p>${item(rows[0])}${rows.length > 1 ? `<details class="elections-disclosure"><summary>다른 기관 ${rows.length - 1}곳</summary>${rows.slice(1).map(item).join('')}</details>` : ''}</div>`;
    };
    return `<section class="elections-detail-section"><p class="section-title">2028년 대선 경선</p><div class="us-opinion-two">${block('GOP', '공화당')}${block('DEM', '민주당')}</div></section>`;
};

// 2024년 대선의 주 전체 득표 결과. 경합 7개 주는 모두 트럼프가 이겼다.
const SWING = 'AZ GA MI NV NC PA WI'.split(' ');
const HARRIS = 'CA CO CT DE HI IL ME MD MA MN NH NJ NM NY OR RI VT VA WA'.split(' ');
const stateGroup = (code) => SWING.includes(code) ? 'swing' : HARRIS.includes(code) ? 'harris' : 'trump';
const STATE_GROUPS = [['swing', '2024년 경합주'], ['trump', '2024년 트럼프 승리 주'], ['harris', '2024년 해리스 승리 주']];
const statesHtml = (data) => {
    const all = Object.entries(data.states).map(([code, polls]) => ({ code, ...polls[0] })).sort((a, b) => (STATE_KO[a.code] || a.code).localeCompare(STATE_KO[b.code] || b.code, 'ko'));
    const total = { swing: SWING.length, harris: HARRIS.length, trump: 50 - SWING.length - HARRIS.length };
    const table = (rows) => `<table class="us-opinion-table"><thead><tr><th>주 · 기관 · 조사 기간</th><th>지지</th><th>반대</th><th>차이</th></tr></thead><tbody>${rows.map((row) => `<tr><td><b>${escapeHtml(STATE_KO[row.code] || row.code)}</b>${oldNote(row, data.as_of)}<small>${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</small></td>
        <td>${num(row.approve)}%</td><td>${num(row.disapprove)}%</td><td>${net(row)}</td></tr>`).join('')}</tbody></table>`;
    return `<p class="elections-panel-note">각 기관이 발표한 최신 주 조사의 대통령 지지도입니다. 시점과 대상이 달라 주끼리 순위를 매기지 않습니다. 목록에 없는 주는 최근 1년 안에 확인한 조사가 없습니다.${data.external_trackers?.length ? ` 50개 주 모형 추정치는 원문에서 볼 수 있습니다: ${data.external_trackers.map((t) => link(t.name, t.url)).join(' · ')}` : ''}</p>
        ${STATE_GROUPS.map(([key, label]) => { const rows = all.filter((row) => stateGroup(row.code) === key); return rows.length ? section(`${label} · ${total[key]}곳 중 ${rows.length}곳`, table(rows)) : ''; }).join('')}`;
};

const billLine = (row) => row.bills.length ? `<p class="elections-panel-note">${row.relation === 'issue' ? '관련 법안' : '법안'}: ${row.bills.map((bill) => `${escapeHtml(bill.title)} — ${link(bill.status_ko, bill.status_source)}`).join(' / ')}</p>` : '';
// 이용 조건 때문에 수치를 싣지 않는 조사. 있다는 사실과 원문만 알린다.
export const policyLinkHtml = (row) => `<article class="us-opinion-item"><p><b>${escapeHtml(row.title_ko)}</b> <span class="us-opinion-tag">원문에서 보기</span></p>${billLine(row)}
    <p class="elections-panel-note">${link(`${row.pollster} · ${row.end}`, row.source_url)} — ${escapeHtml(row.reason_ko)}</p></article>`;
export const policyPollHtml = (row, data) => `<article class="us-opinion-item"><p><b>${escapeHtml(row.title_ko)}</b> <span class="us-opinion-tag">${RELATION_KO[row.relation] || ''}</span>${oldNote(row, data.as_of, 180)}</p>
    ${billLine(row)}
    ${answersHtml(row.answers, row.answer_basis)}
    <p class="elections-panel-note">${row.question_kind === 'verbatim' ? '문항' : '문항 요지'}: ${escapeHtml(row.question)}</p>
    ${row.note_ko ? `<p class="elections-panel-note">${escapeHtml(row.note_ko)}</p>` : ''}
    <p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p></article>`;

const presidentSector = (data) => `${metricHtml('직무 수행 지지도 · 도널드 트럼프', data.metrics.president, data)}
    ${section('분야별 평가', splitRows([...pick(data, 'president', 'issue_approval')].sort((a, b) => b.answers[0].pct - a.answers[0].pct), data), '왼쪽이 지지, 오른쪽이 반대입니다.')}
    ${section('대통령 정책을 보는 눈', pick(data, 'president', 'president_view').map((row) => questionHtml(row, data)).join(''))}`;

const partySector = (data) => {
    const ballot = data.generic_ballot_2026;
    return `${section('정당 호감도', splitRows(pick(data, 'party', 'party_favorability'), data), '한국의 정당 지지도에 가장 가까운 지표입니다. 왼쪽이 호감, 오른쪽이 비호감입니다.')}
    ${section('의회 정당 직무 평가', splitRows(pick(data, 'party', 'party_congress'), data), '왼쪽이 지지, 오른쪽이 반대입니다.')}
    ${section('어느 정당이 더 잘 챙기나', pick(data, 'party', 'party_best').map((row) => questionHtml(row, data)).join(''))}
    ${ballot ? section('2026년 중간선거 정당 선호 (선거 직전)', answersHtml([{ label_ko: '민주당', pct: ballot.dem, side: 'dem' }, { label_ko: '공화당', pct: ballot.gop, side: 'gop' }]) + `<p class="elections-panel-note">11월 3일 선거 전 ${ballot.window_days}일, ${ballot.pollsters}개 기관 평균. 선거가 끝나 더 바뀌지 않습니다.</p>`) : ''}
    ${metricHtml('의회 전체 지지도', data.metrics.congress, data)}`;
};

const nextSector = (data) => `${section('본선 구도', pick(data, 'next', 'general_2028').map((row) => questionHtml(row, data)).join(''))}
    ${primaryHtml(data)}${contendersHtml(data)}
    ${data.metrics.vance ? metricHtml('JD 밴스 부통령 호감도', data.metrics.vance, data).replaceAll('<span>지지</span>', '<span>호감</span>').replaceAll('<span>반대</span>', '<span>비호감</span>').replaceAll('<th>지지</th><th>반대</th>', '<th>호감</th><th>비호감</th>').replaceAll('지지 범위', '호감 범위') : ''}`;

const moodSector = (data) => section('나라가 가는 방향', pick(data, 'mood', 'direction').map((row) => questionHtml(row, data, false)).join(''))
    + section('가장 중요한 현안', pick(data, 'mood', 'top_issue').map((row) => questionHtml(row, data, false)).join(''))
    + section('살림과 물가', [...pick(data, 'mood', 'finance'), ...pick(data, 'mood', 'inflation')].map((row) => questionHtml(row, data)).join(''));

const policySector = (data) => {
    const recent = (rows) => [...rows].sort((a, b) => b.end.localeCompare(a.end));
    const billed = recent(data.policy.filter((row) => row.bills.length)); const issues = recent(data.policy.filter((row) => !row.bills.length));
    const links = recent(data.policy_links || []);
    return `${section('법안에 연결된 조사', billed.map((row) => policyPollHtml(row, data)).join(''), '법안을 직접 물은 조사와 관련 쟁점만 물은 조사를 표시로 구분합니다.')}
        ${section('법안 없는 정책 현안', issues.map((row) => policyPollHtml(row, data)).join(''))}
        ${section('원문에서만 볼 수 있는 조사', links.map(policyLinkHtml).join(''))}`;
};

const headline = {
    president: (d) => d.metrics.president.average ? `지지 ${num(d.metrics.president.average.approve)}%` : '개별 조사',
    party: (d) => { const rows = pick(d, 'party', 'party_favorability'); const of = (p) => rows.find((r) => r.party === p)?.answers[0].pct; return rows.length ? `민주 ${num(of('DEM'))} · 공화 ${num(of('GOP'))}` : '정당 평가'; },
    next: (d) => { const top = (p) => d.primaries_2028?.[p]?.[0]?.answers.find((a) => !NOT_A_PERSON.has(nameKo(a.name)))?.name; return [top('GOP'), top('DEM')].filter(Boolean).map((name) => nameKo(name).split(' ').pop()).join(' · ') || '경선 조사'; },
    states: (d) => `${Object.keys(d.states).length}개 주`,
    policy: (d) => `${d.policy.length}건`,
    mood: (d) => { const row = pick(d, 'mood', 'direction')[0]; return row ? `옳은 방향 ${num(row.answers[0].pct)}%` : '국가 방향'; },
};
export const OPINION_SECTORS = [
    ['president', '대통령', presidentSector], ['party', '정당·의회', partySector], ['next', '차기 대선', nextSector],
    ['states', '주별', statesHtml], ['policy', '법안·정책', policySector], ['mood', '민심·현안', moodSector],
];

export const usaOpinionPollsHtml = (data, active = 'president') => {
    if (!data) return '<p class="elections-muted">여론조사 자료를 불러오지 못했습니다.</p>';
    const current = OPINION_SECTORS.some(([key]) => key === active) ? active : 'president';
    return `<div class="us-opinion"><div class="us-opinion-tabs" role="tablist" aria-label="여론조사 분류">${OPINION_SECTORS.map(([key, label]) => `<button type="button" role="tab" id="us-opinion-tab-${key}" aria-controls="us-opinion-panel-${key}" aria-selected="${key === current}" tabindex="${key === current ? 0 : -1}" data-opinion-sector="${key}"><b>${label}</b><span>${escapeHtml(headline[key](data))}</span></button>`).join('')}</div>
        ${OPINION_SECTORS.map(([key, , body]) => `<div role="tabpanel" id="us-opinion-panel-${key}" aria-labelledby="us-opinion-tab-${key}" data-opinion-panel="${key}"${key === current ? '' : ' hidden'}>${body(data)}</div>`).join('')}
        <details class="elections-disclosure"><summary>집계 기준과 이용 조건</summary><ul class="us-opinion-rules">${data.rules_ko.map((rule) => `<li>${escapeHtml(rule)}</li>`).join('')}</ul>
        <p class="elections-panel-note">자동 수집: ${data.sources.map((s) => `${link(s.name, s.url)}${s.license ? ` (${s.license_url ? link(s.license, s.license_url) : escapeHtml(s.license)}, 선별·평균 가공)` : ''}`).join(' · ')} · 기준일 ${escapeHtml(data.as_of)}</p>
        ${data.source_terms ? `<p class="elections-panel-note">개별 인용: ${Object.entries(data.source_terms).map(([name, term]) => `${link(name, term.url)}${term.license ? ` (${escapeHtml(term.license)})` : ''}`).join(' · ')}</p>` : ''}</details></div>`;
};

const bindSectors = (root) => {
    const tabs = [...root.querySelectorAll('[data-opinion-sector]')];
    const show = (tab, focus) => {
        tabs.forEach((other) => { const on = other === tab; other.setAttribute('aria-selected', String(on)); other.tabIndex = on ? 0 : -1; });
        root.querySelectorAll('[data-opinion-panel]').forEach((panel) => { panel.hidden = panel.dataset.opinionPanel !== tab.dataset.opinionSector; });
        if (focus) tab.focus();
    };
    tabs.forEach((tab, index) => {
        tab.addEventListener('click', () => show(tab));
        tab.addEventListener('keydown', (event) => {
            const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
            if (step) { event.preventDefault(); show(tabs[(index + step + tabs.length) % tabs.length], true); }
        });
    });
};

export const stateOpinionHtml = (stateId, data) => {
    const rows = data?.states?.[stateId];
    if (!rows?.length) return '';
    return `<section class="elections-detail-section us-opinion"><p class="section-title">대통령 지지도 · ${escapeHtml(STATE_KO[stateId] || stateId)}</p>${splitBar(rows[0])}${pollTable(rows, data.populations)}</section>`;
};

const ensureStyle = () => {
    if (document.getElementById('usa-opinion-polls-css')) return;
    const style = document.createElement('link');
    style.id = 'usa-opinion-polls-css'; style.rel = 'stylesheet';
    style.href = '/js/elections/country-explorer/special/usa-opinion-polls.css?v=2';
    document.head.append(style);
};
export const usaOpinionPollsPlaceholder = () => '<div data-usa-opinion-polls aria-busy="true"><p class="elections-muted" role="status">여론조사를 불러오는 중입니다.</p></div>';
export const mountUsaOpinionPolls = async (slot) => {
    if (!slot) return;
    ensureStyle();
    const data = await loadUsOpinionPolls();
    if (!slot.isConnected) return;
    slot.innerHTML = usaOpinionPollsHtml(data);
    bindSectors(slot);
    slot.removeAttribute('aria-busy');
};
// 정책 화면(policy.js)이 동적 import 로 부른다. 연결된 조사가 없으면 블록을 숨긴 채 둔다.
const linked = (rows, { billId, area } = {}) => (rows || []).filter((row) =>
    (billId && row.bills.some((bill) => bill.bill_id === billId)) || (area && row.policy_areas.includes(area)));
export const policyPollsFor = (data, filter) => linked(data?.policy, filter);
export const mountPolicyPolls = async (slot, filter) => {
    if (!slot) return;
    const data = await loadUsOpinionPolls();
    const rows = policyPollsFor(data, filter);
    const links = linked(data?.policy_links, filter);
    if (!slot.isConnected || !(rows.length + links.length)) return;
    ensureStyle();
    slot.classList.add('us-opinion');
    slot.innerHTML = `<h3 class="policy-block-title">여론조사 ${rows.length + links.length}건</h3>${rows.map((row) => policyPollHtml(row, data)).join('')}${links.map(policyLinkHtml).join('')}
        <p class="elections-panel-note">찬반 비율은 문항 표현에 따라 달라집니다. 관련 쟁점은 이 법안을 직접 물은 조사가 아닙니다.</p>`;
    slot.hidden = false;
};
export const mountStateOpinion = async (slot, stateId) => {
    if (!slot) return;
    ensureStyle();
    const data = await loadUsOpinionPolls();
    if (slot.isConnected) slot.innerHTML = stateOpinionHtml(stateId, data);
};
