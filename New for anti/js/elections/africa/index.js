import { escapeHtml as esc } from '../ui.js';

import { board, boundaries, roster, watchHtml, relatedHtml, guide, primer, continent, regionalDesk, supportPanel } from './board.js';

const read = async (file, schema) => {
    const response = await fetch('/public/data/' + file + '.json', { cache: 'no-cache' });
    if (!response.ok) throw new Error(file);
    const data = await response.json();
    if (data[schema] !== file) throw new Error(file);
    return data;
};
const external = (url, label) => /^https:\/\//i.test(url)
    ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>` : '';
const citations = (entry, sources) => entry.refs.map((key) => {
    const [label, url] = sources[key];
    return external(url, label);
}).join(' · ');
const dateLabel = (date) => date ? esc(date.replaceAll('-', '.')) : '날짜 미확인';
const option = (key, label, current) => `<option value="${esc(key)}"${key === current ? ' selected' : ''}>${esc(label)}</option>`;

export const selection = (data, iso, key) => {
    const country = data.countries.find((item) => item.iso === iso?.toUpperCase()) || data.countries[0];
    const site = country.sites.find((item) => item.key === key);
    return { country, site };
};

export const records = (country, site, newsOnly) => country.events
    .filter((event) => (!site || site.key === event.site || event.also?.includes(site.key)) && (!newsOnly || event.news))
    .sort((a, b) => (b.date || '').localeCompare(a.date || ''));

export const mineNews = (feed, country, site) => {
    const ids = new Set((site ? [site] : country.sites).map((s) => s.facility).filter(Boolean));
    return feed.items.filter((item) => item.facilities?.some((f) => ids.has(f.id) && f.iso3 === country.iso))
        .sort((a, b) => (b.date || '').localeCompare(a.date || ''));
};

const siteLinks = (country, site, heading = false) => {
    const query = new URLSearchParams({ iso: country.iso });
    if (!country.regional) query.set('commodity', site.commodity);
    if (site.facility) {
        query.set('facility', site.facility);
    } else {
        query.set('conflict', site.key);
    }
    return `<div class="af-site">
        ${heading ? `<b>${esc(site.name)}</b> · ${esc(site.area)} · ${esc(site.mineral)}` : ''}
        <div><a href="/resource_monitor?${esc(query.toString())}">${site.facility ? '자원 모니터 · 광산 상세' : '자원 모니터 · 지역 요약'} →</a>
        ${external('https://news.google.com/search?q=' + encodeURIComponent(site.query), '관련 뉴스 검색')}</div>
    </div>`;
};

const feedHtml = (feed, country, site) => {
    if (site && !site.facility) return '';
    if (feed === undefined) return '<p role="status">광산 뉴스를 불러오는 중입니다.</p>';
    if (!feed) return '<p role="status">광산 뉴스에 연결하지 못했습니다.</p>';
    const rows = mineNews(feed, country, site);
    return `<h3>광산별 자동 수집 기사</h3>
        <small>${dateLabel(feed.generated_at.slice(0, 10))} 수집 · 제목으로 연결한 기사로, 분쟁과 무관할 수 있습니다.</small>
        ${rows.length ? rows.map((item) => `<p>${external(item.url, item.title_ko || item.title)}
            <small>${esc(item.agency)} · ${dateLabel(item.date)}</small></p>`).join('')
            : '<p>이번 수집분에 연결된 기사가 없습니다.</p>'}`;
};

const buttons = (items, key, current) => items.map(([value, label]) =>
    `<button type="button" data-${key}="${esc(value)}" aria-pressed="${value === current}">${esc(label)}</button>`).join('');

const views = (country) => [
    ...(country.fronts ? [['overview', '분쟁 지도'], ['guide', '처음 읽는 분쟁'], ['people', '인물·소속 이력']] : []),
    ...(country.regional ? [['region', '지역별 분쟁'], ['people', '인물·소속 이력']] : []),
    ...(country.support ? [['support', '후원·관련 국가']] : []),
    ['mines', '광산 이권'], ['history', '분쟁 연표'], ['news', '뉴스·발표'],
    ...(country.library ? [['reports', '기관별 분석'], ['full', '종합 보고서']] : []),
];

const contextHtml = (country, sources) => `<aside tabindex="-1">
    <h3>주민과 정치·무장 세력</h3>
    <small>민족·언어 공동체와 무장조직의 소속은 구분해서 봐야 합니다.</small>
    ${country.context.map((item) => `<article><h4>${esc(item.title)}</h4><p>${esc(item.text)}</p>
        <footer>${citations(item, sources)}</footer></article>`).join('')}
</aside>`;

const frontsHtml = (country, sources, area) => `
    <div class="af-controls"><h3>지역별 대립과 쟁점</h3>
        <div role="group" aria-label="지역 선택">${buttons([['', '전체'], ...[...new Set(country.fronts.map((f) => f.area))].map((a) => [a, a])], 'area', area)}</div>
    </div>
    ${country.fronts.filter((f) => !area || area === f.area).map((f) => `
        <article>
            <div class="af-meta"><span>${esc(f.area)}</span><h3>${esc(f.title)}</h3></div>
            <h4>${esc(f.line)}</h4><p>${esc(f.text)}</p>
            <p class="af-update"><time>${dateLabel(f.date)}</time> ${esc(f.update)}</p>
            <footer>${citations(f, sources)}</footer>
            ${f.sites.map((key) => {
                const s = country.sites.find((site) => site.key === key);
                return `<button type="button" class="af-open" data-mine="${esc(key)}">${esc(s.name)} · ${esc(s.mineral)} 이권 보기 →</button>`;
            }).join('')}
        </article>`).join('')}`;

const minesHtml = (country, site, sources) => `
    <h3>광산별 통제와 수익</h3>
    <small>표시한 시점의 조사 결과입니다. 현장 점거와 법적 소유권, 생산 중단을 구분합니다.</small>
    ${(site ? [site] : country.sites).map((s) => {
        const a = s.assessment;
        return `<article class="af-mine">
            <div class="af-meta"><span>${esc(a.kind)}</span> ${esc(s.area)} · ${dateLabel(a.date)}</div>
            <h3>${esc(s.name)} · ${esc(s.mineral)}</h3><h4>${esc(a.actor)}</h4>
            <p>${esc(a.text)}</p><footer>${citations(a, sources)}</footer>
            <div data-related="mines" data-key="${esc(s.key)}"></div>
            <div data-related="nearby" data-key="${esc(s.key)}"></div>
            <div class="af-links"><button type="button" class="af-open" data-records="${esc(s.key)}">사건 연표 →</button>
            ${siteLinks(country, s)}</div>
        </article>`;
    }).join('')}`;

const libraryHtml = (country, sources) => `<section class="af-library">
    <h3>기관별 분석과 원문</h3><small>현장 보도와 공식 발표, 연구기관의 해석을 구분했습니다.</small>
    <div>${country.library.map((entry) => `<article>
        <div class="af-meta"><span>${esc(entry.group)}</span>${entry.date ? dateLabel(entry.date) : ''}</div>
        <h4>${esc(entry.title)}</h4><p>${esc(entry.text)}</p><footer>${citations(entry, sources)}</footer>
    </article>`).join('')}</div></section>`;

const timelineHtml = (country, site, newsOnly, feed, sources) => {
    const rows = records(country, site, newsOnly);
    return `<small>${newsOnly ? '선별 보도·기관 발표' : '주요 기록'} ${rows.length}건 · 최근순 · 발생 또는 발표 시점</small>
        <ol>${rows.map((e) => {
            const names = country.sites.filter((s) => s.key === e.site || e.also?.includes(s.key)).map((s) => s.name);
            return `<li><div class="af-meta"><time datetime="${esc(e.date)}">${dateLabel(e.date)}</time>
                <span>${esc(e.type)}</span> ${names.length ? esc(names.join(' · ')) : '국가·지역 정세'}</div>
                <h4>${esc(e.title)}</h4><p>${esc(e.text)}</p><footer>${citations(e, sources)}</footer></li>`;
        }).join('')}</ol>
        ${!rows.length ? '<p>이 범위에서 선별한 보도·발표가 없습니다.</p>' : ''}
        ${newsOnly ? `<div data-feed>${feedHtml(feed, country, site)}</div>` : ''}`;
};

const economyHtml = (country, sources) => `<aside tabindex="-1"><h3>광물과 전쟁 자금</h3>
    ${country.economy.map((item) => `<article><h4>${esc(item.title)}</h4><p>${esc(item.text)}</p>
        <footer>${citations(item, sources)}</footer></article>`).join('')}</aside>`;

const reportHtml = (country, sources) => `<div class="af-report">
    <div class="af-controls"><h2>분쟁과 광물 이권 종합 보고서</h2>
        <button type="button" class="af-open" data-print>인쇄 · PDF 저장</button></div>
    ${guide(country,sources,citations,true)}
    ${supportPanel(country,sources,citations)}
    ${contextHtml(country, sources)}
    <section>${frontsHtml(country, sources, '')}</section>
    ${economyHtml(country, sources)}
    <section>${minesHtml(country, null, sources)}</section>
    ${libraryHtml(country, sources)}
    <section><h3>분쟁 연표와 보도 기록</h3>${timelineHtml(country, null, false, null, sources)}</section>
</div>`;

export const deskHtml = (data, { country, site }, view, feed, area = '', active = '', personArea = '') => {
    const { sources } = data;
    const map = view === 'overview';
    const filter = ['mines', 'history', 'news'].includes(view);
    const body = () => {

        if (view === 'mines') return minesHtml(country, site, sources);
        return timelineHtml(country, site, view === 'news', feed, sources);
    };
    const showEconomy = view === 'mines' && country.economy && (!site || country.fronts.some((f) => f.sites.includes(site.key)));
    return `<div class="af-wrap">
        <header><h1>아프리카 <span>분쟁과 자원</span></h1>
            <small>자료 검토 ${dateLabel(data.reviewed)} · 주요 사건 선별</small></header>
        <nav aria-label="국가 선택"><button type="button" data-atlas>← 아프리카 지도</button>${buttons(data.countries.map((c) => [c.iso, c.name]), 'iso', country.iso)}</nav>
        ${map || ['region','support','people','guide','full'].includes(view) ? '' : `<div class="af-overview">
            <div data-locator aria-hidden="true"></div>
            <div><small>${esc(country.region)} · ${esc(country.iso)}</small><h2>${esc(country.brief?.title || country.name)}</h2>
            <p>${esc(country.summary)}</p></div>
            <div class="af-sites">${country.brief ? `<b>광산 통제 요약</b><p>${esc(country.brief.text)}</p>
                <footer>${citations(country.brief, sources)}</footer>` : view === 'mines' ? '<b>광산별 자료</b><p>가해 주체의 확인 여부와 사건 당시의 영향을 구분합니다.</p>' : country.sites.map((s) => siteLinks(country, s, true)).join('')}</div>
        </div>`}
        <div class="af-controls af-switch">
            <div role="group" aria-label="기록 종류">${buttons(views(country), 'view', view)}</div>
            ${map ? `<div role="group" aria-label="지역 선택">${buttons([['', '전체'], ['북키부','북키부'], ['남키부','남키부']], 'area', area)}</div>` : ''}
            ${filter ? `<select aria-label="광산 지역 선택">${option('', '국가 전체', site?.key || '')}
                ${country.sites.map((s) => option(s.key, s.name + ' · ' + s.mineral, site?.key)).join('')}</select>` : ''}
        </div>
        ${view === 'region' ? regionalDesk(country, sources, citations) : view === 'support' ? `<div class="af-columns">${supportPanel(country,sources,citations)}<aside data-watch data-diplomacy></aside></div>` : map ? primer(sources,citations) + board(country, sources, area, active, citations) : view === 'guide' ? guide(country,sources,citations) : view === 'people' ? roster(country, sources, personArea, citations) :
          view === 'full' ? reportHtml(country, sources) : view === 'reports' ? libraryHtml(country, sources) : `<div class="af-columns">
            <section><button type="button" class="af-jump" data-jump="aside">${view === 'news' && country.support ? '자동 수집 후보' : showEconomy ? '광물과 전쟁 자금' : '주민과 정치·무장 세력'} ↓</button>
            ${body()}</section>${view === 'news' && country.support ? `<aside tabindex="-1" data-watch ${site ? `data-focus-mine="${esc(site.key)}"` : ''}></aside>` : showEconomy ? economyHtml(country, sources) : contextHtml(country, sources)}
        </div>`}
    </div>`;
};

// Reuse the dashboard's country boundaries. This locator shows countries, not
// inferred mine locations or the extent of territory held by an armed group.
const locator = (geo, iso, mode = '') => {
    const africa = new Set('AGO BDI BEN BFA BWA CAF CIV CMR COD COG DJI DZA EGY ERI ESH ETH GAB GHA GIN GMB GNB GNQ KEN LBR LBY LSO MAR MDG MLI MOZ MRT MWI NAM NER NGA RWA SDN SEN SLE SOM SSD SWZ TCD TGO TUN TZA UGA ZAF ZMB ZWE'.split(' '));
    const paths = geo.features.filter((f) => africa.has(f.id) && (mode !== 'country' || f.id === iso)).map(({ id, geometry: g }) => {
        const polygons = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
        const d = polygons.map(([ring]) => 'M' + ring.map(([lon, lat]) => lon.toFixed(2) + ',' + (-lat).toFixed(2)).join('L') + 'Z').join('');
        return `<path fill="${mode === 'atlas' ? (['MLI','BFA','COD','SDN','MOZ'].includes(id) ? '#216a6a' : '#273d52') : id === iso ? '#5eead4' : '#344860'}" d="${d}"/>`;
    });
    if (mode) return paths.join('');
    return paths.length ? `<svg viewBox="-20 -39 74 76" stroke="#111f30" stroke-width=".45">${paths.join('')}</svg>` : '';
};

// Only the two Kivu outlines are used from the historic province file. Fills
// indicate location, never the territory administered by a party to the war.
const kivuMap = (geo, provinces) => {
    const shapes = new Map([...geo.features, ...provinces.features].map((f) => [f.id || f.properties.code, f.geometry]));
    const colors = { COD: '#2a3f55', 'CD-NK': '#55d4c2', 'CD-SK': '#52a4c2', RWA: '#e7b66b', BDI: '#46566a' };
    const paths = Object.entries(colors).map(([id, color]) => {
        const g = shapes.get(id);
        if (!g) return '';
        const polygons = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
        const d = polygons.map(([ring]) => 'M' + ring.map(([x, y]) => x + ',' + -y).join('L') + 'Z').join('');
        return `<path fill="${color}" stroke="#0b1320" stroke-width=".035" d="${esc(d)}"/>`;
    });
    return `<svg viewBox="22 -2 13 8.7">${paths.join('')}
        <g font-size=".74" fill="#d9e6f5" font-weight="600">
            <text x="23.3" y=".05">북키부</text><text x="23.3" y="3.85">남키부</text>
            <text x="31.55" y="2.2" fill="#fbd38d">르완다</text><text x="31.55" y="4.3">부룬디</text>
        </g><path d="M25.6,-.15 H28 M25.6,3.65 H28 M30.1,2 H31.4 M30,4.1 H31.4" stroke="#dae4ef" stroke-width=".045"/>
    </svg><small>위치도 · 통제선 표시 없음</small>`;
};

const firstView = (country) => country.regional ? 'region' : country.fronts ? 'overview' : 'history';

export const mountAfrica = async (root, iso, host) => {
    root.innerHTML = '<link rel="stylesheet" href="/js/elections/africa/style.css"><div class="af-content">분쟁 기록을 불러오는 중입니다.</div>';
    const content = root.querySelector('.af-content');
    const data = await read('africa_conflicts_v1', 'schema');
    if (!root.isConnected) return;
    const query = new URLSearchParams(window.location.search);
    let atlas = !iso && !query.has('site') && !query.has('view');
    let selected = selection(data, iso, query.get('site'));
    const available = views(selected.country);
    let view = available.find(([id]) => query.get('view') === id)?.[0] || (selected.site ? 'mines' : firstView(selected.country));
    let area = selected.country.fronts?.some((f) => f.area === query.get('area')) ? query.get('area') : '';
    let active = query.get('front') || '';
    let personArea = view === 'people' ? active : '';
    let geo, provinces, feed, loading, watch;
    const localMaps = new Map();
    const drawWatch = (filter, stance) => {
        const slot = content.querySelector('[data-watch]');
        const snapshot = selected.country.iso === 'COD' ? watch : watch?.countries?.[selected.country.iso];
        if (slot) slot.innerHTML = watchHtml(watch === undefined ? undefined : snapshot || null,
            slot.closest('[data-focus-front]')?.dataset.focusFront, external, selected.country, filter, slot.dataset.focusMine, slot.hasAttribute('data-diplomacy'), stance);
        if (filter === undefined && view !== 'full') content.querySelectorAll('[data-related]').forEach((el) => {
            el.innerHTML = relatedHtml(snapshot, el.dataset.related, el.dataset.key, external);
        });
    };
    const drawLocator = () => {
        const base = content.querySelector('[data-basemap]');
        if (base) base.innerHTML = boundaries(geo, provinces);
        const nation = content.querySelector('[data-nation]');
        if (nation) {
            const { iso, regional } = selected.country;
            if (geo) nation.innerHTML = locator(geo,iso,'country').replaceAll('#5eead4','#314d66');
            if (!localMaps.has(iso)) {
                localMaps.set(iso, null);
                window.ResourceMonitorProvinces?.load(iso).then((result) => {
                    localMaps.set(iso,result);
                    if (root.isConnected && selected.country.iso === iso) drawLocator();
                });
            }
            const region = localMaps.get(iso)?.features.find((f) => f.properties.code === regional.province);
            if (region) content.querySelector('[data-province]').innerHTML = locator({features:[{...region,id:iso}]}, iso, 'country');
        }
        if (!geo) return;
        const world = content.querySelector('[data-africa-map]');
        if (world) world.innerHTML = locator(geo, '', 'atlas');
        for (const part of content.querySelectorAll('[data-country-map]')) part.innerHTML = locator(geo, 'COD', 'country');
        const map = content.querySelector('[data-locator]');
        if (!map) return;
        const detail = selected.country.iso === 'COD' && provinces && geo.features.length;
        map.classList.toggle('af-kivu', !!detail);
        map.innerHTML = detail ? kivuMap(geo, provinces) : locator(geo, selected.country.iso);
    };
    const paint = () => {
        if (atlas) {
            content.innerHTML = continent(data.countries.find((c) => c.iso === 'COD'), data.countries);
            drawLocator();
            return;
        }
        content.innerHTML = deskHtml(data, selected, view, feed, area, active, personArea);
        if (view === 'overview') active = content.querySelector('[data-focus-front]').dataset.focusFront;
        drawWatch();
        drawLocator();
        if (view === 'news' && !loading) {
            loading = read('commodity_articles_v1', 'schema_version').catch(() => null).then((result) => {
                feed = result;
                const slot = content.querySelector('[data-feed]');
                if (slot && root.isConnected) slot.innerHTML = feedHtml(feed, selected.country, selected.site);
            });
        }
    };
    const update = (focus) => {
        const params = new URLSearchParams();
        if (selected.site) params.set('site', selected.site.key);
        params.set('view', view);
        if (view === 'overview' && active) params.set('front', active);
        if (view === 'people' && personArea) params.set('front', personArea);
        if (area && view === 'overview') params.set('area', area);
        history.replaceState({ target: 'politics' }, '', atlas ? '/politics/africa' : '/politics/africa/' + selected.country.iso + '?' + params);
        paint();
        content.querySelector(focus)?.focus({ preventScroll: true });
    };
    content.addEventListener('click', (e) => {
        const button = e.target.closest('button');
        if (!button) return;
        const { jump, iso, area: nextArea, view: nextView, mine, records } = button.dataset;
        const { front, roster: subset } = button.dataset;
        if (button.hasAttribute('data-atlas') || button.dataset.region) {
            atlas = button.hasAttribute('data-atlas');
            const { region, key } = button.dataset;
            selected = selection(data, region);
            area = personArea = '';
            active = key === 'ituri' ? '' : key || '';
            view = key === 'ituri' ? 'guide' : selected.country.support ? firstView(selected.country) : 'mines';
            update(atlas ? '[data-region]' : '[data-view][aria-pressed="true"]');
            root.scrollTop = 0;
            if (key === 'ituri') content.querySelector('#af-case-2').scrollIntoView({block:'center'});
        } else if (front || subset !== undefined) {
            const fromMap = view === 'overview';
            selected = selection(data, selected.country.iso);
            if (front) {
                view = 'overview';
                active = front;
                if (!fromMap) area = '';
            } else {
                view = 'people';
                personArea = subset;
            }
            update(front ? '#af-detail' : '[data-view="people"]');
            if (front && fromMap && window.matchMedia('(max-width: 920px)').matches) {
                content.querySelector('#af-detail').scrollIntoView({ block: 'start' });
            } else if (!fromMap || !front) content.querySelector('.af-switch').scrollIntoView({ block: 'start' });
        } else if (button.hasAttribute('data-print')) {
            window.print();
        } else if (jump) {
            const aside = content.querySelector('aside');
            aside.focus({ preventScroll: true });
            aside.scrollIntoView({ block: 'start' });
        } else if (iso) {
            active = personArea = '';
            selected = selection(data, iso);
            area = '';
            view = firstView(selected.country);
            update('[data-iso][aria-pressed="true"]');
        } else if (nextArea !== undefined) {
            area = nextArea;
            if (area && !selected.country.fronts.some((f) => f.area === area && active === f.id)) {
                active = selected.country.fronts.find((f) => f.area === area).id;
            }
            update('[data-area][aria-pressed="true"]');
        } else if (nextView || mine || records) {
            view = nextView || (mine ? 'mines' : 'history');
            if (view === 'people') personArea = '';
            if (mine || records || button.hasAttribute('data-all-news') || ['region', 'support', 'overview', 'people', 'guide', 'reports', 'full'].includes(view)) {
                selected = selection(data, selected.country.iso, mine || records);
            }
            update('[data-view][aria-pressed="true"]');
            if (mine || records || button.hasAttribute('data-all-news') || ['guide','news'].includes(view)) content.querySelector('.af-switch').scrollIntoView({ block: 'start' });
        }
    });
    content.addEventListener('change', (e) => {
        if (e.target.matches('[data-entity], [data-stance]')) {
            const slot = e.target.closest('[data-watch]');
            const byStance = e.target.matches('[data-stance]');
            drawWatch(slot.querySelector('[data-entity]').value, byStance ? e.target.value : '');
            slot.querySelector(byStance ? '[data-stance]' : '[data-entity]')?.focus({ preventScroll: true });
            return;
        }
        if (!e.target.matches('select')) return;
        selected = selection(data, selected.country.iso, e.target.value);
        update('select');
    });
    paint();
    read('africa_watch_v1', 'schema').then((result) => {
        watch = result.iso === 'COD' ? result : null;
        if (root.isConnected) drawWatch();
    }).catch(() => {
        watch = null;
        if (root.isConnected) drawWatch();
    });
    host.loadWorldGeo().then((result) => { geo = result; if (root.isConnected) drawLocator(); });
    window.ResourceMonitorProvinces?.load('COD').then((result) => {
        provinces = result;
        if (root.isConnected) drawLocator();
    });
};
