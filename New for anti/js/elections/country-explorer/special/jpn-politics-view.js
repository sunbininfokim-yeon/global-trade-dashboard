import { escapeHtml, personLinkHtml } from '../../ui.js';
import { usaPoliticsNewsButton, usaPoliticsPersonSlot } from './usa-politics-news.js?v=19-jpn';

const seatRow = (row) => ({
    name_ja: row.name, person_id: row.person_id, office_ko: row.role, portfolio_ko: row.role,
    party_abbr: row.party_abbr, chamber: row.chamber === 'shugiin' ? 'house_of_representatives'
        : row.chamber === 'sangiin' ? 'house_of_councillors' : null,
    official_url: row.source_url, institution: row.institutions[0],
});

export const japanOfficeView = (country, data) => {
    const roster = (id) => (data.office_rosters?.[id]?.offices || []).map(seatRow);
    const cabinet = roster('cabinet');
    const core = cabinet.filter((row) => ['kantei', 'cas'].includes(row.institution));
    const chambers = ['shugiin', 'sangiin'].flatMap(roster);
    return {
        ...country,
        japan_briefing: data,
        politics_office_overlay: Boolean(cabinet.length || chambers.length),
        executive_live: {
            ...country.executive_live,
            ...(cabinet.length ? {
                core,
                cabinet: cabinet.filter((row) => !core.includes(row)),
            } : {}),
            advisers: roster('advisers'),
        },
        legislature_live: {
            ...country.legislature_live,
            chamber_leadership: ['house_of_representatives', 'house_of_councillors'].flatMap((chamber) => {
                const current = chambers.filter((row) => row.chamber === chamber);
                return current.length ? current : (country.legislature_live?.chamber_leadership || [])
                    .filter((row) => row.chamber === chamber);
            }),
        },
    };
};

export const jpnFactionHtml = (row, data) => {
    if (!data || row.party_abbr !== 'LDP') return '';
    const faction = data.factions_by_person?.[row.person_id];
    if (!faction) return '<span class="elections-person-mark">계파 미확인</span>';
    const label = `${faction.label} · ${faction.as_of} 기준`;
    return `<span class="elections-person-mark">${personLinkHtml(escapeHtml(label), faction.source_url)}</span>`;
};

export const jpnLdpMembersHtml = (chamber, data) => {
    const roster = data?.diet_members?.[chamber]?.filter((row) => row.party_abbr === 'LDP') || [];
    if (!roster.length) return '';
    const published = new Set(data.items.filter((row) => row.stream === 'news')
        .flatMap((row) => row.people.map(({ id }) => id)));
    return `<details class="elections-disclosure">
        <summary>자민당 회파 의원 ${roster.length}명 · 계파</summary>
        <p class="elections-panel-note">정당·회파와 계파는 각각 표시합니다. ‘옛’은 해산 전 소속이며, 표시 기준일과 출처를 함께 제공합니다.</p>
        <ul>${roster.map((row) => `<li>
            ${personLinkHtml(escapeHtml(row.name_ja), row.official_url)} ${jpnFactionHtml(row, data)}
            ${published.has(row.person_id) ? usaPoliticsNewsButton('관련 기사', { person: row.person_id }) : ''}
        </li>`).join('')}</ul>
    </details>`;
};

export const jpnPartyLeadershipHtml = (data) => Object.entries(data?.office_rosters || {})
    .filter(([id]) => id.startsWith('party_'))
    .map(([id, roster]) => `<details class="elections-disclosure">
        <summary>${escapeHtml(data.executive_institutions[id]?.label || id)} 지도부</summary>
        ${usaPoliticsNewsButton('정당 관련 기사', { institution: id })}
        <ul>${roster.offices.map((row) => `<li>${escapeHtml(row.role)} · ${escapeHtml(row.name)}
            ${jpnFactionHtml(row, data)} ${usaPoliticsPersonSlot(row.name)}
        </li>`).join('')}</ul>
    </details>`).join('');
