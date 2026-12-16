import { escapeHtml, personLinkHtml } from '../../ui.js';
import { usaPoliticsFocusSlot } from './usa-politics-news.js?v=usgeo6';

const SOURCE_TYPE = { pre: '선거 전 평가', post: '선거 후 보도·분석', official: '공식 발표' };
const OFFICES = { house: '연방하원', senate: '연방상원', governor: '주지사' };
const link = (label, url) => /^https:\/\//i.test(url || '') ? personLinkHtml(escapeHtml(label), url) : '';
const raceKey = /^USA:([A-Z]{2}):(house:\d{2}|senate|governor)$/;
let pendingRequest;

export function loadMidtermEditorial() {
    if (!pendingRequest) {
        pendingRequest = fetch('/public/data/usa_midterm_editorial_watchlist_v1.json', { cache: 'no-cache' })
            .then((response) => response.ok ? response.json() : null)
            .then((data) => data?.schema === 'usa_midterm_editorial_watchlist_v1' && data.cycle === 2026 ? data : null)
            .catch(() => null)
            .then((data) => {
                if (!data) pendingRequest = null;
                return data;
            });
    }
    return pendingRequest;
}

function sourceList(ids, sources) {
    const supported = ids.map((id) => sources[id]).filter((source) => source && SOURCE_TYPE[source.kind]);
    return `<ul class="usa-midterm-media-sources">${supported.map((source) => `<li>
        ${link(`${source.publisher} · ${source.label_ko}`, source.url)}
        <small>${SOURCE_TYPE[source.kind]}${source.published_on ? ` · ${escapeHtml(source.published_on)}` : ''}</small>
    </li>`).join('')}</ul>`;
}

function raceButton(entry) {
    const match = raceKey.exec(entry.race_id || '');
    return match ? `<button type="button" class="usa-midterm-jump" data-midterm-select="${match[1]}"
        data-midterm-focus="${escapeHtml(entry.race_id)}">선거 결과 보기</button>` : '';
}

function raceCard(entry, watch, states) {
    const [, state, office, district] = entry.race_id.split(':');
    const stateName = states.get(state) || state;
    const heading = office === 'house'
        ? `${state}-${district === '00' ? 'AL' : district} · ${stateName} ${district === '00' ? '전역구' : `${Number(district)}구`}`
        : `${stateName} ${OFFICES[office]} · ${state}`;
    return `<li class="usa-midterm-media-card" data-midterm-media-state="${escapeHtml(state)}">
        <h6>${escapeHtml(heading)}</h6>
        <p>${escapeHtml(entry.reason_ko)}</p>
        ${sourceList(entry.source_ids, watch.sources)}
        ${raceButton(entry)}
        ${usaPoliticsFocusSlot(entry.race_id)}
    </li>`;
}

function personCard(entry, watch, states) {
    const partyClass = entry.party === 'DEM' ? ' is-dem' : entry.party === 'GOP' ? ' is-gop' : '';
    return `<li class="usa-midterm-media-card" data-midterm-media-state="${escapeHtml(entry.state)}"><h6><span class="usa-midterm-party${partyClass}">${escapeHtml(entry.party)}</span> ${escapeHtml(entry.name)}</h6>
        <small>${escapeHtml(states.get(entry.state) || entry.state)} · ${OFFICES[entry.office]}</small>
        <p>${escapeHtml(entry.reason_ko)}</p>
        ${sourceList(entry.source_ids, watch.sources)}
        <div class="usa-midterm-media-actions">${raceButton(entry)}${link('공식 프로필', entry.profile_url)}</div>
    </li>`;
}

export function midtermEditorialHtml(watch, governors) {
    if (!watch) return '';
    const states = new Map(governors.map(({ state, state_ko }) => [state, state_ko]));
    const statewide = watch.statewide || [];
    const groups = [
        { key: 'house', label: '주목 지역구', entries: watch.districts },
        { key: 'senate', label: '주목 연방상원 선거', entries: statewide.filter(({ race_id }) => race_id.endsWith(':senate')) },
        { key: 'governor', label: '주목 주지사 선거', entries: statewide.filter(({ race_id }) => race_id.endsWith(':governor')) },
        { key: 'people', label: '주목 의원·당선인', entries: watch.people },
    ].filter(({ entries }) => entries.length);
    const covered = new Set(groups.flatMap(({ entries }) => entries.map(({ race_id, state }) => state || race_id.split(':')[1])));
    const coveredStates = [...covered].map((state) => [state, states.get(state) || state])
        .sort((a,b) => a[1].localeCompare(b[1], 'ko'));
    return `<section class="usa-midterm-analysis" data-midterm-media aria-label="주요 매체 관심 목록">
        <h5>주요 매체가 주목한 선거·인물</h5>
        <p class="elections-muted">개별 분석·보도가 확인된 항목 · 검토 ${escapeHtml(watch.reviewed_on)}</p>
        <div class="usa-midterm-media-filters">
            <label>주 <select data-midterm-media-filter="state">
                <option value="">전체 주</option>
                ${coveredStates.map(([state, name]) => `<option value="${escapeHtml(state)}">${escapeHtml(name)} · ${escapeHtml(state)}</option>`).join('')}
            </select></label>
            <label>종류 <select data-midterm-media-filter="group">
                <option value="">전체 종류</option>
                ${groups.map(({ key, label }) => `<option value="${key}">${label}</option>`).join('')}
            </select></label>
        </div>
        <p class="elections-muted" role="status" data-midterm-media-empty hidden>조건에 맞는 항목이 없습니다.</p>
        ${groups.map(({ key, label, entries }) => {
            const render = key === 'people' ? personCard : raceCard;
            const unit = key === 'people' ? '명' : '곳';
            return `<details class="elections-disclosure" data-midterm-media-group="${key}" data-label="${label}" data-unit="${unit}">
                <summary>${label} ${entries.length}${unit}</summary>
                <ul class="usa-midterm-media-items">${entries.map((entry) => render(entry, watch, states)).join('')}</ul>
            </details>`;
        }).join('')}
    </section>`;
}

export function mountMidtermEditorialFilters(root) {
    const section = root.querySelector('[data-midterm-media]');
    if (!section) return;
    const state = section.querySelector('[data-midterm-media-filter="state"]');
    const kind = section.querySelector('[data-midterm-media-filter="group"]');
    const empty = section.querySelector('[data-midterm-media-empty]');
    const groups = section.querySelectorAll('[data-midterm-media-group]');
    section.addEventListener('change', (event) => {
        if (event.target !== state && event.target !== kind) return;
        let total = 0;
        for (const group of groups) {
            let count = 0;
            const groupMatches = !kind.value || group.dataset.midtermMediaGroup === kind.value;
            for (const card of group.querySelectorAll('[data-midterm-media-state]')) {
                const visible = groupMatches && (!state.value || card.dataset.midtermMediaState === state.value);
                card.hidden = !visible;
                count += Number(visible);
            }
            group.hidden = count === 0;
            group.open = Boolean(count && (state.value || kind.value));
            group.querySelector('summary').textContent = `${group.dataset.label} ${count}${group.dataset.unit}`;
            total += count;
        }
        empty.hidden = total > 0;
    });
}
