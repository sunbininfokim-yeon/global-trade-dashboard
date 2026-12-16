import { escapeHtml, personLinkHtml } from '../../ui.js';
import { loadMidtermEditorial, midtermEditorialHtml, mountMidtermEditorialFilters } from './usa-midterm-editorial.js?v=3';
import { mountUsaPoliticsFocus } from './usa-politics-news.js?v=usgeo8';
import { normalizeParty } from '../../data/usa-election-context.js?v=2';

const PARTIES = { DEM: 'DEM', GOP: 'GOP', IND: '무소속', NPP: '정당 선호 없음', LIB: 'LIB', GRN: 'GRN' };
const OFFICES = { governor: '주지사', senate: '연방상원', house: '연방하원' };
const OUTCOMES = { won: '당선', lost: '본선 낙선', pending: '결선 대기', ballot_unconfirmed: '본선 결과 미대조' };
const POLL_GAPS = {
    runoff_round: '결선 득표 · 같은 결선 문항 조사 미확인',
    ranked_choice: '순위선택투표 · 조사 문항과 같은 개표 단계가 확인되면 비교',
    no_comparable_votes: '비교 가능한 득표율 미확인',
    no_matched_pre_election_poll: '같은 후보·본선 문항 기준을 통과한 조사 없음',
    no_archived_poll: '보관된 선거 전 조사 없음',
};
const OUTSIDE = {
    super_pac: 'FEC 슈퍼팩', hybrid: '하이브리드 PAC', single_candidate: '단일후보 독립지출',
    other_federal: '기타 연방 독립지출', state_independent: '주 공시 독립지출',
};
const numbers = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 2 });
const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 2 });
const num = (value) => numbers.format(value);
const pp = (value) => `${value > 0 ? '+' : ''}${num(value)}%p`;
const money = (value) => value == null ? '미확인' : dollars.format(value / 100);
const link = (label, url) => personLinkHtml(escapeHtml(label), /^https:\/\//i.test(url || '') ? url : '');
const chip = (party) => `<span class="usa-midterm-party${party === 'DEM' ? ' is-dem' : party === 'GOP' ? ' is-gop' : ''}">${escapeHtml(PARTIES[party] || party || '미확인')}</span>`;

let pendingRequest;
const loadAnalysis = () => {
    if (!pendingRequest) {
        pendingRequest = fetch('/public/data/usa_midterm_analysis_v1.json', { cache: 'no-cache' })
            .then((response) => response.ok ? response.json() : null)
            .then((data) => data?.schema === 'usa_midterm_analysis_v1' && data.cycle === 2026 ? data : null)
            .catch(() => null)
            .then((data) => {
                if (!data) pendingRequest = null;
                return data;
            });
    }
    return pendingRequest;
};

function partyCounts(counts) {
    const parties = [...new Set(['DEM', 'GOP', ...Object.keys(counts)])];
    return parties.map((party) => `<span>${chip(party)} <strong>${counts[party] || 0}</strong></span>`).join('');
}

function houseChange(house, races = []) {
    return `<div class="usa-midterm-seat-line"><span>선거 직전</span>${partyCounts(house.before)}</div>
        <div class="usa-midterm-seat-line"><span>당선 발표</span>${partyCounts(house.won)}${house.pending ? `<span>미결 ${house.pending}</span>` : ''}</div>
        ${house.pending || races.some((race) => race.stale) ? '' : `<div class="usa-midterm-seat-line"><span>순증감</span>
            ${['DEM', 'GOP'].map((party) => {
                const diff = (house.won[party] || 0) - (house.before[party] || 0);
                return `<span>${chip(party)} <strong>${diff > 0 ? '+' : ''}${diff}</strong></span>`;
            }).join('')}</div>`}`;
}

function factionsHtml(groups) {
    if (!groups.length) return '';
    return `<details class="elections-disclosure"><summary>현직의 계파·그룹별 결과</summary>
        <p class="elections-muted">119대 현직 의원 기준입니다. 공개 코커스, 조사 명단, 투표 성향 그룹의 출처와 기준일을 표시합니다. 중복 가입은 그룹마다 계산합니다.</p>
        <div class="usa-midterm-factions">${groups.map((group) => {
            const counts = Object.keys(OUTCOMES).map((outcome) => [outcome, group.outcomes.filter((m) => m.outcome === outcome).length]);
            return `<details class="elections-disclosure"><summary>${chip(group.party)} ${escapeHtml(group.name_ko)}
                <small>${counts.filter(([, count]) => count).map(([outcome, count]) => `${OUTCOMES[outcome]} ${count}명`).join(' · ')}</small></summary>
                <ul>${group.outcomes.map((row) => `<li>${escapeHtml(row.name)}${row.state ? ` · ${escapeHtml(row.state)}` : ''} · ${OUTCOMES[row.outcome]}</li>`).join('')}</ul>
                ${group.source_url ? `<p class="elections-muted">${link('명단 출처', group.source_url)} ${escapeHtml(group.as_of || '')}</p>` : ''}
            </details>`;
        }).join('')}</div>
    </details>`;
}

function financeHtml(rows, race, sources) {
    const gov = race.office === 'governor';
    const coverage = sources.finance[race.finance_source_key];
    return `<div class="usa-midterm-candidates">${rows.map((row) => {
        const finance = row.finance;
        const campaign = finance.coverage_end ? ` · ${escapeHtml(finance.coverage_end)}까지` : '';
        const outside = Object.entries(finance.outside || {});
        const hasSuperPac = Object.hasOwn(finance.outside || {}, 'super_pac');
        return `<section><h6>${chip(row.party)} ${escapeHtml(row.name)}</h6>
            <dl><div><dt>캠프 총수입</dt><dd>${finance.receipts_cents == null
                ? (gov ? '주별 캠프 공시 미연결' : '미확인')
                : link(money(finance.receipts_cents), finance.campaign_source_url) + campaign}</dd></div>
            ${outside.map(([kind, [support, oppose]]) => `<div><dt>${OUTSIDE[kind]}</dt>
                <dd>지지 ${money(support)} · 반대 ${money(oppose)}</dd></div>`).join('')}
            ${!gov && !hasSuperPac ? '<div><dt>FEC 슈퍼팩</dt><dd>확인된 본선 내역 없음</dd></div>' : ''}
            ${outside.length || !gov ? '' : `<div><dt>${gov ? '주 공시 독립지출' : '본선 외부지출'}</dt><dd>${finance.outside_status === 'unsupported' ? '공시 미연결' : '확인된 본선 내역 없음'}</dd></div>`}
            </dl>${finance.has_unknown_stage ? '<small>선거 단계 미확인 지출은 별도 공시에 남아 있습니다.</small>' : ''}
        </section>`;
    }).join('')}</div>
    <p class="elections-muted">캠프 총수입은 후원금 외 수입도 포함합니다. 공시에서 확인한 외부지출${coverage?.as_of ? ` · 공시 기준 ${escapeHtml(coverage.as_of)}` : ''} · ${gov
        ? link(coverage?.source_url ? '주정부 공시 원문' : '주정부 공시 목록', coverage?.source_url || sources.governor_disclosures)
        : link('FEC 독립지출 공시', sources.fec_schedule_e)}</p>`;
}

function raceTitle(race) {
    const district = race.race_id.split(':')[3];
    return district ? `하원 ${district === '00' ? '전역구' : `${Number(district)}구`}` : OFFICES[race.office];
}

function sameCall(race, current) {
    return current && current.status === race.status && (current.winner ?? null) === (race.winner?.name ?? null)
        && normalizeParty(current.party ?? null) === normalizeParty(race.winner?.party ?? null);
}

function raceHtml(race, sources) {
    const result = race.return;
    const hasPoll = Boolean(race.poll);
    const raceHeading = `${raceTitle(race)}${race.winner && !race.stale ? ` · ${chip(race.winner.party)} ${escapeHtml(race.winner.name)}` : ''}`;
    return `<details class="elections-disclosure usa-midterm-race" data-midterm-race="${escapeHtml(race.race_id)}">
        <summary><span>${raceHeading}</span><small>${race.stale ? '최신 승자 기준 재집계 필요' : race.runoff_date
            ? `결선 ${escapeHtml(race.runoff_date)}` : race.uncontested ? '무투표 당선' : race.margin_pp != null
                ? `득표차 ${pp(race.margin_pp)}` : '승자 발표'}${hasPoll && !race.stale ? ` · 조사 대비 ${pp(race.poll.gap_pp)}` : ''}</small></summary>
        ${race.stale ? '<p class="elections-muted">승자 명부가 갱신됐습니다. 상단에서 최신 결과를 확인할 수 있습니다.</p>' : `
        ${race.prior ? `<p class="elections-muted">${race.prior.vacant ? '공석 직전' : '선거 직전'} ${chip(race.prior.party)} ${escapeHtml(race.prior.name)}
            ${race.winner && race.prior.party !== race.winner.party ? ' · 정당 교체' : ''}</p>` : ''}
        ${result ? `<div class="usa-midterm-votes">${race.candidates.filter((row) => row.pct != null)
            .map((row) => `<strong>${chip(row.party)} ${escapeHtml(row.name)} ${num(row.pct)}% <small>${num(row.votes)}표</small></strong>`).join('')}</div>
            <p class="elections-muted">${link(result.source, result.source_url)} · ${escapeHtml(result.as_of)}${result.ranked_choice ? ' · 순위선택투표 공개 수치' : ''}</p>`
            : `<p class="elections-muted">${link(race.uncontested ? '무투표 당선 출처' : '결과 출처', race.result_url)}</p>`}
        ${hasPoll ? `<div class="usa-midterm-poll"><div class="usa-midterm-votes">${race.candidates.map((row, index) =>
            `<strong>${chip(row.party)} ${escapeHtml(row.name)} ${num(race.poll.toplines[index])}%</strong>`).join('')}</div>
            <p>당선자 기준 조사 격차 <strong>${pp(race.poll.margin_pp)}</strong> · 실제 격차와 차이 <strong>${pp(race.poll.gap_pp)}</strong></p>
            <p class="elections-muted">${link(race.poll.pollster, race.poll.source_url)} · 조사 종료 ${escapeHtml(race.poll.field_end)} · ${escapeHtml(race.poll.population)} ${num(race.poll.sample_n)}명${race.poll.quality ? ` · ${escapeHtml(race.poll.quality)}` : ''}
            ${race.poll.sponsors?.length ? ` · 의뢰 ${escapeHtml(race.poll.sponsors.join(', '))}` : ''}</p></div>`
            : `<p class="elections-muted">${race.runoff_date ? '결선 종료 후 비교' : POLL_GAPS[race.poll_status] || '조사 비교 미확인'}</p>`}
        ${race.candidates.length ? financeHtml(race.candidates, race, sources) : ''}`}
    </details>`;
}

export function midtermStateHtml(analysis, state, calls) {
    const record = analysis?.states?.[state];
    if (!record) return '<p class="elections-muted">이 주의 선거 분석을 불러오지 못했습니다.</p>';
    const live = new Map((calls?.calls || []).map((row) => [row.race_id, row]));
    const rows = record.races.map((race) => ({ ...race, stale: live.has(race.race_id) && !sameCall(race, live.get(race.race_id)) }));
    return `<section class="usa-midterm-analysis" aria-label="주별 중간선거 분석">
        <h5>2026년 주별 선거 분석</h5>
        ${houseChange(record.house, rows)}
        <p class="elections-muted">${link('선거 직전 하원 명부', analysis.sources.house_roster)} · ${escapeHtml(analysis.sources.house_roster_as_of)}
        ${record.redrawn ? ` · ${link('선거구 지도 변경', analysis.sources.maps)}. 하원 의석 변화는 주 전체로 비교합니다.` : ''}</p>
        ${Object.entries(OFFICES).map(([office, label]) => {
            const races = rows.filter((row) => row.office === office);
            const groups = record.factions[office] || [];
            return races.length ? `<details class="elections-disclosure" ${office === 'house' && races.length > 8 ? '' : 'open'}><summary>
                ${label} ${races.length}석 · 여론조사 비교 ${races.filter((row) => row.poll && !row.stale).length}곳</summary>
                ${races.map((race) => raceHtml(race, analysis.sources)).join('')}
                ${races.some((race) => race.stale) ? '' : factionsHtml(groups)}</details>` : '';
        }).join('')}
    </section>`;
}

function nationalFactions(analysis, office) {
    const groups = new Map();
    for (const [state, record] of Object.entries(analysis.states)) {
        for (const group of record.factions[office] || []) {
            const key = JSON.stringify([group.party, group.name_ko]);
            if (!groups.has(key)) groups.set(key, { ...group, outcomes: [] });
            groups.get(key).outcomes.push(...group.outcomes.map((outcome) => ({ ...outcome, state })));
        }
    }
    return [...groups.values()].sort((a, b) => a.party.localeCompare(b.party)
        || b.outcomes.filter((row) => row.outcome === 'lost').length - a.outcomes.filter((row) => row.outcome === 'lost').length);
}

function nationwideHtml(analysis, governors, calls) {
    const live = new Map((calls?.calls || []).map((row) => [row.race_id, row]));
    const races = Object.values(analysis.states).flatMap((state) => state.races);
    const houses = races.filter((race) => race.office === 'house');
    const sum = (key) => houses.filter((race) => race[key]).length;
    const updated = races.some((race) => live.has(race.race_id) && !sameCall(race, live.get(race.race_id)));
    const sorted = [...governors].sort((a, b) => {
        const delta = ({ state }) => {
            const h = analysis.states[state].house;
            return h.pending ? -1 : Math.abs((h.won.DEM || 0) - (h.before.DEM || 0));
        };
        return delta(b) - delta(a) || a.state_ko.localeCompare(b.state_ko, 'ko');
    });
    return `<section class="usa-midterm-analysis" aria-label="전국 중간선거 분석 요약">
        <h5>전국 하원 의석 변화</h5>
        <p class="elections-muted">${escapeHtml(analysis.as_of)} 분석 · 하원 ${sum('winner')}석 당선 발표 · 득표 연결 ${sum('return')}곳 · 조사 비교 ${sum('poll')}곳</p>
        ${updated ? '<p class="elections-muted">최근 승자 발표가 추가돼 아래 분석 기준일 이후 재집계가 필요합니다.</p>' : ''}
        <details class="elections-disclosure"><summary>50개 주 의석 비교</summary>
            <p class="elections-muted">선거 직전 공석은 마지막 재임 정당 기준입니다.</p>
            <ul class="usa-midterm-states">${sorted.map((row) => {
                const state = analysis.states[row.state];
                return `<li><button type="button" data-midterm-select="${escapeHtml(row.state)}">${escapeHtml(row.state_ko)}</button>
                    ${state.redrawn ? '<small>지도 변경</small>' : ''}
                    ${houseChange(state.house, state.races.map((race) => ({ stale: live.has(race.race_id) && !sameCall(race, live.get(race.race_id)) })))}</li>`;
            }).join('')}</ul></details>
        ${updated ? '' : `<details class="elections-disclosure"><summary>전국 현직 재선·낙선</summary>
            ${['house', 'senate'].map((office) => `<h6>${OFFICES[office]}</h6>${factionsHtml(nationalFactions(analysis, office))}`).join('')}</details>`}
    </section>`;
}

export async function mountMidtermAnalysis(root, select, governors, calls) {
    const nationwide = root.querySelector('[data-midterm-national]');
    if (!nationwide || !select) return;
    const paint = (analysis) => {
        const state = root.querySelector('[data-midterm-state]');
        if (state) state.innerHTML = midtermStateHtml(analysis, select.value, calls);
    };
    const [analysis, editorial] = await Promise.all([loadAnalysis(), loadMidtermEditorial()]);
    const summary = analysis ? nationwideHtml(analysis, governors, calls)
        : '<p class="elections-muted">주별 심층 분석을 불러오지 못했습니다.</p>';
    nationwide.innerHTML = midtermEditorialHtml(editorial, governors) + summary;
    mountMidtermEditorialFilters(nationwide);
    mountUsaPoliticsFocus(nationwide);
    nationwide.addEventListener('click', (event) => {
        const button = event.target.closest('[data-midterm-select]');
        if (!button) return;
        select.value = button.dataset.midtermSelect;
        select.dispatchEvent(new Event('change'));
        const race = button.dataset.midtermFocus && [...root.querySelectorAll('[data-midterm-race]')]
            .find((card) => card.dataset.midtermRace === button.dataset.midtermFocus);
        if (race) {
            race.open = true;
            const parent = race.parentElement.closest('details');
            if (parent) parent.open = true;
            const summary = race.querySelector('summary');
            summary.focus();
            summary.scrollIntoView({ block: 'start' });
            return;
        }
        select.focus();
        select.scrollIntoView({ block: 'start' });
    });
    paint(analysis);
    select.addEventListener('change', () => paint(analysis));
}
