// 자원 모니터 › 원자재 철도 노선 레이어 (window.ResourceMonitorRail)
//
// Data: public/data/resource_rail/. index.json lists the bundles and which
// country and commodity each answers for: russia_coal_v1.json (rail_russia.py)
// and africa_v1.json (rail_africa.py, with who owns each railway), then
// asia_oceania_v1.json and brazil_v1.json (rail_regions.py). A bundle is
// fetched the first time it is needed. Lines follow Natural Earth tracks and
// are representative, never a train's actual path; where the source has no
// track the line stops, or (line_status "no_track") there is only text.
// *_osm_tracks_v1.json (rail_osm.py) are OpenStreetMap under the ODbL: files
// of their own, joined to its routes here and only here, credited wherever it shows.
// Anything from a page nobody opened is marked 원문 미확인 and has no figures.
(() => {
    const DIR = '/public/data/resource_rail';
    // Kept off the colours of the gas, port and mine points the lines run past.
    const COLOR = {
        east: [192, 132, 252], west: [52, 211, 153], south: [244, 114, 182],
        'af-south': [244, 114, 182], 'af-central': [192, 132, 252], 'af-west': [52, 211, 153],
        cn: [192, 132, 252], mn: [244, 114, 182], 'au-pilbara': [244, 114, 182], 'au-qld': [192, 132, 252], 'au-nsw': [52, 211, 153],
        'eu-rus': [52, 211, 153], 'eu-kaz': [192, 132, 252], 'eu-mng': [244, 114, 182], 'eu-pak': [52, 211, 153], 'eu-lao': [192, 132, 252],
        'cis-kaz': [52, 211, 153], 'cis-ca': [244, 114, 182], 'cis-cau': [192, 132, 252], 'cis-west': [52, 211, 153], 'cis-rus': [192, 132, 252],
        'af-north': [244, 114, 182], 'af-west2': [52, 211, 153], 'af-south2': [52, 211, 153],
        'la-chl': [244, 114, 182], 'la-and': [52, 211, 153], 'la-north': [192, 132, 252],
        'as-ind': [192, 132, 252], 'as-sea': [192, 132, 252], 'me-irn': [52, 211, 153], 'me-sau': [52, 211, 153], 'me-tur': [52, 211, 153],
        'haul-in': [52, 211, 153], 'haul-jo': [52, 211, 153], 'haul-id': [52, 211, 153], 'haul-mn': [52, 211, 153], 'haul-br': [192, 132, 252], 'haul-vn': [52, 211, 153], 'haul-bw': [52, 211, 153],
        'br-north': [52, 211, 153], 'br-southeast': [244, 114, 182],
    };
    const COMMODITY = { coal: '석탄', iron_ore: '철광석', manganese: '망간', copper: '구리', cobalt: '코발트', bauxite: '보크사이트', chromium: '크롬', uranium_ore: '우라늄', potash: '칼륨비료', phosphate: '인광석', lithium: '리튬', zinc: '아연', lead: '납', silver: '은', aluminum: '알루미늄', nickel: '니켈' };
    const LAYER = 'resource-monitor-rail';

    let index = null;
    let links = null; // how the missing ends are covered; without it every one of them is unconfirmed
    let indexPending = null;
    const loaded = new Map(); // bundle key -> { data, news }; news is optional
    const pending = new Map();
    const home = new Map(); // route key -> its loaded bundle

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (n, d = 0) => Number(n).toLocaleString('ko-KR', { maximumFractionDigits: d });
    const get = (p) => fetch(`${DIR}/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });
    const safeUrl = (u) => (/^https?:\/\//.test(u || '') ? u : '#');

    const loadIndex = () => {
        indexPending = indexPending || get('index.json').then((d) => (d.links ? get(d.links).catch(failed) : Promise.resolve(null)).then((l) => { links = l; index = d; return d; }))
            .catch((e) => { console.error('[Rail]', e); indexPending = null; return null; });
        return indexPending;
    };
    // Without arguments every function means Russian coal, the first bundle; commodity null means all of them.
    const bundles = (iso = 'RUS', commodity = 'coal') => (index?.bundles || []).filter((b) => b.scope[iso] && (commodity === null || b.scope[iso].includes(commodity)));
    const applies = (iso, commodity) => bundles(iso, commodity).length > 0;
    const ready = (iso, commodity) => applies(iso, commodity) && bundles(iso, commodity).every((b) => loaded.has(b.key));
    const failed = (e) => { console.error('[Rail]', e); return null; };
    /** Lines kept in a separate file for their licence. Without it the routes stay as they are. */
    const joinTracks = (data, tracks) => data.routes.forEach((r) => {
        const t = tracks?.routes[r.key];
        if (!t) return;
        // `base_from`: where a branch from the mine meets the route's own line, `base_to` the same for one to the port; t.km is the change in length.
        Object.assign(r, t.adds_to_line ? { path: r.path.slice(t.base_from, t.base_to === undefined ? undefined : t.base_to + 1), more: [t.path], km: r.km + t.km } : { path: t.path, more: t.more && [t.more], km: t.km },
            { gaps: t.gaps, line_status: t.line_status, tracks });
    });
    const loadBundle = (b) => {
        if (!pending.has(b.key)) {
            pending.set(b.key, Promise.all([get(b.file), get(b.news).catch(failed), b.tracks ? get(b.tracks).catch(failed) : null])
                .then(([data, news, tracks]) => {
                    if (tracks) tracks.file = b.tracks;
                    joinTracks(data, tracks);
                    const bundle = { data, news };
                    loaded.set(b.key, bundle);
                    data.routes.forEach((r) => home.set(r.key, bundle));
                    return bundle;
                })
                .catch((e) => { console.error('[Rail]', e); pending.delete(b.key); return null; }));
        }
        return pending.get(b.key);
    };
    /** Resolves to true once the lines of that country and commodity are here. */
    const load = (iso, commodity) => loadIndex().then(() => Promise.all(bundles(iso, commodity).map(loadBundle))).then(() => ready(iso, commodity));
    // Russian routes carry no country or commodity of their own: the bundle's scope is theirs.
    const routesOf = (bundle, iso = 'RUS', commodity = 'coal') => bundle.data.routes
        .filter((r) => (!r.countries || r.countries.includes(iso)) && (!r.commodities || commodity === null || r.commodities.includes(commodity)));
    const sets = (iso, commodity) => bundles(iso, commodity).map((b) => loaded.get(b.key)).filter(Boolean)
        .map((bundle) => ({ bundle, routes: routesOf(bundle, iso, commodity) }));
    const find = (id) => home.get(id)?.data.routes.find((r) => r.key === id) || null;
    // ---- the missing ends -----------------------------------------------
    const LINK_KM = 5; // the data reports a hole from 5 km up
    const MODE = { truck: '트럭', barge: '강 바지선', conveyor: '컨베이어', rail: '철도(선 자료 없음)', planned: '공사·계획 중', unknown: '수단 미확인' };
    const kmOf = ([x1, y1], [x2, y2]) => {
        const rad = Math.PI / 180;
        const h = Math.sin((y2 - y1) * rad / 2) ** 2 + Math.cos(y1 * rad) * Math.cos(y2 * rad) * Math.sin((x2 - x1) * rad / 2) ** 2;
        return 12742 * Math.asin(Math.sqrt(h));
    };
    const closest = (as, bs) => as.flatMap((a) => bs.map((b) => [a, b, kmOf(a, b)])).reduce((m, x) => (x[2] < m[2] ? x : m));
    /** Every stretch of the route that no drawn line covers: { mode, km, path, from, to, note }. */
    const linksOf = (r) => {
        if (r.links) return r.links;
        const data = home.get(r.key)?.data;
        const said = links?.connect[r.key];
        const pieces = [r.path, ...(r.more || [])].filter((p) => p?.length);
        const ends = pieces.flatMap((p) => [p[0], p[p.length - 1]]);
        const o = r.origin || data.origin;
        const begin = said?.from || (o.at && { name_ko: o.name_ko, at: o.at });
        const out = [];
        const add = (a, b, end, from, to) => {
            const s = said && said.end === end ? said : null;
            out.push({ mode: s?.mode || (end === 'middle' ? 'rail' : 'unknown'), km: Math.round(kmOf(a, b)), path: [a, b], from, to, source: s });
        };
        if (r.legs) {
            r.legs.forEach((g) => {
                if (!g.to_end_of) { out.push(g); return; }
                const line = find(g.to_end_of)?.path; // that bundle may not be here yet
                if (line?.length) out.push({ ...g, km: Math.round(kmOf(o.at, line[line.length - 1])), path: [o.at, line[line.length - 1]] });
            });
            if (out.length < r.legs.length) return out;
        } else if (!pieces.length) {
            if (said?.end === 'all' && begin && r.port.at) add(begin.at, r.port.at, 'all', begin.name_ko, r.port.name_ko);
        } else {
            // Gaps the data does not report are under 5 km, or a start that is a whole region.
            if (begin && (said?.from || r.gaps.some((g) => g.at === o.name_ko))) {
                const [a, b, d] = closest([begin.at], ends);
                if (d >= LINK_KM - 1) add(a, b, 'origin', begin.name_ko, '철도');
            }
            for (let i = 1; i < pieces.length; i += 1) {
                const [a, b, d] = closest(pieces.slice(0, i).flat(), [pieces[i][0], pieces[i][pieces[i].length - 1]]);
                if (d >= LINK_KM) add(a, b, 'middle', '철도', '철도');
            }
            if (r.port.at && r.gaps.some((g) => g.at !== o.name_ko)) {
                const [a, b, d] = closest(ends, [r.port.at]);
                if (d >= LINK_KM - 1) add(a, b, 'port', '철도', r.port.name_ko);
            }
        }
        r.links = out;
        return out;
    };
    /** A line cut into dashes, each a path of its own: the same on every map view. */
    const dashes = (path) => {
        const at = [0];
        for (let i = 1; i < path.length; i += 1) at.push(at[i - 1] + Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]));
        const total = at[at.length - 1];
        const n = Math.max(6, Math.min(90, Math.round(total * 9)));
        const point = (d) => {
            let i = 1;
            while (i < at.length - 1 && at[i] < d) i += 1;
            const f = at[i] > at[i - 1] ? (d - at[i - 1]) / (at[i] - at[i - 1]) : 0;
            return [path[i - 1][0] + (path[i][0] - path[i - 1][0]) * f, path[i - 1][1] + (path[i][1] - path[i - 1][1]) * f];
        };
        return Array.from({ length: n }, (_, k) => {
            const [a, b] = [total * k / n, total * (k + 0.55) / n];
            return [point(a), ...path.filter((_p, i) => at[i] > a && at[i] < b), point(b)];
        });
    };

    const bounds = (r) => {
        const links_ = linksOf(r).flatMap((g) => g.path);
        const pts = links_.length ? [r.path, ...(r.more || []), links_].flat() : r.path.length ? [r.path, ...(r.more || [])].flat() : [r.origin?.at, r.port.at].filter(Boolean);
        const xs = pts.map((p) => p[0]);
        const ys = pts.map((p) => p[1]);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 1], [Math.max(...xs) + 1, Math.max(...ys) + 1]];
    };

    // ---- map ------------------------------------------------------------
    /** `route` is the selected route's key. Routes share their trunk line, so
     *  the selected one is drawn last, on top. */
    const waiting = new Set();
    const layers = (h, { iso, commodity, route, onReady } = {}) => {
        if (!ready(iso, commodity)) {
            const id = `${iso}/${commodity}`;
            if (!waiting.has(id)) {
                waiting.add(id);
                load(iso, commodity).then((ok) => { waiting.delete(id); if (ok) onReady?.(); });
            }
            return [];
        }
        const on = (r) => r.key === route;
        const rows = sets(iso, commodity).flatMap((s) => s.routes).filter((r) => r.path.length || linksOf(r).length).sort((a, b) => on(a) - on(b));
        // A line in two pieces is two rows of the same route.
        const lines = rows.flatMap((r) => [r, ...(r.more || []).map((path) => ({ ...r, path }))]);
        const gaps = rows.flatMap((r) => linksOf(r).map((g) => ({ ...r, path: g.path })));
        const dashed = gaps.flatMap((r) => dashes(r.path).map((path) => ({ ...r, path })));
        const trig = [route, iso, commodity];
        return [
            // A wide, all but invisible line under the drawn one: 3 px is hard to hit with a finger.
            new h.PathLayer({
                id: `${LAYER}-hit`, data: [...lines, ...gaps], pickable: true, widthUnits: 'pixels', getPath: (r) => r.path, getWidth: 16,
                getColor: [148, 163, 184, 1], updateTriggers: { getPath: trig },
            }),
            new h.PathLayer({
                id: LAYER, data: lines, pickable: true, widthUnits: 'pixels', capRounded: true, jointRounded: true,
                getPath: (r) => r.path, getWidth: (r) => (on(r) ? 5 : 3),
                getColor: (r) => [...COLOR[r.group], !route || on(r) ? 235 : 50],
                updateTriggers: { getColor: trig, getWidth: trig, getPath: trig },
            }),
            new h.PathLayer({
                id: `${LAYER}-links`, data: dashed, widthUnits: 'pixels', getPath: (r) => r.path, getWidth: (r) => (on(r) ? 4 : 2.5),
                getColor: (r) => [...COLOR[r.group], !route || on(r) ? 235 : 50],
                updateTriggers: { getColor: trig, getWidth: trig, getPath: trig },
            }),
            new h.ScatterplotLayer({
                id: `${LAYER}-ports`, data: rows.filter((r) => r.port.at), pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
                getPosition: (r) => r.port.at, getRadius: 5, getFillColor: [15, 23, 42, 230], getLineWidth: 2.5,
                getLineColor: (r) => [...COLOR[r.group], !route || on(r) ? 255 : 70],
                updateTriggers: { getLineColor: trig, getPosition: trig },
            }),
        ];
    };
    const routeOf = (info) => ([LAYER, `${LAYER}-hit`, `${LAYER}-ports`].includes(info?.layer?.id) ? info.object || null : null);

    // ---- text -----------------------------------------------------------
    const swatch = (group) => `<i class="rm-pipe-sw" style="--c:rgb(${COLOR[group].join(',')})"></i>`;
    const goods = (r) => (r.commodities || ['coal']).map((c) => COMMODITY[c] || c).join('·');
    /** "광궤 1,520 mm", or both where the line changes gauge. */
    const width = (mm) => `${mm === 1435 ? '표준궤' : mm > 1435 ? '광궤' : '협궤'} ${fmt(mm)} mm`;
    const gaugeOf = (r) => (r.gauge ? r.gauge.mm.map(width).join(' ↔ ') || '미확인' : '');
    const dash = '<i style="display:inline-block;width:18px;border-top:2px dashed currentColor;vertical-align:middle;margin-right:5px"></i>';
    const review = '<span class="rm-badge rm-badge-review">원문 미확인</span>';

    // ---- who owns it ----------------------------------------------------
    const nation = (data, iso) => (iso ? data.country_names[iso] || iso : '국적 미확인');
    /** "프랑스", or both countries when the two largest hold the same share. */
    const holderNations = (data, o) => (o.largest_holder
        ? [...new Set([o.holder_country, ...o.other_holders.filter((x) => x.equal).map((x) => x.country)])].map((c) => nation(data, c)).join('·')
        : '확인하지 못함');
    const pct = (n) => (n == null ? '지분율 미확인' : `${fmt(n, 1)}%`);
    // The largest holder of a widely held company does not run it; its flag alone would say it does.
    const minor = (o) => o.share_pct != null && o.share_pct < 20;
    /** The operator's largest holder in one line, for the list and the tooltip. */
    const operatorLine = (data, r) => {
        const o = r.owners?.find((x) => x.role === 'operator');
        if (!o) return '';
        const tie = o.other_holders.some((x) => x.equal);
        return `운영사 최대 주주: ${esc(holderNations(data, o))}${tie ? ' (지분 같음)' : minor(o) ? ` ${pct(o.share_pct)}(지배 지분 아님)` : ''}${o.verified ? '' : ' · 원문 미확인'}`;
    };
    const cited = (x) => `<a href="${esc(safeUrl(x.source_url))}" target="_blank" rel="noopener">${esc(x.source_title)}</a>`;
    const owner = (data, o) => `<li><b>${esc(o.company)}</b> ${o.verified ? '' : review}
        <span class="rm-cite-text">최대 주주 <b>${o.largest_holder ? `${esc(o.largest_holder)} · ${esc(nation(data, o.holder_country))}` : '확인하지 못함'}</b>${o.largest_holder ? ` · ${pct(o.share_pct)}${minor(o) ? '(지배 지분 아님)' : ''}` : ''}
        <br>${o.state_owned == null ? '국영 여부 미확인' : o.state_owned ? '국영' : '국영 아님'}
        ${o.other_holders.length ? `<br>다른 주주: ${o.other_holders.map((x) => `${esc(x.name)}${x.country ? ` · ${esc(nation(data, x.country))}` : ''}${x.share_pct == null ? '' : ` · ${pct(x.share_pct)}`}${x.equal ? ' (최대 주주와 지분 같음)' : ''}`).join(', ')}` : ''}
        ${o.note_ko ? `<br>${esc(o.note_ko)}` : ''}<br>${esc(o.as_of)} 기준 · ${cited(o)}</span></li>`;
    const ownersHtml = (data, r) => {
        if (!r.owners) return '';
        const of = (role) => r.owners.filter((o) => o.role === role);
        return `<h4>최대 주주</h4><p class="rm-small rm-dim">${esc(data.owner_basis_ko)}</p>
            ${Object.entries(data.roles).filter(([k]) => of(k).length).map(([k, ko]) => `<p class="rm-small"><b>${esc(ko)}</b></p><ul class="rm-cites">${of(k).map((o) => owner(data, o)).join('')}</ul>`).join('')}
            ${r.missing.length ? `<p class="rm-small rm-dim">확인하지 못한 대상: ${r.missing.map((k) => esc(data.roles[k])).join(', ')}</p>` : ''}
            ${r.owners.some((o) => !o.verified) ? '<p class="rm-small rm-dim"><b>원문 미확인</b>은 검색 결과로만 본 내용이라 지분율을 싣지 않았습니다.</p>' : ''}
            ${r.funders.length ? `<h4>자금·건설</h4><p class="rm-small rm-dim">돈을 빌려주거나 공사를 맡은 곳이며 주주가 아닙니다.</p><ul class="rm-cites">${r.funders.map((f) => `<li>${esc(f.kind)} · <b>${esc(f.name)}</b>${f.country ? ` · ${esc(nation(data, f.country))}` : ''} ${f.verified ? '' : review}
                <span class="rm-cite-text">${esc(f.note_ko)}<br>${esc(f.as_of)} 기준 · ${cited(f)}</span></li>`).join('')}</ul>` : ''}`;
    };

    const tooltip = (info) => {
        const r = routeOf(info);
        const { data } = home.get(r.key);
        return `<div class="tooltip-title">${esc(r.name_ko)}</div>
            <div class="tooltip-stat"><span>${esc(data.groups[r.group])} · ${esc(r.via_ko)}</span><span>${esc(goods(r))}</span></div>
            ${r.gauge ? `<div class="tooltip-stat"><span>궤간: ${gaugeOf(r)}</span></div>` : ''}
            ${r.owners ? `<div class="tooltip-stat"><span>${operatorLine(data, r)}</span></div>` : ''}
            <div class="tooltip-stat"><span>${esc(data.note_ko)}</span></div>`;
    };
    // Its credit has to be readable: the legend has no link colour of its own.
    const osm = (t) => `<a style="color:inherit" href="${esc(safeUrl(t.source.attribution_url))}" target="_blank" rel="noopener">${esc(t.source.attribution)}</a>`;
    const tracksOf = (routes) => routes.find((r) => r.tracks)?.tracks;
    const groupsOf = ({ bundle, routes }) => Object.entries(bundle.data.groups).filter(([k]) => routes.some((r) => r.group === k));
    // Two bundles can share a country: the wording and the credit are said once.
    const legendHtml = (iso, commodity) => {
        const all = sets(iso, commodity), routes = all.flatMap((s) => s.routes);
        const drawn = all.flatMap(({ bundle, routes: own }) => groupsOf({ bundle, routes: own.filter((r) => r.path.length || linksOf(r).length) }));
        const notes = drawn.length ? [...new Set(all.map(({ bundle }) => bundle.data.note_ko))] : all.length ? ['철로 자료가 없어 선을 그리지 않았습니다.'] : [];
        return `${drawn.map(([k, ko]) => `<span>${swatch(k)}${esc(ko)}</span>`).join('')}
        ${routes.some((r) => linksOf(r).length) ? `<span>${dash}점선 = 트럭·강 운송이나 철로 자료가 없는 구간</span>` : ''}${notes.map((n) => `<span>${esc(n)}</span>`).join('')}${tracksOf(routes) ? `<span>${osm(tracksOf(routes))}</span>` : ''}`;
    };

    const newsFor = (news, r) => (news?.items || []).filter((n) => [r.group, r.key, 'all'].some((k) => n.routes.includes(k)))
        .sort((a, b) => (b.date || '').localeCompare(a.date || ''));
    const cite = (n) => (n.agency ? `${esc(n.agency)} 인용, ${esc(n.outlet)}` : esc(n.outlet));
    const article = (n) => `<li><a href="${esc(safeUrl(n.url))}" target="_blank" rel="noopener" title="${esc(n.title)}">${esc(n.title_ko)}</a>
        ${n.verified ? '' : review}
        <span class="rm-cite-text">${cite(n)} · ${n.date ? esc(n.date) : '날짜 미확인'}${n.routes.includes('all') ? ' · 러시아 철도 전체' : ''}<br>${esc(n.summary_ko)}
        ${n.verified ? n.figures.map((f) => `<br>${esc(f.label)} <b>${esc(f.value)} ${esc(f.unit)}</b> · ${esc(f.as_of)} 기준${f.agency ? ` · ${esc(f.agency)}` : ''}`).join('') : ''}</span></li>`;
    const newsHtml = (news, r) => {
        if (!news) return '<p class="rm-small rm-dim">기사 목록을 불러오지 못했습니다.</p>';
        const rows = newsFor(news, r);
        const byTopic = news.topics.map((t) => [t, rows.filter((n) => n.topic === t)]);
        const empty = byTopic.filter(([, list]) => !list.length).map(([t]) => t);
        return `${byTopic.filter(([, list]) => list.length).map(([t, list]) => `<h4>${esc(t)}</h4><ul class="rm-cites">${list.map(article).join('')}</ul>`).join('')}
            ${empty.length ? `<p class="rm-small rm-dim">아직 등록한 기사가 없는 주제: ${empty.map(esc).join(', ')}</p>` : ''}
            ${rows.some((n) => !n.verified) ? '<p class="rm-small rm-dim"><b>원문 미확인</b>은 검색 결과로만 본 기사입니다. 수치는 싣지 않았습니다. 링크에 마우스를 올리면 원제가 나옵니다.</p>' : ''}
            <p class="rm-small rm-dim">${esc(news.as_of)} 기준 목록</p>`;
    };
    const sourceHtml = (data, routes) => {
        const s = data.source;
        const t = tracksOf(routes);
        const credit = t ? `<p class="rm-small rm-src">${routes.length > 1 ? `${esc(routes.filter((r) => r.tracks).map((r) => r.name_ko).join(', '))}의 ` : ''}철로: ${osm(t)} · <a href="${esc(safeUrl(t.source.license_url))}" target="_blank" rel="noopener">${esc(t.source.license)}</a> · ${esc(t.source.release)} 판<br>
            <span class="rm-dim">${esc(t.changes_ko)} <a href="${DIR}/${esc(t.file)}" target="_blank" rel="noopener">가공한 선 자료</a>도 같은 조건(ODbL)으로 공개합니다.</span></p>` : '';
        const places = `<span class="rm-dim">항만 위치: ${esc(data.port_source)}${data.origin ? ` · 탄광 위치: ${esc(data.origin.source)}` : ' · 출발점 위치: 노선별 출발 항목의 자료'}</span>`;
        if (routes.every((r) => r.tracks && !r.more)) return `${credit}<p class="rm-small rm-src">${places}</p>`;
        return `<p class="rm-small rm-src">${esc(s.label_ko || '철로')}: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> · ${esc(s.release)} · <a href="${esc(s.license_url)}" target="_blank" rel="noopener">${esc(s.license)}</a><br>
            ${places}</p>${credit}`;
    };
    const noteHtml = (data, r) => `<p class="rm-small"><b>${esc(data.note_ko)}</b></p><p class="rm-small rm-dim">${r?.tracks && !r.more ? '' : esc(data.method_ko)}${r?.tracks ? ` ${esc(r.tracks.method_ko)}` : ''}</p>`;

    const lineState = (r) => (r.legs ? ` · ${r.legs.map((g) => MODE[g.mode]).filter((m, i, l) => m !== l[i - 1]).join(' → ')}` : r.line_status === 'no_track' ? ' · 철로 자료 없음' : r.gaps.length ? (r.line_status ? ' · 일부 구간 자료 없음' : ' · 항만 앞 끊김') : '');
    const listHtml = (iso, commodity) => {
        if (!ready(iso, commodity)) return '<p class="rm-small rm-dim">철도 노선 자료를 불러오지 못했습니다.</p>';
        return sets(iso, commodity).map((s) => {
            const { data } = s.bundle;
            return `${noteHtml(data)}${s.routes.length > 1 ? '<p class="rm-small rm-dim">여러 노선이 함께 쓰는 구간은 지도에서 한 색으로 보입니다. 아래에서 고르면 그 노선만 진하게 나옵니다.</p>' : ''}${groupsOf(s).map(([k, ko]) => `<section class="rm-sec"><h4>${esc(ko)}</h4><ul class="rm-facs">${s.routes.filter((r) => r.group === k).map((r) => `<li>
            <button type="button" class="rm-fac" data-rm-rail="${esc(r.key)}">${swatch(k)}
            <span class="rm-fac-main"><span class="rm-fac-name">${esc(r.name_ko)}</span><span class="rm-fac-sub">${esc(r.via_ko)}${lineState(r)}</span>${r.gauge ? `<span class="rm-fac-sub">궤간: ${gaugeOf(r)}</span>` : ''}${r.owners ? `<span class="rm-fac-sub">${operatorLine(data, r)}</span>` : ''}</span></button></li>`).join('')}</ul></section>`).join('')}
            ${s.routes.flatMap((r) => r.gaps).map((g) => `<p class="rm-small rm-dim">${esc(g.at)}: ${esc(g.ko)}</p>`).join('')}${sourceHtml(data, s.routes)}`;
        }).join('');
    };

    const detailHtml = (r) => {
        const { data, news } = home.get(r.key);
        const o = r.origin || data.origin;
        const place = [o.facility, o.source && r.origin ? `위치: ${o.source}` : ''].filter(Boolean).join(' · ');
        return `<div class="rm-detail">
        <p class="rm-type">${swatch(r.group)} ${esc(goods(r))} ${r.legs ? '운송 경로' : '철도 노선'} · ${esc(data.groups[r.group])}</p>
        <h3>${esc(r.name_ko)}</h3>
        ${noteHtml(data, r)}
        ${r.countries ? `<div class="rm-kv"><span>지나는 나라</span><span>${r.countries.map((c) => esc(nation(data, c))).join(', ')}</span></div>` : ''}
        ${r.gauge ? `<div class="rm-kv"><span>궤간</span><span>${gaugeOf(r)} <span class="rm-dim">${r.gauge.note_ko ? `${esc(r.gauge.note_ko)}<br>` : ''}선로 폭. 1,435 mm보다 넓으면 광궤, 좁으면 협궤 · <a href="${esc(safeUrl(data.gauge_source.url))}" target="_blank" rel="noopener">${esc(data.gauge_source.title)}</a>, 노선별 공개 자료</span></span></div>` : ''}
        <div class="rm-kv"><span>경유</span><span>${esc(r.via_ko)}</span></div>
        <div class="rm-kv"><span>출발</span><span>${esc(o.name_ko)} <span class="rm-dim">${place ? `${esc(place)}<br>` : ''}${esc(o.rule_ko)}</span></span></div>
        <div class="rm-kv"><span>도착</span><span>${esc(r.port.name_ko)}${r.port.id ? '항' : ''}</span></div>
        ${r.path.length ? `<div class="rm-kv"><span>선 길이</span><span>약 ${fmt(r.km)} km <span class="rm-dim">지도에 그린 선의 길이. 운임 거리가 아님</span></span></div>`
        : r.legs ? '' : '<div class="rm-kv"><span>노선 그림</span><span class="rm-review-t">자료 없음: 원본 철로 자료에 이 철도가 없습니다.</span></div>'}
        ${r.gaps.map((g) => `<div class="rm-kv"><span>끊긴 구간</span><span class="rm-review-t">${r.line_status ? `${esc(g.at)}: ` : ''}${esc(g.ko)}</span></div>`).join('')}
        ${linksOf(r).map((g) => `<div class="rm-kv"><span>점선 구간</span><span>${esc(MODE[g.mode])} · 약 ${fmt(g.km)} km${g.from ? ` · ${esc(g.from)} ~ ${esc(g.to)}` : ''}${g.source ? ` ${review}` : ''}
            <span class="rm-dim">${g.source ? `<br>${esc(g.source.note_ko)} ${cited(g.source)}` : ''}<br>${g.mode === 'barge' && g.path.length > 2 ? '강을 따라 그린 길이입니다.' : '두 끝을 곧게 이은 거리이며 실제 길이 아닙니다.'}</span></span></div>`).join('')}
        ${ownersHtml(data, r)}
        <h4>관련 기사</h4>${newsHtml(news, r)}${sourceHtml(data, [r])}</div>`;
    };

    loadIndex(); // small; lets applies() answer at once when the page draws
    window.ResourceMonitorRail = { load, ready, applies, layers, routeOf, find, tooltip, legendHtml, listHtml, detailHtml, bounds };
})();
