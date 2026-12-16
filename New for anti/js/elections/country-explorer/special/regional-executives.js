import { escapeHtml, personLinkHtml } from '../../ui.js';
import { orgBox, orgGrid } from './org-chart.js?v=4';
import { seatLegend } from './hemicycle.js?v=3';

const COUNTRIES = new Set(['GBR', 'FRA']);
const DATA_URL = '/public/data/elections_regional_executives_v1.json';
const COLOR = /^#[0-9a-f]{6}$/i;
const JOINT = '#64748b';
let snapshot;
const profiles = (data) => data?.groups?.flatMap(({ regions }) => regions) || [];
const affiliation = (data, party) => Object.hasOwn(data.parties || {}, party) ? data.parties[party] : null;
const safeUrl = (url) => /^https:\/\//.test(url || '') ? url : '';
const source = (label, url) => personLinkHtml(escapeHtml(label), safeUrl(url));

export const loadRegionalExecutives = async (iso3) => {
    if (!COUNTRIES.has(iso3)) return null;
    snapshot ||= fetch(DATA_URL, { cache: 'no-cache' })
        .then((response) => response.ok ? response.json() : null)
        .then((data) => data?.schema === 'elections_regional_executives_v1' ? data : null)
        .catch(() => null);
    const pending = snapshot;
    const data = await pending;
    if (!data && snapshot === pending) snapshot = undefined;
    const country = data?.countries?.[iso3];
    return country ? { ...country, as_of: data.as_of } : null;
};

export const regionalExecutiveIndex = (data) => new Map(profiles(data)
    .flatMap((region) => region.map_codes.map((code) => [code, region])));

const mapParty = (region) => {
    const parties = new Set(region.offices.map(({ party }) => party));
    return parties.size === 1 ? region.offices[0].party : null;
};

export const regionalExecutiveFill = (data, region) => {
    if (!region?.offices.length) return null;
    const color = affiliation(data, mapParty(region))?.color;
    const hex = COLOR.test(color || '') ? color : JOINT;
    return [1, 3, 5].map((start) => Number.parseInt(hex.slice(start, start + 2), 16)).concat(225);
};

const legend = (data) => {
    const counts = new Map();
    for (const region of profiles(data)) {
        const id = mapParty(region);
        counts.set(id, (counts.get(id) || 0) + 1);
    }
    return seatLegend([...counts].map(([id, count]) => {
        const party = affiliation(data, id);
        return { label: party?.label || '공동 집행부', color: party?.color || JOINT, count };
    }).sort((first, second) => second.count - first.count), '곳');
};

const officeBoxes = (data, region, showRegion) => region.offices.map((office) => {
    const party = affiliation(data, office.party);
    const dot = COLOR.test(party?.color || '')
        ? `<i class="elections-party-dot" aria-hidden="true" style="background:${party.color}"></i>` : '';
    return orgBox({
        ko: showRegion ? region.label_ko : office.title_ko,
        en: showRegion ? office.title_ko : region.label,
        person: office.name,
        personUrl: safeUrl(office.source_url),
        note: office.since ? `취임 ${office.since}` : '',
        badgeHtml: party ? `${dot}${source(party.label, office.party_source_url)}` : '정당 미확인',
    });
});

export const regionalExecutiveLegend = (data) => data ? `
    ${legend(data)}
    <p class="elections-panel-note">${escapeHtml(data.map_note_ko)}</p>` : '';

export const regionalExecutivesHtml = (data) => data ? `
    <p class="elections-panel-note">기준일 ${escapeHtml(data.as_of)} · ${profiles(data).length}개 지역</p>
    ${regionalExecutiveLegend(data)}
    ${data.groups.map((group) => `<section class="elections-detail-section">
        <h4 class="section-title">${escapeHtml(group.label_ko)}</h4>
        ${orgGrid(group.regions.flatMap((region) => officeBoxes(data, region, true)))}
    </section>`).join('')}
    <p class="elections-panel-note">${data.sources.map(({ label, url }) => source(label, url)).join(' · ')}</p>` : '';

export const regionalExecutiveAreaHtml = (data, region) => `
    <p class="section-title">${escapeHtml(region.label_ko)} · ${escapeHtml(region.label)}</p>
    ${orgGrid(officeBoxes(data, region, false))}
    <p class="elections-panel-note">인사 기준일 ${escapeHtml(data.as_of)}</p>`;
