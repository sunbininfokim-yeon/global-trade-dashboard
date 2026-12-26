import { countryEvents, readableSpectrum, screenStatus } from '../data/selectors.js';
import { escapeHtml, formatDate, personLinkHtml, stateLabel } from '../ui.js';
import { usaSections } from './special/usa.js?v=6';
import { mountUsaOpinionPolls, usaOpinionPollsPlaceholder } from './special/usa-opinion-polls.js?v=2';
import { mountUsaElectionResults, usaElectionResults } from './special/usa-election-results.js?v=6';
import { influencerMapHtml, mountInfluencerMap } from './special/usa-influencer-map.js?v=1';
import { influenceCases } from './special/usa-influencers.js?v=4';
import { usaLegislature } from './special/usa-legislature.js?v=27';
import {
    mountInfluenceNews, mountUsaPoliticsNews, mountUsaPoliticsRelated, relatedUsaPoliticsHtml, politicsInstitution, hasPoliticsFeed, franceOfficeCards,
    usaPoliticsNewsPlaceholder, usaPoliticsPersonSlot, usaPoliticsInstitutionSlot, mountUsaPoliticsFocus,
} from './special/usa-politics-news.js?v=usgeo12';
import { UK_DEVOLVED_CHAMBERS, ukDevolvedButton, ukDevolvedChamber, ukWestminsterChamber } from './special/uk-parliament.js?v=1';
import { usaExecutive } from './special/usa-executive.js?v=usgeo10';
import { mountUsaPresidentVoice } from './special/usa-president-voice.js?v=1';
import { japanOfficeView } from './special/jpn-politics-view.js?v=3';
import { chinaOfficeView } from './special/chn-office-view.js?v=2';
import { russianOfficeCards } from './special/rus-politics-view.js';
import { politicsOfficeView } from './special/politics-office-view.js?v=5';
import { usaExecutivePanels } from './special/usa-governors.js?v=2';
import { chinaSections } from './special/china.js';
import { cnMapLegendHtml } from './special/chn-leaders.js';
import { personnelCategories, personnelPartHtml, OFFICE_LABELS } from './special/personnel-roster.js?v=2';
import { regionCardHtml } from './special/region-leaders.js?v=2';
import { regionalExecutivesHtml, regionalExecutiveLegend, regionalExecutiveAreaHtml } from './special/regional-executives.js';
import { isDivided, dividedAuthorityHtml, dividedAuthorityKeys, dividedOverviewCards, campTabs, campHtml, controlMapSummaryHtml } from './special/divided-authority.js?v=2';
import { chnParty, chnMilitary, chnStateCouncil } from './special/chn-org.js?v=4';
import { jpnSections } from './special/jpn.js';
import { jpnExecutive } from './special/jpn-executive.js?v=3';
import { jpnLegislature } from './special/jpn-legislature.js?v=3';
import { jpnFactions } from './special/jpn-factions.js?v=2';
import { jpnSubnational } from './special/jpn-subnational.js';
import { iranSections } from './special/iran.js';
import { raceProgressContent } from './special/race-progress.js?v=2';
import { electionRecordsHtml } from './special/election-records.js?v=3';
import { israelAnalysisPlaceholder, mountIsraelAnalysis } from './special/israel-analysis.js?v=4';
import { mountTaiwanPolitics, taiwanPoliticsHtml, taiwanPoliticsOverview } from './special/taiwan-politics.js';

const isUsaChamber = (country, section) => country.iso3 === 'USA' && ['house', 'senate'].includes(section);
const CHAMBER_ROSTERS = {
    GBR: { house: 'house_of_commons', senate: 'house_of_lords' },
    FRA: { house: 'national_assembly', senate: 'senate' },
};
const chamberRosterKey = (country, section) => CHAMBER_ROSTERS[country.iso3]?.[section];
const SYSTEM_LABEL = { GBR: '입헌군주제·의원내각제', FRA: '이원집정부제' };

const RACE_PROGRESS_TAB = ['선거 진행 상황', 'race_progress'];
const genericSections = [['지도', 'subnational_map'], ['행정부·정부', 'executive'], ['의회', 'legislature'], ['정당', 'factions'], ['일정', 'calendar'], RACE_PROGRESS_TAB];
const POLITICS_NEWS_SECTION = ['뉴스·정책 브리핑', 'politics_news'];
const EUROPE_SECTIONS = [
    ['지도', 'subnational_map'], ['행정부', 'executive'], ['상원', 'senate'], ['하원', 'house'],
    ['지방정부', 'local_gov'], ['정당', 'factions'], RACE_PROGRESS_TAB,
];
const DEVOLVED_TAB = ['자치의회', 'devolved_legislatures'];
const UK_SECTIONS = EUROPE_SECTIONS.flatMap((tab) => tab[1] === 'local_gov' ? [DEVOLVED_TAB, tab] : [tab]);
const hasPoliticsNews = (country) => hasPoliticsFeed(country.iso3);
// USA already declares its own race_progress tab (선거 결과); China/Iran's
// custom tab sets predate this screen, so it's appended here rather than
// duplicated into their own files.
const baseSectionsFor = (iso3) => iso3 === 'USA' ? usaSections
    : iso3 === 'GBR' ? UK_SECTIONS
    : iso3 === 'FRA' ? EUROPE_SECTIONS
    : iso3 === 'ISR' ? [['선거 분석', 'election_analysis'], ...genericSections]
    : iso3 === 'TWN' ? [['정치 분석', 'political_analysis'], ...genericSections]
    : iso3 === 'JPN' ? jpnSections
    // 중국은 경쟁 선거가 없어 같은 race_progress 자리에 당 전체회의 일정을 싣는다
    // -- 탭 이름부터 '선거'가 아니다 (사용자 지시 2026-10-22).
    : iso3 === 'CHN' ? [...chinaSections, ['공산당 회의', 'race_progress']]
    : iso3 === 'RUS' ? [...genericSections, ['군부·안보', 'military']]
    : iso3 === 'IRN' ? [...iranSections, RACE_PROGRESS_TAB]
    : genericSections;

// 인사 명단(public/data/personnel)이 있는 나라는 별도 블록을 만들지 않고, 그 나라에 실제로
// 있는 기관 블록에 이름을 끼워 넣는다: 대통령제는 대통령실, 의원내각제는 총리실,
// 이원집정부제는 대통령실·총리실·행정부가 각각 뜬다. 왕정은 왕실. 의회·지방·정당 성향은
// 기존 의회·지방자치단체·정당 블록으로 간다.
const OFFICE_ORDER = ['leader', 'monarch', 'president', 'pm'];
const officeKey = (cat) => `office_${cat}`;
const LOCAL_TAB = ['지방자치단체', 'local_gov'];
// 갈래 → 그 갈래가 들어갈 블록 키.
const personnelSectionOf = (cat, keys) => {
    if (cat === 'leader' && keys.has('power_structure')) return 'power_structure';
    if (OFFICE_ORDER.includes(cat)) return officeKey(cat);
    if (cat === 'executive' || cat === 'other') return 'executive';
    if (cat === 'legislature') return 'legislature';
    if (cat === 'local') return 'local_gov';
    if (cat === 'orientation') return 'factions';
    return 'executive';
};
const personnelCatsFor = (country, section) => {
    if (!country.personnel) return [];
    const keys = new Set(baseSectionsFor(country.iso3).map(([, key]) => key));
    return [...personnelCategories(country.personnel).keys()].filter((cat) => personnelSectionOf(cat, keys) === section);
};
const personnelPart = (country, section) => {
    if (isDivided(country) && section === 'power_structure') return '';
    const cats = personnelCatsFor(country, section);
    return cats.length ? personnelPartHtml(country.personnel, cats, isDivided(country) ? dividedAuthorityKeys(country) : undefined) : '';
};

// 권력이 갈린 나라: 중국처럼 '권력 구조'를 맨 앞에 두고 대통령실·총리실 블록은 만들지 않는다.
// 쪽마다 별도 대시보드(정부 측 / 반군·경쟁 세력)를 두고, 지도 블록은 통제 지역 요약이다.
// '선거' 블록: 예전 '일정' 블록 자리를 대신한다 (일정은 이 블록 맨 아래로 들어간다).
// 지도 바로 뒤에 둔다. 중국은 경쟁 선거가 없어 붙이지 않는다 (당 회의는 race_progress).
const ELECTIONS_TAB = ['선거', 'elections'];
const withElections = (country, tabs) => {
    const rest = tabs.filter(([, key]) => key !== 'calendar');
    if (country.iso3 === 'CHN') return rest;
    const at = rest.findIndex(([, key]) => key === 'subnational_map');
    rest.splice(at >= 0 ? at + 1 : 0, 0, ELECTIONS_TAB);
    return rest;
};

const sectionsFor = (country) => {
    const tabs = withElections(country, baseTabsFor(country));
    return hasPoliticsNews(country) && !tabs.some(([, key]) => key === POLITICS_NEWS_SECTION[1])
        ? [...tabs, POLITICS_NEWS_SECTION] : tabs;
};

const baseTabsFor = (country) => {
    if (isDivided(country)) {
        return [['지도', 'subnational_map'], ['권력 구조', 'power_structure'], ...campTabs(country), ['의회', 'legislature'], ['일정', 'calendar']];
    }
    const base = baseSectionsFor(country.iso3);
    if (!country.personnel && !CHAMBER_ROSTERS[country.iso3]) return base;
    const keys = new Set(base.map(([, key]) => key));
    const cats = new Set(personnelCategories(country.personnel).keys());
    const offices = OFFICE_ORDER
        .filter((cat) => (cats.has(cat) || Boolean(politicsInstitution(country.iso3, officeKey(cat))))
            && personnelSectionOf(cat, keys) === officeKey(cat))
        .map((cat) => [OFFICE_LABELS[cat], officeKey(cat)]);
    const tabs = [...base];
    const execAt = tabs.findIndex(([, key]) => key === 'executive');
    tabs.splice(execAt >= 0 ? execAt : Math.min(1, tabs.length), 0, ...offices);
    if (cats.has('executive') && !keys.has('executive')) tabs.splice(tabs.findIndex(([, k]) => k === officeKey('pm')) + 1 || 1, 0, ['행정부', 'executive']);
    if (cats.has('local') && !keys.has('local_gov')) {
        const legAt = tabs.findIndex(([, key]) => key === (country.iso3 === 'USA' ? 'house' : 'legislature'));
        tabs.splice(legAt >= 0 ? legAt + 1 : tabs.length, 0, LOCAL_TAB);
    }
    return tabs;
};

// This is presentation-only flattening, not a political calculation or an
// attempt to join missing records.  It lets the common shell surface nested
// public summaries such as legislature_live.summary and state_council.
const values = (object) => {
    const output = [];
    for (const [key, value] of Object.entries(object || {})) {
        if (value === null || value === undefined) continue;
        if (typeof value !== 'object') output.push([key, value]);
        if (Array.isArray(value)) continue;
        if (typeof value === 'object') {
            for (const [childKey, childValue] of Object.entries(value)) {
                if (childValue !== null && childValue !== undefined && typeof childValue !== 'object') {
                    output.push([`${key} · ${childKey}`, childValue]);
                }
            }
        }
        if (output.length >= 8) break;
    }
    return output.slice(0, 8);
};
const partyName = (party) => party?.name_ko || party?.display || party?.name_en || party?.abbr || '불명';
const affiliation = (abbr) => ({ LDP: '자민당', DPK: '더불어민주당', PPP: '국민의힘', IND: '무소속' }[abbr] || abbr || '');
// Returns safe HTML, not plain text: official_url (present on executive_live
// core/cabinet rows for most tracked countries, absent on legislature
// leadership rows) links the name to that person's official page. Callers
// must not escapeHtml() this a second time.
const personLabel = (row) => {
    const label = escapeHtml([row?.name_ko || row?.name_en || row?.name || '불명', affiliation(row?.party_abbr)].filter(Boolean).join(' · '));
    return personLinkHtml(label, row?.official_url);
};

const executiveContent = (country) => {
    const executive = country.executive_live;
    if (!executive) return null;
    const core = executive.core || [];
    const cabinet = executive.cabinet || [];
    const sourceLabels = (executive.sources || []).map((source) => [source.org, source.as_of ? `${source.as_of} 기준` : '공개 명부'].filter(Boolean).join(' · '));
    const coverageNotice = executive.coverage?.includes('source_aged') ? '이 행은 출처 기준일이 오래되어 최신 공식 명부 재확인이 필요합니다.' : '';
    const politicsActions = (row) => country.iso3 === 'GBR'
        ? usaPoliticsPersonSlot(row.name_en) + usaPoliticsInstitutionSlot({ portfolio: row.portfolio_ko || row.office_ko })
        : '';
    return `
        <div class="elections-card-grid">${core.map((row) => `<article class="elections-card"><div class="elections-card-label">${escapeHtml(row.office_ko || row.portfolio_ko || '직책')}</div><div class="elections-card-value">${personLabel(row)}</div>${politicsActions(row)}</article>`).join('')}</div>
        ${cabinet.length ? `<details class="elections-disclosure elections-cabinet-list"><summary>국무위원 ${cabinet.length}명 보기</summary><div class="elections-disclosure-rows">${cabinet.map((row) => `<div><span${row.office_en ? ` title="${escapeHtml(row.office_en)}"` : ''}>${escapeHtml(row.portfolio_ko || '직책')}</span><strong>${personLabel(row)}${politicsActions(row)}</strong></div>`).join('')}</div></details>` : ''}
        ${sourceLabels.length ? `<p class="elections-panel-note">공개 명부: ${escapeHtml(sourceLabels.join(' / '))}</p>` : ''}
        ${coverageNotice ? `<p class="elections-panel-note">${escapeHtml(coverageNotice)}</p>` : ''}
        ${(executive.source_conflicts_excluded || []).length ? `<p class="elections-panel-note">공개 명부 충돌로 이번 행에서는 보류: ${escapeHtml(executive.source_conflicts_excluded.join(', '))}</p>` : ''}
    `;
};

const seatSummary = (label, seats) => {
    const entries = Object.entries(seats || {});
    return entries.length ? `<article class="elections-card"><div class="elections-card-label">${escapeHtml(label)}</div><div class="elections-card-value">${escapeHtml(entries.map(([party, count]) => `${party} ${count}`).join(' · '))}</div></article>` : '';
};

const legislatureContent = (country) => {
    const legislature = country.legislature_live;
    if (!legislature) return null;
    const cards = [
        seatSummary('중의원 정당별 의석', legislature.shugiin_by_party_abbr || legislature.house_composition_wikipedia),
        seatSummary('참의원 정당별 의석', legislature.sangiin_by_abbr),
        seatSummary('국회 정당별 의석', legislature.summary?.by_party_abbr),
    ].filter(Boolean).join('');
    const leaders = legislature.chamber_leadership || legislature.floor_leadership || [];
    return `
        ${cards ? `<div class="elections-card-grid">${cards}</div>` : ''}
        ${leaders.length ? `<details class="elections-disclosure"><summary>의장단·원내지도부 보기</summary><div class="elections-disclosure-rows">${leaders.map((row) => `<div><span${row.office_en ? ` title="${escapeHtml(row.office_en)}"` : ''}>${escapeHtml(row.office_ko || row.office || row.title || row.chamber || '직책')}</span><strong>${personLabel(row)}${country.iso3 === 'GBR' ? usaPoliticsPersonSlot(row.name_en || row.name) : ''}</strong></div>`).join('')}</div></details>` : ''}
        ${!cards && !leaders.length ? '<p class="elections-muted">확보된 공개 의회 요약이 없습니다.</p>' : ''}
    `;
};

const europeanChamber = (country, section) => {
    const key = chamberRosterKey(country, section);
    const roster = country.personnel?.[key];
    const liveLeaders = country.politics_chamber_leaders?.[section];
    const live = liveLeaders?.length ? legislatureContent({ ...country, legislature_live: {
        chamber_leadership: liveLeaders,
    } }) : '';
    const westminster = country.iso3 === 'GBR' && ukWestminsterChamber(country.personnel, section);
    if (westminster) {
        return westminster + (roster.opposition_frontbench?.length ? personnelPartHtml({
            as_of: country.personnel.as_of,
            [key]: { opposition_frontbench: roster.opposition_frontbench, opposition_source_url: roster.opposition_source_url },
        }, ['legislature']) : '');
    }
    if (!roster) return live || null;
    return live + personnelPartHtml({ as_of: country.personnel.as_of, [key]: roster }, ['legislature']);
};

const overview = (country) => (isDivided(country) ? `
    <div class="elections-card-grid">
        ${dividedOverviewCards(country).map(([label, value]) => `<article class="elections-card"><div class="elections-card-label">${escapeHtml(label)}</div><div class="elections-card-value">${escapeHtml(value)}</div></article>`).join('')}
        <article class="elections-card"><div class="elections-card-label">지도 표시</div><div class="elections-card-value">분쟁국 X</div></article>
    </div>` : baseOverview(country));

const baseOverview = (country) => `
    <div class="elections-card-grid">
        <article class="elections-card"><div class="elections-card-label">국가 수반</div><div class="elections-card-value">${escapeHtml(country.head?.name_ko || country.head?.name_en || '불명')}</div></article>
        <article class="elections-card"><div class="elections-card-label">집권 축</div><div class="elections-card-value">${escapeHtml(partyName(country.ruling_party))}</div></article>
        <article class="elections-card"><div class="elections-card-label">정치 지형</div><div class="elections-card-value">${escapeHtml(readableSpectrum(country.map_spectrum))}</div></article>
        <article class="elections-card"><div class="elections-card-label">정치 제도</div><div class="elections-card-value">${escapeHtml(SYSTEM_LABEL[country.iso3] || country.system || '불명')}</div></article>
    </div>`;

const calendar = (country) => {
    const events = countryEvents(country).slice(0, 12);
    return events.length ? `<div class="elections-screen-list">${events.map((event) => `<article class="elections-event"><div class="elections-event-title">${escapeHtml(event.label_ko || event.label_en)}</div><div class="elections-event-meta">${escapeHtml(formatDate(event.date))} · ${escapeHtml(stateLabel(event.status))}</div></article>`).join('')}</div>` : '<p class="elections-muted">공개된 일정 행이 없습니다.</p>';
};

// 선거 블록 = 직위별 선거 기록 + 이 나라의 일정 목록.
const electionsContent = (country) => {
    const records = electionRecordsHtml(country);
    const events = countryEvents(country);
    if (!records && !events.length) return null;
    return `${records || '<p class="elections-muted">이 나라의 선거 기록은 아직 수집되지 않았습니다.</p>'}
        ${events.length ? `<details class="elections-disclosure"${records ? '' : ' open'}><summary>선거 일정 ${events.length}건</summary>${calendar(country)}</details>` : ''}`;
};

const sourceObject = (country, section) => {
    if (section === 'executive') return country.executive_live || country.leadership?.party_state?.state_council || country.head || null;
    if (section === 'legislature') return country.legislature_live || country.legislature || null;
    if (section === 'factions') return country.factions || null;
    if (section === 'power_structure') return country.leadership || null;
    if (section === 'subnational_map') return country.subnational_live?.summary || country.subnational || null;
    if (section === 'race_progress') return country.race_progress || null;
    return null;
};

// Country-specific screens declared by the manifest (CHN's party/state_council/
// military, USA's congress) have no generic equivalent, so they render from the
// country's own module rather than through the shared flattener.
const specialContent = (country, section) => {
    if ((section === 'politics_news' && hasPoliticsNews(country)) || (section === 'foreign_policy' && country.iso3 === 'USA')) return usaPoliticsNewsPlaceholder();
    if (country.iso3 === 'USA' && section === 'opinion_polls') return usaOpinionPollsPlaceholder();
    if (country.iso3 === 'USA' && section === 'influencers') return `<div data-usa-influencers>${influencerMapHtml()}</div>`;
    if (country.iso3 === 'ISR' && section === 'election_analysis') return israelAnalysisPlaceholder();
    if (country.iso3 === 'TWN' && section === 'political_analysis') return taiwanPoliticsHtml(country.taiwan_politics);
    if (section === 'power_structure' && isDivided(country)) return dividedAuthorityHtml(country);
    if (section.startsWith('camp_')) return campHtml(country, section);
    if (section === 'subnational_map' && isDivided(country)) return controlMapSummaryHtml(country);
    if (section === 'race_progress') {
        return country.iso3 === 'USA'
            ? usaElectionResults(country.us_election_results_dashboard, country.us_governor_dashboard, country.us_race_calls)
            : raceProgressContent(country);
    }
    if (section === 'elections') return electionsContent(country);
    if (section === DEVOLVED_TAB[1] && country.iso3 === 'GBR') return ukDevolvedChamber(country.personnel);
    if (section === 'local_gov' && country.regional_executives) {
        const devolvedLink = country.iso3 === 'GBR' && country.personnel?.devolved_legislatures
            ? ukDevolvedButton(null, '자치의회 열기') : '';
        return devolvedLink + regionalExecutivesHtml(country.regional_executives)
            + personnelPartHtml(country.personnel, ['local'], new Set(['devolved', 'england_mayor']));
    }
    if (section === 'local_gov') return personnelPart(country, section) || null;
    if (section.startsWith('office_')) return personnelPart(country, section) || null;
    if (chamberRosterKey(country, section)) return europeanChamber(country, section);
    if (country.iso3 === 'CHN' && section === 'party') return chnParty(country);
    if (country.iso3 === 'RUS' && section === 'military') return '<div data-rus-military></div>';
    if (country.iso3 === 'CHN' && section === 'military') return chnMilitary(country);
    if (country.iso3 === 'CHN' && section === 'state_council') return chnStateCouncil(country);
    if (isUsaChamber(country, section)) return usaLegislature(country, section);
    if (country.iso3 === 'USA' && section === 'executive') {
        return usaExecutivePanels(usaExecutive(country), country.us_governor_dashboard);
    }
    if (country.iso3 === 'JPN' && section === 'executive') return jpnExecutive(country);
    if (country.iso3 === 'JPN' && section === 'legislature') return jpnLegislature(country);
    if (country.iso3 === 'JPN' && section === 'factions') return jpnFactions(country);
    if (country.iso3 === 'JPN' && section === 'subnational_map') return jpnSubnational(country);
    return null;
};

// A screen the manifest calls `disabled` but this module can actually draw --
// 중국 행정부 is built from leadership.*, which the manifest only blesses under
// its own power_structure key -- is not "데이터 수집 예정". Reporting it as such
// while the screen is full of names is the one reading that is definitely
// wrong, so a renderable screen reports 일부 표시 instead. It never upgrades a
// screen the manifest already rates, and never invents content: it only
// believes the renderer that just produced some.
const effectiveStatus = (manifest, country, section) => {
    if (section === 'local_gov' && country.regional_executives) return 'ready';
    if (country.iso3 === 'GBR' && section === DEVOLVED_TAB[1]) {
        return country.personnel?.devolved_legislatures ? 'ready' : 'disabled';
    }
    if (isUsaChamber(country, section)) {
        return country.ui_ready?.congress?.summary ? 'ready' : 'disabled';
    }
    if (country.iso3 === 'USA' && ['opinion_polls', 'influencers'].includes(section)) return 'ready';
    if (country.iso3 === 'USA' && section === 'race_progress') {
        return country.us_election_results_dashboard ? 'partial' : 'disabled';
    }
    if (country.iso3 === 'TWN' && section === 'political_analysis') {
        if (!country.taiwan_politics) return 'disabled';
        return country.taiwan_politics.contest ? 'ready' : 'partial';
    }
    const status = screenStatus(manifest, country.iso3, chamberRosterKey(country, section) ? 'legislature' : section);
    if (status !== 'disabled' || section === 'calendar') return status;
    return specialContent(country, section) || personnelPart(country, section) || politicsInstitution(country.iso3, section)
        ? 'partial' : status;
};

// 기존 블록 내용 뒤에 그 블록 갈래의 인사 명단을 붙인다. 블록 내용이 비어 있거나
// '수집 예정'이어도 인사 명단이 있으면 명단만 보여 준다.
const EMPTY_NOTE = /이 화면은 공개 데이터가 확보되면 연결됩니다|표시할 요약 항목이 없습니다/;
const sectionContent = (country, section, status) => {
    const base = baseSectionContent(country, section, status);
    if (section.startsWith('office_') || section === 'local_gov') return base;
    if (country.politics_office_overlay && ['executive', 'legislature'].includes(section)) return base;
    const part = personnelPart(country, section);
    if (!part) return base;
    return EMPTY_NOTE.test(base) ? part : `${base}${part}`;
};

const baseSectionContent = (country, section, status) => {
    if (section === 'calendar') return calendar(country);
    // Tried before the disabled bail: a renderer that produces content proves
    // the data is there, whatever the manifest says about the screen key.
    const special = specialContent(country, section);
    if (special) return special;
    if (status === 'disabled') return '<p class="elections-muted">이 화면은 공개 데이터가 확보되면 연결됩니다.</p>';
    if (section === 'executive') {
        const live = executiveContent(country);
        if (live) return live;
    }
    if (section === 'legislature') {
        const live = legislatureContent(country);
        if (live) return live;
    }
    const rows = values(sourceObject(country, section));
    return rows.length ? `<div class="elections-card-grid">${rows.map(([key, value]) => `<article class="elections-card"><div class="elections-card-label">${escapeHtml(key.replaceAll('_', ' '))}</div><div class="elections-card-value">${escapeHtml(value)}</div></article>`).join('')}</div>` : '<p class="elections-muted">확보된 공개 데이터 범위에서 표시할 요약 항목이 없습니다.</p>';
};

// The map block is the one that must not be covered: opening a window on top
// of the map to describe the map helps nobody, so it closes the window instead
// and its short subnational summary sits in the right pane permanently.
const MAP_SECTION = 'subnational_map';

export const renderCountryShell = (root, { country, manifest, onBack, modal, host, onRoute, onElectionMode }) => {
    const tabs = sectionsFor(country);
    const hasMapBlock = tabs.some(([, key]) => key === MAP_SECTION);
    let active = null;
    let activeDevolved;

    const screenFor = (key) => manifest?.countries?.[country.iso3]?.screens?.[key];

    const openSection = (key, initialNewsFilters) => {
        host?.roots?.modal?.classList.remove('israel-analysis-host');
        const label = tabs.find(([, tabKey]) => tabKey === key)?.[0] || '';
        const status = effectiveStatus(manifest, country, key);
        const relatedInstitution = politicsInstitution(country.iso3, key);
        const usaResults = country.iso3 === 'USA' && key === 'race_progress';
        const usaForeign = country.iso3 === 'USA' && key === 'foreign_policy';
        const ukWestminster = country.iso3 === 'GBR' && Boolean(chamberRosterKey(country, key));
        const missing = usaResults || ukWestminster ? [] : screenFor(chamberRosterKey(country, key) ? 'legislature' : key)?.missing || [];
        const content = key === DEVOLVED_TAB[1] && activeDevolved
            ? ukDevolvedChamber(country.personnel, activeDevolved) || sectionContent(country, key, status)
            : sectionContent(country, key, status);
        const related = relatedInstitution ? relatedUsaPoliticsHtml(relatedInstitution, country.iso3) : '';
        const officeViewHtml = relatedInstitution ? `<div data-politics-office-view>${content}</div>` : content;
        active = key;
        markActive();
        onRoute?.({ screen: key });
        modal.open({
            title: label,
            subtitle: country.name_ko || country.iso3,
            status: key === 'politics_news' || usaForeign ? '' : stateLabel(status),
            body: ukWestminster ? officeViewHtml + related : related + officeViewHtml,
            footnote: missing.length ? `미확보: ${missing.join(', ')}` : '',
            onClose: () => { host?.roots?.modal?.classList.remove('israel-analysis-host'); active = null; markActive(); onRoute?.({ screen: null }); },
            // The 상임위 chips leave the election module entirely, so the jump
            // goes back out through the host adapter rather than this module
            // reaching into the legacy router itself.
            onAction: (action, dataset) => {
                if (action === 'uk-devolved-chamber') openDevolved(dataset.ukChamber);
                if (action === 'policy-committee') host?.openPolicyCommittee?.(dataset.chamber, dataset.committeeName);
                if (action === 'policy-committees') host?.openPolicyCommittee?.();
                if (action === 'usa-foreign-policy' && country.iso3 === 'USA') {
                    openSection('foreign_policy', { kind: dataset.foreignKind, value: dataset.foreignValue });
                }
                if (action === 'usa-politics-news' && (relatedInstitution || usaResults)) {
                    const { newsPerson, newsTopic, newsStream, newsInstitution, newsFocus } = dataset;
                    openSection('politics_news', {
                        institution: newsInstitution || (newsPerson || newsTopic || newsFocus ? '' : relatedInstitution),
                        stream: newsStream, person: newsPerson, topic: newsTopic, focus: newsFocus,
                    });
                }
            },
        });
        if (usaForeign || (hasPoliticsNews(country) && key === 'politics_news')) {
            mountUsaPoliticsNews(host?.roots?.modal?.querySelector('[data-usa-politics-news]'), initialNewsFilters, country.iso3, key);
        }
        if (relatedInstitution) {
            const modalRoot = host?.roots?.modal;
            const officeView = modalRoot?.querySelector('[data-politics-office-view]');
            if (country.iso3 === 'USA') { mountInfluenceNews(officeView, influenceCases); mountUsaPoliticsFocus(officeView); mountUsaPresidentVoice(officeView); }
            mountUsaPoliticsRelated(modalRoot?.querySelector('[data-usa-politics-related]'), relatedInstitution, country.iso3, (data) => {
                if (!ukWestminster && officeView?.isConnected && data.office_rosters) {
                    if (country.iso3 === 'FRA') {
                        const cards = franceOfficeCards(data, relatedInstitution);
                        if (cards) {
                            const rosterKey = chamberRosterKey(country, key);
                            const roster = country.personnel?.[rosterKey];
                            const snapshot = roster && {
                                ...roster,
                                speaker: undefined,
                                groups: roster.groups?.map(({ leader, president, ...group }) => group),
                            };
                            officeView.innerHTML = cards + (snapshot ? personnelPartHtml({
                                as_of: country.personnel.as_of, [rosterKey]: snapshot,
                            }, ['legislature']) : '');
                        }
                    } else if (country.iso3 === 'RUS') {
                        const cards = russianOfficeCards(data, relatedInstitution);
                        const summary = key === 'legislature' ? legislatureContent({
                            ...country, legislature_live: { ...country.legislature_live, floor_leadership: [], chamber_leadership: [] },
                        }) : '';
                        if (cards) officeView.innerHTML = (summary || '') + cards;
                    } else if (country.iso3 === 'JPN') {
                        officeView.innerHTML = sectionContent(japanOfficeView(country, data), key, status);
                    } else if (country.iso3 === 'CHN') {
                        officeView.innerHTML = sectionContent(chinaOfficeView(country, data), key, status);
                    } else {
                        officeView.innerHTML = sectionContent(politicsOfficeView(country, data), key, status);
                        if (country.iso3 === 'USA') { mountInfluenceNews(officeView, influenceCases); mountUsaPoliticsFocus(officeView); mountUsaPresidentVoice(officeView); }
                    }
                }
            });
        }
        if (country.iso3 === 'USA' && key === 'influencers') mountInfluencerMap(host?.roots?.modal?.querySelector('[data-usa-influencers]'));
        if (country.iso3 === 'USA' && key === 'opinion_polls') {
            mountUsaOpinionPolls(host?.roots?.modal?.querySelector('[data-usa-opinion-polls]'));
        }
        if (usaResults) {
            mountUsaElectionResults(host?.roots?.modal?.querySelector('[data-usa-election-results]'),
                country.us_election_results_dashboard, country.us_governor_dashboard, country.us_race_calls);
            mountUsaPoliticsFocus(host?.roots?.modal?.querySelector('[data-usa-election-results]'));
        }
        if (country.iso3 === 'ISR' && key === 'election_analysis') {
            mountIsraelAnalysis(host?.roots?.modal?.querySelector('[data-israel-analysis]'), country.israel_analysis);
        }
        if (country.iso3 === 'TWN' && key === 'political_analysis') {
            mountTaiwanPolitics(host?.roots?.modal?.querySelector('[data-twn-politics]'), country.taiwan_politics?.legislature);
        }
    };

    const openDevolved = (region) => {
        if (Object.hasOwn(UK_DEVOLVED_CHAMBERS, region)) activeDevolved = region;
        openSection(DEVOLVED_TAB[1]);
        host?.roots?.modal?.querySelector('[data-uk-chamber][aria-pressed="true"]')?.focus();
    };

    const markActive = () => {
        root.querySelectorAll('[data-election-tab]').forEach((button) => {
            button.classList.toggle('is-active', button.dataset.electionTab === active);
        });
    };

    const draw = () => {
        const mapStatus = hasMapBlock ? effectiveStatus(manifest, country, MAP_SECTION) : null;
        root.className = 'panel-section elections-country';
        root.innerHTML = `
            <div class="elections-country-actions"><button class="elections-button" type="button" data-election-back>← 세계 지도</button>
                ${country.iso3 === 'USA' ? '<button class="elections-button" type="button" data-election-mode aria-pressed="false">선거·슈퍼팩</button>' : ''}</div>
            <div class="panel-header"><h2>${escapeHtml(country.name_ko || country.iso3)}</h2><p>확보된 공개 데이터만 표시합니다.</p></div>
            ${overview(country)}
            ${country.iso3 === 'TWN' ? taiwanPoliticsOverview(country.taiwan_politics) : ''}
            <p class="section-title">권력 구조 · 블록을 누르면 지도 위에 펼쳐집니다</p>
            <div class="elections-block-grid">${tabs.map(([label, key]) => {
                const status = effectiveStatus(manifest, country, key);
                return `<button class="elections-block" type="button" data-election-tab="${key}" ${status === 'disabled' ? 'data-election-disabled="1"' : ''}>
                    <span class="elections-block-label">${escapeHtml(label)}</span>
                    <span class="elections-block-state">${['politics_news', 'foreign_policy'].includes(key) ? '공개 피드' : escapeHtml(stateLabel(status))}</span>
                </button>`;
            }).join('')}</div>
            ${country.iso3 === 'CHN' ? cnMapLegendHtml(country.cn_leaders) : ''}
            ${hasMapBlock ? `<section class="elections-detail-section">
                <p class="section-title">지도 요약</p>
                ${regionalExecutiveLegend(country.regional_executives) || sectionContent(country, MAP_SECTION, mapStatus)}
            </section>` : ''}
        `;
        root.querySelector('[data-election-back]')?.addEventListener('click', () => {
            modal.close();
            onBack();
        });
        root.querySelector('[data-election-mode]')?.addEventListener('click', () => { modal.close(); onElectionMode?.(); });
        root.querySelectorAll('[data-election-tab]').forEach((button) => button.addEventListener('click', () => {
            const key = button.dataset.electionTab;
            if (key === MAP_SECTION) {
                // Uncover the map rather than describing it in a window.
                modal.close();
                active = null;
                markActive();
                return;
            }
            openSection(key);
        }));
        markActive();
    };
    draw();
    // The explorer needs this to reopen a screen named in the URL.
    // 지도에서 지역을 누르면: 그 지역 수장 카드 (인사 명단).
    const openArea = (feature, leaders, region) => {
        const p = feature?.properties || {};
        active = null;
        markActive();
        const devolvedLabel = country.iso3 === 'GBR' && country.personnel?.devolved_legislatures?.[region?.id]
            ? UK_DEVOLVED_CHAMBERS[region.id] : null;
        modal.open({
            title: `${p.name_ko || p.name || p.code || '지역'}`,
            subtitle: [country.name_ko || country.iso3, p.type].filter(Boolean).join(' · '),
            status: region || leaders?.length ? '지역 수장' : '지역 수장 자료 없음',
            body: region ? regionalExecutiveAreaHtml(country.regional_executives, region)
                + (devolvedLabel ? ukDevolvedButton(region.id, `${devolvedLabel} 자치의회 열기`) : '')
                : regionCardHtml(country, feature, leaders),
            onAction: (action, dataset) => {
                if (action === 'uk-devolved-chamber') openDevolved(dataset.ukChamber);
            },
        });
    };
    return {
        openSection(key) {
            const lowerChamber = key === 'legislature' && (CHAMBER_ROSTERS[country.iso3] || country.iso3 === 'USA');
            const section = lowerChamber || (country.iso3 === 'USA' && key === 'factions') ? 'house' : key;
            if (tabs.some(([, tabKey]) => tabKey === section)) openSection(section);
        },
        openArea,
    };
};
