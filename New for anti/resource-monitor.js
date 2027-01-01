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
// What is drawn: every facility with source coordinates. A 'mismatch' row (the
// point lands in another country, or offshore nearest-country disagrees) is
// drawn at its source position with an orange ring and stays in the review
// queue; a row without usable coordinates is listed only, with one marker on
// the capital. Coordinates are never moved or guessed here.
//
// Monthly series, wells, prospects, offshore areas and dated ownership live in
// resource-monitor-detail.js (window.ResourceMonitorDetail).
//
// "No facilities" is never shown as zero. index.json carries a status per
// country x commodity and the panel prints a fixed sentence for each.
//
// Everything needed from app.js comes through the host object passed to
// mount() (resourceMonitorHost in app.js), the same way export-controls.js is
// wired.
(() => {
    const DIR = '/public/data/resource_monitor';
    const X = window.ResourceMonitorDetail;
    const P = window.ResourceMonitorPipes;
    const W = window.ResourceMonitorPower;
    const R = window.ResourceMonitorProvinces;
    const G = window.ResourceMonitorRegions;
    const S = window.ResourceMonitorSupply;
    const V = window.ResourceMonitorPotential;
    const N = window.ResourceMonitorNews;
    const F = window.ResourceMonitorFacilityNews;
    let CC, study, fields, links, EP, loadingStudy;
    // The study maps share one interface; at most one is open.
    const atlas = () => [study, fields, links].find((m) => m?.active());
    const loadStudy = () => loadingStudy ||= Promise.all([
        import('./resource-monitor-study.js?v=8'),
        import('./resource-monitor-ccus.js?v=15'),
        import('./resource-monitor-fields.js?v=10'),
        import('./resource-monitor-links.js?v=2'),
        import('./resource-monitor-ep.js?v=1')
    ]).then(() => {
        study = window.ResourceStudy;
        CC = window.ResourceMonitorCCUS;
        fields = window.ResourceFields;
        links = window.ResourceLinks;
        EP = window.ResourceEP;
        // A field's page names the CO₂ projects on it; the page stands without them.
        return Promise.all([CC.load(), links.load().catch((e) => console.error('[CO2 links]', e))]);
    }).catch(error => {
        loadingStudy = null;
        console.error('[Resource monitor] CCUS', error);
    });
    const A = window.CommodityArticles; // every article and report, in the right pane
    const Z = window.ResourceMonitorSanctions;
    const C = window.ResourceMonitorContainers; // container ports of the liner trades, plus local ports of India and Türkiye
    const D = window.ResourceMonitorWorld; // points and lanes of the world views
    const T = window.ResourceMonitorRail; // railways that carry the commodity
    const U = window.ResourceMonitorUpdates; // checked status, output and reserves, laid over the published records

    const GROUPS = [
        { key: 'energy', label: '에너지', items: [['oil_gas', '원유·가스'], ['oil', '원유'], ['gas', '천연가스'], ['coal', '석탄']] },
        { key: 'ore', label: '광석', items: [['iron_ore', '철광석'], ['bauxite', '보크사이트'], ['manganese', '망간'], ['chromium', '크롬'], ['uranium_ore', '우라늄']] },
        { key: 'metal', label: '금속', items: [['copper', '구리'], ['nickel', '니켈'], ['cobalt', '코발트'], ['lithium', '리튬'], ['rare_earths', '희토류'], ['aluminum', '알루미늄'], ['zinc', '아연'], ['lead', '납'], ['tin', '주석'], ['graphite', '흑연'], ['gold', '금'], ['silver', '은'], ['platinum', '백금']] },
        { key: 'steel', label: '철강', items: [['steel', '철강(제철소)']] },
    ];
    const COMMODITY_KO = Object.fromEntries(GROUPS.flatMap((g) => g.items));
    COMMODITY_KO.oil_gas = '원유·가스';
    COMMODITY_KO.potash = '칼륨'; // potential areas only: no facilities
    // The menu: what to look at first, then which one. An item is a commodity, or
    // a commodity plus a view (`v`) or one facility type (`t`).
    const goods = (key) => GROUPS.find((g) => g.key === key).items.map(([c, l]) => ({ c, l }));
    const MENU = [
        { key: 'energy', label: '에너지', items: [...goods('energy'), { c: 'oil_gas', v: 'pipes', l: '파이프라인' }, { c: 'oil_gas', v: 'power', l: '발전소' }] },
        { key: 'mine', label: '광산', rows: [['광석', goods('ore')], ['금속', goods('metal')]] },
        { key: 'plant', label: '정유·제련·제철', rows: [['정유', [{ c: 'oil', t: 'oil_refinery', l: '정유소' }]],
            ['제련', [['copper', '구리'], ['aluminum', '알루미늄'], ['zinc', '아연'], ['lead', '납'], ['nickel', '니켈'], ['cobalt', '코발트'], ['rare_earths', '희토류'], ['tin', '주석'], ['gold', '금'], ['silver', '은']].map(([c, l]) => ({ c, t: 'metal_plant', l }))],
            ['제철', [{ c: 'steel', l: '제철소' }]]] },
        { key: 'port', label: '항만', items: [{ c: 'coal', v: 'weather', l: '주요 항만 현황' }, ...[['oil', 'crude'], ['oil', 'products'], ['gas', 'lng'], ['gas', 'lpg'], ['coal', 'coal'], ['iron_ore', 'iron_ore'], ['bauxite', 'bauxite']].map(([c, s]) => ({ c, v: 'ports', s, l: S.SEG[s] })), { c: 'coal', v: 'container', l: '컨테이너' }],
            note: '구리·니켈·알루미늄은 어느 항만에서 싣는지 공개된 자료가 없어 뺐습니다. 수출 상대국은 광산 메뉴에서 나라를 고른 뒤 수출 탭에 있습니다.' },
        { key: 'potential', label: '유망 지역', rows: [['에너지', [['coal', '석탄']]],
            ['금속', [['copper', '구리'], ['nickel', '니켈'], ['cobalt', '코발트'], ['lithium', '리튬'], ['rare_earths', '희토류'], ['graphite', '흑연'], ['zinc', '아연'], ['lead', '납'], ['tin', '주석'], ['gold', '금'], ['platinum', '백금']]],
            ['광석', [['iron_ore', '철광석'], ['bauxite', '보크사이트'], ['manganese', '망간'], ['potash', '칼륨']]]]
            .map(([l, list]) => [l, list.map(([c, k]) => ({ c, v: 'potential', l: k }))]),
            note: '석유와 가스는 아래 유·가스전 E&amp;P의 첫 단계에 있습니다.' },
        { key: 'risk', label: '수급 위험', items: [['oil', 'crude'], ['oil', 'products'], ['gas', 'lng'], ['gas', 'lpg'], ['coal', 'coal'], ['iron_ore', 'iron_ore'], ['bauxite', 'bauxite']].map(([c, s]) => ({ c, v: 'risk', s, l: S.SEG[s] })) },
        // Two axes: a field from assessment to production, and where captured CO₂ goes.
        { key: 'ep', label: '유·가스전 E&amp;P', wide: true, items: [['oil', '석유'], ['gas', '가스']].map(([c, l]) => ({ c, v: 'potential', l })) },
        { key: 'ccus', label: 'CCUS', wide: true, items: [] },
    ];
    const itemsOf = (m) => m.items || m.rows.flatMap(([, list]) => list);
    const itemId = (x) => [x.v || '', x.c, x.t || '', x.s || ''].join(':');
    const TAB_OF = { pipes: 'pipes', power: 'power', ports: 'exports', risk: 'overview', potential: 'potential' };
    const groupOf = (key) => GROUPS.find((g) => g.items.some(([k]) => k === key))?.key || 'energy';

    const TYPES = {
        oil_gas_field: { ko: '유전·가스전', color: [251, 191, 36] },
        oil_refinery: { ko: '정유소', color: [129, 140, 248] },
        coal_mine: { ko: '석탄광', color: [241, 245, 249] },
        ore_mine: { ko: '철광석 광산', color: [234, 88, 12] },
        metal_mine: { ko: '금속 광산', color: [45, 212, 191] },
        smelter: { ko: '제련소', color: [244, 114, 182] },
        processing_plant: { ko: '가공공장', color: [167, 139, 250] },
        refinery: { ko: '금속 정제시설', color: [232, 121, 249] },
        steel_plant: { ko: '제철소', color: [190, 242, 100] },
    };
    // Smelters, metal refineries and processing plants, picked together from the menu.
    const METAL_PLANT = ['smelter', 'refinery', 'processing_plant'];
    const typeHits = (want, t) => want === t || (want === 'metal_plant' && METAL_PLANT.includes(t));
    const typeKo = (t) => (t === 'metal_plant' ? '제련·가공시설' : typeName(t));
    const typeName = (t) => TYPES[t]?.ko || t;
    const GAS = [56, 189, 248]; // as the gas pipelines; no facility type may use it
    const typeColor = (t) => (t === 'oil_gas_field' && ui.commodity === 'gas' ? GAS : TYPES[t]?.color || [203, 213, 225]);
    // A field with gas and no oil takes the gas colour next to oil fields.
    const gasOnly = (f) => f.facility_type === 'oil_gas_field' && f.commodities?.includes('gas') && !f.commodities.includes('oil');
    const pointColor = (f) => (gasOnly(f) ? GAS : typeColor(f.facility_type));

    const STATUS_KO = {
        operating: '가동', development: '개발 중', discovered: '발견', shut_in: '생산 중단',
        closed: '폐쇄', unknown: '미상',
    };
    const STATUS_ORDER = ['operating', 'development', 'shut_in', 'discovered', 'unknown', 'closed'];

    // index.json status -> the sentence the panel prints. Absence is never 0.
    const COVERAGE_KO = {
        ok: '',
        none_in_source: '출처에 이 나라 행은 있으나 해당 품목 시설이 0곳입니다. 실제로 없다는 뜻은 아닙니다.',
        not_covered: '이 나라의 자료를 확보하지 못했습니다(출처 범위 밖 · 0이 아님).',
        other_type: '이 유형으로 기록된 시설이 출처에 없습니다. 실제로 없다는 뜻은 아닙니다.',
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
    // Points moved by scripts/resource_monitor/site_fixes.py, by the register the new position comes from.
    const LOCATION_SOURCE_KO = {
        sodir_wellbore: '노르웨이 해양청(NLOD)의 발견 시추공',
        nsta_wons: '영국 NSTA 시추공 등록부의',
        qld_bores: '퀸즐랜드 정부 시추공 자료의',
        anp_outline: '브라질 석유청 등록 경계의',
        bsee_bore: '미국 BSEE 시추공 자료의',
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
    const POINT_EDGE = [8, 13, 26, 255];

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
        statusFilter: null,
        stageFilter: null,
        flagFilter: null, // '__review' | '__nocoords'
        worldType: null,  // world view: colour/rank one facility type only
        tab: 'facilities', // country view: facilities | production | prospects
        months: 120,      // monthly chart range, 0 = all
        wellSets: new Set(),
        wellId: null,
        showAreas: true,
        view: 'facilities', // what the menu picked: facilities | pipes | power | ports | risk
        plantType: null,    // the menu picked one facility type (refineries, smelters)
        zoneId: null,       // potential area opened
        riskSeg: 'crude',
        importSeg: null,
        showPorts: false,
        showProvinces: true,
        byRegion: false,  // facilities grouped by province (countries in ResourceMonitorRegions)
        region: null,     // province opened from that list
        portId: null,
        showPipes: false,
        showRail: false,  // railway lines (countries in resource_rail/index.json)
        railKey: null,
        pipeKey: null,
        powerId: null,    // power plant opened from the consumption tab
        segment: null,    // export tab: which cargo the lanes show
        showRefs: true,
        listLimit: PAGE,
        hoverId: null,
    };
    const resetFilters = () => {
        ui.typeFilter = null;
        ui.statusFilter = null;
        ui.stageFilter = null;
        ui.flagFilter = null;
        ui.region = null;
        ui.listLimit = PAGE;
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

    let foundOwners = {};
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
            // Owners looked up separately for sites whose source gives none (scripts/facility_owners/).
            fetch('/public/data/facility_owners_v1.json', { cache: 'no-cache' })
                .then((r) => (r.ok ? r.json() : null)).catch(() => null),
        ]).then(([m, ix, cs, au, caps, en, own]) => {
            foundOwners = own?.facilities || {};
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
            shards.set(iso, Promise.all([fetchJson(`countries/${iso}.json`), U.load(iso)]).then(([rows]) => U.apply(rows)).catch((err) => {
                console.error('[ResourceMonitor] shard failed', iso, err);
                shards.delete(iso);
                return null;
            }));
        }
        return shards.get(iso);
    };
    // Very large countries publish owners, sources, detail and older figures in
    // facility_details/<ISO3>/<part>.json, read when a facility opens. Same hash
    // as shards.part() in scripts/resource_monitor.
    const facilityPart = (f) => {
        const count = manifest?.facility_details?.[f.country_iso3];
        if (!count) return null;
        let h = 0x811c9dc5;
        for (let i = 0; i < f.id.length; i++) h = Math.imul(h ^ f.id.charCodeAt(i), 0x01000193) >>> 0;
        return `resource_monitor/facility_details/${f.country_iso3}/${String(h % count).padStart(2, '0')}.json`;
    };
    // Whole record, undefined while its part loads, null when that failed.
    const wholeFacility = (f) => {
        const path = facilityPart(f);
        if (!path) return f;
        const part = X.peek(path);
        if (!part) return part;
        return part[f.id] ? { ...f, ...part[f.id], status: f.status } : null;
    };
    const loadFacility = (f) => {
        const path = facilityPart(f);
        if (!path || X.peek(path)) return;
        const id = f.id;
        X.load(path).then(() => {
            if (!ui.host.isActive() || ui.facilityId !== id) return;
            ui.keepScroll = true;
            renderPanel();
        });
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
            // Fields only. field_count is the oil/gas union; a country whose
            // oil row is 'ok' only because of refineries (Singapore) has
            // field_status 'not_covered' and is not a field country.
            const o = row.oil || {};
            const g = row.gas || {};
            if (o.field_count > 0) return { count: o.field_count, status: 'ok' };
            const st = o.field_status || o.status;
            return { count: null, status: st === 'none_in_source' || g.status === 'none_in_source' ? 'none_in_source' : 'not_covered' };
        }
        const e = row[key];
        if (!e) return { count: null, status: 'not_covered' };
        if (ui.worldType && !ui.iso) {
            const n = Object.entries(typeCounts(e, key)).reduce((sum, [t, k]) => sum + (typeHits(ui.worldType, t) ? k : 0), 0);
            if (n) return { count: n, status: 'ok' };
            if (ui.worldType === 'oil_refinery') return { count: null, status: e.refinery_status === 'none_in_source' ? 'none_in_source' : 'not_covered' };
            if (ui.worldType === 'oil_gas_field') return { count: null, status: e.field_status || (e.status === 'none_in_source' ? 'none_in_source' : 'not_covered') };
            return { count: null, status: e.status === 'ok' ? 'other_type' : e.status };
        }
        return { count: e.count, status: e.status };
    };
    /** Facility types behind one index row. Oil splits into fields and refineries. */
    const typeCounts = (e, key) => {
        if (!e || e.status !== 'ok') return {};
        if (key === 'oil') {
            const r = e.refinery_count || 0;
            return { oil_gas_field: (e.count || 0) - r, oil_refinery: r };
        }
        return e.types || {};
    };

    const matchesCommodity = (f, key = ui.commodity) => {
        // Refineries stay under 원유; this tab counts fields.
        if (key === 'oil_gas') return f.facility_type !== 'oil_refinery' && (f.commodities?.includes('oil') || f.commodities?.includes('gas'));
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
    // One facility against the active filters; `skip` leaves one out so its own
    // chips can show counts under the others.
    const passFilter = (f, skip) => {
        if (ui.flagFilter === '__review' && !(isReview(f) || f._via)) return false;
        if (ui.flagFilter === '__nocoords' && isDrawable(f)) return false;
        if (skip !== 'region' && ui.region && regionsOn() && (f._via || G.codeOf(ui.iso, f, isDrawable(f)) !== ui.region)) return false;
        if (skip !== 'type' && ui.typeFilter && !typeHits(ui.typeFilter, f.facility_type)) return false;
        if (skip !== 'status' && ui.statusFilter && f.status !== ui.statusFilter) return false;
        if (ui.tab === 'prospects') {
            const st = stages().get(f.id);
            if (!st) return false;
            if (skip !== 'stage' && ui.stageFilter && !st.includes(ui.stageFilter)) return false;
        }
        return true;
    };
    const regionsOn = () => !!(ui.byRegion && ui.iso && ui.view === 'facilities' && G?.ready(ui.iso) && ['facilities', 'prospects'].includes(ui.tab));
    const regionGroups = () => G.groups(ui.iso, facilitiesFor(ui.iso).filter((f) => !f._via && passFilter(f, 'region')), isDrawable);
    // Before a region is picked the regions are shaded by count, under the facility points.
    const regionsOnly = () => regionsOn() && !ui.region && !ui.facilityId;
    let stageCache = { key: null, map: new Map() };
    const stages = () => {
        const ready = !!X.supply(manifest, 'prospects');
        const key = `${ui.iso}|${ready}`;
        if (stageCache.key !== key) stageCache = { key, map: X.stagesOf(manifest, ui.iso) };
        return stageCache.map;
    };
    const wellSetsNow = () => (ui.iso && X.isEnergy(ui.commodity) ? X.wellSets(manifest, ui.iso) : []);
    const zoomNow = () => ui.host?.zoom?.() ?? 0;
    const segmentNow = () => {
        const segs = X.segmentsFor(ui.iso, ui.commodity);
        return segs.includes(ui.segment) ? ui.segment : ui.view === 'ports' ? (segs.includes(ui.riskSeg) ? ui.riskSeg : null) : segs[0] || null;
    };
    const activeWellSets = () => wellSetsNow().filter((s) => ui.wellSets.has(s.key) && !s.blocked);
    const findWell = () => {
        for (const s of wellSetsNow()) {
            if (!ui.wellSets.has(s.key) || !X.wellsReady(s)) continue;
            const w = X.wellRows(s).find((x) => x.id === ui.wellId);
            if (w) return [w, s];
        }
        return null;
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
        if (c.status === 'none_in_source' || c.status === 'other_type') return NONE_FILL;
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
    // The export tab draws sea lanes; two sets of lines at once read as one.
    const pipesOn = () => ui.view === 'pipes' || (ui.view === 'facilities' && ui.showPipes && P.applies(ui.commodity) && !(ui.iso && ['exports', 'imports'].includes(ui.tab)));
    const provincesOn = () => !!(ui.iso && R && (ui.showProvinces || (ui.byRegion && G?.enabled(ui.iso))));
    const provincesReady = () => { if (ui.host.isActive() && ui.iso) { if (ui.byRegion) { ui.keepScroll = true; renderPanel(); } ui.host.updateLayers(layers()); renderLegend(); } };
    const provinceHtml = (info) => regionsOn() ? G.tooltip(ui.iso, info, regionGroups()) : R.tooltip(info, powerOn() ? null : facilitiesFor(ui.iso).filter(isDrawable).filter((f) => passFilter(f)));
    const railGoods = () => (ui.allInCountry ? null : ui.commodity); // null: whatever the country's railways carry
    const railApplies = () => !!ui.iso && T.applies(ui.iso, railGoods()) && ui.view === 'facilities' && ui.tab === 'facilities';
    const railOn = () => railApplies() && ui.showRail;
    const pipesReady = () => { if (!ui.host.isActive()) return; ui.keepScroll = true; redraw(); };
    const wxSegment = () => ['weather', 'container'].includes(ui.view) ? ui.view : ui.view === 'ports' ? ui.riskSeg : ui.commodity;
    /** The lanes of the open port, both ways. The world's trade lanes are left to the 해운 menu. */
    const openPort = () => (ui.portId ? X.findPort(ui.portId) : null);
    const portLaneLayers = (h) => {
        const lanes = X.portsReady() ? X.portLanes(openPort()) : [];
        return lanes.length ? [new h.PathLayer({
            id: 'resource-monitor-lanes', data: lanes, pickable: true, getPath: (d) => d.path, getWidth: (d) => d.w, widthUnits: 'pixels', widthMinPixels: 1, capRounded: true, jointRounded: true,
            getColor: (d) => [...X.LANE_COLORS[d.out ? 'out' : 'in'], 175],
        })] : [];
    };
    // What a port shows besides its weather: cargo and lanes, and the forecast values of the
    // container list. Read when a port is first opened; each file is fetched once.
    let portFiles = null;
    const readPortFiles = () => {
        const waiting = !X.portsReady();
        portFiles ||= Promise.all([X.loadPorts(), C.loadWeather()]).catch((e) => { portFiles = null; console.error('[ResourceMonitor]', e); });
        return portFiles.then(() => { if (ui.host.isActive() && ui.portId) { ui.keepScroll = true; redraw(); } return waiting; });
    };
    const portLayer = (ports) => {
        const seg = wxSegment();
        const max = Math.max(1, ...ports.map((p) => p._t || 0));
        const size = ports.length > 60 ? 0.6 : 1;
        return new ui.host.ScatterplotLayer({
            id: 'resource-monitor-ports', data: ports, pickable: true, stroked: true, filled: true,
            radiusUnits: 'pixels', lineWidthUnits: 'pixels',
            getPosition: (p) => p.coordinates,
            getRadius: (p) => size * (5 + 6 * Math.sqrt((p._t || 0) / max)) + (p.portid === ui.portId ? 3 : 0),
            getFillColor: (p) => X.wxEnabled(seg) ? X.wxColor(X.weather(p, seg)?.now?.[5]) : [15, 23, 42, 200],
            getLineColor: (p) => (p.portid === ui.portId ? [255, 255, 255, 255] : p.tier === 'local' ? [251, 191, 36, 255] : [125, 211, 252, 255]), getLineWidth: size * 2.5,
            updateTriggers: { getRadius: [ui.portId], getLineColor: [ui.portId], getFillColor: [seg, X.wxHour(), X.peek('port_weather_v1.json')] },
        });
    };
    // The power view shows plants in place of mines and fields.
    const powerOn = () => !!ui.iso && ui.tab === 'power';
    // The map answers the tab: on the import tab the other countries are shaded by share.
    const importsOn = () => !!ui.iso && ui.tab === 'imports' && S.ready();
    const importSegNow = () => ui.importSeg || (ui.view === 'risk' ? ui.riskSeg : { oil_gas: 'crude', oil: 'crude', gas: 'lng' }[ui.commodity] || ui.commodity);
    // Straits and their place on the map, from the lane model's corridor boxes.
    const straits = () => (X.peek('bulk_lanes_v1.json')?.corridors || []).filter((c) => S.STRAITS[c.id]).map((c) => { const b = c.bboxes[0]; return { id: c.id, at: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], slow: S.isSlow(c.id, ui.riskSeg) }; });
    const dim = (fn) => (iso) => { const c = fn(iso); return [c[0], c[1], c[2], Math.round(c[3] * 0.55)]; };
    const viewFill = () => {
        if (ui.view === 'power') { const mw = W.worldMw(); return dim((iso) => (mw[iso] ? SEQ[[1e3, 5e3, 2e4, 1e5].filter((x) => mw[iso] >= x).length] || SEQ[0] : [0, 0, 0, 0])); }
        if (ui.view === 'risk') { const x = S.exposure(ui.riskSeg); return (iso) => S.colour(x.get(iso)?.pct); }
        if (['pipes', 'ports', 'weather', 'container', 'potential'].includes(ui.view) || sancOn()) return () => [30, 41, 59, 90];
        return dim(worldFill);
    };
    const keepType = (t) => !ui.worldType || typeHits(ui.worldType, t);
    // On the world map the switch takes the colours: everything else goes grey.
    const sancOn = () => Z.on() && !ui.iso && ['facilities', 'power'].includes(ui.view);
    const worldRows = (power) => (power ? D.powerRows() : D.rowsFor(ui.commodity, ui.worldType, keepType));
    /** What a world view shows besides the shading: something to press. */
    const worldLayers = (h) => {
        const marked = (base, power) => (Z.on() ? [base.clone({ opacity: 0.35 }), Z.layer(h, worldRows(power).map((r) => ({ id: r[0], at: [r[3], r[4]] })))] : [base]);
        if (ui.view === 'facilities' && D.ready(ui.commodity)) return marked(D.facilityLayer(h, { commodity: ui.commodity, type: ui.worldType, keep: keepType, color: sancOn() ? () => [148, 163, 184] : typeColor, hover: ui.hoverId }), false);
        if (ui.view === 'power' && D.ready('power')) return marked(D.powerLayer(h), true);
        if (ui.view === 'weather') return [...portLaneLayers(h), portLayer(X.wxPorts())];
        if (ui.view === 'container') return C.layers(h, D, portLayer, ui.portId);
        if (!X.portsReady()) return [];
        if (ui.view === 'ports') { const ports = X.cargoPorts([ui.riskSeg]); return ports.length ? [portLayer(ports)] : []; }
        if (ui.view === 'risk' && S.ready()) {
            const st = S.state();
            const by = st.kind === 'strait';
            return [D.laneLayer(h, X.lanesOut(ui.riskSeg, by ? { strait: st.strait, limit: 60 } : { iso: st.origin, limit: 60 }), [251, 146, 60], 190), D.straitLayer(h, straits(), by ? st.strait : null)];
        }
        return [];
    };
    const layers = () => {
        const h = ui.host;
        const shares = importsOn() ? S.originShares(ui.iso, importSegNow()) : null;
        const fill = ui.iso ? null : viewFill();
        const key = [ui.commodity, ui.iso, ui.allInCountry, ui.worldType, ui.view, ui.riskSeg, ui.tab, shares ? importSegNow() : '', JSON.stringify(S.state()), S.ready(), Z.on(), ui.viewReady, !!atlas()].join('|');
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
                    if (atlas()) return [30, 41, 59, 255]; // the study maps' own points carry the colour
                    if (shares && iso !== ui.iso) return shares.has(iso) ? S.colour(shares.get(iso)) : [2, 6, 23, 150];
                    if (ui.iso) return iso === ui.iso ? [15, 23, 42, 60] : [2, 6, 23, 150];
                    return fill(iso);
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
        if (atlas() && atlas() === links && links.current()) {
            // Close up, a country is one flat colour: state lines and names say where this is.
            const { iso } = links.current();
            const again = () => { if (ui.host.isActive() && atlas() === links) ui.host.updateLayers(layers()); };
            const lines = R.layers(h, { iso, onReady: again }).filter((l) => l.id === 'resource-monitor-province-lines');
            const region = (pos) => { const f = (R.features(iso) || []).find((x) => R.contains(x.geometry, ...pos)); return f ? R.label(f.properties) || f.properties.name : ''; };
            return [...out, ...lines, links.layer(h, (pos) => region(pos) || nameOf(iso))];
        }
        if (atlas()) return [...out, atlas().layer(h)];
        if (regionsOn()) out.push(G.layer(h, ui.iso, regionGroups(), ui.facilityId && !ui.region ? '-' : ui.region));
        if (provincesOn()) out.push(...R.layers(h, { iso: ui.iso, onReady: provincesReady }));
        if (pipesOn()) out.push(...P.layers(h, { commodity: ui.commodity, iso: ui.iso, key: ui.pipeKey, onReady: pipesReady }));
        if (railOn()) out.push(...T.layers(h, { iso: ui.iso, commodity: railGoods(), route: ui.railKey, onReady: pipesReady }));
        if (!ui.iso && ['facilities', 'power', 'ports', 'weather', 'container', 'risk'].includes(ui.view)) return [...out, ...worldLayers(h)];
        if (powerOn()) {
            const base = W.layers(h, { iso: ui.iso, commodity: 'all', id: ui.powerId, hover: ui.hoverId });
            return [...out, ...(Z.on() ? [...base.map((l) => l.clone({ opacity: 0.22 })), Z.layer(h, W.drawnPlants(ui.iso, 'all').map((p) => ({ id: p.id, at: [p.lon, p.lat] })))] : base)];
        }
        if (ui.view === 'potential') return [...out, ...V.layers(h, { commodity: ui.commodity, iso: ui.iso, id: ui.zoneId }), ...(EP && ui.zoneId && oilGasZone() ? EP.zoneLayers(h, V.find(ui.commodity, ui.zoneId)) : [])];
        if (ui.view === 'pipes' || importsOn()) return out;
        if (ui.iso) {
            const list = facilitiesFor(ui.iso);
            const pts = list.filter(isDrawable).filter((f) => passFilter(f));
            const areas = ui.showAreas && X.isEnergy(ui.commodity) ? X.areasFor(manifest, ui.iso).filter((a) => a.geometry) : [];
            if (areas.length) {
                out.push(new h.GeoJsonLayer({
                    id: 'resource-monitor-areas',
                    data: areas.map((a) => ({ type: 'Feature', geometry: a.geometry, properties: { name: a.name, kind: a.kind } })),
                    pickable: true, stroked: true, filled: true,
                    lineWidthUnits: 'pixels', getLineWidth: 1.6,
                    getFillColor: [56, 189, 248, 38], getLineColor: [125, 211, 252, 220],
                }));
            }
            if (ui.showAreas && X.isEnergy(ui.commodity) && zoomNow() >= 5) {
                const o = X.outlinesFor(manifest);
                const shapes = pts.filter((f) => o[f.id]).map((f) => ({ type: 'Feature', geometry: o[f.id], properties: { id: f.id } }));
                if (shapes.length) {
                    out.push(new h.GeoJsonLayer({
                        id: 'resource-monitor-outlines', data: shapes, pickable: false, stroked: true, filled: true,
                        lineWidthUnits: 'pixels', getLineWidth: 1.2, getFillColor: [251, 191, 36, 30], getLineColor: [251, 191, 36, 170],
                    }));
                }
            }
            if (ui.showRefs && ui.tab === 'prospects') {
                out.push(new h.ScatterplotLayer({
                    id: 'resource-monitor-refs', data: X.refPoints(manifest, ui.iso, ui.commodity).filter((p) => Number.isFinite(p.location?.lon)),
                    pickable: true, stroked: true, filled: false, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
                    getPosition: (p) => [p.location.lon, p.location.lat], getRadius: 4, getLineWidth: 1.4, getLineColor: [226, 232, 240, 210],
                }));
            }
            for (const s of activeWellSets()) {
                if (zoomNow() < X.wellZoom(s) || !X.wellsReady(s)) continue;
                out.push(new h.ScatterplotLayer({
                    id: `resource-monitor-wells-${s.key}`, data: X.wellRows(s),
                    pickable: true, stroked: false, filled: true, radiusUnits: 'pixels',
                    getPosition: (w) => [w.location.lon, w.location.lat],
                    getRadius: (w) => (w.id === ui.wellId ? 5 : 2),
                    getFillColor: (w) => [...X.WELL_CLASS[X.wellClass(w, s)].color, w.id === ui.wellId ? 255 : 190],
                    updateTriggers: { getRadius: [ui.wellId], getFillColor: [ui.wellId] },
                }));
            }
            out.push(new h.ScatterplotLayer({
                id: 'resource-monitor-facilities',
                data: ui.view === 'facilities' ? pts : [],
                pickable: true,
                stroked: true,
                filled: true,
                radiusUnits: 'pixels',
                lineWidthUnits: 'pixels',
                getPosition: (f) => [f.location.lon, f.location.lat],
                getRadius: (f) => (f.id === ui.facilityId ? 7 : f.id === ui.hoverId ? 5.5 : pts.length > 1000 ? 2.6 : 3.4),
                getFillColor: (f) => {
                    // Approximate positions are drawn hollow: the point is a
                    // district/cluster representative, not the pit or plant.
                    return f.location.accuracy === 'exact' ? [...pointColor(f), 255] : POINT_EDGE;
                },
                getLineColor: (f) => {
                    if (f.id === ui.facilityId) return [255, 255, 255, 255];
                    if (isReview(f)) return [...REVIEW_LINE, 255];
                    // A dark edge keeps each point apart from the region shade and its neighbours.
                    return f.location.accuracy === 'exact' ? POINT_EDGE : [...pointColor(f), 255];
                },
                getLineWidth: (f) => (f.id === ui.facilityId ? 2.5 : isReview(f) ? 1.8 : f.location.accuracy === 'exact' ? 0.8 : 1.3),
                updateTriggers: {
                    getRadius: [ui.facilityId, ui.hoverId, pts.length > 1000],
                    getFillColor: [ui.commodity],
                    getLineColor: [ui.facilityId, ui.commodity],
                    getLineWidth: [ui.facilityId],
                },
            }));
            if (Z.on() && ui.view === 'facilities') {
                const base = out.pop();
                out.push(base.clone({ opacity: 0.22 }), Z.layer(h, pts.map((f) => ({ id: f.id, at: [f.location.lon, f.location.lat] }))));
            }
            if (ui.portId) out.splice(-1, 0, ...portLaneLayers(h));
            else if (ui.tab === 'exports') {
                const lanes = X.lanesFor(ui.iso, segmentNow(), null);
                if (lanes.length) {
                    out.splice(-1, 0, new h.PathLayer({
                        id: 'resource-monitor-lanes', data: lanes, pickable: true,
                        getPath: (d) => d.path, getWidth: (d) => d.w, widthUnits: 'pixels', capRounded: true, jointRounded: true,
                        getColor: [51, 140, 237, 170],
                    }));
                }
            }
            if (ui.showPorts || ui.view === 'ports' || (ui.tab === 'exports' && segmentNow())) {
                const ports = X.portsFor(ui.iso, ui.commodity, ui.view === 'ports' ? ui.riskSeg : ui.tab === 'exports' ? segmentNow() : null);
                if (ports.length) out.push(portLayer(ports));
            }
            // One marker for "N facilities here have no coordinates", parked on
            // the capital. It stands for the country's list, not a location.
            const noCoords = ui.view !== 'facilities' ? [] : list.filter((f) => !isDrawable(f) && (ui.flagFilter === '__nocoords' || passFilter(f)));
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
                    getRadius: ui.flagFilter === '__nocoords' ? 13 : 11,
                    getFillColor: [100, 116, 139, 190],
                    getLineColor: [241, 245, 249, 235],
                    getLineWidth: 2,
                    updateTriggers: { getRadius: [ui.flagFilter] },
                }));
            }
        }
        return out;
    };

    // ---- panel: shared pieces -------------------------------------------
    const activeItem = () => MENU.flatMap(itemsOf).find((x) => (x.v || 'facilities') === ui.view && (['risk', 'ports'].includes(x.v) ? x.s === ui.riskSeg : x.v === 'pipes' || x.v === 'power' || (x.c === ui.commodity && (x.t || null) === ui.plantType)))
        || MENU.flatMap(itemsOf).find((x) => !x.v && x.c === ui.commodity);
    const atlasSection = () => (!atlas() ? null : atlas() === fields ? 'ep' : atlas() === links ? 'ccus' : study.side());
    const sectionNow = () => (atlas() ? MENU.find((m) => m.key === atlasSection()) : MENU.find((m) => itemsOf(m).includes(activeItem())));
    const axisHtml = (m, chips) => {
        if (m.key === 'ccus') return EP.ccusNav(atlas() === links ? 'joined' : study.ccusPart());
        const step = !atlas() ? 1 : atlas() === study ? 2 : atlas() === fields ? (fields.stage() === 'discovered' ? 3 : 4) : 1;
        return `${EP ? EP.flow(step) : ''}${step === 1 ? `<div class="ec-filters rm-chips">${chips}</div>` : ''}`;
    };
    const menuHtml = () => {
        const on = activeItem();
        const m = sectionNow();
        const chip = (x) => `<button type="button" class="ec-filter${x === on ? ' is-on' : ''}" data-rm-menu="${itemId(x)}" aria-pressed="${x === on}">${x.l}</button>`;
        return `
            <div class="rm-menu" role="tablist" aria-label="분류">
                ${MENU.map((x) => `<button type="button" role="tab" class="${x === m ? 'is-on' : ''}${x.wide ? ' is-wide' : ''}" aria-selected="${x === m}" data-rm-group="${x.key}">${x.label}</button>`).join('')}
            </div>
            ${['ep', 'ccus'].includes(m.key) ? axisHtml(m, m.items.map(chip).join('')) : m.rows ? m.rows.map(([label, list]) => `<div class="ec-filters rm-chips rm-menu-row"><span class="rm-chip-l">${label}</span>${list.map(chip).join('')}</div>`).join('')
        : `<div class="ec-filters rm-chips">${m.items.map(chip).join('')}</div>`}
            ${m.note && !['weather', 'container'].includes(ui.view) ? `<p class="rm-small rm-dim">${m.note}</p>` : ''}
            ${ui.view === 'pipes' ? `<div class="ec-filters rm-types"><span class="rm-chip-l">연료</span>${[['oil_gas', '전체'], ['oil', '원유'], ['gas', '가스']].map(([c, l]) => `<button type="button" class="ec-filter${c === ui.commodity ? ' is-on' : ''}" data-rm-menu="pipes:${c}::">${l}</button>`).join('')}</div>` : ''}`;
    };
    const choose = (id) => {
        const [v, c, t, s] = id.split(':');
        if (s) ui.riskSeg = s;
        if ([v, ui.view].some((x) => x === 'weather' || x === 'container')) {
            C.reset();
            portFilter.term = '';
            portFilter.mode = 'all';
            ui.iso = null;
            ui.host.resetView();
        }
        if (ui.zoneId && !ui.iso) ui.host.resetView();
        setCommodity(c, { view: v || 'facilities', type: t || null });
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
        ? '<p class="rm-banner">좌표가 소유국과 맞지 않는 시설은 출처 좌표 그대로 주황 테두리로 표시합니다. 사람의 검토가 끝나지 않은 위치입니다. 좌표가 없는 시설은 점을 찍지 않습니다.</p>'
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
    /** 을/를 after a Korean word; Latin abbreviations (LNG, LPG) read as ending in a vowel. */
    const eul = (w) => ((w.charCodeAt(w.length - 1) - 0xac00) % 28 > 0 ? '을' : '를');
    const portsWorldHtml = () => {
        if (!X.portsReady()) return '<p class="ec-empty">항만을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
        const seg = ui.riskSeg;
        const rows = X.exportRank(seg).filter((r) => index?.[r.iso]);
        const ports = X.cargoPorts([seg]);
        const label = S.SEG[seg];
        const max = rows[0]?.t || 1;
        return `<p class="rm-summary"><b>${label}</b>${eul(label)} 배로 수출하는 국가 <b>${rows.length}</b>곳 · 선적 항만 <b>${ports.length}</b>곳</p>
            ${X.wxSummary(ports, seg)}
            <p class="rm-small rm-dim">연간 해상 수출량입니다. 육로와 파이프라인 물량은 뺐습니다. 지도의 원은 선적 항만입니다. 항만을 누르면 그 항만을 오가는 항로와 날씨·혼잡도·주요 화물이 나옵니다.</p>
            <h4>수출국</h4><ol class="rm-rank">${rows.slice(0, ui.listLimit).map((r, i) => `<li><button type="button" class="ec-country" data-rm-iso="${r.iso}"><span class="rm-rank-n">${i + 1}</span>
                <span class="ec-name">${esc(nameOf(r.iso))}<span class="ec-iso">${r.iso}</span><br><span class="rm-dim">${[...r.years].sort().join('·')}년 · 항만 ${r.ports}곳 · 최대 상대국 ${esc(nameOf(r.top.destination))} ${(r.top.sea_t / r.t * 100).toFixed(0)}%</span></span><span class="rm-count">${X.tons(r.t)}</span></button><span class="rm-dest-bar"><i style="width:${Math.max(1, r.t / max * 100).toFixed(1)}%"></i></span></li>`).join('')}</ol>
            <h4>선적 항만 <span class="rm-tag">추정 선적량</span></h4><ol class="rm-rank">${ports.slice(0, 20).map((p, i) => `<li><button type="button" class="ec-country" data-rm-wport="${esc(p.portid)}" data-rm-wiso="${p.iso3}"><span class="rm-rank-n">${i + 1}</span>
                <span class="ec-name">${esc(p.name)}<br><span class="rm-dim">${esc(nameOf(p.iso3))}</span></span><span class="rm-count">${X.tons(p._t)}</span></button></li>`).join('')}</ol>
            <p class="rm-small rm-dim">국가 물량은 공식 무역 통계입니다. 항만 물량과 항로는 그 통계를 선적항 비율로 나눠 계산한 추정이며 항만이 발표한 실적이 아닙니다. 출처 UN Comtrade 가공</p>`;
    };
    /** Market articles for what is on screen: the supply-risk segment, else the commodity. */
    /** The sanctions switch, counted over the sites this screen draws. */
    const sancHtml = () => {
        const power = ui.view === 'power' || powerOn();
        if (ui.iso) return Z.controlHtml(power ? W.drawnPlants(ui.iso, 'all').map((p) => p.id) : facilitiesFor(ui.iso).filter((f) => passFilter(f)).map((f) => f.id), null, nameOf);
        const rows = D.ready(power ? 'power' : ui.commodity) ? worldRows(power) : [];
        const iso = new Map(rows.map((r) => [r[0], r[2]]));
        return Z.controlHtml(rows.map((r) => r[0]), (id) => iso.get(id), nameOf);
    };
    /** Open the site a headline is about. */
    const openSite = (id) => {
        const s = F.site(id);
        if (!s || !index?.[s[1]]) return;
        const [, iso, kind] = s;
        if (kind === 'port') { selectCountry(iso).then(() => { if (ui.iso === iso) selectPort(id); }); return; }
        openWorldPoint([id, '', iso]);
    };
    const oilGasZone = () => ui.view === 'potential' && ['oil', 'gas'].includes(ui.commodity);
    const worldHtml = () => {
        if (ui.view === 'pipes') return `${menuHtml()}${P.worldHtml(ui.commodity, true, true)}`;
        if (ui.view === 'power') return `${menuHtml()}${sancHtml()}${W.worldHtml(nameOf)}`;
        if (ui.view === 'weather') {
            const ports = X.wxPorts();
            const site = ports.find((p) => p.portid === ui.portId);
            if (site) return `<div class="rm-head"><button type="button" class="ec-back" data-rm-wx-back>← 주요 항만 현황</button></div>${X.portGlance(site, nameOf, { title: site.name })}${X.wxDetails(site, 'weather')}`;
            return menuHtml() + X.wxSummary(ports, 'weather');
        }
        if (ui.view === 'container') {
            const port = ui.portId ? C.find(ui.portId) : null;
            if (port) return `<div class="rm-head"><button type="button" class="ec-back" data-rm-wx-back>← 컨테이너 항만</button></div>${C.detailHtml(port, nameOf)}`;
            return menuHtml() + C.listHtml(nameOf);
        }
        if (ui.view === 'ports') return `${menuHtml()}${portsWorldHtml()}`;
        if (ui.view === 'potential') return `${menuHtml()}${V.listHtml(ui.commodity, null, nameOf, ui.listLimit)}${oilGasZone() ? CC?.menuHtml() || '' : ''}`;
        if (ui.view === 'risk') return `${menuHtml()}${S.worldHtml(ui.riskSeg, nameOf)}`;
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
        const sums = {};
        for (const row of Object.values(index || {})) for (const [t, n] of Object.entries(typeCounts(row[ui.commodity], ui.commodity))) sums[t] = (sums[t] || 0) + n;
        const types = Object.entries(sums).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
        const countWord = ui.commodity === 'oil_gas' ? '유전·가스전' : ui.worldType ? typeKo(ui.worldType) : '시설';
        return `
            ${menuHtml()}
            ${types.length > 1 && !ui.plantType ? `<div class="ec-filters rm-types" aria-label="시설 유형">
                <button type="button" class="ec-filter${!ui.worldType ? ' is-on' : ''}" data-rm-wtype="">전체 유형</button>
                ${types.map(([t, n]) => `<button type="button" class="ec-filter${ui.worldType === t ? ' is-on' : ''}" data-rm-wtype="${t}"><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}<span>${n.toLocaleString('ko-KR')}</span></button>`).join('')}</div>` : ''}
            ${reviewBanner()}
            ${sancHtml()}
            <p class="rm-summary"><b>${esc(label)}</b> 시설이 있는 국가 <b>${rows.length}</b>곳 · ${countWord} <b>${total.toLocaleString('ko-KR')}</b>곳${ui.commodity === 'oil_gas' ? '' : '<span class="rm-dim"> (복수 품목 시설은 품목마다 한 번씩 셉니다)</span>'}</p>
            <p class="rm-dim rm-small">지도의 점을 누르면 그 시설이, 국가를 누르거나 아래 목록에서 고르면 그 나라가 열립니다.
                출처에 기록된 시설 없음: ${(statusCounts.none_in_source || 0) + (statusCounts.other_type || 0)}개국 · 자료 미확보: ${statusCounts.not_covered || 0}개국${ui.commodity === 'oil_gas' ? '<br>정유소는 정유·제련·제철 › 정유소에 있습니다.' : ''}</p>
            
            ${P.worldHtml(ui.commodity, ui.showPipes)}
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
            <div class="rm-bar${p.estimated ? ' is-est' : ''}${Number(p.value) === 0 ? ' is-zero' : ''}" title="${p.year}: ${fmt(p.value)} ${esc(p.unit)}${p.estimated ? ' (추정)' : ''}">
                <span class="rm-bar-fill" style="height:calc((100% - 14px) * ${Math.max(0.03, (Number(p.value) || 0) / max).toFixed(4)})"></span>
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
        return { production: pick('production'), source_estimates: pick('source_estimates'), reserves: pick('reserves'), not_published: pick('not_published') };
    };
    const NATIONAL_KEYS = { oil_gas: ['oil', 'gas'] };
    const NAT_SPAN = 25;
    const srcShort = (k) => SOURCE_SHORT[k] || manifest?.sources?.[k]?.dataset || k;

    // EIA wording in Korean; anything else is printed as the source has it.
    const KO_TERMS = {
        'thousand barrels per day': '천 배럴/일', 'billion cubic feet': '십억 입방피트', 'thousand short tons': '천 쇼트톤', 'thousand metric tons': '천 톤',
        'crude oil including lease condensate / production': '원유(리스 콘덴세이트 포함)', 'dry natural gas / production': '건성 천연가스', 'coal / production': '석탄',
    };
    const termKo = (s) => KO_TERMS[s] || s;
    // Gross weight and contained metal of one ore are different values, so the measure always stays in the title.
    const basisTitle = (basis) => {
        const parts = termKo(basis).replace(/\s*\/\s*Estimated\.?\s*$/i, '').split(' / ');
        const measure = parts.slice(3).find((x) => /^(gross weight|[\w ]+ content)$/i.test(x));
        return [...parts.slice(0, 3), ...(measure ? [measure] : [])].join(' · ');
    };
    const reserveKind = (r) => r.basis.split(' / ')[1]?.replace(/^Reserves\s*(\([^)]*\))?:?\s*/i, '') || '';
    // W and — are marks in the source table. They are printed as such, never as 0.
    const marksHtml = (marks) => {
        const by = new Map();
        for (const m of marks) { const k = `${m.basis}|${m.raw}`; by.set(k, [...(by.get(k) || []), m]); }
        return [...by.values()].map((l) => {
            const years = l.map((m) => m.year).sort();
            const span = years.length > 1 ? `${years[0]}–${years[years.length - 1]}` : years[0];
            return `<div class="rm-nat"><div class="rm-nat-head"><span>${esc(l[0].basis.replace(/ \/ \(Data in .*$/, '').split(' / ').slice(0, 3).join(' · '))}</span><span class="rm-nat-v"><small>${span}</small></span></div>
                <p class="rm-small">${l[0].meaning === 'withheld' ? '출처가 <b>비공개(W)</b>로 표기했습니다. 기업 정보 보호를 위해 값을 숨긴 것이며 0이 아닙니다.' : l[0].meaning === 'not_available' ? `출처가 ${l[0].kind === 'reserves' ? '매장량' : '생산량'}을 <b>NA</b>(자료 없음)로 표기했습니다. 0이 아닙니다.` : '출처가 <b>—</b>(생산 없음)로 표기했습니다. 자료 미확보가 아닙니다.'}</p>
                <div class="rm-small rm-dim">출처 ${esc(srcShort(l[0].source))}</div></div>`;
        }).join('');
    };
    // China's rare-earth rows are government quotas, one per stage.
    const QUOTA_KO = { mining: '희토류 광산 채굴 할당량', smelting_separation: '희토류 제련·분리 할당량' };
    const natTitle = (p) => QUOTA_KO[p.measure === 'quota' ? p.stage : ''] || basisTitle(p.basis);
    const nationalHtml = (iso) => {
        const keys = NATIONAL_KEYS[ui.commodity] || [ui.commodity];
        const blocks = [];
        for (const k of keys) {
            const e = nationalEntry(iso, k);
            if (!e) continue;
            const prod = e.production || [];
            const est = e.source_estimates || [];
            const res = e.reserves || [];
            const marks = e.not_published || [];
            if (!prod.length && !est.length && !res.length && !marks.length) continue;
            // Long EIA series (1980-) show the most recent NAT_SPAN years.
            const series = yearSeries([...prod, ...est]).map((x) => x.slice(-NAT_SPAN));
            const tag = keys.length > 1 ? `<b class="rm-nat-k">${esc(COMMODITY_KO[k] || k)}</b> ` : '';
            blocks.push(`
                ${series.map((s) => {
                    const last = s[s.length - 1];
                    const zero = s.every((p) => Number(p.value) === 0);
                    return `<div class="rm-nat">
                        <div class="rm-nat-head"><span>${tag}${esc(natTitle(s[0]))}</span>
                            <span class="rm-nat-v">${fmt(last.value)} <em>${esc(termKo(last.unit))}</em> <small>${last.year}</small>${last.estimated ? ' <span class="rm-est">추정</span>' : ''}</span></div>
                        ${zero ? '<p class="rm-small">출처가 전 기간 <b>0으로 보고</b>했습니다(자료 미확보가 아님).</p>' : barsHtml(s) + X.tableHtml(['연도', termKo(last.unit)], s.slice().reverse().map((p) => [p.year, `${fmt(p.value)}${p.estimated ? ' (추정)' : ''}`]))}
                        <div class="rm-small rm-dim">출처 ${[...new Set(s.map((p) => srcShort(p.source)))].map(esc).join(', ')} · ${s[0].year}–${last.year}${s.some((p) => p.estimated) ? ' · <span class="rm-est">빗금 막대 = 출처가 추정치로 표기한 값</span>' : ''}${s[0].measure === 'quota' ? ' · 정부가 정한 할당량이며 실측 생산량이 아닙니다. 채굴과 제련·분리는 단계가 달라 더하지 않습니다' : ''}</div>
                    </div>`;
                }).join('')}
                ${res.length ? `<div class="rm-nat"><div class="rm-nat-head"><span>매장량</span></div>
                    ${res.map((r) => `<div class="rm-kv"><span>${r.year}</span><span>${reserveKind(r) ? `<span class="rm-dim">${esc(reserveKind(r))}</span> ` : ''}${fmt(r.value)} <em>${esc(r.unit)}</em>${r.estimated ? ' <span class="rm-est">추정</span>' : ''}</span></div>`).join('')}
                    <div class="rm-small rm-dim">출처 ${[...new Set(res.map((r) => srcShort(r.source)))].map(esc).join(', ')} · 매장량 정의는 출처 부록을 따릅니다</div></div>` : ''}${marksHtml(marks)}`);
        }
        if (!blocks.length && X.hasDomestic(iso, ui.commodity)) return ''; // the domestic section above has it
        const body = blocks.length ? blocks.join('')
            : '<p class="rm-small rm-dim">이 나라·품목의 국가 연간 생산량을 확보하지 못했습니다(미확보 · 0이 아님). 시설별 값을 더해 채우지 않습니다.</p>';
        return `<section class="rm-sec"><h4>연간 생산량 <span class="rm-tag">국가 합계</span></h4>${body}</section>`;
    };

    // Rig count split by Baker Hughes' DrillFor (rig_count_v1.json
    // by_country_drill_for: oil / gas / misc arrays aligned with by_country).
    const RIG_KINDS = { oil: ['원유', '#fbbf24'], gas: ['가스', '#38bdf8'], misc: ['기타', '#94a3b8'] };
    const rigHtml = (iso) => {
        if (ui.commodity !== 'oil_gas' && ui.commodity !== 'oil' && ui.commodity !== 'gas') return '';
        const label = X.rigLabel(manifest, iso, ui.host?.isoLabel(iso));
        const series = rigCount?.by_country?.[label];
        if (!series?.length) return '<section class="rm-sec"><h4>시추 리그 수</h4><p class="rm-small rm-dim">Baker Hughes 자료에 이 나라가 없습니다(미확보 · 0이 아님).</p></section>';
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
            <span class="rm-dot" style="--c:rgb(${pointColor(f).join(',')})"></span>
            <span class="rm-fac-main"><span class="rm-fac-name">${esc(f.name)}</span>
                <span class="rm-fac-sub">${esc(typeKo(f.facility_type))} · ${esc(STATUS_KO[f.status] || f.status)}${f.operator ? ` · ${esc(f.operator)}` : ''}${m ? ` · ${fmt(m.value)} ${esc(m.unit)} (${m.year})` : ''}</span></span>
            ${f._via ? `<span class="rm-badge rm-badge-via" title="${esc(REASON_KO[f._via.relation] || '')}">${esc(nameOf(f._via.owner))} 시설</span>` : ''}
            ${geo === 'mismatch' ? `<span class="rm-badge rm-badge-review" title="${esc(REASON_KO[auditById.get(f.id)?.reason] || GEO_KO.mismatch)}">검토 필요</span>` : ''}
            ${geo === 'missing' ? `<span class="rm-badge" title="${esc(GEO_KO.missing)}">좌표 없음</span>` : ''}
        </button></li>`;
    };

    const chipRow = (label, key, active, items) => (items.length ? `<div class="ec-filters rm-types" role="group" aria-label="${label}">
        <span class="rm-chip-l">${label}</span>
        <button type="button" class="ec-filter${!active ? ' is-on' : ''}" data-rm-${key}="">전체</button>
        ${items.map(([k, ko, n]) => `<button type="button" class="ec-filter${active === k ? ' is-on' : ''}" data-rm-${key}="${k}" aria-pressed="${active === k}">${esc(ko)}<span>${n.toLocaleString('ko-KR')}</span></button>`).join('')}</div>` : '');

    /** Map layer switches for wells and offshore shapes. */
    const layerHtml = (iso) => {
        if (!X.isEnergy(ui.commodity)) return '';
        const sets = wellSetsNow();
        const areas = X.areasFor(manifest, iso).filter((a) => a.geometry);
        const loading = X.pathsFor(manifest, iso, ui.commodity).some((p) => X.peek(p) === undefined);
        const z = zoomNow();
        const rows = sets.map((s) => {
            const n = `${s.count.toLocaleString('ko-KR')}건`;
            if (s.blocked) return `<p class="rm-small rm-dim">${esc(s.label)} ${n} — ${esc(s.blocked)}.</p>`;
            const on = ui.wellSets.has(s.key);
            const failed = s.paths.some((p) => X.peek(p) === null);
            const note = !on ? '' : z < X.wellZoom(s)
                ? `지도를 더 확대하면 점이 나타납니다.<button type="button" class="rm-link" data-rm-wellzoom="${s.key}">확대해서 보기</button>`
                : X.wellsReady(s) ? '점을 누르면 유정 정보가 열립니다.' : failed ? '일부 파일을 불러오지 못했습니다.' : '시추공을 불러오는 중…';
            return `<label class="rm-toggle"><input type="checkbox" data-rm-wells="${s.key}" ${on ? 'checked' : ''}> ${esc(s.label)} ${n} <span class="rm-dim">${esc(s.asOf || '')}</span></label>${note ? `<p class="rm-small rm-lnote">${note}</p>` : ''}`;
        });
        return `<details class="rm-layers" ${ui.layersOpen ? 'open' : ''}><summary>개별 시추공·해상 구역</summary>
            ${rows.length ? `${rows.join('')}<p class="rm-small rm-dim">목록마다 기준이 달라 건수를 더하지 않습니다. 현재 가동 중인 유정 수가 아닙니다.</p>` : `<p class="rm-small rm-dim">${loading ? '불러오는 중…' : '이 나라의 개별 시추공 자료는 확보하지 못했습니다(0이 아님).'}</p>`}
            ${areas.length || Object.keys(X.outlinesFor(manifest)).length && facilitiesFor(iso).some((f) => X.outlinesFor(manifest)[f.id]) ? `<label class="rm-toggle"><input type="checkbox" data-rm-areas ${ui.showAreas ? 'checked' : ''}> 해상 구역·유전 윤곽 <span class="rm-dim">윤곽은 확대하면 표시</span></label>` : ''}
        </details>`;
    };

    const refHtml = (iso) => {
        const pts = X.refPoints(manifest, iso, ui.commodity);
        if (!pts.length) return '';
        return `<section class="rm-sec"><h4>광상·탐사 지점 <span class="rm-tag">시설 집계에 없음</span></h4>
            <label class="rm-toggle"><input type="checkbox" data-rm-refs ${ui.showRefs ? 'checked' : ''}> 지도에 빈 원으로 표시 (${pts.length.toLocaleString('ko-KR')}곳)</label>
            <details class="rm-refs"><summary>목록</summary><ul>${pts.map((p) => `<li><b>${esc(p.name)}</b> · ${esc(p.kind)}${p.raw ? ` <span class="rm-dim">${esc(p.raw)}</span>` : ''} <span class="rm-dim">[${esc(p.source)}]</span></li>`).join('')}</ul></details></section>`;
    };

    const tabsNow = () => {
        if (ui.view === 'risk') return [['overview', '개요'], ['imports', '수입']];
        if (ui.view !== 'facilities') return [];
        const energy = groupOf(ui.commodity) === 'energy';
        return [...(energy ? [['overview', '개요']] : []), ['facilities', '시설'], ['production', '생산'], ['exports', '수출'],
            ...(energy || S.SEG[ui.commodity] ? [['imports', '수입']] : []), ['prospects', '개발 단계']];
    };
    // Politics owns the assessments. An unmapped district may be shown only in
    // the national summary, never as an incident at another mine in the country.
    let conflictCountries;
    const conflictLink = (iso, id) => {
        const country = conflictCountries?.find((c) => c.iso === iso);
        if (!country) return '';
        const path = '/politics/africa/' + encodeURIComponent(iso);
        const link = (s) => `<a class="rm-link" href="${esc(path)}?site=${encodeURIComponent(s.key)}&amp;view=mines">근거와 분쟁 기록 →</a>`;
        const item = (s) => {
            const a = s.assessment;
            return `<div class="rm-conflict-site"><b>${esc(s.name)} · ${esc(s.mineral)}</b>
                <span>${esc(a.actor)}</span>${s.facility ? '' : '<small>지역 기록 · 지도에 개별 광산 미등록</small>'}<p>${esc(a.text)}</p>
                <small>${esc(a.date)} 기준 · ${esc(a.kind)}</small> ${link(s)}</div>`;
        };
        const site = id ? country.sites.find((s) => s.facility === id)
            : country.sites.find((s) => s.key === new URLSearchParams(window.location.search).get('conflict'));
        if (id && !site) return '';
        const sites = country.sites.filter((s) => s !== site && s.assessment);
        return `<section class="rm-conflict">
            <a class="rm-link" href="${esc(path)}">정치 › 아프리카 · ${esc(country.name)} 분쟁 구도 →</a>
            ${site?.assessment ? item(site) : `<p>${esc(country.brief?.text || country.summary)}</p>`}
            ${!id && sites.length ? `<details data-country="${esc(iso)}"><summary>광산별 세력과 영향 · ${sites.length}곳</summary>
                ${sites.map(item).join('')}</details>` : ''}
        </section>`;
    };
    const homeTab = () => TAB_OF[ui.view] || (groupOf(ui.commodity) === 'energy' && !ui.plantType ? 'overview' : 'facilities');
    const countryHtml = (iso) => {
        const cov = coverage(iso);
        const shard = resolvedShards.get(iso);
        const head = `
            <div class="rm-head">
                <button type="button" class="ec-back" data-rm-back>← 세계</button>
                <h3>${esc(nameOf(iso))} <span class="ec-iso">${iso}</span></h3>
            </div>
            ${conflictLink(iso)}
            ${menuHtml()}`;
        // Power plants have their own files, so that tab does not wait for the facilities.
        if (shard === undefined && ['facilities', 'production', 'prospects'].includes(ui.tab) && (cov.status === 'ok' || related.has(iso))) {
            return `${head}<p class="ec-empty">시설 목록을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>`;
        }
        const list = facilitiesFor(iso);
        const drawn = list.filter(isDrawable);
        const noCoords = list.filter((f) => !isDrawable(f));
        const review = list.filter((f) => isReview(f) || f._via);
        const via = list.filter((f) => f._via);
        const own = list.filter((f) => !f._via);
        const facet = (key, by) => {
            const out = {};
            for (const f of list) if (passFilter(f, key)) for (const v of [].concat(by(f))) out[v] = (out[v] || 0) + 1;
            return out;
        };
        const byType = facet('type', (f) => f.facility_type);
        const byStatus = facet('status', (f) => f.status);
        const byStage = ui.tab === 'prospects' ? facet('stage', (f) => stages().get(f.id) || []) : {};
        const typeOwn = {};
        for (const f of own) typeOwn[f.facility_type] = (typeOwn[f.facility_type] || 0) + 1;
        const typeLine = Object.entries(typeOwn).sort((a, b) => b[1] - a[1]).map(([t, n]) => `${esc(typeKo(t))} <b>${n.toLocaleString('ko-KR')}</b>`).join(' · ');
        const refineries = ui.commodity === 'oil_gas' && !ui.allInCountry ? (index?.[iso]?.oil?.refinery_count || 0) : 0;
        const prospects = ui.tab === 'prospects';
        const facilityTab = ['facilities', 'production', 'prospects'].includes(ui.tab);
        const shown = list
            .filter((f) => passFilter(f))
            .sort((a, b) => (STATUS_ORDER.indexOf(a.status) - STATUS_ORDER.indexOf(b.status)) || a.name.localeCompare(b.name));
        const canGroup = !!G?.enabled(iso);
        const grouped = canGroup && ui.byRegion && !ui.region;
        const cap = capitals[iso];
        // Uranium has national output for countries whose mines have no usable point.
        const pointsOnly = ui.commodity === 'uranium_ore' && cov.status !== 'ok' && (summary?.[iso]?.uranium_ore?.status === 'ok' || X.hasDomestic(iso, 'uranium_ore'));
        const coverageLine = cov.status === 'ok' || ui.allInCountry
            ? ''
            : pointsOnly ? '<p class="rm-status"><b>우라늄</b>: 광산 좌표는 확보하지 못했습니다(0이 아님). 생산량은 국가 생산량 탭에 있습니다.</p>'
            : `<p class="rm-status rm-status-${cov.status}"><b>${esc(COMMODITY_KO[ui.commodity])}</b>: ${esc(COVERAGE_KO[cov.status] || cov.status)}</p>`;
        const refs = ui.commodity === 'oil_gas' ? [] : (summary?.[iso]?.[ui.commodity]?.facility_refs || []).filter((r) => !r.linked_id);
        return `
            ${head}
            ${tabsNow().length > 1 ? `<div class="rm-tabs rm-subtabs" role="tablist" aria-label="보기">
                ${tabsNow().map(([k, l]) => `<button type="button" role="tab" class="rm-tab${k === ui.tab ? ' is-on' : ''}" aria-selected="${k === ui.tab}" data-rm-tab="${k}">${l}</button>`).join('')}
            </div>` : ''}
            ${facilityTab ? coverageLine : ''}
            ${refineries && facilityTab ? `<p class="rm-small">정유소 ${refineries.toLocaleString('ko-KR')}곳은 정유·제련·제철 › 정유소에 있습니다.<button type="button" class="rm-link" data-rm-refineries>정유소 보기</button></p>` : ''}
            ${ui.tab === 'production' ? `
            ${X.nationalMonthlyHtml(manifest, iso, ui.commodity, ui.months)}
            ${nationalHtml(iso)}
            ${rigHtml(iso)}
            ${X.isEnergy(ui.commodity) ? X.compareHtml(manifest, iso, ui.commodity, rigCount, X.rigLabel(manifest, iso, ui.host?.isoLabel(iso)), ui.months) : ''}`
            : powerOn() ? `${sancHtml()}${W.countryHtml(iso, 'all', { limit: ui.listLimit })}`
            : ui.tab === 'potential' ? V.listHtml(ui.commodity, iso, nameOf, ui.listLimit)
            : ui.tab === 'overview' ? S.overviewHtml(iso, nameOf)
            : ui.tab === 'imports' ? S.importsHtml(iso, importSegNow(), nameOf)
            : ui.tab === 'pipes' ? P.countryHtml(iso, ui.commodity, { show: null, limit: ui.listLimit, nameOf })
            : ui.tab === 'exports' ? `${X.exportsHtml(iso, ui.commodity, segmentNow(), nameOf)}${X.portCargoListHtml(manifest, iso, ui.commodity)}`
            : `
            ${prospects ? `<p class="rm-small rm-dim">출처가 발견·개발·계획·휴지·보류로 적은 시설입니다. 한 시설이 두 단계에 들어갈 수 있어 단계별 수를 더하지 않습니다.</p>` : layerHtml(iso)}
            <section class="rm-sec">
                <h4>${prospects ? '개발 단계별 시설' : '시설'} <span class="rm-tag rm-tag-fac">개별 시설</span></h4>
                ${canGroup ? `<div class="rm-view" role="group" aria-label="시설 보기 방식">${[['', '시설 목록'], ['1', '지역별 묶음']].map(([v, l]) => `<button type="button" class="ec-filter${ui.byRegion === !!v ? ' is-on' : ''}" data-rm-byregion="${v}" aria-pressed="${ui.byRegion === !!v}">${l}</button>`).join('')}</div>` : ''}
                ${sancHtml()}
                <label class="rm-toggle"><input type="checkbox" data-rm-all ${ui.allInCountry ? 'checked' : ''}> 이 나라 전체 품목 시설 보기</label>
                ${!(ui.byRegion && G?.enabled(iso)) && R && (R.ready(iso) || !R.settled(iso)) ? `<label class="rm-toggle"><input type="checkbox" data-rm-provinces ${ui.showProvinces ? 'checked' : ''}> 도·주 경계 표시 <span class="rm-dim">가리키거나 누르면 이름과 시설 수</span></label>` : ''}
                ${!prospects && P.applies(ui.commodity) ? `<label class="rm-toggle"><input type="checkbox" data-rm-pipes ${ui.showPipes ? 'checked' : ''}> 파이프라인 함께 보기</label>` : ''}
                ${railApplies() ? `<label class="rm-toggle"><input type="checkbox" data-rm-rails ${ui.showRail ? 'checked' : ''}> 철도·트럭·강 운송 노선 보기 <span class="rm-dim">노선을 누르면 ${iso === 'RUS' ? '관련 기사' : '최대 주주와 관련 기사'}</span></label>${railOn() ? (T.ready(iso, railGoods()) ? `<details class="rm-refs" open><summary>운송 노선 목록</summary>${T.listHtml(iso, railGoods())}</details>` : '<p class="rm-small rm-dim">철도 노선을 불러오는 중…</p>') : ''}` : ''}
                ${!prospects && !railApplies() && T.applies(iso, null) ? '<p class="rm-small rm-dim">이 품목의 운송 노선은 없습니다. 위의 ‘이 나라 전체 품목 시설 보기’를 켜면 다른 품목의 노선이 나옵니다.</p>' : ''}
                ${prospects ? '' : `<label class="rm-toggle"><input type="checkbox" data-rm-ports ${X.portsFor(iso, ui.commodity).length ? (ui.showPorts ? 'checked' : '') : 'disabled'}> 수출 항만 표시 <span class="rm-dim">${X.portsFor(iso, ui.commodity).length ? `${X.portsFor(iso, ui.commodity).length}곳 · 누르면 가까운 시설` : X.portsReady() ? '이 나라 자료 미확보' : '불러오는 중'}</span></label>`}
                ${list.length ? `
                ${prospects ? '' : `<p class="rm-small rm-typeline">${typeLine}</p>
                <p class="rm-small">지도 표시 ${drawn.length.toLocaleString('ko-KR')}${noCoords.length ? ` · 좌표 없음 ${noCoords.length.toLocaleString('ko-KR')}` : ''}${via.length ? `<span class="rm-dim"> · 인접·공동 시설 ${via.length}곳 별도(소유국 기준 집계에는 없음)</span>` : ''}</p>`}
                ${noCoords.length && !prospects ? `<div class="rm-nocoords"><b>좌표 없는 시설 ${noCoords.length.toLocaleString('ko-KR')}곳</b> — 출처에 위치가 없어 시설 점을 찍지 않았습니다.${cap ? ` 지도에는 수도(${esc(cap.name)})에 회색 표시 하나로 모아 두었습니다. 실제 위치가 아닙니다.` : ''}
                    <button type="button" class="rm-link" data-rm-flag="__nocoords">목록 보기</button></div>` : ''}
                ${prospects ? chipRow('개발 단계', 'stage', ui.stageFilter, Object.keys(X.STAGE_KO).filter((k) => byStage[k] || ui.stageFilter === k).map((k) => [k, X.STAGE_KO[k], byStage[k] || 0])) : ''}
                ${chipRow('상태', 'status', ui.statusFilter, STATUS_ORDER.filter((k) => byStatus[k] || ui.statusFilter === k).map((k) => [k, STATUS_KO[k], byStatus[k] || 0]))}
                <div class="ec-filters rm-types" role="group" aria-label="시설 유형">
                    <span class="rm-chip-l">유형</span>
                    <button type="button" class="ec-filter${!ui.typeFilter && !ui.flagFilter ? ' is-on' : ''}" data-rm-type="">전체</button>
                    ${review.length ? `<button type="button" class="ec-filter rm-filter-review${ui.flagFilter === '__review' ? ' is-on' : ''}" data-rm-flag="__review">검토 필요·인접<span>${review.length}</span></button>` : ''}
                    ${noCoords.length ? `<button type="button" class="ec-filter${ui.flagFilter === '__nocoords' ? ' is-on' : ''}" data-rm-flag="__nocoords">좌표 없음<span>${noCoords.length}</span></button>` : ''}
                    ${Object.entries(byType).sort((a, b) => b[1] - a[1]).map(([t, n]) => `<button type="button" class="ec-filter${ui.typeFilter === t ? ' is-on' : ''}" data-rm-type="${t}"><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}<span>${n}</span></button>`).join('')}
                </div>
                ${regionsOn() && ui.region ? `<div class="rm-region-now"><button type="button" class="ec-back" data-rm-region="">← 지역 전체</button><b>${esc(G.label(iso, ui.region))}</b><span class="rm-count">${shown.length.toLocaleString('ko-KR')}곳</span></div>` : ''}
                ${shown.length ? '' : `<p class="rm-small rm-dim">${prospects && !ui.stageFilter && !ui.statusFilter && !ui.typeFilter ? '출처에 개발 단계로 기록된 시설이 없습니다(없다는 뜻이 아님).' : '조건에 맞는 시설이 없습니다.'}</p>`}
                ${grouped ? (G.ready(iso) ? `${G.listHtml(iso, regionGroups(), typeKo)}${via.length ? `<p class="rm-small rm-dim">인접·공동 시설 ${via.length}곳은 다른 나라 소유라 묶음에서 뺐습니다.</p>` : ''}` : '<p class="rm-small rm-dim">도·주 경계를 불러오는 중…</p>')
                    : `<ul class="rm-facs">${shown.slice(0, ui.listLimit).map(facilityRowHtml).join('')}</ul>`}
                ${!grouped && shown.length > ui.listLimit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${(shown.length - ui.listLimit).toLocaleString('ko-KR')}곳 남음)</button>` : ''}`
                : `<p class="rm-small rm-dim">${shard === null ? '시설 목록을 불러오지 못했습니다.' : '이 품목으로 표시할 시설이 없습니다.'}</p>`}
                ${refs.length && !prospects ? `<details class="rm-refs"><summary>USGS 연감 시설 목록 ${refs.length}건 (좌표 없음, 지도 미표시)</summary>
                    <ul>${refs.map((r) => `<li><b>${esc(r.name)}</b>${r.operator ? ` · ${esc(r.operator)}` : ''}${r.location_text ? ` · ${esc(r.location_text)}` : ''} <span class="rm-dim">${esc(r.status_raw || '')}</span></li>`).join('')}</ul></details>` : ''}
            </section>
            ${prospects ? `${refHtml(iso)}${X.projectsHtml(manifest, iso, ui.commodity)}${X.areasHtml(manifest, iso, ui.commodity)}` : ''}`}
            ${powerOn() ? '' : `<details class="rm-sources"><summary>출처·라이선스</summary>${citationHtml(ui.allInCountry ? Object.keys(manifest?.sources || {}).filter((k) => k !== 'world') : sourceKeysForCommodity(ui.commodity))}</details>`}`;
    };

    // ---- panel: facility detail ----------------------------------------
    const foundOwnerHtml = (o) => `${o.owners.map(([name, share]) => `${esc(name)}${share != null ? ` <b>${fmt(share)}%</b>` : ''}`).join('<br>')}
        ${o.owners.some(([, share]) => share == null) ? '<br><span class="rm-dim">지분율은 출처에서 확인하지 못함</span>' : ''}${o.note ? `<br><span class="rm-dim">${esc(o.note)}</span>` : ''}
        <br><span class="rm-dim">${esc(o.as_of)} 기준 · <a href="${esc(o.source.url)}" target="_blank" rel="noopener">${esc(o.source.publisher)}</a>${o.basis === 'search' ? ' · 원문 미확인' : ''}</span>`;
    const DETAIL_KO = {
        local_name: '현지명', subnational: '행정구역', district: '지구', locality: '지역', municipality: '기초단체',
        basin: '분지', blocks: '광구', production_type: '생산 유형', discovery_year: '발견 연도', fid_year: '투자결정 연도',
        start_year: '생산 시작', status_year: '상태 기준 연도', coalfield: '탄전', mine_type: '광산 형태', mining_method: '채굴 방식',
        coal_type: '탄종', coal_grade: '등급', opening_year: '개광 연도', closing_year: '폐광 연도', asset_type: '자산 유형',
        confidence: '출처 신뢰도', primary: '주 광종', secondary: '부 광종', other: '기타 광종', start_date: '가동 시작',
        retired_date: '폐쇄일', stop_date: '중단일', products: '생산품', equipment: '설비',
    };
    const detailValue = (v) => {
        if (v == null || v === '') return '';
        if (Array.isArray(v)) return v.slice(0, 12).map((x) => (typeof x === 'object' ? (x.name || x.id || '') : x)).filter(Boolean).join(', ');
        if (typeof v === 'object') return '';
        return String(v);
    };

    // GEM furnace list of a steel plant: counts by type and status, then each unit.
    const FURNACE_KO = { BF: '고로', DRI: '직접환원로', EAF: '전기로', BOF: '전로', IF: '유도로', OHF: '평로' };
    const UNIT_KO = {
        operating: '가동', 'operating pre-retirement': '가동(폐쇄 예정)', construction: '건설 중', announced: '발표', retired: '폐쇄',
        mothballed: '가동 중단', 'mothballed pre-retirement': '가동 중단(폐쇄 예정)', cancelled: '취소',
    };
    const unitsHtml = (f) => {
        const units = f.detail?.units || [];
        if (!units.length) return '';
        const by = new Map();
        for (const u of units) {
            const k = `${FURNACE_KO[u.type] || u.type} · ${UNIT_KO[u.status_raw] || u.status_raw || '상태 미상'}`;
            by.set(k, (by.get(k) || 0) + 1);
        }
        return `<h4>제철 설비 <span class="rm-tag rm-tag-fac">이 시설만</span></h4>
            ${[...by].map(([k, n]) => `<div class="rm-kv"><span>${esc(k)}</span><span>${n}기</span></div>`).join('')}
            <details class="rm-table"><summary>설비별 보기</summary><div class="rm-table-box"><table class="rm-metrics"><thead><tr><th>설비</th><th>상태(원문)</th><th>가동 시작</th></tr></thead><tbody>${units.map((u) => `<tr><td>${esc(FURNACE_KO[u.type] || u.type)}${u.name ? ` <span class="rm-dim">${esc(u.name)}</span>` : ''}</td><td>${esc(u.status_raw || '미상')}</td><td>${esc(u.start_date || '미상')}${u.retired_date ? ` <span class="rm-dim">(폐쇄 ${esc(u.retired_date)})</span>` : ''}</td></tr>`).join('')}</tbody></table></div></details>`;
    };

    // The refinery table repeats an owner per company path; without a share the
    // repeats say nothing more.
    const ownerRows = (owners) => {
        const seen = new Set();
        return owners.filter((o) => {
            if (o.share_pct != null) return true;
            const k = String(o.name).toLowerCase();
            return !seen.has(k) && seen.add(k);
        });
    };

    // Company reports often use a fiscal year. The year alone would read as a calendar year.
    const MONTH_NO = { January: 1, February: 2, March: 3, April: 4, May: 5, June: 6, July: 7, August: 8, September: 9, October: 10, November: 11, December: 12 };
    const periodHtml = (raw) => {
        const [a, b] = String(raw || '').split('-').map((x) => MONTH_NO[x.trim()]);
        if (!raw || (a === 1 && b === 12)) return '';
        return `<br><span class="rm-dim">${a && b ? `회계연도(${a}월~${b}월)` : esc(raw)}</span>`;
    };

    // Which cargo a facility's nearest-port list is about: the selected
    // commodity, or its own first one when all commodities are listed.
    const exportKey = (f) => (matchesCommodity(f) ? ui.commodity : f.commodities?.[0] || ui.commodity);

    const facilityHtml = (row) => {
        const f = wholeFacility(row);
        // Never show the short list record as if values were missing.
        if (!f) {
            if (f === undefined) loadFacility(row);
            return `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button></div>
                <div class="rm-detail"><h3>${esc(row.name)}</h3>${f === undefined
                    ? '<p class="ec-empty">시설 정보를 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>'
                    : `<p class="ec-empty">시설 정보를 불러오지 못했습니다. <button type="button" class="ec-filter" data-rm-fac="${esc(row.id)}">다시 시도</button></p>`}</div>`;
        }
        const series = X.facilitySeriesHtml(manifest, f, ui.months);
        const own = f.owners?.length ? null : foundOwners[f.id] || U.factOwner(f);
        const split = U.splitOf(f, resolvedShards.get(f.country_iso3));
        const geo = geoState(f);
        const src = Object.values(manifest?.sources || {}).find((s) => s.dataset === f.source?.dataset);
        const metrics = (f.metrics || []).slice().sort((a, b) => (b.year || 0) - (a.year || 0));
        const refinery = f.facility_type === 'oil_refinery';
        const st = stages().get(f.id) || [];
        const ownSrc = manifest?.sources?.[f.detail?.owner_source_key];
        const relOf = (s) => (s ? `${s.dataset}${s.release ? ` ${s.release}` : ''}` : '');
        const ownNote = relOf(ownSrc) || [f.source?.dataset, f.source?.release].filter(Boolean).join(' ');
        const opYear = f.detail?.operator_history?.find((h) => f.operator?.startsWith(h.operator))?.year;
        const metricTable = (list) => `<table class="rm-metrics"><thead><tr><th>연도</th><th>값</th><th>정의(출처 원문)</th></tr></thead><tbody>${list.map((m) => {
            const est = /estimat/i.test(m.basis || '');
            const rep = m.report_id && reports[m.report_id];
            const c = metricCommodity(m, f);
            return `<tr${est ? ' class="is-est"' : ''}><td>${m.year == null ? esc(m.reporting_period ?? '미상') : `${esc(m.year)}${periodHtml(m.reporting_period)}`}</td>
                <td class="rm-num">${fmt(m.value)} <em>${esc(m.unit)}</em>${est ? ' <span class="rm-est">추정</span>' : ''}${c ? `<br><span class="rm-dim">${esc(COMMODITY_KO[c] || c)}</span>` : ''}</td>
                <td>${m.kind === 'production' && split.has(`${m.year}|${m.value}`) ? `<span class="rm-warn">광산 ${split.get(`${m.year}|${m.value}`)}곳에 같은 값이 적혀 있어, 합계를 똑같이 나눈 값으로 보입니다. 이 광산만의 실적이 아닐 수 있습니다.</span><br>` : ''}${esc(m.basis)}${m.scope ? ` <span class="rm-dim">(${{ operator: '운영사 범위', project: '프로젝트 전체', mine: '광산 단위' }[m.scope] || esc(m.scope)})</span>` : ''}${rep ? ` · <a href="${esc(rep.urls?.[0] || '#')}" target="_blank" rel="noopener">${esc(rep.title)}</a>` : ''}${m.source_key ? ` <span class="rm-dim">[${esc(srcShort(m.source_key))}]</span>` : ''}</td></tr>`;
        }).join('')}</tbody></table>`;
        const section = (kind, title, none, note = '') => {
            const list = metrics.filter((m) => m.kind === kind);
            return `<h4>${title} <span class="rm-tag rm-tag-fac">이 시설만</span></h4>${list.length ? metricTable(list) + note : `<p class="rm-small rm-dim">${none}</p>`}`;
        };
        const details = Object.entries(f.detail || {})
            .map(([k, v]) => [k, detailValue(v)])
            .filter(([k, v]) => v && DETAIL_KO[k]);
        const reports = manifest?.production_reports || {};
        return `
            <div class="rm-head">
                <button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button>
            </div>
            <div class="rm-detail">
                <p class="rm-type"><span class="rm-dot" style="--c:rgb(${pointColor(f).join(',')})"></span>${esc(typeKo(f.facility_type))} · ${(f.commodities || []).map((c) => esc(COMMODITY_KO[c] || c)).join(', ')}</p>
                <h3>${esc(f.name)}</h3>
                ${conflictLink(f.country_iso3, f.id)}
                <div class="rm-kv"><span>상태</span><span>${f.update ? U.statusHtml(f.update) : esc(STATUS_KO[f.status] || f.status)}${f.status_raw && f.status_raw !== f.status ? ` <span class="rm-dim">(${esc(f.status_raw)})</span>` : ''}${f.phase_statuses?.length > 1 ? `<br><span class="rm-dim">단계별 원문: ${f.phase_statuses.map(esc).join(', ')}</span>` : ''}</span></div>
                ${st.length ? `<div class="rm-kv"><span>개발 단계</span><span>${st.map((s) => esc(X.STAGE_KO[s] || s)).join(', ')}</span></div>` : ''}
                <div class="rm-kv"><span>운영사</span><span>${f.operator ? `${esc(opYear ? f.operator.replace(` (USGS ${opYear})`, '') : f.operator)}${opYear ? ` <span class="rm-dim">${opYear}년 기준</span>` : ''}` : f.detail?.operator_review ? '<span class="rm-warn">출처 안에서 운영사가 엇갈려 확인 대기</span>' : own?.operator ? `${esc(own.operator)} <span class="rm-dim">아래 소유주 출처 기준</span>` : U.wellOperatorsHtml(f) || '<span class="rm-dim">출처에 없음</span>'}</span></div>
                <div class="rm-kv"><span>소유주</span><span>${f.owners?.length ? `${ownerRows(f.owners).map((o) => `${esc(o.name)} ${o.share_pct != null ? `<b>${fmt(o.share_pct)}%</b>` : '<span class="rm-dim">지분율 미공개</span>'}`).join('<br>')}<br><span class="rm-dim">${esc(ownNote)} 자료 기준${refinery ? ' · 소유 기준일 미표기' : ''}</span>` : own ? foundOwnerHtml(own) : `<span class="rm-dim">확보하지 못함${U.triedKo(f, 'owners')}</span>`}</span></div>
                ${f.detail?.parents_raw ? `<div class="rm-kv"><span>모회사</span><span>${esc(f.detail.parents_raw)}<br><span class="rm-dim">${esc(f.source?.release || '')} 자료 기준</span></span></div>` : ''}
                ${f._via ? `<div class="rm-kv"><span>소유국</span><span>${esc(nameOf(f._via.owner))} <span class="rm-dim">— ${esc(nameOf(ui.iso))}과(와) ${esc(REASON_KO[f._via.relation] || '')}</span></span></div>` : ''}
                <div class="rm-kv"><span>위치</span><span>${isDrawable(f)
                    ? `${fmt(f.location.lat)}, ${fmt(f.location.lon)} · ${f.location.accuracy === 'exact' ? '정확' : f.location.accuracy === 'approximate' ? '근사(대표점)' : '정확도 미상'}${f.location.setting === 'offshore' ? ' · 해상' : ''}${LOCATION_SOURCE_KO[f.detail?.location_source_key] ? `<br><span class="rm-dim">${LOCATION_SOURCE_KO[f.detail.location_source_key]} ${esc(f.detail.location_name)} 위치. ${esc(f.source?.dataset)} 좌표 ${fmt(f.detail.location_raw.lat)}, ${fmt(f.detail.location_raw.lon)}는 다른 곳이라 쓰지 않았습니다.</span>` : ''}${f.detail?.setting_raw ? `<br><span class="rm-dim">${esc(f.source?.dataset)}에는 ${f.detail.setting_raw === 'onshore' ? '육상' : '해상'}으로 적혀 있으나 영국 NSTA 자료(${esc(f.detail.setting_basis)})에 따라 바로잡았습니다.</span>` : ''}`
                    : `<span class="rm-warn">${esc(GEO_KO[geo])}</span>`}</span></div>
                ${geo === 'mismatch' ? `<div class="rm-kv"><span>검토 필요</span><span class="rm-review-t">${esc(REASON_KO[auditById.get(f.id)?.reason] || '')}${auditById.get(f.id)?.map_id ? ` · 관련국 ${esc(nameOf(auditById.get(f.id).map_id))}` : ''}<br><span class="rm-dim">좌표는 출처 원값입니다. 사람 검토 전까지 주황 테두리로 표시합니다.</span></span></div>` : ''}
                ${geo === 'near_border' || geo === 'offshore_ok' ? `<div class="rm-kv"><span>좌표 검사</span><span>${esc(GEO_KO[geo])}</span></div>` : ''}
                ${f.shared_with?.length ? `<div class="rm-kv"><span>공동 지역</span><span>${f.shared_with.map((x) => esc(nameOf(x))).join(', ')}</span></div>` : ''}
                ${f.detail?.projects?.length ? `<div class="rm-kv"><span>소속 프로젝트</span><span>${f.detail.projects.map((p) => esc(p.name)).join('<br>')}</span></div>` : ''}
                ${details.map(([k, v]) => `<div class="rm-kv"><span>${DETAIL_KO[k]}</span><span>${esc(v)}</span></div>`).join('')}
                ${f.update ? U.facilityHtml(f.update) : ''}
                ${U.factsHtml(f)}
                ${CC?.siteHtml(f.id) || ''}
                ${EP && f.facility_type === 'oil_gas_field' ? EP.fieldHtml(f.id, [f.location?.lon, f.location?.lat]) : ''}
                ${Z.siteHtml(f.id)}
                ${F.policyHtml(f.country_iso3, f.commodities || [], nameOf)}
                ${refinery || metrics.some((m) => m.kind === 'capacity') ? section('capacity', refinery ? '원유 처리용량' : '생산 용량', '처리용량을 확보하지 못했습니다(0이 아님).', `<p class="rm-small rm-dim">설비 용량이며 실제 생산량이나 처리량이 아닙니다.${refinery ? ' 표시 연도의 값에 이전 연도 자료가 쓰였을 수 있습니다.' : ''}${metrics.some((m) => m.kind === 'capacity' && Number(m.value) === 0) ? ' 0은 출처가 적은 값이며 자료 미확보가 아닙니다.' : ''}</p>`) : ''}
                ${refinery ? '' : section('production', '생산량', series ? '연간 값은 없고, 아래에 기간별 생산량이 있습니다.' : U.hasOutput(f) ? '이 목록의 출처에는 없습니다. 위의 최근 실적을 보세요.' : `이 시설의 생산량을 확보하지 못했습니다(0이 아님).${U.triedKo(f, 'production')}`)}
                ${refinery ? '' : section('reserves', '매장량·자원량', U.hasStock(f) ? '이 목록의 출처에는 없습니다. 위의 회사 보고 값을 보세요.' : `이 시설의 매장량을 확보하지 못했습니다(0이 아님).${U.triedKo(f, 'reserves')}`)}
                ${metrics.length ? '<p class="rm-small rm-dim">값과 단위는 출처 원문 그대로입니다. 정의가 다른 값은 더하지 않습니다.</p>' : ''}
                ${unitsHtml(f)}
                ${series}
                ${X.registryHtml(manifest, f)}
                ${X.nearestPortsHtml(f, exportKey(f), nameOf)}
                ${X.historyHtml(manifest, f)}
                <p class="rm-small rm-src">출처: ${src?.url ? `<a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(f.source?.dataset)}</a>` : esc(f.source?.dataset || '')} · ${esc(f.source?.release || '')} · ${esc(f.source?.license || '')}
                    ${src?.citation ? `<br><span class="rm-dim">${esc(src.citation)}</span>` : ''}<br><span class="rm-dim">ID ${esc(f.id)}</span></p>
            </div>`;
    };

    // ---- legend ---------------------------------------------------------
    const renderLegend = () => {
        const el = ui.legend;
        if (!el) return;
        if (atlas()) {
            el.innerHTML = `<div class="rm-leg">${atlas().legend()}</div>`;
            el.classList.remove('hidden');
            return;
        }
        if (sancOn()) {
            el.innerHTML = `<div class="rm-leg">${Z.legendHtml()}<span><i class="rm-dot" style="--c:rgb(100,116,139)"></i>그 밖의 시설</span>${pipesOn() ? P.legendHtml(ui.commodity) : ''}</div>`;
            el.classList.remove('hidden');
            return;
        }
        if (powerOn()) {
            el.innerHTML = W.legendHtml(ui.iso, 'all');
        } else if (importsOn()) {
            el.innerHTML = S.legendHtml(`${S.SEG[importSegNow()] || ''} 수입 중 비중`);
        } else if (ui.view === 'risk') {
            el.innerHTML = ui.iso ? '' : S.legendHtml(`${S.SEG[ui.riskSeg]} 수입 중 영향받는 비중`).replace(/<\/div>\s*$/, '<span><i class="rm-dot rm-dot-port"></i>해협(빨강 = 통항 감소)</span><span><i class="rm-sw" style="background:rgb(251,146,60)"></i>영향받는 항로(추정)</span></div>');
        } else if (ui.view === 'potential') {
            el.innerHTML = V.legendHtml(ui.commodity);
            if (EP && ui.zoneId && oilGasZone()) el.innerHTML = el.innerHTML.replace(/<\/div>\s*$/, `${EP.zoneLegend}</div>`);
        } else if (ui.view === 'pipes') {
            el.innerHTML = `<div class="rm-leg">${P.legendHtml(ui.commodity)}</div>`;
        } else if (ui.view === 'weather') {
            el.innerHTML = `<div class="rm-leg"><span class="rm-wx-key">현재 접안 ${X.wxLegend()}</span></div>`;
        } else if (ui.view === 'container') {
            el.innerHTML = C.ready() ? C.legendHtml() : '';
        } else if (ui.view === 'ports') {
            el.innerHTML = `<div class="rm-leg"><span><i class="rm-dot rm-dot-port"></i>${S.SEG[ui.riskSeg]} 선적 항만(크기 = 추정 선적량)</span><span><i class="rm-sw rm-sw-lane"></i>항로(추정, 굵기 = 물량)</span>${X.wxEnabled(ui.riskSeg) ? `<span class="rm-wx-key">접안 기상 ${X.wxLegend()}</span>` : ''}</div>`;
        } else if (ui.view === 'power') {
            el.innerHTML = `<div class="rm-leg"><b>화력발전 가동 설비 용량</b>${['~1', '1~5', '5~20', '20~100', '100+'].map((l, i) => `<span><i class="rm-sw" style="background:rgba(${(SEQ[i] || SEQ[SEQ.length - 1]).slice(0, 3).join(',')},.9)"></i>${l} GW</span>`).join('')}${D.ready('power') ? `<b class="rm-leg-b">발전소(크기 = 설비 용량)</b>${D.fuelLegend()}` : ''}</div>`;
        } else if (ui.iso) {
            const present = new Set(facilitiesFor(ui.iso).map((f) => f.facility_type));
            el.innerHTML = `<div class="rm-leg">
                ${regionsOnly() ? G.legendHtml() : ''}${[...present].map((t) => `<span><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}</span>`).join('')}${ui.commodity !== 'gas' && facilitiesFor(ui.iso).some(gasOnly) ? `<span><i class="rm-dot" style="--c:rgb(${GAS.join(',')})"></i>가스전(가스만)</span>` : ''}
                <span><i class="rm-dot rm-dot-hollow"></i>속 빈 점 = 근사·정확도 미상 위치</span>
                ${[...new Set(activeWellSets().filter((s) => zoomNow() >= X.wellZoom(s) && X.wellsReady(s)).flatMap((s) => (s.cls ? [s.cls] : ['live', 'other'])))].map((c) => `<span><i class="rm-dot rm-dot-well" style="--c:rgb(${X.WELL_CLASS[c].color.join(',')})"></i>시추공: ${X.WELL_CLASS[c].ko}</span>`).join('')}
                ${provincesOn() && R.ready(ui.iso) ? '<span><i class="rm-sw rm-sw-province"></i>도·주 경계</span>' : ''}
                ${pipesOn() ? P.legendHtml(ui.commodity) : ''}
                ${railOn() ? T.legendHtml(ui.iso, railGoods()) : ''}
                ${ui.showPorts && X.portsFor(ui.iso, ui.commodity).length ? `<span><i class="rm-dot rm-dot-port"></i>${X.segmentsFor(ui.iso, ui.commodity).length ? '선적 항만(크기 = 추정 선적량)' : '수출 항만(크기 = 항만 전체 수출)'}</span>` : ''}
                ${ui.tab === 'exports' && X.lanesFor(ui.iso, segmentNow()).length ? '<span><i class="rm-sw rm-sw-lane"></i>항로(추정, 굵기 = 물량)</span>' : ''}
                ${ui.showAreas && X.isEnergy(ui.commodity) && X.areasFor(manifest, ui.iso).some((x) => x.geometry) ? '<span><i class="rm-sw rm-sw-area"></i>공동개발·입찰 구역(참고용 경계)</span>' : ''}
                ${ui.showRefs && ui.tab === 'prospects' && X.refPoints(manifest, ui.iso, ui.commodity).length ? '<span><i class="rm-dot rm-dot-hollow"></i>흰 빈 원 = 광상·탐사 지점</span>' : ''}
                ${facilitiesFor(ui.iso).some(isReview) ? '<span><i class="rm-dot rm-dot-review"></i>주황 테두리 = 검토 필요</span>' : ''}
                ${facilitiesFor(ui.iso).some((f) => !isDrawable(f)) && capitals[ui.iso] ? '<span><i class="rm-dot rm-dot-nocoords"></i>회색 큰 점 = 좌표 없는 시설(수도에 임시 표시)</span>' : ''}</div>`;
        } else {
            el.innerHTML = `<div class="rm-leg"><b>${ui.commodity === 'oil_gas' ? '유전·가스전' : `${esc(COMMODITY_KO[ui.commodity])} ${ui.worldType ? esc(typeKo(ui.worldType)) : '시설'}`} 수</b>
                ${BINS.map((b, i) => `<span><i class="rm-sw" style="background:rgba(${SEQ[i].slice(0, 3).join(',')},.9)"></i>${b}${BINS[i + 1] ? `–${BINS[i + 1] - 1}` : '+'}</span>`).join('')}
                <span><i class="rm-sw" style="background:rgba(${NONE_FILL.slice(0, 3).join(',')},.8)"></i>기록된 시설 없음</span>
                <span><i class="rm-sw rm-sw-empty"></i>자료 미확보</span>${pipesOn() ? P.legendHtml(ui.commodity) : ''}
                ${D.ready(ui.commodity) ? D.typesOn().map((t) => `<span><i class="rm-dot" style="--c:rgb(${typeColor(t).join(',')})"></i>${esc(typeKo(t))}</span>`).join('') : ''}</div>`;
        }
        if (Z.on() && (powerOn() || ['facilities', 'power'].includes(ui.view)) && !(ui.iso && !['facilities', 'prospects', 'power'].includes(ui.tab))) el.innerHTML = el.innerHTML.replace('<div class="rm-leg">', `<div class="rm-leg">${Z.legendHtml()}`);
        el.classList.remove('hidden');
    };

    // ---- render ---------------------------------------------------------
    const renderPanel = () => {
        if (!ui.panel) return;
        const scroll = ui.panel.scrollTop;
        let html;
        X.resetCharts();
        const well = ui.iso && ui.wellId ? findWell() : null;
        const port = ui.iso && ui.portId ? X.findPort(ui.portId) : null;
        const pipe = ui.pipeKey ? P.find(ui.pipeKey) : null;
        const rail = railOn() && ui.railKey ? T.find(ui.railKey) : null;
        const zone = ui.view === 'potential' && ui.zoneId ? V.find(ui.commodity, ui.zoneId) : null;
        if (atlas()) {
            html = `${menuHtml()}${atlas().panel()}${CC.menuHtml()}`;
        } else if (zone) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${ui.iso ? esc(nameOf(ui.iso)) : '세계'} 목록</button></div>${EP && oilGasZone() ? V.detailHtml(zone, ui.commodity, nameOf).replace('<p class="rm-small rm-dim">출처 ', (x) => EP.zoneHtml(zone) + x) : V.detailHtml(zone, ui.commodity, nameOf)}`;
        } else if (rail) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button></div>${T.detailHtml(rail)}`;
        } else if (pipe) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${ui.iso ? esc(nameOf(ui.iso)) : '세계'} 목록</button></div>${P.detailHtml(pipe, nameOf)}`;
        } else if (powerOn() && ui.powerId && W.find(ui.iso, ui.powerId)) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button></div>${W.detailHtml(W.find(ui.iso, ui.powerId), nameOf, (p, fuels) => `${CC?.siteHtml(p.id) || ''}${Z.siteHtml(p.id)}${F.policyHtml(ui.iso, fuels, nameOf)}`)}`;
        } else if (port) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button></div>${X.portHtml(port, (resolvedShards.get(ui.iso) || []).filter((f) => ui.allInCountry || matchesCommodity(f)), ui.commodity, segmentNow(), nameOf)}${X.portCargoHtml(manifest, port)}`;
        } else if (well) {
            html = `<div class="rm-head"><button type="button" class="ec-back" data-rm-close>← ${esc(nameOf(ui.iso))} 목록</button></div>${X.wellHtml(well[0], well[1], ui.months)}`;
        } else if (ui.iso && ui.facilityId) {
            const f = findFacility(ui.facilityId);
            html = f ? facilityHtml(f) : countryHtml(ui.iso);
        } else if (ui.iso) {
            html = countryHtml(ui.iso);
        } else {
            html = worldHtml();
        }
        const expanded = ui.panel.querySelector('.rm-conflict details[open]');
        ui.panel.innerHTML = html;
        if (expanded && expanded.dataset.country === ui.iso) ui.panel.querySelector('.rm-conflict details')?.setAttribute('open', '');
        if (ui.view === 'weather' && !ui.portId) applyPortFilter(ui.panel);
        A.paint();
        ui.panel.scrollTop = ui.keepScroll ? scroll : 0;
        ui.keepScroll = false;
    };

    /** What the right pane should be about: the place, commodity and site on the left. */
    const articlesView = () => {
        const kind = ui.view === 'power' || powerOn() ? 'power' : ui.view === 'ports' ? 'port' : null;
        const id = ui.iso ? ui.facilityId || ui.powerId || ui.portId : null;
        // No article is tagged to container ports: better empty than the coal news of ui.commodity.
        if (ui.view === 'container') return { iso: null, key: 'container', kind: null, who: '세계', what: '컨테이너 항만', site: null, nameOf };
        return { iso: ui.iso, key: ui.commodity, kind, who: ui.iso ? nameOf(ui.iso) : '세계', what: kind === 'power' ? '발전소' : COMMODITY_KO[ui.commodity], site: id, nameOf };
    };
    const redraw = () => {
        renderPanel();
        ui.host?.updateLayers(layers()); // before the legend, which names what the map drew
        renderLegend();
    };

    const flyToCountry = (iso) => {
        const pts = (resolvedShards.get(iso) || []).filter(isMappable);
        // Fit the country (and its own mapped facilities); related fields of
        // a neighbour stay in view only if they are close. Offshore zones the
        // country is a party to are part of the view (Korea-Japan JDZ).
        const zones = X.isEnergy(ui.commodity) ? X.areasFor(manifest, iso).filter((a) => a.geometry) : [];
        for (const a of zones) for (const [lon, lat] of a.geometry.coordinates.flat(a.geometry.type === 'MultiPolygon' ? 2 : 1)) pts.push({ location: { lon, lat } });
        const b = boundsOf(featureByIso(iso), pts.length ? pts : null);
        if (b) ui.host.fitBounds(b);
    };

    /** Fetch the extra files a country needs, then repaint if still there. */
    const loadCountryDetail = (iso) => {
        if (!X.portsReady()) X.loadPorts().then(() => { if (ui.host.isActive() && ui.iso === iso) { ui.keepScroll = true; redraw(); } });
        const paths = X.pathsFor(manifest, iso, ui.commodity);
        if (paths.every((p) => X.peek(p))) return;
        X.loadAll(paths).then(() => {
            if (!ui.host.isActive() || ui.iso !== iso) return;
            ui.keepScroll = true;
            redraw();
            if (X.isEnergy(ui.commodity) && X.areasFor(manifest, iso).some((a) => a.geometry) && !ui.facilityId) flyToCountry(iso);
        });
    };

    /** Export tab: fetch trade files, then fit the lanes and the country. */
    const openExports = () => {
        const iso = ui.iso;
        const key = ui.commodity;
        X.loadTrade(iso, key).then(() => {
            if (!ui.host.isActive() || ui.iso !== iso || ui.commodity !== key || ui.tab !== 'exports') return;
            redraw();
            fitExports();
        });
    };
    const fitExports = () => {
        const pts = (ui.portId ? X.portLanes(openPort()) : X.lanesFor(ui.iso, segmentNow(), null)).flatMap((l) => l.path);
        if (!pts.length) { flyToCountry(ui.iso); return; }
        const xs = pts.map((p) => p[0]);
        const ys = pts.map((p) => p[1]);
        ui.host.fitBounds([[Math.min(...xs), Math.max(-60, Math.min(...ys) - 3)], [Math.max(...xs), Math.min(75, Math.max(...ys) + 3)]]);
    };
    const selectPort = (id) => {
        const p = X.findPort(id);
        if (!p) return;
        ui.facilityId = null;
        ui.wellId = null;
        ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
        ui.portId = id;
        readPortFiles();
        redraw();
        // A loading port is about where its cargo goes: show the lanes, not the quay.
        if (X.portLanes(p).length) fitExports();
        else ui.host.panTo(p.coordinates[0], p.coordinates[1], Math.max(zoomNow(), 4.5));
    };

    const selectPipe = (key) => {
        const r = P.find(key);
        if (!r) return;
        leaveStudy();
        ui.facilityId = null;
        ui.wellId = null;
        ui.portId = null;
        ui.pipeKey = key;
        if (ui.iso && ui.tab !== 'pipes') { ui.view = 'pipes'; ui.tab = 'pipes'; }
        redraw();
        ui.host.fitBounds(P.bounds(r));
    };
    const selectRail = (key) => {
        const r = T.find(key);
        if (!r) return;
        ui.facilityId = null;
        ui.portId = null;
        ui.railKey = key;
        redraw();
        ui.host.fitBounds(T.bounds(r));
    };
    const openPipes = () => {
        const iso = ui.iso;
        P.loadCountry(iso).then(() => {
            if (!ui.host.isActive() || ui.iso !== iso || ui.tab !== 'pipes' || ui.pipeKey) return;
            ui.keepScroll = true;
            redraw();
        });
    };

    const openPower = () => {
        const iso = ui.iso;
        W.loadCountry(iso).then(() => {
            if (!ui.host.isActive() || ui.iso !== iso || ui.tab !== 'power') return;
            ui.keepScroll = true;
            redraw();
        });
    };
    const selectPower = (id) => {
        leaveStudy();
        const p = W.find(ui.iso, id);
        if (!p) return;
        ui.facilityId = null;
        ui.wellId = null;
        ui.portId = null;
        ui.powerId = id;
        redraw();
        ui.host.panTo(p.lon, p.lat);
    };

    /** Well shards are fetched only for a ticked list that is in zoom range. */
    let wellGate = '';
    const syncWells = () => {
        if (!ui.host?.isActive() || !ui.iso) return;
        const z = zoomNow();
        const on = activeWellSets();
        const gate = [ui.iso, z >= 5, ...on.map((s) => `${s.key}:${z >= X.wellZoom(s)}`)].join('|');
        const want = on.filter((s) => z >= X.wellZoom(s) && !X.wellsReady(s));
        const iso = ui.iso;
        for (const s of want) {
            if (s.paths.some((p) => X.peek(p) === null)) continue;
            if (loadingSets.has(`${iso}|${s.key}`)) continue;
            loadingSets.add(`${iso}|${s.key}`);
            X.loadAll(s.paths).then(() => {
                loadingSets.delete(`${iso}|${s.key}`);
                if (!ui.host.isActive() || ui.iso !== iso) return;
                ui.keepScroll = true;
                redraw();
            });
        }
        if (gate !== wellGate) {
            wellGate = gate;
            ui.keepScroll = true;
            redraw();
        }
    };
    const loadingSets = new Set();

    // Opening anything else (a menu, a country, a site from the news pane) leaves the study map.
    const leaveStudy = () => { study?.toggle(false); fields?.toggle(false); links?.toggle(false); };
    const openAtlas = (which) => {
        leaveStudy();
        // These maps are of the world and of oil and gas, whatever was open before.
        Object.assign(ui, { commodity: 'oil_gas', view: 'facilities', plantType: null, worldType: null, iso: null, facilityId: null, wellId: null, portId: null, pipeKey: null, powerId: null, zoneId: null, railKey: null });
        which.toggle(true);
        redraw();
        ui.host.fitBounds(which.bounds());
    };
    const openLinks = async (button) => {
        try { if (!links.ready()) await links.load(); } catch (e) { console.error('[CO2 links]', e); button.textContent = '불러오지 못했습니다. 다시 누르세요'; return; }
        if (ui.host.isActive()) openAtlas(links);
    };
    const openFields = async (button, iso = button.dataset.fieldOpen || 'NOR', stage = fields.active() && fields.stage() === 'discovered' ? 'discovered' : null) => {
        if (!fields.ready(iso)) {
            const [rows, register] = await Promise.all([loadShard(iso), fields.load(iso)]);
            if (!ui.host.isActive()) return;
            if (!Array.isArray(rows)) { button.textContent = '불러오지 못했습니다. 다시 누르세요'; return; }
            fields.install(rows, CC.areas(), register, iso);
        }
        fields.open(iso);
        if (stage) fields.setStage(stage);
        openAtlas(fields);
    };
    /** The E&P steps: assessed areas, wells, discoveries, production. */
    const openStep = async (step, button) => {
        await loadStudy();
        if (!CC?.ready() || !ui.host.isActive()) return;
        if (step === 2) { study.focus('ALL', 'ep'); openAtlas(study); return; }
        if (step > 2) { openFields(button, fields.country(), step === 3 ? 'discovered' : 'operating'); return; }
        ui.iso = null;
        setCommodity('oil', { view: 'potential' });
        ui.host.resetView();
    };
    const openCcus = async (part, button) => {
        await loadStudy();
        if (!CC?.ready() || !ui.host.isActive()) return;
        if (part === 'joined') { links.unpick(); links.setKind('all'); openLinks(button); return; }
        study.focusUse(part);
        openAtlas(study);
    };
    const selectCountry = async (iso) => {
        leaveStudy();
        if (iso && ui.view === 'container') ui.view = 'facilities'; // container ports have no country page
        ui.iso = iso || null;
        ui.facilityId = null;
        ui.wellId = null;
        ui.portId = null;
        ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
        ui.segment = null;
        ui.importSeg = null;
        ui.wellSets.clear();
        ui.showRefs = true;
        ui.tab = homeTab();
        W.reset();
        // A type picked on the world map carries into the country.
        const carry = ui.worldType;
        resetFilters();
        if (iso && carry) ui.typeFilter = carry;
        if (!iso) {
            redraw();
            openTab();
            showWorld();
            return;
        }
        redraw();
        openTab();
        // Shards exist only for countries with at least one 'ok' commodity
        // (Lebanon, Singapore have index rows but no facilities at all).
        const hasShard = Object.values(index?.[iso] || {}).some((e) => e?.status === 'ok');
        const rel = related.get(iso) || [];
        loadCountryDetail(iso);
        if (!hasShard && !rel.length) {
            resolvedShards.set(iso, []);
            if (!rigCount) loadRigCount().then(() => { if (ui.host.isActive() && ui.iso === iso) { ui.keepScroll = true; redraw(); } });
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

    /** Open one province from the grouped list or the map; null goes back to all of them. */
    const selectRegion = (code) => {
        ui.region = code || null;
        ui.facilityId = null;
        ui.host.hideTooltip();
        ui.listLimit = PAGE;
        redraw();
        // Fit the facilities, not the outline: Chukotka's crosses the 180th meridian.
        const pts = code ? facilitiesFor(ui.iso).filter(isDrawable).filter((f) => passFilter(f)) : [];
        if (!pts.length) { flyToCountry(ui.iso); return; }
        const xs = pts.map((f) => f.location.lon);
        const ys = pts.map((f) => f.location.lat);
        ui.host.fitBounds([[Math.min(...xs) - 0.6, Math.min(...ys) - 0.4], [Math.max(...xs) + 0.6, Math.max(...ys) + 0.4]]);
    };

    const selectFacility = (id) => {
        leaveStudy();
        ui.facilityId = id || null;
        ui.portId = null;
        ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
        ui.wellId = null;
        const f = id ? findFacility(id) : null;
        if (f && wholeFacility(f) === null) loadFacility(f); // retry after a failure
        renderPanel();
        renderLegend();
        ui.host.updateLayers(layers());
        if (id) {
            if (f && isDrawable(f)) ui.host.panTo(f.location.lon, f.location.lat);
        }
    };

    /** The whole map, or the part of it the potential areas on screen lie in. */
    const showWorld = () => {
        const b = ui.view === 'potential' && V.ready(ui.commodity) ? V.extent(ui.commodity) : null;
        if (b) ui.host.fitBounds(b); else ui.host.resetView();
    };
    /** After a pick in 유망 지역: move once its files are in, unless the user has moved on. */
    const framePotential = () => {
        const c = ui.commodity;
        const g = V.group(c);
        V.load(c).then(() => {
            if (ui.host.isActive() && ui.view === 'potential' && ui.commodity === c && !ui.iso && !ui.zoneId && !(g && g !== V.group(c))) showWorld();
        });
    };

    const setCommodity = (key, { view = 'facilities', type = null } = {}) => {
        leaveStudy();
        const leaving = ui.view === 'potential' && view !== 'potential' && !ui.iso;
        const zoomedIn = regionsOn() && ui.region;
        const moved = ui.view !== view || ui.plantType !== type;
        ui.commodity = key;
        ui.view = view;
        ui.plantType = type;
        ui.importSeg = null;
        ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
        if (moved || !tabsNow().some(([k]) => k === ui.tab)) ui.tab = homeTab();
        W.reset();
        ui.facilityId = null;
        ui.portId = null;
        ui.segment = null;
        ui.wellId = null;
        ui.worldType = type;
        ui.wellSets.clear();
        ui.showRefs = true;
        resetFilters();
        if (type && ui.iso) ui.typeFilter = type;
        try { if (key !== 'potash' && !['weather', 'container'].includes(view)) localStorage.setItem('rm.commodity', key); } catch (_) { /* private mode */ }
        redraw();
        if (zoomedIn) flyToCountry(ui.iso);
        if (ui.iso) loadCountryDetail(ui.iso);
        openTab();
        if (view === 'potential' && !ui.iso) framePotential();
        else if (leaving) ui.host.resetView();
    };

    const selectZone = (id) => {
        const f = V.find(ui.commodity, id);
        if (!f) return;
        ui.zoneId = id;
        if (oilGasZone() && !D.ready('oil_gas')) D.load('oil_gas').then(() => { if (ui.host.isActive() && ui.zoneId === id) { ui.keepScroll = true; redraw(); } });
        redraw();
        ui.host.fitBounds(V.bounds(f));
    };
    /** Files the current view or tab needs beyond the facilities. */
    const openTab = () => {
        const again = () => { if (ui.host.isActive()) { ui.viewReady = (ui.viewReady || 0) + 1; ui.keepScroll = true; redraw(); } };
        if (ui.view === 'potential' && !V.ready(ui.commodity)) V.load(ui.commodity).then(again);
        if (!ui.iso) {
            if (ui.view === 'weather' && !X.peek('port_weather_v1.json')) X.load('port_weather_v1.json').then(again);
            if (ui.view === 'container' && !C.ready()) C.load().then(again);
            if (['ports', 'risk'].includes(ui.view) && !X.portsReady()) X.loadPorts().then(again);
            if (ui.view === 'power' && !(W.worldReady() && D.ready('power'))) Promise.all([W.loadIndex(), D.load('power')]).then(again);
            if (ui.view === 'risk' && !S.ready()) S.load().then(again);
            if (ui.view === 'facilities' && !D.ready(ui.commodity)) D.load(ui.commodity).then(again);
            return;
        }
        if (ui.tab === 'exports') openExports();
        if (ui.tab === 'pipes') openPipes();
        if (ui.tab === 'power') openPower();
        if (['overview', 'imports'].includes(ui.tab) && !S.ready()) S.load().then(again);
    };

    // ---- events ---------------------------------------------------------
    const onPanelClick = (e) => {
        const t = e.target.closest('button, a');
        if (!t || t.tagName === 'A') return;
        if (t.dataset.rmWday !== undefined) {
            const day = Number(t.dataset.rmWday);
            const report = t.closest('.rm-brief')?.parentElement;
            const target = day === 0 ? report?.querySelector('[data-rm-hourly]') :
                report?.querySelector('[data-rm-forecast-day="'+day+'"]')?.closest('details');
            if (target) {
                target.open = true;
                target.querySelector('summary').focus({preventScroll:true});
                target.scrollIntoView({block:'center'});
            }
            return;
        }
        if (t.dataset.rmPortFilter) {
            const filter = t.dataset.rmPortFilter;
            if (filter === 'reset') {
                portFilter.term = '';
                ui.panel.querySelector('[data-rm-port-search]').focus();
            }
            portFilter.mode = filter === 'reset' ? 'all' : filter;
            applyPortFilter(ui.panel);
            return;
        }
        if (t.hasAttribute('data-area-open')) {
            if (t.dataset.areaOpen) study.focus(t.dataset.areaOpen, 'ep');
            else study.focus('USA', 'all', 'epa-1013810');
            openAtlas(study);
            return;
        }
        if (t.dataset.epStep) { openStep(Number(t.dataset.epStep), t); return; }
        if (t.dataset.ccusOpen) { openCcus(t.dataset.ccusOpen, t); return; }
        if (t.dataset.epSite) { setCommodity('oil_gas'); openWorldPoint([t.dataset.epSite, '', t.dataset.epIso]); return; }
        if (t.dataset.epAround) {
            const again = () => { if (ui.host.isActive()) { ui.keepScroll = true; renderPanel(); } };
            EP.findZones(t.dataset.epAround, ...t.dataset.epPos.split(',').map(Number)).then(again);
            again();
            return;
        }
        if (t.dataset.epZone) {
            const { epZone, epFuel } = t.dataset;
            V.choose(epFuel, 'est');
            ui.iso = null;
            setCommodity(epFuel, { view: 'potential' });
            V.load(epFuel).then(() => { if (ui.host.isActive() && ui.view === 'potential') selectZone(epZone); });
            return;
        }
        if (t.dataset.areaUse) { study.setUse(t.dataset.areaUse); redraw(); ui.host.fitBounds(study.bounds()); return; }
        if (t.hasAttribute('data-link-open')) { openLinks(t); return; }
        if (t.dataset.linkKind) { links.setKind(t.dataset.linkKind); redraw(); ui.host.fitBounds(links.bounds()); return; }
        if (t.dataset.linkPick || t.hasAttribute('data-link-list')) {
            if (!links.active()) openAtlas(links); // opening clears the choice, so choose after it
            if (t.dataset.linkPick) links.pick(t.dataset.linkPick); else links.unpick();
            redraw();
            ui.host.fitBounds(links.bounds());
            return;
        }
        if (t.dataset.linkArea) {
            study.focus(t.dataset.linkIso, 'ccus', t.dataset.linkArea);
            openAtlas(study);
            return;
        }
        if (t.dataset.linkSite) {
            const id = t.dataset.linkSite;
            const power = /^g[oc][gp]pt:/.test(id) || id.startsWith('gcpt:');
            if (id.startsWith('ct:')) setCommodity('oil', { type: 'oil_refinery' });
            else setCommodity('oil_gas', { view: power ? 'power' : 'facilities' });
            openWorldPoint([id, '', t.dataset.linkIso]);
            return;
        }
        if (t.hasAttribute('data-field-open')) { openFields(t); return; }
        if (t.dataset.fieldStage) { fields.setStage(t.dataset.fieldStage); redraw(); ui.host.fitBounds(fields.bounds()); return; }
        if (t.dataset.fieldKind) { fields.setKind(t.dataset.fieldKind); redraw(); ui.host.fitBounds(fields.bounds()); return; }
        if (t.dataset.fieldWhere) { fields.setWhere(t.dataset.fieldWhere); redraw(); ui.host.fitBounds(fields.bounds()); return; }
        if (t.hasAttribute('data-field-more')) { fields.more(); ui.keepScroll = true; renderPanel(); return; }
        if (t.hasAttribute('data-field-list')) { fields.unpick(); redraw(); ui.host.fitBounds(fields.bounds()); return; }
        if (t.dataset.fieldPick) {
            fields.pick(t.dataset.fieldPick);
            redraw();
            ui.host.panTo(...fields.current().pos, 7);
            return;
        }
        if (t.dataset.fieldSite) {
            setCommodity('oil_gas');
            openWorldPoint([t.dataset.fieldSite, '', fields.country()]);
            return;
        }
        if (t.hasAttribute('data-area-back')) {
            leaveStudy();
            redraw();
            if (ui.iso) flyToCountry(ui.iso);
            else showWorld();
            return;
        }
        if (t.dataset.areaPick) {
            if (!study.active()) { study.focus('ALL', 'ep'); openAtlas(study); }
            study.pick(t.dataset.areaPick);
            redraw();
            const point = study.current();
            if (point) ui.host.panTo(...point.pos, 7);
            return;
        }
        if (t.dataset.rmStudy) {
            const id = t.dataset.rmStudy;
            const site = CC?.site(id);
            if (!site || !index?.[site.iso]) return;
            const power = site.view === 'power';
            setCommodity(power ? 'oil_gas' : site.view, { view: power ? 'power' : 'facilities' });
            openWorldPoint([id, site.name, site.iso]);
        } else if (t.dataset.rmGroup) {
            const m = MENU.find((x) => x.key === t.dataset.rmGroup);
            const was = atlas();
            if (m?.key === 'ep') openStep(1, t);
            else if (m?.key === 'ccus') openCcus('joined', t);
            else if (m && (m !== sectionNow() || m.key === 'port')) { choose(itemId(itemsOf(m)[0])); if (was && !ui.iso) ui.host.resetView(); }
        } else if (t.dataset.rmMenu) choose(t.dataset.rmMenu);
        else if (t.dataset.rmZone) selectZone(t.dataset.rmZone);
        else if (t.dataset.rmPotkind) { V.choose(ui.commodity, t.dataset.rmPotkind); ui.listLimit = PAGE; ui.keepScroll = true; redraw(); openTab(); if (!ui.iso) framePotential(); }
        else if (t.dataset.rmImport) { const was = ui.tab; ui.importSeg = t.dataset.rmImport; ui.tab = 'imports'; ui.keepScroll = was === 'imports'; redraw(); if (was !== 'imports') ui.host.resetView(); }
        else if (t.dataset.rmRiskStrait) { S.pick('strait', t.dataset.rmRiskStrait); ui.keepScroll = true; redraw(); }
        else if (t.dataset.rmRiskOrigin) { S.pick('origin', t.dataset.rmRiskOrigin); ui.keepScroll = true; redraw(); }
        else if (t.hasAttribute('data-rm-wx-back')) {
            ui.portId = null;
            redraw();
            if (ui.view === 'container') frameContainers(); else ui.host.resetView();
            const origin = Array.from(ui.panel.querySelectorAll('[data-rm-wport]')).find(b => b.dataset.rmWport === weatherReturnId);
            if (origin && !origin.hidden) origin.focus({ preventScroll: true });
            ui.panel.scrollTop = weatherScroll;
        }
        else if (t.dataset.rmCpick) pickContainers(t.dataset.rmCpick);
        else if (t.dataset.rmWport) openWorldPort(t.dataset.rmWport, t.dataset.rmWiso);
        else if (t.dataset.rmIso) {
            const review = t.hasAttribute('data-rm-review');
            if (review) ui.allInCountry = true;
            selectCountry(t.dataset.rmIso).then(() => {
                if (review && ui.iso === t.dataset.rmIso) { ui.typeFilter = null; ui.flagFilter = '__review'; redraw(); }
            });
        }
        else if (t.hasAttribute('data-rm-back')) selectCountry(null);
        else if (t.dataset.rmSanc !== undefined) { Z.set('list', t.dataset.rmSanc); ui.keepScroll = true; redraw(); }
        else if (t.dataset.rmNsite) openSite(t.dataset.rmNsite);
        else if (t.dataset.rmFac) selectFacility(t.dataset.rmFac);
        else if (t.hasAttribute('data-rm-close')) {
            const zone = !!ui.zoneId || !!ui.railKey;
            ui.keepScroll = false;
            selectFacility(null);
            if (zone) { if (ui.iso) flyToCountry(ui.iso); else showWorld(); }
        }
        else if (t.hasAttribute('data-rm-more')) { ui.listLimit += PAGE * 2; ui.keepScroll = true; renderPanel(); }
        else if (t.dataset.rmRegion !== undefined) selectRegion(t.dataset.rmRegion);
        else if (t.dataset.rmByregion !== undefined) {
            const had = ui.region;
            ui.byRegion = !!t.dataset.rmByregion;
            ui.region = null;
            ui.listLimit = PAGE;
            ui.keepScroll = true;
            redraw();
            if (had) flyToCountry(ui.iso);
        }
        else if (t.dataset.rmTab) {
            const was = ui.tab;
            ui.tab = t.dataset.rmTab;
            W.reset();
            resetFilters();
            redraw();
            openTab();
            if (ui.tab === 'imports') ui.host.resetView();
            else if (['exports', 'imports'].includes(was) && ui.tab !== 'exports') flyToCountry(ui.iso);
        }
        else if (t.dataset.rmPower) selectPower(t.dataset.rmPower);
        else if (t.dataset.rmPowerStatus !== undefined || t.dataset.rmPowerCat !== undefined) {
            const key = t.dataset.rmPowerStatus !== undefined ? 'status' : 'cat';
            W.setFilter(key, key === 'status' ? t.dataset.rmPowerStatus : t.dataset.rmPowerCat);
            ui.listLimit = PAGE;
            ui.keepScroll = true;
            redraw();
        }
        else if (t.dataset.rmPipe) selectPipe(t.dataset.rmPipe);
        else if (t.dataset.rmRail) selectRail(t.dataset.rmRail);
        else if (t.dataset.rmPort) selectPort(t.dataset.rmPort);
        else if (t.dataset.rmSegment) { ui.segment = t.dataset.rmSegment; ui.keepScroll = true; redraw(); fitExports(); }
        else if (t.dataset.rmRange !== undefined) { ui.months = Number(t.dataset.rmRange); ui.keepScroll = true; renderPanel(); }
        else if (t.dataset.rmWtype !== undefined) { ui.worldType = t.dataset.rmWtype || null; ui.keepScroll = true; redraw(); }
        else if (t.hasAttribute('data-rm-refineries')) { setCommodity('oil', { type: 'oil_refinery' }); }
        else if (t.dataset.rmWellzoom) zoomToWells(t.dataset.rmWellzoom);
        else {
            const key = ['type', 'status', 'stage', 'flag'].find((k) => t.dataset[`rm${k[0].toUpperCase()}${k.slice(1)}`] !== undefined);
            if (!key) return;
            const v = t.dataset[`rm${key[0].toUpperCase()}${key.slice(1)}`] || null;
            if (key === 'flag') ui.flagFilter = ui.flagFilter === v ? null : v;
            else ui[`${key}Filter`] = v;
            if (key === 'type' && !v) ui.flagFilter = null;
            ui.listLimit = PAGE;
            ui.keepScroll = true;
            redraw();
        }
    };
    const zoomToWells = (key) => {
        const s = wellSetsNow().find((x) => x.key === key);
        X.loadAll(s?.paths.slice(0, 1) || []).then(() => {
            const rows = (s.inline || X.peek(s.paths[0]) || []).filter((w) => Number.isFinite(w.location?.lon));
            if (!rows.length || ui.iso == null || !ui.host.isActive()) return;
            // Zoom to a real well near the middle of the list's spread.
            const lons = rows.map((w) => w.location.lon).sort((a, b) => a - b);
            const mid = lons[lons.length >> 1];
            const w = rows.reduce((a, b) => (Math.abs(b.location.lon - mid) < Math.abs(a.location.lon - mid) ? b : a));
            ui.host.panTo(w.location.lon, w.location.lat, X.wellZoom(s) + 0.7);
            syncWells();
        });
    };
    const onPanelChange = (e) => {
        if (fields?.active() && fields.change(e.target)) { ui.keepScroll = true; redraw(); return; }
        if (study?.active() && study.change(e.target)) {
            redraw();
            const r = study.current();
            if (r && e.target.dataset.areaFilter === 'selected') ui.host.panTo(...r.pos, 7);
            else ui.host.fitBounds(study.bounds());
            return;
        }
        if (CC?.filter(e)) return;
        if (e.target.matches('[data-rm-all]')) {
            ui.allInCountry = e.target.checked;
            resetFilters();
            ui.keepScroll = true;
            redraw();
        } else if (e.target.dataset.rmWells) {
            const k = e.target.dataset.rmWells;
            if (e.target.checked) ui.wellSets.add(k); else ui.wellSets.delete(k);
            wellGate = '';
            syncWells();
            // Too many holes to draw from afar: go where they show, or the toggle looks dead.
            const set = e.target.checked && wellSetsNow().find((x) => x.key === k);
            if (set && zoomNow() < X.wellZoom(set)) zoomToWells(k);
        } else if (e.target.matches('[data-rm-pipes]')) { ui.showPipes = e.target.checked; renderLegend(); ui.host.updateLayers(layers()); }
        else if (e.target.matches('[data-rm-sancon]')) { Z.set('on', e.target.checked); ui.keepScroll = true; redraw(); }
        else if (e.target.matches('[data-rm-potdep]')) { V.setOverlay(e.target.checked); ui.keepScroll = true; redraw(); openTab(); }
        else if (e.target.matches('[data-rm-rails]')) {
            ui.showRail = e.target.checked;
            ui.railKey = null;
            ui.keepScroll = true;
            redraw();
        }
        else if (e.target.matches('[data-rm-provinces]')) { ui.showProvinces = e.target.checked; renderLegend(); ui.host.updateLayers(layers()); }
        else if (e.target.matches('[data-rm-ports]')) { ui.showPorts = e.target.checked; renderLegend(); ui.host.updateLayers(layers()); }
        else if (e.target.matches('[data-rm-areas]')) {
            ui.showAreas = e.target.checked;
            renderLegend();
            ui.host.updateLayers(layers());
            // Field outlines show only close up; with no sea area to see, go to the largest group of them.
            if (ui.showAreas && zoomNow() < 5 && !X.areasFor(manifest, ui.iso).some((x) => x.geometry)) {
                const o = X.outlinesFor(manifest);
                const f = facilitiesFor(ui.iso).filter(isDrawable).filter((x) => passFilter(x) && o[x.id]);
                const near = (a) => f.filter((b) => Math.abs(a.location.lon - b.location.lon) < 3 && Math.abs(a.location.lat - b.location.lat) < 3).length;
                if (f.length) { const c = f.reduce((a, b) => (near(b) > near(a) ? b : a)); ui.host.panTo(c.location.lon, c.location.lat, 5.6); }
            }
        }
        else if (e.target.matches('[data-rm-refs]')) { ui.showRefs = e.target.checked; renderLegend(); ui.host.updateLayers(layers()); }
    };
    const onPanelToggle = (e) => { if (e.target.matches?.('.rm-layers')) ui.layersOpen = e.target.open; };

    const isFacilityLayer = (info) => info?.layer?.id === 'resource-monitor-facilities';
    const isWellLayer = (info) => info?.layer?.id?.startsWith('resource-monitor-wells-');
    const isNoCoordsLayer = (info) => info?.layer?.id === 'resource-monitor-nocoords';

    const portFilter = { term: '', mode: 'all' };
    const applyPortFilter = panel => {
        const board = panel.querySelector('.rm-board');
        if (!board) return;
        const search = board.querySelector('[data-rm-port-search]');
        if (search.value !== portFilter.term) search.value = portFilter.term;
        const words = portFilter.term.trim().toLowerCase().split(/\s+/);
        const counts = { all: 0, risk: 0, grade: 0 };
        const list = board.querySelector('.rm-port-rows');
        // Keep keyboard navigation in the same order as the displayed results.
        if (list.dataset.sort !== portFilter.mode) {
            const rows = Array.from(list.children);
            rows.forEach((row, i) => { row.dataset.rank ??= String(i); });
            rows.sort((a, b) => (portFilter.mode === 'grade' && Number(b.dataset.portGrade) - Number(a.dataset.portGrade))
                || Number(a.dataset.rank) - Number(b.dataset.rank));
            list.replaceChildren(...rows);
            list.dataset.sort = portFilter.mode;
        }
        for (const row of list.children) {
            const text = row.dataset.portSearch.toLowerCase();
            const match = words.every(word => text.includes(word));
            const risk = row.dataset.portRisk === 'true';
            const grade = Number(row.dataset.portGrade);
            if (match) {
                counts.all++;
                if (risk) counts.risk++;
                if (grade) counts.grade++;
            }
            row.hidden = !match || (portFilter.mode === 'risk' && !risk) || (portFilter.mode === 'grade' && !grade);
        }
        for (const btn of board.querySelectorAll('.rm-port-filters button')) {
            const mode = btn.dataset.rmPortFilter;
            btn.setAttribute('aria-pressed', String(mode === portFilter.mode));
            btn.querySelector('b').textContent = counts[mode];
        }
        board.querySelector('output').textContent = counts[portFilter.mode] + '곳';
        board.querySelector('.rm-ports-empty').hidden = counts[portFilter.mode] > 0;
    };
    const onPortSearch = event => {
        if (!event.target.hasAttribute('data-rm-port-search')) return;
        portFilter.term = event.target.value;
        applyPortFilter(event.currentTarget);
    };
    let weatherScroll = 0;
    let weatherReturnId = null;
    const openWorldPort = (portid, iso) => {
        if (['weather', 'container'].includes(ui.view)) {
            const p = (ui.view === 'container' ? C.ports() : X.wxPorts()).find((site) => site.portid === portid);
            if (!p) return;
            if (!ui.portId) {
                weatherScroll = ui.panel.scrollTop;
                weatherReturnId = portid;
            }
            ui.portId = portid;
            ui.host.hideTooltip();
            redraw();
            // A port with sea lanes is shown with them; a port without is shown up close.
            const aim = () => ui.host.panTo(...p.coordinates, (ui.view === 'container' ? p.node : X.portLanes(p).length) ? 1.1 : Math.max(zoomNow(), 4.5));
            if (ui.view === 'container' || X.portsReady()) aim();
            readPortFiles().then((waited) => { if (waited && ui.view === 'weather' && ui.portId === portid) aim(); });
            return;
        }
        if (index?.[iso]) selectCountry(iso).then(() => { if (ui.iso === iso) selectPort(portid); });
    };
    const frameContainers = () => { const b = C.bounds(); if (b) ui.host.fitBounds(b); else ui.host.resetView(); };
    const pickContainers = (id) => {
        C.setPick(id);
        ui.portId = null;
        ui.host.hideTooltip();
        redraw();
        frameContainers();
    };
    /** A point of the world map: open its country, then the facility itself. */
    const openWorldPoint = (d) => {
        const [id, , iso] = d;
        ui.host.hideTooltip();
        if (ui.view === 'power') { selectCountry(iso).then(() => W.loadCountry(iso)).then(() => { if (ui.iso === iso && ui.view === 'power') selectPower(id); }); return; }
        selectCountry(iso).then(() => { if (ui.iso === iso && ui.view === 'facilities') { if (ui.tab !== 'facilities') ui.tab = 'facilities'; selectFacility(id); } });
    };
    const onMapClick = (info) => {
        if (!info?.object) return;
        if (atlas()) {
            if (info.layer?.id.startsWith('rm-study-')) { atlas().pick(info.object.id); redraw(); }
            return;
        }
        if (D.pointOf(info)) { openWorldPoint(D.pointOf(info)); return; }
        if (D.straitOf(info)) { S.pick('strait', D.straitOf(info).id); ui.keepScroll = true; redraw(); return; }
        if (isFacilityLayer(info)) { selectFacility(info.object.id); return; }
        if (info.layer?.id === 'resource-monitor-ports') {
            const { portid, iso3 } = info.object;
            if (ui.iso) selectPort(portid);
            else openWorldPort(portid, iso3);
            return;
        }
        if (ui.view === 'weather' || info.layer?.id === 'resource-monitor-lanes') return;
        if (ui.view === 'container') {
            const iso = ui.host.resolveIso3(info.object);
            if (C.hasCountry(iso)) pickContainers(`iso:${iso}`);
            return;
        }
        if (P.routeOf(info)) { selectPipe(P.routeOf(info).key); return; }
        if (T.routeOf(info)) { selectRail(T.routeOf(info).key); return; }
        if (W.plantOf(info)) { selectPower(W.plantOf(info).id); return; }
        if (isWellLayer(info)) { ui.facilityId = null; ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null; ui.portId = null; ui.wellId = info.object.id; redraw(); return; }
        if (info.layer?.id === 'resource-monitor-areas') { ui.facilityId = null; ui.wellId = null; ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null; ui.view = 'facilities'; ui.tab = 'prospects'; resetFilters(); redraw(); return; }
        if (info.layer?.id === 'resource-monitor-refs') return;
        // Touch screens have no hover, so a tap shows the province name.
        if (R?.isLayer(info)) {
            const code = info.object.properties.code || info.object.properties.name;
            if (regionsOn() && regionGroups().has(code)) selectRegion(code);
            else ui.host.showTooltip(info, provinceHtml(info));
            return;
        }
        if (isNoCoordsLayer(info)) {
            ui.facilityId = null;
            ui.wellId = null;
            ui.portId = null;
            ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
            ui.tab = 'facilities';
            ui.flagFilter = '__nocoords';
            ui.listLimit = PAGE;
            redraw();
            return;
        }
        if (info.layer?.id === 'rm-zone-fields') { const r = info.object; setCommodity('oil_gas'); openWorldPoint([r[0], '', r[2]]); return; }
        if (info.layer?.id === 'rm-zone-wells') { study.focus('ALL', 'ep'); study.pick(info.object.id); openAtlas(study); ui.host.panTo(...info.object.pos, 7); return; }
        if (V.areaOf(info)) { selectZone(V.areaOf(info).id); return; }
        const iso = ui.host.resolveIso3(info.object);
        if (!iso || iso === ui.iso) return;
        selectCountry(iso);
    };

    const onMapHover = (info) => {
        const h = ui.host;
        if (atlas()) {
            if (info.object && info.layer?.id.startsWith('rm-study-')) h.showTooltip(info, atlas().tooltip(info.object));
            else h.hideTooltip();
            return;
        }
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
        if (info.layer?.id.startsWith('rm-zone-')) { h.showTooltip(info, EP.zoneTip(info.object)); return; }
        if (D.pointOf(info)) { h.showTooltip(info, D.tooltip(D.pointOf(info), { power: ui.view === 'power', typeKo, nameOf })); return; }
        if (D.straitOf(info)) { const d = D.straitOf(info); h.showTooltip(info, `<div class="tooltip-title">${esc(S.STRAITS[d.id])}</div><div class="tooltip-stat"><span>${d.slow ? '최근 통항이 평소보다 적음' : '누르면 이 해협을 지나는 항로'}</span></div>`); return; }
        if (P.routeOf(info)) { h.showTooltip(info, P.tooltip(info)); return; }
        if (T.routeOf(info)) { h.showTooltip(info, T.tooltip(info)); return; }
        if (W.plantOf(info)) {
            const p = W.plantOf(info);
            if (ui.hoverId !== p.id) { ui.hoverId = p.id; h.updateLayers(layers()); }
            h.showTooltip(info, W.tooltip(info));
            return;
        }
        if (info.layer?.id === 'resource-monitor-ports') {
            const p = info.object;
            if (ui.view === 'weather') {
                h.showTooltip(info, X.wxTip(p, 'weather'));
                return;
            }
            if (ui.view === 'container') { h.showTooltip(info, C.tip(p, nameOf)); return; }
            h.showTooltip(info, `<div class="tooltip-title">${esc(p.name)}</div><div class="tooltip-stat"><span>${p.rep ? `${p.cargo.map((x) => X.SEG_KO[x]).join('·')} 선적(연, 추정)` : '항만 전체 수출(연, 추정)'}</span><span>${X.tons(p._t)}</span></div>${X.wxTip(p, wxSegment())}`);
            return;
        }
        if (info.layer?.id === 'resource-monitor-lanes') {
            const d = info.object;
            if (ui.view === 'container') { h.showTooltip(info, C.laneTip(d)); return; }
            h.showTooltip(info, `<div class="tooltip-title">${esc(nameOf(d.pair.origin))} → ${esc(nameOf(d.pair.destination))}</div><div class="tooltip-stat"><span>${d.ko || X.SEG_KO[d.pair.segment]} ${d.pair.year}</span><span>${X.tons(d.pair.sea_t)}</span></div><div class="tooltip-stat"><span>항로(추정)</span><span>약 ${fmt(d.pair.distance_nm)}해리</span></div><div class="tooltip-stat"><span>${esc(d.from.port_ko)} → ${esc(d.to?.port_ko || '')}</span></div>`);
            return;
        }
        if (isWellLayer(info)) {
            const w = info.object;
            h.showTooltip(info, `<div class="tooltip-title">${esc(w.name || w.id)}</div>
                <div class="tooltip-stat"><span>시추공</span><span>${esc(w.status_raw || '상태 미상')}</span></div>${w.operator ? `<div class="tooltip-stat"><span>운영사</span><span>${esc(w.operator)}</span></div>` : ''}`);
            return;
        }
        if (info.layer?.id === 'resource-monitor-areas') {
            const p = info.object.properties;
            h.showTooltip(info, `<div class="tooltip-title">${esc(p.name)}</div><div class="tooltip-stat"><span>${esc(X.AREA_KIND[p.kind] || p.kind)}</span><span>참고용 경계</span></div>`);
            return;
        }
        if (info.layer?.id === 'resource-monitor-refs') {
            const p = info.object;
            h.showTooltip(info, `<div class="tooltip-title">${esc(p.name)}</div><div class="tooltip-stat"><span>${esc(p.kind)}</span><span>${esc(p.source)}</span></div>`);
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
        if (V.areaOf(info)) { h.showTooltip(info, V.tooltip(V.areaOf(info), ui.commodity)); return; }
        if (R?.isLayer(info)) { h.showTooltip(info, provinceHtml(info)); return; }
        const iso = h.resolveIso3(info.object);
        if (ui.iso) { h.hideTooltip(); return; }
        if (ui.view !== 'facilities') {
            const line = ui.view === 'risk' ? S.exposure(ui.riskSeg).get(iso) : ui.view === 'power' ? W.worldMw()[iso] : null;
            h.showTooltip(info, `<div class="tooltip-title">${esc(nameOf(iso) || iso)}</div>${ui.view === 'risk' ? `<div class="tooltip-stat"><span>${S.SEG[ui.riskSeg]} 수입 중</span><span>${line ? `${line.pct}%` : '자료 미확보'}</span></div>` : ui.view === 'power' ? `<div class="tooltip-stat"><span>화력발전 가동 용량</span><span>${line ? `${(line / 1000).toLocaleString('ko-KR', { maximumFractionDigits: 1 })} GW` : '목록에 없음'}</span></div>` : ''}`);
            return;
        }
        const c = coverage(iso);
        const body = c.status === 'ok'
            ? `<div class="tooltip-stat"><span>${esc(COMMODITY_KO[ui.commodity])}</span><span>${(c.count || 0).toLocaleString('ko-KR')}곳</span></div>`
            : `<div class="tooltip-stat"><span>${c.status === 'none_in_source' ? '출처에 기록된 시설 없음' : c.status === 'other_type' ? '이 유형 기록 없음' : '자료 미확보'}</span></div>`;
        h.showTooltip(info, `<div class="tooltip-title">${esc(nameOf(iso) || info.object.properties?.name || iso)}</div>${body}`);
    };

    // ---- lifecycle ------------------------------------------------------
    let weatherTimer;
    let lastWeatherHour = X.wxHour();
    const refreshWeather = async () => {
        if (lastWeatherHour === X.wxHour() || !ui.host?.isActive()) return;
        lastWeatherHour = X.wxHour();
        if (ui.view === 'container') {
            await C.loadWeather();
            if (ui.host?.isActive() && ui.view === 'container') { ui.keepScroll = true; redraw(); }
        }
        if (X.peek('port_weather_v1.json') === undefined) return;
        await X.reloadWeather();
        if (ui.host?.isActive() && X.wxEnabled(wxSegment())) { ui.keepScroll = true; redraw(); }
    };
    const mount = async (host, opts = {}) => {
        ui.host = host;
        clearInterval(weatherTimer);
        weatherTimer = setInterval(refreshWeather, 60000);
        ui.panel = document.getElementById('resource-monitor-content');
        ui.legend = document.getElementById('resource-monitor-legend');
        if (ui.panel && !ui.panel.dataset.wired) {
            ui.panel.addEventListener('click', onPanelClick);
            ui.panel.addEventListener('change', onPanelChange);
            ui.panel.addEventListener('input', onPortSearch);
            ui.panel.addEventListener('toggle', onPanelToggle, true);
            ui.panel.addEventListener('pointermove', X.onChartMove);
            ui.panel.addEventListener('pointerdown', X.onChartMove);
            // A lifted finger also fires pointerleave; the tapped value stays.
            ui.panel.addEventListener('pointerleave', (e) => { if (e.pointerType !== 'touch') X.clearHover(ui.panel); });
            ui.panel.dataset.wired = '1';
        }
        try {
            const saved = localStorage.getItem('rm.commodity');
            if (saved && COMMODITY_KO[saved]) ui.commodity = saved;
        } catch (_) { /* private mode */ }
        document.body.classList.add('rm-mode');
        host.setHeader('자원 모니터', '에너지·광산·정제시설·항만 현황과 국가별 에너지 수급');
        host.setPanels();
        A.mount(document.getElementById('resource-news-content'), articlesView, openSite);
        if (ui.panel) ui.panel.innerHTML = '<p class="ec-empty">불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
        host.setMap([], onMapClick, onMapHover);
        try {
            await Promise.all([loadBase(), host.loadWorldGeo(), P.load()]);
        } catch (_) {
            if (host.isActive() && ui.panel) ui.panel.innerHTML = '<p class="ec-warn">자원 모니터 데이터를 불러오지 못했습니다.</p>';
            return;
        }
        if (!host.isActive()) return;
        if (!CC?.ready()) loadStudy().then(() => {
            if (host.isActive() && CC?.ready()) { ui.keepScroll = true; renderPanel(); }
            if (!CC?.ready()) loadingStudy = null;
        });
        for (const m of [N, F, Z]) if (!m.ready()) m.load().then(() => { if (host.isActive()) { ui.keepScroll = true; renderPanel(); } });
        refreshWeather();
        if (!conflictCountries) {
            fetch('/public/data/africa_conflicts_v1.json', { cache: 'no-cache' })
                .then((r) => r.ok ? r.json() : null)
                .then((data) => {
                    if (data?.schema !== 'africa_conflicts_v1') return;
                    conflictCountries = data.countries;
                    if (host.isActive() && conflictCountries.some((c) => c.iso === ui.iso)) {
                        ui.keepScroll = true;
                        renderPanel();
                    }
                }).catch(() => {}); // optional cross-link
        }
        const query = new URLSearchParams(window.location.search);
        const requested = opts.iso || query.get('iso');
        const iso = Object.hasOwn(index || {}, requested) ? requested : null;
        if (iso) {
            const key = query.get('commodity');
            const id = query.get('facility');
            if (Object.hasOwn(COMMODITY_KO, key)) ui.commodity = key;
            await selectCountry(iso);
            if (!host.isActive() || ui.iso !== iso || ui.facilityId || !id) return;
            const facility = findFacility(id);
            if (facility?.country_iso3 === iso && matchesCommodity(facility)) selectFacility(id);
        } else { ui.iso = null; redraw(); openTab(); }
    };

    const unmount = () => {
        clearInterval(weatherTimer);
        document.body.classList.remove('rm-mode');
        ui.legend?.classList.add('hidden');
        ui.host?.hideTooltip();
        A.unmount();
        leaveStudy();
        ui.iso = null;
        ui.facilityId = null;
        ui.wellId = null;
        ui.portId = null;
        ui.pipeKey = null; ui.powerId = null; ui.zoneId = null; ui.railKey = null;
        ui.wellSets.clear();
        ui.worldType = null;
        ui.showRefs = true;
        ui.tab = 'facilities';
        ui.view = 'facilities';
        ui.plantType = null;
        C.reset();
        resetFilters();
        ui.hoverId = null;
    };

    window.ResourceMonitor = {
        mount,
        unmount,
        selectCountry: (iso) => selectCountry(iso),
        selectFacility: (id) => selectFacility(id),
        selectPipe: (key) => selectPipe(key),
        selectPower: (id) => selectPower(id),
        setCommodity: (key) => setCommodity(key),
        menu: (id) => choose(id),
        onZoom: () => syncWells(),
        state: () => ({ commodity: ui.commodity, iso: ui.iso, facilityId: ui.facilityId, wellId: ui.wellId, pipeKey: ui.pipeKey, railKey: ui.railKey, powerId: ui.powerId, portId: ui.portId, tab: ui.tab, view: ui.view }),
        _isMappable: isMappable,
        _isDrawable: isDrawable,
        _related: () => related,
    };
})();
