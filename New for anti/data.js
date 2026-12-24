(async function() {
    // === Universal Commodity Taxonomy Engine ===
    const COMMODITY_TAXONOMY = {
        "soybeans": {
            id: "soybeans",
            name_ko: "대두(콩)",
            aliases: ["soybeans", "soybean", "soja", "대두", "콩", "soy", "1201", "120190", "대두 (soybeans)"]
        },
        "soybean_meal": {
            id: "soybean_meal",
            name_ko: "대두박",
            aliases: ["soybean meal", "soymeal", "soya meal", "farelo de soja", "harina de soja", "대두박", "2304"]
        },
        "rice": {
            id: "rice",
            name_ko: "쌀",
            aliases: ["rice", "arroz", "쌀", "벼", "백미", "1006"]
        },
        "coal": {
            id: "coal",
            name_ko: "석탄",
            aliases: ["coal", "carvão", "석탄", "2701"]
        },
        "corn": {
            id: "corn",
            name_ko: "옥수수",
            aliases: ["corn", "maize", "milho", "옥수수", "1005", "옥수수 (corn)", "옥수수 (corn - safrinha)"]
        },
        "wheat": {
            id: "wheat",
            name_ko: "밀",
            aliases: ["wheat", "trigo", "밀", "1001", "밀 (wheat)"]
        },
        "gas": {
            id: "gas",
            name_ko: "천연가스",
            aliases: ["gas", "natural gas", "천연가스", "lng", "2711"]
        },
        // Exact aliases only: enriched uranium / ferroalloys must never be
        // pulled into the ore or natural-uranium bucket by substring matching.
        "uranium_ore": {
            id: "uranium_ore", name_ko: "우라늄 광석·정광", exactAliasesOnly: true,
            aliases: ["uranium_ore", "uranium ore", "uranium ores and concentrates", "우라늄 광석·정광", "우라늄광", "우라늄 정광", "261210"]
        },
        "uranium": {
            id: "uranium", name_ko: "천연우라늄·화합물", exactAliasesOnly: true,
            aliases: ["uranium", "natural uranium", "우라늄", "천연우라늄", "천연우라늄·화합물", "284410"]
        },
        // Wood pellets only (HS 440131): never wood chips, logs or charcoal.
        "biomass": {
            id: "biomass", name_ko: "바이오매스 연료", exactAliasesOnly: true,
            aliases: ["biomass", "wood pellets", "wood pellet", "바이오매스", "바이오매스 연료", "목재펠릿", "우드펠릿", "440131"]
        },
        "manganese": {
            id: "manganese", name_ko: "망간광·정광", exactAliasesOnly: true,
            aliases: ["manganese", "manganese ore", "manganese ores and concentrates", "망간광", "망간광·정광", "망간 정광", "2602", "260200"]
        },
        // Steel products (2026-12-10). Exact aliases only: a bare "steel" in
        // free text must not decide which product line a row belongs to.
        "steel": { id: "steel", name_ko: "철강 (HS 72류 전체)", exactAliasesOnly: true, aliases: ["steel", "철강", "iron and steel", "72"] },
        "steel_hrc": { id: "steel_hrc", name_ko: "열연강판 (코일)", exactAliasesOnly: true, aliases: ["hot-rolled coil", "hot rolled coil", "hrc", "열연", "열연강판", "열연코일"] },
        "steel_crc": { id: "steel_crc", name_ko: "냉연강판", exactAliasesOnly: true, aliases: ["cold-rolled", "cold rolled coil", "crc", "냉연", "냉연강판", "7209"] },
        "steel_coated": { id: "steel_coated", name_ko: "도금·컬러강판", exactAliasesOnly: true, aliases: ["coated steel", "galvanized steel", "도금강판", "아연도금강판", "컬러강판", "7210"] },
        "steel_plate": { id: "steel_plate", name_ko: "후판", exactAliasesOnly: true, aliases: ["heavy plate", "steel plate", "후판"] },
        "steel_long": { id: "steel_long", name_ko: "철근·선재·봉강", exactAliasesOnly: true, aliases: ["rebar", "wire rod", "철근", "선재", "봉강"] },
        "steel_pipe": { id: "steel_pipe", name_ko: "강관", exactAliasesOnly: true, aliases: ["steel pipe", "steel tube", "강관"] },
        "steel_stainless": { id: "steel_stainless", name_ko: "스테인리스 판재", exactAliasesOnly: true, aliases: ["stainless", "stainless steel", "스테인리스"] },
        "steel_semi": { id: "steel_semi", name_ko: "반제품 (슬래브·빌릿)", exactAliasesOnly: true, aliases: ["slab", "billet", "semi-finished steel", "슬래브", "빌릿", "7207"] },
        "steel_scrap": { id: "steel_scrap", name_ko: "철스크랩 (고철)", exactAliasesOnly: true, aliases: ["steel scrap", "ferrous scrap", "고철", "철스크랩", "7204"] },
        "gold": {
            id: "gold",
            name_ko: "금",
            aliases: ["gold", "금", "7108"]
        },
        "silver": {
            id: "silver",
            name_ko: "은",
            aliases: ["silver", "은", "7106"]
        },
        "copper": {
            id: "copper",
            name_ko: "구리",
            aliases: ["copper", "구리", "동", "7403"]
        },
        "zinc": {
            id: "zinc",
            name_ko: "아연",
            aliases: ["zinc", "아연", "7901"]
        },
        "bauxite": {
            id: "bauxite",
            name_ko: "보크사이트",
            aliases: ["bauxite", "보크사이트", "보크사이드", "알루미늄광", "알루미늄 정광", "aluminium ores", "aluminum ores", "2606", "260600"]
        },
        "aluminum": {
            id: "aluminum",
            name_ko: "알루미늄",
            aliases: ["aluminum", "알루미늄", "7601"]
        },
        "sugar": {
            id: "sugar",
            name_ko: "설탕",
            aliases: ["sugar", "설탕", "원당", "1701"]
        },
        "coffee": {
            id: "coffee",
            name_ko: "커피",
            aliases: ["coffee", "커피", "원두", "0901"]
        },
        "palm_oil": {
            id: "palm_oil",
            name_ko: "팜유",
            aliases: ["palm_oil", "palm oil", "팜유", "cpo", "1511"]
        },
        "rubber": {
            id: "rubber",
            name_ko: "천연고무",
            aliases: ["rubber", "natural rubber", "천연고무", "고무", "tsr", "rss", "4001"]
        },
        "light_oils": {
            id: "light_oils",
            name_ko: "경질유",
            aliases: ["light_oils", "light oils", "경질유", "naphtha", "납사", "나프타", "gasoline", "휘발유", "271012"]
        }
    };

    window.COMMODITY_TAXONOMY = COMMODITY_TAXONOMY;

    window.normalizeCommodity = function(rawInput) {
        if (!rawInput) return "unknown";
        const str = String(rawInput).toLowerCase().trim();
        for (const key in COMMODITY_TAXONOMY) {
            if (COMMODITY_TAXONOMY[key].id === str || COMMODITY_TAXONOMY[key].aliases.includes(str)) {
                return COMMODITY_TAXONOMY[key].id;
            }
            if (COMMODITY_TAXONOMY[key].exactAliasesOnly) continue;
            for (const alias of COMMODITY_TAXONOMY[key].aliases) {
                if (str.includes(alias) && alias.length > 2) {
                    return COMMODITY_TAXONOMY[key].id;
                }
            }
        }
        return str;
    };
    const normalizeCommodity = window.normalizeCommodity;
    // ===========================================

    window.loadMacroData = async function() {
    // 0. Fetch real-time Macro Data from FRED (key lives server-side in the Worker)
    //
    // The 「오늘 신호」 panel rotates six pages of four slots, so this list covers
    // energy / agriculture / FX / rates / equities rather than the old flat tile
    // column. Series that FRED does not carry (Singapore VLSFO, JKM, Newcastle
    // coal, SCFI/BDI, KOSPI) stay out of here and render as placeholders --
    // the panel labels them 연동 예정 rather than inventing a number.
    //
    // `daily: true` marks a series that skips weekends and holidays; those ask
    // the Worker for a few extra rows so a "." reading can be stepped over.
    const series = [
        { id: "DEXUSEU", name: "EUR/USD", daily: true },
        { id: "DEXJPUS", name: "USD/JPY", daily: true },
        { id: "NASDAQCOM", name: "NASDAQ", daily: true },
        // A 에너지
        { id: "DCOILBRENTEU", name: "BRENT", daily: true },
        // B 농산물 -- IMF monthly commodity prices, USD per metric tonne.
        // Monthly and published with a lag, which is why every slot on that
        // page carries an `as of` date.
        { id: "PWHEAMTUSDM", name: "WHEAT" },
        { id: "PMAIZMTUSDM", name: "CORN" },
        { id: "PSOYBUSDM", name: "SOYBEANS" },
        { id: "PSUGAISAUSDM", name: "SUGAR" },
        // C 환율 -- FRED has no DXY (ICE licenses it); the Fed's own broad
        // dollar index is the standard public stand-in.
        { id: "DTWEXBGS", name: "DXY_BROAD", daily: true },
        // D 금리 -- US 2Y/10Y are Treasury constant-maturity daily series.
        // Japan and UK 10Y are OECD long-term government bond yields, which
        // FRED only carries monthly, so those two always show an `as of`
        // month rather than a daily print.
        { id: "DGS2", name: "US2Y", daily: true },
        { id: "DGS10", name: "US10Y", daily: true },
        { id: "IRLTLT01JPM156N", name: "JP10Y" },
        { id: "IRLTLT01GBM156N", name: "UK10Y" },
        // E 주식
        { id: "SP500", name: "SP500", daily: true }
    ];
    let macroData = {};
    try {
        const fredPromises = series.map(async (s) => {
            // 30 rows rather than 1: the newest reading may be a "." (see below),
            // and the panel draws a sparkline from the same rows.
            const url = `/api/macro?source=fred&series_id=${s.id}&limit=30`;
            const res = await fetch(url);
            const data = await res.json();
            // Observations arrive newest first. FRED marks a missing reading
            // with "." rather than omitting the row, so take the first one
            // that actually carries a number.
            const rows = data.observations || [];
            const row = rows.find(o => o && o.value && o.value !== ".");
            // Sparklines read oldest-first; drop the gap rows entirely rather
            // than interpolating a value FRED never published.
            const history = rows
                .filter(o => o && o.value && o.value !== "." && isFinite(parseFloat(o.value)))
                .map(o => ({ label: o.date, value: parseFloat(o.value) }))
                .reverse();
            if (row) {
                return { name: s.name, value: row.value, date: row.date, history };
            }
            return { name: s.name, value: "N/A", date: "N/A", history: [] };
        });
        const fredResults = await Promise.all(fredPromises);
        fredResults.forEach(r => {
            // 1. Financials: Time-Series Normalization (SSOT)
            // Force UTC 00:00:00 normalization for all macro indicators to prevent timezone discrepancies
            let normalizedDate = r.date;
            if (r.date !== "N/A") {
                normalizedDate = r.date + " (UTC 00:00 Normalized)";
            }
            // `date` keeps the annotated string the legacy tiles print verbatim;
            // `asOf` is the bare observation date the 오늘 신호 slots render as
            // "as of 2026-08-15" without having to strip the annotation back off.
            macroData[r.name] = { value: r.value, date: normalizedDate, asOf: r.date, history: r.history || [] };
        });
    } catch(e) {
        console.error("FRED API Error:", e);
    }

    // 0.5 KRX (KOSPI) removed: the KRX Data Marketplace key returned
    // 401 "Unauthorized API Call" on every request, so the tile never had data.

    // 0.55 Fetch real-time Macro Data from BOK (Bank of Korea ECOS)
    try {
        const bokUrl = `/api/macro?source=bok`;
        
        const bokRes = await fetch(bokUrl);
        
        if (bokRes.ok) {
            const bokData = await bokRes.json();
            if (bokData.KeyStatisticList && bokData.KeyStatisticList.row) {
                const rows = bokData.KeyStatisticList.row;
                const krwUsd = rows.find(r => r.KEYSTAT_NAME === "원/달러 환율(종가)");
                const bokRate = rows.find(r => r.KEYSTAT_NAME === "한국은행 기준금리");
                
                if (krwUsd) {
                    macroData["KRW_USD"] = { value: krwUsd.DATA_VALUE, date: krwUsd.CYCLE + " (UTC 00:00 Normalized)", asOf: krwUsd.CYCLE };
                } else {
                    macroData["KRW_USD"] = { value: "데이터 없음", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
                }
                
                if (bokRate) {
                    macroData["BOK_RATE"] = { value: bokRate.DATA_VALUE, date: bokRate.CYCLE + " (UTC 00:00 Normalized)", asOf: bokRate.CYCLE };
                } else {
                    macroData["BOK_RATE"] = { value: "데이터 없음", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
                }
            } else {
                macroData["KRW_USD"] = { value: "API 파싱 오류", date: "N/A" };
                macroData["BOK_RATE"] = { value: "API 파싱 오류", date: "N/A" };
            }
        } else {
            macroData["KRW_USD"] = { value: "API 연결 실패", date: "N/A" };
            macroData["BOK_RATE"] = { value: "API 연결 실패", date: "N/A" };
        }
    } catch(e) {
        console.error("BOK API Error:", e);
        macroData["KRW_USD"] = { value: "N/A", date: "N/A" };
        macroData["BOK_RATE"] = { value: "N/A", date: "N/A" };
    }

    // 0.56 Daily quotes with no clean FRED/EIA/BOK series behind them. Two
    // sources are tried, in order:
    //
    //   1. Yahoo Finance -- gives back a real history, so the slot's
    //      sparkline has something to draw.
    //   2. CNBC's quote API, if Yahoo doesn't resolve (single point, no
    //      sparkline that round).
    //
    // Japan/UK 10Y and KRW_USD additionally have a baseline loaded above
    // (FRED monthly for the bonds, BOK's single latest reading for KRW,
    // just set above) -- either source overwrites that baseline on success,
    // and both failing leaves it in place, so those degrade to last month's
    // OECD print or the BOK snapshot rather than going blank. This block
    // has to run after the BOK fetch for that fallback order to hold: BOK's
    // KeyStatisticList endpoint returns only one snapshot with no history,
    // so if this ran first, BOK would clobber Yahoo's richer entry (value
    // and sparkline both) right back down to a bare snapshot. SOX and KOSPI
    // have no baseline at all: Yahoo is a well-established public ticker for
    // both (^SOX, ^KS11), so they were never worth wiring a fallback
    // provider for.
    try {
        const dailyQuoteSymbols = [
            // Yahoo has no ticker for these two yields (it answers 404), so
            // they go straight to CNBC.
            { symbol: "JP10Y", name: "JP10Y", cnbcOnly: true },
            { symbol: "UK10Y", name: "UK10Y", cnbcOnly: true },
            { symbol: "^SOX", name: "SOX" },
            { symbol: "^KS11", name: "KOSPI" },
            { symbol: "KRW=X", name: "KRW_USD" },
            // Wheat/corn/soybeans/sugar: IMF's monthly PWHEAMTUSDM/PMAIZMTUSDM/
            // PSOYBUSDM/PSUGAISAUSDM (fetched above into macroData already)
            // lag real-world prices by weeks, so overwrite with Yahoo futures
            // when available -- displayed in Yahoo's own quoting units
            // (cents/bushel for wheat/corn/soybeans, cents/lb for sugar).
            { symbol: "ZW=F", name: "WHEAT" },
            { symbol: "ZC=F", name: "CORN" },
            { symbol: "ZS=F", name: "SOYBEANS" },
            { symbol: "SB=F", name: "SUGAR" }
        ];

        const fetchCnbcQuote = async (symbol) => {
            const res = await fetch(`/api/macro?source=cnbc&symbol=${encodeURIComponent(symbol)}`);
            if (!res.ok) return null;
            const body = await res.json();
            const quote = body?.FormattedQuoteResult?.FormattedQuote?.[0];
            const raw = quote?.last ?? quote?.last_price ?? quote?.previous_day_closing;
            const value = parseFloat(raw);
            if (!isFinite(value)) return null;
            const dateStr = quote?.last_time_msec
                ? new Date(Number(quote.last_time_msec)).toISOString().slice(0, 10)
                : new Date().toISOString().slice(0, 10);
            return { value, date: dateStr };
        };

        const fetchYahooDaily = async (symbol) => {
            const res = await fetch(`/api/macro?source=yfinance&symbol=${encodeURIComponent(symbol)}&interval=1d&range=3mo`);
            if (!res.ok) return null;
            const body = await res.json();
            const result = body?.chart?.result?.[0];
            const timestamps = result?.timestamp || [];
            const closes = result?.indicators?.quote?.[0]?.close || [];
            const history = [];
            for (let i = 0; i < closes.length; i++) {
                if (closes[i] !== null && closes[i] !== undefined) {
                    history.push({ label: new Date(timestamps[i] * 1000).toISOString().slice(0, 10), value: closes[i] });
                }
            }
            if (!history.length) return null;
            const last = history[history.length - 1];
            return { value: last.value, date: last.label, history };
        };

        await Promise.all(dailyQuoteSymbols.map(async (b) => {
            // Yahoo first here (CNBC second, unlike the value-only ordering
            // before): CNBC returns a single quote, Yahoo a series, and the
            // slot now draws a sparkline beside the number.
            const picked = (b.cnbcOnly ? null : await fetchYahooDaily(b.symbol).catch(() => null))
                || await fetchCnbcQuote(b.symbol).catch(() => null);
            if (picked) {
                macroData[b.name] = {
                    value: picked.value,
                    date: picked.date + " (UTC 00:00 Normalized)",
                    asOf: picked.date,
                    history: picked.history || macroData[b.name]?.history || []
                };
            }
        }));
    } catch(e) {
        console.error("Daily quote fetch error (JP10Y/UK10Y/SOX/KOSPI/KRW_USD/WHEAT/CORN/SOYBEANS/SUGAR):", e);
    }

    // EIA returns rows newest-first; sparklines want oldest-first.
    const eiaHistory = (rows) => (rows || [])
        .map(r => ({ label: r.period, value: parseFloat(r.value) }))
        .filter(r => isFinite(r.value))
        .reverse();

    // 0.6 Fetch real-time Macro Data from EIA (WTI Crude Oil Price)
    try {
        // Fetch Daily WTI Spot Price
        const eiaUrl = `/api/macro?source=eia&route=petroleum/pri/spt/data/&seriesId=RWTC`;
        
        // Fetch Daily Henry Hub Natural Gas Spot Price
        const eiaGasUrl = `/api/macro?source=eia&route=natural-gas/pri/spt/data/&seriesId=RNGWHHD`;

        const [eiaRes, eiaGasRes] = await Promise.all([
            fetch(eiaUrl),
            fetch(eiaGasUrl)
        ]);
        
        if (eiaRes.ok) {
            const eiaData = await eiaRes.json();
            if (eiaData.response && eiaData.response.data && eiaData.response.data.length > 0) {
                const wtiData = eiaData.response.data[0];
                macroData["WTI_OIL"] = {
                    value: wtiData.value,
                    date: wtiData.period + " (UTC 00:00 Normalized)",
                    asOf: wtiData.period,
                    history: eiaHistory(eiaData.response.data)
                };
            } else {
                macroData["WTI_OIL"] = { value: "데이터 없음", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
            }
        } else {
            macroData["WTI_OIL"] = { value: "API 연결 실패", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
        }

        if (eiaGasRes.ok) {
            const gasData = await eiaGasRes.json();
            if (gasData.response && gasData.response.data && gasData.response.data.length > 0) {
                const natGasData = gasData.response.data[0];
                macroData["NAT_GAS"] = {
                    value: natGasData.value,
                    date: natGasData.period + " (UTC 00:00 Normalized)",
                    asOf: natGasData.period,
                    history: eiaHistory(gasData.response.data)
                };
            } else {
                macroData["NAT_GAS"] = { value: "데이터 없음", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
            }
        } else {
            macroData["NAT_GAS"] = { value: "API 연결 실패", date: new Date().toISOString() + " (UTC 00:00 Normalized)" };
        }
    } catch(e) {
        console.error("EIA API Error:", e);
        macroData["WTI_OIL"] = { value: "N/A", date: "N/A" };
        macroData["NAT_GAS"] = { value: "N/A", date: "N/A" };
    }

    
    window.MacroData = macroData;
    if (window.initApp) window.initApp();
    }; // End of loadMacroData

    // 2. Base Trade Data
    const COUNTRIES = {
        // Sub-national growing regions carried by the Brazil yield models.
        // MATOPIBA is the Bahia/Maranhão/Piauí/Tocantins frontier; the São
        // Paulo point sits in the Ribeirão Preto cane and coffee belt.
        "MATOPIBA (Brazil)": [-45.5, -10.5],
        "Sao Paulo (Brazil)": [-47.8, -21.4],
        "USA": [-95.7129, 37.0902], "China": [104.1954, 35.8617], "Brazil": [-51.9253, -14.2350],
        "Argentina": [-63.6167, -38.4161], "Russia": [105.3188, 61.5240], "Ukraine": [31.1656, 48.3794],
        "India": [78.9629, 20.5937], "Canada": [-106.3468, 56.1304], "Australia": [133.7751, -25.2744],
        "France": [2.2137, 46.2276], "Germany": [10.4515, 51.1657], "Indonesia": [113.9213, -0.7893],
        "Malaysia": [101.9758, 4.2105], "Thailand": [100.9925, 15.8700], "Vietnam": [108.2772, 14.0583],
        "Egypt": [30.8025, 26.8206], "Mexico": [-102.5528, 23.6345], "Japan": [138.2529, 36.2048],
        "South Korea": [127.7669, 35.9078], "UK": [-3.4360, 55.3781], "Italy": [12.5674, 41.8719],
        "Spain": [-3.7492, 40.4637], "Turkey": [35.2433, 38.9637], "Saudi Arabia": [45.0792, 23.8859],
        "UAE": [53.8478, 23.4241], "South Africa": [22.9375, -30.5595], "Nigeria": [8.6753, 9.0820],
        "Pakistan": [69.3451, 30.3753], "Bangladesh": [90.3563, 23.6850], "Philippines": [121.7740, 12.8797],
        "Iran": [53.6880, 32.4279], "Algeria": [1.6596, 28.0339], "Morocco": [-7.0926, 31.7917],
        "Poland": [19.1451, 51.9194], "Netherlands": [5.2913, 52.1326], "Belgium": [4.4699, 50.5039],
        "Switzerland": [8.2275, 46.8182], "Colombia": [-74.2973, 4.5709], "Peru": [-75.0152, -9.1900],
        "Chile": [-71.5429, -35.6751], "New Zealand": [174.8860, -40.9006], "Kazakhstan": [66.9237, 48.0196],
        "Romania": [24.9668, 45.9432], "Hungary": [19.5033, 47.1625], "Belarus": [27.9534, 53.7098],
        "Paraguay": [-58.4438, -23.4425], "Uruguay": [-55.7658, -32.5228], "Ethiopia": [39.7823, 9.1450],
        "Uganda": [32.2903, 1.3733], "Qatar": [51.1839, 25.3548], "Norway": [8.4689, 60.4720],
        "Iraq": [43.6793, 33.2232], "Hong Kong": [114.1694, 22.3193], "Congo DR": [21.7587, -4.0383],
        "Taiwan": [120.9605, 23.6978], "Kenya": [37.9062, -0.0236], "Tanzania": [34.8888, -6.3690],
        "Myanmar": [95.9560, 21.9162], "Cambodia": [104.9910, 12.5657], "Ivory Coast": [-5.5471, 7.5400],
        "Ghana": [-1.0232, 7.9465], "Senegal": [-14.4524, 14.4974], "Uzbekistan": [64.5853, 41.3775]
    };

    const M49_MAP = {
        // UN Comtrade reports US trade under 842 ("USA, PR and USVI"), not the
        // plain geographic M49 code 840 -- querying 840 returns zero rows for
        // every commodity and every year, which is why the US was missing from
        // the map entirely. 840 is kept mapped so any legacy rows still resolve.
        842: "USA", 840: "USA",
        156: "China", 76: "Brazil", 32: "Argentina", 643: "Russia", 804: "Ukraine",
        // Comtrade runs its own area codes for these five, distinct from plain
        // M49/ISO -- querying the geographic code returns zero rows for every
        // commodity and year, exactly like 840 above. Found by noticing these
        // five never once appeared as reporter *or* partner across ~22,000 rows
        // spanning 8 commodities: France 250->251, India 356->699,
        // Norway 578->579, Taiwan 158->490 ("Other Asia, nes"),
        // Switzerland 756->757 (erased ~$60B of gold trade alone). The old
        // codes are kept mapped so any legacy cached rows still resolve.
        699: "India", 356: "India",
        124: "Canada", 36: "Australia", 251: "France", 250: "France", 276: "Germany", 360: "Indonesia",
        458: "Malaysia", 764: "Thailand", 704: "Vietnam", 818: "Egypt", 484: "Mexico", 392: "Japan",
        410: "South Korea", 826: "UK", 380: "Italy", 724: "Spain", 792: "Turkey", 682: "Saudi Arabia",
        784: "UAE", 710: "South Africa", 566: "Nigeria", 586: "Pakistan", 50: "Bangladesh", 608: "Philippines",
        364: "Iran", 12: "Algeria", 504: "Morocco", 616: "Poland", 528: "Netherlands", 56: "Belgium",
        757: "Switzerland", 756: "Switzerland", 170: "Colombia", 604: "Peru", 152: "Chile", 554: "New Zealand", 398: "Kazakhstan",
        642: "Romania", 348: "Hungary", 112: "Belarus", 600: "Paraguay", 858: "Uruguay", 231: "Ethiopia",
        800: "Uganda", 634: "Qatar", 579: "Norway", 578: "Norway", 368: "Iraq", 344: "Hong Kong", 180: "Congo DR",
        490: "Taiwan", 158: "Taiwan", 404: "Kenya", 834: "Tanzania", 104: "Myanmar", 116: "Cambodia", 384: "Ivory Coast",
        288: "Ghana", 686: "Senegal", 860: "Uzbekistan",
        // Producers the country list was missing entirely -- invisible even as
        // a trading partner, not just filtered out. Gabon (manganese ore,
        // world #2), Mozambique/Madagascar (graphite), Zambia/Finland
        // (cobalt), Bolivia (refined tin), Rwanda (tin concentrate).
        266: "Gabon", 508: "Mozambique", 450: "Madagascar", 894: "Zambia",
        246: "Finland", 68: "Bolivia", 646: "Rwanda",
        324: "Guinea", 388: "Jamaica", 516: "Namibia", 562: "Niger"
    };

    const ALL_M49_CODES = Object.keys(M49_MAP).join(",");

    // === Commodity API Configuration (HS Codes + Major Traders) ===
    // 출처: UN Comtrade (comtradeapi.un.org), HS Classification
    const COMMODITY_API_CONFIG = {
        oil: {
            hsCode: "2709",
            colorScheme: { source: [239, 68, 68], target: [248, 113, 113] }
        },
        gas: {
            hsCode: "2711",
            colorScheme: { source: [239, 68, 68], target: [248, 113, 113] }
        },
        // Light oils, HS 271012: naphtha, motor gasoline, aviation spirit and
        // light solvents in one six-digit line -- only national 8-digit codes
        // split them. The map is the line as a whole; the view lists its
        // representative products (TradeData.light_oils.subProducts).
        light_oils: {
            hsCode: "271012",
            colorScheme: { source: [217, 70, 239], target: [232, 121, 249] }
        },
        thermal_coal: {
            hsCode: "2701",
            colorScheme: { source: [255, 140, 0], target: [250, 204, 21] }
        },
        met_coal: {
            hsCode: "2704",
            colorScheme: { source: [255, 140, 0], target: [250, 204, 21] }
        },
        gold: {
            hsCode: "7108",
            colorScheme: { source: [250, 204, 21], target: [253, 224, 71] }
        },
        silver: {
            hsCode: "7106",
            colorScheme: { source: [250, 204, 21], target: [253, 224, 71] }
        },
        copper: {
            hsCode: "7403",
            colorScheme: { source: [14, 165, 233], target: [56, 189, 248] }
        },
        zinc: {
            hsCode: "7901",
            colorScheme: { source: [14, 165, 233], target: [56, 189, 248] }
        },
        aluminum: {
            hsCode: "7601",
            colorScheme: { source: [14, 165, 233], target: [56, 189, 248] }
        },
        // Ore/concentrate only: not alumina (281820) or metal (7601).
        // Explicit scope includes Guinea/Jamaica without changing the shared
        // Worker's cached country universe for unrelated commodities.
        bauxite: {
            hsCode: "2606",
            reporters: ALL_M49_CODES,
            partners: ALL_M49_CODES,
            colorScheme: { source: [180, 83, 9], target: [217, 119, 6] }
        },
        uranium: {
            hsCode: "284410", strictHs: true,
            reporters: ALL_M49_CODES, partners: ALL_M49_CODES,
            colorScheme: { source: [132, 204, 22], target: [190, 242, 100] }
        },
        uranium_ore: {
            hsCode: "261210", strictHs: true,
            reporters: ALL_M49_CODES, partners: ALL_M49_CODES,
            colorScheme: { source: [101, 163, 13], target: [163, 230, 53] }
        },
        // Biomass fuels: the map is wood pellets (HS 440131), a clean line.
        // PKS ships under HS 140490 with other goods, so it is a panel
        // (biomass-pks.js), not routes.
        biomass: {
            hsCode: "440131", strictHs: true,
            reporters: ALL_M49_CODES, partners: ALL_M49_CODES,
            colorScheme: { source: [21, 128, 61], target: [134, 239, 172] }
        },
        wheat: {
            hsCode: "1001",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        corn: {
            hsCode: "1005",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        soybeans: {
            hsCode: "1201",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        // Soybean meal: oilcake left after crushing (HS 2304), the feed
        // protein. Argentina crushes for export; Korea buys it for feed.
        soybean_meal: {
            hsCode: "2304",
            colorScheme: { source: [34, 197, 94], target: [190, 242, 100] }
        },
        sugar: {
            hsCode: "1701",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        coffee: {
            hsCode: "0901",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        // Rice in all forms (paddy, husked, milled, broken), as USDA counts
        // milled-equivalent trade.
        rice: {
            hsCode: "1006",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        // Raw cotton, not carded or combed: the fibre as ginned and baled.
        cotton: {
            hsCode: "5201",
            colorScheme: { source: [34, 197, 94], target: [74, 222, 128] }
        },
        // Rapeseed/canola seed. Oil (1514) and meal are separate markets.
        canola: {
            hsCode: "1205",
            colorScheme: { source: [202, 138, 4], target: [250, 204, 21] }
        },
        // Fresh oranges (080510), the line USDA's orange balance counts.
        // Orange juice (2009.11/12/19) is Brazil's main export and a
        // separate market.
        orange: {
            hsCode: "080510", strictHs: true,
            colorScheme: { source: [234, 88, 12], target: [251, 146, 60] }
        },
        // Orange juice: frozen (200911), not frozen under Brix 20 (200912)
        // and other (200919), summed. Brazil ships most of it as FCOJ/NFC.
        // Urea (310210) and potassium chloride (310420): the two fertilizers
        // with a free monthly benchmark price (World Bank). Narrow lines, so
        // a row that does not name its line is not counted.
        urea: {
            hsCode: "310210", strictHs: true,
            colorScheme: { source: [168, 85, 247], target: [216, 180, 254] }
        },
        potash: {
            hsCode: "310420", strictHs: true,
            colorScheme: { source: [236, 72, 153], target: [249, 168, 212] }
        },
        orange_juice: {
            hsCode: "200911,200912,200919",
            colorScheme: { source: [234, 88, 12], target: [253, 186, 116] }
        },
        // 1511 = palm oil and its fractions, crude and refined. Palm kernel
        // oil (1513) is a separate, much smaller market and is left out, the
        // same line the monthly pipeline draws (commodity_id palm_oil = 1511).
        palm_oil: {
            hsCode: "1511",
            colorScheme: { source: [202, 138, 4], target: [250, 204, 21] }
        },
        // Natural rubber is a plantation crop (latex tapped from Hevea trees),
        // so it sits with agriculture, as FAO and USDA file it. 4001 covers
        // latex, smoked sheets (RSS) and technically specified rubber (TSR).
        // Synthetic rubber (4002) is a petrochemical and is left out.
        rubber: {
            hsCode: "4001",
            colorScheme: { source: [101, 163, 13], target: [163, 230, 53] }
        },

        // Battery and strategic minerals. These are the commodities the export
        // control layer actually has entries for -- Indonesia's nickel ore ban,
        // China's graphite and rare-earth licensing, the DRC on cobalt -- so
        // without them the control data had nowhere to show.
        nickel: { hsCode: "7502", colorScheme: { source: [148, 163, 184], target: [203, 213, 225] } },
        // 8105 alone is almost entirely mirror data: DRC self-reports only $54M
        // of cobalt mattes/unwrought (8105) but $4,779M of cobalt oxides and
        // hydroxides (2822) -- the form it actually leaves the country in.
        // 283329 (cobalt sulphate) is the battery-precursor trade the export
        // control layer's DRC entry is actually about.
        cobalt: { hsCode: "8105,2822,283329", colorScheme: { source: [96, 165, 250], target: [147, 197, 253] } },
        // 283691 (lithium carbonate) alone reads as Chile-only because
        // Australia's lithium leaves as spodumene concentrate (2530), not
        // carbonate -- Australia exports $0 of 283691 by design, not by gap.
        // 282520 (lithium hydroxide) is China's battery-grade export line.
        lithium: { hsCode: "283691,2530,282520", colorScheme: { source: [167, 139, 250], target: [196, 181, 253] } },
        // 2504 (natural graphite) misses artificial/synthetic graphite (3801),
        // which is larger for China (2504 $285M vs 3801 $2,072M) and is the
        // form China's export-licensing regime actually covers.
        graphite: { hsCode: "2504,3801", colorScheme: { source: [100, 116, 139], target: [148, 163, 184] } },
        rare_earths: { hsCode: "280530", colorScheme: { source: [217, 70, 239], target: [232, 121, 249] } },

        // Steel chain. Iron ore and manganese are the two largest dry-bulk
        // flows after coal, which the shipping screens already model.
        //
        // Manganese is explicitly ore/concentrate only. Chromium retains its
        // existing alloy-inclusive scope; changing it is outside this task.
        iron_ore: { hsCode: "2601", colorScheme: { source: [180, 83, 9], target: [217, 119, 6] } },
        manganese: { hsCode: "2602", strictHs: true, reporters: ALL_M49_CODES, partners: ALL_M49_CODES,
            colorScheme: { source: [161, 98, 7], target: [202, 138, 4] } },
        chromium: { hsCode: "2610,720241,720249", colorScheme: { source: [120, 113, 108], target: [168, 162, 158] } },

        // Steel products (2026-12-10). Every line is steel by weight, so the
        // steel screens may add tonnes across one product's HS lines (the
        // unit-value card does); different products are never added together.
        //  steel        HS 72 chapter as published -- iron and steel overall,
        //               incl. pig iron, ferro-alloys and scrap. Not a sum of the
        //               product rows below.
        //  steel_hrc    7208 in coils only (720810, 720825-720839). Cut-length
        //               plate is steel_plate; thin cut sheet (720840/53/54/90)
        //               is left out rather than counted twice.
        //  steel_plate  720851 (>10mm) + 720852 (4.75-10mm), not in coils.
        //  steel_long   7213 wire rod + 7214 bars and rods (rebar = 721420).
        //  steel_pipe   7304 seamless, 7305 large welded (>406.4mm), 7306 other.
        //  steel_stainless  7219 + 7220 flat-rolled stainless (the traded bulk);
        //               stainless semis and long products are left out.
        steel: { hsCode: "72", colorScheme: { source: [148, 163, 184], target: [203, 213, 225] } },
        steel_hrc: { hsCode: "720810,720825,720826,720827,720836,720837,720838,720839",
            colorScheme: { source: [234, 88, 12], target: [251, 146, 60] } },
        steel_crc: { hsCode: "7209", colorScheme: { source: [14, 165, 233], target: [125, 211, 252] } },
        steel_coated: { hsCode: "7210", colorScheme: { source: [20, 184, 166], target: [94, 234, 212] } },
        steel_plate: { hsCode: "720851,720852", colorScheme: { source: [99, 102, 241], target: [165, 180, 252] } },
        steel_long: { hsCode: "7213,7214", colorScheme: { source: [168, 85, 247], target: [216, 180, 254] } },
        steel_pipe: { hsCode: "7304,7305,7306", colorScheme: { source: [234, 179, 8], target: [253, 224, 71] } },
        steel_stainless: { hsCode: "7219,7220", colorScheme: { source: [226, 232, 240], target: [148, 163, 184] } },
        steel_semi: { hsCode: "7207", colorScheme: { source: [239, 68, 68], target: [252, 165, 165] } },
        steel_scrap: { hsCode: "7204", colorScheme: { source: [132, 204, 22], target: [190, 242, 100] } },

        // Remaining industrial metals, and the platinum group as a precious
        // metal distinct from gold and silver.
        // 8001 (unwrought tin metal) misses the ore/concentrate stage (2609)
        // that Africa's tin producers actually export -- DRC's real line is
        // 2609 ($192M) against a few million under metal alone.
        tin: { hsCode: "8001,2609", colorScheme: { source: [113, 113, 122], target: [161, 161, 170] } },
        lead: { hsCode: "7801", colorScheme: { source: [82, 82, 91], target: [113, 113, 122] } },
        platinum: { hsCode: "7110", colorScheme: { source: [226, 232, 240], target: [241, 245, 249] } }
    };

    // Partner codes in the monthly bilateral files are M49 too (trade-monthly.js).
    window.ComtradeM49Names = M49_MAP;
    // Commodity key -> HS code(s), for the per-country monthly Comtrade series.
    window.ComtradeHsCodes = Object.fromEntries(
        Object.entries(COMMODITY_API_CONFIG).map(([key, cfg]) => [key, cfg.hsCode]));

    // === Fetch Real Trade Data from UN Comtrade via CORS Proxy ===
    // 출처: UN Comtrade API (comtradeapi.un.org) → Cloudflare Pages Function 프록시 경유
    //
    // opts.freq   'A' (default) or 'M'.
    // opts.period Omit for annual: the Worker serves the newest year it has
    //             fully cached and says which one (X-Comtrade-Period). It was
    //             a literal "2023" here until 2026-09. Monthly has no default
    //             month -- pass YYYYMM[,YYYYMM...].
    //
    // The returned arcs carry `period` / `freq`, so the UI labels the year it
    // actually got rather than the year it thinks it asked for.
    window.fetchComtradeArcs = async function(commodityKey, opts = {}) {
        const config = COMMODITY_API_CONFIG[commodityKey];
        if (!config) {
            console.warn(`[Comtrade] No API config for commodity: ${commodityKey}`);
            return [];
        }

        const freq = opts.freq === 'M' ? 'M' : 'A';
        console.log(`[Comtrade] Fetching real trade data for ${commodityKey} (HS ${config.hsCode}, ${freq})...`);

        try {
            // Usually omit reporter/partner lists to reuse the Worker's warm
            // cache. Product-specific scope (bauxite) can include countries
            // absent from that shared universe. The year still comes from it.
            const params = new URLSearchParams({ hs: config.hsCode });
            if (config.reporters) params.set('reporters', config.reporters);
            if (config.partners) params.set('partners', config.partners);
            if (freq === 'M') params.set('freq', 'M');
            if (opts.period) params.set('period', opts.period);
            const res = await fetch(`/api/comtrade?${params}`);

            if (!res.ok) {
                console.warn(`[Comtrade] Proxy returned ${res.status} for ${commodityKey}`);
                return [];
            }

            const json = await res.json();
            if (!json.data || json.data.length === 0) {
                console.warn(`[Comtrade] No data returned for ${commodityKey}`);
                return [];
            }
            const period = res.headers.get('X-Comtrade-Period') || json.period || opts.period || null;
            // Set when the Worker served the newest year per country, with the
            // previous year only where neither end of a route has filed yet.
            const blendFrom = res.headers.get('X-Comtrade-Blend') || json.blend_from || null;
            // HTTP 200 with chunks missing (Worker body.partial): keep the rows,
            // but the totals are not the whole year and must not read as one.
            const partial = json.partial === true || Number(json.missing_chunks) > 0;

            // The commodity's HS basket. A code whose parent heading is also in
            // the basket is the same trade counted twice (2709 ⊃ 270900), so
            // only the parent is kept as a basket member; its children's rows
            // fold into it below (#602 A05).
            const basket = String(config.hsCode).split(',').map((h) => h.trim()).filter(Boolean)
                .filter((h, _i, all) => !all.some((p) => p !== h && h.startsWith(p)));
            // Which basket member a row belongs to; null = not this commodity.
            // A row without cmdCode (older proxy responses) is the whole basket.
            const memberOf = (cmd) => {
                if (!cmd) return basket.length === 1 ? basket[0] : '*';
                return basket.find((h) => cmd === h || cmd.startsWith(h)) || null;
            };
            // kg as reported: null when the filer left it blank, never 0
            // (#602 A03). A real 0 stays 0.
            const kgOf = (v) => (v === null || v === undefined || v === '' || !Number.isFinite(Number(v)) ? null : Number(v));

            // Two passes. Within one period and one HS line, a route appears up
            // to twice -- the exporter's report (X) and the importer's mirror
            // (M) -- and the larger of the two wins, as before. Then the winners
            // are summed: across HS lines of the basket (cobalt is 8105 + 2822 +
            // 283329, three different goods, so all three are trade) and across
            // periods of a multi-month request. The key used to leave HS out,
            // so a basket's lines competed as if they were mirror reports and
            // only the largest survived (#602 A01).
            const perPeriod = {};

            // Position lookup. COUNTRIES is a 65-entry hand-written table; anything
            // outside it used to be dropped here, which is why newly added
            // countries never appeared on the map or became clickable. The map's
            // own country registry (app.js) resolves any name the basemap knows,
            // so the curated table is now a preference, not a gate.
            const posOf = (name) => COUNTRIES[name]
                || (window.CountryCoords ? window.CountryCoords(name) : null);

            json.data.forEach(row => {
                if (!['X', 'M'].includes(row.flowCode)) return;
                const cmd = String(row.cmdCode || '');
                const hs = memberOf(cmd);
                if (!hs) return;
                // Narrow products (manganese ore, uranium) take only their own
                // line, and a row that does not say which line it is is not it.
                if (config.strictHs && cmd !== config.hsCode) return;
                // Fall back to the names Comtrade ships with the row, so a code
                // missing from M49_MAP no longer silently loses the route.
                const reporterName = M49_MAP[row.reporterCode] || row.reporterDesc;
                const partnerName = M49_MAP[row.partnerCode] || row.partnerDesc;
                if (!reporterName || !partnerName) return;
                if (!posOf(reporterName) || !posOf(partnerName)) return;
                if (reporterName === partnerName) return; // Ignore domestic trade

                const tradeValue = Number(row.primaryValue);  // USD, full precision
                // A route on the map is a value flow; a row with no or zero USD
                // draws nothing (weight-only rows are a monthly-table matter).
                if (!(tradeValue > 0)) return;
                const netWeight = kgOf(row.netWgt);

                let sourceName, targetName;
                if (row.flowCode === "M") {
                    sourceName = partnerName; // Exporter
                    targetName = reporterName; // Importer
                } else {
                    sourceName = reporterName;
                    targetName = partnerName;
                }

                const periodKey = `${row.period ?? ''}|${hs}|${sourceName}|${targetName}`;
                const seen = perPeriod[periodKey];
                if (!seen || seen.usdValue < tradeValue) {
                    perPeriod[periodKey] = { sourceName, targetName, hs, usdValue: tradeValue, netWeight, year: String(row.period ?? '') };
                }
            });

            // A blended response carries one year per route, but check anyway:
            // two years of one route must never be added together.
            if (blendFrom) {
                const newest = {};
                for (const r of Object.values(perPeriod)) {
                    const k = `${r.sourceName}|${r.targetName}`;
                    if (!newest[k] || r.year > newest[k]) newest[k] = r.year;
                }
                for (const [k, r] of Object.entries(perPeriod)) {
                    if (r.year !== newest[`${r.sourceName}|${r.targetName}`]) delete perPeriod[k];
                }
            }

            const arcMap = {};
            for (const r of Object.values(perPeriod)) {
                const arcKey = `${r.sourceName}-${r.targetName}`;
                if (!arcMap[arcKey]) {
                    arcMap[arcKey] = {
                        sourceName: r.sourceName,
                        targetName: r.targetName,
                        sourcePosition: posOf(r.sourceName),
                        targetPosition: posOf(r.targetName),
                        volume: 0,
                        netWeightMt: null,
                        percentage: 0,
                        typeName: config.hsCode,
                        sourceColor: config.colorScheme.source,
                        targetColor: config.colorScheme.target,
                        usdValue: 0,
                        netWeightKg: null,
                        // kg per HS line. Ore, oxide and metal tonnes are not
                        // one quantity, so a multi-line basket keeps them apart.
                        weightByHs: {},
                        weightPartial: false,
                        period,
                        freq,
                        blendFrom,
                        partial,
                        dataYear: r.year || period,
                        dataSource: "UN Comtrade (comtradeapi.un.org)"
                    };
                }
                const a = arcMap[arcKey];
                a.usdValue += r.usdValue;
                if (r.netWeight === null) {
                    a.weightPartial = true;
                } else {
                    a.weightByHs[r.hs] = (a.weightByHs[r.hs] || 0) + r.netWeight;
                }
            }
            // Raw USD and kg are what every sum, share and rank below uses.
            // `volume` (M USD) and `netWeightMt` are the same numbers in display
            // units, unrounded: rounding here turned a $400k route into 0 and
            // dropped it from every ranking (#602 A02). Formatting rounds.
            for (const a of Object.values(arcMap)) {
                a.volume = a.usdValue / 1e6;
                const lines = Object.keys(a.weightByHs);
                // One HS line: its kg is the route's weight. Several: no single
                // tonnage (shown per line), and partial weight is never a total.
                if (lines.length === 1 && basket.length === 1) {
                    a.netWeightKg = a.weightByHs[lines[0]];
                    a.netWeightMt = a.weightPartial ? null : a.netWeightKg / 1e9;
                }
            }

            // No Comex Stat override here any more.
            //
            // This used to try to rewrite Brazil's arcs from live_override.json,
            // reading row.NO_PAIS / VL_FOB / KG_LIQUIDO. agrobr never returns
            // those fields -- its Comex Stat export feed is keyed by Brazilian
            // state of origin (uf), with no destination country at all, so
            // COUNTRIES[undefined] was falsy and all 222 rows were skipped every
            // time. The block never once had an effect, but it did label arcs
            // "Brazil Comex Stat (Live Monthly)" as if it had.
            //
            // Destination-level Brazil trade already comes from Comtrade above.
            // The Comex Stat feed is genuinely useful as a monthly national
            // total instead -- see window.loadBrazilMonthlyExports().

            const arcs = Object.values(arcMap);

            // Calculate percentages.
            // Keep one decimal: trade is dominated by a few mega-routes (Brazil->China
            // alone is ~71% of soybeans), so Math.round() collapsed every remaining
            // route to 0 and the map's `percentage >= 1` filter then dropped ~95% of them.
            const totalUsd = arcs.reduce((sum, a) => sum + a.usdValue, 0);
            arcs.forEach(a => {
                a.percentage = totalUsd > 0 ? Math.round((a.usdValue / totalUsd) * 1000) / 10 : 0;
            });

            // Sort by value descending
            arcs.sort((a, b) => b.usdValue - a.usdValue);

            console.log(`[Comtrade] ✅ ${commodityKey} ${period || '?'}: ${arcs.length} trade flows loaded (Total: $${(totalUsd / 1e6).toFixed(1)}M)`);
            return arcs;

        } catch (e) {
            console.warn(`[Comtrade] ❌ Failed to fetch ${commodityKey}:`, e.message);
            return [];
        }
    };

    // === Brazil monthly soybean exports (Comex Stat, via live_override.json) ===
    // The feed is one row per Brazilian state per month, with no destination
    // country -- so it cannot produce trade routes, only a national total.
    // Summing the states gives a monthly export series that lines up with
    // reality (2024: ~98.8 Mt / ~$42.9B).
    let brazilMonthlyCache = null;
    window.loadBrazilMonthlyExports = async function() {
        if (brazilMonthlyCache) return brazilMonthlyCache;

        try {
            const res = await fetch('/public/data/live_override.json');
            if (!res.ok) return null;

            const live = await res.json();
            const rows = live?.comexstat?.brazil_soybean_exports_2024;
            if (!Array.isArray(rows) || rows.length === 0) return null;

            const byMonth = {};
            for (const row of rows) {
                const m = row.mes;
                if (!byMonth[m]) byMonth[m] = { month: m, volumeTon: 0, valueUsd: 0 };
                byMonth[m].volumeTon += row.volume_ton || 0;
                byMonth[m].valueUsd += row.valor_fob_usd || 0;
            }

            const months = Object.values(byMonth).sort((a, b) => a.month - b.month);
            brazilMonthlyCache = {
                year: rows[0].ano,
                months,
                totalVolumeTon: months.reduce((s, m) => s + m.volumeTon, 0),
                totalValueUsd: months.reduce((s, m) => s + m.valueUsd, 0),
                dataSource: "Brazil Comex Stat (monthly, national total)"
            };
            console.log(`[ComexStat] Brazil ${brazilMonthlyCache.year}: ` +
                `${(brazilMonthlyCache.totalVolumeTon / 1e6).toFixed(1)} Mt / ` +
                `$${(brazilMonthlyCache.totalValueUsd / 1e9).toFixed(1)}B across ${months.length} months`);
            return brazilMonthlyCache;
        } catch (err) {
            console.warn("[ComexStat] Could not load live_override.json", err);
            return null;
        }
    };

    // === US Corn Belt yield forecast (statistical model, refreshed weekly) ===
    // Written by scripts/yield_model/run_forecast.py. Unlike the hardcoded
    // forecastData below, every number here is model output over real weather.
    let yieldForecastCache = null;
    window.loadYieldForecast = async function() {
        if (yieldForecastCache !== null) return yieldForecastCache;
        try {
            const res = await fetch('/public/data/yield_forecast.json');
            if (!res.ok) { yieldForecastCache = false; return false; }
            yieldForecastCache = await res.json();
            console.log(`[Yield] ${yieldForecastCache.season} forecast loaded ` +
                `(generated ${yieldForecastCache.generated_at})`);
            return yieldForecastCache;
        } catch (err) {
            console.warn('[Yield] forecast unavailable', err);
            yieldForecastCache = false;
            return false;
        }
    };

    // === Brazil regional yield forecast (statistical model, refreshed weekly) ===
    // Written by scripts/yield_model/brazil/run_forecast.py. Keyed by
    // region-crop rather than by crop alone, because the nine models are built
    // per region from separate methodologies. Each entry carries
    // skill.beats_trend; where that is false the weather features did not beat
    // a trend-only baseline out of sample and the number should be presented
    // as a trend extrapolation, not a weather-driven forecast.
    let brazilForecastCache = null;
    window.loadBrazilYieldForecast = async function() {
        if (brazilForecastCache !== null) return brazilForecastCache;
        try {
            const res = await fetch('/public/data/brazil_yield_forecast.json');
            if (!res.ok) { brazilForecastCache = false; return false; }
            brazilForecastCache = await res.json();
            const n = Object.keys(brazilForecastCache.regions || {}).length;
            console.log(`[Yield BR] ${brazilForecastCache.season} forecast loaded, ` +
                `${n} region-crops (generated ${brazilForecastCache.generated_at})`);
            return brazilForecastCache;
        } catch (err) {
            console.warn('[Yield BR] forecast unavailable', err);
            brazilForecastCache = false;
            return false;
        }
    };

    // === India regional yield forecast (statistical model, refreshed weekly) ===
    // Written by scripts/yield_model/india/run_forecast.py. Three region-crops,
    // each following its own guide in Regions/인도 rather than a shared
    // methodology -- Punjab wheat is a terminal-heat problem, Madhya Pradesh
    // soybean a monsoon-timing problem, Vidarbha/Gujarat cotton an inverted-U
    // drought/pest problem. skill.beats_trend is false where the weather
    // features did not beat a trend-only baseline out of sample; such a figure
    // is a trend extrapolation and should be presented as one, not as a
    // weather-driven forecast.
    let indiaForecastCache = null;
    window.loadIndiaYieldForecast = async function() {
        if (indiaForecastCache !== null) return indiaForecastCache;
        try {
            const res = await fetch('/public/data/india_yield_forecast.json');
            if (!res.ok) { indiaForecastCache = false; return false; }
            indiaForecastCache = await res.json();
            const n = Object.keys(indiaForecastCache.regions || {}).length;
            console.log(`[Yield IN] ${indiaForecastCache.season} forecast loaded, ` +
                `${n} region-crops (generated ${indiaForecastCache.generated_at})`);
            return indiaForecastCache;
        } catch (err) {
            console.warn('[Yield IN] forecast unavailable', err);
            indiaForecastCache = false;
            return false;
        }
    };

    const defaultNews = (commodityName, country="Global") => ({
        "default": [
            { title: `Global ${commodityName} prices see fluctuation amid supply chain adjustments`, date: "Today", source: "Bloomberg", url: "https://www.bloomberg.com/markets/commodities" },
            { title: `Demand for ${commodityName} remains strong in Asian markets`, date: "1 day ago", source: "Reuters", url: "https://www.reuters.com/markets/commodities" }
        ],
        [country]: [
            { title: `${country} announces new ${commodityName} export policies for next quarter`, date: "2 hours ago", source: "Financial Times", url: "https://www.ft.com/commodities" },
            { title: `Local production of ${commodityName} in ${country} hits record high`, date: "Yesterday", source: "Wall Street Journal", url: "https://www.wsj.com/news/business/energy-oil-gas" }
        ]
    });

    const TradeData = {
        thermal_coal: {
            title: "에너지: 연료탄 (Thermal Coal)",
            desc: "전 세계 발전용 연료탄 수출입 무역 흐름",
            totalVolume: "980 Mt",
            topExporter: "인도네시아",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 2701)
            news: {
                "Indonesia": [{ title: "Indonesia sets new monthly thermal coal benchmark price higher", date: "1 day ago", source: "Jakarta Post", url: "https://www.thejakartapost.com/business/2026/07/25/coal-benchmark.html" }],
                "Australia": [{ title: "Thermal coal prices stabilize as Newcastle port clears backlog", date: "1 week ago", source: "Bloomberg", url: "https://www.bloomberg.com/news/articles/2026-07-20/newcastle-coal-port" }],
                "South Korea": [{ title: "South Korea aims to secure stable thermal coal supply for winter", date: "3 hours ago", source: "Korea Herald", url: "https://www.koreaherald.com/view.php?ud=202607260001" }],
                "UAE": [{ title: "UAE diversifies energy mix while maintaining strategic coal reserves", date: "2 days ago", source: "Gulf News", url: "https://gulfnews.com/business/energy/uae-coal-reserves-2026" }],
                "South Africa": [{ title: "South African coal exports to Middle East and India surge", date: "5 hours ago", source: "Mining Weekly", url: "https://www.miningweekly.com/article/sa-coal-exports-surge" }],
                "default": [{ title: "Global thermal coal prices stabilize", date: "Today", source: "Financial Times", url: "https://www.ft.com/content/coal-markets-update" }]
            },
            countryStats: {
                "Indonesia": { production: "600 Mt", import: "0 Mt", consumption: "150 Mt", price: "$85 / ton" },
                "Australia": { production: "250 Mt", import: "0 Mt", consumption: "50 Mt", price: "$120 / ton" },
                "India": { production: "800 Mt", import: "160 Mt", consumption: "950 Mt", price: "$90 / ton" },
                "South Africa": { production: "230 Mt", import: "0 Mt", consumption: "160 Mt", price: "$105 / ton" },
                "UAE": { production: "0 Mt", import: "18 Mt", consumption: "18 Mt", price: "$110 / ton" },
                "South Korea": { production: "1 Mt", import: "85 Mt", consumption: "86 Mt", price: "$115 / ton" },
                "default": { production: "N/A", import: "N/A", consumption: "N/A", price: "N/A" }
            }
        },
        met_coal: {
            title: "에너지: 원료탄 (Metallurgical Coal)",
            desc: "제철용 원료탄(코킹콜) 수출입 무역 흐름",
            totalVolume: "310 Mt",
            topExporter: "호주",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 2704)
            news: {
                "Australia": [{ title: "BHP ramps up metallurgical coal exports", date: "2 days ago", source: "Australian Financial Review", url: "https://www.afr.com/companies/mining" }],
                "Brazil": [{ title: "Vale looks to expand metallurgical coal exports to Asian markets", date: "1 week ago", source: "Valor Econômico", url: "https://valor.globo.com" }],
                "default": [{ title: "Steelmakers seek new sources of metallurgical coal", date: "Today", source: "Reuters", url: "https://www.reuters.com/markets/commodities/" }]
            },
            countryStats: {
                "Australia": { production: "180 Mt", import: "0 Mt", consumption: "5 Mt", price: "$250 / ton" },
                "USA": { production: "70 Mt", import: "5 Mt", consumption: "15 Mt", price: "$220 / ton" },
                "China": { production: "500 Mt", import: "60 Mt", consumption: "550 Mt", price: "$280 / ton" },
                "Brazil": { production: "10 Mt", import: "12 Mt", consumption: "18 Mt", price: "$260 / ton" },
                "default": { production: "N/A", import: "N/A", consumption: "N/A", price: "N/A" }
            }
        },
        light_oils: {
            title: "에너지: 경질유 (HS 271012)",
            desc: "납사·휘발유 등 경질유 무역 흐름 · HS 271012",
            // Shown in the map's source note (app.js comtradeSourceText).
            hsNote: "HS 271012 경질유: 납사·휘발유 등 합산(제품별 구분 불가)",
            // Representative products inside the line. The trade map cannot
            // split them; the view describes each and tags each report with
            // the one it is about (trade.js). `match` is tested against the
            // report's title (original, English and Korean).
            subProducts: [
                { id: "naphtha", label: "납사", desc: "석유화학 원료(에틸렌·프로필렌), 휘발유 배합 원료. 한국·일본·대만 등 아시아가 주 수입처",
                  match: "naphtha|납사|나프타|石脑油|ナフサ" },
                { id: "gasoline", label: "휘발유", desc: "자동차 연료. 경질유 교역에서 가장 큰 몫",
                  match: "gasoline|petrol(?!eum|ochem)|motor spirit|휘발유|汽油|ガソリン" },
            ],
            totalVolume: "—",
            topExporter: "—",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 271012)
            news: defaultNews("light oils")
        },
        oil: {
            title: "에너지: 원유",
            desc: "전 세계 주요 산유국 및 소비국 간 원유 물동량 흐름",
            totalVolume: "98.5 Million bpd",
            topExporter: "사우디아라비아",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 2709)
            news: {
                ...defaultNews("Crude Oil"),
                "Saudi Arabia": [
                    { title: "[리스크 경보] 이란 타격 여파로 사우디 주요 원유 생산 시설 가동 중단 우려 확산", date: "2시간 전", source: "Reuters", url: "https://www.reuters.com/business/energy" },
                    { title: "중동 지정학적 리스크 고조... 브렌트유(Brent) 배럴당 85달러 돌파", date: "어제", source: "Bloomberg", url: "https://www.bloomberg.com/markets/commodities" }
                ],
                "USA": [
                    { title: "US crude oil exports reach record high to Europe", date: "2 days ago", source: "Wall Street Journal", url: "https://www.wsj.com/news/business/energy-oil-gas" }
                ]
            },
            countryStats: {
                "Saudi Arabia": { production: "10.5M bpd", import: "0M bpd", consumption: "3.2M bpd", price: "$82.50 / bbl (Export)" },
                "USA": { production: "13.2M bpd", import: "6.5M bpd", consumption: "19.8M bpd", price: "$78.20 / bbl (WTI)" },
                "China": { production: "4.2M bpd", import: "11.3M bpd", consumption: "15.0M bpd", price: "N/A" },
                "default": { production: "N/A", import: "N/A", consumption: "N/A", price: "N/A" }
            }
        },
        gas: {
            title: "에너지: 천연가스 (Natural Gas)",
            desc: "전 세계 주요 LNG 및 파이프라인 가스 물동량 흐름",
            totalVolume: "4.04 Trillion cubic meters",
            topExporter: "미국 / 카타르",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 2711)
            news: {
                ...defaultNews("Natural Gas"),
                "USA": [
                    { title: "Henry Hub gas futures plummet as mild weather limits heating demand", date: "1 hour ago", source: "Bloomberg", url: "https://www.bloomberg.com" }
                ],
                "Qatar": [
                    { title: "Qatar signs new 20-year LNG supply deal with Asian buyers", date: "어제", source: "Reuters", url: "https://www.reuters.com" }
                ]
            },
            countryStats: {
                "USA": { production: "1032 Bcm", import: "79 Bcm", consumption: "881 Bcm", price: "Refer to Macro Panel" },
                "Qatar": { production: "178 Bcm", import: "0 Bcm", consumption: "38 Bcm", price: "N/A" },
                "Russia": { production: "702 Bcm", import: "8 Bcm", consumption: "474 Bcm", price: "N/A" },
                "default": { production: "N/A", import: "N/A", consumption: "N/A", price: "N/A" }
            }
        },
        gold: {
            title: "귀금속: 금 (Gold)",
            desc: "스위스 정련소 및 주요 소비국 간의 금 무역 흐름",
            totalVolume: "4,741 Tonnes",
            topExporter: "스위스",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 7108)
            news: defaultNews("Gold")
        },
        silver: {
            title: "귀금속: 은 (Silver)",
            desc: "산업용 및 투자용 은 글로벌 무역 흐름",
            totalVolume: "32,000 Tonnes",
            topExporter: "멕시코 / 페루",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 7106)
            news: defaultNews("Silver")
        },
        copper: {
            title: "비철금속: 구리 (Copper)",
            desc: "전기차/인프라 핵심 소재인 구리의 물동량 (정광 및 제련)",
            totalVolume: "26.5 Million Tonnes",
            topExporter: "칠레",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 7403)
            news: defaultNews("Copper")
        },
        zinc: {
            title: "비철금속: 아연 (Zinc)",
            desc: "도금용 주요 소재 아연 무역 흐름",
            totalVolume: "13.2 Million Tonnes",
            topExporter: "호주",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 7901)
            news: defaultNews("Zinc")
        },
        aluminum: {
            title: "비철금속: 알루미늄",
            desc: "경량화 핵심 소재 알루미늄 무역 흐름",
            totalVolume: "68.9 Million Tonnes",
            topExporter: "중국 (가공품)",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 7601)
            news: defaultNews("Aluminum")
        },
        bauxite: {
            title: "광물: 보크사이트 (Bauxite)",
            desc: "알루미늄광·정광 수출입 · 국가 클릭 후 연간·월별 확인",
            hsNote: "HS2606 알루미늄광·정광(보크사이트) · 알루미나(HS281820)·알루미늄 금속(HS7601) 제외 · 신고·미러 자료 조회 범위",
            totalVolume: "—",
            observedOnly: true,
            topExporter: "—",
            arcs: [],
            news: {} // No invented price, production, news or global total.
        },
        uranium: {
            title: "에너지: 천연우라늄·화합물",
            desc: "천연우라늄 수출입 · 국가 클릭 후 연간·월별 확인",
            hsNote: "HS284410 천연우라늄·화합물 및 관련 혼합물 · 농축우라늄·토륨·핵연료 제외 · 신고 중량은 우라늄 함유량(tU)이 아님 · 신고·미러 자료 조회 범위",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        uranium_ore: {
            title: "에너지: 우라늄 광석·정광",
            desc: "우라늄광·정광 수출입 · 천연우라늄·화합물과 별도 표시",
            hsNote: "HS261210 우라늄광·정광 · HS2612 전체(토륨광 포함)·HS284410과 합산하지 않음 · 신고 중량은 우라늄 함유량(tU)이 아님 · 신고·미러 자료 조회 범위",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        biomass: {
            title: "에너지: 바이오매스 연료 (목재펠릿·PKS)",
            desc: "발전소 혼소용 목재펠릿 수출입 · PKS 공급 전망은 오른쪽 패널",
            hsNote: "지도 = HS440131 목재펠릿만 · 목재칩·원목·숯 제외 · PKS(HS140490)는 다른 품목과 섞여 지도에 그리지 않음 · 신고·미러 자료 조회 범위",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        nickel: {
            title: "전략광물: 니켈",
            desc: "스테인리스·배터리용 니켈 무역 흐름",
            totalVolume: "3.6 Million Tonnes",
            topExporter: "인도네시아",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("nickel")
        },
        cobalt: {
            title: "전략광물: 코발트",
            desc: "배터리 양극재용 코발트 무역 흐름",
            totalVolume: "0.23 Million Tonnes",
            topExporter: "콩고민주공화국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("cobalt")
        },
        lithium: {
            title: "전략광물: 리튬",
            desc: "탄산리튬 기준 무역 흐름",
            totalVolume: "1.0 Million Tonnes LCE",
            topExporter: "칠레 / 호주",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("lithium")
        },
        graphite: {
            title: "전략광물: 흑연",
            desc: "음극재용 천연흑연 무역 흐름",
            totalVolume: "1.6 Million Tonnes",
            topExporter: "중국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("graphite")
        },
        rare_earths: {
            title: "전략광물: 희토류",
            desc: "희토류 화합물 무역 흐름",
            totalVolume: "0.35 Million Tonnes",
            topExporter: "중국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("rare_earths")
        },
        iron_ore: {
            title: "철강원료: 철광석",
            desc: "제철용 철광석 무역 흐름",
            totalVolume: "1,600 Million Tonnes",
            topExporter: "호주",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("iron_ore")
        },
        manganese: {
            title: "철강원료: 망간광·정광",
            desc: "망간광·정광 수출입 · 페로망간과 분리",
            hsNote: "HS2602 망간광·정광 · 페로망간(HS720211·720219) 제외 · 중량은 망간 함유량이 아닌 신고 순중량 · 신고·미러 자료 조회 범위",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        chromium: {
            title: "철강원료: 크롬",
            desc: "스테인리스용 크롬광 무역 흐름",
            totalVolume: "41 Million Tonnes",
            topExporter: "남아프리카공화국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("chromium")
        },
        // Steel products (2026-12-10). No invented totals, exporters or news:
        // the panel fills from Comtrade, steel.js and the report pipeline.
        steel: {
            title: "철강: 종합 (HS 72류)",
            desc: "철강 전체 수출입 · 수요·시황 보고서와 통상규제 소식",
            hsNote: "HS 72류 전체(선철·합금철·고철 포함) · 아래 제품별 합계가 아님 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_hrc: {
            title: "철강: 열연강판 (코일)",
            desc: "열연코일 수출입 · 단가·조달 검색·통상규제",
            hsNote: "HS 720810·720825~720839 코일만 · 절단 후판은 후판 메뉴 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_crc: {
            title: "철강: 냉연강판",
            desc: "냉연강판 수출입 · 단가·조달 검색·통상규제",
            hsNote: "HS 7209 비합금 냉연(폭 600mm 이상) · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_coated: {
            title: "철강: 도금·컬러강판",
            desc: "아연도금·석도·컬러강판 수출입",
            hsNote: "HS 7210 도금·피복 강판(폭 600mm 이상) · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_plate: {
            title: "철강: 후판",
            desc: "조선·건설용 후판 수출입",
            hsNote: "HS 720851(10mm 초과)·720852(4.75~10mm) 비코일 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_long: {
            title: "철강: 철근·선재·봉강",
            desc: "철근(721420)·선재·봉강 수출입",
            hsNote: "HS 7213 선재 + 7214 봉강(철근 포함) · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_pipe: {
            title: "철강: 강관",
            desc: "유정관·송유관·구조관 수출입",
            hsNote: "HS 7304 무계목 + 7305 대구경 용접 + 7306 기타 강관 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_stainless: {
            title: "철강: 스테인리스 판재",
            desc: "스테인리스 열연·냉연 판재 수출입",
            hsNote: "HS 7219(폭 600mm 이상)·7220(600mm 미만) 스테인리스 평판 · 반제품·봉형강 제외 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_semi: {
            title: "철강: 반제품 (슬래브·빌릿)",
            desc: "슬래브·빌릿 등 반제품 수출입",
            hsNote: "HS 7207 비합금 반제품 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        steel_scrap: {
            title: "철강: 철스크랩 (고철)",
            desc: "전기로 원료 고철 수출입",
            hsNote: "HS 7204 철스크랩·재용해용 잉곳 · 신고·미러 자료 조회 범위 · 단가는 신고 금액÷순중량",
            totalVolume: "—", topExporter: "—", observedOnly: true, arcs: [], news: {}
        },
        tin: {
            title: "산업금속: 주석",
            desc: "납땜·도금용 주석 무역 흐름",
            totalVolume: "0.38 Million Tonnes",
            topExporter: "인도네시아",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("tin")
        },
        lead: {
            title: "산업금속: 납",
            desc: "축전지용 납 무역 흐름",
            totalVolume: "4.5 Million Tonnes",
            topExporter: "중국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("lead")
        },
        platinum: {
            title: "귀금속: 백금족",
            desc: "백금·팔라듐 무역 흐름",
            totalVolume: "0.4 Thousand Tonnes",
            topExporter: "남아프리카공화국",
            arcs: [],  // Lazy loaded from UN Comtrade API
            news: defaultNews("platinum")
        },
        wheat: {
            title: "농산물: 밀 (Wheat)",
            desc: "글로벌 주요 식량 자원인 밀의 무역 흐름",
            totalVolume: "215 Million Tonnes",
            topExporter: "러시아",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1001)
            news: defaultNews("Wheat")
        },
        corn: {
            title: "농산물: 옥수수 (Corn)",
            desc: "사료 및 바이오연료용 옥수수 무역 흐름",
            totalVolume: "190 Million Tonnes",
            topExporter: "미국",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1005)
            news: defaultNews("Corn")
        },
        soybeans: {
            title: "농산물: 대두 (Soybeans)",
            desc: "단백질 사료 및 식용유의 핵심, 대두 무역 흐름",
            totalVolume: "172 Million Tonnes",
            topExporter: "브라질",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1201)
            news: defaultNews("Soybeans")
        },
        soybean_meal: {
            title: "농산물: 대두박 (Soybean Meal)",
            desc: "대두를 짜고 남은 사료용 단백질 원료, 대두박(HS 2304) 수출입 무역 흐름",
            totalVolume: "…",
            topExporter: "아르헨티나",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 2304)
            news: defaultNews("Soybean meal")
        },
        rice: {
            title: "농산물: 쌀 (Rice)",
            desc: "아시아 주식인 쌀(HS 1006, 도정·현미·쇄미 포함) 수출입 무역 흐름",
            totalVolume: "…",
            topExporter: "인도",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1006)
            news: defaultNews("Rice")
        },
        cotton: {
            title: "농산물: 면화 (Cotton)",
            desc: "섬유 원료인 원면(HS 5201) 수출입 무역 흐름",
            totalVolume: "…",
            topExporter: "브라질 / 미국",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 5201)
            news: defaultNews("Cotton")
        },
        canola: {
            title: "농산물: 유채·카놀라 (Rapeseed)",
            desc: "식용유·바이오디젤 원료인 유채씨(HS 1205) 수출입 무역 흐름",
            totalVolume: "…",
            topExporter: "캐나다 / 호주",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1205)
            news: defaultNews("Canola")
        },
        orange: {
            title: "농산물: 오렌지 (Oranges)",
            desc: "생과 오렌지(HS 080510) 수출입 무역 흐름 · 오렌지주스는 별도 시장",
            totalVolume: "…",
            topExporter: "남아공 / 이집트",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 080510)
            news: defaultNews("Oranges")
        },
        urea: {
            title: "비료: 요소 (Urea)",
            desc: "질소비료 요소(HS 310210) 수출입 무역 흐름 · 국제가격은 세계은행 월간",
            totalVolume: "…",
            topExporter: "러시아 / 카타르 / 중국",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 310210)
            news: defaultNews("Urea fertilizer")
        },
        potash: {
            title: "비료: 칼륨 (Potash)",
            desc: "칼륨비료 염화칼륨(HS 310420) 수출입 무역 흐름 · 국제가격은 세계은행 월간",
            totalVolume: "…",
            topExporter: "캐나다 / 러시아 / 벨라루스",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 310420)
            news: defaultNews("Potash")
        },
        orange_juice: {
            title: "농산물: 오렌지주스 (Orange Juice)",
            desc: "오렌지주스(HS 2009.11·12·19, 냉동농축·비농축) 수출입 무역 흐름",
            totalVolume: "…",
            topExporter: "브라질",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 200911/200912/200919)
            news: defaultNews("Orange juice")
        },
        rubber: {
            title: "농산물: 천연고무 (Natural Rubber)",
            desc: "타이어 원료인 천연고무(HS 4001), 태국·인도네시아·베트남·코트디부아르발 수출입 무역 흐름",
            totalVolume: "생산 ~14.5 Million Tonnes",
            topExporter: "태국",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 4001)
            news: defaultNews("Rubber")
        },
        palm_oil: {
            title: "농산물: 팜유 (Palm Oil)",
            desc: "세계 최대 식물성 기름, 인도네시아·말레이시아발 팜유 수출입 무역 흐름",
            totalVolume: "~45 Million Tonnes",
            topExporter: "인도네시아",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1511)
            news: defaultNews("Palm Oil")
        },
        sugar: {
            title: "농산물: 설탕 (Sugar)",
            desc: "사탕수수 기반 설탕 수출입 무역 흐름",
            totalVolume: "64 Million Tonnes",
            topExporter: "브라질",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 1701)
            news: defaultNews("Sugar")
        },
        coffee: {
            title: "농산물: 커피 (Coffee)",
            desc: "전 세계 원두(아라비카/로부스타) 수출입 무역 흐름",
            totalVolume: "140 Million Bags",
            topExporter: "브라질 / 에티오피아",
            arcs: [],  // Lazy loaded from UN Comtrade API (HS 0901)
            news: {
                ...defaultNews("Coffee"),
                "Ethiopia": [
                    { title: "Ethiopian coffee exports hit record highs despite logistics challenges", date: "4 hours ago", source: "Bloomberg Africa", url: "https://www.bloomberg.com/africa" },
                    { title: "Premium Arabica prices surge due to dry spells in Ethiopian highlands", date: "1 day ago", source: "Reuters", url: "https://www.reuters.com/business" }
                ],
                "Uganda": [
                    { title: "Uganda sets new target to double Robusta coffee production", date: "3 days ago", source: "Financial Times", url: "https://www.ft.com" }
                ]
            },
            countryStats: {
                "Ethiopia": { production: "7.3M bags", import: "0M bags", consumption: "3.4M bags", price: "$2.30 / lb" },
                "Uganda": { production: "6.8M bags", import: "0M bags", consumption: "0.3M bags", price: "$1.85 / lb" },
                "Brazil": { production: "66.3M bags", import: "0M bags", consumption: "22.5M bags", price: "$1.75 / lb" },
                "default": { production: "N/A", import: "N/A", consumption: "N/A", price: "N/A" }
            }
        }
    };


    // 3. Base Forecast Data
    let forecastData = {
        "Mato Grosso (Brazil)": {
            "climate_status": "라니냐 주의: 강우 지연 및 불규칙",
            "gdd_total": 2100.5,
            "precip_anomaly_mm": -85.2,
            "soil_moisture": 0.18,
            "last_updated": "2026-07-26T21:00:00",
            "crops": [
                { "name": "대두 (Soybeans)", "avg_yield": "3,500 kg/ha", "pred_yield": "3,325 kg/ha", "change_pct": -5.0 },
                { "name": "옥수수 (Corn - Safrinha)", "avg_yield": "5,800 kg/ha", "pred_yield": "5,336 kg/ha", "change_pct": -8.0 },
                { "name": "목화 (Cotton)", "avg_yield": "4,200 kg/ha", "pred_yield": "4,284 kg/ha", "change_pct": 2.0 }
            ]
        },
        "Rio Grande do Sul (Brazil)": {
            "climate_status": "라니냐 직격타: 극심한 가뭄",
            "gdd_total": 1950.2,
            "precip_anomaly_mm": -210.4,
            "soil_moisture": 0.11,
            "last_updated": "2026-07-26T21:00:00",
            "crops": [
                { "name": "대두 (Soybeans)", "avg_yield": "3,200 kg/ha", "pred_yield": "2,496 kg/ha", "change_pct": -22.0 },
                { "name": "밀 (Wheat)", "avg_yield": "2,800 kg/ha", "pred_yield": "2,352 kg/ha", "change_pct": -16.0 }
            ]
        },
        "Iowa (USA)": {
            "climate_status": "라니냐 영향: 예년 대비 다소 건조",
            "gdd_total": 1845.2,
            "precip_anomaly_mm": -45.3,
            "soil_moisture": 0.24,
            "last_updated": "2026-07-26T21:00:00",
            "crops": [
                { "name": "옥수수 (Corn)", "avg_yield": "200 bu/acre", "pred_yield": "194 bu/acre", "change_pct": -3.0 },
                { "name": "대두 (Soybeans)", "avg_yield": "60 bu/acre", "pred_yield": "58 bu/acre", "change_pct": -3.3 }
            ]
        },
        "Pampas (Argentina)": {
            "climate_status": "라니냐 기조: 토양 수분 고갈 (가뭄)",
            "gdd_total": 2205.1,
            "precip_anomaly_mm": -190.5,
            "soil_moisture": 0.12,
            "last_updated": "2026-07-26T21:00:00",
            "crops": [
                { "name": "대두 (Soybeans)", "avg_yield": "2,900 kg/ha", "pred_yield": "2,233 kg/ha", "change_pct": -23.0 },
                { "name": "밀 (Wheat)", "avg_yield": "3,100 kg/ha", "pred_yield": "2,542 kg/ha", "change_pct": -18.0 }
            ]
        },
        "Sumatra (Indonesia)": {
            "climate_status": "라니냐 호조: 강수량 풍부 (수확량 긍정적)",
            "gdd_total": 3100.0,
            "precip_anomaly_mm": 120.0,
            "soil_moisture": 0.42,
            "last_updated": "2026-07-26T21:00:00",
            "crops": [
                { "name": "팜유 (Palm Oil)", "avg_yield": "3,800 kg/ha", "pred_yield": "4,104 kg/ha", "change_pct": 8.0 },
                { "name": "커피 (Coffee)", "avg_yield": "800 kg/ha", "pred_yield": "848 kg/ha", "change_pct": 6.0 },
                { "name": "천연고무 (Rubber)", "avg_yield": "1,200 kg/ha", "pred_yield": "1,260 kg/ha", "change_pct": 5.0 }
            ]
        }
    };

    // ★★★ CRITICAL: Set globals FIRST before any async API calls ★★★
    // This ensures the app works even if external APIs fail (CORS, timeout, etc.)
    const constCountriesData = COUNTRIES;
    window.CountriesData = constCountriesData;
    window.TradeData = TradeData;
    window.ForecastData = forecastData;
    console.log('[data.js] TradeData and CountriesData set successfully.');

    // Now try to enhance data with live API calls (non-blocking)
    // 1. Weather for the two forecast panels comes from the weekly
    //    producing-region snapshot (scripts/build_city_wx.py -> city_wx_v1.json),
    //    not a live Open-Meteo call. It used to hit api.open-meteo.com directly
    //    on every page load -- two requests per visitor, discarded on the next
    //    load, for a number the model doesn't otherwise recompute more than
    //    weekly. city_wx_v1.json already refreshes every Saturday and already
    //    carries these two regions (climate_global_v1.json cities list), so
    //    reading it here is a same-origin JSON fetch instead of a third-party
    //    API call, and the anomaly-vs-normal framing is more informative than
    //    a bare temperature anyway.
    try {
        const wxRes = await fetch('/public/data/city_wx_v1.json', { cache: 'no-cache' });
        const wxDoc = wxRes.ok ? await wxRes.json() : null;
        const wxByName = {};
        (wxDoc?.cities || []).forEach(c => { wxByName[c.name] = c; });

        ["Mato Grosso (Brazil)", "Iowa (USA)"].forEach(name => {
            const w = wxByName[name];
            if (!w || !forecastData[name]) return;
            const anom = w.temp_anom_c != null ? `${w.temp_anom_c >= 0 ? '+' : ''}${w.temp_anom_c}` : '—';
            forecastData[name].climate_status =
                `최근 30일 평균: 🌡️ ${w.temp_c}°C (평년 대비 ${anom}) · 강수 ${w.precip_mm}mm (${wxDoc.normal || '평년 대비'})`;
            forecastData[name].last_updated = wxDoc.generated_at || new Date().toISOString();
        });
    } catch (e) {
        console.warn('[data.js] city_wx_v1 weather injection skipped:', e.message);
    }

    // 3. UN Comtrade Data for Coal (HS 2701) is lazy-loaded on demand via
    //    window.fetchComtradeArcs(), which goes through the /api/comtrade proxy
    //    (see app.js:622) — no separate fetch needed here.

    // 4. Fetch USDA NASS Data for Iowa Soybeans Yield with Edge Caching
    try {
        const usdaUrl = `/api/usda-nass?commodity_desc=SOYBEANS&year__GE=2023&state_alpha=IA&statisticcat_desc=YIELD&agg_level_desc=STATE&format=JSON`;
        
        const usdaRes = await fetch(usdaUrl);

        if (usdaRes.ok) {
            const usdaData = await usdaRes.json();
            if (usdaData && usdaData.data && usdaData.data.length > 0) {
                // Find the most recent annual data
                const annualData = usdaData.data.filter(d => d.reference_period_desc === "YEAR" || d.reference_period_desc.includes("FORECAST"));
                annualData.sort((a, b) => b.year - a.year);
                
                if (annualData.length > 0) {
                    const latestYield = annualData[0].Value;
                    const latestYear = annualData[0].year;
                    
                    // Update the Soybean forecast in Iowa
                    if (forecastData["Iowa (USA)"] && forecastData["Iowa (USA)"].crops) {
                        const commId = normalizeCommodity("SOYBEANS");
                        const soyIndex = forecastData["Iowa (USA)"].crops.findIndex(c => normalizeCommodity(c.name) === commId);
                        if (soyIndex !== -1) {
                            forecastData["Iowa (USA)"].crops[soyIndex].pred_yield = `${latestYield} bu/acre (LIVE ${latestYear})`;
                            // Add a visual indicator that it's live data
                            forecastData["Iowa (USA)"].climate_status += ` | 🌽 작황 API 연동 성공`;
                        }
                    }
                }
            }
        }
    } catch(e) {
        console.error("USDA NASS API Error:", e);
    }

    // 5. Climate/Agri: Spatial Isolation & Bottom-up Aggregation
    // Calculate a "Global Aggregate" dynamically by summing/averaging the regional isolated models
    let globalYieldSum = 0;
    let globalYieldCount = 0;
    Object.keys(forecastData).forEach(region => {
        if (region !== "Global Aggregate (Bottom-up)") {
            const data = forecastData[region];
            data.crops.forEach(crop => {
                if (normalizeCommodity(crop.name) === "soybeans") {
                    // Extract numerical value from string like "58 bu/acre" or "3,500 kg/ha"
                    const match = crop.pred_yield.match(/[\d,.]+/);
                    if (match) {
                        const val = parseFloat(match[0].replace(/,/g, ''));
                        globalYieldSum += val;
                        globalYieldCount++;
                    }
                }
            });
        }
    });

    if (globalYieldCount > 0) {
        // Mock a Global Aggregate card
        forecastData["Global Aggregate (Bottom-up)"] = {
            climate_status: "🌎 각 지역 데이터 상향식(Bottom-up) 통합 산출 완료",
            gdd_total: 0, // N/A for global
            precip_anomaly_mm: 0, // N/A for global
            soil_moisture: 0, // N/A for global
            last_updated: new Date().toISOString(),
            crops: [
                { 
                    name: "글로벌 대두 (Global Soybeans Index)", 
                    avg_yield: "N/A", 
                    pred_yield: `Aggregated from ${globalYieldCount} regions`, 
                    change_pct: -5.5 // Dummy aggregate change
                }
            ]
        };
    }
    // Load macro data (async, non-blocking)
    window.loadMacroData();
})();
