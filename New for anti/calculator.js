// Company valuation calculator for Global Trade Dashboard -- DART filing
// cards, DCF and reverse-DCF panels, sensitivity, and the level-by-level
// breakdown.
//
// Split out of app.js (2026-08-20). app.js is shared by parallel sessions and
// a squash merge replaces whole regions instead of diffing them.
//
// Loaded AFTER macro.js -- coDcfPanel and coReversePanel format with mmFmt.
// Relies on globals still in app.js: finEsc, finPct,
// loadFirstJson/finDataPaths, and the DOM helpers. Shows no price target by
// design.

// Yahoo returns nothing for a Korean company name and the alias table above
// carries no KRX rows, so before this a Korean listing could only be reached
// by typing its 6-digit code. The OpenDART filer index that /api/dart-financials
// already resolves against doubles as the missing name index: every KRX-listed
// filer, keyed by the same code the endpoint takes.
// DART's own registered entity name is what row[1] carries, and for a
// handful of large caps that name is plain English (NAVER, S-Oil) -- a user
// typing the Korean brand name would never match it by substring. Covers
// only names actually asked about or high-traffic; not an attempt at full
// English->Korean coverage for all 86 ASCII-registered filers.
const KRX_NAME_ALIASES = {
    '035420': ['네이버'],       // NAVER
    '010950': ['에쓰오일', '에스오일'], // S-Oil
    '033780': ['KT&G'],         // 케이티앤지 already Korean; alias covers the reverse
};

let KRX_FILERS = null;
const krxLoadFilers = async () => {
    if (KRX_FILERS) return KRX_FILERS;
    // The filer index is a large, rarely-changing build artefact, so this one
    // keeps the browser's default cache instead of the no-store the snapshot
    // views use.
    const [doc, unlisted, groups, assets] = await Promise.all([
        loadFirstJson(finDataPaths('dart_corp_codes_v1.json'), { cache: 'default' }),
        // Unlisted companies that still file a 사업보고서 (bond issuers such
        // as 연합자산관리, large private companies, delisted ones). No stock
        // code, so they route by OpenDART corp_code instead; a missing file
        // just means listed-only search, never a broken page.
        loadFirstJson(finDataPaths('dart_unlisted_filers_v1.json'), { cache: 'default' }).catch(() => null),
        // 기업집단 index (kfa_pecr/groups.json): the group name each listed
        // company states in its own 사업보고서 ("SPC그룹", "한일홀딩스"). Searching
        // the group finds its listed members -- 'SPC' reaches 삼립 because 삼립
        // says it belongs to SPC그룹, not because of a hand-made alias.
        loadFirstJson(finDataPaths('kfa_pecr/groups.json'), { cache: 'default' }).catch(() => null),
        kfaAssets(),   // 비상장 발전사·한전 계열 목록 (전력거래소 이름 '한수원'을 별칭으로 쓴다)
    ]);
    KRX_FILERS = [
        ...Object.entries((doc && doc.index) || {})
            .map(([code, row]) => ({
                // row = [corp_code, DART name, current market name when it differs]
                id: `krx:${code}`, name_ko: (row || [])[2] || (row || [])[1] || code,
                yahoo: code, asset_class: 'equity', corp_code: (row || [])[0] || null,
                aliases: [...((row || [])[2] ? [row[1]] : []), ...(KRX_NAME_ALIASES[code] || [])],
            })),
        ...Object.entries((unlisted && unlisted.index) || {})
            .map(([corp, row]) => ({
                id: `dart:${corp}`, name_ko: (row || [])[0] || corp,
                yahoo: '', dart_corp: corp, unlisted: true, asset_class: 'equity',
                aliases: [],
            })),
    ];
    const byCorp = new Map(KRX_FILERS.filter((it) => it.dart_corp).map((it) => [it.dart_corp, it]));
    const plants = (assets?.targets || []).map((t) => {
        let it = byCorp.get(t.corp_code);
        if (!it) {
            it = { id: `dart:${t.corp_code}`, name_ko: t.name.replace(/\s*주식회사\s*|\(주\)|㈜/g, ' ').trim(), yahoo: '', dart_corp: t.corp_code,
                unlisted: true, asset_class: 'equity', aliases: [] };
        }
        const p = assets.power?.[t.corp_code];
        it.aliases = [...(it.aliases || []), ...(p ? [p.name, '발전사'] : []), ...((t.why || []).some((w) => w.includes('한국전력')) ? ['한전 계열'] : [])];
        return it;
    });
    if (plants.length) {   // '발전사' 로 찾으면 설비용량이 큰 회사부터 (목록이 그 순서다)
        const set = new Set(plants);
        KRX_FILERS = [...KRX_FILERS.filter((it) => !set.has(it)), ...plants];
    }
    const byName = new Map(KRX_FILERS.map((it) => [it.name_ko.replace(/\s|㈜|\(주\)/g, ''), it]));
    const byCode = new Map(KRX_FILERS.map((it) => [it.yahoo, it]));
    Object.values((groups && groups.groups) || {}).forEach((g) => {
        // aliases: the other names filers use for the same group ('엘지', 'LG계열'),
        // merged in the builder by shared 계열회사 법인등록번호
        const names = [g.name, ...(g.aliases || [])].flatMap((n) => [n, String(n).replace(/\s*그룹$/, '')])
            .filter((n, i, a) => n && a.indexOf(n) === i);
        const members = new Set();
        (g.filers || []).forEach((f) => { const it = byCode.get(f.stock_code); if (it) members.add(it); });
        (g.members || []).filter((m) => m.listed).forEach((m) => {
            const it = byName.get(String(m.name).replace(/\s|㈜|\(주\)/g, ''));
            if (it) members.add(it);
        });
        members.forEach((it) => {
            it.aliases = [...(it.aliases || []), ...names];
            it.group = g.name;
        });
    });
    return KRX_FILERS;
};

// Exact, then prefix, then substring. Korean group names are prefixes of their
// affiliates' names, so plain substring order buries the parent: 카카오 has to
// lead over 카카오게임즈, and 삼성전 has to reach 삼성전자.
const krxSearchLocal = (q) => {
    const s = (q || '').trim().toLowerCase();
    if (!s || !KRX_FILERS) return [];
    const exact = [], starts = [], contains = [];
    for (const it of KRX_FILERS) {
        const name = it.name_ko.toLowerCase();
        const aliasHit = (it.aliases || []).some((a) => a.toLowerCase().includes(s));
        if (name === s || it.yahoo === s || it.dart_corp === s) exact.push(it);
        else if (name.startsWith(s) || (it.yahoo && it.yahoo.startsWith(s))) starts.push(it);
        else if (name.includes(s) || aliasHit) contains.push(it);
    }
    // Listed before unlisted within each tier: 삼성 should surface 삼성전자
    // ahead of an unlisted 삼성 affiliate with the same prefix.
    const listedFirst = (arr) => [...arr.filter((x) => !x.unlisted), ...arr.filter((x) => x.unlisted)];
    return [...listedFirst(exact), ...listedFirst(starts), ...listedFirst(contains)].slice(0, 6);
};

// A KRX listing arrives either bare (from the filer index) or suffixed (from
// Yahoo); both name the same company, so dedupe has to compare them stripped.
const coSymKey = (sym) => String(sym || '').toUpperCase().replace(/\.(KS|KQ)$/, '');

// --- 기업 가치 계산기 ---------------------------------------------------------
// The same statements read at three depths. Named for what each view is for,
// not for who is supposed to be reading it -- a label like "취준생용" tells the
// reader what the site thinks of them rather than what the numbers show.
const CO_LEVELS = [
    { id: 'health',    label: '재무 건전성', blurb: '빚을 감당할 수 있는가, 이익은 나는가' },
    { id: 'valuation', label: '투자 판단',   blurb: '벌어들이는 현금 대비 값이 어떤가' },
    { id: 'deep',      label: '심층 분석',   blurb: '자산과 부채가 실제로 어떤 모양인가' },
];

// Levels stack rather than replace. Moving up a level is a request for more,
// not for something else -- valuation still wants the health numbers in view.
const CO_LEVEL_ORDER = CO_LEVELS.map((l) => l.id);
const coLevelsUpTo = (id) => CO_LEVEL_ORDER.slice(0, CO_LEVEL_ORDER.indexOf(id) + 1);

const coNum = (v, currency = 'KRW') => {
    if (v === null || v === undefined || Number.isNaN(v)) return '—';
    const a = Math.abs(v);
    if (currency === 'KRW') {
        if (a >= 1e12) return `${(v / 1e12).toFixed(2)}조원`;
        if (a >= 1e8) return `${(v / 1e8).toFixed(1)}억원`;
        if (a >= 1e4) return `${(v / 1e4).toFixed(0)}만원`;
        return `${Math.round(v).toLocaleString('ko-KR')}원`;
    }
    const sym = currency === 'USD' ? '$' : `${currency} `;
    if (a >= 1e9) return `${sym}${(v / 1e9).toFixed(1)}B`;
    if (a >= 1e6) return `${sym}${(v / 1e6).toFixed(1)}M`;
    if (a >= 1e3) return `${sym}${(v / 1e3).toFixed(1)}K`;
    return `${sym}${Math.round(v).toLocaleString('en-US')}`;
};

const coRatio = (v, digits = 1) =>
    (v === null || v === undefined || !Number.isFinite(v)) ? '—' : `${v.toFixed(digits)}`;

const coDiv = (a, b) => (a === null || b === null || !b) ? null : a / b;

// Ratios follow the same definitions the KFA engine uses, so the two can be
// checked against each other the way the portfolio maths already is.
const coDerive = (s) => {
    const sum = (...xs) => {
        const vals = xs.filter((x) => Number.isFinite(x));
        return vals.length ? vals.reduce((a, b) => a + b, 0) : null;
    };
    const interestBearingShort = sum(s.debt_short, s.debt_current_portion);
    const debtTotal = sum(interestBearingShort, s.debt_long);
    return {
        fy: s.fy,
        // Annual rows are keyed by fiscal year, quarterly ones by `2025Q3`.
        // Carrying both lets one derived row feed either series without the
        // chart having to know which kind of filing produced it.
        period: s.period ?? (s.fy === undefined ? undefined : String(s.fy)),
        current_ratio: coDiv(s.assets_current, s.liabilities_current),
        quick_ratio: coDiv(sum(s.cash, s.securities_current, s.receivables), s.liabilities_current),
        debt_ratio: coDiv(s.liabilities, s.assets),
        equity_ratio: coDiv(s.equity, s.assets),
        roe: coDiv(s.net_income, s.equity),
        roa: coDiv(s.net_income, s.assets),
        operating_margin: coDiv(s.operating_income, s.revenue),
        net_margin: coDiv(s.net_income, s.revenue),
        fcf: (s.cfo === null || s.capex === null) ? null : s.cfo - s.capex,
        fcf_margin: (s.cfo === null || s.capex === null) ? null : coDiv(s.cfo - s.capex, s.revenue),
        // Net debt counts what carries interest, not every payable.
        interest_bearing_short: interestBearingShort,
        debt_total: debtTotal,
        net_debt: (debtTotal === null) ? null : debtTotal - (s.cash ?? 0) - (s.securities_current ?? 0),
        // How much of the interest-bearing debt falls due inside a year.
        short_share: coDiv(interestBearingShort, debtTotal),
        interest_cover: coDiv(s.operating_income, s.interest_expense),
        effective_tax: coDiv(s.tax_expense, sum(s.net_income, s.tax_expense)),
        raw: s,
    };
};

const renderCompanyCalc = async (host) => {
    host.innerHTML = `<div class="fin-wrap"><p class="fin-loading">불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p></div>`;
    await Promise.all([pfLoadRefs(), krxLoadFilers()]);

    host.innerHTML = `
    <div class="fin-wrap">
        <div class="fin-head">
            <h1>기업 가치 계산기</h1>
            <p>공시된 재무제표를 세 단계 깊이로 읽습니다. 투자 의견이 아니라, 그 단계에서 봐야 할 항목입니다.</p>
        </div>
        <section class="fin-block fin-block-wide pf-input">
            <h2>기업 찾기</h2>
            <div class="pf-add">
                <div class="pf-search-wrap">
                    <input type="text" id="co-q" class="pf-field" autocomplete="off"
                           placeholder="기업명·티커로 검색 (예: 삼성전자, 009150, 연합자산관리, AAPL)">
                    <div id="co-sug" class="pf-sug hidden"></div>
                </div>
            </div>
            <p id="co-picked" class="pf-picked"></p>
            <p class="fin-note">
                미국 상장사는 SEC 공시로, <strong>한국 상장사는 DART 공시로</strong> 같은 화면에서 열립니다.
                한글 이름으로 찾지 못하면 6자리 종목코드를 그대로 넣으면 됩니다.
                사업보고서를 내는 <strong>비상장사</strong>(예: 연합자산관리)도 이름으로 찾을 수 있습니다.
                시장 가격이 없어 시가총액·PER·PBR은 비어 있습니다.
            </p>
        </section>
        <div id="co-out"></div>
        <div id="co-filings"></div>
        <div id="co-supply"></div>
        <div id="co-industry"></div>
    </div>`;

    const qEl = host.querySelector('#co-q');
    const sugEl = host.querySelector('#co-sug');
    const pickedEl = host.querySelector('#co-picked');
    const out = host.querySelector('#co-out');
    const industry = host.querySelector('#co-industry');
    let industryRevision = 0;
    let shown = [], seq = 0, timer = null;

    qEl.addEventListener('input', () => {
        const q = qEl.value.trim();
        clearTimeout(timer);
        if (!q) { sugEl.classList.add('hidden'); return; }
        const local = [
            ...pfSearchLocal(q).filter((x) => x.asset_class === 'equity'),
            ...krxSearchLocal(q),
        ];
        shown = local;
        sugEl.innerHTML = local.map((h, i) =>
            `<button class="pf-sug-item" data-i="${i}"><span>${finEsc(h.name_ko)}</span>
             <span class="pf-sug-meta">${finEsc(h.unlisted ? '비상장' : (h.yahoo || ''))}${h.group ? ` · ${finEsc(h.group)} 계열` : ''}</span></button>`).join('') || '<p class="pf-sug-note">찾는 중…</p>';
        sugEl.classList.remove('hidden');

        const my = ++seq;
        timer = setTimeout(async () => {
            // 영문 3자 이상이면 SEC EDGAR 등록 법인(비상장 포함 -- 채권 발행사·보유 공시 제출자)도 찾는다
            const secEnt = /^[A-Za-z][A-Za-z .&'-]{2,}$/.test(q)
                ? fetch(`/api/sec-entity?q=${encodeURIComponent(q)}`).then((r) => (r.ok ? r.json() : null)).catch(() => null) : Promise.resolve(null);
            const [{ quotes }, names, ent] = await Promise.all([pfSearchRemote(q), dartNameSearch(q, local), secEnt]);
            if (my !== seq) return;
            const have = new Set(local.map((x) => coSymKey(x.yahoo)));
            const remote = quotes
                .filter((c) => (c.type || '').toUpperCase() === 'EQUITY')
                .filter((c) => !have.has(coSymKey(c.symbol)))
                .map(pfFromQuote);
            const remoteKeys = new Set(remote.map((x) => String(x.name_ko || '').toUpperCase()));
            const ents = ((ent && ent.list) || []).filter((e) => !e.ticker && !remoteKeys.has(String(e.name).toUpperCase()))
                .slice(0, 5).map((e) => ({ name_ko: e.name, sec_cik: e.cik, sec_entity: true, unlisted: true }));
            shown = [...local, ...names, ...remote, ...ents];
            sugEl.innerHTML = shown.map((h, i) =>
                `<button class="pf-sug-item" data-i="${i}"><span>${finEsc(h.name_ko)}</span>
                 <span class="pf-sug-meta">${finEsc(h.sec_entity ? 'SEC 등록 법인' : h.audit_only ? '비상장 · 감사보고서' : h.unlisted ? '비상장' : (h.yahoo || ''))}${h.group ? ` · ${finEsc(h.group)} 계열` : ''}${h._exchange ? ' · ' + finEsc(h._exchange) : ''}</span></button>`
            ).join('') || `<p class="pf-sug-note">결과가 없습니다. 티커를 직접 넣어 보세요.${ent ? ' SEC EDGAR 에도 이 이름으로 등록된 법인이 없습니다 (공시 없음).' : ''}</p>`;
        }, 250);
    });

    sugEl.addEventListener('click', async (e) => {
        const b = e.target.closest('.pf-sug-item');
        if (!b) return;
        const it = shown[Number(b.dataset.i)];
        if (!it) return;
        await pick(it);
    });

    // 관계도·연관 기업 블록을 누르면 그 회사로: { stock_code | corp_code | name }
    window.finOpenCompany = async (t = {}) => {
        await krxLoadFilers();
        const code = String(t.stock_code || '').replace(/\.(KS|KQ)$/i, '');
        const it = (code && KRX_FILERS.find((x) => x.yahoo === code))
            || (t.corp_code && KRX_FILERS.find((x) => x.dart_corp === t.corp_code || x.corp_code === t.corp_code))
            || (t.name && krxSearchLocal(t.name).find((x) => coNameKey(x.name_ko) === coNameKey(t.name)))
            || (t.name && krxSearchLocal(t.name)[0]);
        if (!it) return false;
        host.scrollIntoView({ behavior: 'smooth', block: 'start' });
        await pick(it);
        return true;
    };

    const pick = async (it) => {
        qEl.value = it.name_ko;
        sugEl.classList.add('hidden');
        pickedEl.textContent = `선택: ${it.name_ko} (${it.sec_entity ? 'SEC 등록 법인' : it.unlisted ? '비상장' : it.yahoo})`;
        industry.replaceChildren();
        const revision = ++industryRevision;
        // 공시·공급망·산업 연관은 탭을 누를 때 그 회사 것을 처음 불러온다 (검색 직후엔 기본 카드만)
        KFA_PANEL_PENDING = {
            filings: () => { if (typeof window.filingsMount === 'function') window.filingsMount(host.querySelector('#co-filings'), it); },
            supply: () => { if (typeof window.supplyMount === 'function') window.supplyMount(host.querySelector('#co-supply'), it); },
            industry: () => {
                if (it.sec_entity || !(it.unlisted || /^\d{6}(?:\.(?:KS|KQ))?$/i.test(it.yahoo ?? ''))) return;
                import('/industry-relations/view.mjs?v=2').then(({ mountCompany }) => {
                    if (industry.isConnected && revision === industryRevision) mountCompany(industry, it);
                }).catch(() => {
                    if (industry.isConnected && revision === industryRevision) {
                        industry.textContent = '연관 기업 화면을 불러오지 못했습니다.';
                    }
                });
            },
        };
        host.querySelector('#co-filings')?.replaceChildren();
        host.querySelector('#co-supply')?.replaceChildren();
        kfaShowPanels(it.sec_entity ? 'filings' : KFA_PANEL_VIEWS[KFA_VIEW] ? KFA_VIEW : 'none');
        await loadCompany(out, it);
    };
};
// 상장사·사업보고서 제출사에서 못 찾은 이름: DART 전체 회사 이름 조각(public/data/dart_names/<첫 음절>.json,
// tools/ops/build_dart_name_shards.py)에서 찾는다. 감사보고서만 내는 비상장사(하이호금속)가 여기로 들어온다.
const DART_NAME_SHARDS = {};
const dartNameShard = (q) => {
    const c = coNameKey(q).charAt(0);
    if (c >= '가' && c <= '힣') { const i = c.charCodeAt(0) - 0xAC00; return String.fromCharCode(0xAC00 + Math.floor(i / 28) * 28); }
    return '_';
};
const dartNameSearch = async (q, local = []) => {
    const k = coNameKey(q);
    if (k.length < 2 || local.length >= 6) return [];
    const shard = dartNameShard(q);
    DART_NAME_SHARDS[shard] ||= loadFirstJson(finDataPaths(`dart_names/${shard}.json`), { cache: 'default' }).catch(() => ({}));
    const names = await DART_NAME_SHARDS[shard];
    const seen = new Set(local.map((x) => x.dart_corp || x.corp_code).filter(Boolean));
    const hits = Object.entries(names || {}).filter(([corp, n]) => !seen.has(corp) && coNameKey(n).includes(k))
        .sort((a, b) => (coNameKey(a[1]).startsWith(k) ? 0 : 1) - (coNameKey(b[1]).startsWith(k) ? 0 : 1) || a[1].length - b[1].length)
        .slice(0, 8);
    return hits.map(([corp, n]) => ({ id: `dart:${corp}`, name_ko: n, yahoo: '', dart_corp: corp, unlisted: true,
        audit_only: true, asset_class: 'equity', aliases: [] }));
};
const coNameKey = (s) => String(s || '').normalize('NFKC').replace(/\(주\)|㈜|주식회사|\s/g, '').toLowerCase();

const loadCompany = async (out, inst) => {
    const sym = String(inst.yahoo || '').toUpperCase();
    out.innerHTML = `<div class="fin-block fin-block-wide"><p class="fin-loading">공시 자료를 받는 중…</p></div>`;

    if (inst.dart_corp) return loadKfaCompany(out, inst, null, inst.dart_corp);
    if (inst.sec_entity) {
        out.innerHTML = `<div class="fin-block fin-block-wide"><h2>${finEsc(inst.name_ko)} <small>SEC 등록 법인 · 비상장</small></h2>
            <p class="fin-note">상장사가 아니라 재무 카드는 없습니다. 아래는 이 법인이 SEC 에 낸 서류 목록입니다 —
            연차보고서(10-K·20-F)나 채권 발행 서류가 없으면, 다른 회사의 주주로서 낸 보유 공시(13D/13G·Form 4)뿐일 수 있습니다.</p></div>`;
        return;
    }

    // A Korean listing carries a market suffix Yahoo uses and SEC does not;
    // the 6-digit code before it is what the DART-side engine names its files
    // by. The filer index yields that code bare, with no market suffix to
    // guess at, so both spellings have to route to DART.
    if (/\.(KS|KQ)$/.test(sym) || /^\d{6}$/.test(sym)) {
        return loadKfaCompany(out, inst, sym.replace(/\.(KS|KQ)$/, ''));
    }

    let data;
    try {
        const res = await fetch(`/api/financials?symbol=${encodeURIComponent(sym)}`);
        if (!res.ok) throw new Error(res.status === 502 ? '공시를 찾지 못했습니다' : `조회 실패 (${res.status})`);
        data = await res.json();
    } catch (err) {
        out.innerHTML = `<div class="fin-block fin-block-wide"><h2>불러오지 못했습니다</h2>
            <p class="fin-p">${finEsc(err.message)}</p>
            <p class="fin-note">미국 상장사가 아니거나 공시 형식이 달라 항목을 못 찾은 경우입니다.</p></div>`;
        return;
    }

    const rows = (data.statements || []).map(coDerive);
    if (!rows.length) {
        out.innerHTML = `<div class="fin-block fin-block-wide"><h2>공시 항목을 찾지 못했습니다</h2>
            <p class="fin-note">${finEsc(data.name || sym)}의 연차보고서에서 표준 항목을 읽지 못했습니다.</p></div>`;
        return;
    }
    // Same derivation, one row per 10-Q period. coDerive is per-row and has no
    // notion of period length, so the ratios it computes hold for a quarter as
    // readily as for a year -- what differs is only which filings fed the row.
    const qrows = (data.quarterly || []).map(coDerive);

    let level = 'health';
    // PE/CR + 투자지표 engine snapshot built from SEC companyfacts
    // (tools/ops/build_kfa_sec_snapshots.py), keyed us_<TICKER>.
    let engineView = null;
    const usKey = `us_${sym.replace(/[.\s]/g, '-')}`;
    const engine = { pecr: await pecrLoad(usKey).catch(() => null), pecrPeers: null, meta: { currency: data.currency, stock_code: usKey } };
    if (!engine.pecr) pecrRequest({ ticker: sym });
    CO_DCF.growth = null;      // 새 기업이면 그 기업의 이력에서 다시 잡는다
    CO_STRUCT_OPEN = null;
    CO_OPEN_CARD = null;
    CO_DATA = data;
    CO_PRICE.value = null;
    CO_PRICE.status = 'loading';
    const paint = () => {
        out.innerHTML = `
        <div class="fin-head fin-head-sub">
            <p class="fin-headline">${finEsc(data.name)} · ${finEsc(data.symbol)}</p>
            <div class="fin-meta">
                <span class="fin-chip">${finEsc(data.source)}</span>
                <span>${rows[rows.length - 1].fy}~${rows[0].fy} 회계연도 · ${finEsc(data.currency)}</span>
            </div>
        </div>
        <div class="pf-mode co-levels" role="tablist">
            ${CO_LEVELS.map((L) => `
                <button type="button" class="pf-mode-btn ${L.id === level ? 'on' : ''}" data-level="${L.id}">
                    ${finEsc(L.label)}
                </button>`).join('')}
        </div>
        <div class="pf-mode co-engine-views" role="tablist" aria-label="엔진 분석">
            <span class="fin-note">엔진 분석</span>
            ${[['metrics', '투자지표'], ['gov', '지분·이사'], ['cr', 'CR(구조조정)'], ['pe', 'PE·LBO'], ['deal', '딜·밸류에이션'], ['dividend', '배당 계산기']]
                .filter(([v]) => v === 'dividend' || (engine.pecr && !(engine.pecr.pe_cr?.industry === 'financial' && (v === 'pe')) && (v !== 'gov' || engine.pecr.governance)))
                .map(([v, l]) => `<button type="button" class="pf-mode-btn ${engineView === v ? 'on' : ''}" data-engine-view="${v}">${l}</button>`).join('')}
        </div>
        ${engineView ? pecrViewHtml(engine, engineView) : `
        ${level === 'health' && engine.pecr?.industry_kpi ? kfaIndustryHtml(engine.pecr.industry_kpi, engine.pecr) : ''}
        <p class="fin-note co-blurb">${finEsc(CO_LEVELS.find((L) => L.id === level).blurb)}</p>
        ${coRenderLevel(level, rows, data, qrows)}`}`;

        out.querySelectorAll('[data-engine-view]').forEach((b) => b.addEventListener('click', () => {
            engineView = engineView === b.dataset.engineView ? null : b.dataset.engineView;
            paint();
        }));
        if (engineView) {
            KFA_VIEW = engineView;          // pecrBind loads deal-tab peers off KFA_VIEW
            pecrBind(out, engine);
            if (engine.pecr) kfaDecorateHistory(out, engine.pecr);
        }

        out.querySelectorAll('[data-level]').forEach((b) => b.addEventListener('click', () => {
            level = b.dataset.level; engineView = null; paint();
        }));

        out.querySelectorAll('[data-co-struct]').forEach((b) => b.addEventListener('click', () => {
            const k = b.dataset.coStruct;
            CO_STRUCT_OPEN = CO_STRUCT_OPEN === k ? null : k;
            paint();
        }));

        // Whole card opens its chart on click, same as the DART side -- the
        // mode-toggle buttons inside an open card are excluded so pressing
        // 연도별/분기별 does not also re-close the card.
        out.querySelectorAll('.co-kfa-card.co-clickable').forEach((el) => el.addEventListener('click', (e) => {
            if (e.target.closest('[data-fin-mode]')) return;
            const k = el.dataset.coCard;
            CO_OPEN_CARD = (CO_OPEN_CARD === k) ? null : k;
            paint();
        }));

        out.querySelectorAll('[data-fin-mode]').forEach((b) => b.addEventListener('click', (e) => {
            e.stopPropagation();
            FIN_SERIES_MODE = b.dataset.finMode;
            paint();
        }));

        // Recompute on change rather than on every keystroke: a half-typed
        // discount rate briefly reads as 0 and the numbers jump.
        out.querySelectorAll('[data-co-dcf]').forEach((el) => el.addEventListener('change', () => {
            const v = Number(el.value);
            if (Number.isFinite(v)) CO_DCF[el.dataset.coDcf] = v;
            paint();
        }));
        out.querySelector('[data-co-dcf-reset]')?.addEventListener('click', () => {
            CO_DCF.growth = null; CO_DCF.terminal = 2.5; CO_DCF.discount = 9.0;
            paint();
        });
        out.querySelector('[data-co-price]')?.addEventListener('change', (e) => {
            const v = Number(e.target.value);
            CO_PRICE.value = Number.isFinite(v) && v > 0 ? v : null;
            CO_PRICE.status = 'manual';
            paint();
        });
    };
    paint();

    // The reverse DCF needs a price, and the quote proxy already exists for the
    // portfolio panel. Fetched after first paint so the statements are not held
    // up by a second network call.
    pfSpot(sym, data.currency).then((sp) => {
        if (CO_DATA !== data) return;                 // 사용자가 그새 다른 기업을 골랐다
        if (sp && Number.isFinite(sp.price) && sp.price > 0) {
            CO_PRICE.value = sp.price; CO_PRICE.status = 'ok';
        } else {
            CO_PRICE.status = 'fail';
        }
        paint();
    }).catch(() => { CO_PRICE.status = 'fail'; paint(); });
};

// --- 한국 상장사 (DART/KFA) ---------------------------------------------------
// scripts/dart owns the extraction (OpenDART -> normalized cards); this side
// only fetches the static per-company snapshot it produces and renders
// whichever view the payload's own view_presets describe. No card copy comes
// from the engine, so the Korean label/plain-text for each metric key lives
// here, same as CO_LEVELS does for the SEC calculator.
const KFA_VIEW_LABELS = { basic: '기본', metrics: '투자지표', investor: '투자자', cr: 'CR(구조조정)', pe: 'PE·LBO', deal: '딜·밸류에이션', dividend: '배당 계산기',
    filings: '공시', supply: '공급망 (고객사·공급사)', industry: '산업 연관 (원청·하청)', struct: '지배구조', gov: '지분·이사' };
// 탭 순서 (사용자 지정): 기본 → 투자지표 → PE → CR → 딜 → 공시 → 공급망 → 산업 연관 → 지배구조 → 지분·이사
const KFA_VIEW_ORDER = ['basic', 'metrics', 'investor', 'pe', 'cr', 'deal', 'dividend', 'filings', 'supply', 'industry', 'struct', 'gov'];
// 화면 아래 따로 그려 둔 패널(#co-filings 등)을 보여 주기만 하는 탭
const KFA_PANEL_VIEWS = { filings: '#co-filings', supply: '#co-supply', industry: '#co-industry' };
let KFA_PANEL_PENDING = {};
const kfaShowPanels = (view) => {
    Object.entries(KFA_PANEL_VIEWS).forEach(([v, sel]) => {
        const el = document.querySelector(sel);
        if (el) el.hidden = v !== view;
    });
    const run = KFA_PANEL_PENDING[view];
    if (run) { delete KFA_PANEL_PENDING[view]; run(); }
};
// Views drawn by calculator-pecr.js from the PE/CR engine snapshot instead of
// from view_presets card keys.
const KFA_PECR_VIEWS = new Set(['metrics', 'cr', 'pe', 'deal', 'dividend', 'gov', 'struct', 'filings', 'supply', 'industry']);

const KFA_CARD_META = {
    revenue: { label: '매출', unit: 'money', plain: '한 해 동안 벌어들인 전체 매출입니다.' },
    operating_income: { label: '영업이익', unit: 'money', plain: '매출에서 원가·판관비를 뺀, 본업으로 남긴 돈입니다.' },
    net_income: { label: '순이익', unit: 'money', plain: '세금·이자 등을 모두 뺀 최종 이익입니다.' },
    cfo: { label: '영업활동현금흐름', unit: 'money', plain: '실제로 영업에서 걷어들인 현금입니다. 회계상 이익과 다를 수 있습니다.' },
    fcf: { label: '잉여현금흐름(FCF)', unit: 'money', plain: '영업현금흐름에서 설비투자를 뺀, 자유롭게 쓸 수 있는 현금입니다.' },
    cash: { label: '현금성자산', unit: 'money', plain: '즉시 쓸 수 있는 현금·예금입니다.' },
    net_debt: { label: '순부채', unit: 'money', plain: '이자부 부채에서 현금·단기금융상품을 뺀 값입니다. 음수면 순현금 상태입니다.' },
    current_ratio: { label: '유동비율', unit: 'ratio', plain: '1년 내 갚을 부채 대비 1년 내 현금화할 자산의 비율입니다.' },
    debt_due_within_1y: { label: '1년 내 만기부채', unit: 'money', plain: '앞으로 1년 안에 갚아야 하는 차입금입니다.' },
    liquidity_coverage_1y: { label: '유동성 커버리지', unit: 'ratio', plain: '1년 내 만기부채를 현금성자산으로 얼마나 덮을 수 있는지입니다.' },
    interest_coverage: { label: '이자보상배율', unit: 'ratio', plain: '영업이익이 이자비용의 몇 배인지입니다. 낮을수록 이자 부담이 큽니다.' },
    ccc_days: { label: '현금전환주기(CCC)', unit: 'days', plain: '재고·매출을 현금으로 바꾸는 데 걸리는 평균 일수입니다.' },
    eps: { label: '주당순이익(EPS)', unit: 'money', plain: '보통주 1주가 벌어들인 순이익입니다(기본 EPS).' },
    market_cap: { label: '시가총액', unit: 'money', plain: '현재가 × 발행주식수. 회사 전체를 지금 가격으로 산다면 드는 돈입니다.' },
    pe_ratio: { label: 'PER(주가수익비율)', unit: 'ratio', plain: '현재가를 EPS로 나눈 값입니다. 낮을수록 이익 대비 주가가 싼 편입니다.' },
    pb_ratio: { label: 'PBR(주가순자산비율)', unit: 'ratio', plain: '현재가를 주당순자산(BPS)으로 나눈 값입니다. 1보다 낮으면 장부가보다 싸게 거래 중입니다.' },
    roe: { label: 'ROE(자기자본이익률)', unit: 'percent', plain: '자기자본으로 한 해 동안 얼마를 벌었는지입니다. 은행·보험 등 금융기관에서도 쓰는 지표입니다.' },
    roa: { label: 'ROA(총자산이익률)', unit: 'percent', plain: '전체 자산으로 한 해 동안 얼마를 벌었는지입니다.' },
    owner_earnings: { label: '오너어닝스', unit: 'money', plain: '버핏식으로 어림한 실질 이익입니다.' },
    earnings_quality: { label: '이익의 질', unit: 'ratio', plain: '회계상 이익이 실제 현금흐름으로 얼마나 뒷받침되는지입니다.' },
    margins_trend: { label: '마진 추이', unit: 'text', plain: '최근 몇 년간 이익률이 개선·악화되는 방향입니다.' },
    capex_to_da: { label: '설비투자/감가상각', unit: 'ratio', plain: '설비투자가 감가상각을 웃도는지, 자산이 늘고 있는지 봅니다.' },
    net_debt_to_oe: { label: '순부채/오너어닝스', unit: 'ratio', plain: '오너어닝스 기준으로 부채를 갚는 데 몇 년 걸리는지입니다.' },
    ebitda_or_op: { label: 'EBITDA(또는 영업이익)', unit: 'money', plain: '감가상각 반영 전 영업 현금창출력입니다.' },
    net_debt_to_ebitda: { label: '순부채/EBITDA', unit: 'ratio', plain: 'PE 딜에서 흔히 쓰는 레버리지 배수입니다.' },
    fcf_to_ebitda: { label: 'FCF/EBITDA', unit: 'ratio', plain: '벌어들인 현금창출력 중 실제 자유현금흐름으로 남는 비율입니다.' },
    maint_capex_burden: { label: '유지보수 설비투자 부담', unit: 'ratio', plain: '현상 유지에 필요한 설비투자가 얼마나 무거운지입니다.' },
    nwc_change_to_sales: { label: '운전자본 변동/매출', unit: 'ratio', plain: '매출 대비 운전자본이 얼마나 늘거나 줄었는지입니다.' },
    ebitda: { label: 'EBITDA', unit: 'money', plain: '이자·세금·감가상각 전 이익입니다.' },
    trading_multiples: { label: '거래 배수', unit: 'text', plain: 'EV/EBITDA 등 비교기업 대비 밸류에이션 배수입니다.' },
    ev_bridge: { label: 'EV 브릿지', unit: 'text', plain: '시가총액에서 기업가치(EV)까지의 조정 항목입니다.' },
    qoe_flags: { label: '이익품질 플래그', unit: 'text', plain: '일회성 항목 등 이익의 질을 흔드는 신호입니다.' },
    segment: { label: '세그먼트', unit: 'text', plain: '사업부문별 실적 분해입니다.' },
    nwc_to_sales: { label: '운전자본/매출', unit: 'ratio', plain: '매출 대비 운전자본이 차지하는 비중입니다.' },

    // 금융업 카드 (_worker.js dartFinancialCards). 업권별로 어떤 카드가 뜨는지는
    // 응답의 view_presets 가 정한다.
    fin_roe: { label: 'ROE(지배주주)', unit: 'percent', plain: '지배주주 순이익 ÷ 평균 지배주주지분. 금융회사 수익성의 기본 잣대입니다.' },
    fin_roa: { label: 'ROA', unit: 'percent', plain: '순이익 ÷ 평균 총자산. 금융회사는 자산이 커서 1% 안팎이 보통입니다.' },
    fin_equity_ratio: { label: '자기자본비율(장부)', unit: 'percent', plain: '자본총계 ÷ 자산총계. 규제 자본비율(BIS·K-ICS)과는 다른 단순 장부 비율입니다.' },
    fin_leverage: { label: '레버리지', unit: 'ratio', plain: '총자산 ÷ 자본. 자기 돈 1원으로 몇 원의 자산을 굴리는지입니다.' },
    fin_debt_to_equity: { label: '부채비율', unit: 'ratio', plain: '부채 ÷ 자본. 채권 매입 자금을 얼마나 빌려서 대는지 보여 줍니다.' },
    fin_nii: { label: '순이자이익', unit: 'money', plain: '이자수익 - 이자비용. 빌려준 돈과 빌린 돈의 금리 차로 번 돈입니다.' },
    fin_net_fee: { label: '순수수료이익', unit: 'money', plain: '수수료수익 - 수수료비용. 대출 없이 서비스로 번 돈입니다.' },
    fin_credit_cost: { label: '대손비용', unit: 'money', plain: '떼일 것으로 보고 새로 쌓은 충당금(전입 - 환입)입니다. 경기가 나빠지면 커집니다.' },
    fin_credit_cost_ratio: { label: '대손비용률', unit: 'percent', plain: '대손비용 ÷ 평균 대출. 대출 100원당 얼마를 떼일 것으로 보는지입니다.' },
    fin_cir: { label: '비용효율(CIR)', unit: 'percent', plain: '판관비 ÷ 충당금 전 영업수익. 낮을수록 같은 수익을 적은 비용으로 냅니다.' },
    fin_loans: { label: '대출채권', unit: 'money', plain: '상각후원가로 잡힌 대출 잔액입니다.' },
    fin_deposits: { label: '예수부채(예금)', unit: 'money', plain: '고객에게서 받은 예금 잔액입니다.' },
    fin_ldr: { label: '예대율', unit: 'ratio', plain: '대출 ÷ 예금. 1을 넘으면 예금보다 대출이 많아 다른 조달에 기대는 몫이 있습니다.' },
    fin_fv_net: { label: '순트레이딩손익', unit: 'money', plain: '공정가치로 평가하는 금융상품에서 낸 이익 - 손실입니다.' },
    fin_trading: { label: '순트레이딩손익', unit: 'money', plain: '금융상품·파생상품·외환 거래에서 낸 이익 - 손실의 합입니다. 서로 헤지돼 있어 합계로 봐야 합니다.' },
    fin_ins_result: { label: '보험서비스결과', unit: 'money', plain: 'IFRS17 기준 보험 본업에서 낸 이익입니다.' },
    fin_inv_result: { label: '투자손익', unit: 'money', plain: '보험료로 받은 돈을 굴려서 낸 이익(보험금융비용 차감 후)입니다.' },
    fin_ins_liab: { label: '보험계약부채', unit: 'money', plain: '앞으로 보험금으로 내줘야 할 돈의 현재가치입니다.' },
    fin_csm: { label: 'CSM(보험계약마진)', unit: 'money', plain: '앞으로 인식될 보험 이익의 저장고입니다.' },
    fin_int_cov: { label: '이자보상배율', unit: 'ratio', plain: '이자 내기 전 영업이익 ÷ 이자비용. 1에 가까울수록 조달비용 부담이 큽니다.' },
    fin_inv_book: { label: '투자자산(채권 등)', unit: 'money', plain: '보유한 금융자산 합계입니다. NPL 회사는 대부분 매입한 부실채권과 그 유동화 증권입니다.' },
    fin_inv_net_purchase: { label: '채권 순매입', unit: 'money', plain: '한 해 동안 새로 사들인 금융자산 - 회수·매각분입니다. 양수면 투자를 늘린 해입니다.' },
    fin_cfo_pre_inv: { label: '매입 전 영업현금흐름', unit: 'money', plain: '채권 매입을 빼고 본 영업현금흐름입니다. 회수·이자·배당으로 실제 들어온 현금에 가깝습니다.' },
    fin_inv_yield: { label: '투자자산 수익률', unit: 'percent', plain: '(평가·처분 순손익 + 이자 + 배당) ÷ 평균 투자자산. 채권 1원이 한 해에 번 돈입니다.' },
    fin_income_mix: { label: '수익 구성', unit: 'text', plain: '영업수익이 평가·처분이익, 이자, 배당, 수수료 중 어디서 나왔는지입니다.' },
    fin_unrealized_share: { label: '미실현 평가이익 비중', unit: 'percent', plain: '세전이익 중 아직 현금으로 회수되지 않은 평가이익의 비중입니다. 높을수록 회수 결과에 따라 이익이 흔들릴 수 있습니다.' },
};

// 엔진의 사유 코드를 화면 문장으로. 모르는 코드는 그대로 보여 준다.
const KFA_REASON_KO = {
    'not_applicable:financial_entity': '금융회사에는 맞지 않는 지표',
    'not_applicable:financial_entity_industrial_revenue': '금융회사의 영업수익은 일반 매출과 성격이 달라 표시하지 않음',
    'not_applicable:unlisted': '비상장 — 시장 가격 없음',
    'missing:not_in_opendart': 'OpenDART 재무제표에 해당 계정 없음',
    'missing:csm_not_in_xbrl': 'XBRL 재무제표에 없음 — 사업보고서 본문에서 확인',
    'missing:price': '주가를 받지 못함',
};
const kfaReason = (r) => {
    if (!r) return '';
    const fy = /^missing:fy(\d{4})$/.exec(r);
    if (fy) return `${fy[1]}년 값 없음 — 이전 연도는 차트에서 확인`;
    return KFA_REASON_KO[r] || r;
};

const kfaFmt = (key, v, currency) => {
    if (v === null || v === undefined || Number.isNaN(v)) return '—';
    const unit = (KFA_CARD_META[key] || {}).unit;
    // 주당 금액은 원 단위 그대로: coNum 은 큰 금액용이라 15,410원을 "2만원"으로 뭉갠다.
    if (key === 'eps' && (currency || 'KRW') === 'KRW') return `${Math.round(v).toLocaleString('ko-KR')}원`;
    if (unit === 'money') return coNum(v, currency || 'KRW');
    if (unit === 'days') return `${Math.round(v)}일`;
    if (unit === 'ratio') return `${v.toFixed(2)}배`;
    if (unit === 'percent') return `${(v * 100).toFixed(1)}%`;
    return String(v);
};

// --- 공통 재무 시계열 (SEC·DART 양쪽에서 사용) --------------------------------
//
// One chart component for both filers. The two sources disagree on almost
// everything upstream -- US GAAP vs K-IFRS tags, 10-K/10-Q vs 사업/반기/분기
// 보고서, USD vs KRW -- but by the time a number reaches this file it is just
// a labelled point in a series, so the drawing code has no reason to know
// which side it came from. Both paths normalise into {period, value} first.
//
// Bars rather than a line: these are flows per period (a quarter's revenue),
// not a level being tracked, and a line implies interpolation between periods
// that did not happen. Bars also read correctly when values cross zero, which
// a loss-making quarter does.

// Annual points arrive as {year, value} from DART and {fy, ...} from SEC;
// quarterly as {period: '2025Q3', value}. Normalise to {period, value, label}.
const finNormPeriods = (pts, kind) => (pts || [])
    .map((p) => {
        const period = String(p.period ?? p.year ?? p.fy ?? '');
        if (!period || !Number.isFinite(p.value)) return null;
        return { period, value: p.value, label: kind === 'quarterly' ? period.replace(/(\d{4})Q(\d)/, '$1 Q$2') : period };
    })
    .filter(Boolean)
    .sort((a, b) => a.period.localeCompare(b.period));

let FIN_SERIES_MODE = 'annual';   // 'annual' | 'quarterly' -- 카드 차트 공통

// One shared tooltip element for every bar chart on the page, positioned by
// mousemove rather than relying on the browser's native <title> (which has a
// fixed delay before showing and cannot be styled -- the user asked
// specifically for "a small box next to the cursor", not the OS default).
// mouseenter/mouseleave do not bubble, so delegation uses mousemove + closest
// on document instead of a per-chart listener that would need re-attaching
// on every re-render.
let FIN_TIP_EL = null;
const finTipEnsure = () => {
    if (FIN_TIP_EL) return;
    FIN_TIP_EL = document.createElement('div');
    FIN_TIP_EL.className = 'fin-tip';
    document.body.appendChild(FIN_TIP_EL);
    document.addEventListener('mousemove', (e) => {
        const bar = e.target instanceof Element ? e.target.closest('.fin-bar') : null;
        if (!bar) { FIN_TIP_EL.classList.remove('show'); return; }
        FIN_TIP_EL.innerHTML = `<b>${bar.dataset.tipPeriod}</b><br>${bar.dataset.tipValue}`;
        const pad = 14;
        let left = e.clientX + pad, top = e.clientY + pad;
        // Keep the box on-screen when the bar sits near the right/bottom edge
        // rather than letting it render half off the viewport.
        if (left + 140 > window.innerWidth) left = e.clientX - 140 - pad;
        if (top + 46 > window.innerHeight) top = e.clientY - 46 - pad;
        FIN_TIP_EL.style.left = `${left}px`;
        FIN_TIP_EL.style.top = `${top}px`;
        FIN_TIP_EL.classList.add('show');
    });
    document.addEventListener('mouseleave', () => FIN_TIP_EL.classList.remove('show'));
};

// Chart alone, no toggle. `fmt` formats a value both for the always-visible
// per-bar label and the hover box, so the caller's own units (원/USD/배/%)
// survive rather than being re-guessed here.
//
// Period labels render as their own HTML row below the <svg> rather than as
// SVG text inside it -- a label sitting a few px above the plot's own bottom
// edge still reads as "inside the chart" at a glance, and the user asked for
// the years to sit clearly outside/under it instead.
const finPeriodBars = (pts, fmt) => {
    if (!pts.length) return '';
    finTipEnsure();
    const W = 640, H = 120, PAD_T = 12;
    const vals = pts.map((p) => p.value).filter(Number.isFinite);
    const hi = Math.max(...vals, 0);
    const lo = Math.min(...vals, 0);
    const span = (hi - lo) || Math.abs(hi) || 1;
    const plotH = H - PAD_T;
    const y = (v) => PAD_T + (1 - (v - lo) / span) * plotH;
    const zeroY = y(0);
    const slot = W / pts.length;
    const bw = Math.max(2, Math.min(slot * 0.62, 46));

    // Permanent value labels only when there is real room for them -- a dense
    // quarterly series (up to 20 bars) would turn into an unreadable smear of
    // overlapping numbers, and that density is exactly what the hover box is
    // for. A short annual series (almost always <=8) gets every value shown
    // at a glance, matching what was asked for.
    const showValueLabels = pts.length <= 8;

    // Same 8-ish-tick thinning as before, just for the label row instead of
    // SVG text -- a dense axis still cannot show every period without labels
    // colliding.
    const step = Math.max(1, Math.ceil(pts.length / 8));

    const bars = pts.map((p, i) => {
        const cx = slot * (i + 0.5);
        if (!Number.isFinite(p.value)) {
            // a year inside the range with no filing: an empty dashed slot, not a skipped column
            return `<rect class="fin-bar fin-bar-missing" data-tip-period="${finEsc(p.label)}" data-tip-value="공시 없음"
                x="${(cx - bw / 2).toFixed(1)}" y="${(zeroY - 14).toFixed(1)}" width="${bw.toFixed(1)}" height="14"></rect>`;
        }
        const top = p.value >= 0 ? y(p.value) : zeroY;
        const h = Math.max(1, Math.abs(y(p.value) - zeroY));
        const valLabelY = p.value >= 0 ? top - 4 : top + h + 11;
        return `<rect class="fin-bar ${p.value < 0 ? 'neg' : 'pos'}"
                data-tip-period="${finEsc(p.label)}" data-tip-value="${finEsc(fmt(p.value))}"
                x="${(cx - bw / 2).toFixed(1)}" y="${top.toFixed(1)}"
                width="${bw.toFixed(1)}" height="${h.toFixed(1)}"></rect>
            ${showValueLabels
                ? `<text class="fin-bars-val" x="${cx.toFixed(1)}" y="${valLabelY.toFixed(1)}" text-anchor="middle">${finEsc(fmt(p.value))}</text>`
                : ''}`;
    }).join('');

    const labels = pts.map((p, i) => `<span class="fin-bars-lbl" style="width:${(100 / pts.length).toFixed(3)}%">
        ${(i % step === 0 || i === pts.length - 1) ? finEsc(p.label) : ''}</span>`).join('');

    return `<div class="fin-bars-wrap">
        <svg class="fin-bars" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img">
            <line class="fin-bars-zero" x1="0" x2="${W}" y1="${zeroY.toFixed(1)}" y2="${zeroY.toFixed(1)}"/>
            ${bars}
        </svg>
        <div class="fin-bars-labels">${labels}</div>
    </div>`;
};

// Chart + optional 연도별/분기별 toggle + range caption. No open/close toggle
// of its own -- the card that hosts this decides when to render it, and
// renders it immediately when open (see coSeriesCard / renderKfaResult).
// `annual`/`quarterly` are the two raw series; either may be empty, and the
// mode toggle only appears when both exist -- offering a 분기별 button that
// opens an empty chart would read as a broken control.
// The last five fiscal years as a contiguous run: a year with no filing in
// between stays as an empty slot ("공시 없음") instead of silently closing up.
const finLastYears = (a, n = 5) => {
    const years = a.map((p) => Number(String(p.period).slice(0, 4))).filter(Number.isFinite);
    if (!years.length) return a;
    const last = Math.max(...years);
    const by = new Map(a.map((p) => [Number(String(p.period).slice(0, 4)), p]));
    const out = [];
    for (let y = last - n + 1; y <= last; y += 1) {
        if (y < Math.min(...years)) continue;
        out.push(by.get(y) || { period: String(y), value: null, label: String(y) });
    }
    return out;
};

// Seasonality: quarters grouped Q1..Q4, one bar per year inside each group,
// coloured by year (older = paler). Comparing Q3 with last year's Q3 is what
// a seasonal business needs; a 20-bar timeline hides it.
const FIN_YEAR_COLORS = ['#cbd5e1', '#93c5fd', '#60a5fa', '#2563eb', '#f59e0b'];
const finSeasonBars = (q, fmt, n = 5) => {
    const cells = {};
    q.forEach((p) => {
        const m = String(p.period).match(/^(\d{4})Q([1-4])$/);
        if (m) (cells[m[1]] = cells[m[1]] || {})[m[2]] = p.value;
    });
    const ys = Object.keys(cells).sort();
    if (!ys.length) return '';
    const lastY = Number(ys[ys.length - 1]);
    const years = [];
    for (let y = Math.max(Number(ys[0]), lastY - n + 1); y <= lastY; y += 1) years.push(String(y));
    const colors = FIN_YEAR_COLORS.slice(-years.length);
    finTipEnsure();
    const vals = years.flatMap((y) => [1, 2, 3, 4].map((k) => cells[y]?.[k])).filter(Number.isFinite);
    const hi = Math.max(...vals, 0), lo = Math.min(...vals, 0);
    const W = 640, H = 150, T = 12, B = 4;
    const span = (hi - lo) || Math.abs(hi) || 1;
    const yy = (v) => T + (1 - (v - lo) / span) * (H - T - B);
    const zero = yy(0);
    const group = W / 4, inner = group * 0.82, bw = inner / years.length;
    const bars = [1, 2, 3, 4].map((k) => years.map((y, j) => {
        const v = cells[y]?.[k];
        const x = (k - 1) * group + (group - inner) / 2 + j * bw;
        const tip = `data-tip-period="${y}년 ${k}분기" data-tip-value="${finEsc(Number.isFinite(v) ? fmt(v) : '공시 없음')}"`;
        if (!Number.isFinite(v)) {
            return `<rect class="fin-bar fin-bar-missing" ${tip} x="${(x + 1).toFixed(1)}" y="${(zero - 10).toFixed(1)}" width="${Math.max(1, bw - 2).toFixed(1)}" height="10"></rect>`;
        }
        const top = v >= 0 ? yy(v) : zero;
        return `<rect class="fin-bar" ${tip} style="fill:${colors[j]}" x="${(x + 1).toFixed(1)}" y="${top.toFixed(1)}"
            width="${Math.max(1, bw - 2).toFixed(1)}" height="${Math.max(1, Math.abs(yy(v) - zero)).toFixed(1)}"></rect>`;
    }).join('')).join('');
    const yoy = (y, k) => {
        const v = cells[y]?.[k], p = cells[String(Number(y) - 1)]?.[k];
        return Number.isFinite(v) && Number.isFinite(p) && p > 0 ? `${v >= p ? '+' : ''}${((v / p - 1) * 100).toFixed(1)}%` : '';
    };
    const table = `<div class="co-table-wrap"><table class="co-table fin-season-table">
        <thead><tr><th>연도</th>${[1, 2, 3, 4].map((k) => `<th>${k}분기</th>`).join('')}<th>연간 합</th></tr></thead><tbody>
        ${years.slice().reverse().map((y) => {
            const qs = [1, 2, 3, 4].map((k) => cells[y]?.[k]);
            const sum = qs.every(Number.isFinite) ? qs.reduce((a, b) => a + b, 0) : null;
            return `<tr><td><i class="fin-year-dot" style="background:${colors[years.indexOf(y)]}"></i>${y}</td>
                ${qs.map((v, i) => `<td class="pecr-num">${Number.isFinite(v) ? finEsc(fmt(v)) : '<span class="fin-note">공시 없음</span>'}
                    ${yoy(y, i + 1) ? `<br><small class="fin-note">전년 동기 ${yoy(y, i + 1)}</small>` : ''}</td>`).join('')}
                <td class="pecr-num">${Number.isFinite(sum) ? finEsc(fmt(sum)) : '—'}</td></tr>`;
        }).join('')}</tbody></table></div>`;
    return `<div class="fin-bars-wrap">
        <svg class="fin-bars" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="분기별 연도 비교">
            <line class="fin-bars-zero" x1="0" x2="${W}" y1="${zero.toFixed(1)}" y2="${zero.toFixed(1)}"/>${bars}
        </svg>
        <div class="fin-bars-labels">${[1, 2, 3, 4].map((k) => `<span class="fin-bars-lbl" style="width:25%">${k}분기</span>`).join('')}</div>
        <div class="pecr-legend">${years.map((y, j) => `<span><i style="background:${colors[j]}"></i>${y}</span>`).join('')}</div>
    </div>${table}`;
};

const finSeriesBlock = (annual, quarterly, fmt) => {
    const a = finLastYears(finNormPeriods(annual, 'annual'));
    const q = finNormPeriods(quarterly, 'quarterly');
    const both = a.length >= 2 && q.length >= 2;
    const mode = (FIN_SERIES_MODE === 'quarterly' && q.length >= 2) ? 'quarterly' : 'annual';
    if (mode === 'annual' && a.filter((p) => Number.isFinite(p.value)).length < 2) return '';
    const missing = a.filter((p) => !Number.isFinite(p.value)).map((p) => p.label);

    return `
        ${both ? `<div class="fin-series-modes" role="group" aria-label="표시 주기">
            <button type="button" class="mm-view-btn ${mode === 'annual' ? 'on' : ''}" data-fin-mode="annual">연도별</button>
            <button type="button" class="mm-view-btn ${mode === 'quarterly' ? 'on' : ''}" data-fin-mode="quarterly">분기별 (계절성)</button>
        </div>` : ''}
        ${mode === 'quarterly' ? finSeasonBars(q, fmt) : finPeriodBars(a, fmt)}
        <p class="fin-series-note">${mode === 'quarterly'
            ? '같은 분기끼리 연도별 색으로 비교 · 3개월 값 (누적 아님) · 표의 %는 전년 같은 분기 대비'
            : `${finEsc(a[0].label)} ~ ${finEsc(a[a.length - 1].label)} · 최근 ${a.length}개 사업연도${missing.length ? ` · ${finEsc(missing.join(', '))} 공시 없음` : ''}`}</p>`;
};

// ---------------------------------------------------------------- 카드 추이 (엔진 이력)
// 기본 카드에 추이가 없으면 PE/CR 엔진 스냅샷의 연도별 이력(investor_metrics.history, 최대 5년)과
// 분기 시점 잔액(quarterly.points, 8개 분기)으로 채운다. 투자지표·CR·PE 탭의 카드는 제목으로 이력을 찾는다.
const KFA_Q_FIELD = {
    net_debt: (p) => p.net_debt, current_ratio: (p) => p.current_ratio, debt_due_within_1y: (p) => p.short_term_debt,
    liquidity_coverage_1y: (p) => (p.short_term_debt ? p.cash / p.short_term_debt : null),
};
const kfaQuarterOf = (end) => { const m = /^(\d{4})-(\d{2})/.exec(end || ''); return m ? `${m[1]}Q${Math.ceil(Number(m[2]) / 3)}` : null; };
// 연구개발비 3개년: 재무제표 본문에 줄이 없는 회사가 많아 사업보고서 '연구개발비용' 표에서 읽은 값
// (kfa_pecr/industry/<corp>_v1.json 의 rd -- 회사를 열 때 loadKfaCompany 가 채운다)
const KFA_RD = {};
const kfaHistory = (pecr, key) => {
    const im = pecr?.investor_metrics || {};
    const rdDoc = key === 'rd_expense' && !(im.history || {}).rd_expense && KFA_RD[pecr?.corp_code];
    const h = rdDoc || (im.history || {})[key]
        || (key === 'z_double_prime' && Object.fromEntries(Object.entries(im.distress?.z_double_prime?.history || {}).map(([y, v]) => [y, v?.z])));
    const annual = Object.entries(h || {}).filter(([, v]) => Number.isFinite(v)).map(([year, value]) => ({ year, value }));
    const f = KFA_Q_FIELD[key];
    const quarterly = f ? (pecr?.quarterly?.points || []).map((p) => ({ period: kfaQuarterOf(p.period_end), value: f(p) }))
        .filter((p) => p.period && Number.isFinite(p.value)) : [];
    return { annual, quarterly };
};
const kfaFillSeries = (card, key, pecr) => {
    if (!card || !pecr || (card.series || []).length >= 2 || (card.quarterly || []).length >= 2) return card;
    const { annual, quarterly } = kfaHistory(pecr, key);
    if (annual.length < 2 && quarterly.length < 2) return card;
    const out = { ...card, series: annual, quarterly };
    // 카드 값이 비어 있고 엔진 이력에 올해 값이 있으면 그 값을 쓴다 (예: 이자보상배율 -- 본문의 금융비용 기준)
    const last = annual[annual.length - 1];
    const fy = Number(pecr?.investor_metrics?.fiscal_year);
    if ((card.value === null || card.value === undefined) && last && Number(last.year) === fy) {
        out.value = last.value; out.reason = null;
        out.note = key === 'interest_coverage' ? '이자비용이 재무제표 본문에 따로 없으면 금융비용(외환손실 포함)으로 나눠 낮게 나올 수 있습니다.' : '';
    }
    return out;
};
const KFA_TITLE_HIST = [
    [/^ROIC \(세후\)/, 'roic', 'pct'], [/^ROIC \(세전\)/, 'roic_pretax', 'pct'], [/^ROE \(듀퐁\)/, 'roe_dupont', 'pct'],
    [/^Altman Z'' /, 'z_double_prime', 'num'], [/^Piotroski F/, 'piotroski', 'int'], [/^총주주환원율/, 'total_payout_ratio', 'pct'],
    [/^연구개발비/, 'rd_expense', 'money'], [/^순부채$/, 'net_debt', 'money'], [/^유동비율/, 'current_ratio', 'ratio'],
    [/^이자보상배율/, 'interest_coverage', 'ratio'], [/^현금전환주기/, 'ccc_days', 'days'],
];
const kfaHistFmt = (kind) => (v) => (kind === 'pct' ? `${(v * 100).toFixed(1)}%` : kind === 'int' ? `${Math.round(v)}`
    : kind === 'money' ? coNum(v, 'KRW') : kind === 'days' ? `${v.toFixed(0)}일` : `${v.toFixed(2)}${kind === 'ratio' ? '배' : ''}`);
// 탭 HTML 이 그려진 뒤 부른다: 이력이 있는 카드만 클릭하면 그 아래에 추이가 열린다
const kfaDecorateHistory = (root, pecr) => {
    if (!root || !pecr) return;
    root.querySelectorAll('.pecr-card:not(.co-clickable):not([data-hist])').forEach((el) => {
        const title = el.querySelector('.fin-card-title')?.textContent.trim() || '';
        const hit = KFA_TITLE_HIST.find(([re]) => re.test(title));
        if (!hit) return;
        const { annual, quarterly } = kfaHistory(pecr, hit[1]);
        if (annual.length < 2 && quarterly.length < 2) return;
        el.dataset.hist = hit[1];
        el.classList.add('co-clickable');
        el.title = '클릭: 연도별 추이';
        el.addEventListener('click', (e) => {
            if (e.target.closest('[data-fin-mode]') || e.target.closest('a,button,input,select')) return;
            const open = el.querySelector('.co-kfa-chart');
            if (open) { open.remove(); el.classList.remove('open'); return; }
            const div = document.createElement('div');
            div.className = 'co-kfa-chart';
            div.innerHTML = finSeriesBlock(annual, quarterly, kfaHistFmt(hit[2]));
            el.appendChild(div); el.classList.add('open');
        });
    });
};

// ---------------------------------------------------------------- 주가 (DART 기업 화면 상단)
// /api/quote/history (Yahoo 일별 수정종가, _worker.js 프록시 -- 포트폴리오 화면과 같은 경로).
// 시장 접미사(.KS/.KQ)는 추측하지 않는다: Yahoo 는 틀린 접미사에도 다른 종목의 값을 돌려준
// 적이 있다(010130.KQ -> 현재가 520,000). kfa_market_v1.json 의 거래소로 고르고, 응답의
// exchange 가 그 시장이 아니면 버린다.
const KFA_PRICE_RANGES = [['1y', '1년'], ['2y', '2년'], ['5y', '5년']];
const KFA_PRICE_CACHE = new Map();
let KFA_PRICE_RANGE = '1y';

const kfaPriceFetch = async (code, range) => {
    const key = `${code}|${range}`;
    if (KFA_PRICE_CACHE.has(key)) return KFA_PRICE_CACHE.get(key);
    const p = (async () => {
        const ex = (await pecrMarket().catch(() => null))?.quotes?.[code]?.exchange;
        const tries = ex === 'KOSDAQ' ? [['KQ', 'KOSDAQ']] : ex === 'KOSPI' ? [['KS', 'KSE']] : [['KS', 'KSE'], ['KQ', 'KOSDAQ']];
        for (const [sfx, want] of tries) {
            const res = await fetch(`/api/quote/history?symbol=${encodeURIComponent(`${code}.${sfx}`)}&range=${range}`).catch(() => null);
            if (!res || !res.ok) continue;
            const j = await res.json().catch(() => null);
            if (j && (j.points || []).length >= 2 && (!j.exchange || j.exchange === want)) return { ...j, market: ex || (sfx === 'KQ' ? 'KOSDAQ' : 'KOSPI') };
        }
        return null;
    })();
    KFA_PRICE_CACHE.set(key, p);
    p.then((v) => { if (!v) KFA_PRICE_CACHE.delete(key); });   // 실패는 다음에 다시 시도
    return p;
};

const kfaPriceHtml = (j, range) => {
    const pts = j.points.filter(([, v]) => Number.isFinite(v));
    const dates = pts.map(([t]) => new Date(t * 1000 + 9 * 3600e3).toISOString().slice(0, 10));
    const vals = pts.map(([, v]) => v);
    const last = vals[vals.length - 1], first = vals[0];
    const hi = Math.max(...vals), lo = Math.min(...vals);
    const ma = vals.map((_, i) => (i < 59 ? null : vals.slice(i - 59, i + 1).reduce((a, b) => a + b, 0) / 60));
    const won = (v) => `${Math.round(v).toLocaleString()}원`;
    const chg = (a, b) => `${a >= b ? '+' : ''}${((a / b - 1) * 100).toFixed(1)}%`;
    const now = Number.isFinite(j.price) ? j.price : last;
    return `<div class="kfa-price-head">
            <div><span>현재가</span><b>${won(now)}</b></div>
            <div><span>${finEsc(KFA_PRICE_RANGES.find(([r]) => r === range)?.[1] || '')} 등락</span><b class="${last >= first ? 'gov-up' : 'gov-down'}">${chg(last, first)}</b></div>
            <div><span>기간 최고</span><b>${won(hi)}</b><small>현재 ${chg(last, hi)}</small></div>
            <div><span>기간 최저</span><b>${won(lo)}</b><small>현재 ${chg(last, lo)}</small></div>
            <div class="pf-mode kfa-price-ranges">${KFA_PRICE_RANGES.map(([r, l]) =>
                `<button type="button" class="pf-mode-btn ${r === range ? 'on' : ''}" data-kfa-price-range="${r}">${l}</button>`).join('')}</div>
        </div>
        ${mmLineChart(dates, vals, { unit: '원', ma5: ma, maLabel: '60일 이동평균' })}
        <p class="fin-note">${finEsc(j.market || '')} ${finEsc(j.symbol || '')} · 일별 종가(배당·분할 반영 수정주가) ·
            ${finEsc(dates[0])} ~ ${finEsc(dates[dates.length - 1])} · Yahoo Finance, 장중 지연 시세. 현재가가 마지막 종가와 다르면 오늘 장중 값입니다.</p>`;
};

const kfaPriceFill = (out, data) => {
    const box = out.querySelector('[data-kfa-price]');
    const code = data.meta?.stock_code || (/^\d{6}$/.test(data.meta?.ticker || '') ? data.meta.ticker : null);
    if (!box || !code) return;
    const range = KFA_PRICE_RANGE;
    box.innerHTML = '<p class="fin-loading">주가를 불러오는 중…</p>';
    kfaPriceFetch(code, range).then((j) => {
        if (!box.isConnected || range !== KFA_PRICE_RANGE) return;
        if (!j) { box.innerHTML = '<p class="fin-note">주가를 받지 못했습니다 (시세 서버 응답 없음). 재무 분석은 그대로 볼 수 있습니다.</p>'; return; }
        box.innerHTML = kfaPriceHtml(j, range);
        if (typeof mmWireCharts === 'function') mmWireCharts(box);
        box.querySelectorAll('[data-kfa-price-range]').forEach((b) => b.addEventListener('click', () => {
            KFA_PRICE_RANGE = b.dataset.kfaPriceRange;
            kfaPriceFill(out, data);
        }));
    });
};

// ---------------------------------------------------------------- 산업 핵심 지표
// 사업보고서 표에서 읽은 수주잔고·가동률·재고자산·연구개발비 (scripts/dart/dart_kfa/industry_kpi.py).
// 어느 것을 '핵심'으로 앞에 둘지는 업종(KSIC)이 정하고, 지주회사처럼 업종이 사업을 말해 주지 않으면 공시에 있는 표로 정한다.
const kfaPct = (v, d = 1) => (Number.isFinite(v) ? `${(v * 100).toFixed(d)}%` : '—');
const kfaYearsLine = (obj, fmt) => Object.entries(obj || {}).sort(([a], [b]) => a.localeCompare(b))
    .map(([y, v]) => `${finEsc(y)} ${finEsc(fmt(v))}`).join(' → ');
const kfaSigned = (v) => (Number.isFinite(v) ? (Math.abs(v) < 0.0005 ? '0.0%' : `${v > 0 ? '+' : '−'}${Math.abs(v * 100).toFixed(1)}%`) : '—');
// 구성 막대: 가장 큰 항목을 100%로 한 가로 막대와 이름·값
const kfaMixBars = (items) => {
    const top = Math.max(...items.map((x) => x.value), 0);
    if (!items.length || !(top > 0)) return '';
    return `<ul class="kfa-mix">${items.map((x) => `<li><span class="kfa-mix-name">${finEsc(x.name)}</span><span class="kfa-mix-note">${finEsc(x.note)}</span>
        <i style="width:${Math.max(1, (x.value / top) * 100).toFixed(1)}%"></i></li>`).join('')}</ul>`;
};
// 공개 통계(전력거래소 발전설비·항공포털 항공기 대수): 회사 파일이 아니라 한 파일에서 회사 고유번호로 찾는다
let KFA_ASSETS = null;
const kfaAssets = () => (KFA_ASSETS ||= loadFirstJson(finDataPaths('kfa_pecr/operating_assets_v1.json'), { cache: 'default' }).catch(() => null));
const kfaWithPublic = async (corp, industry) => {
    if (!corp) return industry;
    const a = await kfaAssets();
    const power = a?.power?.[corp], aircraft = a?.aircraft?.[corp];
    if (!power && !aircraft) return industry;
    const d = industry ? { ...industry } : { core: [], profile: { name: power ? '전력 (발전)' : '항공', labels: {}, from: power?.scope === 'audit' ? '감사보고서 본문' : '공개 통계' }, public_only: true };
    d.public = { power, aircraft, as_of: a.generated_at };
    const core = [...(d.core || [])];
    if (power) core.unshift('public_power');
    if (aircraft) core.splice(core.indexOf('fleet') + 1, 0, 'public_aircraft');
    d.core = core;
    return d;
};
const kfaIndustryCard = (k, d, pecr) => {
    const lab = (d.profile?.labels || {})[k];
    if (k === 'book_to_bill' && Number.isFinite(d.book_to_bill)) {
        return { title: lab || '신규수주 ÷ 매출', value: `${d.book_to_bill.toFixed(2)}배`,
            parts: `올해 신규수주 ${finEsc(coNum(d.backlog.new_orders))} ÷ 연결 매출 ${finEsc(coNum(d.revenue))}`,
            plain: '1보다 크면 새로 딴 일이 매출로 소진한 일보다 많아 수주잔고가 늘고, 작으면 줄고 있다는 뜻.' };
    }
    if (k === 'contract_assets') {
        const c = pecr?.pe_cr?.cards || {};
        const a = c.contract_assets_to_sales?.value;
        const l = c.contract_liabilities_to_sales?.value;
        if (!Number.isFinite(a)) return null;
        return { title: lab || '미청구공사(계약자산) ÷ 매출', value: kfaPct(a),
            parts: Number.isFinite(l) ? `계약부채(선수금·초과청구) ÷ 매출 ${kfaPct(l)}` : '',
            plain: '공사는 했지만 아직 청구하지 못한 돈. 매출에 비해 크거나 빠르게 늘면 나중에 손실로 바뀔 위험이 있다. 선수금(계약부채)이 더 크면 현금 사정은 유리.' };
    }
    if (k === 'volume' && d.volume?.series) {
        const v = d.volume;
        const ys = Object.keys(v.series).sort();
        const y = ys[ys.length - 1];
        const p = ys[ys.length - 2];
        const yoy = p && v.series[p] ? v.series[y] / v.series[p] - 1 : null;
        const unit = String(v.unit || '').split(/[,，]/)[0].replace(/^.*-/, '').trim();
        const n = (x) => `${Math.round(x).toLocaleString('ko-KR')}${unit ? ` ${unit}` : ''}`;
        return { title: lab || '물량 (판매·생산)', value: n(v.series[y]),
            sub: `${y}년${yoy !== null ? ` · 전년 대비 ${kfaSigned(yoy)}` : ''} · ${v.basis === '생산능력' ? '생산능력 (생산실적은 공시하지 않음)' : `${v.basis}${v.name && v.name !== v.basis ? `: ${v.name}` : ''}`}`,
            parts: [kfaYearsLine(v.series, (x) => Math.round(x).toLocaleString('ko-KR')),
                ...(v.items || []).slice(0, 4).map((x) => { const xs = Object.keys(x.series).sort(); return `${finEsc(x.name)} ${Math.round(x.series[xs[xs.length - 1]]).toLocaleString('ko-KR')}`; })].join(' · '),
            plain: '사업보고서의 판매량(있으면) 또는 생산실적 표. 매출이 값(가격) 때문에 늘었는지 양(물량) 때문에 늘었는지 가르는 숫자.' };
    }
    if (k === 'fleet' && d.fleet) {
        const f = d.fleet;
        const n = (v) => (Math.abs(v - Math.round(v)) < 0.05 ? Math.round(v) : v.toFixed(1)).toLocaleString('ko-KR');
        const air = f.kind === 'aircraft';
        const missing = !f.kind ? [] : [
            !f.items?.length && (air ? '기종별 대수' : '선종별 척수'),
            !air && !f.capacity && '톤수(DWT·TEU)',
            !f.tenure?.length && !/용선 제외/.test(f.basis || '') && (air ? '소유·리스 구분' : '사선·용선 구분')].filter(Boolean);
        return { title: lab || '선대 규모', value: `${n(f.current)}${f.kind ? '' : ' '}${f.unit}`,
            sub: [f.what && f.kind ? f.what : '', f.asof || '', f.prior ? `전년 ${n(f.prior)}${f.unit} · ${kfaSigned(f.change)}` : ''].filter(Boolean).join(' · '),
            html: kfaMixBars((f.items || []).map((x) => ({ name: x.name, value: x.count, note: [`${n(x.count)}${f.unit}`,
                Number.isFinite(x.prior) && x.prior !== x.count ? `전년 ${n(x.prior)}` : '', x.seats || ''].filter(Boolean).join(' · ') }))),
            parts: [f.models?.length ? `운용 기종: ${f.models.map((m) => `${finEsc(m.name)}${m.seats ? ` ${finEsc(m.seats)}` : ''}`).join(', ')}` : '',
                f.tenure?.length ? `${air ? '보유 형태' : '용선 형태'}: ${f.tenure.map((t) => `${finEsc(t.name)} ${n(t.count)}${f.unit}`).join(', ')}` : '',
                f.orders ? `${air ? '도입 예정' : '새로 짓는 배'} ${n(f.orders.count)}${f.unit}${f.orders.items?.length ? ` (${f.orders.items.map((t) => `${finEsc(t.name)} ${n(t.count)}`).join(', ')})` : ''}` : '',
                f.capacity ? `운항능력 ${n(f.capacity.current)} ${finEsc(f.capacity.unit)}${f.capacity.prior ? ` (전기 ${n(f.capacity.prior)})` : ''}` : '',
                f.basis ? `계산: ${finEsc(f.basis)}` : '',
                missing.length ? `공시에서 못 찾은 것: ${missing.join(', ')}` : '',
                !f.kind && f.quote ? `“${finEsc(f.quote)}”` : ''].filter(Boolean).join('<br>'),
            plain: air ? '사업보고서에 적힌 보유 항공기. 대수를 늘리는지 줄이는지가 앞으로 태울 수 있는 승객 수를 정한다.'
                : '사업보고서에 적힌 배. 선복을 늘리는지 줄이는지가 해운사의 다음 몇 년 물량을 정한다.' };
    }
    if (k === 'public_aircraft' && d.public?.aircraft) {
        const ser = d.public.aircraft.series;
        const ys = Object.keys(ser).sort();
        const y = ys[ys.length - 1], p = ys[ys.length - 2];
        return { title: '연말 보유 대수 추이', value: `${ser[y]}대`,
            sub: `${y}년 말${p ? ` · 전년 ${ser[p]}대 (${kfaSigned(ser[y] / ser[p] - 1)})` : ''}`,
            parts: kfaYearsLine(ser, (v) => `${v}대`),
            plain: '국토교통부 항공포털의 항공기 보유현황. 회사 공시와 집계 시점·범위가 달라 몇 대 차이 날 수 있다.' };
    }
    if (k === 'public_power' && d.public?.power) {
        const w = d.public.power;
        const mw = (v) => `${(v < 100 ? Math.round(v * 10) / 10 : Math.round(v)).toLocaleString('ko-KR')}MW`;
        if (w.scope === 'audit') {
            return { title: '설비용량', value: mw(w.mw), sub: '감사보고서 본문에 적힌 값',
                plain: '전력거래소 발전기 목록에 이 회사 이름이 없어 감사보고서 문장에서 읽었다. 발전원별 구분은 없다.' };
        }
        const small = w.scope === 'small';
        const more = w.units - w.plants.length;
        return { title: '설비용량 (전력거래소)', value: mw(w.mw), sub: `${small ? '비중앙급전' : '중앙급전'} 발전기 ${w.units}기`,
            html: kfaMixBars(w.by_fuel.map((x) => ({ name: x.name, value: x.mw, note: `${mw(x.mw)} · ${kfaPct(x.mw / w.mw, 0)}` }))),
            parts: `큰 발전기: ${w.plants.slice(0, 5).map((x) => `${finEsc(x.name)} ${mw(x.mw)}`).join(', ')}${more > 0 && w.plants.length > 5 ? ' 등' : ''}`,
            plain: small ? '전력거래소에 등록된 소규모(비중앙급전) 발전기를 회사 이름으로 더한 값.' : '전력거래소가 직접 급전 지시하는 발전기만 더한 값. 소규모 태양광·풍력 등은 빠져 공시한 설비용량보다 작을 수 있다.' };
    }
    if (k === 'generation' && d.generation) {
        const g = d.generation;
        const gwh = (v) => `${Math.round(v).toLocaleString('ko-KR')}GWh`;
        const last = (o) => Object.keys(o || {}).sort().pop();
        const cards = [];
        if (g.output) {
            cards.push({ title: '발전량', value: gwh(g.output.gwh),
                sub: `${d.fiscal_year}년${Number.isFinite(g.output.yoy) ? ` · 전년 대비 ${kfaSigned(g.output.yoy)}` : ''}`,
                html: g.output.items?.length > 1 ? kfaMixBars(g.output.items.slice().sort((a, b) => b.value - a.value).slice(0, 6)
                    .map((x) => ({ name: x.name, value: x.value, note: `${gwh(x.value)} · ${kfaPct(x.value / g.output.gwh, 0)}` }))) : '',
                parts: kfaYearsLine(g.output.series, gwh), plain: '사업보고서 생산실적 표의 전기 생산량 (열은 뺌).' });
        }
        const ly = last(g.load_factor?.series);
        if (ly) {
            cards.push({ title: '이용률', value: kfaPct(g.load_factor.series[ly]),
                sub: `${ly}년${Number.isFinite(g.capacity?.mw) ? ` · 공시 설비용량 ${Math.round(g.capacity.mw).toLocaleString('ko-KR')}MW` : ''}`,
                parts: kfaYearsLine(g.load_factor.series, (v) => kfaPct(v)),
                plain: `1년 내내 최대로 돌렸을 때 대비 실제 발전량. 계산: ${g.load_factor.basis}. '가동률'(멈추지 않고 대기한 시간 포함)보다 낮게 나온다.` });
        }
        if (Number.isFinite(g.price?.value)) {
            const per = g.fuel?.per_kwh;
            cards.push({ title: '전기 판매단가', value: `${g.price.value.toFixed(1)}원/kWh`,
                sub: Number.isFinite(per) ? `발전량 1kWh당 연료 매입액 ${per.toFixed(1)}원` : '연료 매입액은 공시에서 못 찾음',
                parts: [kfaYearsLine(g.price.series, (v) => `${v.toFixed(1)}원`),
                    g.price.items ? `발전소별: ${g.price.items.map((x) => `${finEsc(x.name)} ${x.value}원`).join(', ')} (${finEsc(g.price.basis)})` : ''].filter(Boolean).join('<br>'),
                plain: '사업보고서의 전기 판매단가. 연료 매입액은 그해 사들인 연료 값이라 실제 태운 연료비와 재고만큼 다르고, 열병합은 열을 만든 연료도 들어 있다.' });
        }
        if (g.fuel?.items?.length) {
            cards.push({ title: '연료 매입액', value: coNum(g.fuel.value), sub: `${d.fiscal_year}년`,
                html: g.fuel.items.length > 1 ? kfaMixBars(g.fuel.items.slice(0, 5).map((x) => ({ name: x.name, value: x.value, note: `${coNum(x.value)} · ${kfaPct(x.value / g.fuel.value, 0)}` }))) : '',
                parts: g.fuel.items.length === 1 ? finEsc(g.fuel.items[0].name) : '', plain: '사업보고서 원재료 매입 표의 연료별 금액.' });
        }
        return cards;
    }
    const plainItem = {
        customer_advances: ['선수금 (계약부채)', '고객에게 먼저 받은 돈. 앞으로 물건이나 서비스를 넘기면 매출이 된다. 늘면 다음 매출이 쌓이고 있다는 뜻.'],
        purchase_commitments: ['구매 약정', '취소할 수 없는 구매 계약으로 앞으로 내야 할 돈. 공급을 미리 잡아 둔 만큼 수요가 꺾이면 부담이 된다. 회사가 표준 태그를 붙인 금액만 들어 있다.'],
        warranty: ['제품 보증 충당부채', '이미 판 제품을 고쳐 주려고 잡아 둔 돈. 매출보다 빨리 늘면 품질 비용이 커지고 있다는 뜻.'],
        retirement: ['복구 의무 (자산은퇴의무)', '광산·유전·발전소를 닫을 때 원상복구에 쓸 돈으로 잡아 둔 부채.'],
        advertising: ['광고비', '한 해 광고비. 매출 대비 비율로 브랜드를 지키는 데 드는 비용을 본다.'],
    }[k];
    if (plainItem && d[k]) {
        const x = d[k];
        const ys = Object.keys(x.series || {}).sort();
        const p = ys[ys.length - 2];
        return { title: lab || plainItem[0], value: coNum(x.value, x.currency),
            sub: [Number.isFinite(x.to_sales) ? `매출의 ${kfaPct(x.to_sales)}` : '', p && x.series[p] ? `전년 대비 ${kfaSigned(x.value / x.series[p] - 1)}` : '',
                Number.isFinite(x.within_1y) ? `1년 안에 낼 몫 ${coNum(x.within_1y, x.currency)}` : ''].filter(Boolean).join(' · '),
            parts: `${ys.length > 1 ? kfaYearsLine(x.series, (v) => coNum(v, x.currency)) : ''}${x.note ? ` ${finEsc(x.note)}` : ''}`, plain: plainItem[1] };
    }
    if (k === 'lease_commitments' && d.lease_commitments?.items?.length) {
        const it = d.lease_commitments.items;
        const top = it[0];
        return { title: lab || '운용리스 약정 (향후 리스료)', value: `${finEsc(top.asset)} ${coNum(top.value, top.currency)}`,
            sub: Number.isFinite(top.within_1y) ? `그중 1년 안에 낼 몫 ${coNum(top.within_1y, top.currency)}` : '',
            parts: it.slice(1).map((x) => `${finEsc(x.asset)} ${coNum(x.value, x.currency)}`).join(' · '),
            plain: /^us_/.test(d.profile?.id || '') ? '빌린 건물·설비에 앞으로 내야 할 리스료 (할인하지 않은 금액). 매출이 줄어도 나가는 고정비다.'
                : '앞으로 내야 할 최소리스료(해운은 용선료). 빌린 배·컨테이너에 묶인 고정비라 운임이 빠지면 이익을 먼저 깎는다.' };
    }
    if (k === 'entities' && d.entities?.length) {
        // 중간지주(한화에어로스페이스): 연결 수주잔고를 회사별로. 상장 자회사는 이름을 누르면 그 회사 화면으로
        const es = [...d.entities].sort((a, b) => (b.is_self - a.is_self) || b.value - a.value);
        const me = es.find((e) => e.is_self);
        const tot = es.reduce((a, e) => a + e.value, 0);
        const nm = (e) => finEsc(e.name.replace(/㈜|\(주\)/g, '').replace(/\s*및\s.*$/, '').trim());
        const one = (e) => `${e.corp_code ? `<button type="button" class="kfa-ent-link" data-open-corp="${finEsc(e.corp_code)}">${nm(e)}</button>` : nm(e)} `
            + `${finEsc(coNum(e.value))} (${kfaPct(e.value / tot)})${Number.isFinite(e.backlog_years) ? ` · ${e.backlog_years.toFixed(1)}년치` : ''}`;
        return { title: lab || '회사별로 보기 (중간지주)', value: me ? `본체 ${coNum(me.value)}` : coNum(tot),
            sub: me ? `수주잔고의 ${kfaPct(me.value / tot)}${Number.isFinite(me.backlog_years) ? ` · 본체 매출 ${coNum(me.revenue)} 대비 ${me.backlog_years.toFixed(1)}년치` : ''}` : '',
            parts: es.filter((e) => e !== me).map(one).join(' · '),
            plain: '연결 수주잔고를 공시 표의 회사별 줄로 나눴다. 본체 매출은 연결 매출에서 상장 자회사 매출을 뺀 값(회사 간 거래는 못 뺌). 자회사 이름을 누르면 그 회사의 산업 카드로 간다.' };
    }
    if (k === 'sales_mix') {
        const m = d.sales_mix;
        if (m?.items?.length) {
            const tag = (x) => (x.entity ? ` [${finEsc(x.entity.replace(/㈜|\(주\)/g, '').replace(/\s*및\s.*$/, '').trim())}]` : '');
            const self = m.items.filter((x) => !x.entity).reduce((a, x) => a + x.share, 0);
            const top = m.items[0];
            return { title: lab || '주력 품목 매출', value: `${finEsc(top.name)}${tag(top)} ${kfaPct(top.share)}`,
                sub: `${m.items.some((x) => x.entity) ? `자회사 몫 빼면 본체 사업 ${kfaPct(self)} · ` : ''}${m.year}년 매출실적 표 ${coNum(m.total)}${Number.isFinite(top.yoy) ? ` · 주력 품목 전년 대비 ${kfaSigned(top.yoy)}` : m.partial_year ? ' · 누적 기간이라 증가율 생략' : ''}`,
                parts: m.items.slice(1, 6).filter((x) => x.share >= 0.005).map((x) => `${finEsc(x.name)}${tag(x)} ${kfaPct(x.share)}${Number.isFinite(x.yoy) ? ` (${kfaSigned(x.yoy)})` : ''}`).join(' · '),
                plain: '사업보고서 매출실적 표의 품목별 매출. 무엇으로 벌고 무엇이 자라는지 (수출·내수로 쪼갠 줄은 품목으로 다시 묶음).' };
        }
        // 매출실적 표에 품목이 없으면(현대모비스: 국내·해외만) 연결 주석의 영업부문으로
        const seg = (pecr?.segments?.breakdowns || []).find((b) => b.kind === 'segment');
        const rows = (seg?.rows || []).filter((r) => Number.isFinite(r.share) && r.share > 0.001);
        if (rows.length < 2) return null;
        rows.sort((a, b) => b.share - a.share);
        const one = (r) => `${finEsc(r.label)} ${kfaPct(r.share)}${Number.isFinite(r.margin) ? ` · 이익률 ${kfaPct(r.margin)}` : ''}${Number.isFinite(r.revenue_yoy) ? ` (매출 ${kfaSigned(r.revenue_yoy)})` : ''}`;
        return { title: lab || '사업부문 매출', value: `${finEsc(rows[0].label)} ${kfaPct(rows[0].share)}`,
            sub: Number.isFinite(rows[0].margin) ? `이익률 ${kfaPct(rows[0].margin)}` : '연결 주석의 영업부문',
            parts: rows.slice(1, 5).map(one).join(' · '),
            plain: '연결 주석의 영업부문별 매출과 영업이익률. 매출이 작아도 이익률이 높은 부문(예: A/S 부품)이 이익을 끌고 가는지 본다.' };
    }
    if (k === 'export_share' && d.export_share?.share) {
        const x = d.export_share;
        const ys = Object.keys(x.share).sort();
        const y = ys[ys.length - 1];
        return { title: lab || '수출 비중', value: kfaPct(x.share[y]),
            sub: `${y}년 · 수출 ${coNum(x.export[y])} / 내수 ${coNum(x.domestic[y])}`,
            parts: kfaYearsLine(x.share, (v) => kfaPct(v)),
            plain: '매출실적 표의 수출·내수 줄을 더한 비중 (별도 또는 표에 적힌 기준). 환율과 해외 수요에 얼마나 기대는지.' };
    }
    if (k === 'overseas') {
        const g = (pecr?.segments?.breakdowns || []).find((b) => b.kind === 'geography');
        let rows = (g?.rows || []).filter((r) => Number.isFinite(r.share));
        if (!rows.length) return null;
        const home = rows.find((r) => /본사\s*소재지|국내|대한민국|한국/.test(r.label));
        // '외국' 같은 소계 줄이 나머지 지역 합과 같으면 빼고 다시 나눈다 (HD현대일렉트릭: 외국 43.6% = 북미+아시아+유럽+기타)
        const others = rows.filter((r) => r !== home);
        const sub = others.find((r) => Math.abs(r.share - others.filter((o) => o !== r).reduce((a, o) => a + o.share, 0)) < 0.005);
        if (sub && others.length > 2) {
            const tot = rows.filter((r) => r !== sub).reduce((a, r) => a + r.share, 0);
            rows = rows.filter((r) => r !== sub).map((r) => ({ ...r, share: r.share / tot }));
        }
        const h = rows.find((r) => r.label === home?.label);
        const abroad = h ? 1 - h.share : null;
        return { title: lab || '해외 매출 비중', value: abroad !== null ? kfaPct(abroad) : '—',
            sub: '연결 주석의 지역별 매출',
            parts: rows.filter((r) => r !== h).sort((a, b) => b.share - a.share).slice(0, 5)
                .map((r) => `${finEsc(r.label)} ${kfaPct(r.share)}`).join(' · '),
            plain: '국내(본사 소재지) 밖에서 번 매출의 비중과 지역 구성. 화장품은 중국·미주, 방산·전력기기는 수출 지역을 본다.' };
    }
    if (k === 'estimates' && d.estimates) {
        const e = d.estimates;
        const sgn = (v) => (Number.isFinite(v) ? `${v > 0 ? '+' : v < 0 ? '−' : ''}${coNum(Math.abs(v))}` : '—');
        return { title: lab || '원가 추정 변경 효과', value: `올해 ${sgn(e.current_effect)}`,
            sub: Number.isFinite(e.future_effect) ? `앞으로 ${sgn(e.future_effect)}` : '',
            parts: [Number.isFinite(e.revenue_change) ? `총계약수익 추정 ${sgn(e.revenue_change)}` : '',
                Number.isFinite(e.cost_change) ? `총계약원가 추정 ${sgn(e.cost_change)}` : ''].filter(Boolean).map(finEsc).join(' · '),
            plain: '진행 중인 계약의 총원가·총수익 추정을 고쳐 올해 이익과 앞으로 남은 공사 이익이 얼마나 달라졌는지 (주석 "총계약수익과 총계약원가의 추정치 변경"). 원가 추정이 크게 오르면 앞으로 이익이 깎인다.' };
    }
    if (k === 'loss_provision' && d.loss_provision) {
        const l = d.loss_provision;
        const ch = Number.isFinite(l.begin) && l.begin ? l.end / l.begin - 1 : null;
        return { title: lab || '공사손실충당부채', value: coNum(l.end, l.currency),
            sub: Number.isFinite(l.begin) ? `기초 ${coNum(l.begin, l.currency)} → 기말 ${coNum(l.end, l.currency)}${ch !== null ? ` (${kfaSigned(ch)})` : ''}` : '',
            plain: '이미 손해가 날 것으로 보이는 계약의 예상 손실을 미리 비용으로 잡아 둔 돈. 줄면 저가 수주 물량이 소진되고 있다는 뜻.' };
    }
    if (k === 'inventory_allowance' && d.inventory_allowance) {
        const a = d.inventory_allowance;
        return { title: lab || '재고 평가충당금', value: kfaPct(a.ratio),
            sub: `평가 전 ${coNum(a.gross)} 중 ${coNum(a.allowance)}${a.basis ? ` · ${finEsc(a.basis)}` : ''}`,
            parts: (a.by_account || []).slice(0, 4).map((x) => `${finEsc(x.name)} ${kfaPct(x.ratio)}`).join(' · '),
            plain: '팔아도 장부값을 못 받을 것으로 보고 미리 깎아 둔 재고 비율 (저가법). 업황이 꺾이면 먼저 오르고, 회복하면 환입으로 이익이 된다.' };
    }
    if (k === 'prices' && d.prices) {
        const p = d.prices;
        const item = (x) => `${finEsc(x.name)} ${kfaSigned(x.yoy)}`;
        // 원재료가 원가의 큰 몫인 업종에서만 '마진에 유리/불리'를 말한다 (화장품은 원료비 비중이 작아 정가 대비 원료 판정이 오해를 부른다)
        const spread = ['refining', 'materials', 'shipbuilding', 'airline', 'shipping', 'power_utility', 'battery', 'order_based', 'manufacturing']
            .includes(d.profile?.id);
        const gap = spread ? p.gap_pp : null;
        return { title: lab || '제품·원재료 가격', value: `제품 ${kfaSigned(p.products_yoy)} · 원재료 ${kfaSigned(p.materials_yoy)}`,
            sub: Number.isFinite(gap) ? `가격 차 ${gap >= 0.05 ? '+' : gap <= -0.05 ? '−' : ''}${Math.abs(gap).toFixed(1)}%p — ${gap > 0 ? '제품값이 원재료값보다 덜 떨어지거나 더 올라 마진에 유리' : gap < 0 ? '원재료값이 제품값보다 덜 떨어지거나 더 올라 마진에 불리' : '같은 방향'}` : '',
            // 사업부문이 여럿인 표(한국전력)는 대표값이 첫 부문이다: 그 사실과 나머지 부문을 따로 적는다
            parts: [p.weighting ? `매출 가중 (${p.weighting.n}/${p.weighting.of}개 품목, 단순 중앙값 ${kfaSigned(p.products_yoy_median)}): `
                    + p.weighting.weights.slice().sort((a, b) => b.share - a.share).slice(0, 4)
                        .map((w) => `${finEsc(w.name.replace(/\s+/g, ''))} ${kfaPct(w.share)}·${kfaSigned(w.yoy)}`).join(' ') : '',
                p.products_basis ? `대표값 = ${finEsc(p.products_basis)}${p.materials_basis ? ` vs ${finEsc(p.materials_basis)}` : ''}` : '',
                ...['products', 'materials'].flatMap((side) => (p.by_group?.[side] || [])
                    .filter((g) => g.group !== p[`${side}_basis`] && Number.isFinite(g.yoy))
                    .map((g) => `${side === 'materials' ? '원재료 ' : ''}${finEsc(g.group.replace(/\s+/g, ' '))} ${kfaSigned(g.yoy)}`)),
                ...(p.products_basis || p.weighting ? [] : [...(p.products || []).slice(0, 4).map(item), ...(p.materials || []).slice(0, 3).map((x) => `원재료 ${item(x)}`)])]
                .filter(Boolean).join(' · '),
            plain: '사업보고서의 제품·원재료 가격변동추이 표. 품목마다 단위가 달라 가격을 빼지 않고 전년 대비 변화율의 중앙값을 비교했다.' };
    }
    const cur = d.backlog?.currency || 'KRW';
    if (k === 'backlog' && d.backlog) {
        const b = d.backlog;
        return { title: lab || '수주잔고', value: coNum(b.value, cur),
            parts: b.segments?.length ? b.segments.slice(0, 5).map((x) => `${finEsc(x.name.replace(/\s+/g, ''))} ${finEsc(coNum(x.value, cur))}`).join(' · ')
                : kfaYearsLine(b.series, (v) => coNum(v, cur)),
            plain: `아직 매출로 잡히지 않은 계약 금액. ${b.basis}.${b.note ? ` ${b.note}.` : ''}` };
    }
    if (k === 'backlog_years' && Number.isFinite(d.backlog_years)) {
        return { title: lab || '수주잔고 ÷ 매출', value: `${d.backlog_years.toFixed(1)}년치`,
            parts: d.revenue ? `수주잔고 ${finEsc(coNum(d.backlog.value, cur))} ÷ 연결 매출 ${finEsc(coNum(d.revenue, cur))}` : '',
            plain: '지금 매출 속도로 남은 일감을 다 하는 데 걸리는 햇수. 길수록 앞으로 몇 년 매출이 이미 계약돼 있다는 뜻.' };
    }
    if (k === 'utilization' && d.utilization) {
        const u = d.utilization;
        return { title: lab || '가동률', value: kfaPct(u.headline), sub: u.headline_row,
            parts: (u.rows || []).filter((r) => r.name !== u.headline_row).slice(0, 5)
                .map((r) => `${finEsc(r.name.replace(/\s+/g, ' ').slice(0, 22))} ${kfaPct(r.rate)}`).join(' · '),
            plain: '생산능력(가동 가능 시간·수량) 대비 실제 생산. 100%를 넘으면 잔업·특근으로 능력보다 더 돌렸다는 뜻.' };
    }
    if (k === 'inventory' && d.inventory) {
        const iv = d.inventory;
        const ys = Object.keys(iv.total || {}).sort();
        const y = ys[ys.length - 1];
        const days = iv.days || {};
        const prevY = Object.keys(days).sort().slice(-2, -1)[0];
        const tot = (iv.total || {})[y];
        const mix = Object.entries(iv.mix || {}).slice(0, 4)
            .map(([a, v]) => `${finEsc(a)} ${tot ? kfaPct(v / tot, 0) : finEsc(coNum(v))}`).join(' · ');
        return { title: lab || '재고자산', value: coNum(tot, iv.currency || 'KRW'),
            sub: `${y}년 말 · 총자산의 ${kfaPct((iv.share_of_assets || {})[y])}`,
            parts: `${Number.isFinite(days[y]) ? `회전일수 ${days[y].toFixed(0)}일` : ''}${prevY && Number.isFinite(days[prevY]) ? ` (전년 ${days[prevY].toFixed(0)}일)` : ''}${mix ? ` · ${mix}` : ''}`,
            plain: `재고가 팔리기까지 평균 며칠 걸리는지(${iv.days_basis || '365 ÷ 재고자산회전율'}). 연도별: ${kfaYearsLine(iv.total, (v) => coNum(v, iv.currency))}` };
    }
    if (k === 'rd' && d.rd?.values) {
        const ys = Object.keys(d.rd.values).sort();
        const y = ys[ys.length - 1];
        const ratio = (d.rd.ratio || {})[y];
        return { title: lab || '연구개발비', value: coNum(d.rd.values[y], d.rd.currency),
            sub: `${y}년${Number.isFinite(ratio) ? ` · 매출 대비 ${kfaPct(ratio)}` : ''}`,
            parts: kfaYearsLine(d.rd.values, (v) => coNum(v, d.rd.currency)),
            plain: d.rd.currency ? '10-K 손익계산서·주석의 연구개발비.' : '사업보고서 연구개발비용 표 (정부보조금 차감 전, 자산화한 개발비 포함).' };
    }
    return null;
};
const kfaIndustryHtml = (d, pecr) => {
    const cards = (d.core || []).flatMap((k) => kfaIndustryCard(k, d, pecr)).filter(Boolean);
    if (!cards.length) return '';
    return `
        <section class="fin-block fin-block-wide kfa-industry">
            <h2>산업 핵심 · ${finEsc(d.profile?.name || '')}</h2>
            <p class="kfa-industry-meta">${d.public_only ? d.public?.power?.scope === 'audit' ? '감사보고서 본문 기준 (발전 실적은 없음)' : '공개 통계 기준 (감사보고서에는 발전 실적이 없음)' : /^us_/.test(d.profile?.id || '') ? `${finEsc(d.fiscal_year)} 회계연도 10-K 주석 기준 (SEC 표준 태그)` : d.report && /감사보고서/.test(d.report) ? `${finEsc(d.report)} 주석 기준 (비상장 · 사업보고서 없음)` : d.report && d.report !== '사업보고서' ? `${finEsc(d.report)} 표 기준 (사업보고서 원문을 DART가 주지 않아 최신 정기보고서로 대신함)` : `${finEsc(d.fiscal_year || '')} 사업보고서 표 기준`} · 구분: ${finEsc(d.profile?.from || '')}</p>
            <div class="fin-cards co-kfa-cards">
                ${cards.map((c) => `
                <div class="fin-card co-kfa-card">
                    <span class="fin-card-title">${finEsc(c.title)}</span>
                    <span class="fin-card-value">${finEsc(c.value)}</span>
                    ${c.sub ? `<p class="fin-card-parts">${finEsc(c.sub)}</p>` : ''}
                    ${c.html || ''}
                    ${c.parts ? `<p class="fin-card-parts">${c.parts}</p>` : ''}
                    <p class="fin-card-plain">${finEsc(c.plain)}</p>
                </div>`).join('')}
            </div>
        </section>`;
};

let KFA_VIEW = 'basic';
let KFA_OPEN_CARD = null;

const renderKfaResult = (out, data) => {
    const views = (data.view_presets && data.view_presets.views) || {};
    const viewIds = Object.keys(views);
    if (data.pecr?.governance && !viewIds.includes('gov')) viewIds.push('gov');
    ['filings', 'supply', 'industry', 'struct'].forEach((v) => { if (!viewIds.includes(v)) viewIds.push(v); });
    if (data.meta?.listed !== false && !viewIds.includes('dividend')) viewIds.push('dividend');
    viewIds.sort((a, b) => (KFA_VIEW_ORDER.indexOf(a) + 1 || 99) - (KFA_VIEW_ORDER.indexOf(b) + 1 || 99));
    if (!viewIds.includes(KFA_VIEW)) KFA_VIEW = data.view_presets?.default_view || viewIds[0] || 'basic';
    const cardKeys = (views[KFA_VIEW] && views[KFA_VIEW].cards) || [];
    const models = (views[KFA_VIEW] && views[KFA_VIEW].models) || [];
    const cards = data.basic_cards || {};
    const currency = data.currency || 'KRW';

    out.innerHTML = `
        <div class="fin-head fin-head-sub">
            <p class="fin-headline">${finEsc(data.meta?.entity || data.label)}
               <span class="fin-chip">${finEsc(data.meta?.listed === false ? '비상장' : (data.meta?.ticker || data.label))}</span></p>
            <div class="fin-meta">
                <span>DART 공시 (${finEsc(({ CFS: '연결', OFS: '별도' })[data.meta?.fs_div] || data.meta?.fs_div || '')}) 기준 ${finEsc(data.as_of || '')}</span>
                ${data.reasons?.length ? `<span class="fin-meta-sep">·</span><span>${finEsc(data.reasons.join(' · '))}</span>` : ''}
            </div>
        </div>

        ${data.meta?.listed === false ? '' : '<section class="fin-block fin-block-wide kfa-price" data-kfa-price></section>'}

        ${KFA_VIEW === 'basic' && data.industry ? kfaIndustryHtml(data.industry, data.pecr) : ''}

        ${data.financial_profile ? `
        <div class="fin-block fin-block-wide fin-sector-note">
            <h2>금융업 기준으로 봅니다 · ${finEsc(data.financial_profile.label_ko || '')}</h2>
            <ul>${(data.financial_profile.notes || []).map((n) => `<li>${finEsc(n)}</li>`).join('')}</ul>
        </div>` : ''}

        <div class="pf-mode" role="tablist" aria-label="분석 단계">
            ${viewIds.map((v) => `<button type="button" class="pf-mode-btn ${v === KFA_VIEW ? 'on' : ''}"
                data-kfa-view="${finEsc(v)}">${finEsc(KFA_VIEW_LABELS[v] || v)}</button>`).join('')}
        </div>

        ${KFA_PECR_VIEWS.has(KFA_VIEW) ? pecrViewHtml(data, KFA_VIEW) : `
        <div class="fin-cards co-kfa-cards">
            ${cardKeys.map((key) => {
                const meta = KFA_CARD_META[key] || { label: key, unit: 'text', plain: '' };
                const card = kfaFillSeries(cards[key], key, data.pecr);
                if (!card) return `
                    <div class="fin-card co-kfa-card co-kfa-pending">
                        <span class="fin-card-title">${finEsc(meta.label)}</span>
                        <span class="fin-card-value">준비 중</span>
                        <p class="fin-card-plain">엔진이 아직 이 항목을 계산하지 않았습니다.</p>
                    </div>`;
                const open = KFA_OPEN_CARD === key;
                const hasSeries = (card.series || []).length >= 2 || (card.quarterly || []).length >= 2;
                return `
                    <div class="fin-card co-kfa-card ${open ? 'open' : ''} ${hasSeries ? 'co-clickable' : ''}"
                        data-kfa-card="${finEsc(key)}">
                        <span class="fin-card-title">${finEsc(meta.label)}</span>
                        <span class="fin-card-value${meta.unit === 'text' ? ' fin-card-value-text' : ''}">${kfaFmt(key, card.value, currency)}</span>
                        ${Array.isArray(card.components) && card.components.length ? `<p class="fin-card-parts">${card.components
                            .filter((p) => Number.isFinite(p.value))
                            .map((p) => `${finEsc(p.label)} ${p.unit === 'percent' ? `${(p.value * 100).toFixed(1)}%` : finEsc(coNum(p.value, currency))}`)
                            .join(' · ')}</p>` : ''}
                        <p class="fin-card-plain">${finEsc(meta.plain)}${card.note ? ` ${finEsc(card.note)}` : ''}${card.reason ? ` (${finEsc(kfaReason(card.reason))})` : ''}</p>
                        ${hasSeries && open ? `<div class="co-kfa-chart">${finSeriesBlock(card.series, card.quarterly,
                            (v) => kfaFmt(key, v, currency))}</div>` : ''}
                    </div>`;
            }).join('')}
        </div>`}

        ${models.length && !KFA_PECR_VIEWS.has(KFA_VIEW) ? `
        <div class="fin-note">이 단계는 다음 모델도 다룹니다: ${models.map(finEsc).join(', ')} —
            계산 로직은 아직 엔진에 없어 카드 값만 우선 표시합니다.</div>` : ''}

        <div class="fin-foot">
            <p class="fin-disclaimer">투자 판단의 책임은 본인에게 있습니다. 목표주가·매수매도 의견을 포함하지 않습니다.</p>
            <p class="fin-engine">엔진: <code>scripts/dart</code> (OpenDART) · 스키마 ${finEsc(data.schema || '')}</p>
        </div>`;

    if (KFA_PECR_VIEWS.has(KFA_VIEW)) pecrBind(out, data);
    kfaPriceFill(out, data);

    out.querySelectorAll('[data-open-corp]').forEach((b) => b.addEventListener('click', (e) => {
        e.stopPropagation();
        window.finOpenCompany?.({ corp_code: b.dataset.openCorp });
    }));
    out.querySelectorAll('[data-kfa-view]').forEach((b) => b.addEventListener('click', () => {
        if (b.dataset.kfaView === KFA_VIEW) return;
        KFA_VIEW = b.dataset.kfaView;
        KFA_OPEN_CARD = null;
        renderKfaResult(out, data);
    }));

    // The whole card opens its chart on click -- no separate "추이 보기"
    // button, so one press is one action. The mode toggle buttons live
    // inside the open card, so their clicks are excluded here or every
    // 연도별/분기별 press would also re-close the card it lives in.
    kfaDecorateHistory(out, data.pecr);
    kfaShowPanels(KFA_VIEW);
    out.querySelectorAll('.co-kfa-card.co-clickable').forEach((el) => el.addEventListener('click', (e) => {
        if (e.target.closest('[data-fin-mode]')) return;
        const key = el.dataset.kfaCard;
        KFA_OPEN_CARD = (KFA_OPEN_CARD === key) ? null : key;
        renderKfaResult(out, data);
    }));

    out.querySelectorAll('[data-fin-mode]').forEach((b) => b.addEventListener('click', (e) => {
        e.stopPropagation();
        FIN_SERIES_MODE = b.dataset.finMode;
        renderKfaResult(out, data);
    }));
};

const loadKfaCompany = async (out, inst, code, corpCode = null) => {
    out.innerHTML = `<div class="fin-block fin-block-wide"><p class="fin-loading">DART 공시 자료를 받는 중…</p></div>`;

    // Static snapshots are keyed by stock code; an unlisted filer has none.
    const staticSnap = corpCode ? null : await loadFirstJson(finDataPaths(`kfa_${code}_v1.json`));

    // A static snapshot only stands in for a live response when it carries
    // the P0 contract and doesn't flag itself stale. No `service_readiness`
    // at all (every pre-P0 snapshot under public/data/ today) counts the same
    // as an explicit live_fallback_required: true -- see
    // scripts/dart/docs/P0_WORKER_HANDOFF_FINANCIALS.md section 0.
    const staticIsCurrent = !!(staticSnap && staticSnap.service_readiness
        && staticSnap.service_readiness.live_fallback_required !== true);

    let data = staticIsCurrent ? staticSnap : null;

    // No current-per-contract snapshot -- fall back to a live OpenDART
    // lookup, which covers every KRX-listed filer but only the 12 Basic-view
    // cards (see handleDartFinancials in _worker.js for why Investor/PE/Deal
    // stay "준비 중" here instead of getting a parallel calculation port).
    let liveOnly = false;
    if (!data) {
        try {
            const q = corpCode ? `corp_code=${encodeURIComponent(corpCode)}` : `symbol=${encodeURIComponent(code)}`;
            const res = await fetch(`/api/dart-financials?${q}`, { cache: 'no-store' });
            if (res.ok) { data = await res.json(); liveOnly = true; }
        } catch (_) { /* fall through to the stale static snapshot, if any */ }
    }

    // Live also failed (or had nothing) -- a stale static snapshot still
    // beats an empty screen; use it, but say so.
    let usedLegacySnapshot = false;
    if (!data && staticSnap) {
        data = staticSnap;
        usedLegacySnapshot = true;
    }

    if (!data && corpCode) {
        // 사업보고서·XBRL 이 없는 비상장사: 엔진이 최신 감사보고서 본문 재무제표로 만든 스냅샷
        const snap = await pecrLoad(corpCode).catch(() => null);
        if (snap?.audit_only && typeof auditOnlyHtml === 'function') {
            // 비상장 외감사(고려해운)도 감사보고서 주석에서 읽히는 산업 지표가 있으면 붙인다
            const ind = await kfaWithPublic(corpCode, snap.industry_kpi);
            const kepco = ((await kfaAssets())?.targets || []).find((t) => t.corp_code === corpCode)?.why?.filter((w) => w.includes('한국전력')) || [];
            out.innerHTML = auditOnlyHtml(snap, inst)
                + (kepco.length ? `<p class="fin-note">한국전력공사 사업보고서 기준: ${finEsc(kepco.join(', '))}. 자회사를 통해 가진 몫이 들어 있을 수 있습니다.</p>` : '') + (ind ? kfaIndustryHtml(ind, snap) : '');
            return;
        }
        if (!snap) pecrRequest({ corp: corpCode });
        out.innerHTML = `
            <div class="fin-empty">
                <p class="fin-empty-title">${finEsc(inst.name_ko)}의 재무를 준비하고 있습니다</p>
                <p>사업보고서를 내지 않는 회사입니다. 최신 감사보고서의 재무제표를 읽도록 요청했습니다 — 다음 엔진 갱신 때 채워집니다.
                   감사보고서도 없는 회사(외부감사 대상이 아닌 회사)는 공개된 재무가 없습니다.</p>
            </div>`;
        return;
    }
    if (!data) {
        out.innerHTML = `
            <div class="fin-empty">
                <p class="fin-empty-title">${finEsc(inst.name_ko)}는 아직 DART 데이터가 없습니다</p>
                <p>OpenDART에 최근 3개 회계연도의 재무제표 공시(연결·별도 모두)가 없습니다.</p>
            </div>`;
        return;
    }

    // PE/CR engine snapshot (calculator-pecr.js). Industrial filers get
    // CR / PE·LBO / 딜 tabs in place of the old 투자자/PE/딜 placeholders,
    // whose cards had no engine behind them; a filer without a snapshot still
    // gets the tabs, which say so. A financial filer gets a CR tab only when
    // its snapshot has something to show there (funding maturities).
    const corp = data.meta?.corp_code || corpCode;
    [data.pecr, data.industry] = await Promise.all([
        pecrLoad(corp).catch(() => null),
        corp ? loadFirstJson(finDataPaths(`kfa_pecr/industry/${corp}_v1.json`), { cache: 'default' }).catch(() => null) : null,
    ]);
    data.industry = await kfaWithPublic(corp, data.industry);
    if (data.industry?.rd?.values && corp) KFA_RD[corp] = data.industry.rd.values;
    if (!data.pecr && corp) pecrRequest({ corp });     // no snapshot yet: queue an engine build
    const financial = !!data.entity_policy?.is_financial_entity || data.pecr?.pe_cr?.industry === 'financial';
    const basic = (data.view_presets?.views || {}).basic || { cards: [], models: [] };
    const views = { basic };
    if (data.pecr?.investor_metrics) views.metrics = { cards: [], models: [] };   // 성장·ROIC·Z/F·주주환원·희석
    if (!financial) Object.assign(views, { cr: { cards: [], models: [] }, pe: { cards: [], models: [] }, deal: { cards: [], models: [] } });
    else if (data.pecr) {
        views.cr = { cards: [], models: [] };
        if (data.pecr.stock_code) views.deal = { cards: [], models: [] };   // PER·PBR on the daily 시가총액
    }
    data.view_presets = { ...(data.view_presets || {}), default_view: 'basic', views };

    if (liveOnly) {
        data.reasons = [...(data.reasons || []), data.pecr
            ? `실시간 조회 + PE·CR 엔진 스냅샷(FY${data.pecr.fiscal_year})`
            : '실시간 조회: 기본 지표 (PE·CR 엔진 스냅샷 없음)'];
    } else if (usedLegacySnapshot) {
        data.reasons = [...(data.reasons || []), '이전 정적 스냅샷: 실시간 조회 실패로 과거 저장본을 표시합니다'];
    }

    KFA_VIEW = data.view_presets?.default_view || 'basic';
    KFA_OPEN_CARD = null;
    renderKfaResult(out, data);
};

const coTable = (rows, cols) => `
    <div class="co-table-wrap">
        <table class="co-table">
            <thead><tr><th>항목</th>${rows.map((r) => `<th>${r.fy}</th>`).join('')}</tr></thead>
            <tbody>
                ${cols.map((c) => `
                    <tr>
                        <td class="co-label">${finEsc(c.label)}${c.hint ? `<span class="co-hint">${finEsc(c.hint)}</span>` : ''}</td>
                        ${rows.map((r) => `<td>${c.fmt(r)}</td>`).join('')}
                    </tr>`).join('')}
            </tbody>
        </table>
    </div>`;

// --- DCF ---------------------------------------------------------------------
// Every number here is a consequence of three inputs the reader chooses. That is
// not a flaw to hide behind a single "fair value" figure -- it is the whole
// point, so the assumptions stay on screen and adjustable.
const CO_DCF = { growth: null, terminal: 2.5, discount: 9.0, years: 5 };
const CO_PRICE = { value: null, status: 'idle' };
let CO_DATA = null;   // 현재 렌더 중인 기업 페이로드 (통화 등)

const coDcf = (rows) => {
    const latest = rows[0];
    const base = latest.fcf;
    if (!Number.isFinite(base) || base <= 0) return null;

    const g = (CO_DCF.growth ?? 0) / 100;
    const tg = CO_DCF.terminal / 100;
    const r = CO_DCF.discount / 100;
    if (!(r > tg)) return { invalid: '할인율이 영구성장률보다 커야 합니다.' };

    const flows = [];
    let f = base;
    for (let i = 1; i <= CO_DCF.years; i++) {
        f = f * (1 + g);
        flows.push({ year: i, fcf: f, pv: f / Math.pow(1 + r, i) });
    }
    const tail = flows[flows.length - 1].fcf * (1 + tg) / (r - tg);
    const tailPv = tail / Math.pow(1 + r, CO_DCF.years);
    const ev = flows.reduce((a, x) => a + x.pv, 0) + tailPv;
    const equity = ev - (latest.net_debt ?? 0);
    const shares = latest.raw.shares;
    return {
        base, flows, tail, tailPv, ev, equity,
        tailShare: tailPv / ev,
        perShare: Number.isFinite(shares) && shares > 0 ? equity / shares : null,
        shares,
    };
};

// Historical FCF growth, as a starting point for the input rather than a
// forecast. Clamped because a single recovery year can imply 300% forever.
const coDefaultGrowth = (rows) => {
    const fcfs = rows.map((r) => r.fcf).filter((x) => Number.isFinite(x) && x > 0);
    if (fcfs.length < 3) return 5;
    const newest = fcfs[0], oldest = fcfs[fcfs.length - 1], n = fcfs.length - 1;
    const cagr = (Math.pow(newest / oldest, 1 / n) - 1) * 100;
    return Math.max(-10, Math.min(20, Math.round(cagr * 10) / 10));
};

// Forward DCF answers "what is it worth if I am right about growth". Reverse
// DCF asks the better question: at today's price, what growth is already being
// assumed? That turns a number the reader must trust into one they can judge.
const coImpliedGrowth = (rows, marketCap) => {
    if (!Number.isFinite(marketCap) || marketCap <= 0) return null;
    const latest = rows[0];
    const base = latest.fcf;
    if (!Number.isFinite(base) || base <= 0) return null;
    const targetEv = marketCap + (latest.net_debt ?? 0);

    const evAt = (g) => {
        const tg = CO_DCF.terminal / 100, r = CO_DCF.discount / 100;
        if (!(r > tg)) return null;
        let f = base, pv = 0;
        for (let i = 1; i <= CO_DCF.years; i++) { f *= (1 + g); pv += f / Math.pow(1 + r, i); }
        return pv + (f * (1 + tg) / (r - tg)) / Math.pow(1 + r, CO_DCF.years);
    };
    if (evAt(0) === null) return null;

    // EV rises monotonically in g below the discount rate, so bisection is both
    // sufficient and stable here.
    let lo = -0.5, hi = (CO_DCF.discount / 100) - 0.001;
    if (evAt(hi) < targetEv) return { unreachable: true, cap: hi * 100 };
    if (evAt(lo) > targetEv) return { unreachable: true, below: true, cap: lo * 100 };
    for (let k = 0; k < 60; k++) {
        const mid = (lo + hi) / 2;
        if (evAt(mid) < targetEv) lo = mid; else hi = mid;
    }
    return { growth: (lo + hi) / 2 * 100 };
};

const coSensitivity = (rows) => {
    const latest = rows[0];
    const base = latest.fcf;
    if (!Number.isFinite(base) || base <= 0) return null;
    const shares = latest.raw.shares;
    if (!Number.isFinite(shares) || shares <= 0) return null;

    const gs = [-5, 0, 5, 10, 15];
    const rs = [7, 8, 9, 10, 12];
    const tg = CO_DCF.terminal / 100;
    const cells = rs.map((rp) => ({
        r: rp,
        row: gs.map((gp) => {
            const g = gp / 100, r = rp / 100;
            if (!(r > tg)) return null;
            let f = base, pv = 0;
            for (let i = 1; i <= CO_DCF.years; i++) { f *= (1 + g); pv += f / Math.pow(1 + r, i); }
            const ev = pv + (f * (1 + tg) / (r - tg)) / Math.pow(1 + r, CO_DCF.years);
            return (ev - (latest.net_debt ?? 0)) / shares;
        }),
    }));
    return { gs, cells };
};

const coSensPanel = (rows, CUR) => {
    const sens = coSensitivity(rows);
    if (!sens) return '';
    const flat = sens.cells.flatMap((c) => c.row).filter(Number.isFinite);
    const lo = Math.min(...flat), hi = Math.max(...flat);
    const tone = (v) => {
        if (!Number.isFinite(v) || hi === lo) return '';
        const t = (v - lo) / (hi - lo);
        return `background: rgba(56,189,248,${(0.05 + t * 0.24).toFixed(3)})`;
    };
    return `
    <h3 class="fin-sub">민감도 — 주당 가치</h3>
    <p class="fin-note">가로: 성장률 · 세로: 할인율 · 영구성장률 ${CO_DCF.terminal}% 고정.
       한 칸만 옮겨도 값이 크게 달라진다면, 그건 이 방법의 성질이지 계산 오류가 아닙니다.</p>
    <div class="co-table-wrap">
        <table class="co-table co-sens">
            <thead><tr><th>할인율 \\ 성장률</th>${sens.gs.map((g) => `<th>${g}%</th>`).join('')}</tr></thead>
            <tbody>
                ${sens.cells.map((c) => `
                    <tr><td class="co-label">${c.r}%</td>
                        ${c.row.map((v) => `<td style="${tone(v)}">${Number.isFinite(v) ? coNum(v, CUR) : '—'}</td>`).join('')}
                    </tr>`).join('')}
            </tbody>
        </table>
    </div>`;
};

const coReversePanel = (rows, CUR, data) => {
    const price = CO_PRICE.value;
    const shares = rows[0].raw.shares;
    const mcap = (Number.isFinite(price) && Number.isFinite(shares)) ? price * shares : null;
    const imp = mcap ? coImpliedGrowth(rows, mcap) : null;

    return `
    <h3 class="fin-sub">역방향 DCF — 시장은 몇 %를 가정하고 있나</h3>
    <p class="fin-note">
        위가 "이 가정이면 얼마인가" 라면, 이건 "지금 값이 맞으려면 무엇을 믿어야 하나" 입니다.
        ${CO_PRICE.status === 'loading' ? '현재가 조회 중…'
          : CO_PRICE.status === 'fail' ? `현재가를 못 받았습니다 — 직접 넣어 보세요.` : ''}
    </p>
    <div class="co-dcf-inputs">
        <label class="co-dcf-input">
            <span>현재 주가 (${finEsc(data.currency || '')})</span>
            <input type="number" data-co-price="1" value="${Number.isFinite(price) ? price : ''}" step="0.01" min="0">
        </label>
    </div>
    ${!Number.isFinite(price) ? `<p class="fin-note">주가를 넣으면 역산합니다.</p>`
      : !Number.isFinite(shares) ? `<p class="fin-note">희석주식수를 못 읽어 시가총액을 낼 수 없습니다.</p>`
      : !imp ? `<p class="fin-note">잉여현금흐름이 없거나 음수라 역산할 수 없습니다.</p>`
      : imp.unreachable ? `
        <div class="fin-cards">
            <div class="fin-card"><span class="fin-card-title">시가총액</span>
                <span class="fin-card-value">${coNum(mcap, data.currency)}</span>
                <p class="fin-card-plain">주가 × 희석주식수 ${mmFmt(shares, 0)}</p></div>
            <div class="fin-card"><span class="fin-card-title">FCF 배수</span>
                <span class="fin-card-value">${(mcap / rows[0].fcf).toFixed(0)}배</span>
                <p class="fin-card-plain">시가총액 ÷ 최근 잉여현금흐름입니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">필요 영구성장률</span>
                <span class="fin-card-value">${(() => {
                    // 성장률로는 못 닿으니, 영구성장률을 역산해 격차의 크기를 보인다.
                    const r = CO_DCF.discount / 100, base = rows[0].fcf;
                    const target = mcap + (rows[0].net_debt ?? 0);
                    let lo = 0, hi = r - 0.0005;
                    const ev = (tg) => {
                        let f = base, pv = 0;
                        for (let i = 1; i <= CO_DCF.years; i++) { f *= (1 + tg); pv += f / Math.pow(1 + r, i); }
                        return pv + (f * (1 + tg) / (r - tg)) / Math.pow(1 + r, CO_DCF.years);
                    };
                    if (ev(hi) < target) return '해당 없음';
                    for (let k = 0; k < 60; k++) { const m = (lo + hi) / 2; if (ev(m) < target) lo = m; else hi = m; }
                    return `${((lo + hi) / 2 * 100).toFixed(1)}%`;
                })()}</span>
                <p class="fin-card-plain">할인율 ${CO_DCF.discount}% 를 유지할 때, 지금 값이 설명되려면 현금흐름이 영구히 이만큼 자라야 합니다.</p></div>
        </div>
        <p class="fin-note">
            ${imp.below ? '이 주가를 설명할 만큼 낮은 성장률이 없습니다.'
            : `성장률만으로는 닿지 않습니다 — 할인율(${CO_DCF.discount}%) 근처까지 올려도 지금 시가총액에 못 미칩니다.
               <strong>모델이 틀렸다기보다 가정이 시장과 다르다</strong>는 뜻입니다.
               장기 성장을 더 믿거나, 할인율을 더 낮게 보거나, 현금흐름 외의 것에 값이 매겨져 있거나입니다.`}
        </p>`
      : `
        <div class="fin-cards">
            <div class="fin-card"><span class="fin-card-title">시가총액</span>
                <span class="fin-card-value">${coNum(mcap, data.currency)}</span>
                <p class="fin-card-plain">주가 × 희석주식수 ${mmFmt(shares, 0)}</p></div>
            <div class="fin-card"><span class="fin-card-title">시장 내재 성장률</span>
                <span class="fin-card-value">${imp.growth.toFixed(1)}%</span>
                <p class="fin-card-plain">향후 5년 FCF가 매년 이만큼 늘어야 지금 값이 설명됩니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">과거 5년 실적</span>
                <span class="fin-card-value">${coDefaultGrowth(rows).toFixed(1)}%</span>
                <p class="fin-card-plain">같은 기간 실제 FCF 연평균 증가율입니다.</p></div>
        </div>
        <p class="fin-note">
            두 숫자의 간격이 이 주식에 걸린 기대입니다. 어느 쪽이 맞는지는 이 화면이 답하지 않습니다 —
            <strong>판단은 보는 사람의 몫</strong>이고, 이 도구는 그 판단이 무엇에 대한 것인지만 분명히 합니다.
        </p>`}`;
};

const coDcfPanel = (rows, CUR) => {
    if (CO_DCF.growth === null) CO_DCF.growth = coDefaultGrowth(rows);
    const d = coDcf(rows);
    const input = (key, label, step, min, max) => `
        <label class="co-dcf-input">
            <span>${finEsc(label)}</span>
            <input type="number" data-co-dcf="${key}" value="${CO_DCF[key]}"
                   step="${step}" min="${min}" max="${max}"><i>%</i>
        </label>`;

    return `
    <section class="fin-block fin-block-wide">
        <h2>DCF — 현금흐름 할인</h2>
        <p class="fin-lead">
            앞으로 벌어들일 잉여현금흐름을 오늘 가치로 당겨 더한 값입니다.
            <strong>세 가지 가정이 결과를 지배합니다</strong> — 그래서 숨기지 않고 여기 둡니다. 직접 바꿔 보세요.
        </p>
        <div class="co-dcf-inputs">
            ${input('growth', '향후 5년 FCF 성장률', 0.5, -30, 60)}
            ${input('terminal', '영구성장률', 0.1, 0, 5)}
            ${input('discount', '할인율 (WACC)', 0.25, 1, 30)}
            <button class="pf-btn pf-btn-ghost" data-co-dcf-reset="1">기본값</button>
        </div>
        ${!d ? '<p class="fin-note">잉여현금흐름이 음수이거나 없어 DCF를 낼 수 없습니다. 현금을 쓰는 국면의 기업에는 이 방법이 맞지 않습니다.</p>'
          : d.invalid ? `<p class="fin-note">${finEsc(d.invalid)}</p>` : `
        <div class="fin-cards">
            <div class="fin-card"><span class="fin-card-title">기업가치 (EV)</span>
                <span class="fin-card-value">${coNum(d.ev, CUR)}</span>
                <p class="fin-card-plain">향후 현금흐름 + 잔존가치의 현재가치 합입니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">주주가치</span>
                <span class="fin-card-value">${coNum(d.equity, CUR)}</span>
                <p class="fin-card-plain">기업가치에서 순부채를 뺀 값입니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">주당 가치</span>
                <span class="fin-card-value">${d.perShare === null ? '—' : coNum(d.perShare, CUR)}</span>
                <p class="fin-card-plain">${d.shares ? `희석주식수 ${mmFmt(d.shares, 0)}주 기준` : '주식수를 못 읽어 계산하지 못했습니다.'}</p></div>
            <div class="fin-card"><span class="fin-card-title">잔존가치 비중</span>
                <span class="fin-card-value">${finPct(d.tailShare)}</span>
                <p class="fin-card-plain">전체 가치 중 6년차 이후가 차지하는 몫입니다. 이 값이 높을수록 결과가 영구성장률 가정에 좌우됩니다.</p></div>
        </div>
        <div class="co-table-wrap">
            <table class="co-table">
                <thead><tr><th>연차</th>${d.flows.map((f) => `<th>${f.year}년</th>`).join('')}<th>잔존</th></tr></thead>
                <tbody>
                    <tr><td class="co-label">예상 FCF</td>${d.flows.map((f) => `<td>${coNum(f.fcf, CUR)}</td>`).join('')}<td>${coNum(d.tail, CUR)}</td></tr>
                    <tr><td class="co-label">현재가치</td>${d.flows.map((f) => `<td>${coNum(f.pv, CUR)}</td>`).join('')}<td>${coNum(d.tailPv, CUR)}</td></tr>
                </tbody>
            </table>
        </div>
        <p class="fin-note">
            기준 FCF ${coNum(d.base, CUR)} (FY${rows[0].fy} 실적) 에서 출발합니다.
        </p>
        ${coSensPanel(rows, CUR)}`}
        ${coReversePanel(rows, CUR, CO_DATA || {})}
    </section>`;
};

// --- 구조 (심층) --------------------------------------------------------------
const coStructRows = (r, CUR) => {
    const R = r.raw;
    const liab = [
        ['단기차입금·기업어음', R.debt_short],
        ['유동성 장기부채', R.debt_current_portion],
        ['매입채무', R.payables],
        ['미지급비용', R.accrued],
        ['이연수익(선수금)', R.deferred_revenue],
        ['리스부채 (유동)', R.lease_current],
        ['기타 유동부채', R.other_current],
        ['장기차입금', R.debt_long],
        ['리스부채 (비유동)', R.lease_noncurrent],
        ['이연법인세', R.deferred_tax],
        ['기타 비유동부채', R.other_noncurrent],
    ].filter(([, v]) => Number.isFinite(v));
    const asset = [
        ['현금성자산', R.cash],
        ['단기투자·유가증권', R.securities_current],
        ['매출채권', R.receivables],
        ['재고자산', R.inventory],
        ['유형자산', R.ppe],
        ['영업권', R.goodwill],
        ['무형자산', R.intangibles],
    ].filter(([, v]) => Number.isFinite(v));
    return { liab, asset };
};

const coBarList = (rows, total, CUR) => {
    const max = Math.max(...rows.map(([, v]) => Math.abs(v)), 1);
    return `<div class="mm-bars mm-bars-compact">
        ${rows.map(([label, v]) => `
            <div class="mm-bar-row">
                <span class="mm-bar-label">${finEsc(label)}</span>
                <span class="mm-bar-track"><span class="mm-bar-fill" style="width:${(Math.abs(v) / max * 100).toFixed(1)}%"></span></span>
                <span class="mm-bar-value">${coNum(v, CUR)}${total ? `<span class="co-share">${(v / total * 100).toFixed(0)}%</span>` : ''}</span>
            </div>`).join('')}
    </div>`;
};

let CO_STRUCT_OPEN = null;   // 'liab' | 'asset' | null

const coDeepPanel = (rowsDesc, CUR) => {
    const rows = [...rowsDesc].reverse();
    const latest = rowsDesc[0];
    const { liab, asset } = coStructRows(latest, CUR);

    return `
    <section class="fin-block fin-block-wide">
        <h2>부채 구조 — 언제 갚아야 하는가</h2>
        <p class="fin-lead">
            부채비율 하나로는 보이지 않는 것이 있습니다. 회사를 어렵게 만드는 건 <strong>얼마를 빚졌는지가 아니라 언제 갚아야 하는지</strong>입니다.
        </p>
        <div class="fin-cards">
            <div class="fin-card"><span class="fin-card-title">이자부 부채 합계</span>
                <span class="fin-card-value">${coNum(latest.debt_total, CUR)}</span>
                <p class="fin-card-plain">매입채무 같은 영업부채를 뺀, 이자를 무는 빚만 모은 값입니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">1년 내 만기 비중</span>
                <span class="fin-card-value">${finPct(latest.short_share)}</span>
                <p class="fin-card-plain">이자부 부채 중 1년 안에 갚거나 차환해야 하는 몫입니다. 높을수록 금리·자금시장 경색에 민감합니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">이자보상배율</span>
                <span class="fin-card-value">${coRatio(latest.interest_cover, 1)}배</span>
                <p class="fin-card-plain">영업이익이 이자비용의 몇 배인가. 1배 아래면 본업으로 이자도 못 냅니다.</p></div>
            <div class="fin-card"><span class="fin-card-title">당좌비율</span>
                <span class="fin-card-value">${finPct(latest.quick_ratio)}</span>
                <p class="fin-card-plain">재고를 뺀 유동자산으로 단기부채를 갚을 수 있는 정도입니다.</p></div>
        </div>
        ${coTable(rows, [
            { label: '이자부 부채', fmt: (r) => coNum(r.debt_total, CUR) },
            { label: '1년 내 만기', fmt: (r) => coNum(r.interest_bearing_short, CUR) },
            { label: '순부채', fmt: (r) => coNum(r.net_debt, CUR) },
            { label: '이자보상배율', fmt: (r) => coRatio(r.interest_cover, 1) },
        ])}
    </section>

    <section class="fin-block fin-block-wide">
        <h2>자산·자본 구조</h2>
        <p class="fin-lead">항목을 눌러 구성을 펼쳐 보세요.</p>
        <div class="co-struct-toggle">
            <button class="mm-view-btn ${CO_STRUCT_OPEN === 'asset' ? 'on' : ''}" data-co-struct="asset">자산 구성 (${asset.length})</button>
            <button class="mm-view-btn ${CO_STRUCT_OPEN === 'liab' ? 'on' : ''}" data-co-struct="liab">부채 구성 (${liab.length})</button>
        </div>
        ${CO_STRUCT_OPEN === 'asset' ? `
            ${coBarList(asset, latest.raw.assets, CUR)}
            <p class="fin-note">비율은 총자산 ${coNum(latest.raw.assets, CUR)} 대비입니다. 합이 100%가 되지 않는 것은 위에 없는 잔여 항목이 있기 때문입니다.</p>`
        : CO_STRUCT_OPEN === 'liab' ? `
            ${coBarList(liab, latest.raw.liabilities, CUR)}
            <p class="fin-note">비율은 총부채 ${coNum(latest.raw.liabilities, CUR)} 대비입니다.</p>`
        : ''}
        ${coTable(rows, [
            { label: '총자산', fmt: (r) => coNum(r.raw.assets, CUR) },
            { label: '총부채', fmt: (r) => coNum(r.raw.liabilities, CUR) },
            { label: '자기자본', fmt: (r) => coNum(r.raw.equity, CUR) },
            { label: '이익잉여금', fmt: (r) => coNum(r.raw.retained_earnings, CUR) },
            { label: '자기자본비율', fmt: (r) => finPct(r.equity_ratio) },
        ])}
    </section>`;
};

const coHealthPanel = (rowsDesc, CUR) => {
    const rows = [...rowsDesc].reverse();
    const latest = rowsDesc[0];
    return `
        <div class="fin-cards">
            ${coSeriesCard('revenue', '매출', '한 해 동안 벌어들인 전체 매출입니다.',
                (r) => r.raw.revenue, (v) => coNum(v, CUR))}
            ${coSeriesCard('current_ratio', '유동비율',
                '1년 안에 갚을 빚 대비 1년 안에 현금이 되는 자산. 100%를 밑돌면 단기 자금이 빠듯하다는 뜻입니다.',
                (r) => r.current_ratio, (v) => finPct(v))}
            ${coSeriesCard('debt_ratio', '부채비율 (부채/자산)',
                '자산 중 남의 돈이 차지하는 비율입니다. 업종마다 정상 범위가 크게 달라 같은 업종끼리 비교해야 합니다.',
                (r) => r.debt_ratio, (v) => finPct(v))}
            ${coSeriesCard('operating_margin', '영업이익률', '매출 100원으로 본업에서 남긴 이익입니다.',
                (r) => r.operating_margin, (v) => finPct(v))}
            ${coSeriesCard('roe', 'ROE',
                '주주 돈으로 낸 수익률입니다. 빚을 많이 쓰면 자연히 높아지므로 부채비율과 같이 봐야 합니다.',
                (r) => r.roe, (v) => finPct(v))}
        </div>
        <section class="fin-block fin-block-wide">
            <h2>연도별 추이</h2>
            ${coTable(rows, [
                { label: '매출', fmt: (r) => coNum(r.raw.revenue, CUR) },
                { label: '영업이익', fmt: (r) => coNum(r.raw.operating_income, CUR) },
                { label: '순이익', fmt: (r) => coNum(r.raw.net_income, CUR) },
                { label: '영업이익률', fmt: (r) => finPct(r.operating_margin) },
                { label: '유동비율', fmt: (r) => finPct(r.current_ratio) },
                { label: '부채비율', fmt: (r) => finPct(r.debt_ratio) },
            ])}
        </section>`;
};

const coValuationPanel = (rowsDesc, CUR) => {
    const rows = [...rowsDesc].reverse();
    const latest = rowsDesc[0];
    return `
        <div class="fin-cards">
            ${coSeriesCard('fcf', '잉여현금흐름 (FCF)',
                '영업으로 번 현금에서 설비투자를 뺀 값입니다. 배당·자사주·부채상환에 쓸 수 있는 실제 여윳돈입니다.',
                (r) => r.fcf, (v) => coNum(v, CUR))}
            ${coSeriesCard('cfo', '영업활동현금흐름',
                '실제로 영업에서 걷어들인 현금입니다. 회계상 이익과 다를 수 있습니다.',
                (r) => r.raw.cfo, (v) => coNum(v, CUR))}
            ${coSeriesCard('fcf_margin', 'FCF 마진',
                '매출이 현금으로 남는 비율입니다. 이익은 나는데 이 값이 낮으면 회계 이익과 현금이 어긋난다는 신호입니다.',
                (r) => r.fcf_margin, (v) => finPct(v))}
            ${coSeriesCard('net_debt', '순부채',
                '이자부 부채에서 현금·단기투자를 뺀 값입니다. 음수면 빚보다 현금이 많다는 뜻입니다.',
                (r) => r.net_debt, (v) => coNum(v, CUR))}
            ${coSeriesCard('roa', 'ROA',
                '자산 전체로 낸 수익률입니다. ROE와 벌어지면 그 차이가 레버리지에서 옵니다.',
                (r) => r.roa, (v) => finPct(v))}
        </div>
        <section class="fin-block fin-block-wide">
            <h2>현금 흐름</h2>
            ${coTable(rows, [
                { label: '영업현금흐름', fmt: (r) => coNum(r.raw.cfo, CUR) },
                { label: '설비투자 (CapEx)', fmt: (r) => coNum(r.raw.capex, CUR) },
                { label: '잉여현금흐름', fmt: (r) => coNum(r.fcf, CUR) },
                { label: 'FCF 마진', fmt: (r) => finPct(r.fcf_margin) },
                { label: '순이익', hint: '현금과 비교', fmt: (r) => coNum(r.raw.net_income, CUR) },
            ])}
            <p class="fin-note">
                순이익과 영업현금흐름이 오래 벌어져 있으면 이유를 봐야 합니다 — 매출채권이 쌓였거나, 재고가 늘었거나,
                회계상 이익이 현금으로 들어오지 않는 구조일 수 있습니다.
            </p>
        </section>
        ${coDcfPanel(rowsDesc, CUR)}`;
};

// The SEC side's counterpart to the DART cards' 추이 보기 -- same component
// underneath (finSeriesBlock), so one filer's chart cannot drift from the
// other's. `pick` reads this card's value out of a derived row, which is what
// lets a single definition serve both the headline figure and every point in
// the series behind it.
let CO_OPEN_CARD = null;
let CO_SERIES_ROWS = { annual: [], quarterly: [] };

const coSeriesCard = (key, title, plain, pick, fmt) => {
    const { annual, quarterly } = CO_SERIES_ROWS;
    const latest = annual.length ? annual[annual.length - 1] : null;
    const toPoints = (rowsAsc) => rowsAsc
        .map((r) => ({ period: r.period, value: pick(r) }))
        .filter((p) => p.period && Number.isFinite(p.value));
    const a = toPoints(annual);
    const q = toPoints(quarterly);
    const open = CO_OPEN_CARD === key;
    const hasSeries = a.length >= 2 || q.length >= 2;

    return `<div class="fin-card co-kfa-card ${open ? 'open' : ''} ${hasSeries ? 'co-clickable' : ''}"
        data-co-card="${finEsc(key)}">
        <span class="fin-card-title">${finEsc(title)}</span>
        <span class="fin-card-value">${latest ? fmt(pick(latest)) : '—'}</span>
        <p class="fin-card-plain">${finEsc(plain)}</p>
        ${hasSeries && open ? `<div class="co-kfa-chart">${finSeriesBlock(a, q, fmt)}</div>` : ''}
    </div>`;
};

const coRenderLevel = (level, rowsDesc, data, qrowsDesc = []) => {
    const CUR = data.currency || 'KRW';
    // Oldest-first is what the chart wants; the panels' own tables still take
    // the descending list they were written against.
    CO_SERIES_ROWS = {
        annual: [...rowsDesc].reverse(),
        quarterly: [...qrowsDesc].slice().sort((x, y) => String(x.period).localeCompare(String(y.period))),
    };
    const parts = coLevelsUpTo(level).map((id) => {
        if (id === 'health') return coHealthPanel(rowsDesc, CUR);
        if (id === 'valuation') return coValuationPanel(rowsDesc, CUR);
        return coDeepPanel(rowsDesc, CUR);
    });
    return parts.join('\n<hr class="co-sep">\n');
};
