import { escapeHtml } from '../../ui.js';

const GROUPS = {
    policy: '공식 발표·발언',
    news: '언론 기사',
    reports: '주요 보고서',
};
const PAGE_SIZE = 5;

const countryName = (labels, code) => labels.countries[code] || code;
const regionName = (labels, key) => labels.regions[key] || key;

export const foreignPlaceButton = (label, kind, value) => (
    `<button class="elections-button usa-foreign-place" type="button" data-election-action="usa-foreign-policy"
        data-foreign-kind="${escapeHtml(kind)}" data-foreign-value="${escapeHtml(value)}">${escapeHtml(label)}</button>`
);

export const foreignPolicyMatches = (policy, { kind, value } = {}) => {
    if (!policy) return false;
    if (!value) return true;
    if (kind === 'country') return policy.countries.some(({ code, role }) => code === value && role === 'counterpart');
    if (kind === 'related-country') return policy.countries.some(({ code }) => code === value);
    if (kind === 'region') return policy.policy_regions.includes(value);
    if (kind === 'related-region') {
        return policy.policy_regions.includes(value) || policy.related_regions.some(({ region }) => region === value);
    }
    return false;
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
    const groups = {
        policy: data.items.filter((row) => streamOf(row) === 'policy' && row.foreign_policy),
        news: data.items.filter((row) => streamOf(row) === 'news' && row.foreign_policy),
        reports: (data.major_reports || []).filter((row) => row.foreign_policy),
    };
    const rows = Object.values(groups).flat();
    const countries = places(rows.flatMap(({ foreign_policy }) => foreign_policy.countries
        .filter(({ role }) => role === 'counterpart').map(({ code }) => code)),
    (code) => countryName(labels, code), 'country');
    const featuredRegions = new Set(labels.browse_regions || []);
    const regions = [...featuredRegions].map((key) => foreignPlaceButton(regionName(labels, key), 'region', key)).join('')
        + places(rows.flatMap(({ foreign_policy }) => foreign_policy.policy_regions)
            .filter((key) => !featuredRegions.has(key)), (key) => regionName(labels, key), 'region');
    root.innerHTML = `<div class="usa-foreign-places" aria-label="정책 권역"><span>정책 권역</span>${regions}</div>
        <div class="usa-foreign-places" aria-label="상대·대상국"><span>상대·대상국</span>${countries}</div>
        <details class="elections-disclosure usa-foreign-related" data-foreign-related>
            <summary>관련 국가·지역 보기</summary>
            <div data-foreign-related-output></div>
        </details>
        <div class="usa-foreign-selection">
            <p class="elections-panel-note" data-foreign-selection role="status" tabindex="-1"></p>
            <button class="elections-button" type="button" data-foreign-reset hidden>전체 보기</button>
        </div>
        <div data-foreign-results></div>`;
    const related = root.querySelector('[data-foreign-related-output]');
    const results = root.querySelector('[data-foreign-results]');
    const selectionLabel = root.querySelector('[data-foreign-selection]');
    const reset = root.querySelector('[data-foreign-reset]');
    let selection = initial || {};
    const visible = new Map();

    const refresh = () => {
        const { kind, value } = selection;
        const selected = Object.entries(groups).map(([stream, items]) =>
            [stream, items.filter((row) => foreignPolicyMatches(row.foreign_policy, selection))]);
        const name = kind?.endsWith('region') ? regionName(labels, value) : countryName(labels, value);
        selectionLabel.textContent = value ? `${name} · ${kind?.startsWith('related-') ? '관련 자료' : '직접 연결 자료'}` : '전체 대외 정책';
        reset.hidden = !value;
        related.innerHTML = relatedForeignPlacesHtml(selected.flatMap(([, items]) => items), labels);
        results.innerHTML = selected.map(([stream, items]) => {
            const pageEnd = visible.get(stream) || PAGE_SIZE;
            return `<section class="elections-detail-section" data-foreign-stream="${stream}">
                <h4 class="section-title">${GROUPS[stream]} · ${items.length}건</h4>
                ${items.slice(0, pageEnd).map((row) => itemHtml(row, data, { showRelated: false })).join('')
                    || '<p class="elections-muted">이 범위에 수집된 항목이 없습니다.</p>'}
                ${pageEnd < items.length ? `<button class="elections-button" type="button" data-foreign-more="${stream}">${GROUPS[stream]} 더 보기</button>` : ''}
            </section>`;
        }).join('');
        root.querySelectorAll('[data-foreign-kind]').forEach((button) => button.setAttribute('aria-pressed',
            String(button.dataset.foreignKind === kind && button.dataset.foreignValue === value)));
    };
    root.addEventListener('click', (event) => {
        const place = event.target.closest('[data-foreign-kind]');
        const more = event.target.closest('[data-foreign-more]');
        if (place || event.target === reset) {
            event.stopPropagation();
            selection = place ? { kind: place.dataset.foreignKind, value: place.dataset.foreignValue } : {};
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
