import { escapeHtml, personLinkHtml } from '../../ui.js';
import { hemicycle, seatLegend, seatingOrder } from './hemicycle.js?v=3';
import { usaPoliticsPersonSlot } from './usa-politics-news.js?v=usgeo9';

export const UK_DEVOLVED_CHAMBERS = {
    scotland: '스코틀랜드',
    wales: '웨일스',
    northern_ireland: '북아일랜드',
};

const WESTMINSTER_CHAMBERS = {
    house: { key: 'house_of_commons', title: '하원(서민원)' },
    senate: { key: 'house_of_lords', title: '상원(귀족원)', note: '법안 심사에 참여할 자격이 있는 의원의 집계입니다.' },
};

const PALETTES = [
    ['#dc2626', [['Labour', '노동당'], ['Scottish Labour', '스코틀랜드 노동당'], ['Welsh Labour', '웨일스 노동당']]],
    ['#2563eb', [['Conservative', '보수당'], ['Scottish Conservative and Unionist Party', '스코틀랜드 보수당'], ['Welsh Conservatives', '웨일스 보수당']]],
    ['#f59e0b', [['Liberal Democrat', '자유민주당'], ['Scottish Liberal Democrats', '스코틀랜드 자유민주당'], ['Welsh Liberal Democrats', '웨일스 자유민주당']]],
    ['#06b6d4', [['Reform UK', '영국개혁당']]],
    ['#eab308', [['Scottish National Party', '스코틀랜드국민당']]],
    ['#16a34a', [['Plaid Cymru', '플라이드 컴리']]],
    ['#15803d', [['Sinn Féin', '신페인']]],
    ['#4ade80', [['Green Party', '녹색당'], ['Scottish Green Party', '스코틀랜드 녹색당'], ['Wales Green Party', '웨일스 녹색당']]],
    ['#d97706', [['Democratic Unionist Party', '민주연합당']]],
    ['#67e8f9', [['Ulster Unionist Party', '얼스터연합당']]],
    ['#a3e635', [['Social Democratic & Labour Party', '사회민주노동당'], ['Social Democratic and Labour Party', '사회민주노동당']]],
    ['#fde047', [['Alliance', '북아일랜드 연합당'], ['Alliance Party', '북아일랜드 연합당']]],
    ['#7c3aed', [['Traditional Unionist Voice', '전통연합주의자의 목소리']]],
    ['#f43f5e', [['People Before Profit Alliance', '이윤보다 사람 연합']]],
    ['#fb7185', [['Your Party', '유어파티']]],
    ['#818cf8', [['Restore Britain', '리스토어 브리튼']]],
    ['#c4b5fd', [['Crossbench', '크로스벤치']]],
    ['#d8b4fe', [['Bishops', '주교 의원']]],
    ['#60a5fa', [['Conservative Independent', '보수 성향 무소속']]],
    ['#94a3b8', [['Independent', '무소속'], ['Non-affiliated', '무소속']]],
    ['#e2e8f0', [['Speaker', '의장'], ['Lord Speaker', '의장'], ['No Party Affiliation', '무당적 의장']]],
];
const GROUPS = new Map(PALETTES.flatMap(([color, names]) => names.map(([name, label]) => [name, { label, color }])));
const groupOf = (name) => GROUPS.get(name) || { label: name, color: '#94a3b8' };

const sourceLink = (label, url) => personLinkHtml(escapeHtml(label), /^https:\/\//.test(url || '') ? url : null);
const partyDot = (color) => `<i class="elections-party-dot" aria-hidden="true" style="background:${color}"></i>`;

const leaderRows = (rows, withNews) => `<div class="elections-disclosure-rows elections-leader-rows">${rows.map((row) => {
    const slotName = row.name.replace(/^Sir /, '');
    return `<div>
        <span>${escapeHtml(row.role)}</span>
        <strong>${sourceLink(row.name, row.official_url || row.source_url)}</strong>
        ${withNews ? usaPoliticsPersonSlot(slotName) : ''}
    </div>`;
}).join('')}</div>`;

const chamberHtml = ({ title, rows, date, source, basis, presiding, leadership, note, majority, withNews }) => {
    const groups = rows.map(({ name, seats }) => ({ name, ...groupOf(name), count: seats }))
        .sort((first, second) => second.count - first.count);
    const diagram = seatingOrder(groups);
    const total = groups.reduce((sum, group) => sum + group.count, 0);
    return `
        <section class="elections-detail-section">
            <h4 class="section-title">${escapeHtml(title)}</h4>
            <div class="elections-chamber-quadrants">
                <section class="elections-quadrant">
                    <h5 class="section-title">정당·교섭단체별 의석</h5>
                    ${hemicycle(diagram, { dotRadius: total > 300 ? 1.05 : 2.1 })}
                    ${seatLegend(groups)}
                    <p class="elections-panel-note">점 하나가 의석 한 자리입니다.</p>
                    <p class="elections-panel-note">${sourceLink([date, basis].filter(Boolean).join(' · '), source)}${majority ? ` · 과반 ${majority}석` : ''}</p>
                    ${note ? `<p class="elections-panel-note">${note}</p>` : ''}
                </section>
                ${presiding.length ? `<section class="elections-quadrant">
                    <h5 class="section-title">의장단</h5>
                    ${leaderRows(presiding, withNews)}
                </section>` : ''}
            </div>
            ${leadership.length ? `<h5 class="section-title">정당·교섭단체 지도부</h5>
                <div class="elections-party-card-grid">${groups.map(({ name, label, color, count }) => {
                    const leaders = leadership.filter((row) => row.party === name);
                    return leaders.length ? `<section class="elections-party-card">
                        <h6 class="elections-party-card-head">${partyDot(color)}${escapeHtml(label)}<span>${count}석</span></h6>
                        ${leaderRows(leaders, withNews)}
                    </section>` : '';
                }).join('')}</div>` : ''}
        </section>`;
};

export const ukWestminsterChamber = (personnel, section) => {
    const chamber = WESTMINSTER_CHAMBERS[section];
    const record = personnel?.[chamber?.key];
    if (!record?.parties?.length) return '';
    return chamberHtml({
        title: chamber.title, rows: record.parties, date: record.composition_as_of,
        source: record.list_view_url || record.source_url, basis: '의석 집계',
        note: record.working_majority
            ? `정부의 실질 과반 여유 ${escapeHtml(record.working_majority)}표 · 의장단과 불참 신페인 의원을 고려한 공식 수치`
            : chamber.note,
        presiding: record.presiding_officers || record.speaker_and_deputies || [],
        leadership: record.leadership || [], withNews: true,
    });
};

export const ukDevolvedButton = (region, label, selected = null) => `
    <button type="button" class="elections-button"
        data-election-action="uk-devolved-chamber"${region ? ` data-uk-chamber="${escapeHtml(region)}"` : ''}
        ${selected === null ? '' : `aria-pressed="${selected}"`}>${escapeHtml(label)}</button>`;

export const ukDevolvedChamber = (personnel, requested) => {
    const chambers = Object.entries(UK_DEVOLVED_CHAMBERS)
        .filter(([key]) => personnel?.devolved_legislatures?.[key]);
    const selection = chambers.find(([key]) => key === requested) || chambers[0];
    if (!selection) return '';
    const [key, title] = selection;
    const record = personnel.devolved_legislatures[key];
    return `
        <div class="elections-window-switch" role="group" aria-label="자치의회 선택">
            ${chambers.map(([region, label]) => ukDevolvedButton(region, label, region === key)).join('')}
        </div>
        ${chamberHtml({
            title: `${title} 자치의회`, rows: record.current || record.parties || [],
            date: record.election || record.as_of, source: record.source_url,
            basis: record.election ? '총선 결과' : '의석 집계', majority: record.majority,
            note: record.power_sharing_source_url ? sourceLink('공동정부 구성 방식', record.power_sharing_source_url) : '',
            presiding: record.presiding_officers || [], leadership: record.leadership || [],
        })}`;
};
