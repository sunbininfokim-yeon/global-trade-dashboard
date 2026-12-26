import { escapeHtml } from '../../ui.js';
import { loadUsOpinionPolls } from '../../data/opinion-poll-service.js';

const STATE_KO = { AL: '앨라배마', AK: '알래스카', AZ: '애리조나', AR: '아칸소', CA: '캘리포니아', CO: '콜로라도', CT: '코네티컷', DE: '델라웨어', FL: '플로리다', GA: '조지아', HI: '하와이', ID: '아이다호', IL: '일리노이', IN: '인디애나', IA: '아이오와', KS: '캔자스', KY: '켄터키', LA: '루이지애나', ME: '메인', MD: '메릴랜드', MA: '매사추세츠', MI: '미시간', MN: '미네소타', MS: '미시시피', MO: '미주리', MT: '몬태나', NE: '네브래스카', NV: '네바다', NH: '뉴햄프셔', NJ: '뉴저지', NM: '뉴멕시코', NY: '뉴욕', NC: '노스캐롤라이나', ND: '노스다코타', OH: '오하이오', OK: '오클라호마', OR: '오리건', PA: '펜실베이니아', RI: '로드아일랜드', SC: '사우스캐롤라이나', SD: '사우스다코타', TN: '테네시', TX: '텍사스', UT: '유타', VT: '버몬트', VA: '버지니아', WA: '워싱턴', WV: '웨스트버지니아', WI: '위스콘신', WY: '와이오밍' };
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
    <span>${escapeHtml(a.label_ko)}</span><span class="us-opinion-track"><i class="is-${['for', 'against'].includes(a.side) ? a.side : 'rest'}" style="width:${Math.max(0, Math.min(100, a.pct))}%"></i></span><strong>${num(a.pct)}%</strong></li>`).join('')}</ul>${basis === 'by_party' ? '<p class="elections-panel-note">지지층별 찬성률입니다. 서로 더하지 않습니다.</p>' : ''}`;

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

const issueHtml = (data) => {
    const rows = data.national.filter((row) => row.topic === 'issue_approval').map((row) => ({ ...row, approve: row.answers[0].pct, disapprove: row.answers[1].pct }))
        .sort((a, b) => b.approve - a.approve);
    if (!rows.length) return '';
    return `<section class="elections-detail-section"><p class="section-title">분야별 대통령 평가</p>
        <ul class="us-opinion-issues">${rows.map((row) => `<li><span>${escapeHtml(row.label_ko)}</span>${splitBar(row)}<b>${num(row.approve)} : ${num(row.disapprove)}</b></li>`).join('')}</ul>
        <p class="elections-panel-note">${link(rows[0].pollster, rows[0].source_url)} · ${escapeHtml(meta(rows[0], data.populations))}</p></section>`;
};

const moodHtml = (data) => {
    const rows = data.national.filter((row) => row.topic !== 'issue_approval');
    return rows.length ? `<section class="elections-detail-section"><p class="section-title">국가 방향 · 의회 정당</p>${rows.map((row) => `<div class="us-opinion-item"><p><b>${escapeHtml(row.label_ko)}</b></p>${answersHtml(row.answers)}
        <p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p></div>`).join('')}</section>` : '';
};

const primaryHtml = (data) => {
    const block = (party, label) => {
        const rows = data.primaries_2028?.[party] || [];
        if (!rows.length) return '';
        const item = (row) => `<div class="us-opinion-item">${answersHtml(row.answers.map((a) => ({ label_ko: a.name, pct: a.pct, side: 'neutral' })))}<p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p></div>`;
        return `<div><p class="elections-section-heading">${label}</p>${item(rows[0])}${rows.length > 1 ? `<details class="elections-disclosure"><summary>다른 기관 ${rows.length - 1}곳</summary>${rows.slice(1).map(item).join('')}</details>` : ''}</div>`;
    };
    return `<section class="elections-detail-section"><p class="section-title">2028년 대선 경선</p><div class="us-opinion-two">${block('GOP', '공화당')}${block('DEM', '민주당')}</div></section>`;
};

const statesHtml = (data) => {
    const rows = Object.entries(data.states).map(([code, polls]) => ({ code, ...polls[0], count: polls.length })).sort((a, b) => (STATE_KO[a.code] || a.code).localeCompare(STATE_KO[b.code] || b.code, 'ko'));
    return `<section class="elections-detail-section"><p class="section-title">주별 대통령 지지도 · ${rows.length}개 주</p>
        <p class="elections-panel-note">각 기관이 발표한 최신 주 조사입니다. 시점과 대상이 달라 주끼리 순위를 매기지 않습니다. 없는 주는 최근 1년 안에 확인한 조사가 없다는 뜻입니다.${data.external_trackers?.length ? ` 50개 주 모형 추정치는 원문에서 볼 수 있습니다: ${data.external_trackers.map((t) => link(t.name, t.url)).join(' · ')}` : ''}</p>
        <table class="us-opinion-table"><thead><tr><th>주 · 기관 · 조사 기간</th><th>지지</th><th>반대</th><th>차이</th></tr></thead><tbody>${rows.map((row) => `<tr><td><b>${escapeHtml(STATE_KO[row.code] || row.code)}</b>${oldNote(row, data.as_of)}<small>${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</small></td>
        <td>${num(row.approve)}%</td><td>${num(row.disapprove)}%</td><td>${net(row)}</td></tr>`).join('')}</tbody></table></section>`;
};

export const policyPollHtml = (row, data) => `<article class="us-opinion-item"><p><b>${escapeHtml(row.title_ko)}</b> <span class="us-opinion-tag">${RELATION_KO[row.relation] || ''}</span>${oldNote(row, data.as_of, 180)}</p>
    ${row.bills.length ? `<p class="elections-panel-note">${row.relation === 'issue' ? '관련 법안' : '법안'}: ${row.bills.map((bill) => `${escapeHtml(bill.title)} — ${link(bill.status_ko, bill.status_source)}`).join(' / ')}</p>` : ''}
    ${answersHtml(row.answers, row.answer_basis)}
    <p class="elections-panel-note">${row.question_kind === 'verbatim' ? '문항' : '문항 요지'}: ${escapeHtml(row.question)}</p>
    ${row.note_ko ? `<p class="elections-panel-note">${escapeHtml(row.note_ko)}</p>` : ''}
    <p class="elections-panel-note">${link(row.pollster, row.source_url)} · ${escapeHtml(meta(row, data.populations))}</p></article>`;

export const usaOpinionPollsHtml = (data) => {
    if (!data) return '<p class="elections-muted">여론조사 자료를 불러오지 못했습니다.</p>';
    const order = { bill: 0, provision: 1, issue: 2 };
    const policy = [...data.policy].sort((a, b) => order[a.relation] - order[b.relation] || b.end.localeCompare(a.end));
    return `<div class="us-opinion">${metricHtml('대통령 지지도 · 도널드 트럼프', data.metrics.president, data)}${issueHtml(data)}${statesHtml(data)}
        <section class="elections-detail-section"><p class="section-title">법안·정책 여론</p>${policy.map((row) => policyPollHtml(row, data)).join('')}</section>
        ${metricHtml('의회 지지도', data.metrics.congress, data)}${moodHtml(data)}${primaryHtml(data)}
        <details class="elections-disclosure"><summary>집계 기준과 출처</summary><ul class="us-opinion-rules">${data.rules_ko.map((rule) => `<li>${escapeHtml(rule)}</li>`).join('')}</ul>
        <p class="elections-panel-note">${data.sources.map((s) => `${link(s.name, s.url)}${s.license ? ` (${escapeHtml(s.license)}, 선별·평균 가공)` : ''}`).join(' · ')} · 기준일 ${escapeHtml(data.as_of)}</p></details></div>`;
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
    style.href = '/js/elections/country-explorer/special/usa-opinion-polls.css?v=1';
    document.head.append(style);
};
export const usaOpinionPollsPlaceholder = () => '<div data-usa-opinion-polls aria-busy="true"><p class="elections-muted" role="status">여론조사를 불러오는 중입니다.</p></div>';
export const mountUsaOpinionPolls = async (slot) => {
    if (!slot) return;
    ensureStyle();
    const data = await loadUsOpinionPolls();
    if (!slot.isConnected) return;
    slot.innerHTML = usaOpinionPollsHtml(data);
    slot.removeAttribute('aria-busy');
};
// 정책 화면(policy.js)이 동적 import 로 부른다. 연결된 조사가 없으면 블록을 숨긴 채 둔다.
export const policyPollsFor = (data, { billId, area } = {}) => (data?.policy || []).filter((row) =>
    (billId && row.bills.some((bill) => bill.bill_id === billId)) || (area && row.policy_areas.includes(area)));
export const mountPolicyPolls = async (slot, filter) => {
    if (!slot) return;
    const data = await loadUsOpinionPolls();
    const rows = policyPollsFor(data, filter);
    if (!slot.isConnected || !rows.length) return;
    ensureStyle();
    slot.classList.add('us-opinion');
    slot.innerHTML = `<h3 class="policy-block-title">여론조사 ${rows.length}건</h3>${rows.map((row) => policyPollHtml(row, data)).join('')}
        <p class="elections-panel-note">찬반 비율은 문항 표현에 따라 달라집니다. 관련 쟁점은 이 법안을 직접 물은 조사가 아닙니다.</p>`;
    slot.hidden = false;
};
export const mountStateOpinion = async (slot, stateId) => {
    if (!slot) return;
    ensureStyle();
    const data = await loadUsOpinionPolls();
    if (slot.isConnected) slot.innerHTML = stateOpinionHtml(stateId, data);
};
