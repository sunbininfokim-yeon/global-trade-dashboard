// 자원 모니터 (원자재 › 모니터링) -- country -> oil/gas fields, mines, smelters,
// steel plants on a flat map.
//
// Data: public/data/resource_monitor/ (built by scripts/resource_monitor/, see
// its README). index.json drives the world view (count + status per country
// and commodity); countries/<ISO3>.json is fetched only when a country opens;
// country_summary.json holds national production/reserves series (USGS),
// which are a different thing from a facility's own reported output and are
// never added to it.
//
// Matching is by ISO3 only: a map feature's id -> host.resolveIso3() -> shard.
// No country names are compared anywhere in this file.
//
// What is drawn: a facility gets a point only when it has coordinates and the
// build's geo check passed (ok / near_border / offshore_ok). The 245
// 'mismatch' rows (point lands in another country, or offshore nearest-country
// disagrees) and the 624 rows without usable coordinates stay in the list
// with a reason -- the coordinates are never moved or guessed here.
//
// "No facilities" is never shown as zero. index.json carries a status per
// country x commodity and the panel prints a fixed sentence for each.
//
// Everything needed from app.js comes through the host object passed to
// mount() (resourceMonitorHost in app.js), the same way export-controls.js is
// wired.
(() => {
    const DIR = '/public/data/resource_monitor';

    const GROUPS = [
        { key: 'energy', label: '에너지', items: [['oil_gas', '원유·가스'], ['oil', '원유'], ['gas', '천연가스'], ['coal', '석탄']] },
        { key: 'ore', label: '광석', items: [['iron_ore', '철광석'], ['bauxite', '보크사이트'], ['manganese', '망간'], ['chromium', '크롬']] },
        { key: 'metal', label: '금속', items: [['copper', '구리'], ['nickel', '니켈'], ['cobalt', '코발트'], ['lithium', '리튬'], ['rare_earths', '희토류'], ['aluminum', '알루미늄'], ['zinc', '아연'], ['lead', '납'], ['tin', '주석'], ['graphite', '흑연'], ['gold', '금'], ['silver', '은'], ['platinum', '백금']] },
        { key: 'steel', label: '철강', items: [['steel', '철강(제철소)']] },
    ];
    const COMMODITY_KO = Object.fromEntries(GROUPS.flatMap((g) => g.items));
    COMMODITY_KO.oil_gas = '원유·가스';
    const groupOf = (key) => GROUPS.find((g) => g.items.some(([k]) => k === key))?.key || 'energy';

    const TYPES = {
        oil_gas_field: { ko: '유전·가스전', color: [251, 191, 36] },
        coal_mine: { ko: '석탄광', color: [148, 163, 184] },
        ore_mine: { ko: '철광석 광산', color: [234, 88, 12] },
        metal_mine: { ko: '금속 광산', color: [45, 212, 191] },
        smelter: { ko: '제련소', color: [244, 114, 182] },
        processing_plant: { ko: '가공공장', color: [167, 139, 250] },
        refinery: { ko: '정제시설', color: [232, 121, 249] },
        steel_plant: { ko: '제철소', color: [56, 189, 248] },
    };
    const typeKo = (t) => TYPES[t]?.ko || t;
    const typeColor = (t) => TYPES[t]?.color || [203, 213, 225];

    const STATUS_KO = {
        operating: '가동', development: '개발 중', discovered: '발견', shut_in: '생산 중단',
        closed: '폐쇄', unknown: '미상',
    };
    const STATUS_ORDER = ['operating', 'development', 'shut_in', 'discovered', 'unknown', 'closed'];

    // index.json status -> the sentence the panel prints. Absence is never 0.
    const COVERAGE_KO = {
        ok: '',
        none_in_source: '출처에 이 나라 행은 있으나 해당 품목 시설이 0곳입니다. 실제로 없다는 뜻은 아닙니다.',
        not_covered: '이 품목의 출처가 이 나라를 다루지 않습니다(출처 범위 밖).',
        no_public_data: '재배포 가능한 공개 자료를 찾지 못했습니다(공개 자료 없음).',
        license_pending: '자료는 있으나 라이선스 확인 전이라 표시하지 않습니다.',
    };

    const GEO_KO = {
        ok: '국가 경계 안',
        near_border: '경계 근접(지도 경계가 거칠어 허용 거리 안)',
        offshore_ok: '해상(최근접국 일치)',
        mismatch: '검토 필요 — 빌드의 좌표 검사에서 다른 나라와 걸림(좌표는 출처 원값 그대로)',
        missing: '좌표 없음 — 출처에 위치가 없어 시설 점을 찍지 않음',
    };
    // Why a point sits in the human-review queue (audit/geo_check_report.json).
    const REASON_KO = {
        offshore_other: '해상 시설인데 가장 가까운 육지가 다른 나라',
        inside_other: '좌표가 다른 나라 국경 안',
        outside_tolerance: '국경에서 허용 거리(15km) 밖',
        missing_feature: '지도에 이 나라 도형이 없음',
        shared: '공동 개발·공동 소유',
    };
    const MAPPABLE = new Set(['ok', 'near_border', 'offshore_ok']);
    const REVIEW_LINE = [251, 146, 60];

    const PAGE = 60;

    let manifest = null;
    let index = null;
    let summary = null;
    let rigCount = null;
    let basePromise = null;
    let audit = null;
    let capitals = {};
    let energy = null;
    const shards = new Map();
    // Facilities that belong to another country but concern this one
    // (shared fields, offshore fields nearer this coast, points inside this
    // border): iso -> [{ id, owner, relation }]. Built from the audit file so
    // a cross-border field opens from either country.
    const related = new Map();
    const auditById = new Map();
    const relatedResolved = new Map();

    const ui = {
        host: null,
        panel: null,
        legend: null,
        commodity: 'oil_gas',
        iso: null,
        facilityId: null,
        allInCountry: false,
        typeFilter: null,
        listLimit: PAGE,
        hoverId: null,
    };

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (v) => {
        if (v == null || !Number.isFinite(Number(v))) return '—';
        const n = Number(v);
        return Math.abs(n) >= 100 ? Math.round(n).toLocaleString('ko-KR') : n.toLocaleString('ko-KR', { maximumFractionDigits: 3 });
    };

    const fetchJson = (path) => fetch(`${DIR}/${path}`, { cache: 'no-cache' }).then((r) => {
        if (!r.ok) throw new Error(`${path} ${r.status}`);
        return r.json();
    });

    const loadBase = () => {
        if (basePromise) return basePromise;
        basePromise = Promise.all([
            fetchJson('manifest.json'),
            fetchJson('index.json'),
            fetchJson('country_summary.json').catch(() => ({})),
            fetchJson('audit/geo_check_report.json').catch(() => null),
            fetch('/public/data/reference/capitals_ne110m_v1.json', { cache: 'no-cache' })
                .then((r) => (r.ok ? r.json() : null)).catch(() => null),
            // National oil/gas/coal production (EIA), built outside resource_monitor/
            // (scripts/energy_production/). Optional: absent file = section says so.
            fetch('/public/data/energy_production/national_v1.json', { cache: 'no-cache' })
                .then((r) => (r.ok ? r.json() : null)).catch(() => null),
        ]).then(([m, ix, cs, au, caps, en]) => {
            manifest = m; index = ix; summary = cs; audit = au; capitals = caps?.capitals || {};
            energy = en;
            buildRelations();
        }).catch((err) => {
            console.error('[ResourceMonitor] base data failed', err);
            basePromise = null;
            throw err;
        });
        return basePromise;
    };

    const buildRelations = () => {
        related.clear();
        auditById.clear();
        const add = (iso, entry) => {
            if (!iso || iso === entry.owner || iso === '-99') return;
            if (!related.has(iso)) related.set(iso, []);
            if (!related.get(iso).some((e) => e.id === entry.id)) related.get(iso).push(entry);
        };
        for (const m of audit?.mismatches || []) {
            auditById.set(m.id, m);
            add(m.map_id, { id: m.id, owner: m.country, relation: m.reason });
        }
        for (const sh of audit?.shared || []) {
            for (const o of sh.shared_with || []) add(o, { id: sh.id, owner: sh.country, relation: 'shared' });
        }
    };

    const loadShard = (iso) => {
        if (!shards.has(iso)) {
            shards.set(iso, fetchJson(`countries/${iso}.json`).catch((err) => {
                console.error('[ResourceMonitor] shard failed', iso, err);
                shards.delete(iso);
                return null;
            }));
        }
        return shards.get(iso);
    };
    // Remember resolved shards synchronously so layers() can read them.
    const resolvedShards = new Map();

    const loadRigCount = () => {
        if (rigCount) return Promise.resolve(rigCount);
        return fetch('/public/data/rig_count_v1.json', { cache: 'no-cache' })
            .then((r) => (r.ok ? r.json() : null))
            .then((d) => { rigCount = d; return d; })
            .catch(() => null);
    };

    // ---- names ----------------------------------------------------------
    const ISO3_TO_2 = (() => {
        const s = ''
        + 'ABWAWAFGAFAGOAOAIAAIALAAXALBALANDADAREAEARGARARMAMASMASATAAQATFTFATGAGAUSAUAUTATAZEAZBDIBIBELBEBENBJ'
        + 'BESBQBFABFBGDBDBGRBGBHRBHBHSBSBIHBABLMBLBLRBYBLZBZBMUBMBOLBOBRABRBRBBBBRNBNBTNBTBVTBVBWABWCAFCFCANCA'
        + 'CCKCCCHECHCHLCLCHNCNCIVCICMRCMCODCDCOGCGCOKCKCOLCOCOMKMCPVCVCRICRCUBCUCUWCWCXRCXCYMKYCYPCYCZECZDEUDE'
        + 'DJIDJDMADMDNKDKDOMDODZADZECUECEGYEGERIERESHEHESPESESTEEETHETFINFIFJIFJFLKFKFRAFRFROFOFSMFMGABGAGBRGB'
        + 'GEOGEGGYGGGHAGHGIBGIGINGNGLPGPGMBGMGNBGWGNQGQGRCGRGRDGDGRLGLGTMGTGUFGFGUMGUGUYGYHKGHKHMDHMHNDHNHRVHR'
        + 'HTIHTHUNHUIDNIDIMNIMINDINIOTIOIRLIEIRNIRIRQIQISLISISRILITAITJAMJMJEYJEJORJOJPNJPKAZKZKENKEKGZKGKHMKH'
        + 'KIRKIKNAKNKORKRKWTKWLAOLALBNLBLBRLRLBYLYLCALCLIELILKALKLSOLSLTULTLUXLULVALVMACMOMAFMFMARMAMCOMCMDAMD'
        + 'MDGMGMDVMVMEXMXMHLMHMKDMKMLIMLMLTMTMMRMMMNEMEMNGMNMNPMPMOZMZMRTMRMSRMSMTQMQMUSMUMWIMWMYSMYMYTYTNAMNA'
        + 'NCLNCNERNENFKNFNGANGNICNINIUNUNLDNLNORNONPLNPNRUNRNZLNZOMNOMPAKPKPANPAPCNPNPERPEPHLPHPLWPWPNGPGPOLPL'
        + 'PRIPRPRKKPPRTPTPRYPYPSEPSPYFPFQATQAREUREROURORUSRURWARWSAUSASDNSDSENSNSGPSGSGSGSSHNSHSJMSJSLBSBSLESL'
        + 'SLVSVSMRSMSOMSOSPMPMSRBRSSSDSSSTPSTSURSRSVKSKSVNSISWESESWZSZSXMSXSYCSCSYRSYTCATCTCDTDTGOTGTHATHTJKTJ'
        + 'TKLTKTKMTMTLSTLTONTOTTOTTTUNTNTURTRTUVTVTWNTWTZATZUGAUGUKRUAUMIUMURYUYUSAUSUZBUZVATVAVCTVCVENVEVGBVG'
        + 'VIRVIVNMVNVUTVUWLFWFWSMWSYEMYEZAFZAZMBZMZWEZW';
        const out = {};
        for (let i = 0; i + 5 <= s.length; i += 5) out[s.slice(i, i + 3)] = s.slice(i + 3, i + 5);
        return out;
    })();
    let koRegion = null;
    try { koRegion = new Intl.DisplayNames(['ko'], { type: 'region' }); } catch (_) { /* old browser */ }
    const nameOf = (iso) => {
        if (!iso) return '';
        // Codes without an ISO 3166-1 alpha-2 that Intl can name.
        const EXTRA = { XKX: '코소보', '-99': '' };
        if (EXTRA[iso] != null) return EXTRA[iso] || iso;
        let intl = '';
        try { intl = ISO3_TO_2[iso] && koRegion ? koRegion.of(ISO3_TO_2[iso]) : ''; } catch (_) { intl = ''; }
        return intl || ui.host?.isoLabel(iso) || iso;
    };

    // ---- index helpers --------------------------------------------------
    /** { count, status } for one country and the selected commodity key. */
    const coverage = (iso, key = ui.commodity) => {
        const row = index?.[iso];
        if (!row) return { count: null, status: 'not_covered' };
        if (key === 'oil_gas') {
            const o = row.oil || {};
            const g = row.gas || {};
            const ok = o.status === 'ok' || g.status === 'ok';
            const count = o.field_count ?? Math.max(o.count || 0, g.count || 0);
            return ok ? { count, status: 'ok' } : { count: null, status: o.status || g.status || 'not_covered' };
        }
        const e = row[key];
        return e ? { count: e.count, status: e.status } : { count: null, status: 'not_covered' };
    };

    const matchesCommodity = (f, key = ui.commodity) => {
        if (key === 'oil_gas') return f.commodities?.includes('oil') || f.commodities?.includes('gas');
        return f.commodities?.includes(key);
    };

    const geoState = (f) => {
        const L = f.location || {};
        const has = Number.isFinite(L.lon) && Number.isFinite(L.lat);
        if (!has || !f.geo_check) return 'missing';
        return f.geo_check;
    };
    const isMappable = (f) => MAPPABLE.has(geoState(f));
    const isReview = (f) => geoState(f) === 'mismatch';
    // Drawn = has source coordinates. Review-queue points are drawn too, with
    // an orange ring, so a cross-border field shows from both countries.
    const isDrawable = (f) => isMappable(f) || isReview(f);

    const ownAndRelated = (iso) => [...(resolvedShards.get(iso) || []), ...(relatedResolved.get(iso) || [])];
    const facilitiesFor = (iso) => {
        const all = ownAndRelated(iso);
        return ui.allInCountry ? all : all.filter((f) => matchesCommodity(f));
    };
    const findFacility = (id) => ownAndRelated(ui.iso).find((x) => x.id === id);
    const passFilter = (f) => {
        if (!ui.typeFilter) return true;
        if (ui.typeFilter === '__review') return isReview(f) || !!f._via;
        if (ui.typeFilter === '__nocoords') return !isDrawable(f);
        return f.facility_type === ui.typeFilter;
    };

    // ---- world colour scale --------------------------------------------
    const BINS = [1, 5, 20, 100, 500];
    const SEQ = [
        [20, 83, 45, 150], [21, 128, 61, 165], [22, 163, 74, 180],
        [74, 222, 128, 195], [187, 247, 208, 210],
    ];
    const NONE_FILL = [71, 85, 105, 110];
    const binOf = (n) => {
        let b = -1;
        for (let i = 0; i < BINS.length; i += 1) if (n >= BINS[i]) b = i;
        return b;
    };
    const worldFill = (iso) => {
        const c = coverage(iso);
        if (c.status === 'ok' && c.count > 0) return SEQ[binOf(c.count)] || SEQ[0];
        if (c.status === 'none_in_source') return NONE_FILL;
        return [0, 0, 0, 0];
    };

    // ---- bounds ---------------------------------------------------------
    const featureByIso = (iso) => (ui.host?.worldGeo()?.features || []).find((f) => ui.host.resolveIso3(f) === iso);
    const boundsOf = (feature, points) => {
        const lons = [];
        const lats = [];
        const walk = (c) => {
            if (typeof c[0] === 'number') { lons.push(c[0]); lats.push(c[1]); return; }
            c.forEach(walk);
        };
        if (feature?.geometry?.coordinates) walk(feature.geometry.coordinates);
        for (const p of points || []) { lons.push(p.location.lon); lats.push(p.location.lat); }
        if (!lons.length) return null;
        let w = Math.min(...lons);
        let e = Math.max(...lons);
        // Countries across the antimeridian (Russia, Fiji, US Aleutians):
        // shift western longitudes east so the box is the short way round.
        if (e - w > 180) {
            const shifted = lons.map((x) => (x < 0 ? x + 360 : x));
            w = Math.min(...shifted);
            e = Math.max(...shifted);
        }
        return [[w, Math.max(-80, Math.min(...lats))], [e, Math.min(84, Math.max(...lats))]];
    };

    // ---- map layers -----------------------------------------------------
    const layers = () => {
        const h = ui.host;
        const key = [ui.commodity, ui.iso, ui.allInCountry, ui.typeFilter].join('|');
        const out = [
            ...h.worldBaseLayers({ id: 'resource-monitor' }),
            new h.GeoJsonLayer({
                id: 'resource-monitor-countries',
                data: h.worldGeo(),
                stroked: true,
                filled: true,
                pickable: true,
                autoHighlight: !ui.iso,
                highlightColor: [255, 255, 255, 45],
                lineWidthUnits: 'pixels',
                lineWidthMinPixels: 1,
                getFillColor: (f) => {
                    const iso = h.resolveIso3(f);
                    if (ui.iso) return iso === ui.iso ? [15, 23, 42, 60] : [2, 6, 23, 150];
                    return worldFill(iso);
                },
                getLineColor: (f) => {
                    const iso = h.resolveIso3(f);
                    if (iso && iso === ui.iso) return [240, 249, 255, 230];
                    return [148, 163, 184, ui.iso ? 50 : 70];
                },
                getLineWidth: (f) => (h.resolveIso3(f) === ui.iso ? 2.5 : 0.6),
                updateTriggers: { getFillColor: [key], getLineColor: [key], getLineWidth: [key] },
            }),
        ];
        if (ui.iso) {
            const list = facilitiesFor(ui.iso);
            const pts = list.filter(isDrawable).filter(passFilter);
            out.push(new h.ScatterplotLayer({
                id: 'resource-monitor-facilities',
                data: pts,
                pickable: true,
                stroked: true,
                filled: true,
                radiusUnits: 'pixels',
                lineWidthUnits: 'pixels',
                getPosition: (f) => [f.location.lon, f.location.lat],
                getRadius: (f) => (f.id === ui.facilityId ? 8 : f.id === ui.hoverId ? 6.5 : 4.5),
                getFillColor: (f) => {
                    const [r, g, b] = typeColor(f.facility_type);
                    // Approximate positions are drawn hollow: the point is a
                    // district/cluster representative, not the pit or plant.
                    return f.location.accuracy === 'exact' ? [r, g, b, 225] : [r, g, b, 45];
                },
                getLineColor: (f) => {
                    if (f.id === ui.facilityId) return [255, 255, 255, 255];
                    if (isReview(f)) return [...REVIEW_LINE, 255];
                    return [...typeColor(f.facility_type), 255];
                },
                getLineWidth: (f) => (f.id === ui.facilityId ? 2.5 : isReview(f) ? 2.2 : 1.2),
                updateTriggers: {
                    getRadius: [ui.facilityId, ui.hoverId],
                    getLineColor: [ui.facilityId],
                    getLineWidth: [ui.facilityId],
                },
            }));
            // One marker for "N facilities here have no coordinates", parked on
            // the capital. It stands for the country's list, not a location.
            const noCoords = list.filter((f) => !isDrawable(f));
            const cap = capitals[ui.iso];
            if (noCoords.length && cap) {
                out.push(new h.ScatterplotLayer({
                    id: 'resource-monitor-nocoords',
                    data: [{ cap, n: noCoords.length }],
                    pickable: true,
                    stroked: true,
                    filled: true,
                    radiusUnits: 'pixels',
                    lineWidthUnits: 'pixels',
                    getPosition: (d) => [d.cap.lon, d.cap.lat],
                    getRadius: ui.typeFilter === '__nocoords' ? 13 : 11,
                    getFillColor: [100, 116, 139, 190],
                    getLineColor: [241, 245, 249, 235],
                    getLineWidth: 2,
                    updateTriggers: { getRadius: [ui.typeFilter] },
                }));
            }
        }
        return out;
    };

    // ---- panel: shared pieces -------------------------------------------
    const filtersHtml = () => {
        const g = groupOf(ui.commodity);
        const group = GROUPS.find((x) => x.key === g);
        return `
            <div class="rm-tabs" role="tablist" aria-label="분류">
                ${GROUPS.map((x) => `<button type="button" role="tab" class="rm-tab${x.key === g ? ' is-on' : ''}" aria-selected="${x.key === g}" data-rm-group="${x.key}">${x.label}</button>`).join('')}
            </div>
            <div class="ec-filters rm-chips" aria-label="품목">
                ${group.items.map(([k, label]) => `<button type="button" class="ec-filter${k === ui.commodity ? ' is-on' : ''}" data-rm-commodity="${k}" aria-pressed="${k === ui.commodity}">${label}</button>`).join('')}
            </div>`;
    };

    const sourceKeysForCommodity = (key) => {
        const mods = manifest?.modules || {};
        const keys = new Set();
        for (const [modKey, m] of Object.entries(mods)) {
            const hit = key === 'oil_gas' ? m.commodities?.some((c) => c === 'oil' || c === 'gas') : m.commodities?.includes(key);
            if (hit) keys.add(m.source_key || modKey);
        }
        return [...keys];
    };

    const citationHtml = (keys) => {
        const src = manifest?.sources || {};
        const rows = keys.map((k) => src[k]).filter(Boolean);
        if (!rows.length) return '';
        return `<ul class="rm-cites">${rows.map((s) => `<li>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a>` : esc(s.dataset)} · ${esc(s.release || '')} · ${esc(s.license || '')}${s.citation ? `<span class="rm-cite-text">${esc(s.citation)}</span>` : ''}</li>`).join('')}</ul>`;
    };

    const reviewBanner = () => (manifest?.review_required
        ? '<p class="rm-banner">검토용 미리보기 데이터입니다. 좌표 불일치 시설은 사람의 검토 전까지 지도에서 빠져 있고 목록에만 있습니다.</p>'
        : '');

    // ---- panel: review queue ---------------------------------------------
    // Everything a person still has to look at, kept apart from the data so
    // it survives as regions are added: coordinate conflicts (by reason and
    // country) and facilities with no coordinates.
    const reviewQueueHtml = () => {
        const mm = audit?.mismatches || [];
        const noPts = audit?.missing_points || [];
        if (!mm.length && !noPts.length) return '';
        const byReason = {};
        const byCountry = {};
        for (const m of mm) {
            byReason[m.reason] = (byReason[m.reason] || 0) + 1;
            byCountry[m.country] = (byCountry[m.country] || 0) + 1;
        }
        const top = Object.entries(byCountry).sort((a, b) => b[1] - a[1]);
        return `<details class="rm-review"><summary>사람 검토 대기 · 좌표 충돌 ${mm.length}건 · 좌표 없음 ${noPts.length}건</summary>
            <p class="rm-small rm-dim">좌표 충돌 시설은 출처 좌표 그대로 주황 테두리로 그리고, 소유국과 관련국 어느 쪽을 눌러도 보입니다. 좌표 없는 시설은 각 나라 수도에 "좌표 없음" 표시 하나로 모읍니다.</p>
            <div class="rm-kvs">${Object.entries(byReason).sort((a, b) => b[1] - a[1]).map(([r, n]) => `<div class="rm-kv"><span>${n}건</span><span>${esc(REASON_KO[r] || r)}</span></div>`).join('')}</div>
            <div class="ec-filters rm-review-c">${top.map(([iso, n]) => `<button type="button" class="ec-filter" data-rm-iso="${iso}" data-rm-review="1">${esc(nameOf(iso))}<span>${n}</span></button>`).join('')}</div>
        </details>`;
    };

    // ---- panel: world ---------------------------------------------------
    const worldHtml = () => {
        const rows = Object.keys(index || {})
            .map((iso) => ({ iso, ...coverage(iso) }))
            .filter((r) => r.status === 'ok' && r.count > 0)
            .sort((a, b) => b.count - a.count);
        const statusCounts = {};
        for (const iso of Object.keys(index || {})) {
            const s = coverage(iso).status;
            statusCounts[s] = (statusCounts[s] || 0) + 1;
        }
        const total = rows.reduce((s, r) => s + r.count, 0);
        const label = COMMODITY_KO[ui.commodity] || ui.commodity;
        const countWord = ui.commodity === 'oil_gas' ? '유전·가스전' : '시설';
        return `
            ${filtersHtml()}
            ${reviewBanner()}
            <p class="rm-summary"><b>${esc(label)}</b> 시설이 있는 국가 <b>${rows.length}</b>곳 · ${countWord} <b>${total.toLocaleString('ko-KR')}</b>곳${ui.commodity === 'oil_gas' ? '' : '<span class="rm-dim"> (복수 품목 시설은 품목마다 한 번씩 셉니다)</span>'}</p>
            <p class="rm-dim rm-small">지도의 국가를 누르거나 아래 목록에서 고르면 그 나라 시설이 지도에 찍힙니다.
                출처 행은 있으나 0곳: ${statusCounts.none_in_source || 0}개국 · 출처 범위 밖: ${statusCounts.not_covered || 0}개국</p>
            <ol class="rm-rank">
                ${rows.map((r, i) => `<li><button type="button" class="ec-country" data-rm-iso="${r.iso}">
                    <span class="rm-rank-n">${i + 1}</span>
                    <span class="ec-name">${esc(nameOf(r.iso))}<span class="ec-iso">${r.iso}</span></span>
                    <span class="rm-count">${r.count.toLocaleString('ko-KR')}</span></button></li>`).join('')}
            </ol>
            ${reviewQueueHtml()}
            <details class="rm-sources"><summary>출처·라이선스</summary>${citationHtml(sourceKeysForCommodity(ui.commodity))}
                <p class="rm-small rm-dim">${esc(manifest?.copyright || '')} · <a href="${esc(manifest?.license_url || '')}" target="_blank" rel="noopener">CC BY 4.0</a> · 가공: ${esc(manifest?.changes || '')}</p></details>`;
    };

    // ---- panel: country -------------------------------------------------
    const yearSeries = (rows) => {
        const byBasis = new Map();
        for (const r of rows) {
            // MCS appends "/ Estimated." to an estimate's definition; the flag
            // stays on the point, the series is the same measure.
            const k = `${String(r.basis).replace(/\s*\/\s*Estimated\.?\s*$/i, '')}||${r.unit}`;
            if (!byBasis.has(k)) byBasis.set(k, []);
            byBasis.get(k).push(r);
        }
        // Most recent series first; among equals, the larger one (ore before
        // a by-product line), so the headline card is the main measure.
        return [...byBasis.values()]
            .map((list) => list.slice().sort((a, b) => a.year - b.year))
            .sort((a, b) => (b[b.length - 1].year - a[a.length - 1].year)
                || (Math.max(...b.map((p) => Number(p.value) || 0)) - Math.max(...a.map((p) => Number(p.value) || 0))));
    };

    const barsHtml = (series) => {
        const max = Math.max(...series.map((p) => Number(p.value) || 0)) || 1;
        return `<div class="rm-bars" role="img" aria-label="연도별 값">${series.map((p) => `
            <div class="rm-bar${p.estimated ? ' is-est' : ''}" title="${p.year}: ${fmt(p.value)} ${esc(p.unit)}${p.estimated ? ' (추정)' : ''}">
                <span class="rm-bar-fill" style="height:${Math.max(3, Math.round((Number(p.value) || 0) / max * 100))}%"></span>
                <span class="rm-bar-y">${String(p.year).slice(2)}</span>
            </div>`).join('')}</div>`;
    };

    const SOURCE_SHORT = {
        myb_production: 'USGS 광물연감 2024', myb_sites: 'USGS 광물연감 시설', myb_reports: 'USGS 광물연감 국가보고서',
        mcs: 'USGS 광물상품요약 2026', jasansky: 'Jasansky 외(2022) 광산 생산 DB', icmm: 'ICMM', ga: 'Geoscience Australia', indopac: 'USGS 인도태평양 시설',
        eia_intl: 'EIA 국제 에너지 통계',
    };
    // One country x commodity entry from the USGS summary and/or the EIA energy
    // file, side by side (never summed: yearSeries keeps each basis/unit apart).
    const nationalEntry = (iso, k) => {
        const parts = [summary?.[iso]?.[k], energy?.countries?.[iso]?.[k]].filter(Boolean);
        if (!parts.length) return null;
        const pick = (f) => parts.flatMap((p) => p[f] || []);
        return { production: pick('production'), source_estimates: pick('source_estimates'), reserves: pick('reserves') };
    };
    const NATIONAL_KEYS = { oil_gas: ['oil', 'gas'] };
    const NAT_SPAN = 25;
    const srcShort = (k) => SOURCE_SHORT[k] || manifest?.sources?.[k]?.dataset || k;

    const nationalHtml = (iso) => {
        const keys = NATIONAL_KEYS[ui.commodity] || [ui.commodity];
        const blocks = [];
        for (const k of keys) {
            const e = nationalEntry(iso, k);
            if (!e) continue;
            const prod = e.production || [];
            const est = e.source_estimates || [];
            const res = e.reserves || [];
            if (!prod.length && !est.length && !res.length) continue;
            // Long EIA series (1980-) show the most recent NAT_SPAN years.
            const series = yearSeries([...prod, ...est]).map((x) => x.slice(-NAT_SPAN));
            const tag = keys.length > 1 ? `<b class="rm-nat-k">${esc(COMMODITY_KO[k] || k)}</b> ` : '';
            blocks.push(`
                ${series.map((s) => {
                    const last = s[s.length - 1];
                    return `<div class="rm-nat">
                        <div class="rm-nat-head"><span>${tag}${esc(s[0].basis.replace(/\s*\/\s*Estimated\.?\s*$/i, '').split(' / ').slice(0, 3).join(' · '))}</span>
                            <span class="rm-nat-v">${fmt(last.value)} <em>${esc(last.unit)}</em> <small>${last.year}</small>${last.estimated ? ' <span class="rm-est">추정</span>' : ''}</span></div>
                        ${barsHtml(s)}
                        <div class="rm-small rm-dim">출처 ${[...new Set(s.map((p) => srcShort(p.source)))].map(esc).join(', ')} · ${s[0].year}–${last.year}${s.some((p) => p.estimated) ? ' · <span class="rm-est">빗금 막대 = 출처가 추정치로 표기한 값</span>' : ''}</div>
                    </div>`;
                }).join('')}
                ${res.length ? `<div class="rm-nat"><div class="rm-nat-head"><span>매장량</span></div>
                    ${res.map((r) => `<div class="rm-kv"><span>${r.year}</span><span>${fmt(r.value)} <em>${esc(r.unit)}</em>${r.estimated ? ' <span class="rm-est">추정</span>' : ''}</span></div>`).join('')}
                    <div class="rm-small rm-dim">출처 ${[...new Set(res.map((r) => srcShort(r.source)))].map(esc).join(', ')} · 매장량 정의는 출처 부록을 따릅니다</div></div>` : ''}`);
        }
        const covered = (manifest?.country_summary?.regions || []).length
            && Object.prototype.hasOwnProperty.call(summary || {}, iso);
        let body;
        if (blocks.length) body = blocks.join('');
        else if (['oil_gas', 'oil', 'gas', 'coal', 'steel', 'iron_ore'].includes(ui.commodity)) {
            body = '<p class="rm-small rm-dim">이 품목의 국가 생산량 시계열은 아직 연결하지 않았습니다. 아래 시설 실적은 개별 시설 값이며 국가 합계가 아닙니다.</p>';
        } else if (covered) {
            body = '<p class="rm-small rm-dim">이 나라·품목의 국가 생산량 수치가 출처에 없습니다.</p>';
        } else {
            body = '<p class="rm-small rm-dim">국가 생산량 시계열은 현재 중동·북아프리카와 동남아 금속만 연결돼 있습니다.</p>';
        }
        return `<section class="rm-sec"><h4>국가 생산량 추이 <span class="rm-tag">국가 합계</span></h4>${body}</section>`;
    };

    // Rig count split by Baker Hughes' DrillFor (rig_count_v1.json
    // by_country_drill_for: oil / gas / misc arrays aligned with by_country).
    const RIG_KINDS = { oil: ['원유', '#fbbf24'], gas: ['가스', '#38bdf8'], misc: ['기타', '#94a3b8'] };
    const rigHtml = (iso) => {
        if (ui.commodity !== 'oil_gas' && ui.commodity !== 'oil' && ui.commodity !== 'gas') return '';
        const label = ui.host?.isoLabel(iso);
        const series = rigCount?.by_country?.[label];
        if (!series?.length) return '';
        const split = rigCount?.by_country_drill_for?.[label];
        const n = series.length;
        const from = Math.max(0, n - 24);
        const last = series[n - 1];
        // Which drill-for series this commodity is about.
        const kinds = !split ? [] : ui.commodity === 'oil' ? ['oil'] : ui.commodity === 'gas' ? ['gas']
            : ['oil', 'gas', 'misc'].filter((k) => split[k].slice(from).some((v) => v > 0));
        const val = (k, i) => (k ? split[k][i] : series[i].value);
        const stackTotal = (i) => (kinds.length ? kinds.reduce((sum, k) => sum + split[k][i], 0) : series[i].value);
        let max = 1;
        for (let i = from; i < n; i += 1) max = Math.max(max, stackTotal(i));
        const bars = [];
        for (let i = from; i < n; i += 1) {
            const segs = kinds.length
                ? kinds.map((k) => `<span class="rm-bar-seg" style="height:${(split[k][i] / max * 100).toFixed(1)}%;background:${RIG_KINDS[k][1]}"></span>`).join('')
                : `<span class="rm-bar-fill" style="height:${Math.max(3, Math.round(series[i].value / max * 100))}%"></span>`;
            const tip = kinds.length
                ? kinds.map((k) => `${RIG_KINDS[k][0]} ${fmt(split[k][i])}`).join(' · ') + (kinds.length > 1 ? ` · 합계 ${fmt(series[i].value)}` : '')
                : `${fmt(series[i].value)}기`;
            bars.push(`<div class="rm-bar rm-bar-stack" title="${esc(series[i].period)}: ${tip}">${segs}</div>`);
        }
        const head = kinds.length
            ? kinds.map((k) => `<span class="rm-rig-k"><i style="background:${RIG_KINDS[k][1]}"></i>${RIG_KINDS[k][0]} <b>${fmt(split[k][n - 1])}</b></span>`).join('')
                + (ui.commodity === 'oil_gas' ? `<span class="rm-rig-k rm-dim">합계 ${fmt(last.value)}</span>` : `<span class="rm-rig-k rm-dim">전체 ${fmt(last.value)}</span>`)
            : `<span class="rm-rig-k">원유·가스 합 <b>${fmt(last.value)}</b></span>`;
        const title = ui.commodity === 'oil' ? '원유 시추 리그' : ui.commodity === 'gas' ? '가스 시추 리그' : '시추 리그(원유·가스 구분)';
        const saudi = iso === 'SAU' ? ' · 2024년경 집계 방식 변경(Active→Operating)으로 원유·가스 모두 단절 — 실제 시추 급증 아님' : '';
        return `<section class="rm-sec"><h4>시추 리그 수 <span class="rm-tag">국가 합계</span></h4>
            <div class="rm-nat"><div class="rm-nat-head"><span>${title}</span><span class="rm-nat-v"><small>${esc(last.period)} · 기</small></span></div>
            <div class="rm-rig-head">${head}</div>
            <div class="rm-bars rm-bars-thin" role="img" aria-label="최근 24개월 리그 수">${bars.join('')}</div>
            <div class="rm-small rm-dim">출처 Baker Hughes 월간(DrillFor 구분) · 최근 24개월${kinds.includes('misc') ? ' · 기타=지열 등' : ''}${saudi}</div></div></section>`;
    };

    // Which commodity a facility metric is about: metal rows carry
    // `commodity`; GEM oil/gas rows start their basis with "oil /" or "gas /";
    // a single-commodity facility's rows are that commodity. Otherwise unknown
    // (null) -- never guessed.
    const metricCommodity = (m, f) => {
        if (m.commodity) return m.commodity;
        const head = String(m.basis || '').split('/')[0].trim().toLowerCase();
        if (head === 'oil' || head === 'gas') return head;
        return f.commodities?.length === 1 ? f.commodities[0] : null;
    };
    const metricFits = (m, f, key = ui.commodity) => {
        if (ui.allInCountry) return true;
        const c = metricCommodity(m, f);
        if (key === 'oil_gas') return c === 'oil' || c === 'gas';
        return c === key;
    };
    // Latest figure for the selected commodity only (a copper-gold mine listed
    // under copper must not show its gold-ore tonnage).
    const latestMetric = (f, kind) => {
        const ms = (f.metrics || []).filter((m) => m.kind === kind && Number.isFinite(m.value) && metricFits(m, f));
        if (!ms.length) return null;
        return ms.slice().sort((a, b) => (b.year || 0) - (a.year || 0))[0];
    };

    const facilityRowHtml = (f) => {
        const geo = geoState(f);
        const m = latestMetric(f, 'production');
        return `<li><button type="button" class="rm-fac${f.id === ui.facilityId ? ' is-on' : ''}" data-rm-fac="${esc(f.id)}">
            <span class="rm-dot" style="--c:rgb(${typeColor(f.facility_type).join(',')})"></span>
            <span class="rm-fac-main"><span class="rm-fac-name">${esc(f.name)}</span>
                <span class="rm-fac-sub">${esc(typeKo(f.facility_type))} · ${esc(STATUS_KO[f.status] || f.status)}${f.operator ? ` · ${esc(f.operator)}` : ''}${m ? ` · ${fmt(m.value)} ${esc(m.unit)} (${m.year})` : ''}</span></span>
            ${f._via ? `<span class="rm-badge rm-badge-via" title="${esc(REASON_KO[f._via.relation] || '')}">${esc(nameOf(f._via.owner))} 시설</span>` : ''}
            ${geo === 'mismatch' ? `<span class="rm-badge rm-badge-review" title="${esc(REASON_KO[auditById.get(f.id)?.reason] || GEO_KO.mismatch)}">검토 필요</span>` : ''}
            ${geo === 'missing' ? `<span class="rm-badge" title="${esc(GEO_KO.missing)}">좌표 없음</span>` : ''}
        </button></li>`;
    };

    const countryHtml = (iso) => {
        const cov = coverage(iso);
        const shard = resolvedShards.get(iso);
        const head = `
            <div class="rm-head">
                <button type="button" class="ec-back" data-rm-back>← 세계</button>
                <h3>${esc(nameOf(iso))} <span class="ec-iso">${iso}</span></h3>
            </div>
            ${filtersHtml()}`;
        if (shard === undefined && (cov.status === 'ok' || related.has(iso))) {
            return `${head}<p class="ec-empty">시설 목록을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>`;
        }
        const list = facilitiesFor(iso);
        const drawn = list.filter(isDrawable);
        const noCoords = list.filter((f) => !isDrawable(f));
        const review = list.filter((f) => isReview(f) || f._via);
        const via = list.filter((f) => f._via);
        const byType = {};
        for (const f of list) byType[f.facility_type] = (byType[f.facility_type] || 0) + 1;
        const shown = list
            .filter(passFilter)
            .sort((a, b) => (STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status)) || a.name.localeCompare(b.name));
        const cap = capitals[iso];
        const coverageLine = cov.status === 'ok' || ui.allInCountry
            ? ''
            : `<p class="rm-status rm-status-${cov.status}"><b>${esc(COMMODITY_KO[ui.commodity])}</b>: ${esc(COVERAGE_KO[cov.status] || cov.status)}</p>`;
        const refs = ui.commodity === 'oil_gas' ? [] : (summary?.[iso]?.[ui.commodity]?.facility_refs || []).filter((r) => !r.linked_id);
        return `
            ${head}
            ${coverageLine}
            <label class="rm-toggle"><input type="checkbox" data-rm-all ${ui.allInCountry ? 'checked' : ''}> 이 나라 전체 품목 시설 보기</label>
            ${nationalHtml(iso)}
            ${rigHtml(iso)}
            <section class="rm-sec">
                <h4>시설 <span class="rm-tag rm-tag-fac">개별 시설</span></h4>
                ${list.length ? `
                <p class="rm-small">${list.length.toLocaleString('ko-KR')}곳 · 지도 표시 ${drawn.length.toLocaleString('ko-KR')}${noCoords.length ? ` · 좌표 없음 ${noCoords.length.toLocaleString('ko-KR')}` : ''}${via.length ? `<span class="rm-dim"> · 인접·공동 시설 ${via.length}곳 포함(소유국 기준 집계에는 없음)</span>` : ''}</p>
                ${noCoords.length ? `<div class="rm-nocoords"><b>좌표 없는 시설 ${noCoords.length.toLocaleString('ko-KR')}곳</b> — 출처에 위치가 없어 시설 점을 찍지 않았습니다.${cap ? ` 지도에는 수도(${esc(cap.name)})에 회색 표시 하나로 모아 두었습니다. 실제 위치가 아닙니다.` : ''}
                    <button type="button" class="rm-link" data-rm-type="__nocoords">목록 보기</button></div>` : ''}
                <div class="ec-filters rm-types">
                    <button type="button" class="ec-filter${!ui.typeFilter ? ' is-on' : ''}" data-rm-type="">전체</button>
                    ${review.length ? `<button type="button" class="ec-filter rm-filter-review${ui.typeFilter === '__review' ? ' is-on' : ''}" data-rm-type="__review">검토 필요·인접<span>${review.length}</span></button>` : ''}
                    ${noCoords.length ? `<button type="button" class="ec-filter${ui.typeFilter === '__nocoords' ? ' is-on' : ''}" data-rm-type="__nocoords">좌표 없음<span>${noCoords.length}</span></button>` : ''}
                    ${Object.entries(byType).sort((a, b) => b[1] - a[1]).map(([t, n]) => `<button type="button" class="ec-filter${ui.typeFilter === t ? ' is-on' : ''}" data-rm-type="${t}"><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}<span>${n}</span></button>`).join('')}
                </div>
                <ul class="rm-facs">${shown.slice(0, ui.listLimit).map(facilityRowHtml).join('')}</ul>
                ${shown.length > ui.listLimit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${(shown.length - ui.listLimit).toLocaleString('ko-KR')}곳 남음)</button>` : ''}`
                : `<p class="rm-small rm-dim">${shard === null ? '시설 목록을 불러오지 못했습니다.' : '이 품목으로 표시할 시설이 없습니다.'}</p>`}
                ${refs.length ? `<details class="rm-refs"><summary>USGS 연감 시설 목록 ${refs.length}건 (좌표 없음, 지도 미표시)</summary>
                    <ul>${refs.map((r) => `<li><b>${esc(r.name)}</b>${r.operator ? ` · ${esc(r.operator)}` : ''}${r.location_text ? ` · ${esc(r.location_text)}` : ''} <span class="rm-dim">${esc(r.status_raw || '')}</span></li>`).join('')}</ul></details>` : ''}
            </section>
            <details class="rm-sources"><summary>출처·라이선스</summary>${citationHtml(ui.allInCountry ? Object.keys(manifest?.sources || {}).filter((k) => k !== 'world') : sourceKeysForCommodity(ui.commodity))}</details>`;
    };

    // ---- panel: facility detail ----------------------------------------
    const DETAIL_KO = {
        local_name: '현지명', subnational: '행정구역', district: '지구', locality: '지역', municipality: '기초단체',
        basin: '분지', blocks: '광구', production_type: '생산 유형', discovery_year: '발견 연도', fid_year: '투자결정 연도',
        start_year: '생산 시작', status_year: '상태 기준 연도', coalfield: '탄전', mine_type: '광산 형태', mining_method: '채굴 방식',
        coal_type: '탄종', coal_grade: '등급', opening_year: '개광 연도', closing_year: '폐광 연도', asset_type: '자산 유형',
        confidence: '출처 신뢰도', primary: '주 광종', secondary: '부 광종', other: '기타 광종', start_date: '가동 시작',
        retired_date: '폐쇄일', stop_date: '중단일', products: '생산품', equipment: '설비',
    };
    const KIND_KO = { production: '생산', capacity: '용량', reserves: '매장·자원' };
    const detailValue = (v) => {
        if (v == null || v === '') return '';
        if (Array.isArray(v)) return v.map((x) => (typeof x === 'object' ? (x.name || x.id || '') : x)).filter(Boolean).join(', ');
        if (typeof v === 'object') return '';
        return String(v);
    };

    const facilityHtml = (f) => {
        const geo = geoState(f);
        const src = Object.values(manifest?.sources || {}).find((s) => s.dataset === f.source?.dataset);
        const metrics = (f.metrics || []).slice().sort((a, b) => (a.kind.localeCompare(b.kind)) || ((b.year || 0) - (a.year || 0)));
        const details = Object.entries(f.detail || {})
            .map(([k, v]) => [k, detailValue(v)])
            .filter(([k, v]) => v && DETAIL_KO[k]);
        const reports = manifest?.production_reports || {};
        return `
            <div class="rm-head">
                <button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button>
            </div>
            <div class="rm-detail">
                <p class="rm-type"><span class="rm-dot" style="--c:rgb(${typeColor(f.facility_type).join(',')})"></span>${esc(typeKo(f.facility_type))} · ${(f.commodities || []).map((c) => esc(COMMODITY_KO[c] || c)).join(', ')}</p>
                <h3>${esc(f.name)}</h3>
                <div class="rm-kv"><span>상태</span><span>${esc(STATUS_KO[f.status] || f.status)}${f.status_raw && f.status_raw !== f.status ? ` <span class="rm-dim">(${esc(f.status_raw)})</span>` : ''}</span></div>
                <div class="rm-kv"><span>운영사</span><span>${f.operator ? esc(f.operator) : '<span class="rm-dim">출처에 없음</span>'}</span></div>
                <div class="rm-kv"><span>소유</span><span>${f.owners?.length ? f.owners.map((o) => `${esc(o.name)}${o.share_pct != null ? ` ${fmt(o.share_pct)}%` : ''}`).join('<br>') : '<span class="rm-dim">출처에 없음</span>'}</span></div>
                ${f._via ? `<div class="rm-kv"><span>소유국</span><span>${esc(nameOf(f._via.owner))} <span class="rm-dim">— ${esc(nameOf(ui.iso))}과(와) ${esc(REASON_KO[f._via.relation] || '')}</span></span></div>` : ''}
                <div class="rm-kv"><span>위치</span><span>${isDrawable(f)
                    ? `${fmt(f.location.lat)}, ${fmt(f.location.lon)} · ${f.location.accuracy === 'exact' ? '정확' : f.location.accuracy === 'approximate' ? '근사(대표점)' : '정확도 미상'}${f.location.setting === 'offshore' ? ' · 해상' : ''}`
                    : `<span class="rm-warn">${esc(GEO_KO[geo])}</span>`}</span></div>
                ${geo === 'mismatch' ? `<div class="rm-kv"><span>검토 필요</span><span class="rm-review-t">${esc(REASON_KO[auditById.get(f.id)?.reason] || '')}${auditById.get(f.id)?.map_id ? ` · 관련국 ${esc(nameOf(auditById.get(f.id).map_id))}` : ''}<br><span class="rm-dim">좌표는 출처 원값입니다. 사람 검토 전까지 주황 테두리로 표시합니다.</span></span></div>` : ''}
                ${geo === 'near_border' || geo === 'offshore_ok' ? `<div class="rm-kv"><span>좌표 검사</span><span>${esc(GEO_KO[geo])}</span></div>` : ''}
                ${f.shared_with?.length ? `<div class="rm-kv"><span>공동 지역</span><span>${f.shared_with.map((x) => esc(nameOf(x))).join(', ')}</span></div>` : ''}
                ${details.map(([k, v]) => `<div class="rm-kv"><span>${DETAIL_KO[k]}</span><span>${esc(v)}</span></div>`).join('')}
                <h4>시설 실적 <span class="rm-tag rm-tag-fac">이 시설만 · 국가 합계 아님</span></h4>
                ${metrics.length ? `<table class="rm-metrics"><thead><tr><th>구분</th><th>연도</th><th>값</th><th>정의(출처 원문)</th></tr></thead><tbody>
                    ${metrics.map((m) => {
                        const est = /estimat/i.test(m.basis || '');
                        const rep = m.report_id && reports[m.report_id];
                        return `<tr${est ? ' class="is-est"' : ''}><td>${esc(KIND_KO[m.kind] || m.kind)}${metricCommodity(m, f) ? `<br><span class="rm-dim">${esc(COMMODITY_KO[metricCommodity(m, f)] || metricCommodity(m, f))}</span>` : ''}</td><td>${esc(m.year ?? m.reporting_period ?? '')}</td>
                            <td class="rm-num">${fmt(m.value)} <em>${esc(m.unit)}</em>${est ? ' <span class="rm-est">추정</span>' : ''}</td>
                            <td>${esc(m.basis)}${m.scope === 'operator' ? ' <span class="rm-dim">(운영사 범위)</span>' : ''}${rep ? ` · <a href="${esc(rep.urls?.[0] || '#')}" target="_blank" rel="noopener">${esc(rep.title)}</a>` : ''}${m.source_key ? ` <span class="rm-dim">[${esc(srcShort(m.source_key))}]</span>` : ''}</td></tr>`;
                    }).join('')}</tbody></table>
                    <p class="rm-small rm-dim">값과 단위는 출처 원문 그대로입니다. 연간 보고량(Mt)과 설계 용량(Mtpa)처럼 정의가 다른 값은 합치지 않습니다.</p>`
                : '<p class="rm-small rm-dim">출처에 이 시설의 생산·용량·매장 수치가 없습니다.</p>'}
                <p class="rm-small rm-src">출처: ${src?.url ? `<a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(f.source?.dataset)}</a>` : esc(f.source?.dataset || '')} · ${esc(f.source?.release || '')} · ${esc(f.source?.license || '')}
                    ${src?.citation ? `<br><span class="rm-dim">${esc(src.citation)}</span>` : ''}<br><span class="rm-dim">ID ${esc(f.id)}</span></p>
            </div>`;
    };

    // ---- legend ---------------------------------------------------------
    const renderLegend = () => {
        const el = ui.legend;
        if (!el) return;
        if (ui.iso) {
            const present = new Set(facilitiesFor(ui.iso).map((f) => f.facility_type));
            el.innerHTML = `<div class="rm-leg">
                ${[...present].map((t) => `<span><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}</span>`).join('')}
                <span><i class="rm-dot rm-dot-hollow"></i>속 빈 점 = 근사 위치</span>
                ${facilitiesFor(ui.iso).some(isReview) ? '<span><i class="rm-dot rm-dot-review"></i>주황 테두리 = 검토 필요</span>' : ''}
                ${facilitiesFor(ui.iso).some((f) => !isDrawable(f)) && capitals[ui.iso] ? '<span><i class="rm-dot rm-dot-nocoords"></i>회색 큰 점 = 좌표 없는 시설(수도에 임시 표시)</span>' : ''}</div>`;
        } else {
            el.innerHTML = `<div class="rm-leg"><b>${esc(COMMODITY_KO[ui.commodity])} 시설 수</b>
                ${BINS.map((b, i) => `<span><i class="rm-sw" style="background:rgba(${SEQ[i].slice(0, 3).join(',')},.9)"></i>${b}${BINS[i + 1] ? `–${BINS[i + 1] - 1}` : '+'}</span>`).join('')}
                <span><i class="rm-sw" style="background:rgba(${NONE_FILL.slice(0, 3).join(',')},.8)"></i>출처상 0곳</span>
                <span><i class="rm-sw rm-sw-empty"></i>출처 범위 밖</span></div>`;
        }
        el.classList.remove('hidden');
    };

    // ---- render ---------------------------------------------------------
    const renderPanel = () => {
        if (!ui.panel) return;
        const scroll = ui.panel.scrollTop;
        let html;
        if (ui.iso && ui.facilityId) {
            const f = findFacility(ui.facilityId);
            html = f ? facilityHtml(f) : countryHtml(ui.iso);
        } else if (ui.iso) {
            html = countryHtml(ui.iso);
        } else {
            html = worldHtml();
        }
        ui.panel.innerHTML = html;
        ui.panel.scrollTop = ui.keepScroll ? scroll : 0;
        ui.keepScroll = false;
    };

    const redraw = () => {
        renderPanel();
        renderLegend();
        ui.host?.updateLayers(layers());
    };

    const flyToCountry = (iso) => {
        const pts = (resolvedShards.get(iso) || []).filter(isMappable);
        // Fit the country (and its own mapped facilities); related fields of
        // a neighbour stay in view only if they are close.
        const b = boundsOf(featureByIso(iso), pts.length ? pts : null);
        if (b) ui.host.fitBounds(b);
    };

    const selectCountry = async (iso) => {
        ui.iso = iso || null;
        ui.facilityId = null;
        ui.typeFilter = null;
        ui.listLimit = PAGE;
        if (!iso) {
            redraw();
            ui.host.resetView();
            return;
        }
        redraw();
        // Shards exist only for countries with at least one 'ok' commodity
        // (Lebanon, Singapore have index rows but no facilities at all).
        const hasShard = Object.values(index?.[iso] || {}).some((e) => e?.status === 'ok');
        const rel = related.get(iso) || [];
        if (!hasShard && !rel.length) {
            resolvedShards.set(iso, []);
            redraw();
            flyToCountry(iso);
            return;
        }
        flyToCountry(iso);
        const want = iso;
        const owners = [...new Set(rel.map((r) => r.owner))];
        const [data, ownerData] = await Promise.all([
            hasShard ? loadShard(iso) : Promise.resolve([]),
            Promise.all(owners.map(loadShard)),
            rigCount ? null : loadRigCount(),
        ]);
        // The user may have picked another country (or left the view) while
        // this shard was in flight -- drop it rather than paint it there.
        if (!ui.host.isActive() || ui.iso !== want) return;
        resolvedShards.set(iso, Array.isArray(data) ? data : null);
        const byId = new Map();
        for (const d of ownerData) for (const f of d || []) byId.set(f.id, f);
        relatedResolved.set(iso, rel
            .map((r) => byId.get(r.id) && { ...byId.get(r.id), _via: { owner: r.owner, relation: r.relation } })
            .filter(Boolean));
        redraw();
        flyToCountry(iso);
    };

    const selectFacility = (id) => {
        ui.facilityId = id || null;
        renderPanel();
        renderLegend();
        ui.host.updateLayers(layers());
        if (id) {
            const f = findFacility(id);
            if (f && isDrawable(f)) ui.host.panTo(f.location.lon, f.location.lat);
        }
    };

    const setCommodity = (key) => {
        ui.commodity = key;
        ui.facilityId = null;
        ui.typeFilter = null;
        ui.listLimit = PAGE;
        try { localStorage.setItem('rm.commodity', key); } catch (_) { /* private mode */ }
        redraw();
    };

    // ---- events ---------------------------------------------------------
    const onPanelClick = (e) => {
        const t = e.target.closest('button, a');
        if (!t || t.tagName === 'A') return;
        if (t.dataset.rmGroup) {
            const g = GROUPS.find((x) => x.key === t.dataset.rmGroup);
            if (g && groupOf(ui.commodity) !== g.key) setCommodity(g.items[0][0]);
        } else if (t.dataset.rmCommodity) setCommodity(t.dataset.rmCommodity);
        else if (t.dataset.rmIso) {
            const review = t.hasAttribute('data-rm-review');
            if (review) ui.allInCountry = true;
            selectCountry(t.dataset.rmIso).then(() => {
                if (review && ui.iso === t.dataset.rmIso) { ui.typeFilter = '__review'; redraw(); }
            });
        }
        else if (t.hasAttribute('data-rm-back')) selectCountry(null);
        else if (t.dataset.rmFac) selectFacility(t.dataset.rmFac);
        else if (t.hasAttribute('data-rm-close')) { ui.keepScroll = false; selectFacility(null); }
        else if (t.hasAttribute('data-rm-more')) { ui.listLimit += PAGE * 2; ui.keepScroll = true; renderPanel(); }
        else if (t.dataset.rmType !== undefined) {
            ui.typeFilter = t.dataset.rmType || null;
            ui.listLimit = PAGE;
            ui.keepScroll = true;
            redraw();
        }
    };
    const onPanelChange = (e) => {
        if (e.target.matches('[data-rm-all]')) {
            ui.allInCountry = e.target.checked;
            ui.typeFilter = null;
            ui.listLimit = PAGE;
            ui.keepScroll = true;
            redraw();
        }
    };

    const isFacilityLayer = (info) => info?.layer?.id === 'resource-monitor-facilities';
    const isNoCoordsLayer = (info) => info?.layer?.id === 'resource-monitor-nocoords';

    const onMapClick = (info) => {
        if (!info?.object) return;
        if (isFacilityLayer(info)) { selectFacility(info.object.id); return; }
        if (isNoCoordsLayer(info)) {
            ui.facilityId = null;
            ui.typeFilter = '__nocoords';
            ui.listLimit = PAGE;
            redraw();
            return;
        }
        const iso = ui.host.resolveIso3(info.object);
        if (!iso || iso === ui.iso) return;
        selectCountry(iso);
    };

    const onMapHover = (info) => {
        const h = ui.host;
        if (!info?.object) {
            h.hideTooltip();
            if (ui.hoverId) { ui.hoverId = null; h.updateLayers(layers()); }
            return;
        }
        if (isNoCoordsLayer(info)) {
            const d = info.object;
            h.showTooltip(info, `<div class="tooltip-title">좌표 없는 시설 ${d.n}곳</div>
                <div class="tooltip-stat"><span>수도(${esc(d.cap.name)})에 임시 표시</span><span>실제 위치 아님</span></div>`);
            return;
        }
        if (isFacilityLayer(info)) {
            const f = info.object;
            if (ui.hoverId !== f.id) { ui.hoverId = f.id; h.updateLayers(layers()); }
            const m = latestMetric(f, 'production');
            h.showTooltip(info, `<div class="tooltip-title">${esc(f.name)}</div>
                <div class="tooltip-stat"><span>${esc(typeKo(f.facility_type))}</span><span>${esc(STATUS_KO[f.status] || f.status)}</span></div>
                ${f.operator ? `<div class="tooltip-stat"><span>운영사</span><span>${esc(f.operator)}</span></div>` : ''}
                ${m ? `<div class="tooltip-stat"><span>생산 ${m.year}</span><span>${fmt(m.value)} ${esc(m.unit)}</span></div>` : ''}`);
            return;
        }
        if (ui.hoverId) { ui.hoverId = null; h.updateLayers(layers()); }
        const iso = h.resolveIso3(info.object);
        if (ui.iso) { h.hideTooltip(); return; }
        const c = coverage(iso);
        const body = c.status === 'ok'
            ? `<div class="tooltip-stat"><span>${esc(COMMODITY_KO[ui.commodity])}</span><span>${(c.count || 0).toLocaleString('ko-KR')}곳</span></div>`
            : `<div class="tooltip-stat"><span>${c.status === 'none_in_source' ? '출처상 0곳' : '출처 범위 밖'}</span></div>`;
        h.showTooltip(info, `<div class="tooltip-title">${esc(nameOf(iso) || info.object.properties?.name || iso)}</div>${body}`);
    };

    // ---- lifecycle ------------------------------------------------------
    const mount = async (host, opts = {}) => {
        ui.host = host;
        ui.panel = document.getElementById('resource-monitor-content');
        ui.legend = document.getElementById('resource-monitor-legend');
        if (ui.panel && !ui.panel.dataset.wired) {
            ui.panel.addEventListener('click', onPanelClick);
            ui.panel.addEventListener('change', onPanelChange);
            ui.panel.dataset.wired = '1';
        }
        try {
            const saved = localStorage.getItem('rm.commodity');
            if (saved && COMMODITY_KO[saved]) ui.commodity = saved;
        } catch (_) { /* private mode */ }
        document.body.classList.add('rm-mode');
        host.setHeader('자원 모니터', '유전·가스전·광산·제련소·제철소 위치와 운영사, 시설 실적과 국가 생산량');
        host.setPanels();
        if (ui.panel) ui.panel.innerHTML = '<p class="ec-empty">불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
        host.setMap([], onMapClick, onMapHover);
        try {
            await Promise.all([loadBase(), host.loadWorldGeo()]);
        } catch (_) {
            if (host.isActive() && ui.panel) ui.panel.innerHTML = '<p class="ec-warn">자원 모니터 데이터를 불러오지 못했습니다.</p>';
            return;
        }
        if (!host.isActive()) return;
        const iso = opts.iso && index?.[opts.iso] ? opts.iso : null;
        if (iso) selectCountry(iso);
        else { ui.iso = null; redraw(); }
    };

    const unmount = () => {
        document.body.classList.remove('rm-mode');
        ui.legend?.classList.add('hidden');
        ui.host?.hideTooltip();
        ui.iso = null;
        ui.facilityId = null;
        ui.hoverId = null;
    };

    window.ResourceMonitor = {
        mount,
        unmount,
        selectCountry: (iso) => selectCountry(iso),
        selectFacility: (id) => selectFacility(id),
        setCommodity: (key) => setCommodity(key),
        state: () => ({ commodity: ui.commodity, iso: ui.iso, facilityId: ui.facilityId }),
        _isMappable: isMappable,
        _isDrawable: isDrawable,
        _related: () => related,
    };
})();
