// 배당 계산기: 기업가치 계산기 탭(한 종목)과 포트폴리오 계산기 토글(여러 종목). 평단가·주식수·기간을 넣으면 배당률과 받을 배당금을 계산한다.
// 기업가치 쪽 입력값은 저장하지 않고, 포트폴리오 쪽은 이 브라우저(localStorage)에만 남긴다. finEsc·pecrPx·pecrLive 는 calculator.js / calculator-pecr.js 것을 쓴다.

const DIV_TAX = { KRW: 15.4, USD: 15 };
const DIV_STATE = {};
const DIV_LONG_NOTE = '보유 기간과 배당 증가율은 여러 해 동안 받을 누적 배당금에만 쓰이고, 위의 배당률은 바꾸지 않습니다. 해마다 그해 배당을 모두 받는다고 봅니다.';
const DIV_LONG_TITLE = '앞으로 여러 해 동안 받을 배당금 계산하기 (선택)';
const DIV_HOLD_NOTE = '배당은 오래 가졌는지가 아니라 배당기준일에 주주인지로 정해집니다. 한국 주식은 배당기준일 2영업일 전까지, 미국 주식은 배당락일 전 거래일까지 사야 그 배당을 받습니다.';

// "20,000" 같은 쉼표 입력을 받는다. 빈칸·글자·음수는 null.
const divNum = (raw) => {
    const s = String(raw ?? '').replace(/[,\s]/g, '');
    if (!/^\d*\.?\d+$|^\d+\.$/.test(s)) return null;
    const v = Number(s);
    return Number.isFinite(v) ? v : null;
};

// 순수 계산. 재투자는 해마다 받은 세후 배당으로 reinvestPrice 에 (소수점 주식까지) 다시 산다고 본다.
const divCalc = ({ avg, shares, years, dps, growth = 0, tax = 0, reinvest = false, reinvestPrice = null }) => {
    if (!(avg > 0) || !(shares > 0) || !(years >= 1) || !(dps >= 0)) return null;
    const n = Math.min(50, Math.floor(years));
    const principal = avg * shares;
    const px = reinvestPrice > 0 ? reinvestPrice : avg;
    let held = shares, gross = 0, net = 0;
    const rows = [];
    for (let t = 1; t <= n; t += 1) {
        const d = dps * (1 + growth / 100) ** (t - 1);
        const g = d * held, a = g * (1 - tax / 100);
        gross += g; net += a;
        rows.push({ t, dps: d, held, gross: g, net: a, cumGross: gross, cumNet: net, yoc: d / avg });
        if (reinvest) held += a / px;
    }
    return { principal, years: n, yieldOnCost: dps / avg, firstGross: rows[0].gross, firstNet: rows[0].net, gross, net,
        grossToPrincipal: gross / principal, netToPrincipal: net / principal, endShares: held, rows };
};

const divSource = (data) => {
    const snap = data.pecr;
    const q = snap?.stock_code ? PECR_MARKET?.quotes?.[snap.stock_code] : null;
    const dv = snap?.investor_metrics?.shareholder?.dividends || null;
    const latest = (o) => { const y = Object.keys(o || {}).filter((k) => Number.isFinite(o[k])).sort().pop(); return y ? { year: y, dps: o[y] } : null; };
    const fy = String(snap?.fiscal_year || '');
    const us = snap?.source === 'SEC';
    // 기본값은 시세 파일의 최근 배당이다: 한국은 최근 12개월 합계, 미국은 최근 정기 배당의 1년 환산(특별배당 제외).
    // 연간 보고서 값은 그 뒤의 분기배당이 빠져 낡고, 미국은 한 분기 금액이 1년으로 태그된 회사도 있어(V 등) 시세 값이 없을 때만 쓴다.
    const pick = (ref, filed) => (Number.isFinite(ref?.value) ? { dps: ref.value, basis: us ? 'annualized' : 'ttm', filed: us ? null : filed } : filed && { ...filed, basis: 'filed' });
    const kinds = {
        common: { label: '보통주', price: q?.price, hit: pick(q?.naver_reference?.dividend, latest(dv?.dps_common) || (dv?.none_paid ? { year: fy, dps: 0 } : null)) },
        preferred: q?.preferred || latest(dv?.dps_preferred)
            ? { label: '우선주', price: q?.preferred?.price, hit: pick(q?.preferred?.naver_reference?.dividend, latest(dv?.dps_preferred)) } : null,
    };
    return { kinds, dv, q, us, cur: snap?.currency || (data.meta?.currency) || 'KRW' };
};

// 주당 배당금이 어떤 값인지 한 줄로. 두 화면이 같이 쓴다.
const divBasisText = (hit, us, money) => (hit.basis === 'payments' ? (hit.dps === 0 ? '최근 12개월에 지급된 배당(분배금)이 없어 0으로 넣었습니다(Yahoo Finance).'
        : `주당 배당금은 최근 12개월 지급 내역의 합계 ${money(hit.dps)}입니다(Yahoo Finance). ETF가 연말에 한 번 나눠 주는 매매차익이 있으면 함께 들어 있습니다.`)
        + (hit.since ? ` 자료가 ${hit.since}부터만 있어(최근 상장 등) 아직 1년치가 아닙니다. 실제 연간 배당률은 이보다 높을 수 있습니다.` : '')
        + (hit.ref ? ` 네이버 증권의 연간 배당금은 ${money(hit.ref)}으로 더 큽니다. 지급 내역이 빠졌을 수 있으니 확인하고 고쳐 주세요.` : '')
    : hit.basis === 'ttm' ? `주당 배당금은 최근 12개월 합계 ${money(hit.dps)}입니다(네이버 증권${hit.on ? `, ${hit.on} 기준. 네이버가 결산 배당이 정해질 때까지 값을 비워 두어 마지막 값을 씁니다` : ''}).`
    : hit.basis === 'annualized' ? `주당 배당금은 최근 정기 배당을 1년으로 환산한 ${money(hit.dps)}입니다(네이버 증권, 특별배당 제외).`
        : hit.dps === 0 ? `FY${hit.year} 기준 현금배당 기록이 없어 0으로 넣었습니다. 예상 배당금을 직접 넣어 볼 수 있습니다.`
            : `주당 배당금은 FY${hit.year} ${us ? 'SEC 10-K' : '사업보고서'} 연간 합계 ${money(hit.dps)}입니다.`);
// 최근 12개월이 직전 사업연도의 1.5배를 넘으면 일회성 배당이 섞였을 수 있다.
const divJump = (hit) => ['ttm', 'payments'].includes(hit?.basis) && hit.filed?.dps > 0 && hit.dps > 1.5 * hit.filed.dps;
const divJumpText = (hit, money) => `최근 12개월 배당이 FY${hit.filed.year} 연간 ${money(hit.filed.dps)}보다 크게 늘었습니다. 특별배당처럼 한 번만 준 금액이 섞였다면 앞으로도 이만큼 받는다고 볼 수 없습니다.`;

// --- 회차별(분기별) 배당 내역 ---
let DIV_PAYMENTS = null;
const divPaymentsLoad = async () => {
    if (!DIV_PAYMENTS) DIV_PAYMENTS = (await loadFirstJson(finDataPaths('dividends_v1.json')).catch(() => null))?.symbols || null;
    return DIV_PAYMENTS;
};
// 국내 나머지 종목(ETF·리츠 등)과 해외 ETF·리츠는 파일이 커서 필요할 때만 받는다. 실패하면 다음에 다시 받는다.
const DIV_MORE = {};
const divMoreLoad = (group) => {
    DIV_MORE[group] ||= loadFirstJson(finDataPaths(`dividends_${group}_v1.json`)).then((d) => d?.symbols || {}).catch(() => { delete DIV_MORE[group]; return {}; });
    return DIV_MORE[group];
};
// 종목 하나의 지급 내역. 큰 파일에서 찾은 줄은 DIV_PAYMENTS 에 넣어 화면이 바로 읽게 한다.
const divPaymentsOf = async (symbol) => {
    const main = await divPaymentsLoad();
    if (main?.[symbol]) return main[symbol];
    const row = (await divMoreLoad(/\.K[SQ]$/.test(symbol) ? 'kr' : 'world'))[symbol];
    if (row) (DIV_PAYMENTS ||= {})[symbol] = row;
    return row;
};
// 이름이 실린 종목(국내 ETF, 해외 리츠)을 이름·코드로 찾는다. 띄어쓰기는 무시한다: 'tiger리츠' → TIGER 리츠부동산인프라
const divFundRows = async () => (await Promise.all(['kr', 'world'].map(async (g) => Object.entries(await divMoreLoad(g))
    .filter(([, r]) => r.name).map(([symbol, r]) => ({ id: `div:${symbol}`, name_ko: r.name, yahoo: symbol, currency: r.currency, asset_class: g === 'kr' ? 'etf' : 'equity',
        key: `${r.name} ${symbol}`.toLowerCase().replace(/\s/g, '') }))))).flat();
const divFundSearch = (rows, q) => {
    const words = String(q).toLowerCase().split(/\s+/).filter(Boolean);
    return words.length ? rows.filter((x) => words.every((w) => x.key.includes(w))).sort((a, b) => a.name_ko.length - b.name_ko.length).slice(0, 8) : [];
};
// 최근 1년치 지급분. 배당락일은 해마다 며칠씩 움직인다: 25일 여유를 두고 담아 올해 회차가 늦어질 때 한 회가 비지 않게 하고,
// 같은 회차가 두 번 잡히면 오래된 쪽을 뺀다.
const divLastYear = (row, now = Date.now()) => {
    const day = (d) => Date.parse(d) / 86400000;
    const list = (row?.payments || []).filter(([d]) => day(d) > now / 86400000 - 391 && day(d) <= now / 86400000 + 1);
    const span = () => day(list[list.length - 1][0]) - day(list[0][0]);
    // 주·월 지급은 간격이 짧아 1년에 가깝게 벌어져도 다른 회차다: 간격의 절반까지만 겹친 것으로 본다
    const limit = list.length > 1 ? Math.max(345, 365 - span() / (list.length - 1) / 2) : 0;
    while (list.length > 1 && span() >= limit) list.shift();
    return list;
};
const DIV_FREQ = { 1: '연 1회', 2: '연 2회(반기)', 3: '연 3회', 4: '연 4회(분기)', 12: '연 12회(월)', 52: '연 52회(주)' };
// 회차마다 주당 금액·배당률·내 배당금을, 마지막 줄에 1년 합계를 보여 준다. used 는 위쪽 연간 계산에 쓴 주당 배당금.
const divPaymentsHtml = (row, { avg, shares, tax, used, money }) => {
    if (!row) return '';
    const list = divLastYear(row);
    if (!list.length) return '<p class="fin-note">회차별 지급 내역이 없습니다(Yahoo Finance, 최근 12개월).</p>';
    if (!(avg > 0) || !(shares > 0) || tax === null || tax > 100) return '';
    const sum = list.reduce((a, [, v]) => a + v, 0);
    const tr = (name, v, b = (x) => x) => `<tr><td style="text-align:left">${b(name)}</td><td class="pecr-num">${b(money(v))}</td><td class="pecr-num">${b(divPct(v / avg))}</td>
        <td class="pecr-num">${b(money(v * shares))}</td><td class="pecr-num">${b(money(v * shares * (1 - tax / 100)))}</td></tr>`;
    return `<div class="co-table-wrap"><table class="co-table pecr-table">
            <thead><tr><th>배당락일</th><th>주당 배당금</th><th>평단가 기준 배당률</th><th>내 배당금 (세전)</th><th>내 배당금 (세후)</th></tr></thead>
            <tbody>${list.map(([d, v]) => tr(finEsc(d), v)).join('')}${tr('최근 12개월 합계 (연간)', sum, (x) => `<b>${x}</b>`)}</tbody></table></div>
        <p class="fin-note">${DIV_FREQ[list.length] || `최근 12개월 ${list.length}회`} 지급. 지금 주식수를 12개월 내내 갖고 있었다고 본 금액입니다. 배당락일은 그날부터 사면 이번 배당을 못 받는 날입니다(Yahoo Finance).${
            used !== null && Math.abs(used - sum) > 0.01 * Math.max(used, sum) ? ` 연간 배당률 계산에는 주당 ${money(used)}을 썼습니다. 기준이 다르거나 회차 자료에 빠진 지급이 있을 수 있습니다.` : ''}</p>`;
};
const divYahoo = (snap, kind) => {
    const q = snap?.stock_code ? PECR_MARKET?.quotes?.[snap.stock_code] : null;
    if (snap?.source === 'SEC') return String(snap.ticker || '');
    const line = kind === 'preferred' ? q?.preferred : q;
    return line?.code ? `${line.code}${line.exchange === 'KOSDAQ' ? '.KQ' : '.KS'}` : '';
};

// --- 산 날부터 지금까지 받은 배당 ---
// 과거 10년 내역은 종목 첫 글자별 파일이다. DIV_HIST_ROWS: 줄 = 내역, null = 내역 없음, 'error' = 못 받음, undefined = 아직
const DIV_HIST = {};
const DIV_HIST_ROWS = {};
const divHistLoad = async (symbol) => {
    if (!symbol || (DIV_HIST_ROWS[symbol] !== undefined && DIV_HIST_ROWS[symbol] !== 'error')) return;
    const name = symbol[0].toUpperCase();
    DIV_HIST[name] ||= loadFirstJson(finDataPaths(`dividend_history/${name}.json`)).then((d) => { if (!d) throw new Error('empty'); return d; });
    try { DIV_HIST_ROWS[symbol] = (await DIV_HIST[name])[symbol] || null; } catch (_) { delete DIV_HIST[name]; DIV_HIST_ROWS[symbol] = 'error'; }
};
const divIso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
// 말일은 그 달의 마지막 날로 맞춘다 (3월 31일의 한 달 전 = 2월 28일)
const divMonthsAgo = (m, now = new Date()) => {
    const last = new Date(now.getFullYear(), now.getMonth() - m + 1, 0).getDate();
    return divIso(new Date(now.getFullYear(), now.getMonth() - m, Math.min(now.getDate(), last)));
};
const divYearsAgo = (n, now = new Date()) => divMonthsAgo(12 * n, now);
const divMonthsSince = (iso, now = new Date()) => {
    const [y, m, d] = iso.split('-').map(Number);
    const n = (now.getFullYear() - y) * 12 + now.getMonth() + 1 - m;
    return iso > divMonthsAgo(n, now) ? n - 1 : n;
};
// 배당락일에 산 사람은 그 배당을 못 받으므로 산 날보다 뒤의 배당락만 센다. 자료가 산 날보다 늦게 시작하면 연평균도 자료가 있는 기간으로 나눈다.
const divReceived = ({ hist, buy, avg, shares, tax, price }, now = new Date()) => {
    const today = divIso(now);
    if (!/^\d{4}-\d\d-\d\d$/.test(buy || '') || buy >= today || !(avg > 0) || !(shares > 0) || tax === null || tax > 100) return null;
    const from = [divYearsAgo(10, now), hist?.f || ''].sort().pop();
    const start = buy < from ? from : buy;
    const list = (hist?.p || []).filter(([d]) => d > buy && d <= today);
    const years = (Date.parse(today) - Date.parse(start)) / 86400000 / 365.25;
    const dps = list.reduce((a, [, v]) => a + v, 0), keep = 1 - tax / 100, principal = avg * shares;
    const by = {};
    list.forEach(([d, v]) => { const y = by[d.slice(0, 4)] ||= { n: 0, dps: 0 }; y.n += 1; y.dps += v; });
    return { years, from: buy < from ? from : null, count: list.length, dps, principal, gross: dps * shares, net: dps * shares * keep,
        yield: dps / avg, yearly: years >= 0.99 ? dps / avg / years : null, yearlyGross: years >= 0.99 ? dps * shares / years : null,
        total: price > 0 ? price / avg - 1 + dps * keep / avg : null, gain: price > 0 ? price / avg - 1 : null,
        rows: Object.entries(by).map(([y, x]) => ({ y, ...x, gross: x.dps * shares, net: x.dps * shares * keep, yield: x.dps / avg })) };
};
// 입력 방식 두 가지. 평균: 평단가·주식수·산 날짜(평균 보유기간) 한 줄. lots: 산 날짜·가격·주식수를 건별로.
const divHoldLots = (st, now = new Date()) => (st.mode === 'lots'
    ? (st.lots || []).map((l) => ({ buy: l.d || '', avg: divNum(l.p), shares: divNum(l.n) })).filter((l) => /^\d{4}-\d\d-\d\d$/.test(l.buy) && l.buy <= divIso(now) && l.avg > 0 && l.shares > 0)
    : st.buy ? [{ buy: st.buy, avg: divNum(st.avg), shares: divNum(st.shares) }] : []);
// 건별 결과를 더한다. 연평균은 금액 × 보유기간으로 나눠, 늦게 산 몫이 처음부터 있던 것처럼 계산되지 않게 한다.
const divReceivedAll = ({ hist, lots, tax, price }, now = new Date()) => {
    const parts = lots.map((l) => ({ ...l, r: divReceived({ ...l, hist, tax, price }, now) })).sort((a, b) => (a.buy < b.buy ? -1 : 1));
    if (!parts.some((x) => x.r)) return null;
    const sum = (f) => parts.reduce((a, x) => a + f(x), 0);
    const principal = sum((x) => x.avg * x.shares), shares = sum((x) => x.shares), held = sum((x) => (x.r ? x.avg * x.shares * x.r.years : 0));
    const gross = sum((x) => x.r?.gross || 0), net = sum((x) => x.r?.net || 0), years = held / principal;
    const rows = {};
    parts.forEach((x) => (x.r?.rows || []).forEach((y) => { const t = rows[y.y] ||= { y: y.y, n: y.n, dps: y.dps, gross: 0, net: 0 }; t.gross += y.gross; t.net += y.net; }));
    const gain = price > 0 ? price * shares / principal - 1 : null;
    return { parts, principal, shares, gross, net, years, from: parts.find((x) => x.r?.from)?.r.from || null, count: Math.max(...parts.map((x) => x.r?.count || 0)),
        yield: gross / principal, yearly: years >= 0.99 ? gross / held : null, yearlyGross: years >= 0.99 ? gross / years : null, gain, total: gain === null ? null : gain + net / principal,
        rows: Object.values(rows).sort((a, b) => a.y - b.y).map((x) => ({ ...x, yield: x.gross / principal })) };
};
const divSpan = (years) => (years >= 0.99 ? `${(Math.round(years * 10) / 10).toLocaleString('ko-KR')}년` : `${Math.max(1, Math.round(years * 12))}개월`);
const divSigned = (v) => (Number.isFinite(v) ? `${v > 0 ? '+' : ''}${divPct(v)}` : '—');
// expected: 연간 계산에 쓴 최근 12개월 금액. 지급 내역의 합이 이보다 많이 적으면 빠진 회차가 있다.
const divReceivedHtml = (symbol, st, { tax, price, money, expected = null, recent = null }) => {
    const many = st.mode === 'lots', lots = divHoldLots(st), today = divIso(new Date());
    if (many && !lots.length) return '<p class="fin-note">산 날짜·산 가격·주식수를 한 줄씩 넣으면, 산 날별로 받은 배당과 배당수익률이 나옵니다.</p>';
    if (!many && !st.buy) return '<p class="fin-note">평균 보유기간이나 산 날짜를 넣으면, 지금까지 받은 배당과 내 투자금 대비 배당수익률이 나옵니다.</p>';
    if (lots.every((l) => l.buy >= today)) return '<p class="fin-note">산 날짜는 오늘보다 앞이어야 합니다.</p>';
    const hist = DIV_HIST_ROWS[symbol];
    if (hist === undefined) return '<p class="fin-note">과거 배당을 불러오는 중…</p>';
    if (hist === 'error') return '<p class="fin-note">과거 배당을 불러오지 못했습니다. 잠시 뒤 날짜를 다시 넣어 주세요.</p>';
    if (!hist && !recent) return '<p class="fin-note">이 종목은 과거 배당 자료가 없습니다.</p>';
    const r = divReceivedAll({ hist, lots, tax, price });
    if (!r) return '<p class="fin-note">평단가·주식수·세율을 넣으면 계산합니다.</p>';
    const gap = expected > 0 && recent && divLastYear(recent).reduce((a, [, x]) => a + x, 0) < 0.9 * expected;
    const empty = many ? st.lots.length - lots.length : 0, num = (x) => `<td class="pecr-num">${x}</td>`;
    const lead = many ? `<b>${r.parts.length}건으로 산 ${r.shares.toLocaleString('ko-KR', { maximumFractionDigits: 4 })}주(평균 보유 ${divSpan(r.years)})</b>로` : `<b>${finEsc(r.from || st.buy)}부터 ${divSpan(r.years)} 동안</b>`;
    return `<p class="fin-p">${lead} 배당을 세전 <b>${money(r.gross)}</b>, 세후 <b>${money(r.net)}</b> 받았습니다.
            내 투자금 ${money(r.principal)}의 <b>${divPct(r.yield)}</b>입니다${r.yearly === null ? '. 보유기간이 1년이 안 돼 연평균은 내지 않습니다.' : `. 한 해 평균 <b>${divPct(r.yearly)}</b>(세전 ${money(r.yearlyGross)})입니다.`}</p>
        <div class="pecr-lbo-kpis">${divTile('받은 배당 (세후)', money(r.net))}${divTile('투자금 대비 배당수익률 (세전)', divPct(r.yield))}${divTile('투자금 대비 배당수익률 (세후)', divPct(r.net / r.principal))}${divTile('연평균 배당수익률 (세전)', divPct(r.yearly))}
            ${divTile('주가 수익률', divSigned(r.gain))}${divTile('배당 포함 수익률 (세후)', divSigned(r.total))}</div>
        ${empty ? `<p class="fin-note"><b class="pecr-flag">주의:</b> 빈칸이 있거나 날짜가 맞지 않는 ${empty}줄은 계산에서 뺐습니다.</p>` : ''}
        ${r.from ? `<p class="fin-note"><b class="pecr-flag">주의:</b> 배당 자료가 ${finEsc(r.from)}부터 있어 그 전에 받은 배당은 빠졌습니다. 연평균은 자료가 있는 기간으로 계산했습니다.</p>` : ''}
        ${gap ? '<p class="fin-note"><b class="pecr-flag">주의:</b> 이 종목은 지급 내역에 빠진 회차가 있어 실제로 받은 배당이 이보다 많을 수 있습니다.</p>' : ''}
        ${many ? `<div class="co-table-wrap"><table class="co-table pecr-table">
            <thead><tr><th>산 날짜</th><th>산 가격</th><th>주식수</th><th>받은 횟수</th><th>받은 배당 (세전)</th><th>받은 배당 (세후)</th><th>배당수익률</th><th>연평균</th></tr></thead>
            <tbody>${r.parts.map((x) => `<tr><td style="text-align:left">${finEsc(x.buy)}</td>${num(money(x.avg))}${num(`${x.shares.toLocaleString('ko-KR', { maximumFractionDigits: 4 })}주`)}${num(`${x.r?.count || 0}회`)}
                ${num(money(x.r?.gross || 0))}${num(money(x.r?.net || 0))}${num(divPct(x.r?.yield || 0))}${num(divPct(x.r?.yearly ?? null))}</tr>`).join('')}</tbody></table></div>` : ''}
        ${r.rows.length ? `<details><summary>연도별 받은 배당 (${r.count}회)</summary><div class="co-table-wrap"><table class="co-table pecr-table">
            <thead><tr><th>연도</th><th>횟수</th><th>주당 배당금</th><th>투자금 대비</th><th>내 배당금 (세전)</th><th>내 배당금 (세후)</th></tr></thead>
            <tbody>${r.rows.map((x) => `<tr><td style="text-align:left">${x.y}년</td>${num(`${x.n}회`)}${num(money(x.dps))}${num(divPct(x.yield))}${num(money(x.gross))}${num(money(x.net))}</tr>`).join('')}</tbody></table></div></details>` : ''}
        <p class="fin-note">${many ? '산 날마다 그 뒤의 배당만 더했습니다. 주식 분할 전에 샀다면 가격과 주식수를 분할 뒤 기준으로 바꿔 넣으세요. 이미 판 주식은 넣지 마세요.'
            : '지금 주식수를 이 날짜에 평단가로 한 번에 샀다고 본 금액입니다. 나눠 샀다면 어림값이니, 정확히 보려면 ‘산 내역 자세히’를 쓰세요.'}
            배당락일 기준이라 최근 회차는 아직 입금 전일 수 있고, 금액이 정해지지 않은 회차(연말 결산 배당 등)는 정해진 뒤에 들어갑니다(Yahoo Finance).</p>`;
};
const divHoldHtml = (st, unit) => {
    const many = st.mode === 'lots', today = divIso(new Date()), m = st.buy && st.buy < today ? divMonthsSince(st.buy) : null;
    const box = (label, attr, value, em, type = 'text') => `<label class="pecr-lbo-field"><span>${label}</span><input type="${type}" ${type === 'date' ? `max="${today}"` : 'inputmode="decimal" autocomplete="off"'} ${attr} value="${finEsc(value ?? '')}">${em ? `<em>${finEsc(em)}</em>` : ''}</label>`;
    return `<div class="pf-mode" role="group" aria-label="입력 방식">${[['', '평균으로 간단히'], ['lots', '산 내역 자세히']].map(([id, label]) =>
            `<button type="button" class="pf-mode-btn ${(many ? 'lots' : '') === id ? 'on' : ''}" aria-pressed="${(many ? 'lots' : '') === id}" data-hold-mode="${id}">${label}</button>`).join('')}</div>
        ${many ? `${st.lots.map((l, i) => `<div class="pecr-lbo-inputs">${box('산 날짜', `data-lot="d" data-i="${i}"`, l.d, '', 'date')}${box('산 가격', `data-lot="p" data-i="${i}"`, l.p, unit)}${box('주식수', `data-lot="n" data-i="${i}"`, l.n, '주')}
            <div class="pecr-lbo-field"><span>&nbsp;</span><button type="button" class="pf-btn pf-btn-ghost" data-lot-del="${i}" aria-label="${i + 1}번째 산 내역 삭제">삭제</button></div></div>`).join('')}
            <button type="button" class="pf-btn pf-btn-ghost" data-lot-add>+ 산 내역 추가</button>
            <p class="fin-note">위의 평단가와 주식수는 이 내역으로 자동 계산됩니다.</p>`
        : `<div class="pecr-lbo-inputs">${box('평균 보유기간', 'data-hold="y"', m === null ? '' : Math.floor(m / 12), '년')}${box('개월 (선택)', 'data-hold="m"', m === null ? '' : m % 12, '개월')}${box('또는 산 날짜', 'data-hold="d"', st.buy, '', 'date')}
            <div class="pecr-lbo-field"><span>빠른 선택</span><div class="pf-mode" role="group" aria-label="보유한 기간">${[1, 3, 5, 10].map((n) =>
            `<button type="button" class="pf-mode-btn ${st.buy === divYearsAgo(n) ? 'on' : ''}" data-years="${n}">${n}년</button>`).join('')}</div></div></div>`}`;
};
// 건별 내역의 가중 평단가와 주식수 합. 완성된 줄이 없으면 null.
const divLotSum = (st) => {
    const lots = divHoldLots({ ...st, mode: 'lots' });
    const shares = lots.reduce((a, l) => a + l.shares, 0);
    const r = (v) => String(Math.round(v * 1e6) / 1e6);
    return shares > 0 ? { avg: r(lots.reduce((a, l) => a + l.avg * l.shares, 0) / shares), shares: r(shares) } : null;
};
// box 안에 입력 칸을 그리고 묶는다. fields: 위쪽 평단가·주식수 칸(건별 입력 때는 읽기 전용). changed() 는 저장하고 결과를 다시 그린다.
const divHoldBind = (box, st, { unit, fields, changed }) => {
    const sync = () => {
        const sum = st.mode === 'lots' ? divLotSum(st) : null;
        if (sum) Object.assign(st, sum);
        Object.entries(fields()).forEach(([f, el]) => { if (!el) return; el.readOnly = st.mode === 'lots'; el.value = st[f] ?? ''; });
    };
    const draw = () => {
        box.innerHTML = divHoldHtml(st, unit);
        const all = (q) => [...box.querySelectorAll(q)], one = (k) => box.querySelector(`[data-hold="${k}"]`);
        const marks = () => all('[data-years]').forEach((b) => b.classList.toggle('on', st.buy === divYearsAgo(Number(b.dataset.years))));
        all('[data-hold-mode]').forEach((b) => b.addEventListener('click', () => {
            st.mode = b.dataset.holdMode;
            if (st.mode === 'lots' && !st.lots?.length) st.lots = [{ d: st.buy || '', p: st.avg, n: st.shares }];
            sync(); draw(); changed();
        }));
        all('[data-hold="y"], [data-hold="m"]').forEach((el) => el.addEventListener('input', () => {
            const m = Math.round((divNum(one('y').value) || 0) * 12 + (divNum(one('m').value) || 0));
            st.buy = m > 0 && m <= 1200 ? divMonthsAgo(m) : '';
            one('d').value = st.buy; marks(); changed();
        }));
        const setDate = (d) => {
            st.buy = d; one('d').value = d;
            const m = d && d < divIso(new Date()) ? divMonthsSince(d) : null;
            one('y').value = m === null ? '' : Math.floor(m / 12); one('m').value = m === null ? '' : m % 12;
            marks(); changed();
        };
        one('d')?.addEventListener('change', () => setDate(one('d').value));
        all('[data-years]').forEach((b) => b.addEventListener('click', () => setDate(divYearsAgo(Number(b.dataset.years)))));
        all('[data-lot]').forEach((el) => el.addEventListener(el.type === 'date' ? 'change' : 'input', () => { st.lots[el.dataset.i][el.dataset.lot] = el.value; sync(); changed(); }));
        all('[data-lot-del]').forEach((b) => b.addEventListener('click', () => { st.lots.splice(Number(b.dataset.lotDel), 1); if (!st.lots.length) st.lots.push({ d: '', p: '', n: '' }); sync(); draw(); changed(); }));
        box.querySelector('[data-lot-add]')?.addEventListener('click', () => { st.lots.push({ d: '', p: '', n: '' }); draw(); changed(); });
    };
    sync(); draw();
};

// 시세 파일에 배당금이 비었을 때(네이버는 연말 배당락 뒤 몇 달을 비운다) 지급 내역 파일로 채운다.
// 순서: 네이버의 마지막 12개월 값 → 지급 내역 1년 합계 → 사업보고서. row.ref 는 해외 리츠의 네이버 연간 값이다.
const divFill = (hit, row, cur) => {
    if ((hit && hit.basis !== 'filed') || row?.currency !== cur) return hit;
    const filed = hit ? { filed: { year: hit.year, dps: hit.dps } } : {};
    if (Number.isFinite(row.ttm)) return { dps: row.ttm, basis: 'ttm', ...(row.ttm_on ? { on: row.ttm_on } : {}), ...filed };
    const sum = Math.round(divLastYear(row).reduce((a, [, v]) => a + v, 0) * 1e6) / 1e6;
    if (hit && !sum) return hit;
    return { dps: sum, basis: 'payments', ...filed, ...(row.ref > 1.4 * sum ? { ref: row.ref } : {}),
        ...(Date.parse(row.since) > Date.now() - 365 * 86400000 ? { since: row.since } : {}) };
};

const divInit = (data) => {
    const key = data.pecr?.corp_code || data.corp_code || data.meta?.corp_code || data.meta?.stock_code || '-';
    if (DIV_STATE.key === key) return;
    const src = divSource(data);
    Object.keys(DIV_STATE).forEach((k) => delete DIV_STATE[k]);
    Object.assign(DIV_STATE, { key, src, snap: data.pecr, kind: 'common', shares: '100', years: '3', growth: '0', tax: String(DIV_TAX[src.cur] ?? 15.4), reinvest: false });
    divPreset();
};

const divPreset = () => {
    const k = DIV_STATE.src.kinds[DIV_STATE.kind];
    DIV_STATE.avg = Number.isFinite(k.price) ? String(k.price) : '';
    DIV_STATE.dps = k.hit ? String(k.hit.dps) : '';
};

const divPct = (v) => (Number.isFinite(v) ? `${(v * 100).toFixed(2)}%` : '—');

const divTile = (label, value) => `<div><span>${label}</span><b>${value}</b></div>`;
const divResultHtml = () => {
    const k = DIV_STATE.src.kinds[DIV_STATE.kind];
    const v = Object.fromEntries(['avg', 'shares', 'dps', 'tax'].map((f) => [f, divNum(DIV_STATE[f])]));
    const missing = [[!(v.avg > 0), '평단가'], [!(v.shares > 0), '주식수'], [v.dps === null, '주당 배당금'], [v.tax === null || v.tax > 100, '세율(0~100%)']].filter(([bad]) => bad).map(([, l]) => l);
    if (missing.length) return `<p class="fin-note">${missing.map(finEsc).join(', ')} 칸에 숫자를 넣으면 계산합니다. 세율·주당 배당금은 0도 됩니다.</p>`;
    const r = divCalc({ ...v, years: 1 });
    return `<div class="pecr-lbo-kpis">${divTile('내 평단가 기준 배당률', divPct(r.yieldOnCost))}${divTile('최근 주가 기준 배당률', divPct(k.price > 0 ? v.dps / k.price : null))}
        ${divTile('연간 배당금 (세전)', pecrPx(r.firstGross))}${divTile('연간 배당금 (세후)', pecrPx(r.firstNet))}${divTile('투자 원금', pecrPx(r.principal))}</div>`;
};
// 선택 계산: 여러 해 누적
const divLongHtml = () => {
    const k = DIV_STATE.src.kinds[DIV_STATE.kind];
    const v = Object.fromEntries(['avg', 'shares', 'years', 'dps', 'growth', 'tax'].map((f) => [f, divNum(DIV_STATE[f])]));
    const r = v.dps === null || v.growth === null || v.tax === null || v.tax > 100 ? null : divCalc({ ...v, reinvest: DIV_STATE.reinvest, reinvestPrice: k.price });
    if (!r) return '<p class="fin-note">위의 칸과 보유 기간(1년 이상)·배당 증가율을 모두 넣으면 계산합니다.</p>';
    const money = pecrPx, shares = (n) => n.toLocaleString('ko-KR', { maximumFractionDigits: 2 });
    return `<div class="pecr-lbo-kpis">${divTile(`${r.years}년 누적 (세전)`, money(r.gross))}${divTile(`${r.years}년 누적 (세후)`, money(r.net))}${divTile('누적 세후 ÷ 원금', divPct(r.netToPrincipal))}</div>
        <div class="co-table-wrap"><table class="co-table pecr-table">
            <thead><tr><th>연차</th><th>주당 배당금</th><th>보유 주식</th><th>평단가 기준 배당률</th><th>배당금 (세전)</th><th>배당금 (세후)</th><th>누적 (세후)</th></tr></thead>
            <tbody>${r.rows.map((x) => `<tr><td>${x.t}년차</td><td class="pecr-num">${money(x.dps)}</td><td class="pecr-num">${shares(x.held)}주</td>
                <td class="pecr-num">${divPct(x.yoc)}</td><td class="pecr-num">${money(x.gross)}</td><td class="pecr-num">${money(x.net)}</td><td class="pecr-num">${money(x.cumNet)}</td></tr>`).join('')}</tbody>
        </table></div>
        ${DIV_STATE.reinvest ? `<p class="fin-note">재투자: 해마다 세후 배당금으로 ${money(k.price > 0 ? k.price : v.avg)}(${k.price > 0 ? '오늘 주가' : '입력한 평단가'})에 소수점 주식까지 사고, 주가는 그대로라고 가정했습니다. ${r.years}년 뒤 ${shares(r.endShares)}주.</p>` : ''}
        ${v.years !== r.years ? `<p class="fin-note">기간은 1년 단위로, 최대 50년까지 계산합니다(${r.years}년으로 계산).</p>` : ''}`;
};

const divPayBox = () => {
    const v = Object.fromEntries(['avg', 'shares', 'tax', 'dps'].map((f) => [f, divNum(DIV_STATE[f])]));
    const html = divPaymentsHtml(DIV_PAYMENTS?.[divYahoo(DIV_STATE.snap, DIV_STATE.kind)], { ...v, used: v.dps, money: pecrPx });
    return html && `<h4>회차별 배당 (최근 12개월)</h4>${html}`;
};

const divGotBox = () => {
    const k = DIV_STATE.src.kinds[DIV_STATE.kind], symbol = divYahoo(DIV_STATE.snap, DIV_STATE.kind);
    return divReceivedHtml(symbol, DIV_STATE, { tax: divNum(DIV_STATE.tax), price: k.price, money: pecrPx, expected: k.hit?.basis === 'ttm' ? k.hit.dps : null, recent: DIV_PAYMENTS?.[symbol] });
};

const divDpsNote = () => {
    const { src, kind, us } = { ...DIV_STATE, us: DIV_STATE.src.us };
    const k = src.kinds[kind];
    const split = k.hit?.basis === 'filed' ? src.dv?.split_after_fy : null;
    const filed = k.hit?.filed && Math.abs(k.hit.filed.dps - k.hit.dps) > 0.02 * Math.max(k.hit.filed.dps, k.hit.dps) ? k.hit.filed : null;
    const text = !k.hit
        ? (src.dv?.status === 'dps_not_tagged' ? '배당 지급 기록은 있지만(우선주·자회사 배당일 수도 있음) 보통주 주당 금액이 공시 자료에 태그돼 있지 않습니다. 직접 입력해 주세요.' : '주당 배당금 자료가 없습니다. 직접 입력해 주세요.')
        : finEsc(divBasisText(k.hit, us, pecrPx));
    return `<p class="fin-note">${text}
        ${divJump(k.hit) ? `<br><b class="pecr-flag">주의:</b> ${finEsc(divJumpText(k.hit, pecrPx))}` : ''}
        ${filed ? `<br>FY${finEsc(filed.year)} 사업보고서의 연간 배당금은 ${pecrPx(filed.dps)}입니다. <button type="button" class="pf-mode-btn" data-div-ref="${Number(filed.dps)}">이 값으로 계산</button>` : ''}
        ${split ? `<br><b class="pecr-flag">주의:</b> 이 보고서 뒤 발행 주식수가 ${finEsc(String(split.ratio))}배가 됐습니다(${finEsc(split.as_of)}). 주식 분할이면 주당 배당금도 달라졌으니 확인하고 고쳐 주세요.` : ''}</p>`;
};

const divCalcView = (data) => {
    divInit(data);
    // 시세 파일에 아직 없는 미국 회사는 화면이 따로 조회한 현재가를 쓴다 (조회가 끝나면 화면이 다시 그려진다)
    const com = DIV_STATE.src.kinds.common;
    if (!Number.isFinite(com.price) && String(data.meta?.stock_code || '').startsWith('us_') && CO_PRICE.status === 'ok' && Number.isFinite(CO_PRICE.value)) {
        com.price = CO_PRICE.value;
        if (DIV_STATE.avg === '') DIV_STATE.avg = String(com.price);
    }
    const { src } = DIV_STATE;
    const cur = src.cur === 'USD' ? '$' : '원';
    const field = (f, label, unit) => `<label class="pecr-lbo-field"><span>${label}</span>
        <input type="text" inputmode="decimal" autocomplete="off" data-div="${f}" value="${finEsc(DIV_STATE[f])}"><em>${unit}</em></label>`;
    return `<section class="pecr-section"><h3>배당 계산기</h3>
        <p class="fin-note">평단가와 주식수를 넣으면 바로 계산합니다. ${Number.isFinite(src.kinds[DIV_STATE.kind].price) ? '평단가 칸에는 최근 주가를 넣어 두었으니 내 평단가로 바꾸세요.' : '주가를 불러오지 못했습니다. 평단가를 직접 넣어 주세요.'} 입력값은 저장하거나 전송하지 않습니다.</p>
        ${src.kinds.preferred ? `<div class="pf-mode" role="group" aria-label="주식 종류">${['common', 'preferred'].map((id) =>
            `<button type="button" class="pf-mode-btn ${DIV_STATE.kind === id ? 'on' : ''}" data-div-kind="${id}">${src.kinds[id].label}</button>`).join('')}</div>` : ''}
        <div class="pecr-lbo-inputs">${field('avg', '평단가', cur)}${field('shares', '주식수', '주')}${field('dps', '주당 배당금 (연간)', cur)}${field('tax', '배당 세율', '%')}</div>
        <div class="div-out" aria-live="polite">${divResultHtml()}</div>
        <div class="div-dps-note">${divDpsNote()}</div>
        <div class="div-pay">${divPayBox()}</div>
        <h4>지금까지 받은 배당과 내 배당수익률</h4>
        <div class="div-hold"></div>
        <div class="div-got" aria-live="polite">${divGotBox()}</div>
        <details><summary>${DIV_LONG_TITLE}</summary>
            <p class="fin-note">${DIV_LONG_NOTE}</p>
            <div class="pecr-lbo-inputs">${field('years', '보유 기간', '년')}${field('growth', '배당 증가율', '%/년')}</div>
            <label class="fin-note"><input type="checkbox" data-div-reinvest ${DIV_STATE.reinvest ? 'checked' : ''}> 받은 배당금으로 같은 주식을 다시 사기 (재투자)</label>
            <div class="div-long" aria-live="polite">${divLongHtml()}</div></details>
        <p class="fin-note">${DIV_HOLD_NOTE}</p>
        <p class="fin-note">배당률 = 연간 주당 배당금 ÷ 평단가. 최근 배당이 이어진다고 본 계산이며, 실제 배당은 달라지거나 없어질 수 있습니다. 주가 변동·환율·매매 수수료는 넣지 않았습니다.
            세율 기본값은 ${src.cur === 'USD' ? '미국 원천징수 15%' : '원천징수 15.4%(지방소득세 포함)'}이며, 금융소득이 연 2,000만원을 넘으면 종합과세로 달라질 수 있습니다.</p>
    </section>`;
};

const divCalcBind = (out) => {
    const refresh = () => { const box = out.querySelector('.div-out'); if (box) box.innerHTML = divResultHtml(); const pay = out.querySelector('.div-pay'); if (pay) pay.innerHTML = divPayBox(); const long = out.querySelector('.div-long'); if (long) long.innerHTML = divLongHtml(); const got = out.querySelector('.div-got'); if (got) got.innerHTML = divGotBox(); };
    const needHist = () => { if (divHoldLots(DIV_STATE).length) divHistLoad(divYahoo(DIV_STATE.snap, DIV_STATE.kind)).then(refresh); };
    const field = (f) => out.querySelector(`[data-div="${f}"]`);
    const bindHold = () => { const box = out.querySelector('.div-hold'); if (box) divHoldBind(box, DIV_STATE, { unit: DIV_STATE.src.cur === 'USD' ? '$' : '원', fields: () => ({ avg: field('avg'), shares: field('shares') }), changed: () => { refresh(); needHist(); } }); };
    bindHold();
    needHist();
    divPaymentsLoad().then((rows) => {
        const { src } = DIV_STATE, untouched = DIV_STATE.dps === (src.kinds[DIV_STATE.kind].hit ? String(src.kinds[DIV_STATE.kind].hit.dps) : '');
        ['common', 'preferred'].forEach((id) => { if (src.kinds[id]) src.kinds[id].hit = divFill(src.kinds[id].hit, rows?.[divYahoo(DIV_STATE.snap, id)], src.cur); });
        const hit = src.kinds[DIV_STATE.kind].hit;
        if (untouched && hit) { DIV_STATE.dps = String(hit.dps); setAll(); }
        const note = out.querySelector('.div-dps-note');
        if (note) { note.innerHTML = divDpsNote(); bindRef(); }
        refresh();
    });
    const setAll = () => out.querySelectorAll('[data-div]').forEach((el) => { el.value = DIV_STATE[el.dataset.div]; });
    const bindRef = () => out.querySelector('[data-div-ref]')?.addEventListener('click', (e) => { DIV_STATE.dps = e.currentTarget.dataset.divRef; setAll(); refresh(); });
    out.querySelectorAll('[data-div]').forEach((el) => el.addEventListener('input', () => { DIV_STATE[el.dataset.div] = el.value; refresh(); }));
    out.querySelector('[data-div-reinvest]')?.addEventListener('change', (e) => { DIV_STATE.reinvest = e.target.checked; refresh(); });
    out.querySelectorAll('[data-div-kind]').forEach((b) => b.addEventListener('click', () => {
        DIV_STATE.kind = b.dataset.divKind;
        Object.assign(DIV_STATE, { mode: '', lots: [] });      // 산 내역은 주식 종류마다 다르다
        divPreset(); setAll(); bindHold(); refresh(); needHist();
        out.querySelectorAll('[data-div-kind]').forEach((x) => x.classList.toggle('on', x === b));
        out.querySelector('.div-dps-note').innerHTML = divDpsNote();
        bindRef();
    }));
    bindRef();
};

// --- 포트폴리오 계산기 › 배당 계산기 -------------------------------------------
// 여러 종목의 배당을 한국·해외로 나눠 보여 주고 원화로 합친다. 통화와 세율은 종목마다 따로 적용한다.
// 가격·환율은 portfolio.js 의 pfSpot, 주당 배당금은 기업가치 계산기 스냅샷(pecrLoad)에서 온다.
const DIVP_STORE = 'portfolioLab.dividend.v1';
const DIVP_YEAR = { years: '1', growth: '0', reinvest: false };      // 기본 화면은 1년치만 본다
const divpBlank = () => ({ years: '3', growth: '0', reinvest: false, items: [] });
const divpLoad = () => {
    try { const s = JSON.parse(localStorage.getItem(DIVP_STORE)); return s && Array.isArray(s.items) ? { ...divpBlank(), ...s } : divpBlank(); } catch (_) { return divpBlank(); }
};
const divpMoney = (v, cur) => (!Number.isFinite(v) ? '—' : cur === 'KRW' ? `${Math.round(v).toLocaleString('ko-KR')}원`
    : `${v.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ${cur}`);

const divpStr = (v) => (Number.isFinite(v) ? String(Math.round(v * 10000) / 10000) : '');

// 종목 하나의 가격·환율·주당 배당금. 못 구한 값은 null 로 두고 사용자가 채운다.
const divpLookup = async (it) => {
    const code = String(it.yahoo || '');
    const kr = /^(\d[\dA-Z]{5})(\.K[SQ])?$/.exec(code);
    let snap = null, preferred = false;
    if (kr) {
        await krxLoadFilers();
        const find = (c) => KRX_FILERS.find((x) => x.yahoo === c);
        let filer = find(kr[1]);
        // 우선주 코드는 보통주 코드의 끝자리만 다르다 (005935 → 005930)
        if (!filer && !kr[1].endsWith('0')) { filer = find(`${kr[1].slice(0, 5)}0`); preferred = !!filer; }
        snap = await pecrLoad(filer?.dart_corp || filer?.corp_code).catch(() => null);
    } else {
        snap = await pecrLoad(`us_${code.replace(/[.\s]/g, '-')}`).catch(() => null);
    }
    let spot = null, yahoo = null;
    for (const sym of kr ? (kr[2] ? [code] : [`${code}.KS`, `${code}.KQ`]) : [code]) {
        spot = await pfSpot(sym, kr ? 'KRW' : it.currency).catch(() => null);
        if (spot?.price > 0) { yahoo = sym; break; }
    }
    const src = divSource({ pecr: snap });
    const k = src.kinds[preferred ? 'preferred' : 'common'];
    const cur = spot?.currency || (kr ? 'KRW' : snap?.currency || it.currency || 'USD');
    const row = await divPaymentsOf(yahoo || code);
    let hit = snap && (snap.currency || 'KRW') === cur ? k?.hit : null;     // 공시 통화와 거래 통화가 다르면 주당 금액을 쓰지 않는다
    hit = divFill(hit, row, cur) || null;     // 기업 자료가 없는 종목(ETF·다른 나라 주식)도 여기서 채운다
    return { cur, yahoo_symbol: yahoo || code, price: spot?.price > 0 ? spot.price : (k?.price ?? null), fx: cur === 'KRW' ? 1 : (spot?.price > 0 && spot.fx !== 1 ? spot.fx : null),
        dps: hit ? hit.dps : null, hit, split: hit?.basis === 'filed' && !!src.dv?.split_after_fy };
};

const divpRow = (it, s) => {
    const v = Object.fromEntries(['avg', 'shares', 'dps', 'tax'].map((f) => [f, divNum(it[f])]));
    const years = divNum(s.years), growth = divNum(s.growth);
    if (v.dps === null || v.tax === null || v.tax > 100 || growth === null) return null;
    return divCalc({ ...v, years, growth, reinvest: s.reinvest, reinvestPrice: it.price });
};

// 원화 합계. 값이 빠졌거나 환율을 못 받은 종목은 빼고 개수를 알린다.
const divpTotals = (items, s) => {
    const t = { market: 0, marketDiv: 0, noPrice: 0, principal: 0, firstGross: 0, firstNet: 0, gross: 0, net: 0, used: 0, skipped: 0 };
    items.forEach((it) => {
        const r = divpRow(it, s);
        if (!r || !(it.fx > 0)) { t.skipped += 1; return; }
        ['principal', 'firstGross', 'firstNet', 'gross', 'net'].forEach((k) => { t[k] += r[k] * it.fx; });
        t.used += 1;
        // 최근 주가 기준 배당률(시가배당률)은 평가액으로 가중한다. 주가가 없는 종목이 있으면 묶음 값을 내지 않는다.
        if (it.price > 0) { const n = divNum(it.shares) * it.fx; t.market += it.price * n; t.marketDiv += divNum(it.dps) * n; } else t.noPrice += 1;
    });
    return t;
};

const divpTotalsHtml = (s) => {
    if (!s.items.length) return '';
    const groups = [['한국', s.items.filter((x) => x.cur === 'KRW')], ['해외', s.items.filter((x) => x.cur !== 'KRW')], ['합계', s.items]].filter(([, l]) => l.length);
    const all = divpTotals(s.items, DIVP_YEAR);
    const row = ([name, list]) => {
        const t = divpTotals(list, DIVP_YEAR);
        const y = (a) => (t.principal > 0 ? divPct(a / t.principal) : '—');
        const m = (a) => (t.used ? divpMoney(a, 'KRW') : '—');
        return `<tr><td><b>${name}</b></td><td class="pecr-num">${m(t.principal)}</td><td class="pecr-num">${t.used && !t.noPrice && t.market > 0 ? divPct(t.marketDiv / t.market) : '—'}</td><td class="pecr-num">${y(t.firstGross)}</td><td class="pecr-num">${y(t.firstNet)}</td>
            <td class="pecr-num">${m(t.firstGross)}</td><td class="pecr-num">${m(t.firstNet)}</td></tr>`;
    };
    return `<div class="co-table-wrap"><table class="co-table pecr-table">
            <thead><tr><th>원화 환산</th><th>투자 원금</th><th>최근 주가 기준 배당률 (세전)</th><th>평단가 기준 배당률 (세전)</th><th>평단가 기준 배당률 (세후)</th><th>연간 배당 (세전)</th><th>연간 배당 (세후)</th></tr></thead>
            <tbody>${groups.map(row).join('')}</tbody></table></div>
        ${all.skipped ? `<p class="fin-note"><b class="pecr-flag">주의:</b> ${all.skipped}개 종목은 빈칸이 있거나 환율을 받지 못해 합계에서 뺐습니다.</p>` : ''}
        ${all.firstGross > 20000000 ? '<p class="fin-note"><b class="pecr-flag">주의:</b> 연간 세전 배당이 2,000만원을 넘습니다. 이자 등 다른 금융소득과 합쳐 종합과세 대상이 될 수 있어, 실제 세금은 이 계산보다 많을 수 있습니다.</p>' : ''}`;
};

const divpLongHtml = (s) => {
    const t = divpTotals(s.items, s), n = Math.min(50, Math.floor(divNum(s.years) || 0));
    if (!t.used) return '<p class="fin-note">종목을 담고 보유 기간(1년 이상)과 배당 증가율을 넣으면 계산합니다.</p>';
    return `<div class="pecr-lbo-kpis">${divTile(`${n}년 누적 (세전)`, divpMoney(t.gross, 'KRW'))}${divTile(`${n}년 누적 (세후)`, divpMoney(t.net, 'KRW'))}${divTile('누적 세후 ÷ 원금', divPct(t.net / t.principal))}</div>`;
};

const divpItemResult = (it) => {
    const r = divpRow(it, DIVP_YEAR);
    if (!r) return '<p class="fin-note">평단가·주식수·주당 배당금·세율을 모두 넣으면 계산합니다.</p>';
    const won = (v) => (it.cur !== 'KRW' && it.fx > 0 ? `<span>약 ${divpMoney(v * it.fx, 'KRW')}</span>` : '');
    return `<div class="pecr-lbo-kpis">${divTile('내 평단가 기준 배당률', divPct(r.yieldOnCost))}${divTile('최근 주가 기준 배당률', divPct(it.price > 0 ? divNum(it.dps) / it.price : null))}
        ${divTile('연간 배당금 (세전)', divpMoney(r.firstGross, it.cur) + won(r.firstGross))}${divTile('연간 배당금 (세후)', divpMoney(r.firstNet, it.cur) + won(r.firstNet))}</div>`;
};

const divpPayHtml = (it) => {
    const v = Object.fromEntries(['avg', 'shares', 'tax', 'dps'].map((f) => [f, divNum(it[f])]));
    const row = DIV_PAYMENTS?.[it.yahoo_symbol || it.yahoo];
    if (!row) return '<p class="fin-note">이 종목은 회차별 배당 자료가 없습니다.</p>';
    return divPaymentsHtml(row, { ...v, used: v.dps, money: (x) => divpMoney(x, it.cur) }) || '<p class="fin-note">평단가·주식수·세율을 넣으면 보여 줍니다.</p>';
};

const divpGotHtml = (it) => {
    const symbol = it.yahoo_symbol || it.yahoo;
    return divReceivedHtml(symbol, it, { tax: divNum(it.tax), price: it.price, money: (x) => divpMoney(x, it.cur), expected: it.hit?.basis === 'ttm' ? it.hit.dps : null, recent: DIV_PAYMENTS?.[symbol] });
};
// 산 날짜를 넣은 종목만 원화로 합친다.
const divpGotTotalHtml = (s) => {
    const t = { n: 0, gross: 0, net: 0, principal: 0, yearly: 0, young: 0 };
    s.items.forEach((it) => {
        const hist = DIV_HIST_ROWS[it.yahoo_symbol || it.yahoo];
        const lots = divHoldLots(it);
        const r = lots.length && hist !== undefined && hist !== 'error' && (hist || DIV_PAYMENTS?.[it.yahoo_symbol || it.yahoo]) && it.fx > 0 ? divReceivedAll({ hist, lots, tax: divNum(it.tax), price: it.price }) : null;
        if (!r) return;
        t.n += 1; t.gross += r.gross * it.fx; t.net += r.net * it.fx; t.principal += r.principal * it.fx;
        if (r.yearlyGross === null) t.young += 1; else t.yearly += r.yearlyGross * it.fx;
    });
    if (!t.n) return '';
    return `<h4>지금까지 받은 배당과 내 배당수익률 (${t.n}개 종목)</h4><div class="pecr-lbo-kpis">${divTile('받은 배당 (세전)', divpMoney(t.gross, 'KRW'))}${divTile('받은 배당 (세후)', divpMoney(t.net, 'KRW'))}
        ${divTile('투자금 대비 배당수익률 (세전)', divPct(t.gross / t.principal))}${divTile('연평균 배당수익률 (세전)', t.young ? '—' : divPct(t.yearly / t.principal))}</div>
        <p class="fin-note">보유기간이나 산 날짜를 넣은 종목만 더했습니다. 해외 배당은 지금 환율로 바꿨습니다.${t.young ? ' 1년이 안 된 종목이 있어 연평균은 내지 않습니다.' : ''}</p>`;
};

const divpItemHtml = (it, i) => {
    const field = (f, label, unit) => `<label class="pecr-lbo-field"><span>${label}</span>
        <input type="text" inputmode="decimal" autocomplete="off" data-divp="${f}" data-i="${i}" value="${finEsc(it[f] ?? '')}"><em>${finEsc(unit)}</em></label>`;
    const unit = it.cur === 'KRW' ? '원' : it.cur;
    const notes = [
        it.hit ? divBasisText(it.hit, it.cur !== 'KRW', (v) => divpMoney(v, it.cur)) + (divNum(it.dps) !== divNum(divpStr(it.hit.dps)) ? ' 지금은 직접 넣은 값으로 계산합니다.' : '') : '주당 배당금 자료가 없어 직접 넣어야 합니다 (연간 합계)',
        divJump(it.hit) ? divJumpText(it.hit, (v) => divpMoney(v, it.cur)) : '',
        !divJump(it.hit) && it.price > 0 && divNum(it.dps) / it.price > 0.12 ? '배당률이 매우 높습니다. 자산을 판 돈 같은 일회성 배당이나 주가 급락, 원금을 헐어 주는 분배 때문일 수 있어 앞으로도 이만큼 받는다고 볼 수 없습니다' : '',
        it.split ? '공시 뒤 주식수가 크게 바뀌었습니다. 분할이면 주당 배당금을 고쳐 주세요' : '',
        DIV_TAX[it.cur] === undefined ? '이 나라의 배당 세율은 직접 확인해 넣어 주세요' : '',
        it.cur !== 'KRW' ? (it.fx > 0 ? `환율 ${it.fx.toLocaleString('ko-KR', { maximumFractionDigits: 2 })}원/${it.cur}` : '환율을 받지 못했습니다') : '',
    ].filter(Boolean);
    return `<div class="pecr-section" data-divp-item="${i}">
        <div class="pf-row"><span class="pf-row-name">${finEsc(it.name)} <span class="fin-tag">${it.cur === 'KRW' ? '한국' : `해외 · ${finEsc(it.cur)}`}</span></span>
            <span class="pf-row-val"></span><span class="pf-row-w"></span><button type="button" class="pf-del" data-divp-del="${i}" aria-label="${finEsc(it.name)} 삭제">✕</button></div>
        <div class="pecr-lbo-inputs">${field('avg', '평단가', unit)}${field('shares', '주식수', '주')}${field('dps', '주당 배당금 (연간)', unit)}${field('tax', '배당 세율', '%')}</div>
        <div data-divp-res="${i}" aria-live="polite">${divpItemResult(it)}</div>
        <h4>지금까지 받은 배당과 내 배당수익률</h4>
        <div data-divp-hold="${i}"></div>
        <div data-divp-got="${i}" aria-live="polite">${divpGotHtml(it)}</div>
        <details data-divp-open="${i}" ${it.open ?? true ? 'open' : ''}><summary>최근 1년 회차별 배당</summary><div data-divp-pay="${i}">${divpPayHtml(it)}</div></details>
        <p class="fin-note">${notes.map(finEsc).join(' · ')}</p></div>`;
};

const renderDividendPortfolio = (panel) => {
    const s = divpLoad();
    const save = () => pfPersist(DIVP_STORE, JSON.stringify(s));
    let shown = [], seq = 0, timer = null, funds = [];
    const alive = () => panel.querySelector('#divp-list');

    panel.innerHTML = `<section class="fin-block fin-block-wide pf-input"><h2>배당 계산기</h2>
            <p class="fin-note">종목을 검색해 고르면 배당률과 배당금이 바로 아래에 나옵니다. 평단가와 주식수를 내 것으로 바꾸면 내 배당률이 됩니다. 국내외 주식·ETF·리츠를 담을 수 있습니다. 한국 종목은 세율 15.4%, 미국 종목은 15%가 기본값이고 종목마다 고칠 수 있습니다. 해외 배당은 현재 환율로 원화 합계에 더합니다.</p>
            <div class="pf-search-wrap"><input type="text" id="divp-q" class="pf-field" autocomplete="off" aria-label="배당 종목 검색" placeholder="종목명·티커로 검색 (예: 삼성전자, TIGER 리츠, SCHD)">
                <div id="divp-sug" class="pf-sug hidden"></div></div>
            ${(pfLoad()?.positions || []).some((p) => p.lots) ? '<button type="button" id="divp-broker" class="pf-btn pf-btn-ghost">증권사 잔고에서 가져오기</button>' : ''}
            <p id="divp-status" class="pf-picked" role="status"></p>
        </section>
        <section class="fin-block fin-block-wide"><h2>종목별 배당</h2><div id="divp-list"></div></section>
        <section class="fin-block fin-block-wide"><h2>합계</h2><div id="divp-total"></div><div id="divp-got-total"></div>
            <details><summary>${DIV_LONG_TITLE}</summary>
                <p class="fin-note">${DIV_LONG_NOTE}</p>
                <div class="pecr-lbo-inputs">
                    <label class="pecr-lbo-field"><span>보유 기간</span><input type="text" inputmode="numeric" data-divp-set="years" value="${finEsc(s.years)}"><em>년</em></label>
                    <label class="pecr-lbo-field"><span>배당 증가율</span><input type="text" inputmode="decimal" data-divp-set="growth" value="${finEsc(s.growth)}"><em>%/년</em></label></div>
                <label class="fin-note"><input type="checkbox" id="divp-reinvest" ${s.reinvest ? 'checked' : ''}> 받은 배당금으로 같은 주식을 다시 사기 (재투자)</label>
                <div id="divp-long" aria-live="polite"></div></details>
            <p class="fin-note">${DIV_HOLD_NOTE}</p>
            <p class="fin-note">평단가 기준 배당률 = 연간 주당 배당금 ÷ 평단가. 최근 주가 기준 배당률 = 연간 주당 배당금 ÷ 최근 주가. 최근 배당이 이어진다고 본 계산이며 실제 배당은 달라질 수 있습니다. 주가와 환율은 그대로라고 보고, 매수 당시 환율과 수수료는 넣지 않았습니다.
                미국에 상장됐어도 본사가 다른 나라면(예: 대만 회사의 ADR) 배당 세율이 15%가 아닐 수 있습니다.
                입력한 내역은 이 브라우저에만 저장됩니다.</p></section>`;
    const $ = (q) => panel.querySelector(q);
    const totals = () => { $('#divp-total').innerHTML = divpTotalsHtml(s) || '<p class="fin-note">종목을 담으면 합계가 나옵니다.</p>'; $('#divp-got-total').innerHTML = divpGotTotalHtml(s); $('#divp-long').innerHTML = divpLongHtml(s); };
    const results = () => s.items.forEach((it, i) => { const el = $(`[data-divp-res="${i}"]`); if (el) el.innerHTML = divpItemResult(it); const pay = $(`[data-divp-pay="${i}"]`); if (pay) pay.innerHTML = divpPayHtml(it); const got = $(`[data-divp-got="${i}"]`); if (got) got.innerHTML = divpGotHtml(it); });
    const needHist = (it) => { if (divHoldLots(it).length) divHistLoad(it.yahoo_symbol || it.yahoo).then(() => { if (alive()) { results(); totals(); } }); };
    const list = () => {
        $('#divp-list').innerHTML = s.items.map((it, i) => divpItemHtml(it, i)).join('') || '<p class="fin-note">위에서 종목을 검색하면 배당률과 회차별 배당이 여기에 바로 나옵니다.</p>';
        panel.querySelectorAll('[data-divp]').forEach((el) => el.addEventListener('input', () => { s.items[el.dataset.i][el.dataset.divp] = el.value; save(); results(); totals(); }));
        s.items.forEach((it, i) => divHoldBind($(`[data-divp-hold="${i}"]`), it, { unit: it.cur === 'KRW' ? '원' : it.cur,
            fields: () => Object.fromEntries(['avg', 'shares'].map((f) => [f, $(`[data-divp="${f}"][data-i="${i}"]`)])), changed: () => { save(); results(); totals(); needHist(it); } }));
        panel.querySelectorAll('[data-divp-open]').forEach((el) => el.addEventListener('toggle', () => { s.items[el.dataset.divpOpen].open = el.open; save(); }));
        panel.querySelectorAll('[data-divp-del]').forEach((b) => b.addEventListener('click', () => { s.items.splice(Number(b.dataset.divpDel), 1); save(); list(); }));
        totals();
    };

    const add = async (it) => {
        const status = $('#divp-status');
        $('#divp-q').value = ''; $('#divp-sug').classList.add('hidden');
        if (s.items.some((x) => x.yahoo === it.yahoo)) { status.textContent = `${it.name_ko}: 이미 담았습니다.`; return; }
        if (s.items.length >= PF_MAX) { status.textContent = `최대 ${PF_MAX}종목까지 담을 수 있습니다.`; return; }
        status.textContent = `${it.name_ko} 주가와 배당 조회 중…`;
        const d = await divpLookup(it);
        if (!alive() || s.items.some((x) => x.yahoo === it.yahoo)) return;
        s.items.unshift({ name: it.name_ko, yahoo: it.yahoo, currency: it.currency || null, ...d, avg: divpStr(d.price), shares: '100', dps: divpStr(d.dps), dps0: d.dps, tax: String(DIV_TAX[d.cur] ?? '') });
        status.textContent = `${it.name_ko} 배당을 아래에 표시했습니다. ${Number.isFinite(d.price) ? '평단가 칸에는 최근 주가를 넣어 두었으니 내 평단가로 바꾸세요.' : '주가를 받지 못했으니 평단가를 직접 넣어 주세요.'}`;
        save(); list();
    };
    const paint = (hits, note = '') => {
        shown = hits;
        const box = $('#divp-sug');
        box.innerHTML = hits.map((h, i) => `<button type="button" class="pf-sug-item" data-i="${i}"><span>${finEsc(h.name_ko)}</span><span class="pf-sug-meta">${finEsc(h.yahoo)}</span></button>`).join('')
            + (note ? `<p class="pf-sug-note">${finEsc(note)}</p>` : '');
        box.classList.toggle('hidden', !hits.length && !note);
    };
    $('#divp-sug').addEventListener('click', (e) => { const b = e.target.closest('[data-i]'); if (b) add(shown[Number(b.dataset.i)]); });
    $('#divp-q').addEventListener('input', () => {
        const q = $('#divp-q').value.trim(), my = ++seq;
        clearTimeout(timer);
        if (!q) { paint([]); return; }
        const bare = (y) => String(y).replace(/\.K[SQ]$/, '');
        const uniq = (a) => a.filter((x, i) => x.yahoo && !x.unlisted && a.findIndex((y) => bare(y.yahoo) === bare(x.yahoo)) === i);
        const local = () => uniq([...pfSearchLocal(q).filter((x) => ['equity', 'etf'].includes(x.asset_class)), ...krxSearchLocal(q), ...divFundSearch(funds, q)]);
        paint(local(), '찾는 중…');
        timer = setTimeout(async () => {
            const [{ quotes, degraded }] = await Promise.all([pfSearchRemote(q), krxLoadFilers(), divFundRows().then((x) => { funds = x; })]);
            if (my !== seq || !alive()) return;
            const hits = uniq([...local(), ...quotes.filter((c) => /equity|etf/i.test(c.type || '')).map(pfFromQuote)]).slice(0, 10);
            paint(hits, hits.length ? '' : degraded ? '검색이 잠시 막혔습니다. 다시 시도해 주세요.' : '찾지 못했습니다.');
        }, 300);
    });
    panel.querySelectorAll('[data-divp-set]').forEach((el) => el.addEventListener('input', () => { s[el.dataset.divpSet] = el.value; save(); results(); totals(); }));
    // brkToDividend: broker-holdings.js
    $('#divp-broker')?.addEventListener('click', async (e) => {
        const btn = e.currentTarget;
        btn.disabled = true;
        const { count, notes } = await brkToDividend(s.items, PF_MAX, divpLookup, (msg) => { if (alive()) $('#divp-status').textContent = msg; });
        // 잔고의 평단가·주식수가 직접 넣은 산 내역과 다르면 잔고 값을 쓴다 (산 내역은 남겨 둔다)
        s.items.forEach((it) => { const sum = it.mode === 'lots' && divLotSum(it); if (sum && (Math.abs(divNum(sum.avg) - divNum(it.avg)) > 0.01 || divNum(sum.shares) !== divNum(it.shares))) it.mode = ''; });
        save();
        if (!alive()) return;
        btn.disabled = false;
        $('#divp-status').textContent = [`증권사 잔고 ${count}종목의 평단가와 주식수를 반영했습니다.`, ...notes].join(' ');
        list();
    });
    $('#divp-reinvest').addEventListener('change', (e) => { s.reinvest = e.target.checked; save(); results(); totals(); });
    list();

    // 저장해 둔 종목의 주가·환율은 열 때 새로 받는다. 사용자가 넣은 평단가·배당금은 그대로 둔다.
    s.items.forEach(async (it) => {
        needHist(it);
        const spot = await divpLookup(it).catch(() => null);
        if (!spot || !alive()) return;
        if (Number.isFinite(spot.price)) it.price = spot.price;
        if (spot.fx > 0) it.fx = spot.fx;
        it.yahoo_symbol = spot.yahoo_symbol;
        // 주당 배당금을 손대지 않은 종목은 새 배당 자료로 바꾼다
        const untouched = divNum(it.dps) === (Number.isFinite(it.dps0) ? divNum(divpStr(it.dps0)) : null);
        const stale = JSON.stringify(it.hit ?? null) !== JSON.stringify(spot.hit ?? null);
        Object.assign(it, { hit: spot.hit, split: spot.split }, untouched && Number.isFinite(spot.dps) ? { dps: divpStr(spot.dps), dps0: spot.dps } : {});
        save();
        // 입력 중인 칸을 지우지 않도록, 배당 자료가 바뀐 때만 목록을 다시 그린다
        if (stale && !panel.querySelector('[data-divp]:focus')) list(); else { results(); totals(); }
    });
};
