import { escapeHtml, formatDate, personLinkHtml } from '../ui.js';

const DATA_URL = '/public/data/european_parliament_v1.json';
const STYLE_URL = '/js/elections/briefs/european-parliament.css';
const countryNames = new Intl.DisplayNames('ko', { type: 'region' });
const sourceLink = (url, label) => /^https:\/\//.test(url) ? personLinkHtml(escapeHtml(label), url) : '';
const countryName = (code) => countryNames.of(code);
const emptyMessage = '<p class="elections-muted" role="status">유럽의회 자료를 불러오지 못했습니다. 창을 닫고 다시 열어 주세요.</p>';
const signed = (value) => (value > 0 ? `+${value}` : value < 0 ? `−${Math.abs(value)}` : '—');
const addSeats = (values) => values.reduce((sum, value) => sum + value, 0);

let dataPromise;
const loadParliament = () => {
    dataPromise ??= fetch(DATA_URL, { cache: 'no-cache' }).then(async (response) => {
        if (!response.ok) throw new Error('European Parliament data unavailable');
        const data = await response.json();
        if (data.schema !== 'european_parliament_v1') throw new Error('European Parliament schema mismatch');
        return data;
    }).catch(() => {
        dataPromise = null;
        return null;
    });
    return dataPromise;
};

const seatTable = (rows, label, { bars = false } = {}) => `
    <table class="ep-seats" aria-label="${escapeHtml(label)}">
        <thead><tr><th scope="col">정치그룹</th><th scope="col">개원</th><th scope="col">현재</th><th scope="col">증감</th></tr></thead>
        <tbody>${rows.map(({ code, name_ko, color, opening, current }) => `
            <tr>
                <th scope="row"><b class="ep-dot" style="--ep-color:${color}" aria-hidden="true"></b>
                    <span>${escapeHtml(code)} <small>${escapeHtml(name_ko)}</small></span>
                    ${bars ? `<span class="ep-bar" style="--ep-color:${color};--ep-share:${Math.round(current / rows[0].current * 100)}%" aria-hidden="true"></span>` : ''}
                </th>
                <td>${opening}</td><td><strong>${current}</strong></td><td>${signed(current - opening)}</td>
            </tr>`).join('')}</tbody>
    </table>`;

const memberStateList = (states, groups) => `
    <div class="ep-countries">${[...states].sort((a, b) => b.seats - a.seats || a.code.localeCompare(b.code))
        .map(({ code, seats, opening, current }) => `
            <details class="ep-country">
                <summary><span>${escapeHtml(countryName(code))}</span><strong>${addSeats(current)} / ${seats}석</strong></summary>
                ${seatTable(groups.map((group, index) => ({ ...group, opening: opening[index], current: current[index] }))
                    .filter((row) => row.opening || row.current), `${countryName(code)} 정치그룹별 의석`)}
            </details>`).join('')}</div>`;

const person = ({ id, name, country }) => `${personLinkHtml(escapeHtml(name), `https://www.europarl.europa.eu/meps/en/${id}`)}
    <small>${escapeHtml(countryName(country))}</small>`;
const officers = (entries) => `<ol class="ep-people">${entries.map((entry) => `
    <li>${person(entry)} <strong>${escapeHtml(entry.group)}</strong></li>`).join('')}</ol>`;

export const parliamentHtml = ({ checked_on, term, term_label, seats, election, sources, groups, member_states, officers: bureau }) => {
    const caucuses = groups.map((group, i) => ({
        ...group,
        opening: member_states.reduce((sum, member) => sum + member.opening[i], 0),
        current: member_states.reduce((sum, member) => sum + member.current[i], 0),
    })).sort((a, b) => b.current - a.current);
    const filled = caucuses.reduce((sum, group) => sum + group.current, 0);
    const openingYear = election.constitutive_session.slice(0, 4);
    return `<div class="ep-panel">
            <p class="elections-panel-note">제${term}대 · ${escapeHtml(term_label)} · 현황 확인 ${escapeHtml(checked_on)}</p>
            <dl class="ep-stats">
                <div><dt>재적 / 정원</dt><dd>${filled} / ${seats}석</dd></div>
                <div><dt>재적 과반</dt><dd>${Math.floor(filled / 2) + 1}석</dd></div>
                <div><dt>회원국</dt><dd>${member_states.length}개국</dd></div>
                <div><dt>${openingYear}년 투표율</dt><dd>${election.turnout_pct.toFixed(2)}%</dd></div>
            </dl>
            <section class="ep-section">
                <h4>정치그룹별 의석</h4>
                <p class="ep-caption">선거 ${openingYear}년 ${formatDate(election.start)}–${formatDate(election.end)} · 개원 ${formatDate(election.constitutive_session)}</p>
                ${seatTable(caucuses, '유럽의회 정치그룹별 현재·개원 의석', { bars: true })}
                <p class="ep-sources">${sourceLink(sources.current, '현재 의석')} · ${sourceLink(sources.opening, '개원 의석')} · ${sourceLink(sources.turnout, '투표율')}</p>
            </section>
            <details class="ep-section ep-section-details">
                <summary>회원국별 의석</summary>
                ${memberStateList(member_states, groups)}
            </details>
            <section class="ep-section">
                <h4>의장단</h4>
                <div class="ep-president"><span>의장</span> ${person(bureau.president)} <strong>${escapeHtml(bureau.president.group)}</strong></div>
                <details class="ep-subsection"><summary>부의장 ${bureau.vice_presidents.length}명</summary>${officers(bureau.vice_presidents)}</details>
                <details class="ep-subsection"><summary>의원 행정 담당(Quaestors) ${bureau.quaestors.length}명</summary>${officers(bureau.quaestors)}</details>
                <p class="ep-sources">${sourceLink(sources.leadership, '의회조사처 조직표')} · ${sourceLink(sources.bureau, '의장단 명단')}</p>
            </section>
            <details class="ep-section ep-section-details">
                <summary>의장단회의 정치그룹 대표</summary>
                <dl class="ep-representatives">${caucuses.filter((group) => group.representatives.length).map((group) => `
                    <div><dt>${escapeHtml(group.code)}</dt><dd>${group.representatives.map((entry) => `<span>${person(entry)}</span>`).join('')}</dd></div>`).join('')}</dl>
                <p class="ep-sources">${sourceLink(sources.conference, '의장단회의 공식 명단')}</p>
            </details>
        </div>`;
};

export const openEuropeanParliament = async ({ modal, root }) => {
    if (!modal || !root) return;
    modal.open({
        title: '유럽의회',
        body: `<link rel="stylesheet" href="${STYLE_URL}">
            <div data-european-parliament aria-busy="true"><p class="elections-muted" role="status">유럽의회 자료를 불러오는 중입니다.</p></div>`,
    });
    const slot = root.querySelector('[data-european-parliament]');
    if (!slot) return;
    const data = await loadParliament();
    if (!slot.isConnected) return;
    slot.innerHTML = data ? parliamentHtml(data) : emptyMessage;
    slot.removeAttribute('aria-busy');
};
