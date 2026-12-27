import { escapeHtml as esc } from '../ui.js';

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
    .filter((event) => (!site || site.key === event.site) && (!newsOnly || event.news))
    .sort((a, b) => (b.date || '').localeCompare(a.date || ''));

export const mineNews = (feed, country, site) => {
    const ids = new Set((site ? [site] : country.sites).map((s) => s.facility).filter(Boolean));
    return feed.items.filter((item) => item.facilities?.some((f) => ids.has(f.id) && f.iso3 === country.iso))
        .sort((a, b) => (b.date || '').localeCompare(a.date || ''));
};

const siteLinks = (country, site) => {
    const query = site.facility && new URLSearchParams({ iso: country.iso, commodity: site.commodity, facility: site.facility });
    return `<div class="af-site">
        <b>${esc(site.name)}</b> · ${esc(site.area)} · ${esc(site.mineral)}
        <div>${site.facility ? `<a href="/resource_monitor?${esc(query.toString())}">자원 모니터에서 보기 →</a>`
            : '<span>자원 모니터 미등록</span>'}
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

export const deskHtml = (data, { country, site }, newsOnly, feed) => {
    const rows = records(country, site, newsOnly);
    return `<div class="af-wrap">
        <header><h1>아프리카 <span>광산 지역 분쟁 기록</span></h1>
            <small>자료 검토 ${dateLabel(data.reviewed)} · 주요 사건 선별</small></header>
        <nav aria-label="국가 선택">${data.countries.map((c) =>
            `<button type="button" data-iso="${esc(c.iso)}" aria-pressed="${country === c}">${esc(c.name)}</button>`).join('')}</nav>
        <div class="af-overview">
            <div data-locator aria-hidden="true"></div>
            <div><small>${esc(country.region)} · ${esc(country.iso)}</small><h2>${esc(country.name)}</h2>
            <p>${esc(country.summary)}</p></div>
            <div class="af-sites">${country.sites.map((s) => siteLinks(country, s)).join('')}</div>
        </div>
        <div class="af-columns">
            <section>
                <div class="af-controls">
                    <div role="group" aria-label="기록 종류">
                        <button type="button" data-view="history" aria-pressed="${!newsOnly}">분쟁 연표</button>
                        <button type="button" data-view="news" aria-pressed="${newsOnly}">뉴스·발표</button>
                    </div>
                    <select aria-label="광산 지역 선택">${option('', '국가 전체', site?.key || '')}
                    ${country.sites.map((s) => option(s.key, s.name + ' · ' + s.mineral, site?.key)).join('')}</select>
                </div>
                <button type="button" class="af-jump" data-jump="aside">주민과 정치·무장 세력 ↓</button>
                <small>${newsOnly ? '선별 보도·기관 발표' : '주요 기록'} ${rows.length}건 · 최근순 · 발생 또는 발표 시점</small>
                <ol>${rows.map((e) => {
                    const area = country.sites.find((s) => s.key === e.site);
                    return `<li><div class="af-meta"><time datetime="${esc(e.date)}">${dateLabel(e.date)}</time>
                        <span>${esc(e.type)}</span> ${area ? esc(area.name) : '국가·지역 정세'}</div>
                        <h4>${esc(e.title)}</h4><p>${esc(e.text)}</p><footer>${citations(e, data.sources)}</footer></li>`;
                }).join('')}</ol>
                ${!rows.length ? '<p>이 범위에서 선별한 보도·발표가 없습니다.</p>' : ''}
                ${newsOnly ? `<div data-feed>${feedHtml(feed, country, site)}</div>` : ''}
            </section>
            <aside tabindex="-1">
                <h3>주민과 정치·무장 세력</h3>
                <small>국가별 배경입니다. 같은 민족 안에서도 소속과 입장은 다양합니다.</small>
                ${country.context.map((item) => `<article><h4>${esc(item.title)}</h4><p>${esc(item.text)}</p>
                    <footer>${citations(item, data.sources)}</footer></article>`).join('')}
            </aside>
        </div>
    </div>`;
};

// Reuse the dashboard's country boundaries. This locator shows countries, not
// inferred mine locations or the extent of territory held by an armed group.
const locator = (geo, iso) => {
    const africa = new Set('AGO BDI BEN BFA BWA CAF CIV CMR COD COG DJI DZA EGY ERI ESH ETH GAB GHA GIN GMB GNB GNQ KEN LBR LBY LSO MAR MDG MLI MOZ MRT MWI NAM NER NGA RWA SDN SEN SLE SOM SSD SWZ TCD TGO TUN TZA UGA ZAF ZMB ZWE'.split(' '));
    const paths = geo.features.filter((f) => africa.has(f.id)).map(({ id, geometry: g }) => {
        const polygons = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
        const d = polygons.map(([ring]) => 'M' + ring.map(([lon, lat]) => lon.toFixed(2) + ',' + (-lat).toFixed(2)).join('L') + 'Z').join('');
        return `<path fill="${id === iso ? '#5eead4' : '#344860'}" d="${d}"/>`;
    });
    return paths.length ? `<svg viewBox="-20 -39 74 76" stroke="#111f30" stroke-width=".45">${paths.join('')}</svg>` : '';
};

export const mountAfrica = async (root, iso, host) => {
    root.innerHTML = '<link rel="stylesheet" href="/js/elections/africa/style.css"><div class="af-content">분쟁 기록을 불러오는 중입니다.</div>';
    const content = root.querySelector('.af-content');
    const data = await read('africa_conflicts_v1', 'schema');
    if (!root.isConnected) return;
    const query = new URLSearchParams(window.location.search);
    let selected = selection(data, iso, query.get('site'));
    let newsOnly = query.get('view') === 'news';
    let geo, feed, loading;
    const drawLocator = () => {
        if (geo) content.querySelector('[data-locator]').innerHTML = locator(geo, selected.country.iso);
    };
    const paint = () => {
        content.innerHTML = deskHtml(data, selected, newsOnly, feed);
        drawLocator();
        if (newsOnly && !loading) {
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
        if (newsOnly) params.set('view', 'news');
        history.replaceState({ target: 'politics' }, '', '/politics/africa/' + selected.country.iso + (params.size ? '?' + params : ''));
        paint();
        content.querySelector(focus)?.focus({ preventScroll: true });
    };
    content.addEventListener('click', (e) => {
        const button = e.target.closest('button');
        if (!button) return;
        if (button.dataset.jump) {
            const aside = content.querySelector('aside');
            aside.focus({ preventScroll: true });
            aside.scrollIntoView({ block: 'start' });
        } else if (button.dataset.iso) {
            selected = selection(data, button.dataset.iso);
            update('[data-iso][aria-pressed="true"]');
        } else if (button.dataset.view) {
            newsOnly = button.dataset.view === 'news';
            update('[data-view][aria-pressed="true"]');
        }
    });
    content.addEventListener('change', (e) => {
        if (!e.target.matches('select')) return;
        selected = selection(data, selected.country.iso, e.target.value);
        update('select');
    });
    paint();
    host.loadWorldGeo().then((result) => { geo = result; if (root.isConnected) drawLocator(); });
};
