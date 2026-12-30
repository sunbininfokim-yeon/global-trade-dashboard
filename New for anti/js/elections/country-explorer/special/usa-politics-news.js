import { escapeHtml, personLinkHtml } from '../../ui.js';
import { foreignPlaceButton, relatedForeignPlacesHtml, renderUsaForeignPolicy } from './usa-foreign-policy.js?v=4';
import { ukOfficeTitleKo } from './uk-office-titles.js?v=1';
import { matchesUsaPoliticsFocus, usaPoliticsFocusLabels } from './usa-politics-focus.js';

const PAGE_SIZE = 15;
const GROUPS = {
    white_house: '백악관',
    agencies: '연방 부처',
    congress: '의회',
    parties: '정당 발표',
};
const STREAMS = { policy: '공식 발표·발언', reports: '주요 보고서', news: '언론 기사', x_news: '트위터(X) 보도', social: '소셜 게시물' };
const PRESS_PERSPECTIVES = {
    left: '진보 성향', center_left: '중도진보 성향', center: '중도 성향', center_right: '중도보수 성향', right: '보수 성향',
    taiwan_pan_blue: '친국민당 성향 · 범람', taiwan_pan_green: '친민진당 성향 · 범록',
    russian_domestic: '러시아 국내 매체', russian_exile: '러시아어 국외 매체',
    party_media: '중국 당 기관지', state_media: '중국 국영 매체', hong_kong_media: '홍콩 매체',
    public: '공영방송', business: '경제 전문지', wire: '통신사', unrated: '성향 근거 미등록',
};
const INSTITUTIONS = {
    white_house: '백악관·행정부',
    treasury: '재무부',
    state_department: '국무부',
    congress: '연방 의회',
    senate: '연방 상원',
    house: '연방 하원',
};
const UK_INSTITUTIONS = { government: '영국 정부·내각', no10: '다우닝가 10번지 총리실', parliament: '영국 의회', commons: '하원', lords: '상원', party_leadership: '정당 지도부' };
const FRANCE_INSTITUTIONS = {
    elysee: '엘리제 대통령실', matignon: '마티뇽 총리실', government: '프랑스 정부·내각',
    parliament: '프랑스 의회', assembly: '프랑스 하원', senate: '프랑스 상원', party_leadership: '정당 지도부',
};
const FRANCE_GROUPS = {
    elysee: ['presidency', 'elysee_staff'], matignon: ['premiership', 'matignon_staff'],
    government: ['ministers'], assembly: ['assembly'], senate: ['senate'],
    parliament: ['assembly', 'senate'], party_leadership: ['parties'],
};
const CHINA_INSTITUTIONS = {
    ccp: '중국공산당', state_council: '국무원', npc: '전국인민대표대회', cmc: '중앙군사위원회·군부',
};
const RUSSIA_INSTITUTIONS = {
    government: '대통령실·정부', kremlin: '크렘린 대통령실', parliament: '러시아 연방의회',
    party_leadership: '러시아 정당 지도부', military_security: '군부·안보',
};
const COUNTRY_FEEDS = {
    RUS: {
        schema: 'rus_politics_news_v1', institutions: RUSSIA_INSTITUTIONS,
        streams: { policy: STREAMS.policy, reports: STREAMS.reports, news: STREAMS.news },
        groups: { agencies: '정부·공공기관', congress: '연방의회' },
        sections: { executive: 'government', office_president: 'kremlin', office_pm: 'government',
            legislature: 'parliament', factions: 'party_leadership', military: 'military_security' },
        personScopes: { government: ['executive', 'cabinet', 'bank'], kremlin: ['executive'],
            parliament: ['duma', 'council'], party_leadership: ['parties'], military_security: ['military', 'intelligence'] },
    },
    JPN: {
        schema: 'jpn_politics_news_v1',
        institutions: { government: '총리관저·내각', parliament: '일본 국회', party_leadership: '주요 정당' },
        streams: { policy: STREAMS.policy, reports: STREAMS.reports, news: STREAMS.news },
        groups: { agencies: '정부·공공기관', congress: '국회' },
        sections: { executive: 'government', legislature: 'parliament', factions: 'party_leadership' },
        personScopes: { government: ['cabinet', 'advisers', 'boj'], parliament: ['shugiin', 'sangiin'], party_leadership: ['parties'] },
    },
    CHN: {
        schema: 'chn_politics_news_v1', institutions: CHINA_INSTITUTIONS,
        streams: { policy: STREAMS.policy, reports: STREAMS.reports, news: STREAMS.news },
        groups: { agencies: '공식 기관', congress: '전국인민대표대회' },
        sections: { party: 'ccp', state_council: 'state_council', military: 'cmc' },
        personScopes: { ccp: ['party', 'party_secretaries'], state_council: ['council', 'ministers', 'party_secretaries', 'bank', 'npc'], cmc: ['military'] },
        fed: false,
    },
    USA: {
        schema: 'usa_politics_news_v1', institutions: INSTITUTIONS, streams: STREAMS, groups: GROUPS,
        sections: { executive: 'white_house', senate: 'senate', house: 'house' },
    },
    GBR: {
        schema: 'gbr_politics_news_v1', institutions: UK_INSTITUTIONS,
        streams: { policy: STREAMS.policy, reports: STREAMS.reports, news: STREAMS.news },
        groups: { agencies: '정부·공공기관', congress: '의회' },
        sections: { executive: 'government', office_pm: 'no10', house: 'commons', senate: 'lords',
            legislature: 'parliament', factions: 'party_leadership' },
    },
    FRA: {
        schema: 'fra_politics_news_v1', institutions: FRANCE_INSTITUTIONS,
        streams: { policy: STREAMS.policy, reports: STREAMS.reports, news: STREAMS.news },
        groups: { agencies: '정부·공공기관', congress: '의회' }, personScopes: FRANCE_GROUPS,
        sections: { executive: 'government', office_president: 'elysee', office_pm: 'matignon',
            legislature: 'parliament', house: 'assembly', senate: 'senate', factions: 'party_leadership' },
    },
};
export const hasPoliticsFeed = (country) => Boolean(COUNTRY_FEEDS[country]);
export const politicsInstitution = (country, section) => COUNTRY_FEEDS[country]?.sections[section];
const KINDS = {
    briefing: '브리핑·성명',
    fact_sheet: '팩트시트',
    presidential_action: '대통령 조치',
    executive_order: '행정명령',
    proclamation: '대통령 포고',
    memorandum: '대통령 각서',
    nomination: '지명·임명 발표',
    law_signed: '법률 서명 발표',
    statement: '공식 발표',
    agency_release: '부처 보도자료',
    agency_report: '부처 보고서',
    official_report: '공식 발간물',
    readout: '회담·통화 결과',
    remarks: '연설·성명',
    transcript: '브리핑·회담 원문',
    official_publication: '공식 기고·연설',
    official_video: '공식 영상',
    federal_rule: '연방관보 · 최종 규정',
    federal_proposed_rule: '연방관보 · 규정안',
    federal_notice: '연방관보 · 공고',
    federal_presidential_document: '연방관보 · 대통령 문서',
    congressional_record: '의회의사록',
    parliament_bill: '의회 법안',
    party_statement: '정당 발표',
    news: '보도',
    analysis: '해설',
    opinion: '논평',
    social_post: '원 계정 게시물',
};
// A name found only in the article body or the publisher's RSS blurb is a
// passing mention, not a story about that person: shown last and labelled.
const WEAK_BASIS = new Set(['article', 'rss']);
const isWeakMatch = (entry) => WEAK_BASIS.has(entry.basis);
const weakFor = (row, person) => row.people.filter((entry) => entry.id === person).every(isWeakMatch);
export const orderForPerson = (rows, person) => (person
    ? [...rows.filter((row) => !weakFor(row, person)), ...rows.filter((row) => weakFor(row, person))]
    : rows);
// Only the US screen leads with the Fed; elsewhere Fed coverage is an aside
// and stays out of the unfiltered list.
const fedOnly = (row) => row.institutions?.length && row.institutions.every((key) => key === 'federal_reserve');
const PERSON_MATCH = { issuer: ' 발표', author: ' 작성', search: ' 검색 연관', role: ' 직책 일치' };
const MATCH_BASIS = { headline: '기사 제목', rss: '발행처 RSS 설명', article: '기사 원문', verified: '수동 원문 확인' };
const GENRES = { news: '보도', analysis: '해설', opinion: '논평' };
const SOURCE_STATUS = {
    ok: '수집 확인', stale: '이전 자료 표시 중', unavailable: '최근 수집 자료 없음',
    verified: '공식 원문 확인', not_checked: '자동 수집 미확인', inactive: '현직 변경으로 수집 종료',
};
const dateTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'medium', timeStyle: 'short' });
const dateLabel = (value) => value && Number.isFinite(Date.parse(value)) ? dateTime.format(new Date(value)) : '';

// Reports about what US officials wrote on X, one or two per subject (scripts/us_executive/x_news.py),
// as items of this feed so that search, person and institution filters work on them.
export const xNewsItems = ({ stories }, data) => {
    const ids = new Map(Object.entries(data.people_directory || {}).flatMap(([id, person]) => person.names.map((name) => [nameKey(name), id])));
    const seats = Object.values(data.office_rosters || {}).flatMap((roster) => roster.offices || []);
    return stories.flatMap((story) => {
        const id = ids.get(nameKey(story.name));
        const institutions = [...new Set(seats.filter((seat) => id && seat.person_id === id).flatMap((seat) => seat.institutions || []))];
        return story.articles.map((article, index) => ({
            id: `${story.id}-${index}`, stream: 'x_news', group: 'media', kind: 'news', title: article.title, title_ko: article.ko,
            url: article.url, publisher: article.outlet, document_date: article.date, topics: [],
            institutions: institutions.length ? institutions : ['white_house'],
            people: id ? [{ id }] : [], official: id ? '' : `${story.name} · ${story.office}`,
            others: index ? 0 : story.outlets - story.articles.length, x_post: index ? null : story.post,
        }));
    });
};
const fetchXNews = async (data) => {
    try {
        const response = await fetch('/public/data/us_executive/x_news_v1.json', { cache: 'no-cache', signal: AbortSignal.timeout(10000) });
        return response.ok ? xNewsItems(await response.json(), data) : [];
    } catch {
        return [];
    }
};

const fetchFeed = async (country) => {
    const { schema } = COUNTRY_FEEDS[country];
    const response = await fetch(`/public/data/${schema}.json`, {
        cache: 'no-store',
        signal: AbortSignal.timeout(10000),
    });
    if (!response.ok) throw new Error('Feed request failed');
    const data = await response.json();
    if (data?.schema !== schema || data.country !== country || !Array.isArray(data.items) || !Array.isArray(data.sources)) {
        throw new Error('Unexpected feed schema');
    }
    if (country === 'USA') data.items = [...data.items, ...await fetchXNews(data)];
    return data;
};

// The related sections and the full panel read the same snapshot.
const cachedFeeds = new Map();
const load = (country) => {
    const cached = cachedFeeds.get(country);
    if (cached && Date.now() < cached.expiresAt) return cached.response;
    const response = fetchFeed(country).catch((error) => {
        if (cachedFeeds.get(country)?.response === response) cachedFeeds.delete(country);
        throw error;
    });
    cachedFeeds.set(country, { response, expiresAt: Date.now() + 60000 });
    return response;
};

const streamOf = (row) => row.stream || ({ media: 'news', social: 'social' }[row.group] || 'policy');
const matchesInstitution = (row, institution) => {
    if (institution === 'no10') return row.source_ids?.includes('no10') === true;
    const scopes = row.institutions || [
        ...(row.group === 'white_house' ? ['white_house'] : []),
        ...(row.group === 'congress' ? ['congress'] : []),
        ...(row.source_ids?.some((id) => id === 'speaker' || id === 'house-majority') ? ['house'] : []),
    ];
    if (scopes.includes(institution)) return true;
    if (institution === 'white_house') return scopes.includes('treasury') || scopes.includes('state_department');
    if (institution === 'congress') return scopes.includes('house') || scopes.includes('senate');
    return row.kind === 'congressional_record' && (institution === 'house' || institution === 'senate');
};

const searchWords = (text) => String(text || '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
    .split(/[^\p{L}\p{N}]+/u).filter(Boolean);
const matchesSearch = (row, query, people, geography = {}) => {
    const terms = searchWords(query);
    if (!terms.length) return true;
    const names = row.people.map(({ id }) => people[id] || id);
    const fed = matchesInstitution(row, 'federal_reserve') ? 'Fed Federal Reserve FOMC Réserve fédérale 연준 미국 연방준비제도' : '';
    const countries = (row.foreign_policy?.countries || []).map(({ code }) => geography.countries?.[code] || code);
    const regions = (row.foreign_policy?.policy_regions || []).map((key) => geography.regions?.[key] || key);
    const text = searchWords([row.title, row.title_ko, row.publisher, fed, ...names, ...countries, ...regions].join(' ')).join(' ');
    return terms.every((term) => text.includes(term));
};

export const filterUsaPolitics = (items, {
    stream, institution, group, person, topic, genre, country, perspective, query, focus, policyRegion, counterpart,
    personLabels = {}, foreignPolicyLabels = {},
} = {}) => items.filter((row) => (
    (!stream || streamOf(row) === stream)
    && (!institution || matchesInstitution(row, institution))
    && (!group || row.group === group)
    && (!person || row.people.some((entry) => entry.id === person))
    && (!topic || row.topics.some((entry) => entry.topic === topic))
    && (!genre || row.kind === genre)
    && (!perspective || (row.press_perspective || 'unrated') === perspective)
    && (!query || matchesSearch(row, query, personLabels, foreignPolicyLabels))
    && (!focus || matchesUsaPoliticsFocus(row, focus))
    && (!policyRegion || row.foreign_policy?.policy_regions.includes(policyRegion))
    && (!counterpart || row.foreign_policy?.countries.some(({ code, role }) => code === counterpart && role === 'counterpart'))
    && (!country || row.countries?.includes(country))
));

const optionList = (choices, prompt) => `<option value="">${escapeHtml(prompt)}</option>${Object.entries(choices)
    .map(([value, label]) => `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`).join('')}`;
const institutionOptions = (institutions, catalog = {}, reportPublishers = {}) => {
    const choices = { ...institutions };
    for (const [key, row] of Object.entries(catalog)) {
        if (!['cabinet', 'eop'].includes(row.group)) choices[key] = row.label;
    }
    for (const [key, publisher] of Object.entries(reportPublishers)) choices[key] = publisher.label;
    const primary = Object.fromEntries(Object.entries(choices).filter(([key]) => !['cabinet', 'eop'].includes(catalog[key]?.group)));
    const groups = [['eop', '백악관 조직'], ['cabinet', institutions === UK_INSTITUTIONS ? '내각·부처' : '연방 내각·부처']];
    return optionList(primary, '전체 기관') + groups.map(([group, label]) => {
        const options = Object.entries(catalog).filter(([, row]) => row.group === group).map(
            ([key, row]) => `<option value="${escapeHtml(key)}">${escapeHtml(row.label)}</option>`
        ).join('');
        return options ? `<optgroup label="${label}">${options}</optgroup>` : '';
    }).join('');
};
const personOptions = ({ person_labels, person_groups, people_directory, office_terms = [] }) => {
    if (!people_directory || !person_groups) return optionList(person_labels, '전체 인물');
    const retired = new Set(office_terms.filter((row) => row.until).map((row) => row.person_id));
    const option = (id, label) => `<option value="${escapeHtml(id)}">${escapeHtml(label)}</option>`;
    const groups = new Map(Object.keys(person_groups).map((group) => [group, []]));
    for (const [id, person] of Object.entries(people_directory)) {
        groups.get(person.roles[0]?.group)?.push(option(id, person.label));
    }
    return '<option value="">전체 인물</option>' + [...groups].filter(([, rows]) => rows.length).map(([group, rows]) => (
        `<optgroup label="${escapeHtml(person_groups[group])}">${rows.join('')}</optgroup>`
    )).join('') + Object.entries(person_labels).filter(([id]) => !people_directory[id] && !retired.has(id))
        .map(([id, label]) => option(id, label)).join('');
};
const safeUrl = (url) => {
    try {
        const parsed = new URL(url);
        const npcHttp = parsed.protocol === 'http:' && parsed.hostname === 'www.npc.gov.cn'
            && !parsed.port && !parsed.username && !parsed.password;
        return parsed.protocol === 'https:' || npcHttp ? escapeHtml(parsed.href) : '';
    } catch {
        return '';
    }
};

export const socialAccountHtml = ({ platform, handle }, label = '') => {
    if (!/^[a-z0-9_]{1,30}$/i.test(handle || '')) return '';
    const base = { x: 'https://x.com/', truth: 'https://truthsocial.com/@' }[platform];
    if (!base) return '';
    const text = [label, platform === 'x' ? 'X' : 'Truth Social', '@' + handle].filter(Boolean).join(' · ');
    return `<a class="usa-politics-social-link" href="${base}${handle}" target="_blank" rel="noopener noreferrer">${escapeHtml(text)} ↗</a>`;
};

const socialAccountsHtml = (data, institution, person) => {
    const accounts = (data.social_accounts || []).filter((account) => (
        (!person || account.person === person) && (!institution || account.institution === institution
            || (institution === 'white_house' && data.executive_institutions?.[account.institution])
            || (institution === 'congress' && ['house', 'senate'].includes(account.institution)))
    ));
    if (!accounts.length) return '';
    const links = accounts.map((account) => socialAccountHtml(account, account.person
        ? data.person_labels?.[account.person]
        : data.executive_institutions?.[account.institution]?.label || INSTITUTIONS[account.institution]));
    return `<div class="usa-politics-social-accounts">${links.join('')}</div>`;
};

const GEOGRAPHY_BASIS = { headline: '제목 국가 분류', source_summary: '발행처 요약 국가 분류', verified: '공식 원문 확인', report_catalog: '보고서 대상국' };
const foreignPolicyHtml = (policy, labels, showRelated) => {
    if (!policy || !labels) return '';
    const regions = policy.policy_regions.filter((region) => !policy.policy_regions.some((child) => labels.parents?.[child] === region));
    const regionButtons = regions.map((key) => foreignPlaceButton(labels.regions[key] || key, 'region', key)).join('');
    const counterpartButtons = policy.countries.filter(({ role }) => role === 'counterpart').map(({ code }) =>
        foreignPlaceButton(labels.countries[code] || code, 'country', code)).join('');
    const hasRelated = policy.related_regions.length || policy.countries.some(({ role }) => role !== 'counterpart');
    return `<div class="elections-event-meta" data-policy-geography>
        ${regionButtons ? `<div class="usa-foreign-places"><span>정책 권역</span>${regionButtons}</div>` : ''}
        ${counterpartButtons ? `<div class="usa-foreign-places"><span>상대·대상국</span>${counterpartButtons}</div>` : ''}
        ${showRelated && hasRelated ? `<details class="usa-politics-news-evidence">
            <summary>관련 국가·지역</summary>${relatedForeignPlacesHtml([{ foreign_policy: policy }], labels)}</details>` : ''}</div>`;
};

export const usaPoliticsItemHtml = (row, { person_labels, topic_labels, report_country_labels = {}, foreign_policy_labels, country }, { showRelated = true } = {}) => {
    const url = safeUrl(row.url);
    const title = escapeHtml(row.title_ko || row.title);
    const labels = row.topics.map(({ topic }) => escapeHtml(topic_labels[topic] || topic));
    const people = row.people.map((entry) => (isWeakMatch(entry)
        ? `<span class="usa-politics-weak-match">${escapeHtml(person_labels[entry.id] || entry.id)} · 본문 언급</span>`
        : escapeHtml((person_labels[entry.id] || entry.id) + (PERSON_MATCH[entry.match] || ''))));
    const topicEvidence = row.topics.filter((entry) => entry.evidence.length).map(({ topic, evidence }) => (
        `<li>${escapeHtml(topic_labels[topic] || topic)} · ${escapeHtml(evidence.join(', '))}</li>`
    ));
    const personEvidence = row.people.filter(({ basis, term }) => MATCH_BASIS[basis] && term)
        .map(({ id, basis, term, match }) => `<li>${escapeHtml(person_labels[id] || id)} · ${MATCH_BASIS[basis]} · ${match === 'role' ? '직책' : '이름'} ${escapeHtml(term)}</li>`);
    const geoEvidence = (row.foreign_policy?.countries || []).filter(({ role }) => role !== 'mentioned')
        .map(({ term, basis }) => `<li>${escapeHtml(GEOGRAPHY_BASIS[basis] || '국가 분류')} · ${escapeHtml(term)}</li>`);
    const evidence = [...personEvidence, ...topicEvidence, ...geoEvidence].join('');
    const original = row.kind === 'official_video' ? '공식 영상 보기'
        : url.startsWith('https://news.google.com/') ? '기사 링크 · Google News 경유' : '원문';
    const pressLabel = row.press_perspective === 'state_media' && row.publisher_domain?.endsWith('.ru')
        ? '러시아 국영 매체' : PRESS_PERSPECTIVES[row.press_perspective || 'unrated'];
    const pressUrl = safeUrl(row.press_source_url);
    const pressBadge = streamOf(row) === 'news'
        ? (pressUrl ? `<a href="${pressUrl}" title="${escapeHtml(row.press_basis || '매체 분류 근거')}"
              target="_blank" rel="noopener noreferrer">${escapeHtml(pressLabel)} ↗</a>` : escapeHtml(pressLabel))
        : '';
    const foreign = { USA: '미국', CHN: '중국', RUS: '러시아' }[row.press_country];
    const meta = [escapeHtml(row.publisher), foreign ? `해외 보완 · ${foreign}` : '', pressBadge, escapeHtml(KINDS[row.kind] || ''),
        escapeHtml(row.document_date || dateLabel(row.published_at))].filter(Boolean);
    const countries = (row.countries || []).map((key) => escapeHtml(report_country_labels[key] || key));
    return `<article class="elections-event">
        <div class="elections-event-meta">${meta.join(' · ')}</div>
        <div class="elections-event-title">${url
            ? `<a href="${url}" target="_blank" rel="noopener noreferrer" title="${original}">${title} ↗</a>` : title}</div>
        <div class="elections-event-meta">${[...labels.map((label, i) => i ? label : `<strong>${label}</strong>`), ...people, ...countries].join(' · ')}</div>
        ${row.official || row.others ? `<div class="elections-event-meta">${[row.official, row.others ? `같은 내용 ${row.others}곳 더 보도` : ''].filter(Boolean).map(escapeHtml).join(' · ')}</div>` : ''}
        ${row.x_post ? `<details class="usa-politics-news-evidence"><summary>X에 쓴 글 (@${escapeHtml(row.x_post.handle)})</summary>
            <p>${escapeHtml(row.x_post.ko || row.x_post.text)}</p><a href="${safeUrl(row.x_post.url)}" target="_blank" rel="noopener noreferrer">X에서 보기 ↗</a></details>` : ''}
        ${country === 'USA' ? foreignPolicyHtml(row.foreign_policy, foreign_policy_labels, showRelated) : ''}
        ${evidence ? `<details class="usa-politics-news-evidence"><summary>분류 근거</summary><ul>${evidence}</ul></details>` : ''}
    </article>`;
};

const creditHtml = (data, stream) => data.search_through && stream === 'news'
    ? `<p class="elections-panel-note">기사 검색: <a href="https://www.gdeltproject.org/" target="_blank" rel="noopener noreferrer">GDELT Project ↗</a>. 제목과 링크만 싣고, 기사 권리는 각 언론사에 있습니다.</p>` : '';

export const sourcesHtml = (data, stream, institution) => {
    const specific = data.executive_institutions?.[institution];
    const sources = data.sources.filter((source) => streamOf(source) === stream
        && (institution === 'no10' ? source.id === 'no10' : !specific || source.institutions?.includes(institution)));
    if (!sources.length) return creditHtml(data, stream);
    return `${creditHtml(data, stream)}<details class="elections-disclosure">
        <summary>수집 출처 ${sources.length}개</summary>
        <ul class="usa-politics-news-sources">${sources.map((source) => {
            const url = safeUrl(source.feed_url);
            const label = escapeHtml(source.label);
            const details = [SOURCE_STATUS[source.status], `${source.item_count}건`,
                source.title_only_count ? `제목 확인 ${source.title_only_count}건` : '', dateLabel(source.last_success_at)].filter(Boolean);
            return `<li>${url ? `<a href="${url}" target="_blank" rel="noopener noreferrer">${label} ↗</a>` : label}
                <span>${details.map(escapeHtml).join(' · ')}</span></li>`;
        }).join('')}</ul>
    </details>`;
};

export const usaPoliticsNewsPlaceholder = () => '<section data-usa-politics-news><p role="status" class="elections-muted">정치 뉴스 피드를 불러오는 중입니다.</p></section>';

const render = (root, data, initial) => {
    const settings = COUNTRY_FEEDS[data.country];
    const updated = dateLabel(data.updated_at);
    const isOld = Date.now() - Date.parse(data.updated_at) > 86400000;
    const partial = data.sources.some((source) => ['stale', 'unavailable'].includes(source.status));
    const pending = data.sources.some((source) => source.status === 'not_checked');
    const status = [updated ? `수집 ${updated} KST` : '', isOld ? '24시간 이상 지난 스냅샷' : '',
        partial ? '일부 출처의 최신 자료 확인 필요' : '',
        pending ? '일부 출처의 자동 수집 미확인' : ''].filter(Boolean).join(' · ');
    let stream = Object.hasOwn(settings.streams, initial.stream) ? initial.stream : 'policy';
    const geography = data.country === 'USA' ? data.foreign_policy_labels : null;
    const geographyRows = geography ? [...data.items, ...(data.major_reports || [])] : [];
    const counterpartCodes = new Set(geographyRows.flatMap((row) => (row.foreign_policy?.countries || [])
        .filter(({ role }) => role === 'counterpart').map(({ code }) => code)));
    const regionCodes = new Set(geographyRows.flatMap((row) => row.foreign_policy?.policy_regions || []));
    const geoOptions = (labels, active, prompt) => optionList(Object.fromEntries(Object.entries(labels)
        .filter(([key]) => active.has(key)).sort((a, b) => a[1].localeCompare(b[1], 'ko'))), prompt);
    const fedButtons = `<div class="usa-politics-agency-links">
            <button class="elections-button" type="button" data-fed-stream="news">미 연준 기사</button>
            <button class="elections-button" type="button" data-fed-stream="policy">미 연준 공식 발언·발표</button>
        </div>`;
    root.innerHTML = `<div class="usa-politics-streams" role="group" aria-label="콘텐츠 유형">
            ${Object.entries(settings.streams).map(([key, label]) => `<button class="elections-button" type="button"
                aria-pressed="${key === stream}" data-news-stream="${key}">${label}</button>`).join('')}
        </div>
        ${data.country === 'USA' ? fedButtons : ''}
        <p class="elections-panel-note">${escapeHtml(status)}</p>
        <p class="elections-panel-note" data-press-note hidden>${data.country === 'JPN'
            ? '일본 언론을 우선 수집합니다. 국내 기사로 채워지지 않은 경우 미국·중국·러시아 매체를 보완합니다.'
            : data.country === 'CHN'
                ? '대만 매체의 친국민당·친민진당 표시는 공개 연구에 근거한 매체의 편집 성향입니다.'
            : '매체 표기는 공개 평가의 대상과 범위를 따릅니다. 기사별 정치 입장은 별도로 판단합니다.'}</p>
        <p class="elections-panel-note" data-x-news-note hidden>장관·부장관·국장급이 X에 쓴 글을 다룬 보도입니다. 같은 글이나 같은 주제의 기사는 대표 기사 1~2건만 싣습니다.</p>
        <div class="usa-politics-news-filters">
            <label>검색<input name="query" type="search" placeholder="${settings.fed === false ? '인물, 제목, 기관' : '인물, 제목, 연준'}"></label>
            ${data.country === 'USA' ? `<label data-stream-filter="news">의회·선거 관심 주제<select name="focus">${optionList(usaPoliticsFocusLabels, '전체')}</select></label>` : ''}
            <label>기관<select name="institution"></select></label>
            <label data-stream-filter="policy">출처<select name="group">${optionList(settings.groups, '전체 출처')}</select></label>
            <label data-people-filter>인물<select name="person">${personOptions(data)}</select></label>
            <label>주제<select name="topic">${optionList(data.topic_labels, '전체 주제')}</select></label>
            ${geography ? `<label data-stream-filter="policy news reports">상대·대상국<select name="counterpart">
                ${geoOptions(geography.countries, counterpartCodes, '전체 상대국')}</select></label>
                <label data-stream-filter="policy news reports">정책 권역<select name="policyRegion">
                ${geoOptions(geography.regions, regionCodes, '전체 권역')}</select></label>` : ''}
            <label data-stream-filter="news">매체 성향·유형<select name="perspective">${optionList(Object.fromEntries(Object.entries(PRESS_PERSPECTIVES).filter(([key]) =>
                data.items.some((row) => streamOf(row) === 'news' && (row.press_perspective || 'unrated') === key))), '전체 매체')}</select></label>
            <label data-stream-filter="news">보도 유형<select name="genre">${optionList(GENRES, '전체 유형')}</select></label>
            ${data.report_country_labels && !geography ? `<label data-stream-filter="reports">대상 국가<select name="country">${optionList(data.report_country_labels, '전체 대상 국가')}</select></label>` : ''}
        </div>
        ${data.country === 'USA' || settings.fed === false ? '' : `<div class="usa-politics-fed-aside"><span>참고 · 미국</span>${fedButtons}</div>`}
        <div data-news-institution-info></div>
        <div data-news-social-accounts></div>
        <div data-news-sources></div>
        <p class="elections-panel-note" data-news-count role="status"></p>
        <div data-news-items></div>
        <button class="elections-button" type="button" data-news-more>더 보기</button>`;

    const filters = [...root.querySelectorAll('select, input[type="search"]')];
    const streamButtons = [...root.querySelectorAll('[data-news-stream]')];
    const streamFilters = [...root.querySelectorAll('[data-stream-filter]')];
    const items = root.querySelector('[data-news-items]');
    const count = root.querySelector('[data-news-count]');
    const more = root.querySelector('[data-news-more]');
    const institutionFilter = root.querySelector('[name="institution"]');
    const personFilter = root.querySelector('[data-people-filter]');
    for (const filter of ['person', 'topic', 'focus']) {
        const input = root.querySelector(`[name="${filter}"]`);
        if (input) input.value = initial[filter] || '';
    }
    let visible = PAGE_SIZE;
    const update = () => {
        const values = Object.fromEntries(filters.filter((el) => !el.disabled).map((el) => [el.name, el.value]));
        const reports = stream === 'reports';
        const scope = data.report_publishers?.[values.institution] || data.executive_institutions?.[values.institution];
        const official = scope && safeUrl(reports ? scope.url || scope.official_url : scope.official_url);
        root.querySelector('[data-news-institution-info]').innerHTML = official
            ? `<p class="elections-panel-note"><a href="${official}" target="_blank" rel="noopener noreferrer">${escapeHtml(scope.label)} 공식 페이지 ↗</a></p>`
            : '';
        root.querySelector('[data-news-sources]').innerHTML = reports ? '' : sourcesHtml(data, stream, values.institution);
        root.querySelector('[data-news-social-accounts]').innerHTML = stream === 'social'
            ? socialAccountsHtml(data, values.institution, values.person) : '';
        const matched = filterUsaPolitics(reports ? data.major_reports || [] : data.items, { ...values, stream, personLabels: data.person_labels, foreignPolicyLabels: geography });
        const scoped = data.country !== 'USA' && !values.institution && !values.query ? matched.filter((row) => !fedOnly(row)) : matched;
        const filtered = orderForPerson(scoped, values.person);
        items.innerHTML = filtered.slice(0, visible).map((row) => usaPoliticsItemHtml(row, data)).join('')
            || '<p class="elections-muted">조건에 맞는 항목이 없습니다.</p>';
        count.textContent = `${reports ? '공식 원문 확인' : `최근 ${stream === 'x_news' ? 90 : data.window_days}일`} · ${filtered.length}건`;
        more.hidden = visible >= filtered.length;
    };
    const setStream = (next, institution = institutionFilter.value) => {
        stream = next;
        visible = PAGE_SIZE;
        const reports = stream === 'reports';
        institutionFilter.innerHTML = institutionOptions(settings.institutions, data.executive_institutions, reports ? data.report_publishers : {});
        institutionFilter.value = institution;
        if (institutionFilter.selectedIndex < 0) institutionFilter.value = '';
        personFilter.hidden = reports;
        personFilter.querySelector('select').disabled = reports;
        root.querySelector('[data-press-note]').hidden = stream !== 'news';
        root.querySelector('[data-x-news-note]').hidden = stream !== 'x_news';
        streamButtons.forEach((button) => button.setAttribute('aria-pressed', String(button.dataset.newsStream === stream)));
        streamFilters.forEach((label) => {
            label.hidden = !label.dataset.streamFilter.split(' ').includes(stream);
            label.querySelector('select').disabled = label.hidden;
        });
        update();
    };
    streamButtons.forEach((button) => button.addEventListener('click', () => {
        if (button.dataset.newsStream !== stream) setStream(button.dataset.newsStream);
    }));
    root.querySelectorAll('[data-fed-stream]').forEach((button) => button.addEventListener('click', () => {
        filters.forEach((filter) => { filter.value = ''; });
        setStream(button.dataset.fedStream, 'federal_reserve');
    }));
    filters.forEach((filter) => filter.addEventListener(filter.type === 'search' ? 'input' : 'change', () => {
        visible = PAGE_SIZE;
        update();
    }));
    more.addEventListener('click', () => {
        visible += PAGE_SIZE;
        update();
    });
    setStream(stream, initial.institution || '');
};

const ensureStyle = () => {
    if (document.getElementById('usa-politics-news-css')) return;
    const css = document.createElement('link');
    css.id = 'usa-politics-news-css';
    css.rel = 'stylesheet';
    css.href = new URL('./usa-politics-news.css?v=11', import.meta.url).href;
    document.head.append(css);
};

export const usaPoliticsNewsButton = (label, { stream = 'news', person = '', topic = '', institution = '', focus = '' } = {}) => (
    `<button class="elections-button" type="button" data-election-action="usa-politics-news"
        data-news-stream="${escapeHtml(stream)}" data-news-person="${escapeHtml(person)}"
        data-news-topic="${escapeHtml(topic)}" data-news-institution="${escapeHtml(institution)}"
        data-news-focus="${escapeHtml(focus)}">${escapeHtml(label)}</button>`
);

export const usaPoliticsFocusSlot = (focus) => Object.hasOwn(usaPoliticsFocusLabels, focus)
    ? `<div class="usa-politics-focus" data-usa-politics-focus="${escapeHtml(focus)}">
        ${usaPoliticsNewsButton(`${usaPoliticsFocusLabels[focus]} 기사`, { focus })}
        <div data-usa-politics-focus-preview role="status"></div>
    </div>` : '';

export const mountUsaPoliticsFocus = async (root) => {
    const slots = [...(root?.querySelectorAll('[data-usa-politics-focus]') || [])];
    if (!slots.length) return;
    try {
        const data = await load('USA');
        for (const slot of slots) {
            if (!slot.isConnected) continue;
            const focus = slot.dataset.usaPoliticsFocus;
            const rows = filterUsaPolitics(data.items, { stream: 'news', focus }).slice(0, 2);
            const preview = slot.querySelector('[data-usa-politics-focus-preview]');
            preview.innerHTML = rows.map((row) => {
                const url = safeUrl(row.url);
                return url ? `<p class="elections-panel-note"><a href="${url}" target="_blank" rel="noopener noreferrer">${escapeHtml(row.title_ko || row.title)} ↗</a>
                    · ${escapeHtml(row.publisher)} · ${escapeHtml(dateLabel(row.published_at))}</p>` : '';
            }).filter(Boolean).join('') || `<p class="elections-panel-note">최근 ${escapeHtml(data.window_days || 30)}일 수집 기사 없음</p>`;
        }
    } catch {
        slots.forEach((slot) => {
            if (slot.isConnected) slot.querySelector('[data-usa-politics-focus-preview]').textContent = '기사를 불러오지 못했습니다.';
        });
    }
};

const PEOPLE_BY_INSTITUTION = {
    white_house: ['executive', 'cabinet', 'deputies', 'advisors', 'envoys', 'counterparts', 'central_bank'],
    senate: ['senate', 'party'],
    house: ['house', 'party'],
    government: ['executive', 'cabinet', 'advisors', 'central_bank'],
    no10: ['executive', 'advisors'],
    commons: ['commons'], lords: ['lords'],
    parliament: ['commons', 'lords', 'parties', 'shadow'],
    party_leadership: ['parties', 'shadow'],
};
const nameKey = (name) => String(name || '').replace(/^(?:Rep|Sen)\.\s+/i, '')
    .normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().match(/[\p{L}\p{N}]+/gu)?.join(' ') || '';

export const usaPoliticsPersonSlot = (name) => name ? (
    `<span class="usa-politics-person-slot" data-usa-news-person-name="${escapeHtml(name)}"></span>`
) : '';

export const usaPoliticsInstitutionSlot = ({ office = '', portfolio = '' }) => office || portfolio ? (
    `<span class="usa-politics-institution-slot" data-usa-news-office="${escapeHtml(office)}"
        data-usa-news-portfolio="${escapeHtml(portfolio)}"></span>`
) : '';

const mountExecutiveInstitutions = (root, data) => {
    if (!data.executive_institutions) return;
    const byOffice = new Map();
    const byPortfolio = new Map();
    for (const [key, row] of Object.entries(data.executive_institutions)) {
        for (const office of row.office_codes || []) byOffice.set(office, key);
        for (const portfolio of row.cabinet_roles || []) byPortfolio.set(portfolio, key);
    }
    root.closest('.elections-modal-body')?.querySelectorAll('[data-usa-news-office]').forEach((slot) => {
        const key = byOffice.get(slot.dataset.usaNewsOffice) || byPortfolio.get(slot.dataset.usaNewsPortfolio);
        if (!key) return;
        const label = data.executive_institutions[key].label;
        slot.innerHTML = usaPoliticsNewsButton(`${label} 공식 자료`, { stream: 'policy', institution: key });
        if (data.major_reports?.some((row) => row.institutions.includes(key))) {
            slot.insertAdjacentHTML('beforeend', usaPoliticsNewsButton('주요 보고서', { stream: 'reports', institution: key }));
        }
        for (const roster of Object.values(data.office_rosters || {})) {
            for (const deputy of roster.offices.filter((entry) => entry.group === 'deputies' && entry.person_id && entry.institutions[0] === key)) {
                const label = data.person_labels[deputy.person_id] || deputy.name;
                slot.insertAdjacentHTML('beforeend', usaPoliticsNewsButton(`${deputy.role} ${label}`, {
                    person: deputy.person_id, stream: data.items.some((item) => streamOf(item) === 'policy'
                        && item.people.some(({ id }) => id === deputy.person_id)) ? 'policy' : 'news',
                }));
            }
        }
        const deputyReview = { state_department: 'us_deputy_state', treasury: 'us_deputy_treasury',
            defense: 'us_deputy_defense', commerce: 'us_deputy_commerce', ustr: 'us_deputy_ustr' };
        const deputyRoster = data.office_rosters?.[deputyReview[key]];
        if (deputyRoster?.status === 'unavailable') {
            slot.insertAdjacentHTML('beforeend', '<span class="usa-politics-no-news">부장관급 현직 명부 확인 대기</span>');
        }
        for (const account of data.social_accounts || []) {
            if (account.institution === key && !account.person) {
                slot.insertAdjacentHTML('beforeend', socialAccountHtml(account));
            }
        }
    });
};

const renderRelatedPeople = (root, data, institution) => {
    if (!data.people_directory || !data.person_groups) return;
    const directory = Object.entries(data.people_directory);
    const scopes = (COUNTRY_FEEDS[data.country]?.personScopes || PEOPLE_BY_INSTITUTION)[institution] || [];
    const mediaMatches = new Set(data.items.filter((row) => streamOf(row) === 'news')
        .flatMap((row) => row.people.map(({ id }) => id)));
    const policyMatches = new Set(data.items.filter((row) => streamOf(row) === 'policy')
        .flatMap((row) => row.people.map(({ id }) => id)));
    const pickStream = (id) => policyMatches.has(id) ? 'policy' : 'news';

    const related = directory.filter(([, person]) => person.roles.some(({ group }) => scopes.includes(group)));
    const slotPeople = data.country === 'GBR' && ['commons', 'lords'].includes(institution) ? directory : related;
    const byName = new Map(slotPeople.flatMap(([id, person]) => person.names.map((name) => [nameKey(name), [id, person]])));
    root.closest('.elections-modal-body')?.querySelectorAll('[data-usa-news-person-name]').forEach((slot) => {
        const match = byName.get(nameKey(slot.dataset.usaNewsPersonName));
        if (!match) return;
        const [id, person] = match;
        const official = policyMatches.has(id);
        slot.innerHTML = official ? usaPoliticsNewsButton(`${person.label} 공식 발표·발언`, { person: id, stream: 'policy' }) : '';
        if (mediaMatches.has(id)) {
            slot.insertAdjacentHTML('beforeend', usaPoliticsNewsButton(`${person.label} 관련 뉴스`, { person: id, stream: 'news' }));
        } else if (!official) {
            slot.insertAdjacentHTML('beforeend', `<span class="usa-politics-no-news">최근 ${escapeHtml(String(data.window_days || 30))}일 기사 없음</span>`);
        }
        for (const account of data.social_accounts || []) {
            if (account.person === id) slot.insertAdjacentHTML('beforeend', socialAccountHtml(account));
        }
        if (id === 'trump' && data.items.some((row) => streamOf(row) === 'social' && row.people.some((entry) => entry.id === id))) {
            slot.insertAdjacentHTML('beforeend', usaPoliticsNewsButton('트럼프 소셜 게시물', { person: id, stream: 'social' }));
        }
    });
    const target = root.querySelector('[data-usa-politics-directory]');
    if (!target || !related.length) return;
    const rosterNames = { government: '정부 내각', security_adviser: '국가안보보좌관', shadow: '그림자 내각', us_cabinet: '내각',
        ...FRANCE_INSTITUTIONS, ...CHINA_INSTITUTIONS, us_executive: '대통령실', us_deputy_state: '국무부 부장관',
        us_deputy_treasury: '재무부 부장관', us_deputy_defense: '국방부 부장관', us_deputy_commerce: '상무부 부장관', us_deputy_ustr: '미국무역대표부 부대표', us_white_house_staff: '백악관 수석 보좌진·특사', us_house: '하원 지도부', us_senate: '상원 지도부' };
    const rosterStatus = { stale: '이전 명부', unavailable: '명부 미확인', ended: '회기 종료·신임 명부 미확인',
        reference: '검증 명부' };
    const missingRosters = Object.entries(data.office_rosters || {})
        .filter(([, roster]) => rosterStatus[roster.status])
        .map(([key, roster]) => [rosterNames[key] || key, rosterStatus[roster.status], roster.checked_at?.slice(0, 10)]
            .filter(Boolean).join(' · '));
    target.innerHTML = `<details class="elections-disclosure">
        <summary>주요 인물 ${related.length}명</summary>
        ${missingRosters.length ? `<p class="elections-panel-note">${escapeHtml(missingRosters.join(' / '))}</p>` : ''}
        ${scopes.map((group) => {
            const members = related.filter(([, row]) => row.roles.some((role) => role.group === group));
            if (!members.length) return '';
            return `<details class="elections-disclosure usa-politics-person-group">
                <summary>${escapeHtml(data.person_groups[group])} ${members.length}명</summary>
                <ul>${members.map(([id, row]) => {
                    const roles = row.roles.filter((role) => role.group === group);
                    const profiles = (data.social_accounts || []).filter((account) => account.person === id)
                        .map((account) => socialAccountHtml(account)).join('');
                    return `<li>${usaPoliticsNewsButton(row.label, { person: id, stream: pickStream(id) })}${profiles}
                        <span>${roles.map(({ role, source_url, as_of }) => {
                            const shown = data.country === 'GBR' ? ukOfficeTitleKo(role) : role;
                            const text = escapeHtml(as_of ? `${shown} · ${as_of} 기준` : shown);
                            const url = safeUrl(source_url);
                            return url ? `<a href="${url}" target="_blank" rel="noopener noreferrer">${text} ↗</a>` : text;
                        }).join(' / ')}</span></li>`;
                }).join('')}</ul>
            </details>`;
        }).join('')}
    </details>`;
};

export const relatedUsaPoliticsHtml = (institution, country = 'USA') => `<section class="usa-politics-related" data-usa-politics-related>
    <h4 class="section-title">${COUNTRY_FEEDS[country].institutions[institution]} 관련 소식</h4>
    <div class="usa-politics-related-grid">
        ${Object.entries(COUNTRY_FEEDS[country].streams).filter(([stream]) => stream === 'policy' || stream === 'reports')
            .map(([stream, label]) => `<div class="elections-card">
            <div class="elections-card-label">${label}</div>
            <p data-news-preview="${stream}" class="elections-panel-note" role="status">불러오는 중입니다.</p>
            ${usaPoliticsNewsButton(`${label} 더 보기`, { stream, institution })}
        </div>`).join('')}
    </div>
    <div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('언론 기사 보기', { stream: 'news', institution })}
        ${COUNTRY_FEEDS[country].streams.social ? usaPoliticsNewsButton('소셜 게시물 보기', { stream: 'social', institution }) : ''}
    </div>
    ${country === 'RUS' && institution === 'military_security' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('국방부·총참모부 · 공개 인사·조직', { institution: 'military_security', topic: 'military_offices' })}
        ${usaPoliticsNewsButton('국방예산·방산 보고서', { stream: 'reports', institution: 'military_security', topic: 'defence_budget' })}
        ${usaPoliticsNewsButton('안전보장회의', { institution: 'scrf' })}
        ${usaPoliticsNewsButton('연방보안국(FSB)', { institution: 'fsb' })}
        ${usaPoliticsNewsButton('대외정보국(SVR)', { institution: 'svr' })}
    </div>` : country === 'RUS' && institution === 'parliament' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('국가두마 발표', { stream: 'policy', institution: 'duma' })}
        ${usaPoliticsNewsButton('연방평의회 발표', { stream: 'policy', institution: 'federation_council' })}
    </div>` : country === 'RUS' && institution === 'government' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('전자관보', { stream: 'policy', institution: 'gazette' })}
        ${usaPoliticsNewsButton('러시아 중앙은행 공식 발표', { stream: 'policy', institution: 'cbr' })}
        ${usaPoliticsNewsButton('러시아 중앙은행 관련 기사', { institution: 'cbr' })}
    </div>` : country === 'JPN' && institution === 'government' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('일본은행 정책·발언', { stream: 'policy', institution: 'boj' })}
        ${usaPoliticsNewsButton('일본은행 관련 기사', { institution: 'boj' })}
        ${usaPoliticsNewsButton('국가안전보장국 관련 기사', { institution: 'nss' })}
        ${usaPoliticsNewsButton('국가정보국 관련 기사', { institution: 'intelligence' })}
    </div>` : country === 'JPN' && institution === 'parliament' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('중의원 회의록', { stream: 'policy', institution: 'shugiin' })}
        ${usaPoliticsNewsButton('참의원 회의록', { stream: 'policy', institution: 'sangiin' })}
    </div>` : country === 'CHN' && institution === 'ccp' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('중앙판공청 관련 기사', { institution: 'ccp-general-office' })}
        ${usaPoliticsNewsButton('중앙조직부 관련 기사', { institution: 'ccp-organization' })}
        ${usaPoliticsNewsButton('부처 당조·당위 전체 기사', { institution: 'ccp-party-groups' })}
        ${usaPoliticsNewsButton('중앙기율검사위원회 공식 공고', { stream: 'policy', institution: 'ccp-discipline' })}
    </div>` : country === 'CHN' && institution === 'state_council' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('전인대 공식 발표·임면', { stream: 'policy', institution: 'npc' })}
        ${usaPoliticsNewsButton('인민은행 공식 발표', { stream: 'policy', institution: 'pbc' })}
        ${usaPoliticsNewsButton('인민은행 관련 기사', { stream: 'news', institution: 'pbc' })}
    </div>` : institution === 'white_house' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('재무부 공식 발표', { stream: 'policy', institution: 'treasury' })}
        ${usaPoliticsNewsButton('국무부 공식 발표', { stream: 'policy', institution: 'state_department' })}
        ${usaPoliticsNewsButton('국방부 공식 발표', { stream: 'policy', institution: 'defense' })}
        ${usaPoliticsNewsButton('국가정보국 공식 발표', { stream: 'policy', institution: 'dni' })}
        ${usaPoliticsNewsButton('연준 공식 발표', { stream: 'policy', institution: 'federal_reserve' })}
        ${usaPoliticsNewsButton('연준 관련 보도', { institution: 'federal_reserve' })}
    </div>` : country === 'USA' ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('의회예산처(CBO) 보고서', { stream: 'reports', institution: 'cbo' })}
        ${usaPoliticsNewsButton('미중 경제안보 보고서', { stream: 'reports', institution: 'uscc' })}
    </div>` : country === 'FRA' ? `<div class="usa-politics-agency-links">
        ${institution === 'parliament'
            ? usaPoliticsNewsButton('하원 공식 발표', { stream: 'policy', institution: 'assembly' })
                + usaPoliticsNewsButton('상원 공식 발표', { stream: 'policy', institution: 'senate' })
            : usaPoliticsNewsButton('프랑스 관보', { stream: 'policy', institution: 'jorf' })}
    </div>` : ['government', 'no10'].includes(institution) ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('국가안보보좌관 관련 보도', { institution: 'national_security' })}
        ${usaPoliticsNewsButton('영란은행 공식 발표', { stream: 'policy', institution: 'bank_of_england' })}
        ${usaPoliticsNewsButton('영란은행 관련 보도', { institution: 'bank_of_england' })}
    </div>` : ['parliament', 'commons', 'lords'].includes(institution) ? `<div class="usa-politics-agency-links">
        ${usaPoliticsNewsButton('하원 관련 뉴스', { institution: 'commons' })}
        ${usaPoliticsNewsButton('상원 관련 뉴스', { institution: 'lords' })}
        ${usaPoliticsNewsButton('그림자 내각 관련 뉴스', { institution: 'shadow_cabinet' })}
        ${usaPoliticsNewsButton('예산책임청(OBR) 보고서', { stream: 'reports', institution: 'obr' })}
    </div>` : ''}
    <div data-usa-politics-directory></div>
</section>`;

export const franceOfficeCards = (data, institution) => {
    const groups = FRANCE_GROUPS[institution] || [];
    const offices = Object.values(data.office_rosters || {}).flatMap((roster) => roster.offices || []);
    const selectedGroups = groups.flatMap((group) => {
        const members = offices.filter((office) => office.group === group && office.person_id);
        if (group !== 'ministers') return [[data.person_groups[group], members]];
        return [
            ['장관', members.filter((office) => !office.role.includes('위임장관'))],
            ['위임장관', members.filter((office) => office.role.includes('위임장관'))],
        ];
    });
    const cards = selectedGroups.map(([title, selected]) => {
        if (!selected.length) return '';
        return `<section class="elections-detail-section"><h4 class="section-title">${escapeHtml(title)}</h4>
            <div class="elections-card-grid">${selected.map((office) => {
                const url = safeUrl(office.source_url);
                const name = escapeHtml(office.label || office.name);
                // personLinkHtml escapes the href itself, so hand it the raw https URL.
                const personName = personLinkHtml(name, url ? new URL(office.source_url).href : '');
                return `<article class="elections-card"><div class="elections-card-label">${escapeHtml(office.role)}</div>
                    <div class="elections-card-value">${personName}</div>${usaPoliticsPersonSlot(office.name)}</article>`;
            }).join('')}</div></section>`;
    });
    return cards.join('');
};

export const mountUsaPoliticsRelated = async (root, institution, country = 'USA', updateOfficeView) => {
    if (!root) return;
    ensureStyle();
    try {
        const data = await load(country);
        if (!root.isConnected) return;
        updateOfficeView?.(data);
        root.querySelectorAll('[data-news-preview]').forEach((slot) => {
            const stream = slot.dataset.newsPreview;
            const [latest] = filterUsaPolitics(stream === 'reports' ? data.major_reports || [] : data.items, { stream, institution });
            const url = latest && safeUrl(latest.url);
            slot.innerHTML = url
                ? `<a href="${url}" target="_blank" rel="noopener noreferrer">${escapeHtml(latest.title_ko || latest.title)} ↗</a>
                    <span>${escapeHtml(latest.publisher)}</span>`
                : '최근 수집된 항목이 없습니다.';
        });
        renderRelatedPeople(root, data, institution);
        if (['white_house', 'government'].includes(institution)) mountExecutiveInstitutions(root, data);
    } catch {
        if (root.isConnected) root.querySelectorAll('[data-news-preview]').forEach((slot) => {
            slot.textContent = '피드를 불러오지 못했습니다.';
        });
    }
};

export const mountUsaPoliticsNews = async (root, initial = {}, country = 'USA', view) => {
    if (!root) return;
    ensureStyle();
    try {
        const data = await load(country);
        if (!root.isConnected) return;
        if (country === 'USA' && view === 'foreign_policy') {
            renderUsaForeignPolicy(root, data, initial, usaPoliticsItemHtml, streamOf);
        } else {
            render(root, data, initial);
        }
    } catch {
        if (!root.isConnected) return;
        root.innerHTML = '<p role="status" class="elections-muted">뉴스 피드를 불러오지 못했습니다.</p><button type="button" class="elections-button">다시 시도</button>';
        root.querySelector('button').addEventListener('click', () => {
            root.innerHTML = '<p role="status" class="elections-muted">정치 뉴스 피드를 불러오는 중입니다.</p>';
            mountUsaPoliticsNews(root, initial, country, view);
        });
    }
};

// Co-mentions are discovery links only. Reviewed cases remain source-backed.
const cleanHeadline = value => String(value || '').toLowerCase().replace(/\./g, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ').trim();

function fullNamePattern(names) {
    const variants = names.map(cleanHeadline).filter(Boolean).map(name =>
        /[가-힣]$/.test(name) ? name + '(?:은|는|이|가|을|를|의|와|과|도|에|에게|에서|으로|로|만|측)?' : name);
    return new RegExp('(?:^| )(?:' + variants.join('|') + ')(?: |$)');
}

export function influenceHeadlines(items, row, limit = 3) {
    const seen = new Set();
    const target = row.name && fullNamePattern([row.name, row.target.split(' (')[0]]);
    const voices = fullNamePattern(row.voices.flatMap(([ko, en]) => [ko, en]));
    return items.filter(item => {
        if (!['news', 'x_news'].includes(streamOf(item)) || !safeUrl(item.url) || seen.has(item.url)) return false;
        const matches = [item.title, item.title_ko].some(value => {
            const title = cleanHeadline(value);
            return (!target || target.test(title)) && voices.test(title);
        });
        if (matches) seen.add(item.url);
        return matches;
    }).sort((a, b) => (b.published_at || '').localeCompare(a.published_at || '')).slice(0, limit);
}

// 논객 기사는 재배포가 허용된 GDELT 목록에서 온다 (scripts/election_watch/config/usa_influencer_news.json).
let influencerFeed = null;
const loadInfluencerNews = () => {
    influencerFeed ||= (async () => {
        const response = await fetch('/public/data/usa_influencer_news_v1.json', { cache: 'no-cache', signal: AbortSignal.timeout(10000) });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json();
        if (data.schema !== 'usa_influencer_news_v1' || !Array.isArray(data.items)) throw new Error('unexpected influencer news');
        return data;
    })().catch((error) => { influencerFeed = null; throw error; });
    return influencerFeed;
};

// 한 사람 기사나 같은 매체가 목록을 채우지 않게 인물마다 perVoice 건까지만 보인다.
export const campArticles = (items, camp, limit = 10, perVoice = 3) => {
    const count = new Map();
    return items.filter((item) => item.camps?.includes(camp) && safeUrl(item.url)).filter((item) => {
        if (item.voices.every((name) => (count.get(name) || 0) >= perVoice)) return false;
        item.voices.forEach((name) => count.set(name, (count.get(name) || 0) + 1));
        return true;
    }).slice(0, limit);
};

export async function influenceFeedHtml(camp, limit = 10) {
    return campArticles((await loadInfluencerNews()).items, camp, limit).map(item => `<li><a href="${safeUrl(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title)} ↗</a>
        <small>${escapeHtml(item.publisher || '')} · ${escapeHtml(dateLabel(item.published_at))}</small></li>`).join('');
}

export async function mountInfluenceNews(root, cases) {
    const slots = root?.querySelectorAll('[data-influence-news], [data-influence-voice]');
    if (!slots?.length) return;
    try {
        const feeds = await Promise.allSettled([loadInfluencerNews(), load('USA')]);
        if (feeds.every((feed) => feed.status === 'rejected')) throw feeds[0].reason;
        const items = feeds.flatMap((feed, i) => feed.status === 'fulfilled' ? feed.value.items.map((item) => i ? item : { ...item, stream: 'news' }) : []);
        const byVoice = new Map(cases.flatMap(row => row.voices.map(voice => [voice[1], { voices: [voice] }])));
        for (const slot of slots) {
            if (!slot.isConnected) continue;
            const speaker = slot.dataset.influenceVoice;
            const row = speaker ? byVoice.get(speaker) : cases[Number(slot.dataset.influenceNews)];
            if (!row) continue;
            const articles = influenceHeadlines(items, row);
            slot.innerHTML = articles.length
                ? (speaker ? '논객 관련 기사' : '두 이름이 함께 나온 기사') + articles.map(item =>
                    `<p><a href="${safeUrl(item.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(item.title_ko || item.title)} ↗</a>
                    · ${escapeHtml(item.publisher || '')} ${escapeHtml(dateLabel(item.published_at))}</p>`).join('')
                : speaker ? '' : '수집한 기사 제목에서 두 이름을 함께 찾지 못했습니다.';
        }
    } catch {
        slots.forEach(slot => { if (slot.isConnected) slot.textContent = '관련 기사 피드를 불러오지 못했습니다.'; });
    }
}
