import { escapeHtml, personLinkHtml } from '../../ui.js';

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

function districtCard(entry, watch, states) {
    const [, state, , district] = entry.race_id.split(':');
    const code = `${state}-${district === '00' ? 'AL' : district}`;
    const stateName = states.get(state) || state;
    return `<li class="usa-midterm-media-card"><h6>${escapeHtml(code)} · ${escapeHtml(stateName)} ${district === '00' ? '전역구' : `${Number(district)}구`}</h6>
        <p>${escapeHtml(entry.reason_ko)}</p>
        ${sourceList(entry.source_ids, watch.sources)}
        ${raceButton(entry)}
    </li>`;
}

function personCard(entry, watch, states) {
    const partyClass = entry.party === 'DEM' ? ' is-dem' : entry.party === 'GOP' ? ' is-gop' : '';
    return `<li class="usa-midterm-media-card"><h6><span class="usa-midterm-party${partyClass}">${escapeHtml(entry.party)}</span> ${escapeHtml(entry.name)}</h6>
        <small>${escapeHtml(states.get(entry.state) || entry.state)} · ${OFFICES[entry.office]}</small>
        <p>${escapeHtml(entry.reason_ko)}</p>
        ${sourceList(entry.source_ids, watch.sources)}
        <div class="usa-midterm-media-actions">${raceButton(entry)}${link('공식 프로필', entry.profile_url)}</div>
    </li>`;
}

export function midtermEditorialHtml(watch, governors) {
    if (!watch) return '';
    const states = new Map(governors.map(({ state, state_ko }) => [state, state_ko]));
    const section = (label, entries, unit, render) => entries.length ? `<details class="elections-disclosure">
        <summary>${label} ${entries.length}${unit}</summary>
        <ul class="usa-midterm-media-items">${entries.map((entry) => render(entry, watch, states)).join('')}</ul>
    </details>` : '';
    return `<section class="usa-midterm-analysis" data-midterm-media aria-label="주요 매체 관심 목록">
        <h5>주요 매체가 주목한 지역구·인물</h5>
        <p class="elections-muted">개별 분석·보도가 확인된 항목 · 검토 ${escapeHtml(watch.reviewed_on)}</p>
        ${section('주목 지역구', watch.districts, '곳', districtCard)}
        ${section('주목 의원·당선인', watch.people, '명', personCard)}
    </section>`;
}
