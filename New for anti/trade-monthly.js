// Monthly trade view for a focused country (stage 2 of the trade map).
//
// The map itself stays annual: UN Comtrade's yearly bilateral table is the
// only source that covers every reporter, so it is the only one that can draw
// world routes. Monthly data exists for a subset of countries and commodities
// (the commodity_trade pipeline, scripts/commodity_trade/), and this file adds
// a 연간 / 월별 toggle to the country card only where that subset has
// something to show. No monthly data -> no toggle, just the annual year badge.
//
// Sources, each shown as its own series and never added together:
//   commodity_trade_comtrade_priority_v1.json  Comtrade monthly preview, X/M vs World
//   commodity_trade_national_priority_v1.json  national statistics offices, native units
//   commodity_trade_monthly_v1.json            JODI / ERS / Cochilco / ABS, exports vs World
//   commodity_trade_bilateral_v1/              partner breakdown for one month
//   commodity_trade_saudi_bulletin_v1.json     Saudi petroleum export VALUE (not crude, not by
//                                              destination) -- a reference card only
// An empty series is "not reported", not zero, and is never drawn as zero.
//
// Loaded after trade.js; uses its sparkChartHtml / wireSparkCharts and
// app.js's countryCode / resolveCountry (shared classic-script scope).

(() => {
    const DATA = '/public/data/';

    // Dashboard commodity key -> commodity_id used by the monthly pipeline.
    // Only pairs where the pipeline tracks the same product. HS can still be
    // narrower on the monthly side (gas 2711 vs LNG 271111, copper 7403 vs
    // ore 2603), so every series carries its own HS label.
    const MONTHLY_ID = {
        oil: 'crude_oil',
        gas: 'lng',
        thermal_coal: 'coal',
        copper: 'copper',
        aluminum: 'aluminum',
        bauxite: 'bauxite',
        manganese: 'manganese',
        uranium: 'uranium',
        uranium_ore: 'uranium_ore',
        nickel: 'nickel',
        cobalt: 'cobalt',
        graphite: 'graphite',
        iron_ore: 'iron_ore',
        wheat: 'wheat',
        corn: 'corn',
        soybeans: 'soybeans',
        sugar: 'sugar',
        palm_oil: 'palm_oil',
        steel_hrc: 'steel_hrc',
        steel_crc: 'steel_crc',
        steel_coated: 'steel_coated',
        steel_plate: 'steel_plate',
        steel_long: 'steel_long',
        steel_pipe: 'steel_pipe',
        steel_stainless: 'steel_stainless',
        steel_semi: 'steel_semi',
        steel_scrap: 'steel_scrap',
    };

    // Narrow product scopes cannot borrow a broader parent or a related alloy.
    const PRODUCT_HS = { manganese: '2602', uranium: '284410', uranium_ore: '261210',
        // Steel (2026-12-11): monthly World totals on one HS line each; no partners.
        steel_hrc: '7208', steel_crc: '7209', steel_coated: '7210', steel_plate: '720851', steel_long: '7214', steel_pipe: '7306', steel_stainless: '7219', steel_semi: '7207', steel_scrap: '7204' };
    const inProductScope = (cid, hs) => !PRODUCT_HS[cid]
        || String(hs || '').startsWith(PRODUCT_HS[cid]);
    const PRODUCT_NOTES = {
        steel_hrc: '월별은 HS7208 전체(비코일 후판 포함) · 지도의 코일 기준(720810·720825~39)보다 넓습니다.',
        steel_crc: '월별 HS7209 비합금 냉연(폭 600mm 이상).',
        steel_coated: '월별 HS7210 도금·피복 평판(폭 600mm 이상).',
        steel_plate: '월별은 HS720851(두께 10mm 초과)만 · 4.75~10mm(720852)는 빠집니다.',
        steel_long: '월별은 HS7214 봉강·철근만 · 선재(7213)는 빠집니다.',
        steel_pipe: '월별은 HS7306 기타 강관만 · 무계목(7304)·대구경 용접(7305)은 빠집니다.',
        steel_stainless: '월별은 HS7219(폭 600mm 이상)만 · 7220은 빠집니다.',
        steel_semi: '월별 HS7207 비합금 반제품.',
        steel_scrap: '월별 HS7204 철스크랩.',

        manganese: 'HS2602 망간광·정광만 표시 · 페로망간 제외 · 신고 중량을 망간 함유량으로 환산하지 않습니다.',
        uranium: 'HS284410 천연우라늄·화합물만 표시 · 농축우라늄·핵연료 제외 · 신고 중량을 우라늄 함유량(tU)으로 환산하지 않습니다.',
        uranium_ore: 'HS261210 우라늄광·정광만 표시 · 토륨광·천연우라늄 화합물과 합산하지 않으며 중량을 우라늄 함유량(tU)으로 환산하지 않습니다.',
    };
    const missingBilateralNote = (cid) => (cid === 'bauxite' || PRODUCT_HS[cid])
        ? '<p class="tm-note">월별 상대국별 자료 미확보 · 총량을 상대국별로 배분하거나 비중·순위를 추정하지 않습니다.</p>' : '';
    const productNote = (cid) => PRODUCT_NOTES[cid] ? `<p class="tm-note">${PRODUCT_NOTES[cid]}</p>` : '';

    const SOURCE_LABEL = {
        comtrade_preview: 'UN Comtrade',
        brazil_comexstat: '브라질 MDIC Comex Stat',
        jodi_oil: 'JODI-Oil',
        jodi_gas: 'JODI-Gas',
        ers_fatus_top10_world_total: 'USDA ERS',
        cochilco_bulletin: 'Cochilco',
        abs_5368032a: '호주 통계청(ABS)',
        norway_ssb_11008: '노르웨이 통계청(SSB)',
        india_tradestat: '인도 TradeStat',
        saudi_gastat_tableau_monthly: '사우디 통계청(GASTAT)',
        mexico_inegi_bcmm_monthly: '멕시코 INEGI',
        thailand_customs_statistics_report: '태국 관세청',
    };

    const UNIT_LABEL = {
        usd_m: 'M USD',
        kt: '천 톤',
        KTONS: '천 톤',
        KBBL: '천 배럴',
        metric_tons: '톤',
        USD_million: 'M USD',
        AUD_million_fob: 'M AUD (FOB)',
        kMT_cu_content: '천 톤 (구리 함량)',
        THB_FOB: '바트 (FOB)',
        THB_CIF: '바트 (CIF)',
        USD_FOB: 'USD (FOB)',
        usd_m_fob: 'M USD (FOB)',
        thb_m_fob: '백만 바트 (FOB)',
        thb_m_cif: '백만 바트 (CIF)',
        M3: '백만 ㎥',
        SAR_million: 'M SAR',
    };

    const FLOW_LABEL = { X: '수출', M: '수입' };

    // Exact rescaling to millions; the unit key keeps FOB and CIF apart.
    const UNIT_TO_MILLIONS = { USD_FOB: 'usd_m_fob', THB_FOB: 'thb_m_fob', THB_CIF: 'thb_m_cif' };

    // ---- small pure helpers (exported for tests) ---------------------------

    const monthKey = (m) => {
        const s = String(m || '');
        if (/^\d{6}$/.test(s)) return `${s.slice(0, 4)}-${s.slice(4)}`;
        return /^\d{4}-\d{2}$/.test(s) ? s : null;
    };
    const monthLabel = (m) => {
        const k = monthKey(m);
        return k ? `${k.slice(0, 4)}년 ${Number(k.slice(5))}월` : '';
    };
    const monthsBetween = (a, b) =>
        (Number(b.slice(0, 4)) - Number(a.slice(0, 4))) * 12 + Number(b.slice(5)) - Number(a.slice(5));

    // Publication hold, set by the pipeline (scripts/commodity_trade/
    // preview_quality.py, policy comtrade-preview-publication-v1): a Comtrade
    // preview month that collapsed below 1% of its own recent median is marked
    // points[].publication.eligible_for_display = false. Brazil's June 2026
    // soybean exports ($2,312 against $6.29B in May) are the case that
    // prompted it. Held months stay out of the headline, the chart and the
    // ranking, but are listed on the card: the raw value is kept, and a hold is
    // a suspicion of a partial count, not a finding. Only the pipeline decides
    // what is held -- JODI and national-office zeros are real and never are.
    const isHeld = (p) => p?.publication?.eligible_for_display === false;

    const MAX_SERIES_AGE_MONTHS = 24;

    // Latest month back 12 inclusive -- the pipeline's own window_rule.
    const trailing12 = (points) => {
        if (!points.length) return points;
        const last = points[points.length - 1].month;
        return points.filter((p) => monthsBetween(p.month, last) < 12);
    };

    const fmtValue = (v) => {
        const a = Math.abs(v);
        // Held months are tiny ($2,312 = 0.0023 M USD); rounding them to "0"
        // would restate exactly the misreading they are held for.
        if (a > 0 && a < 0.01) return v.toPrecision(2);
        const digits = a >= 100 ? 0 : a >= 10 ? 1 : 2;
        return v.toLocaleString(undefined, { maximumFractionDigits: digits });
    };

    // Measurement basis (#614). A point's `measurement_basis` says what the
    // number measures. The declared goods weight is the default reading
    // ("goods_net_mass", and "unknown" for older series that never said), so
    // both map to '' and nothing changes for them. Anything else -- copper
    // content, today -- is a different quantity that can share a unit string
    // ("kt") with a goods weight once units are normalised below, so it keys its
    // own series and is never set against a goods series.
    const GOODS_BASIS = new Set(['', 'goods_net_mass', 'unknown']);
    const basisOf = (p) => {
        const b = String(p?.normalized?.measurement_basis ?? p?.measurement_basis ?? '');
        return GOODS_BASIS.has(b) ? '' : b;
    };
    const BASIS_LABEL = { contained_copper_mass: '구리 함량 기준' };
    const basisLabel = (b) => (b ? (BASIS_LABEL[b] || '상품 중량이 아닌 기준') : '신고 상품 중량');

    /**
     * One card per (flow, source, unit, basis). A series whose unit changes midway
     * (Thailand reports both FOB and CIF) splits instead of mixing.
     */
    const seriesFromPoints = (raw, { flow, hs, preferUsd }) => {
        const byKey = new Map();
        for (const p of raw || []) {
            const month = monthKey(p.month);
            if (!month) continue;
            let value;
            let unit;
            if (preferUsd && Number.isFinite(p.primary_value_usd)) {
                value = p.primary_value_usd / 1e6;
                unit = 'usd_m';
            } else if (p.unit === 'kg' && Number.isFinite(p.value)) {
                value = p.value / 1e6;
                unit = 'kt';
            } else if (UNIT_TO_MILLIONS[p.unit] && Number.isFinite(p.value)) {
                // National offices that report in single currency units
                // (Thailand 1,936,186,680 바트) read better in millions.
                value = p.value / 1e6;
                unit = UNIT_TO_MILLIONS[p.unit];
            } else if (p.unit === 'KTONS' && Number.isFinite(p.value)) {
                // JODI's thousand tonnes: same key as the kg / tonne series so
                // two sources of one volume land on one comparable unit.
                value = p.value;
                unit = 'kt';
            } else if (p.unit === 'metric_tons' && Number.isFinite(p.value)) {
                // Exact, and puts GASTAT and ERS on the same 천 톤 scale JODI uses.
                value = p.value / 1e3;
                unit = 'kt';
            } else if (Number.isFinite(p.value)) {
                value = p.value;
                unit = p.unit || '';
            } else {
                continue;
            }
            const source = p.source || '';
            const basis = basisOf(p);
            const key = `${source}|${unit}|${basis}`;
            if (!byKey.has(key)) byKey.set(key, { flow, hs, source, unit, basis, byMonth: new Map() });
            const ratio = p.publication?.evidence?.ratio;
            byKey.get(key).byMonth.set(month, {
                month, value, held: isHeld(p), ratio: Number.isFinite(ratio) ? ratio : null,
            });
        }
        return [...byKey.values()].map((s) => {
            const window12 = trailing12([...s.byMonth.values()]
                .sort((a, b) => (a.month < b.month ? -1 : 1)));
            const points = window12.filter((p) => !p.held).map(({ month, value }) => ({ month, value }));
            return {
                held: window12.filter((p) => p.held),
                flow: s.flow,
                hs: s.hs,
                source: s.source,
                sourceLabel: SOURCE_LABEL[s.source] || s.source,
                unit: s.unit,
                basis: s.basis,
                // A unit label that already says "구리 함량" needs no second tag.
                unitLabel: (UNIT_LABEL[s.unit] || s.unit)
                    + (s.basis && !/함량/.test(UNIT_LABEL[s.unit] || '') ? ` · ${basisLabel(s.basis)}` : ''),
                points,
                latest: points.length ? points[points.length - 1].month : null,
            };
        }).filter((s) => s.points.length);
    };

    const panelSeries = (doc, cid, iso3, preferUsd) => {
        const flows = doc?.reporters?.[iso3]?.flows;
        if (!flows) return [];
        const out = [];
        for (const [name, flow] of [['exports', 'X'], ['imports', 'M']]) {
            const c = flows[name]?.commodities?.[cid];
            if (c?.points?.length && inProductScope(cid, c.hs)) {
                const points = c.points.filter((p) => inProductScope(cid, p.hs || c.hs));
                out.push(...seriesFromPoints(points, { flow, hs: c.hs, preferUsd }));
            }
        }
        return out;
    };

    const monthlyDocSeries = (doc, cid, iso3) => {
        for (const sector of Object.values(doc?.sectors || {})) {
            const c = sector?.commodities?.[cid]
                || (PRODUCT_HS[cid] ? sector?.supplemental_commodities?.[cid] : null);
            const s = c?.countries?.[iso3];
            if (s?.points?.length) {
                const stems = (c.hs_stems || []).filter((h) => inProductScope(cid, h));
                if (PRODUCT_HS[cid] && !stems.length) continue;
                return seriesFromPoints(s.points.filter((p) => !PRODUCT_HS[cid]
                    || inProductScope(cid, p.hs || p.hs_bridge)), { flow: 'X', hs: stems.join('/') || null });
            }
        }
        return [];
    };

    const monthlyHsSet = (docs, cid) => {
        const hs = new Set(PRODUCT_HS[cid] ? [PRODUCT_HS[cid]] : []);
        for (const doc of [docs.comtrade, docs.national]) {
            for (const r of Object.values(doc?.reporters || {})) {
                for (const f of Object.values(r?.flows || {})) {
                    const c = f?.commodities?.[cid];
                    if (c?.hs && inProductScope(cid, c.hs)) hs.add(String(c.hs));
                }
            }
        }
        for (const sector of Object.values(docs.monthly?.sectors || {})) {
            const c = sector?.commodities?.[cid]
                || (PRODUCT_HS[cid] ? sector?.supplemental_commodities?.[cid] : null);
            for (const h of c?.hs_stems || []) {
                if (inProductScope(cid, h)) hs.add(String(h));
            }
        }
        return hs;
    };

    /**
     * Every bilateral part of the newest period this reporter published, per
     * HS line. One period can have two files -- the FOB export return and the
     * CIF import return (Chile HS2603) -- and picking "the newest one" dropped
     * a whole direction (#602 A09). They stay separate files on the card:
     * FOB and CIF never share a denominator.
     */
    const bilateralEntries = (index, hsSet, iso3) => {
        const entries = (index?.entries || []).filter((e) => e.frequency === 'M'
            && e.reporter_iso3 === iso3 && hsSet.has(String(e.hs))
            && /^parts\/[a-f0-9]{64}\.json$/.test(e.path || ''));
        const newest = new Map();
        for (const e of entries) {
            const hs = String(e.hs);
            if (!newest.has(hs) || e.period > newest.get(hs)) newest.set(hs, e.period);
        }
        const flowRank = (e) => ((e.flows || [])[0] === 'M' ? 1 : 0);
        return entries.filter((e) => e.period === newest.get(String(e.hs)))
            .sort((a, b) => (a.period < b.period ? 1 : a.period > b.period ? -1 : 0)
                || String(a.hs).localeCompare(String(b.hs))
                || flowRank(a) - flowRank(b)
                || String(a.value_basis || '').localeCompare(String(b.value_basis || '')));
    };
    /** Newest bilateral part (the first of bilateralEntries), kept for callers. */
    const bilateralEntry = (index, hsSet, iso3) => bilateralEntries(index, hsSet, iso3)[0] || null;

    /**
     * Everything the monthly view shows for one commodity x country, or null
     * when there is nothing -- the only signal the toggle keys off.
     */
    /**
     * Two sources for the same flow answer different questions or the same
     * one: a value series (M USD) and a volume series (천 톤) cannot be set
     * against each other at all, while two volume series can be checked on
     * the months they share. Saudi crude is the case: JODI and GASTAT agree
     * within about 1% on 2025-06..09, and their headline numbers differ only
     * because JODI runs to 2026-05 and GASTAT stops at 2025-09.
     */
    const hsScope = (hs) => String(hs || '').split(/[\/,]/).map((h) => h.trim()).filter(Boolean).sort().join('/');
    // Unknown scope on either side is not a match: it cannot be checked.
    const sameScope = (a, b) => !!hsScope(a) && hsScope(a) === hsScope(b);

    const compareSources = (series) => {
        const out = [];
        for (const flow of ['X', 'M']) {
            const same = series.filter((s) => s.flow === flow);
            for (let i = 0; i < same.length; i++) {
                for (let j = i + 1; j < same.length; j++) {
                    const a = same[i];
                    const b = same[j];
                    if (a.source === b.source) continue;
                    // Same unit is not the same indicator: copper ore (2603)
                    // and refined copper (7403) are both 천 톤 (#602 A08). Only
                    // series of the same HS scope are set against each other.
                    if (!sameScope(a.hs, b.hs)) {
                        if (!out.some((o) => o.kind === 'scope' && o.flow === flow
                            && o.a.source === a.source && o.b.source === b.source)) {
                            out.push({ flow, a, b, kind: 'scope' });
                        }
                        continue;
                    }
                    if (a.unit !== b.unit) {
                        // One note per source pair is enough.
                        if (!out.some((o) => o.kind === 'units' && o.flow === flow
                            && o.a.source === a.source && o.b.source === b.source)) {
                            out.push({ flow, a, b, kind: 'units' });
                        }
                        continue;
                    }
                    // Same unit string, different quantity (goods weight vs
                    // contained metal): the numbers are not the same indicator.
                    if ((a.basis || '') !== (b.basis || '')) {
                        if (!out.some((o) => o.kind === 'basis' && o.flow === flow
                            && o.a.source === a.source && o.b.source === b.source)) {
                            out.push({ flow, a, b, kind: 'basis' });
                        }
                        continue;
                    }
                    const bm = new Map(b.points.map((p) => [p.month, p.value]));
                    const both = a.points.filter((p) => bm.has(p.month) && (p.value > 0 || bm.get(p.month) > 0));
                    if (both.length < 2) {
                        out.push({ flow, a, b, kind: 'no_overlap' });
                        continue;
                    }
                    const gap = both.reduce((sum, p) => {
                        const q = bm.get(p.month);
                        return sum + Math.abs(p.value - q) / ((p.value + q) / 2);
                    }, 0) / both.length;
                    out.push({ flow, a, b, kind: 'overlap', months: both.map((p) => p.month), gap });
                }
            }
        }
        return out;
    };

    const buildView = (docs, commodityKey, iso3) => {
        const cid = MONTHLY_ID[commodityKey];
        if (!cid || !iso3) return null;
        const series = [
            ...panelSeries(docs.comtrade, cid, iso3, true),
            ...panelSeries(docs.national, cid, iso3, false),
            ...monthlyDocSeries(docs.monthly, cid, iso3),
        ];
        // A "latest 12 months" view has no place for a series that stopped
        // years ago (JODI-Gas has the UAE ending in 2016). Counted, not shown.
        const now = new Date();
        const nowKey = `${now.getUTCFullYear()}-${String(now.getUTCMonth() + 1).padStart(2, '0')}`;
        const dormant = series.filter((s) => monthsBetween(s.latest, nowKey) > MAX_SERIES_AGE_MONTHS);
        series.splice(0, series.length, ...series.filter((s) => !dormant.includes(s)));
        // Exports first (the map colours countries as sellers first), then
        // freshest, then longest.
        series.sort((a, b) => (a.flow === b.flow ? 0 : a.flow === 'X' ? -1 : 1)
            || (a.latest < b.latest ? 1 : a.latest > b.latest ? -1 : 0)
            || b.points.length - a.points.length);
        const bilaterals = bilateralEntries(docs.bilateralIndex, monthlyHsSet(docs, cid), iso3);
        const bilateral = bilaterals[0] || null;
        const saudi = cid === 'crude_oil' && iso3 === 'SAU' && docs.saudi?.points?.length
            ? docs.saudi : null;
        if (!series.length && !bilateral && !saudi) return null;
        const months = series.map((s) => s.latest).filter(Boolean);
        if (bilateral) months.push(monthKey(bilateral.period));
        months.sort();
        return { cid, iso3, series, bilateral, bilaterals, saudi, dormant: dormant.length,
            comparisons: compareSources(series), latest: months[months.length - 1] || null };
    };

    // ---- UN Comtrade monthly series, per country ---------------------------
    //
    // The pipeline files above cover ~15 reporters. Comtrade itself has monthly
    // returns for most of the world, and the Worker already holds the key, so
    // a clicked country gets its own 36-month export and import series vs
    // World straight from /api/comtrade (3 calls of 12 months, cached in KV).

    const SERIES_MONTHS = 36;
    const RANGES = [12, 24, 36];

    // Comtrade's own reporter codes where they differ from plain M49 (the
    // traps documented at M49_MAP in data.js): querying 840 for the US
    // returns nothing, 842 is what Comtrade files it under.
    const COMTRADE_REPORTER = { USA: 842, FRA: 251, IND: 699, NOR: 579, CHE: 757, TWN: 490 };
    const reporterCodeFor = (iso3) => {
        if (!iso3) return null;
        if (COMTRADE_REPORTER[iso3]) return COMTRADE_REPORTER[iso3];
        for (const [code, name] of Object.entries(window.ComtradeM49Names || {})) {
            if (typeof countryCode === 'function' && countryCode(name) === iso3) return Number(code);
        }
        return null;
    };

    /** The last 36 complete months, as three YYYYMM lists of 12, oldest first. */
    const monthBlocks = (now = new Date()) => {
        const months = [];
        for (let i = SERIES_MONTHS; i >= 1; i--) {
            const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - i, 1));
            months.push(`${d.getUTCFullYear()}${String(d.getUTCMonth() + 1).padStart(2, '0')}`);
        }
        return [months.slice(0, 12), months.slice(12, 24), months.slice(24)];
    };

    /**
     * Rows -> { X: [{month, usd, kg, kgKnown}], M: [...] }. Comtrade can return
     * breakdown rows (mode of transport, customs procedure) beside the total
     * for the same month; legacy products keep the larger of those. The narrow
     * ore/uranium products require explicit total scope when supplied and
     * discard conflicting totals rather than choosing the larger value.
     *
     * requestedHs is the commodity's basket ("8105,2822,283329"). Rows outside
     * it are dropped, and a child line of a basket heading (270900 under 2709)
     * is the same trade, so it never adds to the heading (#602 A05). Lines of
     * the basket are summed in USD; their kg are not, because ore and metal
     * tonnes are different quantities.
     *
     * Zero is an observation and is kept for every product; a missing value
     * is not zero (#602 A04). A month whose USD is unknown for some line says
     * so (usdKnown: false) instead of reading as the full total.
     */
    const basketOf = (hs) => (hs ? String(hs).split(',').map((h) => h.trim()).filter(Boolean)
        .filter((h, _i, all) => !all.some((p) => p !== h && h.startsWith(p))) : null);
    const obs = (v) => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v))
        || Number(v) < 0 ? null : Number(v));
    const aggregateComtradeMonthly = (rows, requestedHs = null) => {
        const best = new Map();
        const conflicts = new Set();
        const scoped = Object.values(PRODUCT_HS).includes(requestedHs);
        const basket = basketOf(requestedHs);
        for (const r of rows || []) {
            if (!['X', 'M'].includes(r.flowCode)) continue;
            if (r.partnerCode != null && String(r.partnerCode) !== '0') continue;
            const cmd = String(r.cmdCode ?? '');
            if (scoped && cmd !== requestedHs) continue;
            if (scoped && Object.entries({partner2Code: '0', customsCode: 'C00', motCode: '0'})
                .some(([k, v]) => r[k] != null && String(r[k]) !== v)) continue;
            const line = basket ? basket.find((h) => cmd === h || cmd.startsWith(h)) : cmd;
            if (line === undefined) continue;
            const usd = obs(r.primaryValue);
            const kg = obs(r.netWgt);
            if (usd === null && kg === null) continue;
            const exact = !basket || cmd === line;
            const k = `${r.period}|${r.flowCode}|${line}`;
            if (conflicts.has(k)) continue;
            const b = best.get(k);
            if (scoped && b && (b.usd !== usd || b.kg !== kg)) {
                best.delete(k);
                conflicts.add(k);
                continue;
            }
            const better = !b
                || (exact && !b.exact)
                || (exact === b.exact && (usd ?? -1) > (b.usd ?? -1));
            if (better) best.set(k, { period: r.period, flow: r.flowCode, line, usd, kg, exact });
        }
        const out = { X: new Map(), M: new Map() };
        for (const b of best.values()) {
            const month = monthKey(b.period);
            if (!month) continue;
            const cur = out[b.flow].get(month) || { month, usd: null, kg: null, kgKnown: true, lines: new Set(), usdGap: false };
            if (b.usd === null) cur.usdGap = true;
            else cur.usd = (cur.usd ?? 0) + b.usd;
            if (b.kg === null) cur.kgKnown = false;
            else cur.kg = (cur.kg ?? 0) + b.kg;
            cur.lines.add(b.line);
            out[b.flow].set(month, cur);
        }
        const finish = (p) => {
            const point = { month: p.month, usd: p.usd, kg: p.kg ?? 0, kgKnown: p.kgKnown && p.kg !== null };
            // Several lines: a summed tonnage would add ore to metal.
            if (p.lines.size > 1 && point.kgKnown) { point.kgKnown = false; point.kgMixed = true; }
            if (p.usdGap && p.usd !== null) point.usdKnown = false;
            return point;
        };
        const list = (m) => [...m.values()].map(finish).sort((a, b) => (a.month < b.month ? -1 : 1));
        return { X: list(out.X), M: list(out.M) };
    };

    /**
     * The pipeline's publication hold (preview_quality.py, policy
     * comtrade-preview-publication-v1) applied to the live series too, so the
     * card that replaces the pipeline's preview does not show a month the
     * pipeline would hold (#602 A11). Same rule: a month below 1% of the
     * median of up to 12 earlier accepted months (USD, else kg) is held --
     * kept and listed, out of the headline and the chart. Zero stays a value.
     */
    const HOLD_RATIO = 0.01;
    const applyPreviewHold = (points) => {
        const accepted = [];
        for (const p of points) {
            const metric = p.usd != null ? 'usd' : (p.kgKnown ? 'kg' : null);
            const value = metric ? p[metric] : null;
            const prior = metric ? accepted.filter((q) => q.month < p.month
                && Number.isFinite(q[metric]) && q[metric] > 0
                && (metric === 'usd' || q.kgKnown)).slice(-12) : [];
            if (prior.length && Number.isFinite(value)) {
                const vals = prior.map((q) => q[metric]).sort((a, b) => a - b);
                const mid = vals.length >> 1;
                const median = vals.length % 2 ? vals[mid] : (vals[mid - 1] + vals[mid]) / 2;
                const ratio = value / median;
                if (ratio < HOLD_RATIO) {
                    p.held = true;
                    p.ratio = ratio;
                    continue;
                }
            }
            accepted.push(p);
        }
        return points;
    };

    const liveCache = new Map();
    const loadComtradeSeries = (hs, m49) => {
        const key = `${hs}|${m49}`;
        if (!liveCache.has(key)) {
            liveCache.set(key, (async () => {
                const rows = [];
                let failures = 0;
                let incomplete = 0;
                const partialMonths = new Set();
                let period = null;
                // Newest block first: it is the one most likely to be cold.
                for (const block of monthBlocks().reverse()) {
                    try {
                        const params = new URLSearchParams({
                            hs, freq: 'M', period: block.join(','), reporters: String(m49), partners: '0',
                        });
                        const r = await fetch(`/api/comtrade?${params}`);
                        if (!r.ok) { failures++; continue; }
                        const j = await r.json();
                        // HTTP 200 is not "complete": the Worker marks a body
                        // with missing chunks (#602 A12). Its rows are kept,
                        // its months are marked, nothing is shown as a total.
                        if (j.partial === true || Number(j.missing_chunks) > 0 || j.status === 'partial') {
                            incomplete++;
                            for (const m of block) partialMonths.add(monthKey(m));
                        }
                        for (const row of j.data || []) rows.push(row);
                        period = period || block[block.length - 1];
                    } catch {
                        failures++;
                    }
                }
                if (failures === 3) liveCache.delete(key);   // let a later click retry
                const agg = aggregateComtradeMonthly(rows, hs);
                for (const flow of ['X', 'M']) {
                    for (const p of agg[flow]) if (partialMonths.has(p.month)) p.partial = true;
                    applyPreviewHold(agg[flow]);
                }
                return { ...agg, failures, incomplete, hs };
            })());
        }
        return liveCache.get(key);
    };

    const pct = (a, b) => (b > 0 ? ((a - b) / b) * 100 : null);

    const liveFlowHtml = (flow, points, range) => {
        // Months with a USD value, not held: what the headline and chart use.
        const usdPts = points.filter((p) => p.usd != null && !p.held);
        if (!usdPts.length) {
            const kgOnly = points.filter((p) => p.usd == null && p.kgKnown).length;
            return `<div class="tm-live-flow"><span class="tm-flow tm-flow-${flow}">${FLOW_LABEL[flow]}</span>
                <span class="tm-note">${kgOnly ? `최근 ${SERIES_MONTHS}개월 금액 미확보 · 중량만 ${kgOnly}개월 신고` : `최근 ${SERIES_MONTHS}개월 보고 없음`}</span></div>`;
        }
        const last = usdPts[usdPts.length - 1];
        const lastYear = usdPts.find((p) => monthsBetween(p.month, last.month) === 12);
        // A partial month or one missing a basket line's USD is not a total
        // to grow from.
        const solid = (p) => p && !p.partial && p.usdKnown !== false;
        const yoy = solid(last) && solid(lastYear) ? pct(last.usd, lastYear.usd) : null;
        const shown = usdPts.filter((p) => monthsBetween(p.month, last.month) < range);
        const inRange = points.filter((p) => monthsBetween(p.month, last.month) < range);
        const kt = last.kgKnown ? ` · ${fmtValue(last.kg / 1e6)} 천 톤` : '';
        const chart = typeof sparkChartHtml === 'function' && shown.length >= 2 ? sparkChartHtml({
            points: shown.map((p) => ({ label: p.month, value: p.usd / 1e6 })),
            unit: 'M USD',
            formatValue: fmtValue,
            ariaLabel: `UN Comtrade ${FLOW_LABEL[flow]} 월별 ${range}개월`,
        }) : '';
        const held = inRange.filter((p) => p.held);
        const kgOnly = inRange.filter((p) => p.usd == null).length;
        const partial = shown.filter((p) => p.partial).length;
        const flags = [
            last.partial ? '부분 응답' : '',
            last.usdKnown === false ? '일부 HS 금액 미확보' : '',
        ].filter(Boolean).join(' · ');
        return `<div class="tm-live-flow">
            <div class="tm-latest">
                <span class="tm-flow tm-flow-${flow}">${FLOW_LABEL[flow]}</span>
                <strong>${fmtValue(last.usd / 1e6)}</strong> <span class="tm-unit">M USD${kt}</span>
                ${yoy != null ? `<span class="tm-yoy ${yoy >= 0 ? 'up' : 'down'}">전년 동월 ${yoy >= 0 ? '+' : ''}${yoy.toFixed(1)}%</span>` : ''}
                <span class="tm-when${flags ? ' is-stale' : ''}">${monthLabel(last.month)}${flags ? ` · ${flags}` : ''}</span>
            </div>
            ${chart || '<p class="tm-note">관측이 부족해 추이를 그리지 않습니다</p>'}
            <p class="tm-note">${range}개월 중 ${shown.length}개월 보고 · 빠진 달은 0이 아니라 미보고입니다${kgOnly
                ? ` · 금액 없이 중량만 신고된 ${kgOnly}개월은 금액 추이에서 제외` : ''}</p>
            ${partial ? `<p class="tm-note is-warn">${partial}개월은 부분 응답 구간이라 그 달 전체 합계가 아닐 수 있습니다.</p>` : ''}
            ${held.length ? `<p class="tm-note is-warn">보류: ${held.map((p) =>
                `${monthLabel(p.month)} ${fmtValue((p.usd ?? p.kg) / 1e6)} ${p.usd != null ? 'M USD' : '천 톤'} (직전 중앙값의 ${p.ratio < 0.001 ? '0.1% 미만' : `${(p.ratio * 100).toFixed(1)}%`})`).join(', ')}
                — 부분 집계로 의심되어 대표값·추이에서 뺐습니다. 확정된 값은 아닙니다.</p>` : ''}
        </div>`;
    };

    const liveCardHtml = (data, range, countryLabel) => `<div class="tm-series tm-live-card">
        <div class="tm-series-head">
            <span class="tm-flow tm-flow-X">월별</span>
            <span class="tm-src">UN Comtrade · HS ${esc(data.hs)} · 대세계(World)</span>
        </div>
        <div class="tm-range" role="group" aria-label="기간">
            ${RANGES.map((n) => `<button type="button" data-range="${n}" class="${n === range ? 'is-on' : ''}"
                aria-pressed="${n === range}">${n}개월</button>`).join('')}
        </div>
        ${liveFlowHtml('X', data.X, range)}
        ${liveFlowHtml('M', data.M, range)}
        <p class="tm-note">${esc(countryLabel)}이(가) UN Comtrade에 직접 신고한 값 · 금액은 신고 통화의 USD 환산${data.failures
            ? ` · ${data.failures}개 구간을 불러오지 못했습니다` : ''}${data.incomplete
            ? ` · ${data.incomplete}개 구간은 일부 자료만 받았습니다` : ''}</p>
    </div>`;

    // ---- data loading ------------------------------------------------------

    let docsPromise = null;
    const getJson = async (path) => {
        try {
            const r = await fetch(DATA + path);
            return r.ok ? await r.json() : null;
        } catch {
            return null;
        }
    };
    // All-or-nothing per file: a missing file just contributes no series, so
    // this works the same before and after the monthly data is deployed.
    const loadDocs = () => {
        if (!docsPromise) {
            docsPromise = Promise.all([
                getJson('commodity_trade_comtrade_priority_v1.json'),
                getJson('commodity_trade_national_priority_v1.json'),
                getJson('commodity_trade_monthly_v1.json'),
                getJson('commodity_trade_bilateral_v1/index.json'),
                getJson('commodity_trade_saudi_bulletin_v1.json'),
            ]).then(([comtrade, national, monthly, bilateralIndex, saudi]) =>
                ({ comtrade, national, monthly, bilateralIndex, saudi }));
        }
        return docsPromise;
    };

    // The deploy job folds parts/<hash>.json into shards/<first 3 hex>.json to stay under the
    // Workers Free 20,000-file limit (tools/ops/pack_bilateral_parts.py). A part is read from its
    // shard; where no shard exists (a local static server, or before the first packed deploy) the
    // loose part file is fetched as before.
    const partCache = new Map();
    const shardCache = new Map();
    const loadShard = (key) => {
        if (!shardCache.has(key)) shardCache.set(key, getJson(`commodity_trade_bilateral_v1/shards/${key}.json`));
        return shardCache.get(key);
    };
    const loadPart = (path) => {
        if (!partCache.has(path)) {
            const name = String(path).split('/').pop();
            partCache.set(path, loadShard(name.slice(0, 3)).then((shard) =>
                (shard && Object.prototype.hasOwnProperty.call(shard, name))
                    ? shard[name]
                    : getJson(`commodity_trade_bilateral_v1/${path}`)));
        }
        return partCache.get(path);
    };

    // ---- rendering ---------------------------------------------------------

    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) =>
        ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

    const seriesCardHtml = (s, newest) => {
        const last = s.points[s.points.length - 1];
        const stale = newest && s.latest && monthsBetween(s.latest, newest) > 3;
        const chart = typeof sparkChartHtml === 'function' ? sparkChartHtml({
            points: s.points.map((p) => ({ label: p.month, value: p.value })),
            unit: s.unitLabel,
            formatValue: fmtValue,
            ariaLabel: `${FLOW_LABEL[s.flow]} ${s.sourceLabel} 월별 추이`,
        }) : '';
        return `<div class="tm-series" data-source="${esc(s.source)}">
            <div class="tm-series-head">
                <span class="tm-flow tm-flow-${s.flow}">${FLOW_LABEL[s.flow] || s.flow}</span>
                <span class="tm-src">${esc(s.sourceLabel)}${s.hs ? ` · HS ${esc(s.hs)}` : ''}</span>
            </div>
            <div class="tm-latest">
                <strong>${fmtValue(last.value)}</strong> <span class="tm-unit">${esc(s.unitLabel)}</span>
                <span class="tm-when${stale ? ' is-stale' : ''}">${monthLabel(last.month)}${stale ? ' · 최신 아님' : ''}</span>
            </div>
            ${chart || `<p class="tm-note">관측 ${s.points.length}개월 — 추이를 그리기엔 부족합니다</p>`}
            ${s.source === 'comtrade_preview' && s.points.length + (s.held?.length || 0) < 2
                ? '<p class="tm-note is-warn">비교할 이전 달이 없어 부분 집계인지 확인되지 않은 값입니다.</p>' : ''}
            ${s.held?.length ? `<p class="tm-note is-warn">보류: ${s.held.map((p) =>
                `${monthLabel(p.month)} ${fmtValue(p.value)} ${esc(s.unitLabel)}${p.ratio != null
                    ? ` (직전 중앙값의 ${p.ratio < 0.001 ? '0.1% 미만' : `${(p.ratio * 100).toFixed(1)}%`})` : ''}`).join(', ')}
                — 부분 집계로 의심되어 대표값·추이에서 뺐습니다. 확정된 값은 아닙니다.</p>` : ''}
        </div>`;
    };

    const saudiCardHtml = (doc) => {
        const p = doc.points[doc.points.length - 1];
        const share = Number.isFinite(p.share_of_total_goods_export_value)
            ? ` · 전체 상품 수출의 ${(p.share_of_total_goods_export_value * 100).toFixed(1)}%` : '';
        return `<div class="tm-series tm-ref">
            <div class="tm-series-head">
                <span class="tm-flow tm-flow-X">참고</span>
                <span class="tm-src">사우디 통계청 월간 무역 보고서</span>
            </div>
            <div class="tm-latest">
                <strong>${fmtValue(p.value)}</strong> <span class="tm-unit">M SAR</span>
                <span class="tm-when">${monthLabel(p.month)}${p.preliminary ? ' · 잠정' : ''}</span>
            </div>
            <p class="tm-note">석유류 전체 수출 <b>금액</b>${share}. 원유(HS2709) 물량도, 목적국별 값도 아닙니다.</p>
        </div>`;
    };

    // Partners the dashboard's own M49 table (data.js) does not name. Plain
    // M49 = ISO 3166 numeric for these; 899 is Comtrade's "Areas, nes".
    const M49_ISO3 = {
        24: 'AGO', 40: 'AUT', 44: 'BHS', 90: 'SLB', 100: 'BGR', 120: 'CMR', 132: 'CPV',
        178: 'COG', 188: 'CRI', 203: 'CZE', 208: 'DNK', 218: 'ECU', 222: 'SLV', 340: 'HND',
        352: 'ISL', 376: 'ISR', 400: 'JOR', 426: 'LSO', 434: 'LBY', 478: 'MRT', 496: 'MNG',
        512: 'OMN', 516: 'NAM', 558: 'NIC', 591: 'PAN', 598: 'PNG', 620: 'PRT', 702: 'SGP',
        703: 'SVK', 716: 'ZWE', 748: 'SWZ', 752: 'SWE',
    };

    /** [short code for the row, full name for the tooltip] */
    const partnerLabel = (code) => {
        const name = window.ComtradeM49Names?.[code];
        if (name) {
            const full = (typeof resolveCountry === 'function' && resolveCountry(name)?.label) || name;
            return [typeof countryCode === 'function' ? countryCode(name) : name, full];
        }
        if (String(code) === '899') return ['기타', 'Areas, not elsewhere specified'];
        const iso = M49_ISO3[code];
        return iso ? [iso, iso] : [String(code), `M49 ${code}`];
    };

    // The pipeline's verdict when it would not compute a share (bilateral.py).
    const SHARE_REASON = {
        partner_exceeds_world: '세계합계 초과 · 보류',
        observed_sum_exceeds_world: '합계가 세계 초과 · 보류',
        world_total_missing: '세계합계 없음',
        world_total_zero: '세계합계 0',
        unknown_comparison_scope: '범위 불명',
        measurement_missing: '미확보',
        mirror_denominator_not_comparable: '비중 없음',
    };
    const BILATERAL_METRICS = [
        { key: 'trade_value_usd', ko: '금액', fmt: (v) => `${fmtValue(v / 1e6)} M USD` },
        { key: 'net_weight_kg', ko: '중량', fmt: (v) => `${fmtValue(v / 1e6)} 천 톤` },
        { key: 'quantity_bbl', ko: '물량', fmt: (v) => `${fmtValue(v / 1e3)} 천 배럴` },
    ];

    /**
     * One partner table per flow and per metric, as the pipeline computed it.
     * Shares and ranks are the backend's (analysis[metric]): a share it held
     * (partner above the world total) stays held, and tied partners share a
     * rank (1, 1, 3) -- the renderer used to recompute both (#602 A06/A07).
     * A partner with weight but no USD is a row of the weight table, not
     * dropped for lacking the other metric (#602 A07b).
     */
    const bilateralHtml = (part, entry) => {
        const blocks = [];
        const basis = part?.meta?.value_basis && part.meta.value_basis !== 'unknown' ? part.meta.value_basis : '';
        for (const [flow, block] of Object.entries(part?.flows || {})) {
            const tables = [];
            for (const m of BILATERAL_METRICS) {
                const rows = (block?.rows || []).filter((r) => Number.isFinite(r?.metrics?.[m.key]))
                    .sort((a, b) => (a.analysis?.[m.key]?.rank ?? Infinity) - (b.analysis?.[m.key]?.rank ?? Infinity)
                        || b.metrics[m.key] - a.metrics[m.key]);
                if (!rows.length) continue;
                const max = Math.max(...rows.map((r) => r.metrics[m.key])) || 0;
                const list = rows.slice(0, 8).map((r) => {
                    const a = r.analysis?.[m.key] || {};
                    const share = Number.isFinite(a.share_pct) ? `${a.share_pct.toFixed(1)}%`
                        : (SHARE_REASON[a.share_reason] || '—');
                    const value = r.metrics[m.key];
                    const [code, full] = partnerLabel(r.partner);
                    return `<div class="trade-rank-row trade-bar-row${flow === 'M' ? ' is-inbound' : ''}"
                                 title="${FLOW_LABEL[flow] || flow} · ${esc(full)} · ${m.fmt(value)}${a.share_reason ? ` · ${esc(SHARE_REASON[a.share_reason] || a.share_reason)}` : ''}">
                        <span class="tr-i">${a.rank ?? '—'}</span>
                        <span class="tr-dir"></span>
                        <span class="tr-name tr-code">${esc(code)}</span>
                        <span class="tr-bar"><i style="width:${max > 0 ? Math.max(3, (value / max) * 100) : 3}%"></i></span>
                        <span class="tr-pct">${share}</span>
                        <span class="tr-vol">${m.fmt(value)}</span>
                    </div>`;
                }).join('');
                const head = `${FLOW_LABEL[flow] || flow} 상대국 · ${m.ko}${m.key === 'trade_value_usd' && basis ? `(${esc(basis)})` : ''} · ${monthLabel(entry.period)} · HS ${esc(entry.hs)}`;
                tables.push({ m, html: `<p class="trade-rank-group-head">${head}</p><div class="trade-rank-list">${list}</div>` });
            }
            if (!tables.length) continue;
            // Value first; the other metrics fold away unless they are all
            // there is.
            const [first, ...rest] = tables;
            blocks.push(first.html + rest.map((t) => `<details class="tm-metric"><summary>${FLOW_LABEL[flow] || flow} · ${t.m.ko} 기준 순위</summary>${t.html}</details>`).join(''));
        }
        if (!blocks.length) return '';
        return `${blocks.join('')}
            <p class="tm-note">UN Comtrade 보고국 기준${basis ? ` · 금액 ${esc(basis)}` : ''} · 비중·순위는 파이프라인 계산(그 달 세계 합계 대비, 동률은 같은 순위) · 표에 없는 상대국은 0이 아니라 미보고입니다.</p>`;
    };

    const MEASURE = (s) => (/usd|thb|aud|sar/i.test(s.unit) ? '금액' : '물량');
    const comparisonHtml = (list) => {
        const lines = list.slice(0, 3).map(({ flow, a, b, kind, months, gap }) => {
            const who = `${FLOW_LABEL[flow]} · ${esc(a.sourceLabel)} vs ${esc(b.sourceLabel)}`;
            if (kind === 'units') {
                return `${who}: ${MEASURE(a)}(${esc(a.unitLabel)})과 ${MEASURE(b)}(${esc(b.unitLabel)})은 다른 지표라 숫자를 직접 비교하지 않습니다. 둘 다 맞을 수 있습니다.`;
            }
            if (kind === 'basis') {
                return `${who}: 측정 기준이 다릅니다(${basisLabel(a.basis)} / ${basisLabel(b.basis)}). 같은 단위여도 직접 비교하지 않습니다.`;
            }
            if (kind === 'scope') {
                return `${who}: 상품 범위(HS ${esc(a.hs || '?')} / ${esc(b.hs || '?')})가 다르거나 확인되지 않아 같은 단위여도 비교하지 않습니다.`;
            }
            if (kind === 'no_overlap') {
                return `${who}: 겹치는 달이 없어 서로 검증할 수 없습니다 (${monthLabel(a.latest)} / ${monthLabel(b.latest)} 기준).`;
            }
            const pct = (gap * 100).toFixed(gap < 0.1 ? 1 : 0);
            const verdict = gap < 0.05 ? '서로 일치' : gap < 0.2 ? '대체로 비슷' : '크게 다름 — 정의나 집계 범위가 다를 수 있음';
            const lag = a.latest !== b.latest ? ` 최신 값이 다른 건 기준 월이 달라서입니다 (${monthLabel(a.latest)} / ${monthLabel(b.latest)}).` : '';
            return `${who}: 겹치는 ${months.length}개월(${monthLabel(months[0])}~${monthLabel(months[months.length - 1])}) 평균 차이 ${pct}% · ${verdict}.${lag}`;
        });
        return lines.length ? `<div class="tm-compare"><b>출처 비교</b>${lines.map((l) => `<p>${l}</p>`).join('')}</div>` : '';
    };

    const monthlyHtml = (view) => {
        const cards = view.series.slice(0, 6).map((s) => seriesCardHtml(s, view.latest)).join('');
        return `<p class="trade-focus-sub">월별 · 최근 12개월 · 출처마다 따로 표시하며 합산하지 않습니다 · 지도의 노선은 연간 데이터입니다</p>
            ${productNote(view.cid)}
            ${comparisonHtml(view.comparisons || [])}
            ${view.saudi ? saudiCardHtml(view.saudi) : ''}
            ${cards}
            ${view.series.length > 6 ? `<p class="tm-note">최근 갱신 순 6개만 표시 · 나머지 ${view.series.length - 6}개 계열 생략</p>` : ''}
            ${view.dormant ? `<p class="tm-note">2년 넘게 갱신되지 않은 계열 ${view.dormant}개는 표시하지 않았습니다.</p>` : ''}
            ${!view.bilaterals?.length ? missingBilateralNote(view.cid) : ''}
            <div class="tm-bilateral"></div>`;
    };

    // ---- wiring ------------------------------------------------------------

    // The choice follows the user from country to country, as long as the
    // next one has monthly data too.
    let preferred = 'annual';

    const setMode = (card, mode) => {
        const annual = card.querySelector('.tm-annual');
        const monthly = card.querySelector('.tm-monthly');
        if (!annual || !monthly) return;
        annual.hidden = mode !== 'annual';
        monthly.hidden = mode !== 'monthly';
        card.querySelectorAll('.tm-toggle button').forEach((b) => {
            const on = b.dataset.mode === mode;
            b.classList.toggle('is-on', on);
            b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
    };

    /**
     * Called by focusTradeCountry after it renders the country card. Swaps the
     * annual year badge for a 연간 / 월별 toggle once monthly data is known to
     * exist for this commodity and country; otherwise leaves the badge alone.
     */
    const attach = async (card, { commodity, countryName, annualLabel }) => {
        if (!card) return;
        const iso3 = typeof countryCode === 'function' ? countryCode(countryName) : null;
        if (!iso3) return;
        const hs = window.ComtradeHsCodes?.[commodity] || null;
        const m49 = hs ? reporterCodeFor(iso3) : null;
        const token = `${commodity}|${iso3}|${Date.now()}`;
        card.dataset.tmToken = token;
        const alive = () => card.isConnected && card.dataset.tmToken === token;

        const view = MONTHLY_ID[commodity] ? buildView(await loadDocs(), commodity, iso3) : null;
        // The user may have clicked elsewhere while the files loaded.
        if (!alive() || (!view && !m49)) return;

        const badge = card.querySelector('.tm-period-badge');
        const monthly = card.querySelector('.tm-monthly');
        if (!badge || !monthly) return;
        badge.outerHTML = `<div class="tm-toggle" role="group" aria-label="기간 단위">
            <button type="button" data-mode="annual">${esc(annualLabel || '연간')}</button>
            <button type="button" data-mode="monthly">월별${view?.latest ? ` · ${esc(monthLabel(view.latest))}` : ''}</button>
        </div>`;
        const staticHtml = (v) => (v ? monthlyHtml(v)
            : '<p class="trade-focus-sub">월별 · UN Comtrade 보고국 신고 기준 · 지도의 노선은 연간 데이터입니다</p>'
              + productNote(commodity) + missingBilateralNote(commodity));
        monthly.innerHTML = `${m49 ? '<div class="tm-live"></div>' : ''}<div class="tm-static">${staticHtml(view)}</div>`;
        if (typeof wireSparkCharts === 'function') wireSparkCharts(monthly);

        let liveStarted = false;
        const startLive = async () => {
            if (liveStarted || !m49) return;
            liveStarted = true;
            const slot = monthly.querySelector('.tm-live');
            slot.innerHTML = '<p class="tm-note">UN Comtrade 월별 36개월 불러오는 중<span class="inline-spinner" aria-hidden="true"></span><br>처음 여는 국가·품목은 수십 초 걸릴 수 있습니다</p>';
            const data = await loadComtradeSeries(hs, m49);
            if (!alive()) return;
            const label = (typeof resolveCountry === 'function' && resolveCountry(countryName)?.label) || countryName;
            if (!data.X.length && !data.M.length) {
                slot.innerHTML = `<p class="tm-note">${data.failures === 3
                    ? 'UN Comtrade 월별 자료를 지금 불러오지 못했습니다. 잠시 후 다시 눌러 주세요.'
                    : PRODUCT_HS[commodity]
                        ? `최근 ${SERIES_MONTHS}개월 조회 범위에서 표시 가능한 월별 자료를 확보하지 못했습니다.${data.failures ? ` ${data.failures}개 구간 조회 실패.` : ''} 무역량 0 또는 미신고로 단정하지 않습니다.`
                        : `${esc(label)}은(는) 최근 ${SERIES_MONTHS}개월 이 품목을 UN Comtrade에 월별로 신고하지 않았습니다.`}</p>`;
                if (data.failures === 3) liveStarted = false;
                return;
            }
            let range = SERIES_MONTHS;
            const draw = () => {
                slot.innerHTML = liveCardHtml(data, range, label);
                if (typeof wireSparkCharts === 'function') wireSparkCharts(slot);
                slot.querySelectorAll('.tm-range button').forEach((btn) => btn.addEventListener('click', (e) => {
                    e.preventDefault();
                    range = Number(btn.dataset.range);
                    draw();
                }));
            };
            draw();
            // The pipeline's Comtrade preview is a subset of this series; showing
            // both would put the same source on the card twice.
            if (view) {
                const trimmed = { ...view, series: view.series.filter((x) => x.source !== 'comtrade_preview') };
                trimmed.comparisons = compareSources(trimmed.series);
                monthly.querySelector('.tm-static').innerHTML = staticHtml(trimmed);
                if (typeof wireSparkCharts === 'function') wireSparkCharts(monthly.querySelector('.tm-static'));
                if (trimmed.bilaterals?.length) fillBilateral(trimmed.bilaterals);
            }
            const latest = [data.X.at(-1)?.month, data.M.at(-1)?.month, view?.latest].filter(Boolean).sort().at(-1);
            const btn = card.querySelector('.tm-toggle button[data-mode="monthly"]');
            if (btn && latest) btn.textContent = `월별 · ${monthLabel(latest)}`;
        };

        const fillBilateral = async (entries) => {
            const parts = await Promise.all(entries.map((e) => loadPart(e.path)));
            if (!alive()) return;
            const slot = monthly.querySelector('.tm-bilateral');
            if (!slot) return;
            slot.innerHTML = entries.map((e, i) => (parts[i]?.meta?.reporter_iso3 === iso3
                ? bilateralHtml(parts[i], e) : '')).join('');
        };

        const choose = (mode) => {
            setMode(card, mode);
            if (mode === 'monthly') startLive();
        };
        card.querySelectorAll('.tm-toggle button').forEach((b) => b.addEventListener('click', (e) => {
            e.preventDefault();
            preferred = b.dataset.mode;
            choose(preferred);
        }));
        choose(preferred);

        if (view?.bilaterals?.length) fillBilateral(view.bilaterals);
    };

    window.TradeMonthly = {
        attach,
        // exposed for tests
        _internal: { aggregateComtradeMonthly, applyPreviewHold, bilateralEntries, loadComtradeSeries, liveFlowHtml, monthBlocks, reporterCodeFor, liveCardHtml, compareSources, comparisonHtml, MONTHLY_ID, buildView, seriesFromPoints, basisOf, trailing12, isHeld, monthLabel, bilateralHtml, seriesCardHtml, partnerLabel, monthlyHtml },
    };
})();
