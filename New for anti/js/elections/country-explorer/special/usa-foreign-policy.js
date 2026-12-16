import { escapeHtml } from '../../ui.js';

const GROUPS = {
    policy: '공식 발표·발언',
    news: '언론 기사',
    reports: '주요 보고서',
};
const PAGE_SIZE = 5;
const MEETING_NAMES = {
    security_council: '국가안보회의',
    emergency_cabinet: '정부 긴급회의',
    emergency_response: '국가 비상대응회의',
};

const countryName = (labels, code) => labels.countries[code] || code;
const regionName = (labels, key) => labels.regions[key] || key;
const itemDate = (row) => row.document_date || row.published_at?.slice(0, 10) || '';

export const foreignPlaceButton = (label, kind, value) => (
    `<button class="elections-button usa-foreign-place" type="button" data-election-action="usa-foreign-policy"
        data-foreign-kind="${escapeHtml(kind)}" data-foreign-value="${escapeHtml(value)}">${escapeHtml(label)}</button>`
);

export const foreignPolicyMatches = (policy, { kind, value, region } = {}) => {
    if (!policy) return false;
    if (region && !policy.policy_regions.includes(region)) return false;
    if (!value) return true;
    if (kind === 'country') return policy.countries.some(({ code, role }) => code === value && role === 'counterpart');
    if (kind === 'related-country') return policy.countries.some(({ code }) => code === value);
    if (kind === 'region') return policy.policy_regions.includes(value);
    if (kind === 'related-region') {
        return policy.policy_regions.includes(value) || policy.related_regions.some(({ region }) => region === value);
    }
    return false;
};

export const foreignMeetingMatches = (meeting, { kind, value, region } = {}) => {
    if (meeting.status === 'cancelled' || (region && !meeting.regions.includes(region))) return false;
    if (!value) return true;
    return kind?.endsWith('region') ? meeting.regions.includes(value) : meeting.country === value;
};

const meetingLink = (source) => {
    try {
        if (new URL(source.url).protocol !== 'https:') return '';
    } catch {
        return '';
    }
    return `<li><span>${source.stream === 'official' ? '공식' : '기사'}</span>
        <a href="${escapeHtml(source.url)}" target="_blank" rel="noopener noreferrer">
            ${escapeHtml(source.publisher)} · ${escapeHtml(source.title)}</a></li>`;
};

const meetingStatus = ({ status, sources }) => {
    if (sources[0]?.stream !== 'official') return status === 'held' ? '개최 보도' : '소집 보도';
    return status === 'held' ? '개최 확인' : '소집 발표';
};

const meetingSection = (meetings, labels, pageEnd) => meetings.length ? `
    <section class="elections-detail-section usa-foreign-meetings" data-foreign-meetings>
        <h4 class="section-title">상대국 주요 회의 · ${meetings.length}건</h4>
        ${meetings.slice(0, pageEnd).map((meeting) => `
            <article class="usa-foreign-meeting" data-foreign-meeting-country="${escapeHtml(meeting.country)}" data-meeting-urgent="${meeting.urgent}">
                <div class="usa-foreign-meeting-header">
                    ${meeting.urgent ? '<span class="usa-foreign-meeting-urgent">긴급</span>' : ''}
                    <strong>${escapeHtml(countryName(labels, meeting.country))} · ${escapeHtml(MEETING_NAMES[meeting.kind])}</strong>
                    ${meeting.incident === 'explosion' ? '<span>폭발 사고 대응</span>' : ''}
                    <span>${meetingStatus(meeting)}</span>
                    <time datetime="${escapeHtml(meeting.date)}">${escapeHtml(meeting.date)}</time>
                </div>
                <ul>${meeting.sources.map(meetingLink).join('')}</ul>
            </article>`).join('')}
        ${pageEnd < meetings.length ? '<button class="elections-button" type="button" data-foreign-more="meetings">주요 회의 더 보기</button>' : ''}
    </section>` : '';

export const regionCountryCodes = (labels, region, rows) => {
    const countries = labels.region_countries?.[region];
    if (countries?.length) return countries;
    return [...new Set(rows.filter(({ foreign_policy }) => foreign_policy.policy_regions.includes(region))
        .flatMap(({ foreign_policy }) => foreign_policy.countries.filter(({ role }) => role === 'counterpart')
            .map(({ code }) => code)))];
};

const places = (entries, name, kind) => [...new Set(entries)]
    .map((key) => [key, name(key)])
    .sort((a, b) => a[1].localeCompare(b[1], 'ko'))
    .map(([key, label]) => foreignPlaceButton(label, kind, key)).join('');

export const relatedForeignPlacesHtml = (rows, labels) => {
    const countries = rows.flatMap((row) => row.foreign_policy.countries);
    const markets = places(countries.filter(({ role }) => role === 'route_or_market').map(({ code }) => code),
        (code) => countryName(labels, code), 'related-country')
        + places(rows.flatMap((row) => row.foreign_policy.related_regions.map(({ region }) => region)),
            (key) => regionName(labels, key), 'related-region');
    const mentions = places(countries.filter(({ role }) => role === 'mentioned').map(({ code }) => code),
        (code) => countryName(labels, code), 'related-country');
    return [markets && `<div class="usa-foreign-places"><span>시장·경유</span>${markets}</div>`,
        mentions && `<div class="usa-foreign-places"><span>자료 속 언급</span>${mentions}</div>`].filter(Boolean).join('')
        || '<p class="elections-muted">이 범위에 표시할 관련 국가·지역이 없습니다.</p>';
};

export const renderUsaForeignPolicy = (root, data, initial, itemHtml, streamOf) => {
    const labels = data.foreign_policy_labels;
    if (!labels) {
        root.innerHTML = '<p role="status" class="elections-muted">대외 정책 분류 자료를 준비 중입니다.</p>';
        return;
    }
    const items = [...data.items, ...(data.foreign_policy_archive || [])]
        .sort((left, right) => itemDate(right).localeCompare(itemDate(left))
            || (right.published_at || '').localeCompare(left.published_at || ''));
    const groups = {
        policy: items.filter((row) => streamOf(row) === 'policy' && row.foreign_policy),
        news: items.filter((row) => streamOf(row) === 'news' && row.foreign_policy),
        reports: (data.major_reports || []).filter((row) => row.foreign_policy),
    };
    const rows = Object.values(groups).flat();
    const meetings = (data.foreign_government_meetings || []).filter((meeting) => foreignMeetingMatches(meeting));
    const countries = places([
        ...rows.flatMap(({ foreign_policy }) => foreign_policy.countries
            .filter(({ role }) => role === 'counterpart').map(({ code }) => code)),
        ...meetings.map(({ country }) => country),
    ], (code) => countryName(labels, code), 'country');
    const featuredRegions = new Set(labels.browse_regions || []);
    const discoveredRegions = [
        ...rows.flatMap(({ foreign_policy }) => foreign_policy.policy_regions),
        ...meetings.flatMap((meeting) => meeting.regions),
    ];
    const regions = [...featuredRegions].map((key) => foreignPlaceButton(regionName(labels, key), 'region', key)).join('')
        + places(discoveredRegions.filter((key) => !featuredRegions.has(key)), (key) => regionName(labels, key), 'region');
    root.innerHTML = `<div class="usa-foreign-places" aria-label="정책 권역"><span>정책 권역</span>${regions}</div>
        <div data-foreign-all-countries><div class="usa-foreign-places" aria-label="상대·대상국">
            <span>상대·대상국</span>${countries}
        </div></div>
        <details class="elections-disclosure" data-foreign-region-countries hidden>
            <summary data-foreign-region-summary></summary>
            <div class="usa-foreign-places" data-foreign-region-members></div>
        </details>
        <details class="elections-disclosure usa-foreign-related" data-foreign-related>
            <summary>관련 국가·지역 보기</summary>
            <div data-foreign-related-output></div>
        </details>
        <div class="usa-foreign-selection">
            <p class="elections-panel-note" data-foreign-selection role="status" tabindex="-1"></p>
            <button class="elections-button" type="button" data-foreign-reset hidden>전체 보기</button>
        </div>
        ${data.foreign_policy_window_days ? `<p class="elections-muted">공식 발표·발언과 언론 기사 · 최근 ${escapeHtml(data.foreign_policy_window_days)}일</p>` : ''}
        <div data-foreign-results></div>`;
    const related = root.querySelector('[data-foreign-related-output]');
    const allCountries = root.querySelector('[data-foreign-all-countries]');
    const regionCountries = root.querySelector('[data-foreign-region-countries]');
    const regionSummary = root.querySelector('[data-foreign-region-summary]');
    const regionMembers = root.querySelector('[data-foreign-region-members]');
    const results = root.querySelector('[data-foreign-results]');
    const selectionLabel = root.querySelector('[data-foreign-selection]');
    const reset = root.querySelector('[data-foreign-reset]');
    let selection = initial || {};
    let displayedRegion;
    const visible = new Map();

    const refresh = () => {
        const { kind, value, region } = selection;
        const activeRegion = kind === 'region' ? value : region;
        if (activeRegion !== displayedRegion) {
            displayedRegion = activeRegion;
            allCountries.hidden = Boolean(activeRegion);
            regionCountries.hidden = !activeRegion;
            regionCountries.open = Boolean(activeRegion);
            if (activeRegion) {
                const memberCodes = regionCountryCodes(labels, activeRegion, rows);
                const memberLabel = labels.region_countries?.[activeRegion]?.length ? '소속 국가·지역' : '자료에 연결된 국가';
                regionSummary.textContent = `${regionName(labels, activeRegion)} ${memberLabel} · ${memberCodes.length}곳`;
                regionMembers.innerHTML = places(memberCodes, (code) => countryName(labels, code), 'country')
                    || '<p class="elections-muted">표시할 국가·지역이 없습니다.</p>';
            }
        }
        const selected = Object.entries(groups).map(([stream, items]) =>
            [stream, items.filter((row) => foreignPolicyMatches(row.foreign_policy, selection))]);
        const name = kind?.endsWith('region') ? regionName(labels, value) : countryName(labels, value);
        const scope = region ? `${regionName(labels, region)} · ${name}` : name;
        selectionLabel.textContent = value
            ? `${scope} · ${kind?.startsWith('related-') ? '관련 자료' : '직접 연결 자료'}`
            : '전체 대외 정책';
        reset.hidden = !value;
        related.innerHTML = relatedForeignPlacesHtml(selected.flatMap(([, items]) => items), labels);
        const selectedMeetings = meetings.filter((meeting) => foreignMeetingMatches(meeting, selection));
        results.innerHTML = meetingSection(selectedMeetings, labels, visible.get('meetings') || PAGE_SIZE)
            + selected.map(([stream, items]) => {
            const pageEnd = visible.get(stream) || PAGE_SIZE;
            return `<section class="elections-detail-section" data-foreign-stream="${stream}">
                <h4 class="section-title">${GROUPS[stream]} · ${items.length}건</h4>
                ${items.slice(0, pageEnd).map((row) => itemHtml(row, data, { showRelated: false })).join('')
                    || '<p class="elections-muted">이 범위에 수집된 항목이 없습니다.</p>'}
                ${pageEnd < items.length ? `<button class="elections-button" type="button" data-foreign-more="${stream}">${GROUPS[stream]} 더 보기</button>` : ''}
            </section>`;
        }).join('');
        root.querySelectorAll('[data-foreign-kind]').forEach((button) => {
            const active = button.dataset.foreignKind === kind && button.dataset.foreignValue === value;
            const activeParent = button.dataset.foreignKind === 'region' && button.dataset.foreignValue === region;
            button.setAttribute('aria-pressed', String(active || activeParent));
        });
    };
    root.addEventListener('click', (event) => {
        const place = event.target.closest('[data-foreign-kind]');
        const more = event.target.closest('[data-foreign-more]');
        if (place || event.target === reset) {
            event.stopPropagation();
            selection = place ? { kind: place.dataset.foreignKind, value: place.dataset.foreignValue } : {};
            if (place && regionMembers.contains(place)) selection.region = displayedRegion;
            visible.clear();
            refresh();
            if (place && !place.isConnected) selectionLabel.focus({ preventScroll: true });
        } else if (more) {
            const stream = more.dataset.foreignMore;
            visible.set(stream, (visible.get(stream) || PAGE_SIZE) + PAGE_SIZE);
            refresh();
        }
    });
    refresh();
};
