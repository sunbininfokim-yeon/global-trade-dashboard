import { ukOfficeTitleKo } from './uk-office-titles.js?v=1';

// The briefing snapshot supplies the current names. Keep the board's non-office data.
const seats = (data, source) => data.office_rosters?.[source]?.offices || [];

const personFromSeat = (row, existing = {}) => ({
    ...existing,
    name_en: row.name,
    name_ko: row.status === 'vacant' ? '공석' : existing.name_en === row.name ? existing.name_ko : undefined,
    party_abbr: row.party_abbr || (existing.name_en === row.name ? existing.party_abbr : undefined),
    official_url: row.source_url,
    status: row.status || '',
});

export const politicsOfficeView = (country, data) => {
    if (country.iso3 === 'USA') {
        const executive = country.executive_live || {};
        const cabinet = seats(data, 'us_cabinet');
        const core = seats(data, 'us_executive');
        const portfolioKeys = new Map(Object.entries(data.executive_institutions || {})
            .flatMap(([key, row]) => (row.cabinet_roles || []).map((title) => [title, key])));
        const oldPortfolios = new Map((executive.cabinet || []).map((row) => [
            portfolioKeys.get(row.portfolio_ko?.replace(/ \(직무대행\)$/, '')), row,
        ]));
        const observed = new Set(cabinet.map((row) => row.office_id.replace('cabinet:', '')));
        const coreByTitle = new Map(core.map((row) => [row.office_ko, row]));
        const liveCabinet = cabinet.map((row) => ({
            ...personFromSeat(row, oldPortfolios.get(row.office_id.replace('cabinet:', ''))),
            portfolio_ko: row.portfolio_ko, office_en: row.office_en,
        }));
        return {
            ...country,
            executive_live: {
                ...executive,
                core: (executive.core || []).map((row) => coreByTitle.has(row.office_ko)
                    ? personFromSeat(coreByTitle.get(row.office_ko), row) : row),
                cabinet: [...liveCabinet, ...(executive.cabinet || []).filter((row) =>
                    !observed.has(portfolioKeys.get(row.portfolio_ko?.replace(/ \(직무대행\)$/, ''))))],
            },
            politics_senate_roster_ended: data.office_rosters?.us_senate?.status === 'ended',
            politics_chamber_leaders: { house: seats(data, 'us_house'), senate: seats(data, 'us_senate') },
        };
    }
    if (country.iso3 !== 'GBR') return country;
    const governmentRoster = data.office_rosters?.government;
    const government = seats(data, 'government');
    const executive = country.executive_live || {};
    const adviserRoster = data.office_rosters?.security_adviser;
    const adviser = Object.values(data.people_directory || {}).find((person) =>
        person.roles.some(({ group, role }) => group === 'advisors' && role === '국가안보보좌관'));
    const adviserRole = adviser?.roles.find(({ role }) => role === '국가안보보좌관');
    if (!government.length && !adviserRole) return country;
    const adviserCards = adviserRole ? [{
        name_en: adviser.name, name_ko: adviser.label, office_ko: adviserRole.role, official_url: adviserRole.source_url,
    }] : [];
    const roleLabels = { 1267: '총리', 1313: '제1국무장관·내각부 장관', 34: '재무장관',
        1245: '외무·영연방·개발장관', 74: '내무장관', 691: '국방장관' };
    const ministers = government.map((row) => ({
        id: row.id, name_en: row.name, portfolio_ko: roleLabels[row.id] || ukOfficeTitleKo(row.role),
        office_en: row.role, official_url: row.source_url,
    }));
    const leaders = Object.values(data.people_directory || {}).flatMap((person) =>
        person.roles.filter(({ group }) => group === 'commons' || group === 'lords')
            .map(({ role, source_url }) => ({ name_en: person.name, office_ko: ukOfficeTitleKo(role), office_en: role, official_url: source_url })));
    const primeMinister = government.find((row) => row.id === 1267);
    const oldPersonnel = country.personnel;
    const core = government.length ? ministers.filter((row) => roleLabels[row.id])
        : (executive.core || []).filter((row) => row.office_ko !== adviserRole?.role);
    const sources = government.length
        ? [{ org: 'UK Parliament Members API', as_of: governmentRoster.checked_at?.slice(0, 10), url: governmentRoster.source_url }]
        : (executive.sources || []);
    return {
        ...country,
        politics_office_overlay: Boolean(government.length),
        executive_live: {
            ...executive,
            core: [...core, ...adviserCards],
            cabinet: government.length ? ministers.filter((row) => !roleLabels[row.id]) : executive.cabinet,
            sources: [...sources, ...(adviserRoster?.checked_at ? [{
                    org: 'GOV.UK', as_of: adviserRoster.checked_at.slice(0, 10), url: adviserRoster.source_url,
                }] : [])],
        },
        legislature_live: leaders.length ? { ...country.legislature_live, chamber_leadership: leaders } : country.legislature_live,
        personnel: oldPersonnel && primeMinister ? {
            ...oldPersonnel,
            executive: {
                ...oldPersonnel.executive,
                prime_minister: { name: primeMinister.name, since: primeMinister.since, source_url: primeMinister.source_url },
            },
        } : oldPersonnel,
    };
};
