import { TAIWAN_PARTIES, taiwanLegislatureScenario, taiwanLocalRows } from '../../data/taiwan-politics.js';
import { escapeHtml, formatDate, personLinkHtml } from '../../ui.js';

const name = (party) => TAIWAN_PARTIES[party] || party;
const seatList = (seats) => Object.keys(TAIWAN_PARTIES)
    .filter((party) => seats[party] > 0)
    .map((party) => `${name(party)} ${seats[party]}`).join(' · ');
const focusAreas = ['65000', '66000'];
const source = (label, url) => personLinkHtml(escapeHtml(label), url?.startsWith('https://') ? url : null);

const stat = (label, value, detail = '') => `<article class="elections-card">
    <div class="elections-card-label">${escapeHtml(label)}</div>
    <div class="elections-card-value">${escapeHtml(value)}</div>
    ${detail ? `<div class="elections-event-meta">${escapeHtml(detail)}</div>` : ''}
</article>`;

export const taiwanPoliticsOverview = (data) => {
    if (!data) return '';
    const rows = taiwanLocalRows(data);
    const heads = {};
    for (const { winner } of rows) {
        if (winner?.party_abbr) heads[winner.party_abbr] = (heads[winner.party_abbr] || 0) + 1;
    }
    const councils = focusAreas.flatMap((id) => rows.filter(({ district, council }) => district.id === id && council))
        .map(({ district, council, majority, majorityParty }) => stat(
            `${district.name_ko} 의회 · 과반 ${majority}석`,
            majorityParty ? `${name(majorityParty)} 과반` : '단독 과반 없음',
            seatList(council.seats),
        )).join('');
    return `<section class="elections-detail-section" aria-label="대만 정치 현황">
        <p class="section-title">정치 현황 · ${escapeHtml(data.as_of)} 기준</p>
        <div class="elections-card-grid">
            ${stat('단체장 개표', seatList(heads) || '자료 미수신', '당선인 공식 공고 전 집계')}
            ${councils}
            ${stat('입법원 교섭단체', seatList(data.legislature.caucuses), `보궐 예상 최대 ${data.legislature.districts.length}곳`)}
        </div>
    </section>`;
};

const localTable = (rows, label) => `<div class="twn-politics-scroll" tabindex="0" role="region" aria-label="${escapeHtml(label)}">
    <table class="elections-race-table">
        <thead><tr><th scope="col">시·현</th><th scope="col">단체장 개표</th><th scope="col">지방의회 의석</th><th scope="col">재적 과반</th></tr></thead>
        <tbody>${rows.map(({ district, winner, council, majority, majorityParty, recount }) => `<tr>
            <th scope="row">${escapeHtml(district.name_ko)}</th>
            <td>${winner ? source(name(winner.party_abbr), winner.source) : '미확인'}
                ${recount ? `<small>${source(recount.note_ko, recount.url)}</small>` : ''}</td>
            <td>${council ? escapeHtml(`${council.total}석 · ${seatList(council.seats)}`) : '미확인'}</td>
            <td>${majority ? escapeHtml(`${majority}석 · ${majorityParty ? `${name(majorityParty)} 과반` : '정당 단독 과반 없음'}`) : '미확인'}</td>
        </tr>`).join('')}</tbody>
    </table>
</div>`;

const scenarioResult = (legislature, winners, exclusions) => {
    const { seats, majority } = taiwanLegislatureScenario(legislature, winners, exclusions);
    const active = legislature.districts.length - (exclusions?.size || 0);
    const cards = Object.entries(seats).filter(([party, count]) => party !== 'OTHER' || count > 0)
        .map(([party, count]) => {
            const delta = count - (legislature.caucuses[party] || 0);
            const change = delta === 0 ? '의석 변동 없음' : `현재 대비 ${delta > 0 ? '+' : ''}${delta}석`;
            return stat(party === 'OTHER' ? '기타·무소속' : name(party), `${count}석`, change);
        }).join('');
    const kmt = seats.KMT;
    const status = kmt >= majority ? '국민당 교섭단체 과반' : `국민당 교섭단체 과반까지 ${majority - kmt}석`;
    return `<p class="elections-panel-note"><strong>${status}</strong> · 재적 ${legislature.seats_total}석 중 ${majority}석 · 보궐 ${active}곳 가정</p>
        <div class="elections-card-grid">${cards}</div>`;
};

const recountCheckbox = (district, recount) => `<label class="twn-politics-recount">
    <input type="checkbox" data-twn-include="${escapeHtml(district.id)}" checked>
    ${escapeHtml(district.name_ko)} 보궐 실시 가정
    <small>${recount ? source(recount.note_ko, recount.url) : ''}</small>
</label>`;

const scenarioForm = (legislature, recounts) => `<section aria-label="입법원 보궐선거">
    <h4>입법원 보궐선거 시나리오</h4>
    <p class="elections-panel-note">지방 단체장 취임 ${escapeHtml(formatDate(legislature.handover_date))} 예정. 보궐선거일은 미정이며, 지역구 결원 발생일부터 3개월 이내에 투표합니다.</p>
    <p class="elections-panel-note">각 지역구의 승리 정당을 선택하면 모든 보궐 의석이 채워진 뒤의 교섭단체 의석을 계산합니다. 기본값은 기존 의석 유지입니다.</p>
    <form data-twn-scenario>
        ${legislature.districts.filter((district) => district.recount_area_id)
            .map((district) => recountCheckbox(district, recounts[district.recount_area_id])).join('')}
        <div data-twn-scenario-result aria-live="polite">${scenarioResult(legislature)}</div>
        <div class="twn-politics-scroll" tabindex="0" role="region" aria-label="지역구별 보궐선거 가정">
            <table class="elections-race-table">
                <thead><tr><th scope="col">지역구</th><th scope="col">현재</th><th scope="col">2024년 1·2위 격차</th><th scope="col">보궐 승리 정당 가정</th></tr></thead>
                <tbody>${legislature.districts.map((district) => `<tr>
                    <th scope="row"><label for="twn-scenario-${escapeHtml(district.id)}">${escapeHtml(district.name_ko)}</label></th>
                    <td>${escapeHtml(name(district.incumbent_party))}</td>
                    <td>${escapeHtml(district.margin_2024_pp.toFixed(2))}%p</td>
                    <td><select id="twn-scenario-${escapeHtml(district.id)}" data-twn-winner="${escapeHtml(district.id)}">
                        <option value="">기존 의석 유지</option>
                        ${['KMT', 'DPP', 'TPP'].filter((party) => party !== district.incumbent_party)
        .map((party) => `<option value="${party}">${escapeHtml(name(party))}</option>`).join('')}
                        <option value="OTHER">기타·무소속</option>
                    </select></td>
                </tr>`).join('')}</tbody>
            </table>
        </div>
    </form>
    <p class="elections-panel-note">${source('현재 교섭단체 의석', legislature.caucuses_source)} · ${source('보궐 예상 지역구', legislature.districts_source)} · ${source('2024년 득표 격차', legislature.margins_source)} · ${source('보궐선거 법적 근거', legislature.election_law_source)}</p>
</section>`;

export const taiwanPoliticsHtml = (data) => {
    if (!data) return '<p class="elections-panel-note">대만 정치 분석 자료를 불러오지 못했습니다.</p>';
    const rows = taiwanLocalRows(data);
    const focus = focusAreas.flatMap((id) => rows.filter(({ district }) => district.id === id));
    const others = rows.filter(({ district }) => !focusAreas.includes(district.id));
    return `<section class="twn-politics" data-twn-politics>
        <link rel="stylesheet" href="/js/elections/country-explorer/special/taiwan-politics.css">
        <p class="elections-panel-note">${escapeHtml(data.as_of)} 기준</p>
        <section aria-label="지방선거 권력 구도">
            <h4>지방선거 권력 구도</h4>
            <p class="elections-panel-note">11월 28일 개표 집계. 당선인 공식 공고 ${escapeHtml(formatDate(data.local.announcement_date))} 예정.</p>
            ${focus.length ? localTable(focus, '신베이·타이중 단체장과 지방의회') : ''}
            ${others.length ? `<details class="elections-disclosure"><summary>나머지 ${others.length}개 시·현 보기</summary>${localTable(others, '나머지 시·현 단체장과 지방의회')}</details>` : ''}
            ${rows.length ? '' : '<p class="elections-panel-note">단체장 개표 자료를 불러오지 못했습니다.</p>'}
            <p class="elections-panel-note">지방의회 전국 ${escapeHtml(seatList(data.local.council_counts))}석</p>
            <p class="elections-panel-note">${source('지역별 의회 의석', data.local.council_source)} · ${source('중앙선관위 의회 합계', data.local.council_totals_source)} · ${source('당선인 공고 일정', data.local.announcement_url)}</p>
        </section>
        ${scenarioForm(data.legislature, data.local.recounts)}
    </section>`;
};

export const mountTaiwanPolitics = (root, legislature) => {
    const form = root?.querySelector('[data-twn-scenario]');
    if (!form) return;
    const selects = [...form.querySelectorAll('[data-twn-winner]')];
    const checks = [...form.querySelectorAll('[data-twn-include]')];
    const result = form.querySelector('[data-twn-scenario-result]');
    form.addEventListener('change', () => {
        const excluded = new Set(checks.filter((check) => !check.checked).map((check) => check.dataset.twnInclude));
        const winners = {};
        for (const select of selects) {
            const id = select.dataset.twnWinner;
            select.disabled = excluded.has(id);
            winners[id] = select.value;
        }
        result.innerHTML = scenarioResult(legislature, winners, excluded);
    });
};
