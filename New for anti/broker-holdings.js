// 증권사 잔고 파일 가져오기. 파일은 사용자의 Mac 에서 tools/broker_connect 가 만든다 (조회 전용).
// 앱키는 이 사이트에 오지 않고, 파일도 브라우저 안에서만 읽는다. 시세 조회에 종목 코드만 나간다.
// pfLoad·pfSave·pfSpot·PF_MAX·PF_REGISTRY 는 portfolio.js, divp* 는 calculator-dividend.js 것을 쓴다.

const BRK_FORMAT = 'chokepoint-broker-holdings';
const BRK_SUFFIX = { HK: '.HK', JP: '.T', SH: '.SS', SZ: '.SZ' };

// 가져오기 버튼 옆 작은 표. 연결은 앱이 아니라 계좌 단위라, 같은 계좌를 쓰는 화면 이름을 적는다.
const BRK_SUPPORTED = [
    { name: '토스증권', mts: '토스 앱', hts: '토스증권 PC (웹)' },
    { name: '한국투자증권', mts: '한투 앱', hts: 'eFriend Plus' },
];
const BRK_GUIDE = 'https://github.com/sunbininfokim-yeon/global-trade-dashboard/blob/main/tools/broker_connect/README.md';
const brkSupportHtml = () => `
    <div class="pf-brokers">
        <table><caption>잔고 파일을 지원하는 증권사</caption>
            <thead><tr><th scope="col">증권사</th><th scope="col">MTS</th><th scope="col">HTS</th></tr></thead>
            <tbody>${BRK_SUPPORTED.map((b) => `<tr><th scope="row">${b.name}</th><td>${b.mts}</td><td>${b.hts}</td></tr>`).join('')}</tbody></table>
        <p>다른 증권사는 엑셀·CSV로 넣어 주세요. <a href="${BRK_GUIDE}" target="_blank" rel="noopener">파일 받는 법</a></p>
    </div>`;

const brkNum = (v) => {
    const n = v === null || v === undefined || v === '' ? null : Number(v);
    return Number.isFinite(n) && n > 0 ? n : null;
};

const brkParse = (text) => {
    let doc = null;
    try { doc = JSON.parse(text); } catch (_) { /* 아래에서 알린다 */ }
    if (!doc || doc.format !== BRK_FORMAT || !Array.isArray(doc.brokers)) throw new Error('증권사 잔고 파일이 아닙니다. broker_connect 로 받은 파일을 골라 주세요.');
    if (doc.version !== 1) throw new Error('잔고 파일 버전이 이 화면과 맞지 않습니다. 페이지를 새로고침해 주세요.');
    const brokers = doc.brokers.map((b) => ({
        id: String(b.id), label: String(b.label), paper: !!b.paper, scope: String(b.scope || ''),
        holdings: b.holdings.map((h) => {
            const quantity = brkNum(h.quantity);
            if (!quantity || !h.code || !h.market || !h.currency) throw new Error(`${b.label}: 읽을 수 없는 종목이 있어 가져오지 않았습니다.`);
            return { key: `${h.market}:${h.code}`, market: String(h.market), code: String(h.code), name: String(h.name || h.code),
                currency: String(h.currency), quantity, avg: brkNum(h.avg_price), last: brkNum(h.last_price) };
        }),
    }));
    return { brokers, failed: (Array.isArray(doc.failed) ? doc.failed : []).map((f) => ({ label: String(f.label), error: String(f.error) })), day: String(doc.fetched_at || '').slice(0, 10) };
};

// 시세용 심볼 후보. 한국은 코스피·코스닥 접미사를 모르므로 둘 다 내고 아래에서 가려낸다.
const brkSymbols = ({ market, code }) => {
    if (market === 'KR') return [`${code}.KS`, `${code}.KQ`];
    if (market === 'US') return [code.replace(/[./\s]/g, '-')];
    if (market === 'HK') return [`${code.replace(/^0+/, '').padStart(4, '0')}.HK`];
    return BRK_SUFFIX[market] ? [code + BRK_SUFFIX[market]] : [];
};

// 합성 레버리지 항목은 기초자산 심볼을 빌려 쓰므로 실제 보유와 맞추면 안 된다
const brkKnown = (symbols) => (PF_REGISTRY || []).find((it) => symbols.includes(it.yahoo) && !it.synthetic_leverage && !it.proxy) || null;

// Yahoo 는 틀린 접미사에 다른 종목 값을 주기도 한다. 증권사 현재가와 비슷한 쪽만 받아들인다.
const brkResolve = async (h) => {
    const symbols = brkSymbols(h);
    const known = brkKnown(symbols);
    const found = [];
    for (const symbol of known ? [known.yahoo] : symbols) {
        const spot = await pfSpot(symbol, h.currency).catch(() => null);
        if (!(spot?.price > 0) || spot.currency !== h.currency) continue;
        const gap = h.last ? Math.abs(spot.price / h.last - 1) : null;
        if (h.market === 'KR' && !known && gap !== null && gap > 0.35) continue;
        found.push({ symbol, spot, known, gap });
    }
    if (found.length > 1 && !h.last) return null;      // 어느 시장인지 가릴 근거가 없다
    return found.sort((a, b) => a.gap - b.gap)[0] || null;
};

// 증권사별 수량(lots)을 합쳐 한 줄로 만든다. 평단가를 모르는 곳이 섞이면 평단가는 비운다.
const brkTotals = (lots) => {
    const list = Object.values(lots);
    const shares = list.reduce((a, l) => a + l.shares, 0);
    const avgLocal = list.every((l) => l.avg > 0) ? list.reduce((a, l) => a + l.avg * l.shares, 0) / shares : null;
    return { shares, avgLocal };
};

// 순수 함수. 파일에 든 증권사의 수량만 통째로 새 값으로 바꾸고, 다른 증권사와 직접 입력한 줄은 둔다.
const brkMerge = (positions, doc, resolved, max) => {
    const manual = positions.filter((p) => !p.lots);
    const rows = new Map(positions.filter((p) => p.lots).map((p) => [p.brokerKey, { ...p, lots: { ...p.lots } }]));
    const before = new Set(rows.keys());
    const unresolved = [];
    for (const b of doc.brokers) {
        for (const row of rows.values()) delete row.lots[b.id];
        for (const h of b.holdings) {
            const hit = resolved.get(h.key);
            const row = rows.get(h.key);
            if (!hit && !row) { unresolved.push(`${b.label} ${h.name} (${h.code}): 가격 이력을 찾지 못해 뺐습니다`); continue; }
            const inst = hit ? { name_ko: h.name, yahoo: hit.symbol, currency: h.currency, asset_class: hit.known?.asset_class || 'equity',
                leveraged: !!hit.known?.leveraged, leverage_factor: 1, proxy: false } : row.inst;
            rows.set(h.key, { id: `broker:${h.key}`, brokerKey: h.key, side: 'long', mode: 'shares', inst,
                price: h.last || hit?.spot.price || row.price, fx: hit ? hit.spot.fx : row.fx, pricedAt: doc.day,
                lots: { ...(row?.lots || {}), [b.id]: { shares: h.quantity, avg: h.avg, label: b.label, paper: b.paper } } });
        }
    }
    const alive = [...rows.values()].filter((r) => Object.keys(r.lots).length).map((r) => ({ ...r, ...brkTotals(r.lots) }));
    alive.sort((a, b) => b.shares * b.price * b.fx - a.shares * a.price * a.fx);
    const room = Math.max(0, max - manual.length);
    const kept = alive.slice(0, room);
    const over = alive.slice(room).map((r) => `${r.inst.name_ko}: 최대 ${max}종을 넘어 평가액이 작은 순으로 뺐습니다`);
    const symbols = new Map(manual.map((p) => [p.inst?.yahoo, p]).filter(([y]) => y));
    const doubled = kept.filter((r) => symbols.has(r.inst.yahoo)).map((r) => `${r.inst.name_ko}: 직접 입력한 줄과 겹쳐 두 번 더해집니다. 같은 주식이면 직접 입력한 쪽을 지워 주세요`);
    return { positions: [...manual, ...kept], held: kept.length, gone: [...before].filter((k) => !alive.some((r) => r.brokerKey === k)).length,
        notes: [...unresolved, ...over, ...doubled] };
};

const brkImport = async (file, onProgress) => {
    const doc = brkParse(await file.text());
    const all = [...new Map(doc.brokers.flatMap((b) => b.holdings).map((h) => [h.key, h])).values()];
    const resolved = new Map();
    for (const [i, h] of all.entries()) {
        onProgress(`시세 확인 중… ${i + 1}/${all.length}`);
        const hit = await brkResolve(h);
        if (hit) resolved.set(h.key, hit);
    }
    const pf = pfLoad() || pfBlank();
    const res = brkMerge(pf.positions, doc, resolved, PF_MAX);
    pf.positions = res.positions;
    pfSave(pf);
    const status = `${doc.brokers.map((b) => `${b.label} ${b.holdings.length}종목 (${b.scope})`).join(', ')} 반영 · ${doc.day} 기준`
        + (res.gone ? ` · 이제 없는 ${res.gone}종목 삭제` : '')
        + (doc.brokers.some((b) => b.paper) ? ' · 모의투자나 예시 잔고가 섞여 있습니다' : '');
    return { status, notes: [...doc.failed.map((f) => `${f.label}: 받지 못해 이전 값을 그대로 뒀습니다 (${f.error})`), ...res.notes] };
};

const brkMoney = (v, cur) => (cur === 'KRW' ? `${Math.round(v).toLocaleString('ko-KR')}원` : `${v.toLocaleString('ko-KR', { maximumFractionDigits: 2 })} ${cur}`);

// 평가손익은 거래 통화로 낸다. 매수 당시 환율을 받지 않으므로 원화 손익은 계산하지 않는다.
const brkRowHtml = (p) => {
    const cur = p.inst.currency;
    const where = Object.values(p.lots).map((l) => `${l.label} ${l.shares.toLocaleString('ko-KR', { maximumFractionDigits: 6 })}주`).join(' · ');
    let pnl = '평단가 정보 없음';
    if (p.avgLocal > 0) {
        const gain = (p.price - p.avgLocal) * p.shares;
        const pct = (p.price / p.avgLocal - 1) * 100;
        pnl = `평단 ${brkMoney(p.avgLocal, cur)} · 평가손익 ${gain >= 0 ? '+' : ''}${brkMoney(gain, cur)} (${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%${cur === 'KRW' ? '' : ', 환율 변동 제외'})`;
    }
    return `<span class="pf-row-sub">${finEsc(where)}</span><span class="pf-row-sub">${finEsc(pnl)}</span>`;
};

// 배당 계산기로 넘기기: 이미 담은 종목은 평단가·주식수만 바꾸고 고쳐 둔 배당금·세율은 둔다.
const brkToDividend = async (items, max, lookup, onProgress) => {
    const bare = (y) => String(y).replace(/\.K[SQ]$/, '');
    const rows = (pfLoad() || pfBlank()).positions.filter((p) => p.lots);
    const notes = [];
    for (const [i, p] of rows.entries()) {
        onProgress(`배당 자료 확인 중… ${i + 1}/${rows.length}`);
        const mine = { shares: String(p.shares), ...(p.avgLocal > 0 ? { avg: divpStr(p.avgLocal) } : {}) };
        const old = items.find((x) => bare(x.yahoo) === bare(p.inst.yahoo));
        if (old) { Object.assign(old, mine); continue; }
        if (items.length >= max) { notes.push(`${p.inst.name_ko}: 최대 ${max}종목을 넘어 뺐습니다`); continue; }
        const d = await lookup(p.inst).catch(() => null);
        if (!d) { notes.push(`${p.inst.name_ko}: 배당 자료를 받지 못했습니다`); continue; }
        items.push({ name: p.inst.name_ko, yahoo: p.inst.yahoo, currency: p.inst.currency, ...d, avg: '', ...mine,
            dps: divpStr(d.dps), dps0: d.dps, tax: String(DIV_TAX[d.cur] ?? '') });
    }
    return { count: rows.length, notes };
};
