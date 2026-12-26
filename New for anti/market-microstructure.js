// Market microstructure for Global Trade Dashboard -- order-book pressure,
// funding and credit, price levels, and the derivatives/short-selling views.
//
// Named for what it shows rather than "derivatives", which described only one
// of its tabs. Split out of app.js (2026-08-20) for the same reason as the
// other finance domains: app.js is shared by parallel sessions and squash
// merges overwrite whole regions.
//
// Loaded AFTER macro.js -- msHistChart and msModalFor draw with mmLineChart.
// Relies on globals still in app.js: finEsc, finPct,
// loadFirstJson/finDataPaths, and the DOM helpers.

// === 시장 미시구조 / US→KR 관찰 ==============================================
//
// Engine and snapshots are Cursor's (scripts/market_microstructure); this file
// only reads them. Four tabs, because the four questions are separate ones:
// how tangled Korean flow is, where foreigners actually bought, and whether the
// US options tape is leaning on Korea. The rule throughout: a null stays blank.
// A plausible-looking number in a positioning panel is worse than an empty one.
const MS_FILES = {
    // 코스피200 선물 CTA 추세 신호 추정 (build_krx_cta.py).
    cta: 'krx_cta_v1.json',
    // 코스피200 커버드콜 ETF 규모와 추정 콜 매도 (build_covered_call_supply.py).
    cc: 'covered_call_supply_v1.json',
    transmission: 'us_kr_transmission_v1.json',
    alerts: 'alert_levels_v1.json',
    conc: 'kospi_concentration_history_v1.json',
    board: 'derivatives_board_v1.json',
    brief: 'ai_casino_brief_v1.json',
    levels: 'investor_price_levels_v1.json',
    // 외국인 보유율(시총 상위 100 합산) + 국민연금 국내주식 비중·여력 (build_investor_price_levels.py).
    holders: 'kospi_holders_v1.json',
    // 대만 가권 가격대별 3대 법인 순매수 + 신용 잔액 + 외국인 보유율 (macro_monitor/wire_tw_markets.py).
    tw: 'tw_price_levels_v1.json',
    micro: 'market_microstructure_v1.json',
    overseas: 'overseas_letf_board_v1.json',
    // The micro snapshot carries a thin, older copy of deposit_credit: no
    // 미수금/반대매매 and no daily series. This is the full FreeSIS table.
    credit: 'deposit_credit_v1.json',
    // KRX 15007 투자자별 선물·콜·풋 거래실적, 2019~ (build_krx_deriv_flow.py).
    flow: 'krx_deriv_flow_v1.json',
    // US→KR preopen direction runner output (#868), research only.
    direction: 'us_kr_direction_v1.json',
    // 한국 → 미국 반도체 (kr_to_us_semiconductor.py, #1121), hand-run for now.
    krus: 'kr_us_semiconductor_v1.json',
    // 예측 vs 실제 for 한국 → 미국 (publish_kr_us_semiconductor.py, daily 16:10 KST).
    krush: 'kr_us_semiconductor_history_v1.json',
    // 미국 반도체 → 삼성전자·SK하이닉스 (us_semis_to_kr.py, daily 07:30 KST).
    ussk: 'us_semis_to_kr_v1.json',
    // 한국·대만·일본 반도체 → 마이크론·샌디스크 (asia_semis_to_us_memory.py, daily 18:00 KST).
    asus: 'asia_semis_to_us_memory_v1.json',
    // Forecast vs actual, one row per session (build_us_kr_direction_history.py).
    directionHistory: 'us_kr_direction_history.json',
    // BTC/ETH, 김치 프리미엄, stablecoins, perp OI/funding, Upbit turnover (scripts/crypto).
    crypto: 'crypto_board_v1.json',
};

// --- 다음 거래일 방향 (참고) — #868 개장전 실행기 ----------------------------
// Shared by the 파생 수급 tab and the home fixed card. Each probability is
// versus the PREVIOUS close (flat days were left out of the binary sample),
// so 시작/마감 are two separate questions -- never multiplied into a path.
// A forecast whose target session has already passed is never shown as
// today's: it collapses to 자료 없음 rather than carrying yesterday forward.
const msDayLabel = (iso) => {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso || '')) return '—';
    const [y, m, d] = iso.split('-').map(Number);
    const wd = '일월화수목금토'[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
    return `${m}/${d}(${wd})`;
};
const msPct0 = (x) => (Number.isFinite(x) ? `${Math.round(x * 100)}%` : '—');
// 48-52% reads as 중립 (user decision 2026-11-07; 45-55 was tried first and
// narrowed). In replays of 10/23-11/6 only a handful of the 66 open/close
// probabilities landed near 50, so the band marks genuinely split days only.
// Judged on the rounded percent so the label always agrees with the number
// shown next to it (52.6% shows "53%" and is 상승).
const msDirLean = (p) => {
    const pct = Math.round(p * 100);
    return pct >= 53 ? 'up' : pct <= 47 ? 'down' : 'neutral';
};
// Card order: index first, then the two names the model was fit on.
const MS_DIRECTION_ORDER = ['KOSPI', '005930', '000660'];
// From data/manifests/us_lag1_direction_20261104.md (KOSPI, 1,047 days).
// The one-line rule is Claude's own check on KODEX 200 over 2022-01..2026-10.
const MS_DIRECTION_HISTORY = { open: 0.7536, close: 0.6571, ruleOpen: 0.7285, ruleClose: 0.6388 };

const msDirectionView = (doc, today = msKstToday()) => {
    if (!doc) return { state: 'missing', reason: '방향 예측 파일이 아직 없어요. 개장 전 실행이 한 번 돌면 생겨요.' };
    const cards = (doc.cards || []).filter((c) => c && c.scores)
        .sort((a, b) => MS_DIRECTION_ORDER.indexOf(a.ticker) - MS_DIRECTION_ORDER.indexOf(b.ticker));
    const base = { target: doc.target_date, krDay: doc.KR_source_date, usDay: doc.US_source_date,
        modelId: String(doc.model_id || '').slice(0, 7), trained: doc.trained_through };
    if (doc.status === 'unavailable' || !cards.length) {
        const last = (doc.last_available || {}).target_date;
        return { ...base, state: 'missing', target: null,
            reason: `${msDayLabel(doc.target_date)} 예측은 08:30 전까지 필요한 국내·미국 자료가 모이지 않아 만들지 못했어요.${last ? ` 마지막 예측은 ${msDayLabel(last)} 대상이에요.` : ''}` };
    }
    if (!doc.target_date || doc.target_date < today) {
        return { ...base, state: 'missing', target: null, lastTarget: doc.target_date,
            reason: `${msDayLabel(doc.target_date)} 이후 새 예측이 없어요. 지난 값은 보여주지 않아요.` };
    }
    return { ...base, state: doc.status === 'research_preopen_forecast' ? 'live' : 'replay', cards };
};

// One 상승 | 하락 row with a 50% marker. p is P(up vs previous close).
const msDirSplitRow = (label, s, muted) => {
    const p = Number((s || {}).probability);
    if (!Number.isFinite(p)) return `<div class="ms-dir-row"><span class="ms-dir-row-label">${label}</span><span class="ms-dir-na">—</span></div>`;
    const lean = msDirLean(p);
    const ref = (s.information_state === 'recent_base_rate_only') ? '<span class="ms-dir-ref">최근 빈도</span>' : '';
    return `
        <div class="ms-dir-row${muted ? ' is-late' : ''}">
            <div class="ms-dir-row-head"><span class="ms-dir-row-label">${label}</span>
                <span class="ms-dir-pair">${lean === 'neutral' ? '<span class="ms-dir-neutral">중립</span>' : ''}${ref}<span class="${lean === 'up' ? 'is-lead' : ''}">상승 가능성 ${msPct0(p)}</span><span class="${lean === 'down' ? 'is-lead' : ''}">하락 가능성 ${msPct0(1 - p)}</span></span></div>
            <div class="ms-dir-bar" role="img" aria-label="${label} 상승 가능성 ${msPct0(p)}, 하락 가능성 ${msPct0(1 - p)}">
                <i style="width:${(p * 100).toFixed(1)}%"></i><b></b><em></em>
            </div>
        </div>`;
};
const msDirAside = (label, s) => {
    const p = Number((s || {}).probability);
    if (!Number.isFinite(p)) return '';
    const ref = (s.information_state === 'recent_base_rate_only') ? ' <span class="ms-dir-ref">최근 빈도</span>' : '';
    return `<div class="ms-dir-aside"><span>${label}</span><span>${msPct0(p)}${ref}</span></div>`;
};

const msDirectionSection = (D) => {
    const v = msDirectionView(D.direction);
    const h = MS_DIRECTION_HISTORY;
    const badge = v.state === 'live' ? ['연구용 · 08:30 전 확정', 'is-research']
        : v.state === 'replay' ? ['과거 재생 · 사전 예측 아님', 'is-muted'] : ['자료 없음', 'is-muted'];
    let body;
    if (v.state === 'missing') {
        body = `<div class="ms-dir-card"><div class="ms-dir-empty">—</div><p class="ms-dir-note">${finEsc(v.reason)}</p></div>`;
    } else {
        const muted = v.state === 'replay';
        body = `<div class="ms-dir-grid">${v.cards.map((c) => `
            <div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(c.label_ko || c.ticker)}</span></div>
                ${msDirSplitRow('시작 · 시가 vs 전일 종가', c.scores.opening_up, muted)}
                ${msDirSplitRow('마감 · 종가 vs 전일 종가', c.scores.closing_up, muted)}
                ${msDirAside('시작 방향대로 마감', c.scores.direction_persists)}
                ${msDirAside('시가 이후 같은 방향으로 더 감', c.scores.opening_extends)}
            </div>`).join('')}</div>`;
    }
    const foot = [v.target ? `대상 ${msDayLabel(v.target)}` : null,
        v.krDay ? `국내 ${msDayLabel(v.krDay)} 마감` : null, v.usDay ? `미국 ${msDayLabel(v.usDay)} 마감` : null,
        v.modelId ? `모델 ${finEsc(v.modelId)} (학습 ~${finEsc(msDayLabel(v.trained))})` : null].filter(Boolean).join(' · ');
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>통합 전망 · 다음 거래일 방향 (홈 카드와 같음)</h2><span class="ms-dir-badge ${badge[1]}">${badge[0]}</span></div>
        <p class="fin-lead">전날 국내 장 마감과 그 뒤 미국 장 마감을 반영해 한국 장 시작 전(08:30)에 확정합니다. 시작·마감 모두 전일 종가 대비이고, 두 확률은 따로 계산한 값이라 곱해서 경로 확률로 쓰면 안 됩니다. 매매 신호가 아닙니다.</p>
        ${body}
        ${foot ? `<div class="ms-dir-foot">${foot}</div>` : ''}
        <p class="fin-note">과거 시간순 평가(KOSPI, 1,047일) 적중은 시작 ${msPct0(h.open)} · 마감 ${msPct0(h.close)}입니다. 대부분은 전날 미국 장에서 나옵니다: "전날 나스닥(QQQ)이 오르면 상승"이라고만 해도 시작 ${msPct0(h.ruleOpen)} · 마감 ${msPct0(h.ruleClose)}였어요(KODEX 200 기준). 시가 이후 장중 방향은 미국 자료를 넣어도 맞히지 못했고, 「최근 빈도」 표시는 모델 대신 최근 비율만 반영한 값입니다.</p>
    </section>`;
};

// --- 예측 vs 실제 누적 (user request 2026-11-23) -------------------------------
// Blue bar = how far the model leaned (up-probability minus 50%p, left axis);
// red line = what the index/stock actually did vs the previous close (right
// axis). Same side of zero = the call was right. Replay rows (the frozen engine
// re-run later, not a pre-open forecast) are drawn faded and counted apart
// from live ones so they never pass for a forward track record.
const MS_HIST_NAME = { KOSPI: 'KOSPI', '005930': '삼성전자', '000660': 'SK하이닉스' };
const msDirHistChart = (rows, ticker, head) => {
    const key = head === 'opening_up' ? 'open_ret' : 'close_ret';
    const pts = rows.map((r) => {
        const p = ((r.v1 || {})[ticker] || {})[head];
        const a = ((r.actual || {})[ticker] || {})[key];
        return { t: r.target, kind: r.kind, p: Number.isFinite(p) ? p : null, a: Number.isFinite(a) ? a : null };
    }).filter((x) => x.p !== null);
    return msHistSvg(pts, `${MS_HIST_NAME[ticker]} ${head === 'opening_up' ? '시가' : '종가'} 예측과 실제`);
};
// pts: [{ t: 'YYYY-MM-DD', kind: 'live'|'replay', p: up-probability, a: actual return (fraction) | null }]
const msHistSvg = (pts, aria) => {
    if (!pts.length) return '<p class="ms-dir-note">자료 없음</p>';
    const W = 560, H = 170, L = 34, R = 40, T = 10, B = 22, iw = W - L - R, ih = H - T - B, mid = T + ih / 2;
    const amax = Math.max(0.01, ...pts.map((x) => Math.abs(x.a || 0)));
    const step = iw / pts.length, bw = Math.max(3, step * 0.6);
    const yP = (p) => mid - (p - 0.5) * 2 * (ih / 2);
    const yA = (a) => mid - (a / amax) * (ih / 2);
    const x = (i) => L + step * (i + 0.5);
    const bars = pts.map((d, i) => {
        const y = yP(d.p);
        return `<rect x="${(x(i) - bw / 2).toFixed(1)}" y="${Math.min(y, mid).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0.5, Math.abs(y - mid)).toFixed(1)}" fill="var(--ms-hist-pred)" opacity="${d.kind === 'live' ? 0.95 : 0.7}"><title>${msDayLabel(d.t)} 예측 상승 ${msPct0(d.p)}${d.kind === 'live' ? ' (개장 전 기록)' : ' (재현 · 같은 엔진, 늦게 계산)'}${d.a === null ? '' : ` · 실제 ${(d.a * 100).toFixed(2)}%`}</title></rect>`;
    }).join('');
    const withA = pts.map((d, i) => ({ ...d, i })).filter((d) => d.a !== null);
    const line = withA.map((d, k) => `${k ? 'L' : 'M'}${x(d.i).toFixed(1)},${yA(d.a).toFixed(1)}`).join('');
    const dots = withA.map((d) => `<circle cx="${x(d.i).toFixed(1)}" cy="${yA(d.a).toFixed(1)}" r="2.6" fill="var(--ms-hist-act)"><title>${msDayLabel(d.t)} 실제 ${(d.a * 100).toFixed(2)}%</title></circle>`).join('');
    const labelEvery = Math.ceil(pts.length / 6);
    const xl = pts.map((d, i) => (i % labelEvery === 0 || i === pts.length - 1)
        ? `<text x="${x(i).toFixed(1)}" y="${H - 6}" text-anchor="middle">${d.t.slice(5).replace('-', '/')}</text>` : '').join('');
    const pct = (v) => `${v > 0 ? '+' : ''}${(v * 100).toFixed(1)}%`;
    return `<svg class="ms-hist-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="${finEsc(aria)}">
        <line x1="${L}" x2="${W - R}" y1="${mid}" y2="${mid}" class="ms-hist-zero"/>
        <text x="${L - 4}" y="${T + 8}" text-anchor="end" class="ms-hist-pred-t">100%</text>
        <text x="${L - 4}" y="${mid + 3}" text-anchor="end">50%</text>
        <text x="${L - 4}" y="${T + ih}" text-anchor="end" class="ms-hist-pred-t">0%</text>
        <text x="${W - R + 4}" y="${T + 8}" class="ms-hist-act-t">${pct(amax)}</text>
        <text x="${W - R + 4}" y="${T + ih}" class="ms-hist-act-t">${pct(-amax)}</text>
        ${bars}<path d="${line}" fill="none" stroke="var(--ms-hist-act)" stroke-width="1.4"/>${dots}${xl}
    </svg>`;
};
const msDirHistScore = (rows, ticker, head, src = 'v1', model = null) => {
    const key = head === 'opening_up' ? 'open_ret' : 'close_ret';
    const out = { live: [0, 0], replay: [0, 0] };
    rows.forEach((r) => {
        if (model && (r.model_id || '') !== model) return;
        const p = ((r[src] || {})[ticker] || {})[head];
        const a = ((r.actual || {})[ticker] || {})[key];
        if (!Number.isFinite(p) || !Number.isFinite(a) || a === 0 || Math.round(p * 100) === 50) return;
        const kind = src === 'v1' ? r.kind : (r.us_price_kind || 'replay');
        const o = out[kind === 'live' ? 'live' : 'replay'];
        o[1] += 1; if ((p > 0.5) === (a > 0)) o[0] += 1;
    });
    return out;
};
// Same chart for the other engines' history files. `get(row, key, head)`
// returns { p, a } with a as a fraction; rows without p are skipped.
const msCumScore = (pts) => {
    const out = { live: [0, 0], replay: [0, 0] };
    pts.forEach((d) => {
        if (d.p === null || d.a === null || d.a === 0 || Math.round(d.p * 100) === 50) return;
        const o = out[d.kind === 'live' ? 'live' : 'replay'];
        o[1] += 1; if ((d.p > 0.5) === (d.a > 0)) o[0] += 1;
    });
    return out;
};
const msCumCards = (rows, keys, names, get, suffix = '') => keys.map((k) => ['opening', 'closing'].map((head) => {
    const pts = rows.map((r) => {
        const { p, a } = get(r, k, head);
        return { t: r.date, kind: r.kind === 'live' ? 'live' : 'replay',
            p: Number.isFinite(p) ? p : null, a: Number.isFinite(a) ? a : null };
    }).filter((x) => x.p !== null);
    if (!pts.length) return '';
    const s = msCumScore(pts);
    const fmt = ([h, n]) => (n ? `${h}/${n} (${msPct0(h / n)})` : '—');
    const title = `${names[k] || k}${suffix} · ${head === 'opening' ? '시작(시가)' : '마감(종가)'}`;
    return `<div class="ms-dir-card ms-hist-card">
        <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(title)}</span></div>
        ${msHistSvg(pts, `${title} 예측과 실제`)}
        <div class="ms-hist-score">누적 적중 <b>${fmt([s.live[0] + s.replay[0], s.live[1] + s.replay[1]])}</b> · 그중 개장 전 기록 ${fmt(s.live)} · 재현 ${fmt(s.replay)}</div>
    </div>`;
}).join('')).join('');
const msCumLegend = `<p class="fin-lead"><span class="ms-hist-key is-pred"></span>파랑 막대 = 상승 확률(가운데 50%, 위로 갈수록 상승 쪽) · <span class="ms-hist-key is-act"></span>빨강 선 = 실제 등락률(전일 종가 대비). 둘이 0선의 같은 쪽이면 방향을 맞힌 날입니다. 옅은 막대는 같은 동결 엔진을 늦게 돌린 <b>재현</b>(사전 예측 아님)이고, 누적 적중에는 포함하되 따로도 셉니다. 보합과 50% 예측은 뺍니다.</p>`;
const msKrUsCumSection = (D) => {
    const H = D.krush && D.krush.schema_version === 'kr-us-semiconductor-history-v1' ? D.krush : null;
    const A = D.asus && D.asus.schema_version === 'asia-semis-to-us-memory-v1' ? D.asus : null;
    const hr = ((H && H.rows) || []).filter((r) => r.p && Object.keys(r.p).length);
    const ar = ((A && A.rows) || []).filter((r) => r.p);
    if (!hr.length && !ar.length) return '';
    const g1 = hr.length ? msCumCards(hr, ['mu', 'sox', 'nvda', 'amd', 'avgo'], H.names_ko || {},
        (r, k, h) => ({ p: ((r.p || {})[k] || {})[h], a: (((r.actual || {})[k]) || {})[h === 'opening' ? 'open' : 'close'] })) : '';
    const g2 = ar.length ? msCumCards(ar, ['mu', 'sndk'], A.names_ko || {}, (r, k, h) => {
        const a = (((r.actual || {})[k]) || {})[h === 'opening' ? 'open_pct' : 'close_pct'];
        return { p: ((r.p || {})[k] || {})[`${h}_up`], a: Number.isFinite(a) ? a / 100 : null };
    }) : '';
    const span = (rows) => (rows.length ? `${msDayLabel(rows[0].date)} ~ ${msDayLabel(rows[rows.length - 1].date)}` : '');
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 vs 실제 · 누적 (미국)</h2><span class="ms-dir-badge is-muted">연구용 · 매매 신호 아님</span></div>
        ${msCumLegend}
        ${g1 ? `<h3 class="fin-sub">한국 → 미국 반도체 · 16:10 KST 발표 · ${finEsc(span(hr))} · ${hr.length}일</h3><div class="ms-hist-grid">${g1}</div>` : ''}
        ${g2 ? `<h3 class="fin-sub">아시아 4개 시장 → 마이크론·샌디스크 · 18:00 KST 발표 · ${finEsc(span(ar))} · ${ar.length}일</h3><div class="ms-hist-grid">${g2}</div>` : ''}
        <p class="fin-note">두 모델은 입력이 달라 같은 마이크론이라도 확률이 다를 수 있고, 서로 더하거나 평균하지 않습니다. 실제 = 미국 장 시가·종가(전 거래일 종가 대비).</p>
    </section>`;
};
const msTwCumSection = (D) => {
    const H = D && D.twh && D.twh.schema_version === 'tw-direction-history-v1' ? D.twh : null;
    const rows = ((H && H.rows) || []).filter((r) => r.p && !((r.actual || {}).status));
    if (!rows.length) return '';
    const g = msCumCards(rows, MS_TW_ORDER, H.names_ko || {},
        (r, k, h) => ({ p: ((r.p || {})[k] || {})[h], a: (((r.actual || {})[k]) || {})[h === 'opening' ? 'open' : 'close'] }));
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 vs 실제 · 누적 (대만)</h2><span class="ms-dir-badge is-muted">${msDayLabel(rows[0].date)} ~ ${msDayLabel(rows[rows.length - 1].date)} · ${rows.length}일</span></div>
        ${msCumLegend}
        <div class="ms-hist-grid">${g}</div>
    </section>`;
};
const msDirectionHistorySection = (D) => {
    const h = D.directionHistory;
    const rows = ((h && h.rows) || []).slice().sort((a, b) => (a.target < b.target ? -1 : 1));
    if (!rows.length) return '';
    const fmt = ([k, n]) => (n ? `${k}/${n} (${msPct0(k / n)})` : '—');
    const cells = MS_DIRECTION_ORDER.map((tk) => ['opening_up', 'closing_up'].map((head) => {
        const s = msDirHistScore(rows, tk, head), u = msDirHistScore(rows, tk, head, 'us_price');
        const uAll = [u.live[0] + u.replay[0], u.live[1] + u.replay[1]];
        return `<div class="ms-dir-card ms-hist-card">
            <div class="ms-dir-head"><span class="ms-dir-title">${MS_HIST_NAME[tk]} · ${head === 'opening_up' ? '시작(시가)' : '마감(종가)'}</span></div>
            ${msDirHistChart(rows, tk, head)}
            <div class="ms-hist-score">누적 적중 <b>${fmt([s.live[0] + s.replay[0], s.live[1] + s.replay[1]])}</b> · 그중 08:30 전 기록 ${fmt(s.live)} · 재현 ${fmt(s.replay)}${uAll[1] ? ` · 미국 주가 모델 ${fmt(uAll)}` : ''}</div>
        </div>`;
    }).join('')).join('');
    const live = rows.filter((r) => r.kind === 'live').length;
    // 정답률 표: 전 기간(모든 모델 버전) vs 최신 모델만. Latest = the model the
    // file was last built with; rows keep their own model_id across updates.
    const latest = h.model_id || '';
    const models = [...new Set(rows.map((r) => r.model_id).filter(Boolean))];
    const sum = (o) => [o.live[0] + o.replay[0], o.live[1] + o.replay[1]];
    const pctCell = ([k, n]) => (n ? `<b>${msPct0(k / n)}</b> <span class="ms-hist-n">${k}/${n}</span>` : '—');
    const tRows = MS_DIRECTION_ORDER.map((tk) => ['opening_up', 'closing_up'].map((head) => {
        const all = msDirHistScore(rows, tk, head), cur = msDirHistScore(rows, tk, head, 'v1', latest);
        const us = msDirHistScore(rows, tk, head, 'us_price');
        return `<tr><td>${MS_HIST_NAME[tk]} · ${head === 'opening_up' ? '시가' : '종가'}</td>
            <td>${pctCell(sum(all))}</td><td>${pctCell(sum(cur))}</td><td>${pctCell(cur.live)}</td><td>${pctCell(sum(us))}</td></tr>`;
    }).join('')).join('');
    const tot = (fn) => MS_DIRECTION_ORDER.flatMap((tk) => ['opening_up', 'closing_up'].map((hd) => sum(fn(tk, hd))))
        .reduce((a, b) => [a[0] + b[0], a[1] + b[1]], [0, 0]);
    const table = `<div class="fin-table-wrap"><table class="fin-table ms-hist-table">
        <thead><tr><th>종목 · 구간</th><th>누적 정답률<br><small>전 기간 · 모델 ${models.length}개</small></th><th>최신 모델<br><small>${finEsc(latest.slice(0, 7))}</small></th><th>참고: 최신 모델 중<br><small>08:30 전 기록만</small></th><th>미국 주가 모델<br><small>참고</small></th></tr></thead>
        <tbody>${tRows}<tr class="ms-hist-total"><td>합계</td><td>${pctCell(tot((tk, hd) => msDirHistScore(rows, tk, hd)))}</td><td>${pctCell(tot((tk, hd) => msDirHistScore(rows, tk, hd, 'v1', latest)))}</td>
            <td>${pctCell(MS_DIRECTION_ORDER.flatMap((tk) => ['opening_up', 'closing_up'].map((hd) => msDirHistScore(rows, tk, hd, 'v1', latest).live)).reduce((a, b) => [a[0] + b[0], a[1] + b[1]], [0, 0]))}</td>
            <td>${pctCell(tot((tk, hd) => msDirHistScore(rows, tk, hd, 'us_price')))}</td></tr></tbody>
    </table></div>
    <p class="fin-note">정답 = 예측 방향(상승 확률 50% 초과/미만)과 실제 방향(전일 종가 대비)이 같은 날. 누적 정답률은 08:30 전 기록과 재현을 합친 값입니다. 재현은 같은 동결 엔진에 같은 날의 입력을 넣어 늦게 계산한 값이라(자료가 늦게 들어온 날 등) 누적에 포함합니다. 08:30 전 기록만 따로 본 값은 참고 칸에 둡니다. 모델이 바뀌면 이전 모델의 날짜는 누적 정답률에만 남습니다.</p>`;
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 vs 실제 · 누적</h2><span class="ms-dir-badge is-muted">누적 ${rows.length}일 (08:30 전 ${live} · 재현 ${rows.length - live})</span></div>
        <p class="fin-lead"><span class="ms-hist-key is-pred"></span>파랑 막대 = 통합 전망의 상승 확률(가운데 50%, 위로 갈수록 상승 쪽) · <span class="ms-hist-key is-act"></span>빨강 선 = 실제 등락률(전일 종가 대비). 둘이 0선의 같은 쪽이면 방향을 맞힌 날입니다. 옅은 막대는 같은 동결 엔진을 자료가 들어온 뒤 늦게 돌린 <b>재현</b>이고, 누적 정답률에 포함됩니다.</p>
        ${table}
        <div class="ms-hist-grid">${cells}</div>
        <div class="ms-dir-foot">${msDayLabel(rows[0].target)} ~ ${msDayLabel(rows[rows.length - 1].target)} · 모델 ${finEsc(String(h.model_id || '').slice(0, 7))} (학습 ~${finEsc(msDayLabel(h.trained_through))}, 그 이전은 학습 구간이라 제외) · 실제 = 네이버 일봉 · 보합(0%)과 50% 예측은 적중 계산에서 뺌</div>
    </section>`;
};

// --- Input-specific forecasts (#961 `factors`) --------------------------------
// User decision 2026-11-08: home shows the integrated forecast; each tab shows
// one force on its own -- 파생 수급 = K200 option flow, 가격대별 체결 = foreign
// cash flow in the stock, 해외-국내 선행 = US prices. These are separate frozen
// models; their probabilities are never added up or averaged into the home one.
// A factor whose walk-forward validation says skill "none" gets no probability
// on screen (it sits at the base rate) -- only the validation and a pointer to
// the observed flows below. Contract: docs/ops/handoff/2026-11-08-codex-us-kr-factor-outputs.md.
const MS_FACTOR_TEXT = {
    options: { title: '옵션 수급만으로 본 다음 거래일 방향',
        lead: 'KOSPI200 외국인 콜·풋 순매수(60일 순위·5일 평균)만 넣은 별도 고정 모델입니다.',
        observe: '실제 콜·풋 수급은 아래 「외국인 KOSPI200 파생 수급」 표에 있습니다.' },
    foreign_stock_flow: { title: '외국인 현물 수급만으로 본 다음 거래일 방향',
        lead: '삼성전자·SK하이닉스 각 종목의 외국인 순매수(시장 매수대금 대비, 당일·5일 평균)만 넣은 별도 고정 모델입니다.',
        observe: '외국인이 어느 가격대에서 샀는지는 아래 「가격대별 누적 수급」에 있습니다.' },
    us_price: { title: '미국 주가만으로 본 다음 거래일 방향',
        lead: '전날 미국 장 마감(QQQ·SPY·SMH·MU·NVDA·AMD 수익률, VIX 수준·변화)만 넣은 별도 고정 모델입니다. 국내 가격·수급은 넣지 않았습니다.',
        observe: '' }
};
// The US price factor needs no KRX file, so it stands on its own when the
// integrated forecast is empty (#1077, 2026-11-23: 15007 late, US ready).
// Same freshness rule as msDirectionView, checked on the factor itself:
// target session not passed, input is the expected US close, and the
// factor was generated before the 08:30 KST cutoff. Anything else -> missing.
const msUsPriceView = (doc, today = msKstToday()) => {
    const f = ((doc || {}).factors || {}).us_price;
    const base = { target: (doc || {}).target_date, usDay: f && f.as_of };
    if (!doc || !f) return { ...base, state: 'missing', target: null, reason: '미국 주가 전망이 아직 없어요. 개장 전 실행이 한 번 돌면 생겨요.' };
    if (!doc.target_date || doc.target_date < today) {
        return { ...base, state: 'missing', target: null, lastTarget: doc.target_date,
            reason: `${msDayLabel(doc.target_date)} 이후 새 미국 주가 전망이 없어요. 지난 값은 보여주지 않아요.` };
    }
    const cutoff = Date.parse(doc.forecast_cutoff_KST), made = Date.parse(f.generated_at);
    const usDay = doc.US_source_date;
    const fresh = f.status === 'available' && f.as_of && f.as_of === f.expected_source_date
        && (!usDay || f.as_of === usDay) && Number.isFinite(cutoff) && Number.isFinite(made) && made <= cutoff;
    const cards = fresh ? (f.cards || []).filter((c) => c && c.status === 'available' && c.scores) : [];
    if (!cards.length) {
        return { ...base, state: 'missing', target: null,
            reason: `${msDayLabel(doc.target_date)} 미국 주가 전망은 08:30 전까지 미국 ${msDayLabel(f.expected_source_date || usDay)} 마감 자료로 만들지 못했어요.` };
    }
    return { ...base, state: doc.status === 'retrospective_replay' ? 'replay' : 'live', cards, generated: f.generated_at };
};
const msKstClock = (iso) => {
    const t = Date.parse(iso);
    return Number.isFinite(t) ? new Date(t + 9 * 3600e3).toISOString().slice(11, 16) : '';
};
const msFactorScore = (s) => (s && Number.isFinite(Number(s.up_probability)))
    ? { probability: Number(s.up_probability), information_state: s.information_state } : null;
const msFactorSection = (D, key) => {
    const txt = MS_FACTOR_TEXT[key];
    // us_price is judged on its own freshness; the other two still follow the
    // integrated forecast (they read the same KRX inputs it does).
    const v = key === 'us_price' ? msUsPriceView(D.direction) : msDirectionView(D.direction);
    const f = ((D.direction || {}).factors || {})[key];
    const val = (f && f.validation) || {};
    const skill = val.skill;
    const badge = !f || v.state === 'missing' ? ['자료 없음', 'is-muted']
        : skill === 'yes' ? ['과거 검증 · 예측력 있음', 'is-research']
        : skill === 'weak' ? ['과거 검증 · 약함', 'is-muted'] : ['과거 검증 · 방향 정보 없음', 'is-muted'];
    let body;
    if (!f || v.state === 'missing') {
        body = `<div class="ms-dir-card"><div class="ms-dir-empty">—</div><p class="ms-dir-note">${finEsc(v.reason || '입력별 전망이 아직 없어요. 개장 전 실행이 한 번 돌면 생겨요.')}</p></div>`;
    } else if (skill !== 'yes' && skill !== 'weak') {
        body = `<div class="ms-dir-card"><p class="ms-dir-note">2021년 이후 시간순 검증에서 이 입력만으로는 다음 거래일 방향을 기저율보다 잘 맞히지 못했습니다
            (적중 ${msPct0(val.hit || 0)}, 실제 상승 비율 ${msPct0(val.base_rate || 0)}, 상승·하락 균형 적중 ${msPct0(val.balanced_hit || 0)}).
            그래서 확률은 표시하지 않습니다. ${finEsc(txt.observe)}</p></div>`;
    } else {
        const muted = v.state === 'replay';
        const order = (t) => MS_DIRECTION_ORDER.indexOf(t);
        body = `<div class="ms-dir-grid">${((key === 'us_price' ? v.cards : f.cards) || []).slice().sort((a, b) => order(a.ticker) - order(b.ticker)).map((c) => {
            const name = ({ KOSPI: 'KOSPI', '005930': '삼성전자', '000660': 'SK하이닉스' })[c.ticker] || c.ticker;
            if (c.status !== 'available') return `<div class="ms-dir-card"><div class="ms-dir-head"><span class="ms-dir-title">${finEsc(name)}</span></div><p class="ms-dir-note">자료 없음 · 기준일 원자료가 아직 없어요.</p></div>`;
            return `<div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(name)}</span></div>
                ${msDirSplitRow('시작 · 시가 vs 전일 종가', msFactorScore(c.scores.opening_up), muted)}
                ${msDirSplitRow('마감 · 종가 vs 전일 종가', msFactorScore(c.scores.closing_up), muted)}
            </div>`;
        }).join('')}</div>`;
    }
    const period = val.period ? `${val.period.start} ~ ${val.period.end}` : '';
    const foot = f ? [v.target ? `대상 ${msDayLabel(v.target)}` : null,
        f.as_of ? `입력 기준일 ${msDayLabel(f.as_of)}` : (f.expected_source_date ? `입력 기준일 ${msDayLabel(f.expected_source_date)} 미도착` : null),
        period ? `검증 ${finEsc(period)} · ${Number(val.n || 0).toLocaleString()}건 · 적중 ${msPct0(val.hit || 0)} (기저 ${msPct0(val.base_rate || 0)})` : null,
        v.generated ? `${msKstClock(v.generated)} KST 생성 (08:30 전)` : null,
        f.model_id ? `모델 ${finEsc(String(f.model_id).slice(0, 7))}` : null].filter(Boolean).join(' · ') : '';
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>${finEsc(txt.title)}</h2><span class="ms-dir-badge ${badge[1]}">${badge[0]}</span></div>
        <p class="fin-lead">${finEsc(txt.lead)} 홈 카드의 통합 전망과는 다른 모델이고, 서로 더하거나 평균하지 않습니다. 매매 신호가 아닙니다.</p>
        ${body}
        ${foot ? `<div class="ms-dir-foot">${foot}</div>` : ''}
    </section>`;
};

// Lets another view (the home fixed card) land on a specific tab.
const msOpenTab = (id) => { if (MS_TABS.some((t) => t.id === id)) MS_TAB = id; };

// Prefer the standalone FreeSIS table, falling back to the micro snapshot's
// copy so the panel still renders if the daily publish has not run.
const msCredit = (D) => ((D.credit || {}).deposit_credit) || (D.micro || {}).deposit_credit || {};

const MS_TABS = [
    // Order and the 한국 미국 방향성 예측 name: user decision 2026-11-26.
    { id: 'levels', label: '가격대별 체결', blurb: '어느 가격에서 누가 샀는가 (Volume Profile)' },
    { id: 'uskr',   label: '한국 미국 방향성 예측', blurb: '한국 장 마감 → 그날 밤 미국 반도체 시가, 그리고 미국 장 마감 → 다음 한국 장 예측이 실제와 얼마나 맞았는지. 연구용 확률입니다.' },
    { id: 'chain', label: '대장주 → 납품사', blurb: '삼성전자 같은 대장주와 그 회사에 납품하는 상장사를 업종별로 묶어, 같은 날 함께 움직이는지, 뒤따르는 시차가 있는지 매일 검정합니다.' },
    { id: 'derivatives', label: '파생 수급', blurb: '외국인 K200 선물·옵션 수급과 시장 전체 거래 활동' },
    { id: 'tangle', label: '수급 불균형', blurb: '집중도와 단일종목 레버리지 ETF (Distortion & Squeeze)' },
    { id: 'overseas', label: '해외 LETF', blurb: '삼성전자·SK하이닉스 해외 상품과 미국 주요 비교 상품 · 거래·구성·추정 리밸런싱' },
    { id: 'crypto', label: '가상자산', blurb: 'BTC·ETH 가격, 김치 프리미엄, 스테이블코인 유동성, 선물 레버리지, 업비트 거래대금' },
];

let MS_DATA = null;
let MS_TAB = 'levels';
let MS_UNIVERSE = 'marcap';
let MS_TICKER = null;         // 가격대별 탭에서 선택한 종목 (null = 코스피 지수, 'TWII' = 대만 가권)
const MS_TW = 'TWII';
// Taiwan publishes 3-institution flows only (no retail line): the three bar slots carry dealers, foreigners
// and investment trusts instead of 개인/외국인/기관.
const MS_TW_NAMES = { retail: '자영상', foreign: '외국인', inst: '투신' };
const MS_TW_SERIES = [
    { key: 'retail', ko: '자영상', cls: 'retail' },
    { key: 'foreign', ko: '외국인', cls: 'foreign' },
    { key: 'inst', ko: '투신', cls: 'inst' },
];
const MS_TW_CREDIT = [
    { key: 'margin_loan_eok', ko: '융자 잔액', cls: 'credit' },
    { key: 'short_lots', ko: '융권 잔액', cls: 'uncollected', raw: true,
        lab: (v) => `${Math.round(v).toLocaleString('ko-KR')}단위` },
];
let MS_STOCK = null;          // 수급 꼬임 탭에서 선택한 종목
let MS_MODAL = null;          // { title, html }
let MS_MODAL_KEY = null;      // 열려 있는 모달의 키 (기간 전환 시 재렌더용)
let MS_PERIOD = '3m';         // 가격대별 표시 구간 — 1m / 2m / 3m / 6m / all
let MS_CREDIT_ON = false;     // 가격대별 탭에서 예탁·신용 추이를 펼쳤는지
let MS_HOLD_ON = false;       // 가격대별 탭에서 외국인 보유율을 겹쳤는지

// The largest moves in the foreign holding ratio over N trading days,
// non-overlapping, biggest first -- the windows where foreigners visibly
// rebalanced. Each comes with the price move and the foreign net
// buying over the same days, so a ratio change can be told apart from a pure
// price effect (a ratio moves with relative price too, not only with trades).
const msHoldShifts = (pts, n = 5, top = 4) => {
    const cands = [];
    for (let i = n; i < pts.length; i++) {
        const a = pts[i - n], b = pts[i];
        if (!Number.isFinite(a._fh) || !Number.isFinite(b._fh)) continue;
        const span = pts.slice(i - n + 1, i + 1);
        const sum = (k) => span.reduce((acc, d) => acc + (Number.isFinite(d[k]) ? d[k] : 0), 0);
        cands.push({ from: a.date, to: b.date, i0: i - n, i1: i, d_pp: b._fh - a._fh,
            px_pct: a.close ? (b.close / a.close - 1) * 100 : null,
            foreign: sum('_foreign'), fh: b._fh });
    }
    cands.sort((x, y) => Math.abs(y.d_pp) - Math.abs(x.d_pp));
    const picked = [];
    for (const c of cands) {
        if (picked.length >= top) break;
        if (picked.some((p) => !(c.i1 <= p.i0 || c.i0 >= p.i1))) continue;
        picked.push(c);
    }
    return picked;
};
let MS_OVERSEAS_GROUP = 'hynix';
let MS_OVERSEAS_PRODUCT = null;

const msGet = (name) => loadFirstJson(finDataPaths(name));

// --- 일별 히스토리 (JSONL) ----------------------------------------------------
// Everything above is one trading day per file. A trend needs an append-only
// log, which the daily job writes a line at a time. A missing log is the normal
// state until that job has run, so absence degrades to an observation count
// rather than an error -- and never to a drawn line through days nobody saw.
const MS_HIST_FILES = {
    activity: 'derivatives_activity_history_v1.jsonl',
    direction: 'leverage_direction_history_v1.jsonl',
    // One file, many tickers (000660 SK하이닉스, 005930 삼성전자, ...) -- both
    // are single-stock LETF names, so a per-ticker file per name does not scale.
    stockLetf: 'stock_letf_history_v1.jsonl',
    overseas: 'overseas_letf_history_v1.jsonl.gz',
};

let MS_HIST = null;
let MS_HIST_PERIOD = '30';
const MS_HIST_PERIODS = [['30', '30거래일'], ['90', '90거래일'], ['all', '전체']];

// JSONL, so it cannot go through loadFirstJson -- but it looks in the same two
// places, and finDataPaths keeps that list in one spot.
const msGetJsonl = async (name) => {
    for (const path of finDataPaths(name)) {
        try {
            const r = await fetch(path, { cache: 'no-store' });
            if (!r.ok) continue;
            const rows = [];
            // Fetch may already have decoded HTTP Content-Encoding. Detect
            // the file's gzip magic, not its extension, to avoid double unzip.
            let bytes = new Uint8Array(await r.arrayBuffer());
            if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
                bytes = new Uint8Array(await new Response(new Blob([bytes]).stream()
                    .pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
            }
            new TextDecoder().decode(bytes).split('\n').forEach((ln) => {
                const s = ln.trim();
                if (!s) return;
                try { rows.push(JSON.parse(s)); } catch (_) { /* one bad line must not void the log */ }
            });
            // A repeated (date, ticker) means the day was re-observed; the later
            // line wins. Files with no ticker field (activity, direction) key
            // on date alone, which is the same thing when ticker is always ''.
            const byKey = new Map();
            rows.forEach((row) => { if (row && row.date) byKey.set(`${row.date}|${row.product_id || row.ticker || ''}`, row); });
            return [...byKey.values()].sort((a, b) => String(a.date).localeCompare(String(b.date)));
        } catch (_) { /* next base */ }
    }
    return [];
};

const msFinite = (v) => Number.isFinite(v) ? v : null;
const msToJo = (v) => Number.isFinite(v) ? v / 1e12 : null;
const msToEok = (v) => Number.isFinite(v) ? v / 1e8 : null;

// key → which log, which number, how it is labelled. Field names match the
// snapshot schemas so the ingestion side does not need a second vocabulary.
const MS_HIST_SERIES = {
    // Trading value reads the 2019~ KRX 15007 market totals when that file is
    // present (rowsFn); the daily activity log only started in 2026-08.
    'act:fut_tv':   { file: 'activity', rowsFn: () => msFlowActivityRows(), label: 'K200 선물 거래대금', unit: '조',
        pick: (r) => r.flow15007 ? msToJo(r.fut_tv) : msToJo(r.kospi200_futures?.trading_value_krw) },
    'act:fut_vol':  { file: 'activity', label: 'K200 선물 거래량', unit: '계약', pick: (r) => msFinite(r.kospi200_futures?.volume) },
    'act:call_tv':  { file: 'activity', rowsFn: () => msFlowActivityRows(), label: 'K200 콜옵션 거래대금', unit: '억',
        pick: (r) => r.flow15007 ? msToEok(r.call_tv) : msToEok(r.kospi200_options?.call_trading_value_krw) },
    'act:call_vol': { file: 'activity', label: 'K200 콜옵션 거래량', unit: '계약', pick: (r) => msFinite(r.kospi200_options?.call_volume) },
    'act:put_tv':   { file: 'activity', rowsFn: () => msFlowActivityRows(), label: 'K200 풋옵션 거래대금', unit: '억',
        pick: (r) => r.flow15007 ? msToEok(r.put_tv) : msToEok(r.kospi200_options?.put_trading_value_krw) },
    'act:put_vol':  { file: 'activity', label: 'K200 풋옵션 거래량', unit: '계약', pick: (r) => msFinite(r.kospi200_options?.put_volume) },
    'act:pc_vol':   { file: 'activity', label: '풋/콜 거래량 비율', unit: '', pick: (r) => msFinite(r.kospi200_options?.put_call_volume) },
    'act:pc_tv':    { file: 'activity', rowsFn: () => msFlowActivityRows(), label: '풋/콜 거래대금 비율', unit: '',
        pick: (r) => r.flow15007 ? msFinite(r.pc_tv) : msFinite(r.kospi200_options?.put_call_trading_value) },

    'lev:ratio':    { file: 'direction', label: '레버리지·인버스 ETF 거래대금 ÷ 코스피 현물 거래대금', unit: '%', pick: (r) => msFinite(r.levered_inverse_etf_tv_over_kospi_cash_tv_pct) },
    'lev:kospi_tv': { file: 'direction', label: '코스피 현물 거래대금', unit: '조', pick: (r) => msToJo(r.kospi_cash_tv_krw) },
};

// stock_letf_history_v1.jsonl carries every single-stock LETF ticker in one
// log (currently 000660 SK하이닉스, 005930 삼성전자), so the series has to
// filter to one ticker's rows rather than assume the file is already scoped.
// The last two are the modelled series -- signed 조원, not a share of
// anything -- so they always carry the estimate disclaimer in their own
// fin-note rather than relying on the reader to remember it from the title.
const MS_IMPLIED_REBALANCE_NOTE = '일일 리셋 공식 추정치이며 실제 ETF 주문·체결·가격영향이 아님';
// Each log row says how its underlying day return was checked. Only
// 'observed_krx' means the return was reproduced from two consecutive KRX
// closes. The other rows are not wrong -- they agree with the Naver candle, or
// have no previous-day KRX close to test against -- so they stay on the chart
// as published, and the footnote counts how many of the plotted days are
// confirmed. A row without the field (older log) is not counted either way.
const MS_RETURN_CHECK = { field: 'underlying_day_return_quality', ok: 'observed_krx' };
const msStockLetfSeries = (ticker, ko) => [
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} LETF 거래대금`, unit: '조', pick: (r) => msToJo(r.letf_trading_value_krw) },
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} 현물 거래대금`, unit: '조', pick: (r) => msToJo(r.spot_trading_value_krw) },
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} LETF / 현물 거래대금 비율`, unit: '%', pick: (r) => Number.isFinite(r.letf_turnover_ratio) ? r.letf_turnover_ratio * 100 : null },
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} LETF 합계 순자산 (AUM)`, unit: '조', pick: (r) => msAumToJo(r.letf_aum_sum_krw) },
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} 추정 리밸런싱 압력 (부호 포함)`, unit: '조',
        pick: (r) => msToJo(r.implied_rebalance_krw), note: MS_IMPLIED_REBALANCE_NOTE, check: MS_RETURN_CHECK },
    { file: 'stockLetf', filter: (r) => r.ticker === ticker, label: `${ko} 추정 압력 / 현물 당일 거래대금`, unit: '%',
        pick: (r) => msFinite(r.implied_ir_pct), note: MS_IMPLIED_REBALANCE_NOTE, check: MS_RETURN_CHECK },
];

const msDirSeries = (dir, ko) => [
    { file: 'direction', label: `${ko} · 거래대금`, unit: '조', pick: (r) => msToJo(r.by_direction?.[dir]?.trading_value_krw) },
    { file: 'direction', label: `${ko} · 코스피 거래대금 대비 비율`, unit: '%', pick: (r) => msFinite(r.by_direction?.[dir]?.share_of_kospi_tv_pct) },
];

// KRX 15007 콜/풋 분리 외국인 수급. options_total(공개 대시보드)을 콜·풋으로
// 배분 추정하지 않는다 -- 이 파일이 다루는 값은 인증된 15007 원자료뿐이다.
// quality가 'observed'라 주장해도 매수-매도가 순매수와 안 맞으면 신뢰하지
// 않는다: 태그를 믿는 게 아니라 산수를 다시 확인한다.
const MS_15007_EPS_KRW = 1;
const msFlowConsistent = (f) => !!f && [f.buy_krw, f.sell_krw, f.net_krw].every(Number.isFinite)
    && Math.abs((f.buy_krw - f.sell_krw) - f.net_krw) <= MS_15007_EPS_KRW;
const ms15007State = (p) => {
    if (!p || !p.foreign) return { ok: false, reason: '인증된 KRX 15007 필요' };
    if (p.quality !== 'observed') return { ok: false, reason: `데이터 상태: ${p.quality || 'missing'}` };
    if (!msFlowConsistent(p.foreign)) return { ok: false, reason: '매수−매도≠순매수 (quality 오류)' };
    return { ok: true };
};
const ms15007Sorted = (series) => [...(series || [])].sort((a, b) => String(a.date).localeCompare(String(b.date)));
// Only pairs where BOTH sides are a validated observation on the same date --
// a relative flow built from one real and one broken/missing side would read
// as a real number while actually being half guesswork.
const ms15007RelSeries = (callSeries, putSeries) => {
    const byDate = new Map(ms15007Sorted(putSeries).map((r) => [r.date, r]));
    return ms15007Sorted(callSeries)
        .map((c) => {
            const p = byDate.get(c.date);
            if (!(c.quality === 'observed' && msFlowConsistent(c.foreign))) return null;
            if (!(p && p.quality === 'observed' && msFlowConsistent(p.foreign))) return null;
            return { date: c.date, put_minus_call_krw: p.foreign.net_krw - c.foreign.net_krw,
                source: c.source && p.source && c.source === p.source ? c.source : `콜 ${c.source || '—'} · 풋 ${p.source || '—'}` };
        })
        .filter(Boolean);
};
const ms15007Series = (callSeries, putSeries) => [
    { rows: ms15007Sorted(callSeries), label: '외국인 콜 매도', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.sell_krw) : null },
    { rows: ms15007Sorted(callSeries), label: '외국인 콜 매수', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.buy_krw) : null },
    { rows: ms15007Sorted(callSeries), label: '외국인 콜 순매수', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.net_krw) : null },
    { rows: ms15007Sorted(putSeries), label: '외국인 풋 매도', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.sell_krw) : null },
    { rows: ms15007Sorted(putSeries), label: '외국인 풋 매수', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.buy_krw) : null },
    { rows: ms15007Sorted(putSeries), label: '외국인 풋 순매수', unit: '억',
        pick: (r) => (r.quality === 'observed' && msFlowConsistent(r.foreign)) ? msToEok(r.foreign.net_krw) : null },
    { rows: ms15007RelSeries(callSeries, putSeries), label: '풋 순매수 − 콜 순매수 (상대 흐름)', unit: '억',
        pick: (r) => msToEok(r.put_minus_call_krw),
        note: '당일 거래 흐름의 상대값이며 방향 예측·외국인 OI·신규 포지션·헤지 의도의 확정 판정이 아님' },
];

const msHistRows = (file) => (MS_HIST || {})[file] || [];
// Filtering has to happen before the last-N-trading-days window is cut, or
// "last 30 days" on a shared multi-ticker file would mean 30 rows of mixed
// tickers rather than 30 observations of the one being charted.
// Most series live in an append-only JSONL log (spec.file). The KRX 15007
// call/put series instead arrives embedded in the daily snapshot itself
// (products.options_call.series), so its spec carries the rows directly.
const msSpecRows = (spec) => {
    const rows = spec.rows || (spec.rowsFn && spec.rowsFn()) || msHistRows(spec.file);
    return spec.filter ? rows.filter(spec.filter) : rows;
};

const msHistPeriodBar = () => `
    <div class="ms-hist-period" role="group" aria-label="표시 기간">
        ${MS_HIST_PERIODS.map(([id, ko]) => `<button class="mm-tab ${id === MS_HIST_PERIOD ? 'on' : ''}" data-ms-hist-period="${id}">${finEsc(ko)}</button>`).join('')}
    </div>`;

// Four points still reads as a trend line to the eye, so the honest floor is
// five: below that the output is the count of days actually observed. Non-
// trading days are absent rows and stay absent -- the x-axis is observations,
// never a filled calendar.
const MS_HIST_MIN_OBS = 5;

const msHistChart = (spec) => {
    const all = msSpecRows(spec);
    const win = MS_HIST_PERIOD === 'all' ? all : all.slice(-Number(MS_HIST_PERIOD));
    const values = win.map(spec.pick);
    const usable = values.filter(Number.isFinite).length;
    if (usable < MS_HIST_MIN_OBS) {
        return `<div class="ms-hist-empty">
            <strong>히스토리 축적 중 · ${usable}/${MS_HIST_MIN_OBS} 거래일</strong>
            <p>${finEsc(spec.label)} — 현재 관측 ${usable}일. 일별 로그가 ${MS_HIST_MIN_OBS}거래일 이상 쌓이면 추이선이 자동으로 표시됩니다.
            없는 날짜를 채워 그리지 않습니다.</p>
        </div>
        ${spec.note ? `<p class="fin-note ms-warn">${finEsc(spec.note)}</p>` : ''}`;
    }
    const soft = win.filter((r) => r.quality && r.quality !== 'observed').length;
    const last = win[win.length - 1] || {};
    const checked = spec.check ? win.filter((r, i) => Number.isFinite(values[i]) && r[spec.check.field] != null) : [];
    const confirmed = spec.check ? checked.filter((r) => r[spec.check.field] === spec.check.ok).length : 0;
    const returnCheck = checked.length
        ? ` · 수익률 KRX 종가 재현 ${confirmed}/${checked.length}일${confirmed < checked.length ? ' (나머지는 대조 전, 값은 그대로 표시)' : ''}`
        : '';
    return `
        ${mmLineChart(win.map((r) => r.date), values, { unit: spec.unit, label: spec.label })}
        <p class="fin-note">${finEsc(spec.label)} · 관측 ${usable}거래일 (${finEsc(win[0].date || '')} ~ ${finEsc(last.date || '')}) ·
            출처 ${finEsc(last.source || '—')}${soft ? ` · <span class="ms-missing">추정·부분 관측 ${soft}일 포함</span>` : ' · 전 구간 실측'}${returnCheck}.
            휴장일은 채우지 않습니다.</p>
        ${spec.note ? `<p class="fin-note ms-warn">${finEsc(spec.note)}</p>` : ''}`;
};

// One window control per modal: the charts under it all read the same global,
// so repeating the buttons per chart would imply they can be set separately.
// The concentration history is appended once per scheduled run, so it carries
// rows for days the exchange was closed and, when the listing came back empty,
// rows of zeros still marked "observed" (2026-10-27..29: n_names 0, 0.0%).
// Drawn as-is, a Saturday is a point and an empty listing is a 0% crash. This
// keeps only rows that could be a trading day's real reading: not a weekend,
// not an empty universe, and not a copy of the row before it (a holiday run
// re-reads the previous close, so every field matches to the won). No calendar
// is needed, so a stale calendar file cannot hide a real day. The rows are
// left in the file; the count dropped is shown beside the chart.
const MS_CONC_FIELDS = ['conc_top2_samsung_hynix_pct', 'conc_top5_pct', 'conc_top10_pct', 'universe_mcap_krw'];
const msConcPoints = (pts) => {
    const kept = [];
    let prev = null;
    (pts || []).forEach((p) => {
        if (!p || !p.date) return;
        const dow = new Date(`${String(p.date).slice(0, 10)}T00:00:00Z`).getUTCDay();
        if (dow === 0 || dow === 6) return;
        if (!(Number(p.n_names) > 0) || !(Number(p.conc_top5_pct) > 0)) return;
        if (prev && MS_CONC_FIELDS.every((f) => p[f] === prev[f])) return;
        kept.push(p);
        prev = p;
    });
    return kept;
};

const msHistBlock = (specs) => {
    const list = specs.filter(Boolean);
    const drawable = list.some((s) => {
        const all = msSpecRows(s);
        const win = MS_HIST_PERIOD === 'all' ? all : all.slice(-Number(MS_HIST_PERIOD));
        return win.map(s.pick).filter(Number.isFinite).length >= MS_HIST_MIN_OBS;
    });
    return (drawable ? msHistPeriodBar() : '')
        + list.map((s, i) => (i ? `<h3 class="fin-sub">${finEsc(s.label)}</h3>` : '') + msHistChart(s)).join('');
};

const msMissing = (label) => `<span class="ms-missing">${finEsc(label || '데이터 없음')}</span>`;
const msNum = (v, d = 0) => Number.isFinite(v) ? v.toLocaleString('ko-KR', { maximumFractionDigits: d }) : '—';
const msJo = (v) => Number.isFinite(v) ? `${(v / 1e12).toFixed(2)}조` : '—';
// USD magnitudes. A null here means the issuer withheld a dated AUM or its
// daily target, which `null / 1e9` would have quietly rendered as $0.0B --
// the reading this panel exists to avoid.
const msUsdB = (v) => Number.isFinite(v) ? `$${(v / 1e9).toFixed(1)}B` : '미관측';
const msUsdM = (v) => Number.isFinite(v) ? `$${(v / 1e6).toFixed(0)}M` : '미관측';
// `letf_aum_quality`/product `aum_quality` distinguish KRX-reported net assets
// from a market-cap stand-in. Calling the MKTCAP fallback "실측" is exactly
// the overstatement this label exists to prevent.
const msAumProvenance = (q) => q === 'observed' ? '(순자산총액 관측)'
    : (q === 'proxy' || q === 'partial') ? '(시가총액 기반 순자산 프록시)' : '';
// A net-asset total of 0 is never a reading here. KRX returned 0 for the
// single-stock LETFs on several days while their trading value was in the
// hundreds of billions and the neighbouring days were trillions, so 0 is a
// blank source field. Showing it as "0.00조 (순자산총액 관측)" states a
// measurement nobody made; it is drawn as a gap and labelled as missing.
const msAumToJo = (v) => (Number.isFinite(v) && v > 0) ? v / 1e12 : null;
const msAumCell = (v, q) => (Number.isFinite(v) && v > 0)
    ? `${msJo(v)} <span class="ms-q">${finEsc(msAumProvenance(q))}</span>`
    : '— <span class="ms-q">(원천 누락)</span>';

// Levered ETF turnover as a share of the two markets combined, rather than as
// a multiple of cash alone. Safe to add the two: FDR's KOSPI listing (개별
// 종목) and its ETF/KR listing are disjoint sets -- verified, zero overlapping
// codes -- so no trade is counted twice. Still not "all trading": non-levered
// ETFs and KOSDAQ are in neither term.
const msLevShareOfCombined = (cs) => {
    const cash = cs && cs.kospi_cash_tv_krw;
    const lev = cs && cs.levered_inverse_tv_krw;
    if (!Number.isFinite(cash) || !Number.isFinite(lev) || cash + lev <= 0) return null;
    return lev / (cash + lev);
};
const msSignedJo = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${(v / 1e12).toFixed(2)}조` : '—';
const msEok = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${Math.round(v).toLocaleString('ko-KR')}억` : '—';
// msEok signs its output because it reports net flows. A balance is not a
// flow -- "+999,765억" of 예탁금 reads as an inflow of the entire deposit pool.
const msEokLevel = (v) => Number.isFinite(v) ? `${Math.round(v).toLocaleString('ko-KR')}억` : '—';
// KRW → 억 for option flows. A K200 option day is tens of 억, which the 조
// formatters above round to "-0.00조". Rounded before the sign is chosen so a
// −0.3억 day prints "0억", not "-0억".
const msKrwEok = (v) => {
    if (!Number.isFinite(v)) return '—';
    const r = Math.round(v / 1e8);
    return `${r > 0 ? '+' : ''}${r.toLocaleString('ko-KR')}억`;
};
const msKrwEokLevel = (v) => Number.isFinite(v) ? `${Math.round(v / 1e8).toLocaleString('ko-KR')}억` : '—';
const msShares = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${Math.round(v).toLocaleString('ko-KR')}` : '—';
const MS_LEVEL_CLASS = { '경계': 'ms-lv-3', '주의': 'ms-lv-2', '관찰': 'ms-lv-1', high: 'ms-lv-3', mid: 'ms-lv-2', watch: 'ms-lv-2', low: 'ms-lv-1', quiet: 'ms-lv-1' };

// Every summary box is a button that opens the table behind it. A card that
// shows a number but cannot be opened reads as data without an explanation.
const msCard = (title, value, sub, modalKey, cls) => `
    <button class="fin-card ms-card${modalKey ? ' ms-clickable' : ''}" ${modalKey ? `data-ms-modal="${finEsc(modalKey)}"` : 'disabled'}>
        <span class="fin-card-title">${finEsc(title)}</span>
        <span class="fin-card-value ${cls || ''}">${value}</span>
        ${sub ? `<p class="fin-card-plain">${sub}</p>` : ''}
        ${modalKey ? `<span class="ms-more">${/^(conc:|hist:|dir:|stock_letf:|letf_cat$|alert_letf$)/.test(String(modalKey)) ? '추이 보기' : '표 보기'} →</span>` : ''}
    </button>`;

// The three credit balances already have a same-date, per-series-scaled
// history view (the price-level chart's credit overlay) -- this opens that
// instead of a second chart, so 예탁금/신용융자/미수금 never end up compared
// on one shared numeric y-axis anywhere in the UI.
const msCreditCard = (title, value, sub) => `
    <button class="fin-card ms-card ms-clickable" data-ms-credit-open="1">
        <span class="fin-card-title">${finEsc(title)}</span>
        <span class="fin-card-value">${value}</span>
        ${sub ? `<p class="fin-card-plain">${sub}</p>` : ''}
        <span class="ms-more">추이 보기 →</span>
    </button>`;

const msTable = (head, rows) => `
    <div class="co-table-wrap">
        <table class="co-table">
            <thead><tr>${head.map((h) => `<th>${finEsc(h)}</th>`).join('')}</tr></thead>
            <tbody>${rows.map((r) => `<tr>${r.map((c, i) => `<td${i === 0 ? ' class="co-label"' : ''}>${c}</td>`).join('')}</tr>`).join('')}</tbody>
        </table>
    </div>`;

// Horizontal bars centred on zero: the Infomax-style read is "who bought at
// which price", and buying versus selling has to be legible at a glance.
const msDivergingBars = (rows, opts = {}) => {
    const all = rows.flatMap((r) => r.series.map((s) => s.value)).filter(Number.isFinite);
    const max = Math.max(...all.map(Math.abs), 1);
    return `
    <div class="ms-dist">
        ${rows.map((r) => `
            <div class="ms-dist-row${r.highlight ? ' on' : ''}">
                <span class="ms-dist-label">${finEsc(r.label)}${r.sub ? `<span>${finEsc(r.sub)}</span>` : ''}</span>
                <span class="ms-dist-bars">
                    ${r.series.map((sx) => {
                        const v = Number(sx.value);
                        const w = Number.isFinite(v) ? Math.abs(v) / max * 50 : 0;
                        const neg = v < 0;
                        return `<span class="ms-dist-track" title="${finEsc(sx.name)} ${msNum(v)}">
                            <span class="ms-dist-fill ms-${sx.key}${neg ? ' neg' : ''}"
                                  style="width:${w.toFixed(2)}%; ${neg ? 'right:50%' : 'left:50%'}"></span>
                        </span>`;
                    }).join('')}
                </span>
                <span class="ms-dist-val">${finEsc(r.valueText || '')}</span>
            </div>`).join('')}
        <div class="ms-dist-legend">
            ${(opts.legend || []).map((l) => `<span><i class="ms-sw ms-${l.key}"></i>${finEsc(l.name)}</span>`).join('')}
            <span class="ms-dist-zero">${finEsc(opts.zeroLabel || '가운데가 0 · 왼쪽 순매도 / 오른쪽 순매수')}</span>
        </div>
    </div>`;
};

// Bins are recomputed here rather than read from the snapshot because the
// shipped bins cover the whole 60-day window. Once the period can be narrowed,
// the bars have to be re-attributed over the same days the line is drawn from,
// or the profile would describe a window the chart is not showing.
const msBinDays = (pts, step) => {
    if (!pts.length) return [];
    const lo = Math.min(...pts.map((d) => d.close));
    const hi = Math.max(...pts.map((d) => d.close));
    const base = Math.floor(lo / step) * step;
    const map = new Map();
    pts.forEach((d) => {
        const b = Math.floor((d.close - base) / step);
        const cur = map.get(b) || { n_days: 0, retail: 0, foreign: 0, inst: 0, fh_sum: 0, fh_n: 0 };
        cur.n_days += 1;
        if (Number.isFinite(d._fh)) { cur.fh_sum += d._fh; cur.fh_n += 1; }
        cur.retail += d._retail || 0;
        cur.foreign += d._foreign || 0;
        cur.inst += d._inst || 0;
        map.set(b, cur);
    });
    return [...map.entries()].map(([b, v]) => ({
        price_lo: base + b * step, price_hi: base + (b + 1) * step, ...v,
        foreign_hold: v.fh_n ? v.fh_sum / v.fh_n : null,
    })).sort((a, b) => a.price_lo - b.price_lo).filter((r) => r.price_lo <= hi);
};

// Price-level distribution: the index path and the net-buying profile share one
// vertical price axis, so "where the index spent time" and "where each investor
// group actually bought" are read off the same rows. Two independent x scales
// overlay in one plot -- time for the line, net-buying value for the bars.
const MS_PLC_SERIES = [
    { key: 'retail', ko: '개인', cls: 'retail' },
    { key: 'foreign', ko: '외국인', cls: 'foreign' },
    { key: 'inst', ko: '기관', cls: 'inst' },
];

// Follows the cursor rather than snapping to a fixed offset from the chart,
// since the caller asked for the box to sit to the right of the pointer, not
// pinned above a data point the way the macro-tab tooltips are.
const msWirePlcHover = (host) => {
    host.querySelectorAll('.ms-plc-box').forEach((box) => {
        const tip = box.querySelector('.ms-plc-tip');
        if (!tip) return;
        let tips;
        try { tips = JSON.parse(box.dataset.msPlcTips || '[]'); } catch (_) { tips = []; }

        const place = (e) => {
            const margin = 12;
            let left = e.clientX + 16, top = e.clientY - 14;
            const tw = tip.offsetWidth, th = tip.offsetHeight;
            if (left + tw + margin > window.innerWidth) left = e.clientX - tw - 16;
            if (top + th + margin > window.innerHeight) top = window.innerHeight - th - margin;
            if (top < margin) top = margin;
            tip.style.left = `${left}px`;
            tip.style.top = `${top}px`;
        };

        box.querySelectorAll('[data-ms-tip-idx]').forEach((hit) => {
            const html = tips[Number(hit.dataset.msTipIdx)];
            if (!html) return;
            hit.addEventListener('mouseenter', (e) => { tip.innerHTML = html; tip.style.display = 'block'; place(e); });
            hit.addEventListener('mousemove', place);
            hit.addEventListener('mouseleave', () => { tip.style.display = 'none'; });
        });
    });
};

// Quarterly KOSPI 200 futures/options expiry (네 마녀의 날): 2nd Thursday of
// Mar/Jun/Sep/Dec, or the last trading day before it. Picked from the
// observed dates, so a holiday shifts it the way KRX does.
const msQuadWitching = (dates) => {
    const out = new Set();
    const months = new Set(dates.map((d) => d.slice(0, 7)).filter((ym) => [3, 6, 9, 12].includes(Number(ym.slice(5)))));
    months.forEach((ym) => {
        const first = new Date(`${ym}-01T00:00:00Z`);
        const thu = 1 + ((4 - first.getUTCDay() + 7) % 7) + 7;
        const t = `${ym}-${String(thu).padStart(2, '0')}`;
        const cand = dates.filter((d) => d.slice(0, 7) === ym && d <= t);
        if (cand.length && dates[dates.length - 1] >= t) out.add(cand[cand.length - 1]);
    });
    return out;
};

const msPriceLevelChart = (pts, rows, opts = {}) => {
    if (pts.length < 2 || !rows.length) return '';
    // opts.qwDates: another market's expiry calendar (Taiwan: TAIFEX third Wednesday), else KOSPI 200's.
    const qw = opts.qwDates ? new Set(opts.qwDates) : msQuadWitching(pts.map((d) => d.date));
    const qwLabel = opts.qwLabel || '네 마녀의 날';
    const NM = opts.names || { retail: '개인', foreign: '외국인', inst: '기관' };
    // Wide: the bars fan out horizontally from a centre axis, so width is what
    // separates 개인/외국인/기관 at a glance -- a narrow box collapses them.
    const W = 1180, H = 440, L = 70, R = 110, T = 30, B = 34;
    const show = opts.series || MS_PLC_SERIES;

    const lo = Math.min(...pts.map((d) => d.close), ...rows.map((b) => b.price_lo));
    const hi = Math.max(...pts.map((d) => d.close), ...rows.map((b) => b.price_hi));
    const padY = (hi - lo) * 0.04 || 1;
    const yLo = lo - padY, yHi = hi + padY;
    const sy = (v) => T + (1 - (v - yLo) / (yHi - yLo)) * (H - T - B);

    // Bars are centred so net selling reads left of the axis.
    const vals = rows.flatMap((b) => show.map((s) => Number(b[s.key]))).filter(Number.isFinite);
    const vMax = Math.max(...vals.map(Math.abs), 1);
    const cx = L + (W - L - R) / 2;
    const halfW = (W - L - R) / 2;
    const sbx = (v) => (v / vMax) * halfW * 0.92;

    const sx = (i) => L + (i / Math.max(pts.length - 1, 1)) * (W - L - R);
    let line = '', pen = false;
    pts.forEach((d, i) => { line += `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(d.close).toFixed(1)}`; pen = true; });

    // Credit rides the same date axis as the close line, so a deposit drain and
    // the index move it paid for line up vertically.
    //
    // Each series gets its OWN vertical range rather than a shared one. A shared
    // axis -- linear or log -- has to span 예탁금 ~127조 down to 미수금 ~1.9조,
    // and inside that span 신용융자 falling 38조 -> 27조 is a barely-tilted line,
    // even though a 29% drawdown in margin debt is the whole point of looking.
    // Normalising per series spends the full plot height on each one's own
    // move, so every slope is readable. The cost is that heights are no longer
    // comparable between lines -- which the legend and the note say outright,
    // and the hover still carries the real 조원 figures.
    const creditByDate = new Map((opts.credit || []).map((r) => [r.date, r]));
    const CREDIT_SERIES = opts.creditSeries || [
        { key: 'investor_deposit_eok', ko: '투자자 예탁금', cls: 'deposit' },
        { key: 'credit_loan_eok', ko: '신용융자', cls: 'credit' },
        { key: 'uncollected_eok', ko: '미수금', cls: 'uncollected' },
        // 반대매매 is two orders of magnitude below 미수금 and spikier than
        // any of the others -- it is only legible at all because each series
        // gets its own vertical range.
        { key: 'forced_sale_eok', ko: '반대매매', cls: 'forced' },
    ];
    const creditJo = (d, key) => {
        const row = creditByDate.get(d.date);
        const v = row && row[key];
        return Number.isFinite(v) && v > 0 ? v / 10000 : null;
    };
    // Everything here is carried in 조, but 반대매매 lives around 0.005~0.17조
    // and would print as "0.0조" for most of the window -- a real number
    // rendered as nothing. Below 0.5조 the label drops back to 억, its native
    // unit in the source.
    const joLabel = (v) => v < 0.5
        ? `${Math.round(v * 10000).toLocaleString('ko-KR')}억`
        : (v >= 10 ? v.toFixed(0) : v.toFixed(1)) + '조';
    const pctChgText = (st) => {
        const pc = st && st.first ? ((st.last - st.first) / st.first) * 100 : null;
        return pc === null ? null : { v: pc, text: `${pc >= 0 ? '+' : ''}${pc.toFixed(1)}%` };
    };
    // The ownership overlay: the observed foreign holding ratio. Institutions'
    // daily holdings are not published anywhere free, so they are not drawn.
    const OVER = [
        // s.raw: a series that is not an amount (Taiwan's short balance, in lots) -- read as is, own label.
        ...(opts.credit ? CREDIT_SERIES.map((s) => ({ ...s, group: '신용공여',
            get: s.raw ? (d) => { const v = (creditByDate.get(d.date) || {})[s.key]; return Number.isFinite(v) && v > 0 ? v : null; }
                : (d) => creditJo(d, s.key),
            lab: s.lab || joLabel, chg: pctChgText })) : []),
        ...(opts.hold ? [
            { key: 'foreign_hold', ko: '외국인 보유율', cls: 'fhold', group: '외국인 보유',
                get: (d) => (Number.isFinite(d._fh) ? d._fh : null),
                lab: (v) => `${v.toFixed(2)}%`,
                chg: (st) => (st ? { v: st.last - st.first, text: `${st.last - st.first >= 0 ? '+' : ''}${(st.last - st.first).toFixed(2)}%p` } : null) },
        ] : []),
    ];
    // Per-series span over the visible window, plus first/last for the legend.
    const creditStats = new Map(OVER.map((s) => {
        const seen = pts.map((d) => s.get(d)).filter((v) => v !== null);
        if (!seen.length) return [s.key, null];
        const lo2 = Math.min(...seen), hi2 = Math.max(...seen);
        const pad = (hi2 - lo2) * 0.12 || Math.abs(hi2) * 0.02 || 0.1;
        return [s.key, { lo: lo2 - pad, hi: hi2 + pad, first: seen[0], last: seen[seen.length - 1], min: lo2, max: hi2 }];
    }));
    const hasCredit = [...creditStats.values()].some((v) => v && v.hi > v.lo);
    const syC = (key, v) => {
        const st = creditStats.get(key);
        if (!st || st.hi === st.lo) return T + (H - T - B) / 2;
        return T + (1 - (v - st.lo) / (st.hi - st.lo)) * (H - T - B);
    };
    const creditPath = (s) => {
        const key = s.key;
        let d = '', p = false;
        pts.forEach((pt, i) => {
            const v = s.get(pt);
            if (v === null) { p = false; return; }
            d += `${p ? 'L' : 'M'}${sx(i).toFixed(1)},${syC(key, v).toFixed(1)}`;
            p = true;
        });
        return d;
    };
    const grid = Array.from({ length: 7 }, (_, i) => yLo + (yHi - yLo) * (i / 6));
    const fmt = opts.fmtX || msEok;

    // One tooltip box, precomputed per date so hover just swaps innerHTML --
    // no client-side re-formatting of krw/조/억 needed. 비중 is each group's
    // share of that day's total absolute flow, not a share of trading value
    // (which this chart doesn't carry), so it answers "who moved today" even
    // when the day's net is small.
    const flowRow = (label, v, pct) => `<span>${finEsc(label)}</span>
        <span class="${!Number.isFinite(v) || v === 0 ? '' : v > 0 ? 'fin-up' : 'fin-down'}">
            ${fmt(v)}${pct === null ? '' : ` <i>(${pct}%)</i>`}</span>`;
    const tipHtml = pts.map((d) => {
        const r = d._retail, f = d._foreign, ins = d._inst;
        const absSum = [r, f, ins].filter(Number.isFinite).reduce((s, v) => s + Math.abs(v), 0);
        const pct = (v) => (Number.isFinite(v) && absSum > 0) ? Math.round(Math.abs(v) / absSum * 100) : null;
        const overGroups = hasCredit ? [...new Set(OVER.map((s) => s.group))].map((g) => {
            const cells = OVER.filter((s) => s.group === g).map((s) => {
                const v = s.get(d);
                return v === null ? '' : `<span>${finEsc(s.ko)}</span><span>${s.lab(v)}</span>`;
            }).join('');
            return cells ? `<div class="ms-plc-tip-h">${finEsc(g)}</div><div class="ms-plc-tip-row">${cells}</div>` : '';
        }).join('') : '';
        return `<div class="ms-plc-tip-date">${finEsc(d.date)}${qw.has(d.date) ? ` · <b class="ms-cta-hot">${finEsc(qwLabel)}</b>` : ''}</div>
            <div class="ms-plc-tip-price">주가 ${msNum(d.close)}</div>
            <div class="ms-plc-tip-row">
                ${flowRow(NM.retail, r, pct(r))}
                ${flowRow(NM.foreign, f, pct(f))}
                ${flowRow(NM.inst, ins, pct(ins))}
            </div>
            ${overGroups}`;
    });

    return `
    <div class="ms-plc-box" data-ms-plc-tips='${finEsc(JSON.stringify(tipHtml))}'>
        <div class="ms-plc-tip"></div>
        <svg class="ms-plc" viewBox="0 0 ${W} ${H}" role="img"
             aria-label="${finEsc(opts.label || '가격대별 순매수 분포')}">
            ${grid.map((g) => `
                <line x1="${L}" y1="${sy(g).toFixed(1)}" x2="${W - R}" y2="${sy(g).toFixed(1)}" class="mm-grid"/>
                <text x="${L - 8}" y="${(sy(g) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${msNum(Math.round(g))}</text>`).join('')}
            ${[-1, -0.5, 0, 0.5, 1].map((t) => `
                <text x="${(cx + t * halfW * 0.92).toFixed(1)}" y="${H - 10}" class="mm-tick" text-anchor="middle">${fmt(t * vMax)}</text>`).join('')}
            ${rows.map((b, bi) => {
                const y0 = sy(b.price_hi), y1 = sy(b.price_lo);
                const band = Math.abs(y1 - y0);
                const h = Math.max(band / show.length - 1.5, 1.5);
                // rows here is msLevelsCompute's `bins` array, index-aligned with
                // the `rows` (label/series-shaped) array the modal reads --
                // "band:i" is only meaningful within one render, which is all
                // a click needs since it fires before the next repaint.
                const bandHit = opts.clickable === false ? '' : `<rect class="ms-plc-band-hit" data-ms-modal="band:${bi}"
                        x="${L}" y="${Math.min(y0, y1).toFixed(1)}" width="${(W - L - R).toFixed(1)}" height="${band.toFixed(1)}"/>`;
                return bandHit + show.map((s, si) => {
                    const v = Number(b[s.key]);
                    if (!Number.isFinite(v) || v === 0) return '';
                    const w = Math.abs(sbx(v));
                    const y = Math.min(y0, y1) + si * (band / show.length) + 0.75;
                    return `<rect class="ms-plc-bar ms-plc-${s.cls}${v < 0 ? ' neg' : ''}"
                        x="${(v < 0 ? cx - w : cx).toFixed(1)}" y="${y.toFixed(1)}"
                        width="${w.toFixed(1)}" height="${h.toFixed(1)}"><title>${
                        msNum(b.price_lo)}~${msNum(b.price_hi)} · ${s.ko} ${fmt(v)} · ${b.n_days}일</title></rect>`;
                }).join('');
            }).join('')}
            ${pts.map((d, i) => {
                if (!qw.has(d.date)) return '';
                const w = Math.max((W - L - R) / pts.length, 6);
                return `<rect class="ms-plc-qw" x="${(sx(i) - w / 2).toFixed(1)}" y="${T}" width="${w.toFixed(1)}" height="${(H - T - B).toFixed(1)}"/>
                    <text class="ms-plc-qw-tag" x="${sx(i).toFixed(1)}" y="${T - 4}" text-anchor="middle">${finEsc(d.date.slice(5))} 만기</text>`;
            }).join('')}
            <line x1="${cx.toFixed(1)}" y1="${T}" x2="${cx.toFixed(1)}" y2="${H - B}" class="mm-zero"/>
            <path d="${line}" class="ms-plc-line"/>
            ${hasCredit ? OVER.map((s) => `<path d="${creditPath(s)}" class="ms-plc-cr ms-plc-cr-${s.cls}"/>`).join('') : ''}
            ${hasCredit ? (() => {
                // Each line ends at its own value, so the label goes at the line
                // end rather than on a shared axis that no longer exists. With
                // both overlays on, several lines can end at nearly the same
                // height; labels are pushed apart (keeping their order) so none
                // prints over another.
                const labs = OVER.map((s) => {
                    const st = creditStats.get(s.key);
                    return st ? { s, st, y: syC(s.key, st.last) + 3.5 } : null;
                }).filter(Boolean).sort((a, b) => a.y - b.y);
                for (let i = 1; i < labs.length; i++) labs[i].y = Math.max(labs[i].y, labs[i - 1].y + 11);
                const over = labs.length ? labs[labs.length - 1].y - (H - B) : 0;
                if (over > 0) labs.forEach((l) => { l.y -= over; });
                return labs.map(({ s, st, y }) => `<text x="${W - R + 8}" y="${y.toFixed(1)}"
                    class="mm-tick ms-plc-cr-lab ms-plc-cr-${s.cls}">${s.lab(st.last)}</text>`).join('');
            })() : ''}
            ${pts.map((d, i) => `<rect x="${(sx(i) - (W - L - R) / pts.length / 2).toFixed(1)}" y="${T}"
                width="${((W - L - R) / pts.length).toFixed(1)}" height="${(H - T - B).toFixed(1)}" class="ms-plc-hit" data-ms-tip-idx="${i}"><title>${
                finEsc(d.date)} · ${finEsc(opts.lineName || '종가')} ${msNum(d.close)} · ${NM.retail} ${fmt(d._retail)} · ${NM.foreign} ${
                fmt(d._foreign)} · ${NM.inst} ${fmt(d._inst)}${hasCredit ? OVER.map((s) => {
                    const v = s.get(d);
                    return v === null ? '' : ` · ${s.ko} ${s.lab(v)}`;
                }).join('') : ''}</title></rect>`).join('')}
            <text x="${L - 8}" y="${T - 12}" class="mm-tick" text-anchor="end">${finEsc(opts.yLabel || '(pt)')}</text>
            <text x="${W - R + 8}" y="${(H - B).toFixed(1)}" class="mm-tick">${finEsc(opts.xLabel || '순매수')}</text>
        </svg>
        <p class="mm-legend-note">
            ${qw.size ? `<i class="ms-plc-sw-qw"></i>${finEsc(opts.qwLegend || '네 마녀의 날 (분기 동시만기)')}` : ''}
            <i class="ms-plc-sw-line"></i>${finEsc(opts.lineName || '코스피 종가')}
            ${show.map((s) => `<i class="ms-plc-sw ms-plc-${s.cls}"></i>${finEsc(s.ko)}`).join('')}
        </p>
        ${hasCredit ? `<p class="mm-legend-note ms-plc-cr-legend">
            ${OVER.map((s) => {
                const st = creditStats.get(s.key);
                if (!st) return '';
                const c = s.chg(st);
                const cls = c === null ? '' : (c.v >= 0 ? 'fin-up' : 'fin-down');
                return `<span class="ms-plc-cr-item"><i class="ms-plc-sw-cr ms-plc-cr-${s.cls}"></i>${finEsc(s.ko)}
                    ${s.lab(st.first)} → ${s.lab(st.last)}
                    ${c === null ? '' : `<b class="${cls}">${c.text}</b>`}</span>`;
            }).join('')}
        </p>` : ''}
    </div>`;
};

// --- ① 수급 꼬임 -------------------------------------------------------------
// distortion_squeeze is documented as the top-level block, but the shipped
// snapshot has not produced it yet -- the same numbers live at the document's
// root instead (concentration, market_letf_derivatives_ratios,
// global_leverage_stack, stocks[]). DISTORTION_SQUEEZE.md names this fallback
// explicitly, so this reads the root fields rather than waiting on a key that
// may never land under that exact name.
const msTangle = (D) => {
    const m = D.micro || {};
    const conc = m.concentration || (D.conc || {}).latest || {};
    const stocks = Array.isArray(m.stocks) ? m.stocks : [];
    const sel = stocks.find((x) => x.ticker === MS_STOCK) || stocks[0] || null;
    const ratios = m.market_letf_derivatives_ratios || {};
    const stack = m.global_leverage_stack || {};
    const fvr = m.foreign_vs_retail || {};
    const dc = msCredit(D);
    const byDir = ratios.by_direction || {};
    const bands = m.ir_bands || {};
    const cs = m.letf_category_share || {};
    const ssCat = (cs.by_category || {}).single_stock || null;

    // Stress-sorted: the row worth looking at first is the one with the
    // biggest 10%-down impact, not the biggest name.
    const ranked = [...stocks].sort((a, b) =>
        (b.scenarios?.r_minus_10pct?.ir_pct ?? -1) - (a.scenarios?.r_minus_10pct?.ir_pct ?? -1));

    const bandCls = { low: 'ms-lv-1', mid: 'ms-lv-2', watch: 'ms-lv-2', high: 'ms-lv-3' };

    return `
    <section class="fin-block fin-block-wide">
        <h2>A · 코스피 집중도</h2>
        <p class="fin-lead">지수가 몇 종목에 얼마나 매달려 있는지입니다. 높을수록 그 종목의 사정이 곧 시장의 사정이 됩니다.</p>
        <div class="fin-cards">
            ${msCard('상위 2', Number.isFinite(conc.conc_top2_samsung_hynix_pct) ? conc.conc_top2_samsung_hynix_pct.toFixed(1) + '%' : '—',
                `상위 2종목 합계 · 전체 ${msNum((D.conc || {}).latest?.n_names)}종목 기준`, 'conc:top2')}
            ${msCard('상위 5', Number.isFinite(conc.conc_top5_pct) ? conc.conc_top5_pct.toFixed(1) + '%' : '—',
                `상위 5종목 합계 · 전체 ${msNum((D.conc || {}).latest?.n_names)}종목 기준`, 'conc:top5')}
            ${msCard('상위 10', Number.isFinite(conc.conc_top10_pct) ? conc.conc_top10_pct.toFixed(1) + '%' : '—',
                `상위 10종목 합계 · 전체 ${msNum((D.conc || {}).latest?.n_names)}종목 기준`, 'conc:top10')}
        </div>
    </section>

    <section class="fin-block fin-block-wide">
        <h2>B · 시장 전체</h2>
        <p class="fin-lead">
            같은 분자(<strong>레버리지·인버스 ETF 거래대금</strong>)를 두 가지 분모로 나눠 나란히 둡니다.
            왼쪽은 코스피 현물만 분모로 둔 <em>배율</em>이라 100%를 넘을 수도 있고, 오른쪽은 둘을 합친
            <em>몫</em>이라 100%를 넘지 않습니다. 일반(비레버리지) ETF는 어느 쪽 분자에도 들어가지 않습니다.
        </p>
        <div class="fin-cards">
            ${msCard('레버·인버스 ETF ÷ 코스피 현물', Number.isFinite(ratios.levered_inverse_etf_tv_over_kospi_cash_tv_pct) ? ratios.levered_inverse_etf_tv_over_kospi_cash_tv_pct.toFixed(1) + '%' : '—',
                `정방향 ${msJo(ratios.long_tv_jo * 1e12)} · 인버스 ${msJo(ratios.inverse_tv_jo * 1e12)}`, 'letf_cat')}
            ${msCard('레버·인버스 ETF ÷ (코스피 현물 + 레버·인버스 ETF)', finPct(msLevShareOfCombined(cs), 1),
                Number.isFinite(cs.kospi_cash_tv_jo) && Number.isFinite(cs.levered_inverse_tv_jo)
                    ? `분모 ${(cs.kospi_cash_tv_jo + cs.levered_inverse_tv_jo).toFixed(2)}조 (현물 ${cs.kospi_cash_tv_jo.toFixed(2)}조 + 레버 ${cs.levered_inverse_tv_jo.toFixed(2)}조)`
                    : '', 'letf_cat')}
            ${ssCat ? msCard('그중 단일종목 (삼전·하닉)', msJo(ssCat.trading_value_krw),
                `레버·인버스 내 ${(ssCat.share_of_lev_tv_pct ?? 0).toFixed(1)}% · 코스피 현물 대비 ${(ssCat.share_of_kospi_tv_pct ?? 0).toFixed(2)}% · 상품 ${msNum(ssCat.n_products)}종`,
                'letf_cat') : ''}
        </div>
        <p class="fin-note">
            25%대로 보이는 값은 대부분 <strong>지수</strong> 레버리지(KODEX 레버리지·인버스 등)입니다.
            PDF/논문이 말하는 “AI 챔피언의 LETF 회전율”은 위 <strong>단일종목</strong> 카드 쪽입니다 —
            두 숫자를 같은 것으로 읽지 마세요.
        </p>
        <p class="fin-note">
            quality ${finEsc(ratios.quality || '—')} · 관측일 ${finEsc(m.as_of || '—')} · 출처 ${finEsc(ratios.source || '—')}.
            ${msHistRows('direction').length < MS_HIST_MIN_OBS ? '일별 이력이 쌓이는 중입니다 — 카드를 열면 관측일수가 표시되고, ' + MS_HIST_MIN_OBS + '거래일 이상 쌓이면 추이선이 나타납니다.' : '카드를 열면 일별 추이가 표시됩니다.'}
        </p>
    </section>

    <section class="fin-block fin-block-wide">
        <h2>C · 방향별 레버리지 상품</h2>
        <p class="fin-lead">인버스 안에서도 <strong>-2배</strong>는 따로 셉니다. 되사고 되파는 압력이 방향에 따라 다르게 쌓입니다.</p>
        ${Object.keys(byDir).length ? `
        <div class="fin-cards">
            ${[['long', '정방향 레버리지 (Long)'], ['inverse', '인버스 (-1X)'], ['inverse_2x', '인버스 (-2X)'], ['gobus_inverse_2x', '지수 인버스 (-2X)']].map(([k, ko]) => {
                const b = byDir[k]; if (!b) return '';
                return msCard(ko, msJo(b.trading_value_krw), `상품 ${msNum(b.n_products)}종 · 코스피 거래대금의 ${(b.share_of_kospi_tv_pct ?? 0).toFixed(1)}%`, `dir:${k}`);
            }).join('')}
        </div>` : `<p class="fin-note">${msMissing('라이브 재빌드 후 표시')}</p>`}
        <p class="fin-note">
            quality ${finEsc(ratios.quality || '—')} · 관측일 ${finEsc(m.as_of || '—')} · 출처 ${finEsc(ratios.source || '—')}.
            ${msHistRows('direction').length < MS_HIST_MIN_OBS ? '일별 이력이 쌓이는 중입니다 — 카드를 열면 관측일수가 표시되고, ' + MS_HIST_MIN_OBS + '거래일 이상 쌓이면 추이선이 나타납니다.' : '카드를 열면 일별 추이가 표시됩니다.'}
        </p>
        ${stack.global_stack_usd ? `
        <p class="fin-note">
            해외 레버 스택(규모 비교용, 국내 회전율에 합산하지 않음): KR ${msUsdB(stack.kr_single_stock_letf_notional_usd)} ·
            HK ${msUsdB(stack.hk_swap_letf_notional_usd)} · US ${msUsdB(stack.us_levered_etf_notional_usd)} ·
            crypto ${msUsdM(stack.crypto_perp_oi_notional_usd)}. ${finEsc(stack.hedge_channel_ko || '')}
        </p>
        ${(stack.global_stack_unobserved_venues || []).length ? `<p class="fin-note ms-warn">
            ${finEsc((stack.global_stack_unobserved_venues || []).join(' · ').toUpperCase())} 노셔널은 이 관측일에 비어 있어 합계에서 빠졌습니다 —
            규모가 줄어든 것이 아니라 <strong>관측되지 않은 것</strong>입니다. 합계를 전일과 비교하지 마세요.
        </p>` : ''}` : ''}
    </section>

    <section class="fin-block fin-block-wide">
        <h2>D · 종목 스트레스</h2>
        <button class="mm-view-btn" data-ms-tab="overseas">삼성전자·하이닉스 해외 LETF 보기</button>
        <p class="fin-lead">
            2배 ETF 1좌는 기초자산 2좌만큼의 노출을 만듭니다. IR(Implied Rebalancing)은 그 노출을 되사고 되팔 때
            <strong>현물 당일 거래대금</strong> 대비 얼마나 큰 조정 노출이 되는지를 가정으로 표시합니다. 실제 리밸런싱 체결이나 가격 영향은 이 데이터만으로 확인할 수 없습니다.
        </p>
        <p class="fin-note">
            앞의 두 열은 <strong>분모의 정의가 같습니다</strong> — 둘 다 “해당 관측일의 한국 현물 거래대금”으로 나눈 값이라
            크기를 견줄 수 있습니다. 다만 <strong>같은 날이 아닙니다</strong>: 해외 수집은 국내 배치보다 보통 한 거래일 앞선 날짜까지만
            확정돼서, 홍콩 열에는 그 열의 관측일이 함께 표시됩니다. 날짜가 다르면 서로 다른 날의 거래대금으로 나눈 값입니다.
            그리고 <strong>더하지는 마세요.</strong> 국내 상품은 주문이 KRX에 직접 들어가지만, 홍콩 CSOP는 스왑이라 상대방(증권사)이
            자기 헤지를 하면서 <em>간접적으로</em> 현물에 닿습니다. 성격이 다른 압력입니다.
            −5%·−10% 가정 조정은 <strong>국내 상품만</strong> 계산에 넣습니다 — 홍콩 상품은 운용사가 당일 목표 배율을 공개하지 않아
            조정 물량을 계산할 수 없습니다 (가변 배율, 2026-08-03~).
        </p>
        ${stocks.length ? msTable(
            ['종목', '국내 LETF/현물 당일 거래대금', '홍콩 LETF/현물 당일 거래대금', '거래활동 밴드', '인버스 거래대금 비중', '−5% 가정 조정', '−10% 가정 조정', '밴드', ''],
            ranked.map((st) => {
                const t = st.flow_tangle || {};
                const s10 = st.scenarios?.r_minus_10pct, s5 = st.scenarios?.r_minus_5pct;
                // Same denominator as the domestic column -- the day's Korean
                // cash turnover -- which is the only reason these two can sit
                // side by side. They are still not added together: the CSOP
                // funds are swaps, so their pressure reaches KRX through a
                // counterparty's hedge rather than through the order book.
                const ext = st.external_vs_spot || {};
                const hkRatio = ext.hk_tv_over_kr_cash_tv;
                return [
                    `${finEsc(st.name)} <span class="co-hint">${finEsc(st.ticker)}</span>`,
                    finPct(st.letf_turnover_ratio),
                    Number.isFinite(hkRatio)
                        ? `${finPct(hkRatio)} <span class="co-hint">${finEsc((ext.hk_tv_tickers || []).join(' · '))}${
                            // Always shown, never only on mismatch: the day is
                            // what tells the reader whether the two columns
                            // share a denominator, and they usually do not.
                            ext.hk_tv_as_of ? ` · ${finEsc(ext.hk_tv_as_of)}${
                                ext.hk_tv_as_of !== m.as_of ? ` <b>(국내 ${finEsc(m.as_of || '—')})</b>` : ''}` : ''}</span>`
                        : '—',
                    `<span class="ms-badge ${bandCls[t.wag_the_dog_band] || ''}">${finEsc(t.wag_the_dog_band || '—')}</span>`,
                    finPct(t.inverse_tv_share),
                    Number.isFinite(s5?.ir_pct) ? s5.ir_pct.toFixed(1) + '%' : '—',
                    Number.isFinite(s10?.ir_pct) ? `<span class="ms-badge ${bandCls[s10.band] || ''}">${s10.ir_pct.toFixed(1)}%</span>` : '—',
                    `<span class="ms-badge ${bandCls[t.realized_band] || ''}">${finEsc(t.realized_band || '—')}</span>`,
                    `<button class="mm-view-btn" data-ms-stock="${finEsc(st.ticker)}" data-ms-modal="letf_products">상품별</button>`
                    // Every stock in this table routes to the same generic
                    // trend view, Hynix included. Its separate bucket-alert
                    // engine (win-rate by ratio band) still exists but only
                    // via the alert card in the US→KR tab -- routing the D
                    // row there too meant "추이" opened a different snapshot
                    // date than the rest of this table without saying so.
                    + (Number.isFinite(st.letf_turnover_ratio)
                        ? ` <button class="mm-view-btn" data-ms-modal="stock_letf:${finEsc(st.ticker)}">추이</button>`
                        : ''),
                ];
            })) : `<p class="fin-note">${msMissing('종목 스트레스 데이터 없음')}</p>`}
        <p class="fin-note">IR 밴드: 가정된 조정 노출 ÷ 현물 당일 거래대금입니다 (watch ≥ ${bands.watch_lt_pct ?? 10}% · low &lt; ${bands.low_lt_pct ?? 3}%). NAV는 공개 스냅샷에 없어 표시하지 않습니다 — 거래대금은 실측이며, 순자산(AUM)은 KRX 실측 또는 시가총액 기반 프록시입니다 (상품별 표에서 구분).</p>
    </section>

    <section class="fin-block fin-block-wide">
        <h2>E · 해석 힌트</h2>
        <ul class="fin-list">
            <li>거래활동 밴드가 높음 → LETF 거래대금이 현물 당일 거래대금과 비교해 큰 날이라는 관측값입니다. 실제 가격 영향은 별도 체결 자료로 검증해야 합니다.</li>
            <li>−10% 가정 조정 ≥ ${bands.watch_lt_pct ?? 10}% → 해당 가격 충격 가정에서 계산된 조정 노출이 현물 당일 거래대금 대비 큰 값입니다.</li>
            <li>인버스 비중은 당일 LETF 거래대금 중 인버스 상품의 비중입니다. 투자자 보유 포지션·숏커버·실제 리밸런싱 방향을 뜻하지 않습니다.</li>
        </ul>
        <p class="fin-note">${finEsc((m.broker_leverage_disclosure || {}).note_ko || '증권사 고객 레버리지 공시가 아닙니다. 공개 LETF AUM·거래대금 기반 프록시입니다.')}</p>
    </section>`;
};


// Overseas metrics are calculated by the collector, never by this renderer.
const MS_OVERSEAS_GROUPS = [
    ['hynix', 'SK하이닉스 · 한국 보통주', (p) => p.scope === 'kr_single_stock' && p.underlying_ticker === '000660'],
    ['samsung', '삼성전자 · 한국 보통주', (p) => p.scope === 'kr_single_stock' && p.underlying_ticker === '005930'],
    ['adr', 'SK하이닉스 · 미국 ADR', (p) => p.scope === 'kr_adr_single_stock'],
    ['global', '한국 바스켓·미국 지수·업종 비교', (p) => ['kr_basket', 'global_index', 'global_sector'].includes(p.scope)],
];
const MS_OVERSEAS_STRUCTURES = { swap: '스왑', futures: '선물', physical_margin: '현물·차입', derivatives_and_collateral: '파생·담보', mixed: '혼합' };
const msOverseas = (D) => {
    const board = D.overseas;
    if (!board?.products?.length) return '<section class="fin-block"><h2>해외 LETF</h2><p>해외 수집 자료를 아직 받지 못했습니다.</p></section>';
    const group = MS_OVERSEAS_GROUPS.find((g) => g[0] === MS_OVERSEAS_GROUP) || MS_OVERSEAS_GROUPS[0];
    const products = board.products.filter(group[2]);
    const p = products.find((x) => x.product_id === MS_OVERSEAS_PRODUCT) || products[0];
    if (!p) return '<p>선택한 대상의 상품이 없습니다.</p>';
    const latest = p.latest || {}, aum = p.latest_aum, cap = p.capital_structure;
    const usd = (v) => Number.isFinite(v) ? `$${msNum(v / 1e6, 2)}M` : '—';
    const leverage = (x) => Number.isFinite(x.latest?.leverage) ? `${x.latest.leverage > 0 ? '+' : ''}${x.latest.leverage}배`
        : Number.isFinite(x.leverage_ceiling) ? `최대 ${x.leverage_ceiling}배 · 실제 목표 미공개` : '목표 미확인';
    const label = (x) => x.listings.map((l) => l.ticker).join(' / ');
    const rows = msHistRows('overseas').filter((r) => r.product_id === p.product_id);
    const specs = [
        ['거래대금 프록시 · 확보분', 'USD M', (r) => Number.isFinite(r.covered_trading_value_usd) ? r.covered_trading_value_usd / 1e6 : null,
            '동일 거래일 종가 × 거래량. 확보한 거래통화의 합계이며 거래소 실측 거래대금과 다릅니다.'],
        [`거래량 · ${latest.primary_listing_id || p.listings[0]?.ticker || ''}`, '좌', (r) => msFinite(r.primary_volume)],
        ['순자산 (AUM)', 'USD M', (r) => Number.isFinite(r.aum_usd) ? r.aum_usd / 1e6 : null, '기준일이 있는 운용사 AUM만 사용합니다.'],
        ['LETF / 한국 현물 거래대금', '%', (r) => Number.isFinite(r.etf_to_kr_cash_tv_ratio) ? r.etf_to_kr_cash_tv_ratio * 100 : null,
            '같은 날짜의 해당 한국 보통주 현물 거래대금이 분모입니다. ADR·바스켓에는 적용하지 않습니다.'],
        ['추정 리밸런싱', 'USD M', (r) => Number.isFinite(r.implied_rebalance_usd) ? r.implied_rebalance_usd / 1e6 : null,
            '양수=매수 방향, 음수=매도 방향. 전일 AUM·실제 목표·동일 자산/통화 수익률이 있어야 계산하는 일일 리셋 추정치입니다. 실제 주문·체결이 아닙니다.'],
    ].map(([label, unit, pick, note]) => ({ rows, label, unit, pick, note }));
    const typeNames = { equity: '주식', futures: '선물', swap: '스왑', options: '옵션', cash_collateral: '현금·담보', fund: '펀드' };
    const composition = (p.composition || []).filter((c) => Number.isFinite(c.signed_weight_pct));
    const bars = (items, unit, zeroLabel) => msDivergingBars(items.map(([label, value]) => ({ label,
        series: [{ name: label, key: 'foreign', value }], valueText: `${msNum(value, 2)}${unit}` })), { zeroLabel });
    return `<section class="fin-block fin-block-wide" data-ms-overseas="1">
        <style>
            [data-ms-overseas] .mm-tabs { flex-wrap:wrap; }
            [data-ms-overseas] label { display:grid; gap:6px; max-width:100%; }
            [data-ms-overseas] select { max-width:100%; min-width:0; background:var(--bg-secondary); color:var(--text-primary); padding:8px; }
            [data-ms-overseas] .ms-dist-row { grid-template-columns:minmax(70px,1fr) minmax(50px,2fr) minmax(85px,auto); gap:8px; }
            [data-ms-overseas] .ms-dist-val { display:block; font-size:12px; }
        </style>
        <h2>해외 LETF · 거래와 상품 구성</h2>
        <div class="mm-tabs">
            <label>비교 대상 <select data-ms-overseas-group>${MS_OVERSEAS_GROUPS.map(([id, text]) => `<option value="${id}" ${id === group[0] ? 'selected' : ''}>${finEsc(text)}</option>`).join('')}</select></label>
            <label>상품 상세 <select data-ms-overseas-product>${products.map((x) => `<option value="${finEsc(x.product_id)}" ${x === p ? 'selected' : ''}>${finEsc(label(x))}</option>`).join('')}</select></label>
        </div>
        <p class="fin-note">선별 ${board.products.length}종 · 수집 ${finEsc(board.pipeline?.last_attempt_at || board.generated_at || '—')} ·
            ${finEsc(({ok:'정상', partial:'일부 자료 미확보', failed:'수집 실패 · 이전 정상 자료 표시'})[board.pipeline?.status] || '상태 미확인')} · 상품별 관측일을 확인하세요.</p>
        ${msTable(['상품 / 거래통화', '관측일', '목표', '구조', '거래대금 프록시 (USD)', '동일 대상 확보분 비중', '거래통화 확보'], products.map((x) => {
            const l = x.latest || {};
            return [finEsc(label(x)), finEsc(l.date || '—') + (x.stale ? ' · 지연' : ''), finEsc(leverage(x)),
                finEsc(MS_OVERSEAS_STRUCTURES[x.structure] || x.structure), usd(l.covered_trading_value_usd),
                Number.isFinite(l.covered_turnover_share_pct) ? `${msNum(l.covered_turnover_share_pct, 2)}%` : '—',
                `${l.valued_listing_count ?? l.observed_listing_count ?? 0}/${l.expected_listing_count ?? x.listings.length}`];
        }))}
        <p class="fin-note">비중의 분모는 같은 날짜·같은 기준자산의 선별 상품 확보분입니다. 세계 시장점유율이나 투자자 포지션이 아닙니다. 서로 다른 지수·ADR·보통주는 분모를 합치지 않습니다.</p>
        ${bars(products.filter((x) => Number.isFinite(x.latest?.covered_trading_value_usd)).map((x) => [x.listings[0].ticker, x.latest.covered_trading_value_usd / 1e6]), 'M USD', '거래대금 프록시 · 상품별 위 표의 관측일')}
        <h3>${finEsc(p.name)}</h3>
        <p class="fin-note">${finEsc(leverage(p))} · 구조 ${finEsc(MS_OVERSEAS_STRUCTURES[p.structure] || p.structure)} (${finEsc(p.structure_as_of || p.verified_on || '—')}) ·
            AUM ${aum ? `${msNum(aum.aum_native, 2)} ${finEsc(aum.currency)} (${finEsc(aum.date)})` : '미공개/미확보'}</p>
        ${msTable(['거래소', '거래통화', '통화별 거래량 (좌)', '상장 상태'], p.listings.map((l) => [finEsc(l.venue), finEsc(`${l.ticker} · ${l.currency}`),
            msNum(latest.volume_by_listing?.find((v) => v.listing_id === l.listing_id)?.volume),
            finEsc(l.last_trade_date ? `최종 거래 ${l.last_trade_date}` : l.status || '등록 상장')]))}
        <h3>상품 내부 구성 · NAV 대비 부호 있는 노출</h3>
        <p class="fin-note">${finEsc(p.holdings_as_of || '비중 기준일 미확보')} · 100% 초과·음수를 그대로 표시합니다. 투자 가능 수단과 실제 보유 비중은 다릅니다.</p>
        ${composition.length ? bars(composition.map((c) => [typeNames[c.holding_type] || c.holding_type, c.signed_weight_pct]), '%', '왼쪽 음수 / 오른쪽 양수 · 합계를 100%로 바꾸지 않음') : '<p>공식 상세 비중 미확보 · 확인된 상품 구조만 표시합니다.</p>'}
        ${(p.composition || []).filter((c) => !Number.isFinite(c.signed_weight_pct)).map((c) => `<p class="fin-note">${finEsc(typeNames[c.holding_type] || c.holding_type)}: 비중 미공개</p>`).join('')}
        ${cap ? `<h3>운용사 자산·차입 구성 (${finEsc(cap.date)})</h3>${bars([['기초자산', cap.underlying_assets_usd / 1e6], ['부채', -cap.liabilities_usd / 1e6], ['순자산', cap.aum_usd / 1e6]], 'M USD', '자산−부채=순자산 · 계약별 비중은 별도 미확보')}` : ''}
        <h3>상품별 일별 추이</h3>${msHistBlock(specs)}
        <p class="fin-note">상품·구성 근거: ${(p.source_urls || []).filter((u) => /^https:\/\//.test(u)).map((u, i) => `<a href="${finEsc(u)}" target="_blank" rel="noopener noreferrer">운용사 ${i + 1}</a>`).join(' · ')} · 시세 Yahoo Finance.</p>
    </section>`;
};

// --- ② 가격대별 수급 ---------------------------------------------------------
// Shared by the chart (msLevelsTab) and its detail modal so the two never
// disagree about which days/step/bins the ticker+period selection means.
const msLevelsCompute = (D) => {
    const lv = D.levels || {};
    const kl = lv.kospi_index_levels || {};
    const tickers = lv.tickers || {};
    const isTw = MS_TICKER === MS_TW;
    const isIndex = !MS_TICKER;
    const src = isTw ? (D.tw || {}) : isIndex ? kl : (tickers[MS_TICKER] || {});

    // Everything is normalised to 억원 so the index (already 억) and a single
    // ticker (raw 원) can be read on one axis without a unit toggle.
    const fhIndex = new Map((((D.holders || {}).foreign_ownership || {}).history || []).map((h) => [h.date, h.foreign_pct]));
    const allDays = (src.days || []).filter((d) => Number.isFinite(d.close)).map((d) => (isTw ? {
        date: d.date, close: d.close, _fh: d.foreign_hold_pct,
        _retail: d.dealer, _foreign: d.foreign, _inst: d.trust,
    } : {
        date: d.date, close: d.close,
        _fh: isIndex ? fhIndex.get(d.date) : d.foreign_hold_pct,
        _retail: isIndex ? d.retail_net_eok : (d.retail_net_krw || 0) / 1e8,
        _foreign: isIndex ? d.foreign_net_eok : (d.foreign_net_krw || 0) / 1e8,
        _inst: isIndex ? d.institution_net_eok : (d.institution_net_krw || 0) / 1e8,
    }));
    const nWindow = { '1m': 21, '2m': 42, '3m': 63, '6m': 126, all: 250 }[MS_PERIOD] ?? 250;
    const pts = allDays.slice(-Math.max(nWindow, 2));
    // Index bins follow the published psychological step; a single name has no
    // such convention, so its range is split into a comparable number of rows.
    const step = isTw ? (src.step || 1000) : isIndex ? (kl.step || 250)
        : Math.max((Math.max(...pts.map((d) => d.close)) - Math.min(...pts.map((d) => d.close))) / 12, 1);
    const bins = msBinDays(pts, step);

    const rows = bins.filter((b) => b.n_days > 0).map((b) => ({
        foreign_hold: b.foreign_hold,
        label: `${msNum(b.price_lo)} ~ ${msNum(b.price_hi)}`,
        sub: `${b.n_days}일`,
        series: (isTw ? MS_TW_SERIES : MS_PLC_SERIES).map((s) => ({ key: s.key, name: s.ko, value: b[s.key] })),
        valueText: isTw ? `외인 ${msEok(b.foreign)} · 투신 ${msEok(b.inst)}` : `개인 ${msEok(b.retail)} · 외인 ${msEok(b.foreign)}`,
    }));

    return { isIndex, isTw, src, tickers, allDays, pts, bins, rows };
};

// Ticker buttons follow the selected universe, in the engine's own order
// (market-cap rank, or realised-volatility rank). Object.keys(tickers) is
// neither: JS lists integer-like keys ("105560") ahead of zero-padded ones
// ("005930"), so the old slice(0, 8) showed whichever names sorted first --
// mid-caps ahead of Samsung and Hynix -- and cut the rest, regardless of
// which universe the toggle said was active.
const msUniverseTickers = (lv, tickers) => {
    const meta = lv.universe_meta || {};
    const codes = MS_UNIVERSE === 'high_vol'
        ? ((meta.high_vol_in_marcap_top || {}).pairs || []).map((p) => p[0])
        : ((meta.marcap_top || {}).tickers || []).map((t) => t.ticker);
    const list = codes.filter((c) => tickers[c]);
    // A name chosen earlier stays visible even if the other universe lacks it.
    if (MS_TICKER && tickers[MS_TICKER] && !list.includes(MS_TICKER)) list.push(MS_TICKER);
    return list.length ? list : Object.keys(tickers).slice(0, 10);
};

// --- 코스피 보유 구조 · 국민연금 여력 ----------------------------------------
// Two time series that answer "who owns the market, and who is left to buy
// it if it falls": the foreigners' cap-weighted holding ratio (daily, observed)
// and the NPS domestic-equity weight (published month/year ends as dots, a
// daily line that carries the last one with the KOSPI, ACWI and the won).
let MS_NPS_VIEW = 'path';
const MS_NPS_LINE_COLORS = { upper_published: '#c0392b', taa_upper: '#e67e22', target: '#2f9e44', taa_lower: '#e67e22', lower_published: '#c0392b' };

// One stock's NPS stake over time: year-end lists and 5% filings in date order.
const msNpsStockChart = (b) => {
    const pts = (b && b.points) || [];
    if (pts.length < 2) return '';
    return msMultiChart(pts.map((x) => x.date), [
        { label: '국민연금 지분율', color: '#2c7be5', values: pts.map((x) => x.stake_pct) },
        { label: '연말 목록', color: '#f2c94c', values: pts.map((x) => x.kind === 'year_end' ? x.stake_pct : null), dots: true },
        { label: 'DART 5% 보고', color: '#e8590c', values: pts.map((x) => x.kind === 'dart_5pct' ? x.stake_pct : null), dots: true },
    ], { zero: false, unit: '%', digits: 2, signed: false, label: '국민연금 지분율', legend: true });
};

const MS_SCHED_KIND = { rule: '정기', deadline: '법정 기한', estimate: '추정', unknown: '미정' };

const msScheduleBlock = (H) => {
    const cal = H.schedule || [];
    if (!cal.length) return '';
    const when = (x) => x.next ? (x.kind === 'estimate' ? `${finEsc(x.next)} 무렵` : finEsc(x.next)) : '미정';
    return `<h4 class="ms-sub-h">다음 공시</h4>
        ${msTable(['자료', '다음', '구분', '근거'], cal.map((x) => [finEsc(x.label_ko), when(x),
            finEsc(MS_SCHED_KIND[x.kind] || x.kind || ''), `<span class="co-hint">${finEsc(x.basis_ko || '')}</span>`]))}`;
};

const msNpsStocksBlock = (H) => {
    const S = H.nps_stocks || {};
    const rows = Object.entries(S.by_ticker || {}).map(([code, b]) => ({ code, ...b }))
        .sort((a, b) => (a.rank || 999) - (b.rank || 999));
    if (!rows.length) return `<p class="fin-note">${msMissing('국민연금 종목별 지분 없음')}</p>`;
    const years = Object.keys(S.year_end || {}).sort();
    const ly = years[years.length - 1], py = years[years.length - 2];
    const yv = (y, code) => (((S.year_end || {})[y] || {}).tickers || {})[code];
    const pp = (v) => Number.isFinite(v) ? `<span class="${v >= 0 ? 'fin-up' : 'fin-down'}">${v >= 0 ? '+' : ''}${v.toFixed(2)}%p</span>` : '—';
    const line = (r) => {
        const a = yv(ly, r.code), b = yv(py, r.code);
        const L = r.latest || {};
        return [
            `${finEsc(r.label_ko)} <span class="co-hint">${finEsc(r.code)}</span>`,
            a && Number.isFinite(a.stake_pct) ? `${a.stake_pct.toFixed(2)}%` : '—',
            a && b ? pp(a.stake_pct - b.stake_pct) : '—',
            L.kind === 'dart_5pct' ? `${L.stake_pct.toFixed(2)}% <span class="co-hint">${finEsc(L.date)} 5% 보고</span>` : '<span class="co-hint">연말 목록이 최신</span>',
            Number.isFinite(r.est_value_jo_now) ? `${r.est_value_jo_now.toFixed(2)}조` : '—',
        ];
    };
    const head = ['종목', `${ly}년 말 지분율`, `${py}→${ly}`, '최근 5% 보고', '지금 추정 평가액'];
    return `
        <h4 class="ms-sub-h">국민연금 종목별 지분 — 코스피 시가총액 상위 ${rows.length}종목</h4>
        ${msTable(head, rows.slice(0, 15).map(line))}
        ${rows.length > 15 ? `<details class="mm-limits"><summary>나머지 ${rows.length - 15}종목</summary>${msTable(head, rows.slice(15).map(line))}</details>` : ''}
        <p class="fin-note">${finEsc(S.method_ko || '')}
            연말 목록 ${years.map((y) => `${y}(${msNum(((S.year_end || {})[y] || {}).n_holdings)}종목)`).join(' · ')}.
            종목 버튼(위 가격대별)을 고르면 그 종목의 지분율 추이가 그래프로 나옵니다.
            ${S.stale_reason ? `<span class="ms-warn">오늘 갱신 실패 — 이전 값입니다 (${finEsc(S.stale_reason)}).</span>` : ''}</p>`;
};

const msHoldersSection = (D) => {
    const H = D.holders;
    if (!H) return '';
    const fo = H.foreign_ownership || {};
    const fl = fo.latest || {};
    const fh = fo.history || [];
    const levelsDays = (((D.levels || {}).kospi_index_levels || {}).days || []);
    const kospiAt = new Map(levelsDays.map((d) => [d.date, d.close]));
    const pp = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(2)}%p` : '—';
    const foreignBlock = fo.quality === 'observed' && fh.length > 1 ? `
        <div class="fin-cards">
            ${msCard('외국인 보유율', `${fl.foreign_pct.toFixed(2)}%`, `${finEsc(fl.date || '')} · 보유액 ${msNum(fl.foreign_jo, 1)}조 / 시총 ${msNum(fl.cap_jo, 1)}조`, null)}
            ${msCard('1개월 변화', pp((fo.chg_pp || {})['1m']), '21거래일 전 대비', null)}
            ${msCard('3개월 변화', pp((fo.chg_pp || {})['3m']), '63거래일 전 대비', null)}
            ${msCard('대상', `${fl.n || '—'}종목`, `코스피 시총의 ${msNum(fo.coverage_pct, 1)}%`, null)}
        </div>
        ${msMultiChart(fh.map((h) => h.date), [
            { label: '외국인 보유율', color: '#d9480f', values: fh.map((h) => h.foreign_pct) },
            { label: '코스피', color: '#888', values: fh.map((h) => kospiAt.get(h.date)), tipOnly: true, unit: 'pt', digits: 2 },
        ], { zero: false, unit: '%', digits: 2, signed: false, label: '코스피 외국인 보유율', legend: true })}
        <details class="mm-limits">
            <summary>종목별 외국인 보유율 (시총 상위 20)</summary>
            ${msTable(['종목', '보유율', `${finEsc(((fo.by_ticker || [])[0] || {}).since || '')} 이후`, '시총'],
                (fo.by_ticker || []).slice(0, 20).map((t) => [
                    `${finEsc(t.label_ko)} <span class="co-hint">${finEsc(t.ticker)}</span>`,
                    `${t.foreign_pct.toFixed(2)}%`,
                    `<span class="${t.chg_pp >= 0 ? 'fin-up' : 'fin-down'}">${pp(t.chg_pp)}</span>`,
                    `${msNum(t.cap_jo, 1)}조`]))}
        </details>
        <p class="fin-note">${finEsc(fo.method_ko || '')} 범위: ${finEsc(fo.scope_ko || '')}.
            ${fo.stale_reason ? `<span class="ms-warn">오늘 갱신 실패 — 이전 값입니다 (${finEsc(fo.stale_reason)}).</span>` : ''}</p>`
        : `<p class="fin-note">${msMissing('외국인 보유율 없음')}</p>`;

    const N = H.nps || {};
    let npsBlock = `<p class="fin-note">${msMissing('국민연금 자료 없음')}</p>`;
    if (N.quality === 'estimated' && N.now) {
        const now = N.now, sc = N.scenarios || {}, lines = sc.lines || [];
        const snap = N.snapshot || {};
        const target = lines.find((l) => l.id === 'target') || {};
        const cross = Object.fromEntries((sc.crossings || []).map((c) => [c.id, c]));
        const path = N.path || [];
        const obs = N.observed || [];
        const hl = lines.map((l) => ({ v: l.pct, label: l.label_ko.split(' (')[0], color: MS_NPS_LINE_COLORS[l.id], solid: l.id === 'target' }));
        // Published points sit at the last trading day of their month on the daily axis.
        const obsAt = new Map();
        obs.forEach((o) => { const last = path.filter((p) => p.date.slice(0, 7) === o.month).pop(); if (last) obsAt.set(last.date, o.weight_pct); });
        const chartPath = path.length > 1 ? msMultiChart(path.map((p) => p.date), [
            { label: '추정 비중 (일별)', color: '#2c7be5', values: path.map((p) => p.weight_pct) },
            { label: '공시 비중 (월말·연말)', color: '#f2c94c', values: path.map((p) => obsAt.get(p.date)), dots: true },
            { label: '코스피', color: '#888', values: path.map((p) => p.kospi), tipOnly: true, unit: 'pt', digits: 2 },
            { label: '국내주식 추정액', color: '#888', values: path.map((p) => p.domestic_equity_jo), tipOnly: true, unit: '조', digits: 1 },
        ], { zero: false, unit: '%', digits: 2, signed: false, hlines: hl, label: '국민연금 국내주식 비중', legend: true }) : '';
        const yearly = obs.filter((o) => o.kind === 'year_end').slice(-10);
        const chartYears = yearly.length > 1 ? msMultiChart(obs.slice(-11).map((o) => o.month), [
            { label: '국내주식 비중 (공시)', color: '#2c7be5', values: obs.slice(-11).map((o) => o.weight_pct) },
        ], { bars: true, zero: true, unit: '%', digits: 1, signed: false, label: '국민연금 국내주식 비중 연말 추이' }) : '';
        const amt = (v) => Number.isFinite(v) ? (v > 0 ? `<span class="fin-up">${v.toFixed(1)}조 매수</span>` : `<span class="fin-down">${(-v).toFixed(1)}조 초과</span>`) : '—';
        npsBlock = `
        <div class="fin-cards">
            ${msCard('국내주식 비중 (추정)', `${now.weight_pct.toFixed(1)}%`, `코스피 ${msNum(now.kospi_now.close, 0)} (${finEsc(now.as_of)}) · ${msNum(now.domestic_equity_jo, 1)}조 / ${msNum(now.total_jo, 1)}조`, null)}
            ${msCard('최근 공시', `${(snap.assets?.domestic_equity?.pct ?? 0).toFixed(1)}%`, `${finEsc(snap.month || '')} 말 · ${msNum(snap.assets?.domestic_equity?.jo, 1)}조 (코스피 ${msNum(now.kospi_ref.close, 0)})`, null)}
            ${msCard('목표 20.8%까지', amt((sc.rows || [])[0]?.to_line_jo?.target), cross.target ? `목표선 = 코스피 ${msNum(cross.target.kospi, 0)}` : '', null)}
            ${msCard('공개 상단 25.8%까지', amt((sc.rows || [])[0]?.to_line_jo?.upper_published), '최대 재량 매수 여력 (확대된 상단은 비공개)', null)}
            ${msCard('공개 하단 15.8% 이탈', cross.lower_published ? `코스피 ${msNum(cross.lower_published.kospi, 0)}` : '—', cross.lower_published ? `지금보다 ${cross.lower_published.move_pct.toFixed(1)}% · 여기부터 의무 매수` : '', null)}
            ${msCard('코스피 시총 대비', `${Number.isFinite(N.share_of_kospi_cap_pct) ? N.share_of_kospi_cap_pct.toFixed(1) : '—'}%`, '국내주식 추정액 ÷ 코스피 시총 (코스닥 포함 금액이라 다소 큼)', null)}
        </div>
        <div class="co-struct-toggle">
            <button class="mm-view-btn ${MS_NPS_VIEW === 'path' ? 'on' : ''}" data-ms-nps-view="path">일별 추정 (${finEsc((path[0] || {}).date || '')}~)</button>
            <button class="mm-view-btn ${MS_NPS_VIEW === 'years' ? 'on' : ''}" data-ms-nps-view="years">연말 공시 추이</button>
        </div>
        ${MS_NPS_VIEW === 'years' ? chartYears : chartPath}
        ${MS_NPS_VIEW === 'path' ? `<p class="fin-note">파란 선은 마지막 공시 시점을 시장 움직임으로 이어 붙인 추정입니다. 새 공시(노란 점)가 나오면 선이 그 값으로 옮겨 가고,
            그 차이가 그 사이 국민연금이 실제로 사고판 결과입니다. 점선은 목표 ±2%p(전술)와 ±5%p(전략+전술, 공개된 마지막 기준)입니다.</p>` : ''}
        <h4 class="ms-sub-h">코스피가 더 떨어지면 — 국민연금이 목표·하단까지 사야 하는 금액</h4>
        ${msTable(['코스피', '변화', '국내주식 비중', '목표 20.8%까지', '전술 하단 18.8%까지', '공개 하단 15.8%까지', '공개 상단 25.8%까지'],
            (sc.rows || []).map((r) => [
                msNum(r.kospi, 0), r.shock_pct ? `${r.shock_pct}%` : '현재', `${r.weight_pct.toFixed(1)}%`,
                amt(r.to_line_jo.target), amt(r.to_line_jo.taa_lower), amt(r.to_line_jo.lower_published), amt(r.to_line_jo.upper_published)]))}
        <p class="fin-note">각 선까지의 금액 = 그 비중 × 기금 전체 − 국내주식 (다른 자산을 팔아 국내주식을 사므로 전체 규모는 그대로).
            '초과'는 그 선보다 이미 많이 들고 있다는 뜻입니다. 의무 리밸런싱은 하단을 벗어날 때만 생기고,
            그 위에서 목표 쪽으로 사는 것은 재량입니다.
            선을 넘는 코스피: ${(sc.crossings || []).map((c) => `${finEsc(c.label_ko.split(' (')[0])} ${msNum(c.kospi, 0)}`).join(' · ')}.</p>
        <details class="mm-limits">
            <summary>국민연금 운용 기준과 이 추정의 한계</summary>
            ${(N.policy_ko || []).map((x) => `<div class="mm-limit"><p>${finEsc(x)}</p></div>`).join('')}
            <div class="mm-limit"><p>${finEsc(N.method_ko || '')}</p></div>
            <div class="mm-limit"><p>출처: ${(N.source || []).filter((u) => /^https:\/\//.test(u)).map((u, i) => `<a href="${finEsc(u)}" target="_blank" rel="noopener noreferrer">${i === 0 ? '국민연금 포트폴리오 현황' : `보도 ${i}`}</a>`).join(' · ')}</p></div>
        </details>`;
    }

    return `
    <section class="fin-block fin-block-wide">
        <h2>코스피 보유 구조 <span class="ms-q">${finEsc(fo.quality || '')}</span></h2>
        <p class="fin-lead">위 가격대별 수급이 <em>얼마를 샀는지</em>라면, 이건 <em>지금 얼마를 들고 있는지</em>입니다.
            매일 공개되는 보유 비율은 외국인뿐이라 외국인을 그리고, 큰손 하나인 국민연금은 아래에 따로 붙였습니다.</p>
        ${foreignBlock}
    </section>
    <section class="fin-block fin-block-wide">
        <h2>국민연금 국내주식 — 떨어지면 얼마나 더 사 줄 수 있나 <span class="ms-q">${finEsc(N.quality || '')}</span></h2>
        <p class="fin-lead">2026년 국내주식 목표는 <strong>20.8%</strong>(5/28 기금위, 14.9%에서 상향).
            공개된 허용범위는 목표 ±5%p(15.8~25.8%)지만, 연말까지 넓힌 실제 범위는 공개되지 않았습니다.</p>
        ${npsBlock}
        ${msNpsStocksBlock(H)}
        ${msScheduleBlock(H)}
    </section>
    ${(H.cannot_do_ko || []).length ? `<details class="mm-limits"><summary>이 데이터로 할 수 없는 것 (보유 구조)</summary>
        ${H.cannot_do_ko.map((x) => `<div class="mm-limit"><p>${finEsc(x)}</p></div>`).join('')}</details>` : ''}`;
};

// How much a quarterly expiry actually moves price: per-event moves in the
// visible window (this chart's own series, with the day's high-low range when
// the series has it) next to the KOSPI 200's long-run averages from the CTA
// builder, which has the index OHLC since 2018.
const msQuadWitchVol = (D, src, pts, isIndex) => {
    const all = (src.days || []).filter((d) => Number.isFinite(d.close));
    if (all.length < 2) return '';
    const dates = all.map((d) => d.date);
    const qw = msQuadWitching(dates);
    const shown = new Set(pts.map((d) => d.date));
    const pctS = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(2)}%` : '—';
    const ev = [];
    all.forEach((d, i) => {
        if (!qw.has(d.date) || !shown.has(d.date) || i === 0) return;
        const prev = all[i - 1].close;
        const rng = (x) => (Number.isFinite(x.high) && Number.isFinite(x.low) ? (x.high - x.low) / prev * 100 : null);
        const past = all.slice(Math.max(1, i - 20), i).map((x, j, arr) => {
            const pc = all[all.indexOf(x) - 1].close;
            return Math.abs(x.close / pc - 1) * 100;
        });
        const avg = past.length ? past.reduce((a, b) => a + b, 0) / past.length : null;
        const mv = (d.close / prev - 1) * 100;
        const nx = all[i + 1] ? (all[i + 1].close / d.close - 1) * 100 : null;
        ev.push([finEsc(d.date), `<span class="${mv >= 0 ? 'fin-up' : 'fin-down'}">${pctS(mv)}</span>`, rng(d) === null ? '—' : `${rng(d).toFixed(2)}%`,
            avg ? `${(Math.abs(mv) / avg).toFixed(2)}배` : '—', pctS(nx)]);
    });
    const E = (D.cta || {}).expiry_vol;
    const sm = (E || {}).summary || {};
    const row = (lab, x) => [lab, x ? `${x.abs_ret_pct.toFixed(2)}%` : '—', x && Number.isFinite(x.range_pct) ? `${x.range_pct.toFixed(2)}%` : '—',
        x ? `${x.big_move_share.toFixed(1)}%` : '—', x ? `${x.n}일` : '—'];
    const days = E ? Math.round((Date.parse(E.upcoming) - Date.parse(E.to)) / 86400000) : null;
    return `
        <h4 class="ms-sub-h">네 마녀의 날 변동성${E ? ` · 다음 만기 ${finEsc(E.upcoming)}${days > 0 ? ` (D-${days})` : ''}` : ''}</h4>
        ${ev.length ? msTable(['만기일 (표시 구간)', '당일 등락', '당일 고저폭', '|등락| ÷ 직전 20일 평균', '다음 날 등락'], ev)
            : `<p class="fin-note">${msMissing('표시 구간에 분기 만기일이 없습니다')}</p>`}
        ${E ? msTable(['코스피200 (' + finEsc(E.from.slice(0, 4)) + '~)', '평균 |등락|', '평균 고저폭', '±2% 이상 비율', '표본'], [
            row('만기 전날', sm.day_before), row('<strong>만기일</strong>', sm.witching), row('만기 다음 날', sm.day_after), row('그 밖의 날', sm.other)]) : ''}
        <p class="fin-note">${E ? `일봉으로 보면 만기일의 평균 |등락|(${sm.witching ? sm.witching.abs_ret_pct.toFixed(2) : '—'}%)은 그 밖의 날(${sm.other ? sm.other.abs_ret_pct.toFixed(2) : '—'}%)${sm.witching && sm.other && sm.witching.abs_ret_pct > sm.other.abs_ret_pct ? '보다 큽니다' : '보다 크지 않습니다'}. 만기일 고저폭은 직전 20일 평균의 중앙값 ${E.range_vs_20d_median}배이며, 평균을 넘은 만기는 ${E.range_vs_20d_above_share}%입니다.
            만기 효과는 주로 장 마감 동시호가 10분에 몰리고, 그 시간대 체결은 일봉에 거의 드러나지 않습니다. 분 단위 데이터가 있어야 볼 수 있습니다.` : ''}
            ${isIndex ? '' : '종목의 고저폭은 그 종목의 일봉 기준입니다.'}</p>`;
};

const msLevelsTab = (D) => {
    const lv = D.levels || {};
    const dc = msCredit(D);
    const kl = lv.kospi_index_levels || {};
    const { isIndex, isTw, src, tickers, allDays, pts, bins, rows } = msLevelsCompute(D);

    const table = MS_UNIVERSE === 'high_vol' ? (lv.close_day_table_high_vol || []) : (lv.close_day_table_marcap || []);
    const L = kl.latest || {};

    return `
    <section class="fin-block fin-block-wide">
        <h2>가격대별 누적 수급 <span class="ms-q">${finEsc(src.quality || '')}</span></h2>
        <p class="fin-lead">
            어느 가격대에서 누가 사고 팔았는지를 실측 일별 수급으로 쌓은 것입니다.
            <strong>체결 단위 매집도가 아닙니다</strong> — 그 데이터는 공개되지 않습니다.
        </p>
        <div class="co-struct-toggle">
            <button class="mm-view-btn ${isIndex ? 'on' : ''}" data-ms-ticker="">코스피 지수</button>
            ${D.tw ? `<button class="mm-view-btn ${isTw ? 'on' : ''}" data-ms-ticker="${MS_TW}">대만 가권</button>` : ''}
            ${msUniverseTickers(lv, tickers).map((tk) => `<button class="mm-view-btn ${MS_TICKER === tk ? 'on' : ''}"
                data-ms-ticker="${finEsc(tk)}">${finEsc(tickers[tk].label_ko || tk)}</button>`).join('')}
        </div>
        ${src.headline_ko && MS_PERIOD === 'all' ? `<p class="ms-lead-strong">${finEsc(src.headline_ko)}</p>` : ''}
        <div class="co-struct-toggle ms-period-row">
            ${[['1m', '1개월'], ['2m', '2개월'], ['3m', '3개월'], ['6m', '6개월'], ['all', allDays.length >= 250 ? '1년' : `1년 (${allDays.length}일)`]]
                .filter(([k]) => k === 'all' || ({ '1m': 21, '2m': 42, '3m': 63, '6m': 126 })[k] < allDays.length)
                .map(([k, ko]) =>
                `<button class="mm-view-btn ${MS_PERIOD === k ? 'on' : ''}" data-ms-period="${k}">${finEsc(ko)}</button>`).join('')}
            <span class="ms-period-spacer"></span>
            <button class="mm-view-btn ${MS_HOLD_ON ? 'on' : ''}" data-ms-hold="1">외국인 보유율 ${MS_HOLD_ON ? '▲' : '▼'}</button>
            <button class="mm-view-btn ${MS_CREDIT_ON ? 'on' : ''}" data-ms-credit="1">${isTw ? '신용 잔액' : '예탁금 · 신용공여'} ${MS_CREDIT_ON ? '▲' : '▼'}</button>
        </div>
        ${isTw ? `<p class="fin-note ms-credit-hint">막대 = 자영상 · 외국인 · 투신(3대 법인) 순매수, 억 대만달러. ${finEsc(src.scope_ko || '')}
            ${MS_HOLD_ON ? `<br>${finEsc(src.foreign_hold_note_ko || '')} 주가와 단위가 달라 자체 범위로 그렸으니 기울기만 보세요.` : ''}
            ${MS_CREDIT_ON ? `<br>${finEsc(src.credit_note_ko || '')} 둘은 각자의 범위로 그렸습니다 — 기울기만 보세요. 투자자 예탁금·반대매매는 대만 거래소가 내지 않아 없습니다.` : ''}</p>` : ''}
        ${!isTw && MS_HOLD_ON ? `<p class="fin-note ms-credit-hint">
            <strong>외국인 보유율</strong>(실측${isIndex ? ', 코스피 시총 상위 100종목 합산' : ''})을 같은 날짜축에 겹쳤습니다.
            주가와 단위가 달라 <strong>자체 범위로</strong> 그렸으니 기울기만 보세요. 실제 값은 범례와 마우스 올린 값에 있습니다.</p>` : ''}
        ${!isTw && MS_CREDIT_ON ? `<p class="fin-note ms-credit-hint">
            아래 그래프에 예탁금 · 신용융자 · 미수금 · 반대매매가 <strong>같은 날짜축</strong>으로 겹쳐집니다.
            셋은 규모가 100배 넘게 차이나서 <strong>각자의 범위로</strong> 그렸습니다 —
            선끼리 높이를 비교하지 마시고 <em>기울기</em>만 보세요. 실제 금액은 아래 범례와 마우스 올린 값에 있습니다.
            시장 전체 집계이며 종목별이 아닙니다.</p>` : ''}
        ${msPriceLevelChart(pts, bins, isTw ? {
            label: '대만 가권 가격대별 3대 법인 순매수 분포',
            lineName: '가권 종가', yLabel: '(pt)', xLabel: '순매수(억 대만달러)',
            series: MS_TW_SERIES, names: MS_TW_NAMES,
            credit: MS_CREDIT_ON ? (src.credit || []) : null, creditSeries: MS_TW_CREDIT,
            hold: MS_HOLD_ON,
            qwDates: src.quarterly_expiries || [], qwLabel: '분기 만기', qwLegend: '분기 선물·옵션 만기 (TAIFEX, 셋째 수요일)',
        } : {
            label: `${isIndex ? '코스피' : (tickers[MS_TICKER] || {}).label_ko || MS_TICKER} 가격대별 투자자 순매수 분포`,
            lineName: isIndex ? '코스피 종가' : '종가',
            yLabel: isIndex ? '(pt)' : '(원)',
            xLabel: '순매수(억원)',
            credit: MS_CREDIT_ON ? (dc.history || []) : null,
            hold: MS_HOLD_ON,
        })}
        ${(() => {
            if (!MS_HOLD_ON) return '';
            const sh = msHoldShifts(pts);
            if (!sh.length) return `<p class="fin-note">${msMissing('이 구간에는 외국인 보유율이 없습니다')}</p>`;
            return `<h4 class="ms-sub-h">외국인 보유율이 크게 움직인 5거래일 구간</h4>
                ${msTable(['구간', '보유율 변화', '구간 끝 보유율', '주가 변화', '외국인 순매수'],
                    sh.map((c) => [
                        `${finEsc(c.from)} → ${finEsc(c.to)}`,
                        `<span class="${c.d_pp >= 0 ? 'fin-up' : 'fin-down'}">${c.d_pp >= 0 ? '+' : ''}${c.d_pp.toFixed(2)}%p</span>`,
                        `${c.fh.toFixed(2)}%`,
                        Number.isFinite(c.px_pct) ? `${c.px_pct >= 0 ? '+' : ''}${c.px_pct.toFixed(1)}%` : '—',
                        `<span class="${c.foreign >= 0 ? 'fin-up' : 'fin-down'}">${msEok(c.foreign)}</span>`,
                    ]))}
                <p class="fin-note">겹치지 않는 5거래일 구간 중 보유율 변화가 큰 순서입니다${isTw ? ' (외국인 순매수 단위 억 대만달러)' : ''}. 보유율은 외국인이 사고판 것뿐 아니라
                    ${isIndex || isTw ? '종목 간 상대 주가 변화로도 움직이므로' : '유상증자·자사주 소각 같은 주식 수 변화로도 움직이므로'},
                    같은 구간의 외국인 순매수 방향과 함께 보세요. 둘이 같은 방향이면 실제 매매로 비중을 조정한 구간입니다.</p>`;
        })()}
        ${isTw ? '' : msQuadWitchVol(D, src, pts, isIndex)}
        ${pts.length ? `<p class="fin-note">표시 구간 ${finEsc(pts[0].date)} ~ ${finEsc(pts[pts.length - 1].date)} · ${pts.length}거래일.
            막대는 이 구간의 일별 순매수를 종가 레벨에 귀속해 다시 합산한 값입니다.</p>` : ''}
        ${rows.length
            ? `<button class="mm-view-btn" data-ms-modal="price_level_detail">가격대별 상세 표 (${rows.length}개 구간) →</button>`
            : `<p class="fin-note">${msMissing('구간별 수급 없음')}</p>`}
        <p class="fin-note">
            ${finEsc(src.method_ko || '')} 단위 ${isTw ? '억 대만달러' : '억원'} · quality ${finEsc(src.quality || '—')} ·
            원본 ${src.n_days || 0}일 (${finEsc(src.date_start || '')} ~ ${finEsc(src.date_end || '')}) ·
            출처 ${finEsc([].concat(src.source || '—').join(' · '))}
        </p>
        ${isIndex && src.scope_ko ? `<p class="fin-note ms-warn">${finEsc(src.scope_ko)}</p>` : ''}
        ${isIndex ? msStaleNote('코스피 시장 투자자별 수급', src.flow_date_end || src.date_end) : ''}
        ${isTw ? msStaleNote('대만 3대 법인 수급', src.flow_date_end || src.date_end) : ''}
        ${isIndex && src.quality !== 'observed' ? `<p class="fin-note">${msMissing('코스피 시장 수급이 비어 있습니다')} — 위 종목 버튼은 종목별 수급으로 따로 그려집니다.</p>` : ''}
        ${(() => {
            const f = pts.filter((d) => Number.isFinite(d._fh));
            if (f.length < 2) return '';
            const a = f[0]._fh, b = f[f.length - 1]._fh;
            return `<p class="fin-note">외국인 보유율 ${isIndex ? '(시총 상위 100 합산)' : isTw ? '(상장 보통주 시가총액 가중)' : ''} ${b.toFixed(2)}%
                — 표시 구간 처음 ${a.toFixed(2)}% 대비 <span class="${b - a >= 0 ? 'fin-up' : 'fin-down'}">${b - a >= 0 ? '+' : ''}${(b - a).toFixed(2)}%p</span>.
                가격대별 평균 보유율은 상세 표에 있습니다.</p>`;
        })()}
        ${(() => {
            if (isIndex || isTw) return '';
            const nb = (((D.holders || {}).nps_stocks || {}).by_ticker || {})[MS_TICKER];
            if (!nb) return '';
            const L = nb.latest || {};
            return `<h4 class="ms-sub-h">${finEsc(nb.label_ko)} — 국민연금 지분율</h4>
                ${msNpsStockChart(nb)}
                <p class="fin-note">마지막 공시 ${finEsc(L.date || '')} ${Number.isFinite(L.stake_pct) ? L.stake_pct.toFixed(2) + '%' : ''}
                    (${L.kind === 'dart_5pct' ? 'DART 5% 보고' : '연말 목록'})${Number.isFinite(nb.est_value_jo_now) ? ` · 그 지분율로 지금 평가액 약 ${nb.est_value_jo_now.toFixed(2)}조` : ''}.
                    공시와 공시 사이의 매매는 공개되지 않습니다.</p>`;
        })()}
    </section>
    ${isTw ? "" : msHoldersSection(D)}

    <section class="fin-block fin-block-wide">
        <h2>종가일 수급</h2>
        <div class="co-struct-toggle">
            <button class="mm-view-btn ${MS_UNIVERSE === 'marcap' ? 'on' : ''}" data-ms-univ="marcap">시총 상위</button>
            <button class="mm-view-btn ${MS_UNIVERSE === 'high_vol' ? 'on' : ''}" data-ms-univ="high_vol">시총 100위 내 고변동</button>
        </div>
        ${table.length ? msTable(['종목', '날짜', '종가', '개인(주)', '외국인(주)', '기관(주)', ''],
            table.map((r) => [
                `${finEsc(r.label_ko)} <span class="co-hint">${finEsc(r.ticker)}</span>`,
                finEsc(r.date || ''), msNum(r.close),
                `<span class="${r.retail_net_shares >= 0 ? 'fin-up' : 'fin-down'}">${msShares(r.retail_net_shares)}</span>`,
                `<span class="${r.foreign_net_shares >= 0 ? 'fin-up' : 'fin-down'}">${msShares(r.foreign_net_shares)}</span>`,
                `<span class="${r.institution_net_shares >= 0 ? 'fin-up' : 'fin-down'}">${msShares(r.institution_net_shares)}</span>`,
                tickers[r.ticker] ? `<button class="mm-view-btn" data-ms-ticker="${finEsc(r.ticker)}">가격대별</button>
                    <button class="mm-view-btn" data-ms-modal="week:${finEsc(r.ticker)}:${finEsc(r.date)}">그 주 →</button>` : '',
            ])) : `<p class="fin-note">${msMissing('종가일 표 없음')}</p>`}
        <p class="fin-note">지수 순매수 최근일: 개인 ${msEok(L.retail_net_eok)} · 외국인 ${msEok(L.foreign_net_eok)} · 기관 ${msEok(L.institution_net_eok)} (${finEsc(L.date || '')})</p>
    </section>

    <section class="fin-block fin-block-wide">
        <h2>투자자 예탁금 · 신용공여</h2>
        <p class="fin-lead">
            개인이 얼마를 들고 대기 중이고 얼마를 빌려서 사고 있는지입니다. 위 가격대별 수급이 <em>어디서</em> 샀는지라면,
            이건 <em>무슨 돈으로</em> 샀는지입니다.
        </p>
        <div class="fin-cards">
            ${msCard('신용공여 잔고 / 투자자 예탁금', Number.isFinite(dc.credit_over_deposit_pct) ? dc.credit_over_deposit_pct.toFixed(1) + '%' : '—',
                `기준일 ${finEsc(dc.as_of || '—')}`, null)}
            ${msCreditCard('투자자 예탁금', msEokLevel(dc.investor_deposit_eok),
                Number.isFinite(dc.investor_deposit_chg_eok) ? `전주 대비 ${msEok(dc.investor_deposit_chg_eok)}` : '')}
            ${msCreditCard('신용융자 잔고', msEokLevel(dc.credit_balance_eok),
                Number.isFinite(dc.credit_balance_chg_eok) ? `전주 대비 ${msEok(dc.credit_balance_chg_eok)}` : '')}
            ${msCreditCard('위탁매매 미수금', msEokLevel(dc.uncollected_eok),
                Number.isFinite(dc.uncollected_over_deposit_pct) ? `예탁금 대비 ${dc.uncollected_over_deposit_pct.toFixed(2)}%` : '')}
            ${msCreditCard('반대매매', msEokLevel(dc.forced_sale_eok),
                Number.isFinite(dc.forced_sale_over_uncollected_pct) ? `미수금 대비 ${dc.forced_sale_over_uncollected_pct.toFixed(1)}%` : '')}
        </div>
        <p class="fin-note">${finEsc(dc.note_ko || '')}
            추이 그래프는 위 <strong>가격대별 누적 수급</strong>의 “예탁금 · 신용공여” 버튼에 있습니다.</p>
        ${(lv.cannot_do_ko || []).length ? `
        <details class="mm-limits">
            <summary>이 데이터로 할 수 없는 것</summary>
            ${lv.cannot_do_ko.map((x) => `<div class="mm-limit"><p>${finEsc(x)}</p></div>`).join('')}
        </details>` : ''}
    </section>`;
};

// --- 미국 반도체 방향 예측 탭 (한국 → 미국) + 미국 → 한국 블록 -------------------------------------------
// The 현재 관찰되는 연결 / 채널 / 알림 / 장초 30분 blocks below read prototype
// (mock) inputs, so they are hidden by default (user decision 2026-11-26).
// ?uskr_obs=on shows them again for review; ?uskr_obs=off hides; kept in localStorage.
const msUskrShowObserved = () => {
    let v = null;
    try {
        const q = new URLSearchParams(location.search).get('uskr_obs');
        if (q === 'on' || q === 'off') localStorage.setItem('ms_uskr_obs', q);
        v = localStorage.getItem('ms_uskr_obs');
    } catch (_) { /* storage blocked: stay hidden */ }
    return v === 'on';
};
const msFlowRow = (from, fromSub, to, toSub) => `
        <div class="ms-flow-row">
            <span class="ms-flow-node">${from}<small>${fromSub}</small></span>
            <span class="ms-flow-arrow">→</span>
            <span class="ms-flow-node">${to}<small>${toSub}</small></span>
        </div>`;
// 미국 → 한국 lives only in 한국 미국 방향성 예측 (user decision 2026-12-11:
// taken off the top of 가격대별 체결).
const msUsToKrBlock = (D) => `
    <h2 class="ms-predict-h">미국 → 한국 · 오늘 한국 장 방향</h2>
    <div class="ms-flow">${msFlowRow('🇺🇸 미국 장 마감', '06:00 KST', '🇰🇷 다음 한국 장', '시가·종가 방향 · 08:30 전 확정')}</div>
    ${msFactorSection(D, 'us_price')}`;
// 한국 → 미국 (#1121 engine, #1129 display spec). No scheduled publisher yet,
// so each card shows 전망 준비 중 plus the frozen model's past validation;
// numbers are copied from docs/ops/handoff/2026-11-25-codex-kr-us-semiconductor*.md.
const MS_KRUS_CARDS = [
    { key: 'mu', ticker: 'MU', name: '마이크론', input: 'SK하이닉스의 코스피 대비 움직임',
      validation: '2016~2026년 2,531거래일 · 상승 출발일 83% 포착 · 하락 출발일 44% 포착',
      status: '하이닉스 후보 모델 학습 완료 · 매일 발행 연결 준비 중' },
    { key: 'sndk', ticker: 'SNDK', name: '샌디스크', input: '한국·대만·일본 반도체의 각 지수 대비 움직임',
      validation: '', status: '이 카드의 예측이 아직 없습니다' },
];
// Values come from kr_us_semiconductor_v1.json (engine output, written by
// hand-run until a scheduled publisher exists). A replay is labelled so and
// paired with the actual US open; the next session is shown as pending.
const msKrUsPct = (v) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${(v * 100).toFixed(2)}%` : '확인 중');
const msKrUsSection = (D) => {
    const K = D.krus && D.krus.schema_version === 'kr-us-semiconductor-display-v1' ? D.krus : null;
    const L = (K && K.latest) || null;
    const nx = (K && K.next) || null;
    const byKey = Object.fromEntries(((L && L.cards) || []).map((c) => [c.key, c]));
    const replay = L && L.status === 'retrospective_replay';
    const head = L ? `${msDayLabel(L.target_date_us)} 미국장 · 한국 ${msDayLabel(L.kr_source_date)} 마감 반영${replay ? ' · 과거 재현' : ''}` : '';
    // SanDisk is not in the frozen Korea -> US model (listed 2025-02). Its
    // forecast comes from the Asia -> US memory engine, dated on its own card.
    const A = D.asus && D.asus.schema_version === 'asia-semis-to-us-memory-v1' ? D.asus : null;
    const sndkCard = (meta) => {
        const row = ((A && A.rows) || []).filter((r) => (r.p || {}).sndk).slice(-1)[0];
        const v = ((A && A.validation) || {}).sndk || {};
        const best = (h) => { const b = (v[h] || {}).best; return b && b.n ? `${Math.round((b.hit / b.n) * 100)}% (${b.hit}/${b.n}일)` : '—'; };
        const p = row && row.p.sndk, a = row && (row.actual || {}).sndk;
        return `
            <div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(meta.name)} · ${finEsc(meta.ticker)}</span></div>
                ${p ? `${msDirSplitRow('시가 · 전 거래일 종가 대비', { probability: p.opening_up }, Boolean(a))}
                ${msDirSplitRow('종가 · 전 거래일 종가 대비', { probability: p.closing_up }, Boolean(a))}
                <p class="ms-dir-note">${finEsc(msDayLabel(row.date))} 미국장 · 개장 전 실시간 예측</p>
                ${a ? `<p class="ms-dir-note"><b>실제 시가 ${finEsc(msKrUsPct(a.open_pct / 100))}</b> · 종가 ${finEsc(msKrUsPct(a.close_pct / 100))}</p>` : ''}`
                : `<div class="ms-dir-empty">—</div><p class="ms-dir-note">${finEsc(meta.status)}</p>`}
                <p class="ms-dir-note">입력 · ${finEsc(meta.input)}</p>
                <p class="ms-dir-note">과거 검증 · 시가 ${best('opening')} · 종가 ${best('closing')} 적중 · 2025-02 상장이라 기간이 짧음</p>
            </div>`;
    };
    const card = (meta) => {
        if (meta.key === 'sndk') return sndkCard(meta);
        const c = byKey[meta.key];
        if (!c) return `
            <div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(meta.name)} · ${finEsc(meta.ticker)}</span></div>
                <div class="ms-dir-empty">—</div>
                <p class="ms-dir-note">${finEsc(meta.status)}</p>
                <p class="ms-dir-note">입력 · ${finEsc(meta.input)}</p>
                <p class="ms-dir-note">과거 검증 · ${finEsc(meta.validation)}</p>
            </div>`;
        const a = c.actual_open_return;
        const hit = Number.isFinite(a) && a !== 0 && Math.round(c.opening_up * 100) !== 50 ? ((c.opening_up > 0.5) === (a > 0) ? ' ✓ 방향 일치' : ' ✗ 방향 불일치') : '';
        return `
            <div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(meta.name)} · ${finEsc(meta.ticker)}</span></div>
                ${msDirSplitRow('시가 · 전 거래일 종가 대비', { probability: c.opening_up }, replay)}
                ${msDirSplitRow('종가 · 전 거래일 종가 대비', { probability: c.closing_up }, replay)}
                <p class="ms-dir-note">${finEsc(head)}</p>
                <p class="ms-dir-note"><b>실제 시가 ${finEsc(msKrUsPct(a))}</b> · 전 거래일 종가 대비${hit}</p>
                <p class="ms-dir-note">입력 · ${finEsc(meta.input)}</p>
                <p class="ms-dir-note">과거 검증 · ${finEsc(meta.validation)}</p>
            </div>`;
    };
    const others = ((L && L.cards) || []).filter((c) => c.key !== 'mu');
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>마이크론·샌디스크 시가 방향</h2><span class="ms-dir-badge is-muted">${L ? (replay ? '과거 재현 · 사전 예측 아님' : '연구용') : '전망 준비 중'}</span></div>
        <p class="fin-lead">한국 장에서 삼성전자·SK하이닉스가 코스피보다 얼마나 강했는지로, 그날 밤 미국 시가가 전 거래일 종가보다 오를지 봅니다. 공통 입력은 미국 전 거래일 가격과 한국 당일 코스피입니다.</p>
        ${nx ? `<p class="fin-note ms-warn"><b>다음 전망 · ${finEsc(msDayLabel(nx.target_date_us))} 미국장</b> — ${finEsc(nx.note_ko || '')}</p>` : ''}
        <div class="ms-dir-grid">${MS_KRUS_CARDS.map(card).join('')}</div>
        ${others.length ? `
        <details class="ms-details"><summary>다른 미국 반도체 (한국 종목 추가 효과 미확인 · 참고)</summary>
        ${msTable(['종목', '시가 상승 확률', '종가 상승 확률', '실제 시가'], others.map((c) => [
            `${finEsc(c.name_ko)} · ${finEsc(c.ticker)}`, msPct0(c.opening_up), msPct0(c.closing_up),
            `<span class="${msSignCls(c.actual_open_return)}">${finEsc(msKrUsPct(c.actual_open_return))}</span>`]))}
        </details>` : ''}
        <p class="fin-note">상승 출발일 83% 포착은 실제로 오른 날을 오른다고 본 비율이고, 하락 출발일 44%는 내린 날을 내린다고 본 비율입니다. 하락은 절반도 못 잡습니다. 한국 가격이 미국을 움직였다는 인과는 확인되지 않았습니다.
            ${K ? `모델 ${finEsc(String(K.model_id || '').slice(0, 7))}.` : ''}</p>
    </section>`;
};

// 예측 vs 실제 · 한국 → 미국. Three kinds of rows, never mixed in one score:
// the engine's walk-forward validation (2016~), replays after the model
// froze, and live forecasts issued before the US open.
const msKrUsHistorySection = (D) => {
    const H = D.krush && D.krush.schema_version === 'kr-us-semiconductor-history-v1' ? D.krush : null;
    if (!H) return '';
    const names = H.names_ko || {};
    const order = ['mu', 'sox', 'nvda', 'amd', 'avgo'];
    const pct = (a, b) => (b ? `${Math.round((a / b) * 100)}%` : '—');
    const fwd = H.forward_score || {};
    const rows = H.rows || [];
    const live = rows.filter((r) => r.kind === 'live').length;
    const fwdRow = (k) => {
        const o = (fwd[k] || {}).opening || {}, c = (fwd[k] || {}).closing || {};
        return [`${finEsc(names[k] || k)}${k === 'mu' ? ' <b>(본 모델)</b>' : ''}`,
            o.n ? `${pct(o.hit, o.n)} <small>${o.hit}/${o.n}</small>` : '—',
            c.n ? `${pct(c.hit, c.n)} <small>${c.hit}/${c.n}</small>` : '—'];
    };
    const oos = H.oos || {};
    const oosRow = (k) => {
        const o = (oos[k] || {}).opening;
        const c = (oos[k] || {}).closing;
        if (!o) return null;
        return [`${finEsc(names[k] || k)}${k === 'mu' ? ' <b>(본 모델)</b>' : ''}`,
            `${o.start.slice(0, 4)}~ · ${msNum(o.n)}일`,
            `${Math.round(o.hit * 100)}%`, `${Math.round(o.recall_up * 100)}% / ${Math.round(o.recall_down * 100)}%`,
            `${o.brier.toFixed(4)} <small>(기준 ${o.brier_market.toFixed(4)})</small>`,
            c ? `${Math.round(c.hit * 100)}%` : '—'];
    };
    const recent = rows.slice(-20).reverse();
    const mu = (r) => ((r.p || {}).mu || {});
    const act = (r) => ((r.actual || {}).mu || {});
    const mark = (p, a) => (!Number.isFinite(p) || !Number.isFinite(a) || a === 0 || Math.round(p * 100) === 50 ? ''
        : (p > 0.5) === (a > 0) ? ' <span class="fin-up">✓</span>' : ' <span class="fin-down">✗</span>');
    const oosMu = ((oos.mu || {}).opening || {}).recent;
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 vs 실제 · 한국 → 미국 반도체</h2><span class="ms-dir-badge is-muted">누적 ${rows.length}일 (실시간 ${live} · 재현 ${rows.length - live})</span></div>
        <p class="fin-lead">매일 한국 장 마감 뒤(16:10 KST) 동결 모델로 그날 밤 미국 시가·종가 방향을 내고, 미국 장이 끝나면 실제값(전 거래일 종가 대비)으로 채점합니다. 50% 기준으로 방향이 같으면 적중, 보합은 뺍니다.</p>
        <h3 class="fin-sub">모델 동결 뒤 누적 적중률 (실시간 + 재현)</h3>
        ${msTable(['종목', '시가 방향', '종가 방향'], order.map(fwdRow))}
        ${recent.length ? `
        <h3 class="fin-sub">마이크론 · 최근 ${recent.length}일</h3>
        ${msTable(['미국 날짜', '구분', '시가 상승 확률', '실제 시가', '종가 상승 확률', '실제 종가'], recent.map((r) => [
            finEsc(r.date), r.kind === 'live' ? '실시간' : '재현',
            msPct0(mu(r).opening), r.actual ? `<span class="${msSignCls(act(r).open)}">${finEsc(msKrUsPct(act(r).open))}</span>${mark(mu(r).opening, act(r).open)}` : '대기',
            msPct0(mu(r).closing), r.actual ? `<span class="${msSignCls(act(r).close)}">${finEsc(msKrUsPct(act(r).close))}</span>${mark(mu(r).closing, act(r).close)}` : '대기']))}` : ''}
        ${Object.keys(oos).length ? `
        <h3 class="fin-sub">과거 순차 검증 (매 분기 그 이전 자료로만 학습)</h3>
        ${msTable(['종목', '기간', '시가 적중', '상승 / 하락 포착', '시가 Brier', '종가 적중'], order.map(oosRow).filter(Boolean))}
        ${oosMu ? `<details class="ms-details"><summary>마이크론 시가 · 순차 검증 최근 20일</summary>
        ${msTable(['미국 날짜', '시가 상승 확률', '실제'], oosMu.dates.slice(-20).map((d, i, arr) => {
            const j = oosMu.dates.length - arr.length + i;
            const p = oosMu.p_up[j], up = oosMu.up[j];
            return [finEsc(d), msPct0(p), `${up ? '<span class="fin-up">상승</span>' : '<span class="fin-down">하락</span>'}${(p > 0.5) === (up === 1) ? ' ✓' : ' ✗'}`];
        }).reverse())}</details>` : ''}` : ''}
        <p class="fin-note">${(H.notes_ko || []).map(finEsc).join(' ')} Brier는 낮을수록 좋고, 기준은 한국 종목 없이 미국 전일 가격·코스피만 쓴 모델입니다. 모델 ${finEsc(String(H.model_id || '').slice(0, 7))} · ${finEsc(H.trained_through || '')}까지 학습.</p>
    </section>`;
};

// --- 미국 → 대만 · 다음 대만 장 방향 (us_to_tw_preopen.py v1) ------------------------
// Shown at the top of the macro monitor's Taiwan panel (macro.js, iso3 TWN;
// user decision 2026-12-03), not in this file's tabs. It lives here because it
// draws with the ms* direction helpers; macro.js reaches it only through
// window.TwDirection. Own engine and files (tw_direction_v1.json /
// tw_direction_history_v1.json), nothing shared with the Korean cards. A replay
// is labelled 과거 재생 · 사전 예측 아님, and a past target is shown with its
// actual move, never as today's forecast.
const MS_TW_ORDER = ['tsmc', 'twii', 'mediatek', 'honhai'];
const msTwSection = (D) => {
    const T = D.tw && D.tw.schema_version === 'tw-direction-display-v1' ? D.tw : null;
    const H = D.twh && D.twh.schema_version === 'tw-direction-history-v1' ? D.twh : null;
    if (!T && !H) return '';
    const L = (T && T.latest) || null;
    const nx = (T && T.next) || null;
    const names = (T && T.names_ko) || (H && H.names_ko) || {};
    const live = L && L.status === 'research_preopen_forecast';
    const twToday = new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
    const past = L && L.target_date < twToday;
    const badge = !L ? ['자료 없음', 'is-muted'] : live && !past ? ['연구용 · 10:00 KST 개장 전 확정', 'is-research']
        : live ? ['지난 예측 · 결과 확인', 'is-muted'] : ['과거 재생 · 사전 예측 아님', 'is-muted'];
    const pctS = (v) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${(v * 100).toFixed(2)}%` : '대기');
    const mark = (p, a) => (!Number.isFinite(p) || !Number.isFinite(a) || a === 0 ? ''
        : (p >= 0.5) === (a > 0) ? ' <span class="fin-up">✓</span>' : ' <span class="fin-down">✗</span>');
    const oos = (H && H.oos) || {};
    const card = (c) => {
        const v = oos[c.key] || {};
        const o = v.opening || {}, cl = v.closing || {};
        return `
            <div class="ms-dir-card">
                <div class="ms-dir-head"><span class="ms-dir-title">${finEsc(c.name_ko)} · ${finEsc(c.ticker)}</span></div>
                ${msDirSplitRow('시가 · 전 거래일 종가 대비', { probability: c.opening_up }, !live)}
                ${msDirSplitRow('종가 · 전 거래일 종가 대비', { probability: c.closing_up }, !live)}
                ${Number.isFinite(c.actual_close_return) ? `<p class="ms-dir-note"><b>실제 시가 ${finEsc(pctS(c.actual_open_return))}${mark(c.opening_up, c.actual_open_return)} · 종가 ${finEsc(pctS(c.actual_close_return))}${mark(c.closing_up, c.actual_close_return)}</b></p>` : ''}
                ${o.n ? `<p class="ms-dir-note">순차 검증 ${o.start.slice(0, 4)}~ · 시가 적중 ${Math.round(o.hit * 100)}% (늘 상승 ${Math.round(o.hit_always_up * 100)}%) · 종가 ${Math.round(cl.hit * 100)}% (늘 상승 ${Math.round(cl.hit_always_up * 100)}%)</p>` : ''}
            </div>`;
    };
    const cards = (L && L.cards) || [];
    const mains = cards.slice().sort((a, b) => MS_TW_ORDER.indexOf(a.key) - MS_TW_ORDER.indexOf(b.key));
    const inp = (L && L.inputs && L.inputs.twii) || null;
    const head = L ? `${msDayLabel(L.target_date)} 대만장 · 미국 ${msDayLabel(L.us_source_date)} 마감 · 대만 ${msDayLabel(L.tw_source_date)} 종가 기준` : '';
    const rows = (H && H.rows) || [];
    const fs = (H && H.forward_score) || {};
    const fsRow = (k) => ['live', 'replay'].map((kind) => {
        const x = ((fs[kind] || {})[k]) || {};
        const o = x.opening || {}, c = x.closing || {};
        return o.n || c.n ? `${o.n ? `${Math.round((o.hit / o.n) * 100)}% <small>${o.hit}/${o.n}</small>` : '—'} · ${c.n ? `${Math.round((c.hit / c.n) * 100)}% <small>${c.hit}/${c.n}</small>` : '—'}` : '—';
    });
    // TSMC first; 미디어텍·훙하이 beat 「늘 상승」 in the same walk-forward check.
    const order = MS_TW_ORDER;
    const settled = rows.filter((r) => r.p && r.actual && !r.actual.status);
    const span = settled.length ? [settled[0].date, settled[settled.length - 1].date] : [];
    const liveN = settled.filter((r) => r.kind === 'live').length;
    const replayN = settled.length - liveN;
    const both = (k, h) => ['live', 'replay'].reduce((a, kind) => {
        const x = (((fs[kind] || {})[k]) || {})[h] || {};
        return { n: a.n + (x.n || 0), hit: a.hit + (x.hit || 0) };
    }, { n: 0, hit: 0 });
    const cumCell = (x) => (x.n ? `<b>${Math.round((x.hit / x.n) * 100)}%</b> <small>${x.hit}/${x.n}</small>` : '—');
    const cum = settled.length ? order.map((k) => [finEsc(names[k] || k), cumCell(both(k, 'opening')), cumCell(both(k, 'closing'))]) : [];
    const recent = rows.filter((r) => r.p).slice(-15).reverse();
    const pr = (r, k, h) => ((r.p || {})[k] || {})[h];
    const ac = (r, k, h) => (((r.actual || {})[k]) || {})[h];
    const oosRow = (k) => {
        const o = (oos[k] || {}).opening, c = (oos[k] || {}).closing;
        if (!o || !c) return null;
        return [`${finEsc(names[k] || k)}`, `${o.start.slice(0, 4)}~${o.end.slice(2, 4)} · ${msNum(o.n)}일`,
            `${Math.round(o.hit * 100)}% <small>(늘 상승 ${Math.round(o.hit_always_up * 100)}%)</small>`,
            `${o.brier.model.toFixed(3)} <small>(기준 ${o.brier.base_rate.toFixed(3)})</small>`,
            `${Math.round(c.hit * 100)}% <small>(늘 상승 ${Math.round(c.hit_always_up * 100)}%)</small>`,
            `${c.brier.model.toFixed(3)} <small>(기준 ${c.brier.base_rate.toFixed(3)})</small>`];
    };
    const cal = ((oos.twii || {}).opening || {}).calibration || [];
    return `
    <h2 class="ms-predict-h">미국 → 대만 · 다음 대만 장 방향</h2>
    <div class="ms-flow">${msFlowRow('🇺🇸 미국 장 마감', '06:00 KST', '🇹🇼 다음 대만 장', '시가·종가 방향 · 10:00 KST 개장 전 확정')}</div>
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>TSMC·가권지수·미디어텍·훙하이 다음 거래일 방향</h2><span class="ms-dir-badge ${badge[1]}">${badge[0]}</span></div>
        <p class="fin-lead">미국 전일 장(필라델피아 반도체·S&amp;P 500·엔비디아·TSMC ADR)과 TSMC ADR 프리미엄, 그리고 대만 전일 등락으로 다음 대만 장 시가·종가가 전 거래일 종가보다 오를지 봅니다. 한국판(시장 미시구조 탭)과는 다른 모델이고 서로 더하지 않습니다. 매매 신호가 아닙니다.</p>
        ${nx ? `<p class="fin-note ms-warn"><b>다음 전망 · ${finEsc(msDayLabel(nx.target_date))} 대만장</b> — ${finEsc(nx.note_ko || '')}</p>` : ''}
        ${L ? `<p class="fin-note">${finEsc(head)}</p>` : ''}
        <div class="ms-dir-grid">${mains.map(card).join('') || '<div class="ms-dir-empty">—</div>'}</div>
        ${inp ? `<p class="fin-note">입력 · 미국 반도체 ${finEsc(pctS(inp.sox))} · S&amp;P 500 ${finEsc(pctS(inp.spx))} · 엔비디아 ${finEsc(pctS(inp.nvda))} · TSMC ADR ${finEsc(pctS(inp.tsm))} · ADR 프리미엄 ${Number.isFinite(L.adr_premium) ? finEsc(pctS(L.adr_premium)) : '—'} (20일 평균 대비 ${finEsc(pctS(inp.adr_premium_dev))}) · 가권 전일 ${finEsc(pctS(inp.own_prev))}</p>` : ''}
        ${cum.length ? `
        <h3 class="fin-sub">누적 기록 · 모델 동결(${finEsc((H && H.trained_through) || '')}) 뒤 ${finEsc(msDayLabel(span[0]))}~${finEsc(msDayLabel(span[1]))}</h3>
        ${msTable(['종목', '시가 방향 적중', '종가 방향 적중'], cum)}
        <p class="fin-note">실시간 ${liveN}일 + 재생 ${replayN}일을 합친 값입니다(재생은 사전 예측 아님). 50% 기준, 보합 제외. 날짜별 기록은 아래 예측 vs 실제에 있습니다.</p>` : ''}
    </section>
    ${H ? `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 vs 실제 · 미국 → 대만</h2><span class="ms-dir-badge is-muted">누적 ${rows.length}일 (실시간 ${rows.filter((r) => r.kind === 'live').length} · 재생 ${rows.filter((r) => r.kind !== 'live').length})</span></div>
        <p class="fin-lead">평일 07:05 KST에 동결 모델로 그날 대만 장을 예측하고, 대만 장이 끝나면(14:30 KST) 실제값으로 채점합니다. 50% 기준으로 방향이 같으면 적중, 보합은 뺍니다. 실시간과 재생은 따로 셉니다.</p>
        <h3 class="fin-sub">모델 동결(${finEsc(H.trained_through || '')}) 뒤 적중률 · 시가 · 종가</h3>
        ${msTable(['종목', '실시간', '재생 (사전 예측 아님)'], order.map((k) => [finEsc(names[k] || k), ...fsRow(k)]))}
        ${recent.length ? `
        <h3 class="fin-sub">최근 ${recent.length}일 · 가권지수 / TSMC</h3>
        ${msTable(['대만 날짜', '구분', '가권 시가', '가권 종가', 'TSMC 시가', 'TSMC 종가'], recent.map((r) => [
            finEsc(msDayLabel(r.date)), r.kind === 'live' ? '실시간' : '재생',
            ...[['twii', 'opening', 'open'], ['twii', 'closing', 'close'], ['tsmc', 'opening', 'open'], ['tsmc', 'closing', 'close']].map(([k, h, a]) =>
                `${msPct0(pr(r, k, h))} → ${(r.actual || {}).status === 'no_session' ? '휴장' : `<span class="${msSignCls(ac(r, k, a))}">${finEsc(pctS(ac(r, k, a)))}</span>`}${mark(pr(r, k, h), ac(r, k, a))}`)]))}
        <p class="fin-note">칸마다 상승 확률 → 실제 등락(전 거래일 종가 대비)입니다.</p>` : ''}
        <h3 class="fin-sub">과거 순차 검증 (매 분기 그 이전 자료로만 학습)</h3>
        ${msTable(['종목', '기간', '시가 적중', '시가 Brier', '종가 적중', '종가 Brier'], order.map(oosRow).filter(Boolean))}
        ${cal.length ? `<details class="ms-details"><summary>가권 시가 · 확률 구간별 실제 상승 비율 (보정)</summary>
        ${msTable(['예측 구간', '일수', '평균 예측', '실제 상승'], cal.map((b) => [`${Math.round(b.bin[0] * 100)}~${Math.round(b.bin[1] * 100)}%`, msNum(b.n), msPct0(b.mean_p), msPct0(b.observed_up)]))}
        <p class="fin-note">이 동결 모델은 30~70% 구간에서 실제 상승 비율이 평균 예측보다 6~7%p 낮았습니다. 확률을 그대로 믿기보다 방향과 강약으로 읽으세요.</p></details>` : ''}
        <p class="fin-note">${(H.notes_ko || []).map(finEsc).join(' ')} 늘 상승 = 매일 '오른다'고만 했을 때의 적중률, Brier 기준 = 학습 기간 상승 비율을 확률로 쓴 경우(낮을수록 좋음). 휴장일은 ${finEsc((T && T.holiday_source) || 'TWSE 공식 휴장표')} 기준이며, 태풍 같은 임시 휴장은 다음 날 휴장으로 처리합니다. 모델 ${finEsc(String(H.model_id || '').slice(0, 7))}.</p>
    </section>` : ''}`;
};

// Fetched only when the Taiwan panel opens; one request per page load.
let MS_TW_PROMISE = null;
window.TwDirection = {
    load: () => {
        if (!MS_TW_PROMISE) {
            MS_TW_PROMISE = Promise.all([msGet('tw_direction_v1.json'), msGet('tw_direction_history_v1.json')])
                .then(([tw, twh]) => ({ tw, twh }))
                .catch(() => { MS_TW_PROMISE = null; return null; });
        }
        return MS_TW_PROMISE;
    },
    html: (D) => msTwSection(D || {}),
};

// 예측 대상별 보기: the two cross-market engines (미국 → 삼성·하이닉스·코스피,
// 아시아 → 마이크론·샌디스크) share one chip row; only the picked target's
// forecast, validation table and recent forecast-vs-actual are drawn. The
// pick is remembered per viewer (localStorage, best effort).
let MS_XM_TARGET = null;
// 한국 미국 방향성 예측: which direction is shown (per viewer, best effort).
const MS_USKR_DIRS = ['kr_us', 'us_kr', 'us_tw'];
let MS_USKR_DIR = (() => { try { const v = localStorage.getItem('ms_uskr_dir'); return MS_USKR_DIRS.includes(v) ? v : 'kr_us'; } catch (_) { return 'kr_us'; } })();
let MS_TW_DATA = null;  // 미국 → 대만 (TwDirection), fetched when the us_tw side first opens
const MS_XM_ORDER = ['kospi', 'samsung', 'hynix', 'mu', 'sndk'];
const msXmStored = () => { try { return localStorage.getItem('ms_xm_target'); } catch (_) { return null; } };
const msXmStore = (v) => { try { localStorage.setItem('ms_xm_target', v); } catch (_) { /* private mode */ } };

// One line of right/wrong counts: walk-forward record of the best model
// (replayed out of sample) and, separately, live issues since launch.
const msXmHitLine = (best, live, label) => {
    const pct = (h, n) => (n ? `${Math.round((h / n) * 100)}%` : '—');
    if (!best || !best.n) return '';
    const yrs = Object.entries(best.years || {}).sort();
    const last = yrs[yrs.length - 1];
    return `<div class="ms-xm-hit">
        <span class="ms-xm-hit-k">${finEsc(label)}</span>
        <span class="ms-xm-hit-v"><b>${pct(best.hit, best.n)}</b> <small>${msNum(best.hit)}/${msNum(best.n)}일 맞음</small></span>
        ${last ? `<span class="ms-xm-hit-s">${finEsc(last[0])}년 ${pct(last[1][0], last[1][1])}</span>` : ''}
        ${live && live.n ? `<span class="ms-xm-hit-s">실시간 ${live.hit}/${live.n}</span>` : ''}
    </div>`;
};

// 입력 그룹별(산업별) 성적. 라벨은 문서 자신의 groups_ko 를 쓰고, 문서가 채점하지
// 않은 그룹은 0 이 아니라 빈 칸으로 남긴다 -- 성적표에 그럴듯한 숫자가 들어가는
// 것보다 빈 칸이 낫다. gain_vs_first 는 맨 윗줄 그룹 대비 Brier 감소폭이다 --
// 적중률 차이가 아니다. 모델 선택이 Brier 기준이라, 적중률은 더 낮은데 채택되는
// 그룹이 실제로 있다 (삼성 시가, 2026-12: memory_sndk).
const msXmGroupTable = (v, groups, label) => {
    if (!v) return '';
    const hit = v.hit || {}, br = v.brier || {}, gain = v.gain_vs_first || {};
    const keys = Object.keys(groups || {}).filter((g) => Number.isFinite(hit[g]) || Number.isFinite(br[g]));
    if (!keys.length) return '';
    const bestK = (v.best || {}).model;
    const first = keys[0];
    const body = keys.map((g) => {
        const gv = gain[g] || {};
        const sig = Number.isFinite(gv.p) ? (gv.p <= 0.05 ? 'is-sig' : 'is-weak') : '';
        const delta = g === first ? '<small>기준</small>'
            : Number.isFinite(gv.gain)
                ? `${gv.gain >= 0 ? '−' : '+'}${Math.abs(gv.gain).toFixed(4)}${Number.isFinite(gv.p) ? ` <small>p=${gv.p.toFixed(3)}</small>` : ''}`
                : '—';
        return `<tr class="${g === bestK ? 'is-best' : ''}">
            <td class="ms-xg-n">${finEsc(groups[g])}${g === bestK ? ' <span class="ms-xg-tag">채택</span>' : ''}</td>
            <td>${Number.isFinite(hit[g]) ? `${(hit[g] * 100).toFixed(1)}%` : '—'}</td>
            <td>${Number.isFinite(br[g]) ? br[g].toFixed(4) : '—'}</td>
            <td class="${sig}">${delta}</td>
        </tr>`;
    }).join('');
    const meta = [
        v.n ? `${msNum(v.n)}일` : '',
        v.start && v.end ? `${v.start}~${v.end}` : '',
        Number.isFinite(v.base_rate) ? `실제 상승일 비중 ${(v.base_rate * 100).toFixed(1)}%` : '',
    ].filter(Boolean).join(' · ');
    return `<div class="ms-xg-wrap">
        <h5 class="ms-xg-h">${finEsc(label)}${meta ? ` <small>${finEsc(meta)}</small>` : ''}</h5>
        <table class="ms-xg-tbl"><thead><tr><th>입력 그룹</th><th>적중률</th><th>Brier</th><th>Brier 변화<br><small>맨 위 대비</small></th></tr></thead><tbody>${body}</tbody></table>
    </div>`;
};

const msXmarketSection = (D, only) => {
    const U = D.ussk && D.ussk.schema_version === 'us-semis-to-kr-v1' ? D.ussk : null;
    const A = D.asus && D.asus.schema_version === 'asia-semis-to-us-memory-v1' ? D.asus : null;
    const eng = {};
    if (U && U.validation) Object.keys(U.validation).forEach((k) => { eng[k] = { doc: U, v: U.validation[k].long || {}, dir: 'to_kr' }; });
    if (A && A.validation) Object.keys(A.validation).forEach((k) => { eng[k] = { doc: A, v: A.validation[k] || {}, dir: 'to_us' }; });
    const targets = MS_XM_ORDER.filter((k) => eng[k] && (!only || eng[k].dir === only));
    if (!targets.length) return '';
    const stored = msXmStored();
    const t = targets.includes(MS_XM_TARGET) ? MS_XM_TARGET : targets.includes(stored) ? stored : targets[0];
    const E = eng[t];
    const N = { ...((U || {}).names_ko || {}), ...((A || {}).names_ko || {}) };
    const toKr = E.dir === 'to_kr';
    const pc = (x) => (Number.isFinite(x) ? `${Math.round(x * 100)}%` : '—');
    const sg = (x) => (Number.isFinite(x) ? `${x >= 0 ? '+' : ''}${x.toFixed(2)}%` : '—');
    const rows = (E.doc.rows || []).filter((r) => (r.p || {})[t]);
    const last = rows[rows.length - 1];
    const f = last && last.p[t];
    const act = last && (last.actual || {})[t];
    const fs = ((E.doc.forward_score || {})[t]) || {};
    const probRow = (label, up, actual) => {
        if (!Number.isFinite(up)) return '';
        const dir = up >= 0.5 ? '상승' : '하락';
        const ok = Number.isFinite(actual) && actual !== 0 && Math.round(up * 100) !== 50
            ? ((up > 0.5) === (actual > 0) ? ' <span class="fin-up">✓ 맞음</span>' : ' <span class="fin-down">✗ 틀림</span>') : '';
        return `<div class="ms-xm-prob">
            <span class="ms-xm-prob-k">${finEsc(label)}</span>
            <span class="ms-xm-prob-bar"><i class="up" style="width:${(up * 100).toFixed(0)}%"></i><i class="dn" style="width:${(100 - up * 100).toFixed(0)}%"></i></span>
            <span class="ms-xm-prob-v"><b class="${up >= 0.5 ? 'fin-up' : 'fin-down'}">${dir}</b> 상승 ${pc(up)} · 하락 ${pc(1 - up)}${Number.isFinite(actual) ? ` · 실제 ${sg(actual)}${ok}` : ''}</span>
        </div>`;
    };
    const chips = targets.map((k) => `<button class="mm-view-btn ${k === t ? 'on' : ''}" data-ms-xm="${k}">${finEsc(N[k] || k)}</button>`).join('');
    const when = toKr ? '한국 장' : '미국 장';
    // Group scoreboards. The 샌디스크(sndk) block is scored over its own short window,
    // so it gets its own toggle rather than extra rows in the long-history table.
    const groups = E.doc.groups_ko || {};
    const gBody = msXmGroupTable(E.v.opening, groups, '시가 방향') + msXmGroupTable(E.v.closing, groups, '종가 방향');
    const sndkV = (toKr && U && U.validation && U.validation[t] ? U.validation[t].sndk : null) || null;
    const sBody = sndkV ? msXmGroupTable(sndkV.opening, groups, '시가 방향') + msXmGroupTable(sndkV.closing, groups, '종가 방향') : '';
    return `
    <section class="fin-block fin-block-wide">
        <div class="ms-dir-section-head"><h2>예측 대상별 보기</h2><span class="ms-dir-badge is-muted">연구용 · 매매 신호 아님</span></div>
        <div class="co-struct-toggle ms-xm-chips">${chips}</div>
        <h3 class="fin-sub">${finEsc(N[t] || t)} · ${last ? `${finEsc(last.date)} ${when}` : `다음 ${when}`}</h3>
        ${f ? `${probRow('시가 (전일 종가 대비)', f.opening_up, act && act.open_pct)}${probRow('종가 (전일 종가 대비)', f.closing_up, act && act.close_pct)}`
            : `<p class="fin-note">${msMissing(toKr ? '첫 예측은 한국 개장 전(07:30 KST)에 나옵니다' : '첫 예측은 미국 개장 전(18:00 KST)에 나옵니다')}</p>`}
        <h4 class="ms-sub-h">지금까지 얼마나 맞았나</h4>
        ${msXmHitLine((E.v.opening || {}).best, fs.opening, '시가 방향')}
        ${msXmHitLine((E.v.closing || {}).best, fs.closing, '종가 방향')}
        ${gBody ? `<details class="ms-xg"><summary>산업별로 입력을 더하면 어떻게 달라지나</summary>
            <p class="fin-note">아래로 내려갈수록 입력이 늘어납니다. Brier 는 확률이 실제와 얼마나 가까웠는지로, <b>낮을수록 좋습니다</b>. 「Brier 변화」는 맨 윗줄 그룹보다 얼마나 줄었는지(−가 개선)이고, p 가 0.05 이하면 표본 탓으로 보기 어려운 차이입니다. 「채택」은 <b>Brier 기준</b>으로 고른 그룹이라, 적중률이 더 낮은데 채택되기도 합니다.</p>
            ${gBody}</details>` : ''}
        ${sBody ? `<details class="ms-xg"><summary>샌디스크를 더한 효과 (표본 기간이 다름)</summary>
            <p class="fin-note">샌디스크(SNDK)는 2026년에야 따로 거래되기 시작해, 위 표와 <b>표본 기간도 일수도 다릅니다</b>. 두 표의 적중률을 바로 견주지 마세요. 아직 표본이 쌓이는 중이라 차이가 뒤집힐 수 있습니다.</p>
            ${sBody}</details>` : ''}
        <p class="fin-note">${finEsc((E.v.opening || {}).best ? `${(E.v.opening.best.years && Object.keys(E.v.opening.best.years)[0]) || ''}년부터` : '')} 분기마다 그 이전 자료로만 학습한 모델이 이후 날들을 맞힌 기록(정답 일수/전체 일수)이고, 「실시간」은 장이 열리기 전에 실제로 낸 예측의 결과입니다. 확률이 50% 이상이면 상승으로 봅니다. ${toKr ? '매일 07:30 KST' : '매일 18:00 KST'}에 갱신됩니다.</p>
    </section>`;
};

// --- ③ US → KR 관찰 ----------------------------------------------------------
const msUsKr = (D) => {
    const t = D.transmission || {};
    const gs = t.global_spillover || {};
    const a = D.alerts || {};
    const b = D.board || {};
    const ch = t.channels || {};
    const [lvl, dir] = String(t.headline || '').split(':');
    const dirKo = { downside: '하방', upside: '상방', vol_up: '변동성 확대', vol_down: '변동성 축소' }[dir] || dir || '';
    const ev = Array.isArray(t.evidence_us) ? t.evidence_us : [];
    const letf = a.kr_hynix_letf || {};
    const vix = a.us_vix_to_kr || {};
    // `kospi_open30m_prior` is generated by the L3 pipeline.  It contains
    // driver-level return buckets, not a single forecast score.  Keep it
    // driver-level in the UI rather than synthesising a headline statistic.
    const open30m = t.kospi_open30m_prior || {};
    const open30mRows = Object.entries(open30m.channels || {}).map(([symbol, row]) => {
        const down = row?.open30m_us_down || {};
        const baseline = row?.open30m_baseline || {};
        return [
            finEsc(symbol),
            msNum(down.n),
            finPct(down.mean, 2),
            finPct(down.frac_neg),
            msNum(baseline.n),
            finPct(baseline.mean, 2),
            finPct(baseline.frac_neg),
        ];
    });

    const observed = msUskrShowObserved();
    const toggle = `<div class="co-struct-toggle ms-uskr-dir">
        <button class="mm-view-btn ${MS_USKR_DIR === 'kr_us' ? 'on' : ''}" data-ms-uskr-dir="kr_us">🇰🇷🇹🇼 한국·대만 → 🇺🇸 미국</button>
        <button class="mm-view-btn ${MS_USKR_DIR === 'us_kr' ? 'on' : ''}" data-ms-uskr-dir="us_kr">🇺🇸 미국 → 🇰🇷 한국</button>
        <button class="mm-view-btn ${MS_USKR_DIR === 'us_tw' ? 'on' : ''}" data-ms-uskr-dir="us_tw">🇺🇸 미국 → 🇹🇼 대만</button>
    </div>`;
    const krUs = `
    <h2 class="ms-predict-h">한국·대만 → 미국 · 오늘 밤 미국 반도체 방향</h2>
    <div class="ms-flow">${msFlowRow('🇰🇷🇹🇼 아시아 장 마감', '14:30~17:00 KST', '🇺🇸 그날 밤 미국 장', '시가·종가 방향 · 미국 개장 전 확정')}</div>
    ${msXmarketSection(D, 'to_us')}
    ${msKrUsSection(D)}
    ${msKrUsCumSection(D)}
    ${msKrUsHistorySection(D)}`;
    const usKr = `
    ${msUsToKrBlock(D)}
    ${msXmarketSection(D, 'to_kr')}
    ${msDirectionHistorySection(D)}`;
    const usTw = MS_TW_DATA === null ? `<p class="fin-note">미국 → 대만 예측을 불러오는 중…</p>`
        : MS_TW_DATA ? `${msTwSection(MS_TW_DATA)}${msTwCumSection(MS_TW_DATA)}` : `<p class="fin-note">${msMissing('미국 → 대만 예측 파일을 불러오지 못했어요')}</p>`;
    return `
    ${toggle}
    ${MS_USKR_DIR === 'us_kr' ? usKr : MS_USKR_DIR === 'us_tw' ? usTw : krUs}
    ${observed ? `
    <h2 class="ms-predict-h">참고 · 현재 관찰되는 연결 (시험 자료)</h2>
    <section class="fin-block fin-block-wide">
        <h2>현재 관찰되는 US → KR 연결</h2>
        <div class="ms-headline">
            <span class="ms-head-level ${MS_LEVEL_CLASS[lvl] || ''}">${finEsc(gs.headline_ko || t.headline_ko || `${lvl} · ${dirKo}`)}</span>
            <span class="ms-head-meta">기준 ${finEsc(gs.as_of || t.as_of || '')} · 모델 ${finEsc(t.model_version || '')}</span>
        </div>
        ${gs.why_short_ko || t.why_ko ? `<p class="ms-why">${finEsc(gs.why_short_ko || t.why_ko)}</p>` : ''}
        <p class="fin-note ms-warn">
            이는 공개 옵션·가격 데이터에서 잡힌 <strong>현재의 연결 상태</strong>입니다. 미래 수익률·방향을 예측하지 않으며,
            투자 주체나 실제 헤지 목적도 특정하지 않습니다.
        </p>
        ${ev.length ? `
        <h3 class="fin-sub">미국 쪽 실측 근거</h3>
        ${msTable(['심볼', '레짐', '스트레스', 'P/C 거래량', 'P/C OI', '옵션 거래량', '공매 증감'],
            ev.map((e) => [
                `<button class="ms-link" data-ms-modal="ev:${finEsc(e.symbol)}">${finEsc(e.symbol)}</button>`,
                (e.regimes || []).join(', '),
                `<span class="ms-badge ${MS_LEVEL_CLASS[e.stress_level] || ''}">${finEsc(e.stress_level || '')}</span>`,
                Number.isFinite(e.put_call_volume) ? e.put_call_volume.toFixed(2) : '—',
                Number.isFinite(e.put_call_oi) ? e.put_call_oi.toFixed(2) : '—',
                msNum(e.options_total_volume),
                Number.isFinite(e.short_chg_pct) ? `<span class="${e.short_chg_pct >= 0 ? 'fin-down' : 'fin-up'}">${e.short_chg_pct.toFixed(1)}%</span>` : '—',
            ]))}
        <p class="fin-note">P/C = 풋 ÷ 콜입니다. 1보다 크면 그날 풋 거래가 상대적으로 많았다는 관찰값일 뿐, 하락 예측이 아닙니다. 심볼을 누르면 산식이 나옵니다.</p>` : ''}
    </section>

    <section class="fin-block fin-block-wide">
        <h2>연결 채널</h2>
        <div class="ms-channels">
            ${[['downside', '하방'], ['upside', '상방'], ['vol_up', '변동성 확대'], ['vol_down', '변동성 축소']].map(([k, ko]) => {
                const c = ch[k] || {};
                // A single IV level plus call/put volume cannot tell long-vol
                // from short-vol apart -- the engine only fires vol_up/down
                // when a comparable IV-change observation exists, and flags
                // `observable:false` otherwise. Showing "quiet" in that case
                // would read as a judgement the data cannot support.
                const unobservable = (k === 'vol_up' || k === 'vol_down') && c.observable === false;
                return `
                <button class="ms-channel${k === dir ? ' on' : ''}${(c.drivers || []).length ? ' ms-clickable' : ''}"
                        ${(c.drivers || []).length ? `data-ms-modal="ch:${k}"` : 'disabled'}>
                    <span class="ms-ch-name">${finEsc(ko)}</span>
                    <span class="ms-ch-heat">${Number.isFinite(c.heat) ? c.heat.toFixed(1) : '—'}</span>
                    <span class="ms-ch-lv">${unobservable ? '판정 불가' : finEsc(c.level || '—')}</span>
                    ${unobservable && c.unavailable_reason_ko ? `<span class="ms-ch-tick">${finEsc(c.unavailable_reason_ko)}</span>`
                        : (c.kr_tickers || []).length ? `<span class="ms-ch-tick">${c.kr_tickers.map(finEsc).join(' · ')}</span>` : ''}
                </button>`;
            }).join('')}
        </div>
        <p class="fin-note">heat는 미국 쪽 레짐 강도 × 링크 가중의 합입니다. 채널을 누르면 어떤 연결이 얼마나 기여했는지 나옵니다.</p>
    </section>

    <section class="fin-block fin-block-wide">
        <h2>알림 레벨</h2>
        <div class="fin-cards">
            ${msCard('하닉 레버리지 ETF 비율',
                `<span class="ms-badge ${MS_LEVEL_CLASS[letf.today_level] || ''}">${finEsc(letf.today_level || '—')}</span> ${Number.isFinite(letf.today_ratio) ? finPct(letf.today_ratio) : ''}`,
                finEsc(letf.metric_ko || ''), 'alert_letf')}
            ${msCard('US VIX → KR',
                `<span class="ms-badge ${MS_LEVEL_CLASS[vix.latest_level] || ''}">${finEsc(vix.latest_level || '—')}</span>${
                    Number.isFinite(vix.latest_vix) ? ` VIX ${vix.latest_vix.toFixed(1)}` : ''}${
                    Number.isFinite(vix.latest_vix_r) ? ` (${(vix.latest_vix_r * 100).toFixed(1)}%)` : ''}`,
                finEsc(vix.metric_ko || ''), 'alert_vix')}
            ${msCard('US OI 룰 헤드라인',
                `<span class="ms-badge ${MS_LEVEL_CLASS[(b.us_kr_rules || {}).headline_level] || ''}">${finEsc((b.us_kr_rules || {}).headline_level || '—')}</span>`,
                '', null)}
        </div>
        <p class="fin-note">
            VIX 알림은 Cboe 공식 VIX의 전일 대비 변화율입니다 — <strong>풋 미결제약정(OI)이 아닙니다.</strong>
            종목 단위 풋 OI 히스토리가 공개되지 않아 그 임계값은 만들 수 없습니다.
        </p>
    </section>

    ${open30mRows.length ? `
    <section class="fin-block fin-block-wide">
        <h2>장초 30분 관찰 — 미국 하락 버킷</h2>
        ${msTable(['미국 드라이버', '하락 버킷 표본', 'KR 개장 30분 평균', '음수 비율', '전체 표본', '전체 평균', '전체 음수 비율'], open30mRows)}
        <p class="fin-note ms-warn">${finEsc(open30m.proxy || '미국 종가 하락 버킷으로 분류한 수익률 프록시입니다.')}
            옵션 포지션 히스토리나 예측 적중률이 아니며, 드라이버별 표본을 합산해 하나의 신호로 만들지 않습니다.</p>
    </section>` : ''}

    ${(gs.read_ko || []).length || (gs.data_limits_ko || []).length ? `
    <section class="fin-block fin-block-wide">
        ${(gs.read_ko || []).length ? `
        <h3 class="fin-sub">해석 힌트</h3>
        <ul class="fin-list">${gs.read_ko.map((x) => `<li>${finEsc(x)}</li>`).join('')}</ul>` : ''}
        ${(gs.data_limits_ko || []).length ? `
        <h3 class="fin-sub">이 데이터로 할 수 없는 것</h3>
        <ul class="fin-list">${gs.data_limits_ko.map((x) => `<li>${finEsc(x)}</li>`).join('')}</ul>` : ''}
    </section>` : ''}

    <p class="mm-disclaimer">${finEsc(t.disclaimer_ko || '')}</p>` : ''}`;
};

// --- KRX 15007 투자자별 파생 순매수 히스토리 ---------------------------------
// krx_deriv_flow_v1.json (build_krx_deriv_flow.py) carries the full KRX 15007
// investor table -- K200 futures, calls and puts, four investor groups, every
// trading day since 2019 -- as columns in KRX's own unit, 백만원. A null cell
// is a day KRX did not publish or a row whose buy−sell failed to reproduce its
// own net; it stays a gap in the line, never a zero.
const MS_FLOW_INVESTORS = [
    { key: 'foreign', ko: '외국인', color: '#f472b6' },
    { key: 'institution', ko: '기관', color: '#a78bfa' },
    { key: 'retail', ko: '개인', color: '#38bdf8' },
    { key: 'other_corp', ko: '기타법인', color: '#94a3b8' },
];
// Futures nets run to whole 조 a day; option nets are tens of 억. One unit for
// both would print futures as six-digit 억 or options as 0.00조.
const MS_FLOW_PRODUCTS = [
    { key: 'futures', ko: 'K200 선물', div: 1e6, unit: '조', digits: 2 },
    { key: 'options_call', ko: 'K200 콜옵션', div: 100, unit: '억', digits: 0 },
    { key: 'options_put', ko: 'K200 풋옵션', div: 100, unit: '억', digits: 0 },
];
const MS_FLOW_WINDOWS = [['20', '20거래일'], ['60', '60거래일'], ['120', '120거래일'], ['250', '1년'], ['all', '2019~ 전체']];
let MS_FLOW_PRODUCT = 'futures';
let MS_FLOW_WIN = '60';

const msFlowOk = (F) => !!F && F.schema_version === 'krx-deriv-flow-v1'
    && Array.isArray(F.dates) && F.dates.length > 0 && !!F.flow;
const msFlowCol = (F, product, col) => ((F.flow || {})[product] || {})[col] || [];
const msFlowScale = (v, p) => Number.isFinite(v) ? v / p.div : null;
// Rounded before the sign is chosen, so a sub-unit day prints "0", not "-0".
const msFlowFmt = (v, p) => {
    if (!Number.isFinite(v)) return '—';
    const r = Number((v / p.div).toFixed(p.digits));
    return `${r > 0 ? '+' : ''}${(r === 0 ? 0 : r).toLocaleString('ko-KR', { minimumFractionDigits: p.digits, maximumFractionDigits: p.digits })}${p.unit}`;
};
const msSignCls = (v) => !Number.isFinite(v) ? '' : v >= 0 ? 'fin-up' : 'fin-down';
// Sum of the last n observed trading days. Reports how many of those days were
// actually present so a window with a gap never reads as a full one.
const msFlowTail = (arr, n) => {
    const tail = arr.slice(-n);
    const got = tail.filter(Number.isFinite);
    return { sum: got.length ? got.reduce((a, b) => a + b, 0) : null, obs: got.length, n: tail.length };
};

// The 15007 products in the shape the snapshot's detailed_15007 uses, so the
// existing call/put cards and 추이 modal read the full history unchanged.
const msFlowAs15007 = (F, product) => {
    const net = msFlowCol(F, product, 'foreign_net');
    const buy = msFlowCol(F, product, 'foreign_buy');
    const sell = msFlowCol(F, product, 'foreign_sell');
    const mkt = msFlowCol(F, product, 'market_total_buy');
    const partial = new Set((F.partial_days || {})[product] || []);
    const src = 'KRX 15007 투자자별 거래실적 (정규화 이력)';
    const series = F.dates.map((date, i) => {
        if (![net[i], buy[i], sell[i]].every(Number.isFinite)) return null;
        return { date, source: src, quality: partial.has(date) ? 'partial_observed' : 'observed',
            foreign: { buy_krw: buy[i] * 1e6, sell_krw: sell[i] * 1e6, net_krw: net[i] * 1e6 },
            market_total: Number.isFinite(mkt[i]) ? { buy_krw: mkt[i] * 1e6, sell_krw: mkt[i] * 1e6, net_krw: 0 } : null };
    }).filter(Boolean);
    const last = series[series.length - 1];
    if (!last) return null;
    return { ...last, as_of: last.date, series };
};

// Whichever of the two sources is newer wins, per product. The snapshot's own
// block comes from the newest raw CSV folder; the history comes from the
// normalized hive and is usually ahead of it.
const msPick15007 = (D) => {
    const board = ((((D.board || {}).kr || {}).investor_nets || {}).detailed_15007 || {}).products || {};
    const F = D.flow;
    if (!msFlowOk(F)) return board;
    const out = { ...board };
    ['options_call', 'options_put'].forEach((p) => {
        const fp = msFlowAs15007(F, p);
        const bp = board[p];
        if (fp && (!bp || String(fp.as_of) >= String(bp.as_of || ''))) out[p] = fp;
    });
    return out;
};

// Multi-series line / diverging-bar chart on the macro chart geometry. One
// y-axis, zero line always in view, gaps where the source has none.
const msMultiChart = (dates, series, opts = {}) => {
    const n = dates.length;
    const ys = series.filter((s) => !s.tipOnly).flatMap((s) => s.values)
        .concat((opts.hlines || []).map((h) => h.v)).filter(Number.isFinite);
    if (n < 2 || ys.length < 2) return '<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>';
    // Flows are signed, so zero stays on the axis; a price or OI level does
    // not need it (opts.zero === false) and would flatten against it.
    const withZero = opts.zero !== false;
    let lo = Math.min(...ys, ...(withZero ? [0] : [])), hi = Math.max(...ys, ...(withZero ? [0] : []));
    if (lo === hi) { lo -= 1; hi += 1; }
    // Round-number ticks (1/2/5 × 10^k) so zero and the gridlines land on
    // values a reader would say out loud, not 0.44 or -7.20.
    const raw = (hi - lo) / 4;
    const mag = 10 ** Math.floor(Math.log10(raw));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((m) => m >= raw) || raw;
    lo = Math.floor(lo / step) * step;
    hi = Math.ceil(hi / step) * step;
    const x0 = MM_L, x1 = MM_W - MM_R;
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const ticks = [];
    for (let t = lo; t <= hi + step / 2; t += step) ticks.push(Math.abs(t) < step / 1e6 ? 0 : t);
    let marks = '';
    if (opts.bars) {
        // Bars sit in equal slots; the gap disappears once they get too thin
        // to spare it, rather than letting the gap eat the bar.
        // Several series share a slot only when their signs differ (call OI up,
        // put OI drawn as negative), so they never overlap.
        const slot = (x1 - x0) / n;
        const gap = slot > 4 ? 1 : 0;
        const fade = series.length === 1;
        // opts.grouped: same-sign series sit side by side inside the slot
        // instead of on top of each other.
        const k = opts.grouped ? series.length : 1;
        const sub = (slot - gap) / k;
        marks = series.map((s, si) => s.values.map((v, i) => {
            if (!Number.isFinite(v)) return '';
            const y = sy(Math.max(v, 0)), h = Math.max(Math.abs(sy(v) - sy(0)), 0.5);
            const x = x0 + i * slot + gap / 2 + (opts.grouped ? si * sub : 0);
            return `<rect x="${x.toFixed(2)}" y="${y.toFixed(1)}" width="${Math.max(sub, 0.4).toFixed(2)}"
                height="${h.toFixed(1)}" fill="${finEsc(s.color)}" fill-opacity="${fade && v < 0 ? 0.5 : 0.85}"/>`;
        }).join('')).join('');
        if (Number.isInteger(opts.markIndex) && opts.markIndex >= 0 && opts.markIndex < n) {
            const mx = x0 + (opts.markIndex + 0.5) * slot;
            marks += `<line x1="${mx.toFixed(1)}" y1="${MM_T}" x2="${mx.toFixed(1)}" y2="${MM_H - MM_B}" class="ms-mark"/>
                <text x="${(mx + 4).toFixed(1)}" y="${MM_T + 10}" class="ms-mark-tag">${finEsc(opts.markLabel || '')}</text>`;
        }
    } else {
        const sx = (i) => x0 + (i / Math.max(n - 1, 1)) * (x1 - x0);
        marks = (opts.hlines || []).map((h) => `
            <line x1="${x0}" y1="${sy(h.v).toFixed(1)}" x2="${x1}" y2="${sy(h.v).toFixed(1)}" stroke="${finEsc(h.color || '#888')}"
                stroke-dasharray="${h.solid ? '' : '4 3'}" stroke-width="1" vector-effect="non-scaling-stroke"/>
            <text x="${x1 - 4}" y="${(sy(h.v) - 3).toFixed(1)}" class="mm-tick" text-anchor="end" fill="${finEsc(h.color || '#888')}">${finEsc(h.label || '')}</text>`).join('');
        marks += series.filter((s) => !s.tipOnly).map((s) => {
            if (s.dots) {
                return s.values.map((v, i) => Number.isFinite(v)
                    ? `<circle cx="${sx(i).toFixed(1)}" cy="${sy(v).toFixed(1)}" r="4" fill="${finEsc(s.color)}" stroke="#fff" stroke-width="1"/>` : '').join('');
            }
            let d = '', pen = false;
            s.values.forEach((v, i) => {
                if (!Number.isFinite(v)) { pen = false; return; }
                d += `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`;
                pen = true;
            });
            return `<path d="${d}" fill="none" stroke="${finEsc(s.color)}" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`;
        }).join('');
    }
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];
    const payload = { dates, n, bars: !!opts.bars, unit: opts.unit || '', digits: opts.digits ?? 0, signed: opts.signed !== false, abs: !!opts.abs,
        series: series.map((s) => ({ label: s.label, color: s.color, values: s.values.map((v) => Number.isFinite(v) ? v : null),
            ...(s.unit !== undefined ? { unit: s.unit, digits: s.digits ?? 0 } : {}),
            ...(Array.isArray(s.daily) ? { daily: s.daily.map((v) => Number.isFinite(v) ? v : null) } : {}) })) };
    return `
    <div class="mm-chart-box ms-mc-box" data-ms-mc='${finEsc(JSON.stringify(payload))}'>
        <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="${finEsc(opts.label || '시계열')} 차트">
            ${ticks.map((t) => `
                <line x1="${x0}" y1="${sy(t).toFixed(1)}" x2="${x1}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                <text x="${x0 - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(opts.abs ? Math.abs(t) : t)}</text>`).join('')}
            ${(lo < 0 && hi > 0) || (withZero && lo === 0) ? `<line x1="${x0}" y1="${sy(0).toFixed(1)}" x2="${x1}" y2="${sy(0).toFixed(1)}" class="mm-zero"/>` : ''}
            ${marks}
            ${xAt.map((i) => {
                const x = opts.bars ? x0 + (i + 0.5) * (x1 - x0) / n : x0 + (i / Math.max(n - 1, 1)) * (x1 - x0);
                return `<text x="${x.toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
                    text-anchor="${i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle')}">${finEsc(dates[i] || '')}</text>`;
            }).join('')}
            <line class="mm-cross" x1="0" y1="${MM_T}" x2="0" y2="${MM_H - MM_B}" style="display:none"/>
        </svg>
        <div class="mm-tip-box" style="display:none"></div>
        ${series.length > 1 || opts.legend ? `<div class="mm-ma-legend">${series.filter((s) => !s.tipOnly).map((s) => `<span class="mm-ma-key"><i style="background:${finEsc(s.color)}"></i>${finEsc(s.label)}</span>`).join('')}</div>` : ''}
    </div>`;
};

const msWireMultiCharts = (host) => {
    host.querySelectorAll('[data-ms-mc]').forEach((box) => {
        const svg = box.querySelector('svg');
        const cross = box.querySelector('.mm-cross');
        const tip = box.querySelector('.mm-tip-box');
        let P;
        try { P = JSON.parse(box.dataset.msMc); } catch (_) { return; }
        if (!svg || !cross || !tip || !P || !P.n) return;
        const x0 = MM_L, x1 = MM_W - MM_R;
        const hide = () => { cross.style.display = 'none'; tip.style.display = 'none'; };
        svg.addEventListener('mousemove', (e) => {
            const r = svg.getBoundingClientRect();
            if (!r.width) return;
            const vx = (e.clientX - r.left) / r.width * MM_W;
            const t = (vx - x0) / (x1 - x0);
            const i = Math.max(0, Math.min(P.n - 1, P.bars ? Math.floor(t * P.n) : Math.round(t * (P.n - 1))));
            const px = P.bars ? x0 + (i + 0.5) * (x1 - x0) / P.n : x0 + (i / Math.max(P.n - 1, 1)) * (x1 - x0);
            cross.setAttribute('x1', px); cross.setAttribute('x2', px);
            cross.style.display = '';
            const fmt = (v) => Number.isFinite(v)
                ? `${P.signed && v >= 0 ? '+' : ''}${(P.abs ? Math.abs(v) : v).toLocaleString('ko-KR', { minimumFractionDigits: P.digits, maximumFractionDigits: P.digits })}${P.unit}`
                : '관측 없음';
            tip.innerHTML = `<span class="mm-tip-date">${finEsc(P.dates[i] || '')}</span>`
                + P.series.map((s) => `<span class="ms-mc-tip-row"><i style="background:${finEsc(s.color)}"></i>${finEsc(s.label)} <b>${
                    s.unit !== undefined ? (Number.isFinite(s.values[i]) ? `${s.values[i].toLocaleString('ko-KR', { minimumFractionDigits: s.digits, maximumFractionDigits: s.digits })}${s.unit}` : '—')
                        : fmt(s.values[i])}</b>${
                    s.daily ? `<em>당일 ${fmt(s.daily[i])}</em>` : ''}</span>`).join('');
            tip.style.display = '';
            tip.style.left = `${Math.min(Math.max(px / MM_W * 100, 12), 82)}%`;
        });
        svg.addEventListener('mouseleave', hide);
    });
};

const msFlowSection = (D) => {
    const F = D.flow;
    if (!msFlowOk(F)) {
        return `
    <section class="fin-block fin-block-wide">
        <h2>투자자별 K200 파생 순매수 추이</h2>
        <div class="ms-hist-empty"><strong>KRX 15007 이력 파일 없음</strong>
            <p><code>krx_deriv_flow_v1.json</code> 이 아직 배포되지 않았습니다. 일일 워크플로가 krx-month-paste 정규화 이력에서 생성합니다.</p></div>
    </section>`;
    }
    const P = MS_FLOW_PRODUCTS.find((p) => p.key === MS_FLOW_PRODUCT) || MS_FLOW_PRODUCTS[0];
    const total = F.dates.length;
    const n = MS_FLOW_WIN === 'all' ? total : Math.min(total, Number(MS_FLOW_WIN));
    const dates = F.dates.slice(-n);
    const lastDate = F.dates[total - 1];

    // Latest-day board across all three products, 억 throughout so the rows
    // compare directly.
    const eok = (v) => Number.isFinite(v) ? msKrwEok(v * 1e6) : '—';
    const cell = (v) => `<span class="${msSignCls(v)}">${eok(v)}</span>`;
    const tailCell = (arr, k) => {
        const t = msFlowTail(arr, k);
        return `<span class="${msSignCls(t.sum)}">${eok(t.sum)}</span>${t.obs < t.n ? ` <span class="ms-q">${t.obs}/${t.n}일</span>` : ''}`;
    };
    const boardRows = MS_FLOW_PRODUCTS.map((p) => {
        const col = (inv) => msFlowCol(F, p.key, `${inv}_net`);
        const last = (inv) => col(inv)[total - 1];
        return [`${finEsc(p.ko)} <button class="mm-view-btn" data-ms-modal="flow_hist:${p.key}">추이</button>`,
            cell(last('foreign')), finEsc(msRankLabel(col('foreign'), last('foreign')) || '—'),
            tailCell(col('foreign'), 5), tailCell(col('foreign'), 20),
            cell(last('institution')), cell(last('retail')), cell(last('other_corp'))];
    });

    // Cumulative net from the window's first day. A missing day is a gap in
    // the line; the running total carries across it rather than restarting.
    const cumSeries = MS_FLOW_INVESTORS.map((inv) => {
        const raw = msFlowCol(F, P.key, `${inv.key}_net`).slice(-n);
        let acc = 0;
        return { label: inv.ko, color: inv.color, daily: raw.map((v) => msFlowScale(v, P)),
            values: raw.map((v) => { if (!Number.isFinite(v)) return null; acc += v; return msFlowScale(acc, P); }) };
    });
    // Days that dominate the window. A cumulative line is only as readable as
    // its biggest steps -- one block-sized day can outweigh a month -- so the
    // window's largest foreign days are listed with their counterparties and
    // a multiple of the product's usual (2019~ median) day.
    const fAll = msFlowCol(F, P.key, 'foreign_net');
    const absSorted = fAll.filter(Number.isFinite).map(Math.abs).sort((a, b) => a - b);
    const typical = absSorted.length ? absSorted[Math.floor(absSorted.length / 2)] : null;
    const bigDays = F.dates.map((d, i) => i).slice(-n)
        .filter((i) => Number.isFinite(fAll[i]))
        .sort((a, b) => Math.abs(fAll[b]) - Math.abs(fAll[a]))
        .slice(0, 5)
        .map((i) => [
            finEsc(F.dates[i]),
            ...MS_FLOW_INVESTORS.slice(0, 3).map((inv) => {
                const v = msFlowCol(F, P.key, `${inv.key}_net`)[i];
                return `<span class="${msSignCls(v)}">${msFlowFmt(v, P)}</span>`;
            }),
            msKrwEokLevel(Number.isFinite(msFlowCol(F, P.key, 'market_total_buy')[i]) ? msFlowCol(F, P.key, 'market_total_buy')[i] * 1e6 : null),
            typical ? `${(Math.abs(fAll[i]) / typical).toFixed(0)}배` : '—',
        ]);
    const foreignDaily = msFlowCol(F, P.key, 'foreign_net').slice(-n).map((v) => msFlowScale(v, P));

    const front = F.futures_front || {};
    const closeW = (front.close || []).slice(-n);
    const oiW = (front.open_interest || []).slice(-n);

    const recent = F.dates.map((d, i) => i).slice(-10).reverse().map((i) => [
        finEsc(F.dates[i]),
        ...MS_FLOW_INVESTORS.map((inv) => {
            const v = msFlowCol(F, P.key, `${inv.key}_net`)[i];
            return `<span class="${msSignCls(v)}">${msFlowFmt(v, P)}</span>`;
        }),
        ...(P.key === 'futures' ? [
            Number.isFinite((front.close || [])[i]) ? front.close[i].toFixed(2) : '—',
            Number.isFinite((front.open_interest || [])[i]) ? `${msNum(front.open_interest[i])}계약` : '—',
        ] : []),
    ]);
    const missing = (F.missing_trading_days || []).map((m) => m.date).filter(Boolean);

    return `
    <section class="fin-block fin-block-wide">
        <h2>투자자별 K200 파생 순매수 추이 · KRX 15007</h2>
        <p class="fin-lead">KRX 「투자자별 거래실적」 일별 거래대금 기준 순매수(매수−매도)입니다. ${finEsc(F.range?.start || '')} ~ ${finEsc(lastDate)} · ${msNum(total)}거래일.
            최근 거래일 ${finEsc(lastDate)}.</p>
        ${msStaleNote('KRX 15007 투자자별 수급', (F.last_dates || {}).flow || lastDate)}
        ${msTable(['상품 (억원)', '외국인 당일', '2019~ 위치', '외국인 5일 합', '외국인 20일 합', '기관 당일', '개인 당일', '기타법인 당일'], boardRows)}
        <p class="fin-note">2019~ 위치: 같은 상품의 외국인 일별 순매수 ${msNum(total)}거래일 분포에서 오늘 값이 놓인 자리입니다 (상위 = 순매수 쪽 극단).</p>

        <div class="ms-flow-controls">
            <div class="mm-tabs ms-flow-tabs" role="group" aria-label="상품">
                ${MS_FLOW_PRODUCTS.map((p) => `<button class="mm-tab ${p.key === P.key ? 'on' : ''}" data-ms-flow-product="${p.key}">${finEsc(p.ko)}</button>`).join('')}
            </div>
            ${msWinBar('ms-flow-win', MS_FLOW_WIN)}
        </div>

        <h3 class="fin-sub">${finEsc(P.ko)} · 주체별 누적 순매수 (${finEsc(dates[0])} = 0 에서 시작, ${P.unit}원)</h3>
        ${msMultiChart(dates, cumSeries, { unit: P.unit, digits: P.digits, label: `${P.ko} 누적 순매수` })}
        <p class="fin-note">누적은 선택한 기간의 첫날을 0으로 두고 더합니다. 그래서 기간(20·60·120일…)을 바꾸면 같은 날짜의 누적 수준은 달라지고,
            하루 사이의 계단 높이(그날 순매수)는 그대로입니다. 차트에 마우스를 올리면 누적과 함께 당일 값이 나옵니다.</p>
        ${bigDays.length ? `
        <h3 class="fin-sub">이 기간 외국인 순매수가 가장 컸던 날 · ${finEsc(P.ko)}</h3>
        ${msTable(['날짜', ...MS_FLOW_INVESTORS.slice(0, 3).map((i) => i.ko), '시장 전체 거래대금', '평소 대비'], bigDays)}
        <p class="fin-note">평소 대비 = 그날 외국인 순매수 절댓값 ÷ 2019년 이후 같은 상품의 일별 절댓값 중앙값(${typical ? msFlowFmt(typical, P).replace('+', '') : '—'}).
            한쪽이 크게 사고 다른 주체가 거의 같은 금액을 판 날은 한 번에 체결된 대량 거래일 가능성이 큽니다 — 원자료에서 확인되는 사실은 주체별 금액까지입니다.</p>` : ''}

        <h3 class="fin-sub">${finEsc(P.ko)} · 외국인 일별 순매수 (${P.unit}원)</h3>
        ${msMultiChart(dates, [{ label: '외국인', color: MS_FLOW_INVESTORS[0].color, values: foreignDaily }],
            { bars: true, unit: P.unit, digits: P.digits, label: `${P.ko} 외국인 일별 순매수` })}

        ${P.key === 'futures' ? `
        <h3 class="fin-sub">K200 선물 최근월물 종가 (정규장)</h3>
        ${msMultiChart(dates, [{ label: '종가', color: '#e2e8f0', values: closeW }],
            { zero: false, signed: false, digits: 2, label: 'K200 선물 최근월물 종가' })}
        <h3 class="fin-sub">K200 선물 최근월물 미결제약정 (시장 전체, 계약)</h3>
        ${msMultiChart(dates, [{ label: '미결제약정', color: '#94a3b8', values: oiW }],
            { zero: false, signed: false, unit: '계약', label: 'K200 선물 최근월물 미결제약정' })}
        <p class="fin-note">${finEsc(front.scope_ko || '시장 전체 미결제약정이며 외국인 보유분이 아닙니다.')} 분기 만기(3·6·9·12월) 롤오버 날 최근월물이 바뀌며 OI가 급변합니다.</p>` : ''}

        <h3 class="fin-sub">최근 10거래일 · ${finEsc(P.ko)}</h3>
        ${msTable(['날짜', ...MS_FLOW_INVESTORS.map((i) => i.ko), ...(P.key === 'futures' ? ['최근월 종가', '미결제약정'] : [])], recent)}

        <p class="fin-note ms-warn">순매수는 당일 거래 흐름입니다. 미결제약정·보유 포지션·신규/청산 구분·헤지 의도가 아니며 다음 방향을 예측하지 않습니다.
            네 주체 순매수의 합은 0이라, 한 주체의 매수는 다른 주체의 매도입니다. 옵션은 프리미엄 거래대금이며 계약 수·델타가 아닙니다.</p>
        <p class="fin-note">출처 ${finEsc((F.source || {}).flow || 'KRX 15007')}${P.key === 'futures' ? ` · ${finEsc((F.source || {}).futures_front || '')}` : ''}.
            휴장일은 날짜가 없고, 매수−매도≠순매수인 행은 비웁니다.${missing.length ? ` 미수집 거래일: ${missing.map(finEsc).join(', ')}.` : ''}
            ${((F.partial_days || {})[P.key] || []).length ? ` 부분 관측 ${F.partial_days[P.key].length}일은 값 없이 비어 있습니다.` : ''}
            생성 ${finEsc(F.generated_at || '—')}.</p>
    </section>`;
};

// --- 수집 지연 ----------------------------------------------------------------
// KRX publishes a trading day overnight and the Action picks it up the next
// morning, so one weekday of lag is normal. From three weekdays on, the block
// says so -- and keeps drawing everything up to its last observed day, since
// the builder never drops published history when a source stops. Holidays are
// not modelled, which is why the threshold leaves room for a long weekend.
const MS_STALE_WEEKDAYS = 3;
const msKstToday = () => new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
const msWeekdayLag = (from, to) => {
    const d = new Date(`${from}T00:00:00Z`);
    const end = new Date(`${to}T00:00:00Z`);
    if (Number.isNaN(d.getTime()) || Number.isNaN(end.getTime())) return 0;
    let n = 0;
    d.setUTCDate(d.getUTCDate() + 1);
    for (let guard = 0; d < end && guard < 5000; guard++) {
        const w = d.getUTCDay();
        if (w !== 0 && w !== 6) n++;
        d.setUTCDate(d.getUTCDate() + 1);
    }
    return n;
};
const msStaleNote = (label, last) => {
    if (!last) return '';
    const lag = msWeekdayLag(last, msKstToday());
    if (lag < MS_STALE_WEEKDAYS) return '';
    return `<p class="ms-stale"><strong>수집 멈춤</strong> · ${finEsc(label)} 마지막 관측 ${finEsc(last)} (평일 기준 ${lag}일 전, 공휴일 미반영).
        아래 표와 차트는 ${finEsc(last)}까지의 과거 데이터이며, 수집이 재개되면 이어서 갱신됩니다.</p>`;
};

// Where a value sits in its own 2019~ distribution. Twenty observations is the
// floor below which a percentile is noise.
const msRankLabel = (arr, v) => {
    const xs = (arr || []).filter(Number.isFinite);
    if (!Number.isFinite(v) || xs.length < 20) return '';
    const below = xs.filter((x) => x < v).length / xs.length;
    const atOrBelow = xs.filter((x) => x <= v).length / xs.length;
    return below >= 0.5 ? `상위 ${Math.max(1, Math.round((1 - below) * 100))}%` : `하위 ${Math.max(1, Math.round(atOrBelow * 100))}%`;
};

const msWinN = (win, total) => win === 'all' ? total : Math.min(total, Number(win));
const msWinBar = (attr, cur) => `
    <div class="ms-hist-period" role="group" aria-label="표시 기간">
        ${MS_FLOW_WINDOWS.map(([id, ko]) => `<button class="mm-tab ${id === cur ? 'on' : ''}" data-${attr}="${id}">${finEsc(ko)}</button>`).join('')}
    </div>`;

// 15007 market totals as activity-log-shaped rows, so the existing 거래대금
// cards open a 2019~ trend instead of the few weeks the activity log holds.
let MS_FLOW_ACT_CACHE = null;
const msFlowActivityRows = () => {
    const F = (MS_DATA || {}).flow;
    if (!msFlowOk(F)) return null;
    if (MS_FLOW_ACT_CACHE && MS_FLOW_ACT_CACHE.F === F) return MS_FLOW_ACT_CACHE.rows;
    const f = msFlowCol(F, 'futures', 'market_total_buy');
    const c = msFlowCol(F, 'options_call', 'market_total_buy');
    const p = msFlowCol(F, 'options_put', 'market_total_buy');
    const krw = (v) => Number.isFinite(v) ? v * 1e6 : null;
    const rows = F.dates.map((date, i) => ({ date, flow15007: true, quality: 'observed',
        source: 'KRX 15007 시장 전체 거래대금',
        fut_tv: krw(f[i]), call_tv: krw(c[i]), put_tv: krw(p[i]),
        pc_tv: Number.isFinite(p[i]) && c[i] > 0 ? p[i] / c[i] : null }))
        .filter((r) => [r.fut_tv, r.call_tv, r.put_tv].some(Number.isFinite));
    MS_FLOW_ACT_CACHE = { F, rows: rows.length ? rows : null };
    return MS_FLOW_ACT_CACHE.rows;
};

// Per-investor net history for one product, in that product's display unit.
const msFlowHistSpecs = (F, product) => {
    const P = MS_FLOW_PRODUCTS.find((x) => x.key === product) || MS_FLOW_PRODUCTS[0];
    const partial = new Set((F.partial_days || {})[product] || []);
    const cols = Object.fromEntries(MS_FLOW_INVESTORS.map((inv) => [inv.key, msFlowCol(F, product, `${inv.key}_net`)]));
    const rows = F.dates.map((date, i) => ({ date, i, quality: partial.has(date) ? 'partial_observed' : 'observed',
        source: 'KRX 15007 투자자별 거래실적' }));
    return MS_FLOW_INVESTORS.slice(0, 3).map((inv) => ({ rows, label: `${P.ko} ${inv.ko} 순매수`, unit: P.unit,
        pick: (r) => msFlowScale(cols[inv.key][r.i], P) }));
};

// --- K200 옵션 최근월물 미결제약정 (15018) ------------------------------------
const MS_CALL_COLOR = '#fbbf24';
const MS_PUT_COLOR = '#818cf8';
const MS_PX_COLOR = '#e2e8f0';
let MS_OI_WIN = '120';

const msOptionOiSection = (D) => {
    const F = D.flow;
    const O = msFlowOk(F) ? F.option_oi : null;
    if (!O || !Array.isArray(O.call_oi)) return '';
    const last = (F.last_dates || {}).option_oi;
    const li = F.dates.lastIndexOf(last);
    if (li < 0) return '';
    const total = li + 1;
    const n = msWinN(MS_OI_WIN, total);
    const from = total - n;
    const dates = F.dates.slice(from, total);
    const win = (arr) => (arr || []).slice(from, total);
    const front = F.futures_front || {};
    const iv = O.atm_iv[li];
    const pc = O.pc_oi[li];

    const prof = O.profile || {};
    const strikes = (prof.strikes || []);
    const fClose = prof.futures_close;
    let markIndex = null;
    if (Number.isFinite(fClose) && strikes.length) {
        markIndex = strikes.reduce((best, r, i) => Math.abs(r[0] - fClose) < Math.abs(strikes[best][0] - fClose) ? i : best, 0);
    }
    const strikeLabel = (v) => Number.isFinite(v) ? v.toLocaleString('ko-KR', { maximumFractionDigits: 1 }) : '—';

    return `
    <section class="fin-block fin-block-wide">
        <h2>K200 옵션 미결제약정 · 최근월물 체인 (KRX 15018)</h2>
        <p class="fin-lead">최근월물 ${finEsc(O.expiry[li] || '—')} 전 행사가의 시장 전체 미결제약정입니다. 기준일 ${finEsc(last)}.</p>
        ${msStaleNote('옵션 미결제약정', last)}
        <div class="fin-cards">
            ${msCard('콜 미결제약정 합계', Number.isFinite(O.call_oi[li]) ? `${msNum(O.call_oi[li])}계약` : '—',
                `최대 OI 행사가 ${strikeLabel(O.call_wall[li])}`, 'oi_hist:totals')}
            ${msCard('풋 미결제약정 합계', Number.isFinite(O.put_oi[li]) ? `${msNum(O.put_oi[li])}계약` : '—',
                `최대 OI 행사가 ${strikeLabel(O.put_wall[li])}`, 'oi_hist:totals')}
            ${msCard('풋/콜 OI 비율', Number.isFinite(pc) ? pc.toFixed(2) : '—',
                Number.isFinite(pc) ? `2019~ 분포 ${msRankLabel(O.pc_oi.slice(0, total), pc) || '—'}` : msMissing('콜·풋 OI 필요'), 'oi_hist:pc')}
            ${msCard('ATM 내재변동성', Number.isFinite(iv) ? `${iv.toFixed(1)}%` : '—',
                Number.isFinite(iv) ? `행사가 ${strikeLabel(O.atm_strike[li])} · 2019~ 분포 ${msRankLabel(O.atm_iv.slice(0, total), iv) || '—'}`
                    : msMissing('만기일이거나 호가 없음 — 산출 안 함'), 'oi_hist:iv')}
        </div>

        ${strikes.length ? `
        <h3 class="fin-sub">행사가별 미결제약정 · ${finEsc(prof.date || '')} · ${finEsc(prof.expiry || '')} (위: 콜, 아래: 풋)</h3>
        ${msMultiChart(strikes.map((r) => strikeLabel(r[0])),
            [{ label: '콜 OI', color: MS_CALL_COLOR, values: strikes.map((r) => r[1]) },
             { label: '풋 OI', color: MS_PUT_COLOR, values: strikes.map((r) => Number.isFinite(r[2]) ? -r[2] : null) }],
            { bars: true, abs: true, signed: false, unit: '계약', legend: true, markIndex,
              markLabel: Number.isFinite(fClose) ? `선물 ${fClose.toFixed(2)}` : '', label: '행사가별 미결제약정' })}
        <p class="fin-note">선물 종가 ±15% 행사가만 그립니다. 미결제약정은 매수·매도 양쪽이 같이 보유한 계약이라 방향이 없습니다 — 콜 OI가 많다고 상승 베팅이 많은 것이 아닙니다.</p>` : ''}

        <div class="ms-flow-controls">
            <span class="ms-sub-h">추이 · ${finEsc(dates[0])} ~ ${finEsc(last)}</span>
            ${msWinBar('ms-oi-win', MS_OI_WIN)}
        </div>
        <h3 class="fin-sub">최대 OI 행사가와 선물 최근월물 종가</h3>
        ${msMultiChart(dates, [
            { label: '콜 최대 OI 행사가', color: MS_CALL_COLOR, values: win(O.call_wall) },
            { label: '풋 최대 OI 행사가', color: MS_PUT_COLOR, values: win(O.put_wall) },
            { label: '선물 종가', color: MS_PX_COLOR, values: win(front.close) },
        ], { zero: false, signed: false, digits: 1, label: '최대 OI 행사가와 선물 종가' })}
        <h3 class="fin-sub">풋/콜 미결제약정 비율</h3>
        ${msMultiChart(dates, [{ label: '풋/콜 OI', color: MS_PUT_COLOR, values: win(O.pc_oi) }],
            { zero: false, signed: false, digits: 2, label: '풋/콜 OI 비율' })}
        <h3 class="fin-sub">ATM 내재변동성 (%)</h3>
        ${msMultiChart(dates, [{ label: 'ATM IV', color: MS_CALL_COLOR, values: win(O.atm_iv) }],
            { zero: false, signed: false, digits: 1, unit: '%', label: 'ATM 내재변동성' })}

        <p class="fin-note ms-warn">${finEsc(O.scope_ko || '시장 전체 미결제약정이며 외국인 보유분이 아닙니다.')}
            만기일에는 KRX가 미결제약정을 공시하지 않아 그날은 비어 있고, 다음 날 최근월물이 바뀌어 OI 합계와 최대 OI 행사가가 새 월물 기준으로 다시 시작합니다. 최대 OI 행사가는 거래가 몰린 자리일 뿐 지지·저항을 보장하지 않습니다.
            ATM IV는 KRX 공시 내재변동성(선물 종가에 가장 가까운 행사가의 콜·풋 평균)이며, 잔존가치가 없는 만기일은 비웁니다.</p>
        <p class="fin-note">출처 ${finEsc((F.source || {}).option_oi || 'KRX 15018')} · 관측 ${msNum(O.call_oi.filter(Number.isFinite).length)}거래일.</p>
    </section>`;
};

// --- 프로그램매매 (12012) -----------------------------------------------------
const MS_PROG_TYPES = [
    { key: 'arbitrage', ko: '차익', color: MS_CALL_COLOR },
    { key: 'non_arbitrage', ko: '비차익', color: '#38bdf8' },
    { key: 'total', ko: '전체', color: MS_PX_COLOR },
];
let MS_PROG_WIN = '60';

const msProgramSection = (D) => {
    const F = D.flow;
    const G = msFlowOk(F) ? F.program : null;
    if (!G || !Array.isArray(G.dates) || !G.dates.length) return '';
    const total = G.dates.length;
    const n = msWinN(MS_PROG_WIN, total);
    const dates = G.dates.slice(-n);
    const last = G.dates[total - 1];
    const col = (t) => (G[`${t}_net`] || []);
    const JO = { div: 1e6, unit: '조', digits: 2 };
    // The hive has long uncollected stretches, so N points here can span far
    // more than N trading days. Say how many of the window's trading days
    // (from the K200 calendar) were actually collected.
    const cal = F.dates.filter((d) => d >= dates[0] && d <= last);
    const have = new Set(dates);
    const covered = cal.filter((d) => have.has(d)).length;

    // Daily, not cumulative (user decision 2026-11-26): 차익·비차익 side by
    // side; 전체 is their sum, so it is in the cards and table only.
    const daily = MS_PROG_TYPES.filter((t) => t.key !== 'total').map((t) => ({ label: t.ko, color: t.color,
        values: col(t.key).slice(-n).map((v) => (Number.isFinite(v) ? v / JO.div : null)) }));
    const recent = G.dates.map((d, i) => i).slice(-10).reverse().map((i) => [
        finEsc(G.dates[i]),
        ...MS_PROG_TYPES.map((t) => { const v = col(t.key)[i]; return `<span class="${msSignCls(v)}">${msKrwEok(Number.isFinite(v) ? v * 1e6 : null)}</span>`; }),
    ]);
    const tail = (k) => msFlowTail(col('total'), k);
    const t5 = tail(5);

    return `
    <section class="fin-block fin-block-wide">
        <h2>프로그램매매 · 유가증권시장 (KRX 12012)</h2>
        <p class="fin-lead">차익(선물·현물 가격차를 이용한 바스켓)과 비차익(지수 바스켓) 프로그램의 현물 순매수입니다. 마지막 관측 ${finEsc(last)}.</p>
        ${msStaleNote('프로그램매매', last)}
        <div class="fin-cards">
            ${MS_PROG_TYPES.map((t) => {
                const v = col(t.key)[total - 1];
                return msCard(`${t.ko} 순매수`, `<span class="${msSignCls(v)}">${msKrwEok(Number.isFinite(v) ? v * 1e6 : null)}</span>`,
                    `${finEsc(last)} · 2019~ 수집일 중 ${msRankLabel(col(t.key), v) || '—'}`, null);
            }).join('')}
            ${msCard('전체 최근 5개 수집일 합', `<span class="${msSignCls(t5.sum)}">${msKrwEok(Number.isFinite(t5.sum) ? t5.sum * 1e6 : null)}</span>`,
                `${finEsc(G.dates[Math.max(0, total - 5)])} ~ ${finEsc(last)}`, null)}
        </div>
        <div class="ms-flow-controls">
            <span class="ms-sub-h">수집일 ${msNum(dates.length)}개 · ${finEsc(dates[0])} ~ ${finEsc(last)} · 이 구간 거래일 ${msNum(cal.length)}일 중 ${msNum(covered)}일 수집</span>
            ${msWinBar('ms-prog-win', MS_PROG_WIN)}
        </div>
        <h3 class="fin-sub">일별 순매수 (조원) · <span style="color:${MS_CALL_COLOR}">■ 차익</span> / <span style="color:#38bdf8">■ 비차익</span></h3>
        ${msMultiChart(dates, daily, { bars: true, grouped: true, unit: '조', digits: 2, label: '프로그램매매 일별 순매수' })}
        <h3 class="fin-sub">최근 10개 수집일</h3>
        ${msTable(['날짜', ...MS_PROG_TYPES.map((t) => t.ko)], recent)}
        <p class="fin-note ms-warn">수집된 날만 그립니다 — 빈 기간은 가로축에서 압축됩니다.
            전 기간 수집률 ${Number.isFinite(G.coverage_pct) ? `${G.coverage_pct.toFixed(0)}%` : '—'}. 프로그램매매는 현물 주식 거래이며 파생 포지션이 아닙니다.</p>
        <p class="fin-note">출처 ${finEsc((F.source || {}).program || 'KRX 12012')}.</p>
    </section>`;
};

// --- 코스피200 커버드콜 공급 (covered_call_supply_v1.json) --------------------
// The mirror image of the leveraged-ETF rebalancing views: covered-call ETFs
// write KOSPI 200 calls on a schedule printed in the name of the index each
// tracks. Fund size is observed (market cap); the call notional is an
// estimate from that published rule, never an observed order.
// The KRX seed is sparse (2023 and mid-2026 days only), so the full span
// compresses years into a few points; the default window is recent days.
let MS_CC_WIN = '60';
const MS_CC_RULE_KO = (r) => {
    if (!r) return '—';
    const tenor = r.tenor === 'weekly' ? '위클리' : '월물';
    if (r.kind === 'target_premium') return `${tenor} · 연 ${r.target_premium_pct}% 프리미엄 목표 (커버 비율 변동)`;
    if (r.kind === 'fixed_coverage') return `${tenor} · 커버 ${r.coverage_pct}% · ${r.otm_pct ? `${r.otm_pct}% OTM` : 'ATM'}${r.mixed_with_bonds ? ' · 채권혼합' : ''}`;
    return '규칙 미확인';
};

const msCoveredCallSection = (D) => {
    const C = D.cc;
    if (!C || C.schema_version !== 'covered-call-supply-v1' || !(C.history || []).length) return '';
    const hist = C.history;
    const L = hist[hist.length - 1];
    // Outside "전체", start after the last gap of more than 45 calendar days, so
    // a 2023 seed point is not joined to 2026 across a compressed axis.
    const gapStart = (() => {
        for (let i = hist.length - 1; i > 0; i--) {
            if ((Date.parse(hist[i].date) - Date.parse(hist[i - 1].date)) / 864e5 > 45) return i;
        }
        return 0;
    })();
    const recent = MS_CC_WIN === 'all' ? hist : hist.slice(gapStart);
    const n = msWinN(MS_CC_WIN, recent.length);
    const win = recent.slice(-n);
    // Four weeks back on the observed axis, or the nearest earlier observation.
    const back = (() => {
        const t = new Date(`${L.date}T00:00:00Z`); t.setUTCDate(t.getUTCDate() - 28);
        const cut = t.toISOString().slice(0, 10);
        return [...hist].reverse().find((h) => h.date <= cut) || null;
    })();
    const chg = back && back.total_mcap_krw ? (L.total_mcap_krw / back.total_mcap_krw - 1) * 100 : null;
    const prods = C.products || [];
    const top = prods.slice(0, 4);
    const COLORS = ['#38bdf8', '#fbbf24', '#a78bfa', '#94a3b8'];
    const jo = (v) => Number.isFinite(v) ? `${(v / 1e12).toFixed(2)}조` : '—';
    // Gaps between observations stay gaps: the seed history is sparse KRX days,
    // then one point per trading day once the daily job appends.
    const series = [{ label: '합계', color: '#e2e8f0', values: win.map((h) => msToJo(h.total_mcap_krw)) },
        ...top.map((p, i) => ({ label: p.name, color: COLORS[i], values: win.map((h) => msToJo((h.by_ticker || {})[p.ticker])) }))];
    const ov = (C.overseas || [])[0];
    return `
    <section class="fin-block fin-block-wide">
        <h2>코스피200 커버드콜 공급 (국내 ETF · 추정)</h2>
        <p class="fin-lead">코스피200 커버드콜 ETF는 추종 지수에 적힌 규칙대로 매주·매월 코스피200 콜을 팝니다.
            레버리지 ETF의 일일 리밸런싱과 반대로, 변동성을 <strong>파는</strong> 쪽의 정기 공급입니다. 기준일 ${finEsc(L.date)}.</p>
        ${msStaleNote('커버드콜 ETF 규모', L.date)}
        <div class="fin-cards">
            ${msCard('국내 K200 커버드콜 ETF 시총', jo(L.total_mcap_krw),
                `${prods.length}개 상품${chg === null ? '' : ` · ${finEsc(back.date)} 대비 <span class="${chg >= 0 ? 'fin-up' : 'fin-down'}">${chg >= 0 ? '+' : ''}${chg.toFixed(1)}%</span>`}`, null)}
            ${msCard('고정 커버 상품 · 주당 콜 매도 명목', jo(L.est_fixed_call_notional_per_week_krw),
                Number.isFinite(L.est_fixed_call_contracts_per_week) ? `약 ${msNum(L.est_fixed_call_contracts_per_week)}계약/주 · 코스피200 ${msNum(L.k200, 2)} 기준 (추정)` : '추정', null)}
            ${msCard('타겟 프리미엄 상품 · 주당 필요 프리미엄', msKrwEokLevel(L.est_target_premium_per_week_krw),
                '연 목표% × 시총 ÷ 52 (추정) · 커버 비율은 IV에 따라 바뀜', null)}
        </div>
        <div class="ms-flow-controls">
            <span class="ms-sub-h">시총 추이 · 관측 ${msNum(win.length)}일 (${finEsc(win[0].date)} ~ ${finEsc(L.date)}) · 관측된 날만 이어 그림</span>
            ${msWinBar('ms-cc-win', MS_CC_WIN)}
        </div>
        ${msMultiChart(win.map((h) => h.date), series, { zero: false, signed: false, unit: '조', digits: 2, label: '코스피200 커버드콜 ETF 시가총액' })}
        <h3 class="fin-sub">상품별 규칙과 규모</h3>
        ${msTable(['상품', '콜 매도 규칙 (지수 이름 기준)', '시총', '주당 콜 매도 명목 (추정)'],
            prods.map((p) => {
                const m = (L.by_ticker || {})[p.ticker];
                const r = p.rule || {};
                let est = '—';
                if (Number.isFinite(m) && r.kind === 'fixed_coverage') {
                    const v = m * r.coverage_pct / 100 / (r.tenor === 'weekly' ? 1 : 52 / 12);
                    est = jo(v);
                } else if (Number.isFinite(m) && r.kind === 'target_premium') {
                    est = `프리미엄 ${msKrwEokLevel(m * r.target_premium_pct / 100 / 52)}`;
                }
                return [`${finEsc(p.name)} <span class="ms-q">${finEsc(p.ticker)}</span>`, finEsc(MS_CC_RULE_KO(r)), jo(m), est];
            }))}
        ${ov ? `<h3 class="fin-sub">해외 · ${finEsc(ov.ticker)} ${finEsc(ov.name)}</h3>
        <p class="fin-note">${finEsc(ov.listed)} 상장 · ${finEsc(ov.structure_ko)} · ${finEsc(ov.distribution_ko)} · 보수 ${ov.fee_pct}% · ${finEsc(ov.coverage_ko)}.
            선물 다리는 위 「외국인 KOSPI200 파생 수급」의 선물 매수로, 콜 다리는 KRX 상장 옵션을 쓴다면 외국인 콜 매도로 잡힙니다.
            일별 운용자산 소스가 아직 없어 규모는 계산하지 않습니다. 출처 ${finEsc(ov.source_ko)}.</p>` : ''}
        <p class="fin-note ms-warn">${(C.notes_ko || []).map(finEsc).join(' ')}</p>
    </section>`;
};

// Monthly KOSPI 200 option expiry (2nd Thursday) and the days around it:
// where a monthly call writer rolls, IV and call flow should show it.
// Weekly expiries are not in the published chain, so they are not listed.
const msSecondThursday = (y, m) => {
    const d = new Date(Date.UTC(y, m, 1));
    const off = (4 - d.getUTCDay() + 7) % 7;
    return new Date(Date.UTC(y, m, 1 + off + 7)).toISOString().slice(0, 10);
};
const msExpiryEventSection = (D) => {
    const F = D.flow;
    if (!msFlowOk(F) || !F.option_oi) return '';
    const ds = F.dates;
    const at = new Map(ds.map((d, i) => [d, i]));
    const iv = F.option_oi.atm_iv || [];
    const cf = msFlowCol(F, 'options_call', 'foreign_net');
    const ci = msFlowCol(F, 'options_call', 'institution_net');
    const last = ds[ds.length - 1];
    const [ly, lm] = last.split('-').map(Number);
    // Date.UTC normalises negative months, so this walks back across years.
    const months = Array.from({ length: 10 }, (_, k) => {
        const d = new Date(Date.UTC(ly, lm - 1 - k, 1));
        return msSecondThursday(d.getUTCFullYear(), d.getUTCMonth());
    });
    const chart = { d: [], iv: [], f: [], ins: [] };
    const rows = months.map((exp) => {
        // KRX moves the expiry to the prior trading day on a holiday: take the
        // last observed day on or before the 2nd Thursday, within that month.
        let i = -1;
        for (let j = ds.length - 1; j >= 0; j--) if (ds[j] <= exp) { i = j; break; }
        if (i >= 0 && ds[i].slice(0, 7) !== exp.slice(0, 7)) i = -1;
        if (i < 1 || i + 2 >= ds.length) return null;
        const ivBefore = iv[i - 1], ivAfter = iv[i + 2];
        const sum = (col) => { let s = 0, n2 = 0; for (let j = Math.max(0, i - 4); j <= i; j++) if (Number.isFinite(col[j])) { s += col[j]; n2++; } return n2 ? s : null; };
        const f = sum(cf), ins = sum(ci);
        chart.d.push(ds[i]);
        chart.iv.push(Number.isFinite(ivBefore) && Number.isFinite(ivAfter) ? ivAfter - ivBefore : null);
        chart.f.push(Number.isFinite(f) ? f / 100 : null);      // 백만원 → 억원
        chart.ins.push(Number.isFinite(ins) ? ins / 100 : null);
        return [finEsc(ds[i]),
            Number.isFinite(ivBefore) ? `${ivBefore.toFixed(1)}%` : '—',
            Number.isFinite(ivAfter) ? `${ivAfter.toFixed(1)}%` : '—',
            Number.isFinite(ivBefore) && Number.isFinite(ivAfter) ? `<span class="${ivAfter - ivBefore >= 0 ? 'fin-up' : 'fin-down'}">${ivAfter - ivBefore >= 0 ? '+' : ''}${(ivAfter - ivBefore).toFixed(1)}%p</span>` : '—',
            `<span class="${msSignCls(f)}">${msKrwEok(Number.isFinite(f) ? f * 1e6 : null)}</span>`,
            `<span class="${msSignCls(ins)}">${msKrwEok(Number.isFinite(ins) ? ins * 1e6 : null)}</span>`];
    }).filter(Boolean);
    if (!rows.length) return '';
    return `
    <section class="fin-block fin-block-wide">
        <h2>월물 만기 전후 · ATM IV와 콜 수급</h2>
        <p class="fin-lead">코스피200 옵션 월물 만기일(둘째 목요일)마다, 만기 전날과 이틀 뒤(새 월물)의 ATM 내재변동성, 만기일까지 5거래일의 콜 순매수입니다.
            월물 콜을 파는 커버드콜이 만기 때 다음 월물로 콜을 다시 팔면(롤) 콜 가격이 눌려 IV가 내려가는지, 그때 콜을 판 쪽이 외국인인지 기관인지 봅니다.
            IV 막대가 아래(−)면 만기 뒤 변동성이 낮아진 달, 콜 순매수 막대가 아래(−)면 그 주체가 콜을 순매도한 달입니다.</p>
        ${msStaleNote('옵션 미결제약정·수급', (F.last_dates || {}).option_oi)}
        ${(() => {
            // months run newest-first; charts read left (old) to right (new)
            const o = chart.d.map((_, k) => chart.d.length - 1 - k);
            const pick = (arr) => o.map((k) => arr[k]);
            const dts = pick(chart.d);
            return `
        <h3 class="fin-sub">만기 전날 → 이틀 뒤 ATM IV 변화 (%p)</h3>
        ${msMultiChart(dts, [{ label: 'IV 변화', color: MS_CALL_COLOR, values: pick(chart.iv) }], { bars: true, unit: '%p', digits: 1, label: '만기 전후 ATM IV 변화' })}
        <h3 class="fin-sub">만기일까지 5거래일 콜 순매수 (억원) · <span style="color:#f472b6">■ 외국인</span> / <span style="color:#a78bfa">■ 기관</span></h3>
        ${msMultiChart(dts, [{ label: '외국인', color: '#f472b6', values: pick(chart.f) }, { label: '기관', color: '#a78bfa', values: pick(chart.ins) }],
            { bars: true, grouped: true, unit: '억', digits: 0, label: '만기 전 5일 콜 순매수' })}`;
        })()}
        <details class="ms-details"><summary>표로 보기</summary>
        ${msTable(['만기일', 'ATM IV 만기 전날', 'ATM IV 이틀 뒤 (새 월물)', 'IV 변화', '콜 외국인 순매수 (5일)', '콜 기관 순매수 (5일)'], rows)}
        </details>
        <p class="fin-note">만기 전날과 이틀 뒤는 서로 다른 월물의 ATM이라 기간 구조 차이가 섞입니다. 위클리 옵션 만기는 공개 체인에 없어 넣지 않았습니다.
            콜 순매수는 프리미엄 거래대금이며 계약 수가 아닙니다.</p>
    </section>`;
};

// --- CTA 추세 (krx_cta_v1.json, build_krx_cta.py) -----------------------------
// What a mechanical trend follower would hold in KOSPI 200, backed out from
// the index close: an estimate in signal units (-1 … +1) and, through a vol
// target, as a share of capital -- never won, since no CTA's size is public.
// The builder does all the arithmetic; this only draws it.
const MS_CTA_SCEN_COLORS = { up_big: '#22c55e', up_small: '#3b82f6', flat: '#94a3b8', down_small: '#fca5a5', down_big: '#ef4444' };
const msCtaWord = (s) => !Number.isFinite(s) ? '—'
    : s <= -0.6 ? '강한 숏' : s <= -0.2 ? '숏' : s < 0.2 ? '중립' : s < 0.6 ? '롱' : '강한 롱';

const msCtaSection = (D) => {
    const C = D.cta;
    if (!C || C.schema_version !== 'krx-cta-v1' || !C.latest) return '';
    const L = C.latest;
    const H = C.history || {};
    const S = C.scenarios || {};
    const SP = S.pnl_pct || {};
    const T = L.triggers || {};
    const flips = L.flips || [];
    const R = C.realized || {};
    const wc = R.weekly_change_corr || {};
    const wf = wc.foreign || {};
    const scen = (C.model && C.model.scenarios) || [];
    const pct = (v, d = 1) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(d)}%` : '—';
    const sig = (v) => Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(2)}` : '—';
    const trig = (x) => x && Number.isFinite(x.price) ? `${msNum(x.price, 2)} (${pct(x.dist_pct)})` : '하루 안에 도달 불가';
    const spot = /지수/.test(C.price_source_ko || '');
    const kr = L.kospi_ratio;
    const kp = (x) => (x && Number.isFinite(x.kospi) ? msNum(x.kospi, 0) : '—');
    const lad = C.ladder || [];
    const FL = S.flows_per_1jo || {};
    const MA = C.multi_asset;
    const ctr = (v) => Number.isFinite(v) ? `<span class="${v >= 0 ? 'fin-up' : 'fin-down'}">${v >= 0 ? '+' : ''}${msNum(v, 0)}</span>` : '—';

    // Price view: the index itself (KOSPI when the ratio is known) with
    // tomorrow's trigger and the lookback reference prices drawn as levels.
    const pd = (H.dates || []).slice(-250);
    const useK = kr && Array.isArray(H.kospi);
    const pv = (useK ? H.kospi : (H.close || [])).slice(-250);
    const lvl = (x) => (useK ? x.kospi : x.price);
    const hl = [];
    if (T.zero && Number.isFinite(lvl(T.zero))) hl.push({ v: lvl(T.zero), color: '#fbbf24', label: `롱·숏 전환 ${msNum(lvl(T.zero), 0)}` });
    flips.filter((f) => Math.abs(f.dist_pct) <= 35).forEach((f) => {
        const v = useK ? f.kospi : f.flip_price;
        if (Number.isFinite(v) && !hl.some((h) => Math.abs(h.v / v - 1) < 0.04)) hl.push({ v, color: f.component >= 0 ? '#22c55e' : '#ef4444', label: `${f.label_ko} 기준가 ${msNum(v, 0)}` });
    });

    // History tail + the five one-month paths on one axis (signal units).
    const tail = 60;
    const hd = (H.dates || []).slice(-tail);
    const hs = (H.signal || []).slice(-tail);
    const fut = S.dates_est || [];
    const xs = [...hd, ...fut];
    const lastS = hs[hs.length - 1];
    const series = [
        { label: '추정 신호 (실현)', color: '#e2e8f0', values: [...hs, ...fut.map(() => null)] },
        ...scen.map((sc) => ({ label: sc.label_ko, color: MS_CTA_SCEN_COLORS[sc.key] || '#94a3b8',
            values: [...hd.map((_, i) => (i === hd.length - 1 ? lastS : null)), ...(S[sc.key] || [])] })),
    ];
    const up = SP.up_big ? SP.up_big.slice(-1)[0] : null;
    const dn = SP.down_big ? SP.down_big.slice(-1)[0] : null;

    // Threshold calendar: distance of each lookback's reference price on a few
    // future days. Within ±near_pct the threshold is in play that day.
    const cal = C.threshold_calendar || [];
    const pick = [1, 5, 10, 15, 21].map((d) => cal.find((r) => r.d === d)).filter(Boolean);
    const nearPct = C.model.near_pct;
    const calRows = (C.model.lookbacks || []).map((k) => {
        const lab = (flips.find((f) => f.k === k) || {}).label_ko || `${k}일`;
        const nearDays = cal.filter((r) => (r.near || []).includes(k)).map((r) => r.date_est);
        return [finEsc(lab),
            ...pick.map((r) => {
                const x = (r.refs || {})[String(k)];
                if (!x) return '—';
                const hot = Math.abs(x.dist_pct) <= nearPct;
                return `<span class="${hot ? 'ms-cta-hot' : ''}">${pct(x.dist_pct)}</span>`;
            }),
            nearDays.length ? `${finEsc(nearDays[0])}${nearDays.length > 1 ? ` 외 ${nearDays.length - 1}일` : ''}` : '없음'];
    });
    const nearCount = cal.filter((r) => (r.near || []).length).length;

    const fsum = (H.foreign_net_60d || []).map((v) => (Number.isFinite(v) ? v / 1e6 : null)); // 백만원 → 조
    const disagree = Number.isFinite(L.signal) && Number.isFinite(R.foreign_60d_krw) && Math.sign(L.signal) !== Math.sign(R.foreign_60d_krw);
    return `
    <section class="fin-block fin-block-wide">
        <h2>CTA 추세 · 코스피200 (추정)</h2>
        <p class="fin-lead">추세추종 선물 펀드(CTA)의 기계적 규칙(1·3·6·12개월 수익률 ÷ 변동성)을 ${finEsc(C.price_source_ko || '코스피200')}에 적용한
            <strong>추정 신호</strong>입니다. -1은 최대 숏, +1은 최대 롱이며 실제 포지션이 아닙니다. 기준일 ${finEsc(L.date)} · 종가 ${msNum(L.close, 2)}.</p>
        ${msStaleNote(spot ? '코스피200 지수 종가' : '코스피200 선물 종가', L.date)}
        <div class="ms-cta-guide">
            <strong>이렇게 보세요</strong>
            <ol>
                <li><b>방향</b> — 추세 신호가 +면 CTA가 코스피200 선물을 사 두었을 것이고, −면 팔아 두었을 것입니다. ±0.6을 넘으면 거의 꽉 찬 상태라 같은 방향으로 더 살 여력이 작습니다.</li>
                <li><b>뒤집히는 가격</b> — 「롱·숏 전환 가격」까지 지수가 가면 CTA가 매도에서 매수로(또는 반대로) 돌아섭니다. 가까울수록 그 근처에서 기계적 매매가 몰립니다.</li>
                <li><b>얼마나 사고파나</b> — 아래 「가격별 매매」 표가 내일 지수가 x%면 운용자산 1조원당 몇 계약을 사고파는지 보여 줍니다. 실제 CTA 전체 규모를 곱해야 물량이 되지만, 방향과 상대 크기는 이 표로 충분합니다.</li>
                <li><b>위험</b> — 모델 손익이 고점에서 크게 밀리면 실제 CTA는 포지션을 줄입니다(숏이면 되사기). 급반등의 연료가 됩니다.</li>
            </ol>
            <p>이 블록은 <b>지수 선물</b>에 대한 추정이라 개별 종목에는 직접 쓰지 않습니다. 개별 종목에는 지수 선물 매매가 바스켓 차익을 통해 지수 비중만큼 전달됩니다.</p>
        </div>
        <div class="fin-cards">
            ${msCard('추세 신호', `<span class="${L.signal >= 0 ? 'fin-up' : 'fin-down'}">${sig(L.signal)}</span>`,
                `${msCtaWord(L.signal)} · ${flips.map((f) => `${f.label_ko} ${sig(f.component)}`).join(' · ')}`, null)}
            ${msCard('롱·숏 전환 가격 (내일 종가)', T.zero ? msNum(T.zero.price, 2) : '—',
                T.zero ? `현재가 대비 ${pct(T.zero.dist_pct)} · 종합 신호가 0이 되는 값` : '하루 안에 도달 불가', null)}
            ${msCard('변동성 목표 노출', `<span class="${L.exposure_pct >= 0 ? 'fin-up' : 'fin-down'}">${pct(L.exposure_pct)}</span>`,
                `운용자산 1조원당 ${L.contracts_per_1jo >= 0 ? '+' : ''}${msNum(L.contracts_per_1jo, 0)}계약 · 실현 변동성 연 ${L.vol_ann_pct}%`, null)}
            ${msCard('모델 손익 (자본 대비)', pct(L.pnl_20d_pct, 2),
                `최근 20일 · 고점 대비 ${pct(L.pnl_drawdown_pct, 1)} · 60일 ${pct(L.pnl_60d_pct, 1)}`, null)}
        </div>
        <h3 class="fin-sub">가격으로 보기 · ${useK ? '코스피' : '코스피200'} 최근 ${pd.length}거래일과 CTA가 뒤집히는 가격</h3>
        ${msMultiChart(pd, [{ label: useK ? '코스피' : '코스피200', color: '#e2e8f0', values: pv }],
            { zero: false, digits: 0, hlines: hl, label: 'CTA 트리거 가격' })}
        <p class="fin-note">노란 선은 내일 종가가 그 값이면 종합 신호가 0이 되는 가격입니다. 빨강·초록 선은 룩백별 기준가로, 지수가 그 위로 가면 해당 구성이 롱으로, 아래로 가면 숏으로 바뀝니다(현재가 ±35% 안만 표시).
            ${useK ? `코스피 값은 오늘의 코스피 ÷ 코스피200 비율(${kr.toFixed(2)})로 환산했습니다. 모델은 코스피200 선물 기준입니다.` : ''}</p>
        ${msTable(['트리거 (내일 종가)', '코스피200', '코스피 환산', '현재가 대비'],
            [['롱·숏 전환 (신호 0)', T.zero], ['최대 롱 (신호 +1)', T.full_long], ['최대 숏 (신호 -1)', T.full_short]]
                .map(([lab, x]) => [lab, x ? msNum(x.price, 2) : '—', kp(x), x ? pct(x.dist_pct) : '하루 안에 도달 불가']))}
        ${msTable(['룩백', '구성 신호', '뒤집힘 가격 (내일 기준)', '코스피 환산', '기준일', '현재가 대비', '1개월 σ 배수'],
            flips.map((f) => [finEsc(f.label_ko),
                `<span class="${f.component >= 0 ? 'fin-up' : 'fin-down'}">${sig(f.component)}</span>`,
                msNum(f.flip_price, 2), Number.isFinite(f.kospi) ? msNum(f.kospi, 0) : '—', finEsc(f.flip_ref_date), pct(f.dist_pct),
                `${f.dist_sigma_1m >= 0 ? '+' : ''}${f.dist_sigma_1m}σ`]))}
        <h3 class="fin-sub">가격별 매매 · 내일 지수가 이 값이면 (운용자산 1조원당)</h3>
        ${msTable(['내일 등락', '코스피200', '코스피 환산', '추세 신호', '노출', '보유 계약', '내일 매매'],
            lad.map((r) => [r.pct === 0 ? '<strong>보합</strong>' : pct(r.pct, 0), msNum(r.price, 2),
                Number.isFinite(r.kospi) ? msNum(r.kospi, 0) : '—', sig(r.signal), pct(r.exposure_pct),
                ctr(r.contracts_per_1jo), ctr(r.trade_per_1jo)]))}
        <p class="fin-note">내일 매매 = 그 가격에서의 보유 계약 − 오늘 보유 계약(${ctr(L.contracts_per_1jo)}). + 매수, − 매도입니다. 보합이어도 룩백 기준가가 하루씩 밀리고 변동성도 바뀌어 매매가 생깁니다.
            구성 신호가 ±1로 잘려 있는 구간에서는 가격이 움직여도 매매가 작습니다. 전환 가격에 가까워질 때 매매가 커집니다.</p>
        <p class="fin-note">트리거는 내일 종가 하나로 종합 신호를 다시 계산해(새 종가가 60일 변동성에도 들어감) 구한 값입니다. 뒤집힘 가격은 룩백별 기준가(그 기간 전 종가)로,
            넘으면 해당 구성의 부호가 바뀝니다. 구성은 ±1로 잘려 있어 실제 변화는 0 부근에서 일어납니다. 지금 전환까지 ${trig(T.zero)}.</p>

        <h3 class="fin-sub">1개월 조건부 신호 · 다섯 경로 (최근 ${hd.length}거래일 + 향후 ${fut.length}거래일)</h3>
        ${msMultiChart(xs, series, { digits: 2, label: 'CTA 추세 신호 1개월 조건부 경로' })}
        ${msTable(['경로', '한 달 뒤 신호', '한 달 모델 손익', '1주 누적 매매 (1조당)', '1개월 누적 매매 (1조당)'],
            scen.map((sc) => [`<span style="color:${MS_CTA_SCEN_COLORS[sc.key] || '#94a3b8'}">●</span> ${finEsc(sc.label_ko)}`,
                sig((S[sc.key] || []).slice(-1)[0]), pct((SP[sc.key] || []).slice(-1)[0], 2),
                ctr((FL[sc.key] || {}).d5), ctr((FL[sc.key] || {}).d21)]))}
        <p class="fin-note">향후 21거래일 동안 가격이 보합 / ±1σ / ±2.5σ (1개월 σ ${L.sigma_1m_pct.toFixed(1)}%)만큼 일정하게 움직인다고 놓고 매일 신호와 노출을 다시 계산했습니다.
            손익 비대칭: 대폭 상승 ${pct(up, 2)} · 대폭 하락 ${pct(dn, 2)}${Number.isFinite(up) && Number.isFinite(dn)
                ? ` — 지금 포지션은 ${dn > up ? '하락' : '상승'} 쪽에서 버는 구조입니다` : ''}.
            미래 날짜는 주말만 뺀 추정이며 공휴일은 반영하지 않았습니다.</p>

        <h3 class="fin-sub">모델 누적 손익 (자본 대비 %, 비용·금리 제외)</h3>
        ${msMultiChart((H.dates || []), [{ label: '모델 누적 손익', color: '#a78bfa', values: H.pnl_pct || [] }],
            { unit: '%', digits: 1, label: 'CTA 모델 누적 손익' })}
        <p class="fin-note">전날 노출 × 당일 수익률의 누적입니다. 손실이 쌓이는 구간에서 실제 CTA는 위험을 줄이므로, 낙폭은 포지션 축소 압력의 대리 지표로 봅니다.
            현재 고점 대비 ${pct(L.pnl_drawdown_pct, 1)}.</p>

        <h3 class="fin-sub">스레숄드 달력 · 기준가가 현재가 ±${nearPct}% 안으로 들어오는 날</h3>
        ${msTable(['룩백', ...pick.map((r) => `+${r.d}일 (${r.date_est.slice(5)})`), `±${nearPct}% 안 첫날`], calRows)}
        <p class="fin-note">각 칸은 그날 해당 룩백의 기준가가 오늘 종가(${msNum(L.close, 2)}) 대비 얼마나 떨어져 있는지입니다. ±${nearPct}% 안이면 강조합니다.
            향후 21거래일 중 스레숄드가 가까운 날: <strong>${nearCount}일</strong>${nearCount ? '' : ' — 당분간 신호를 뒤집을 기준가가 멀리 있습니다'}.</p>

        <h3 class="fin-sub">실측 비교 · 외국인 선물 순매수 60일 합 (조원)</h3>
        ${msStaleNote('KRX 투자자별 선물 수급', R.flow_as_of)}
        ${msMultiChart((H.dates || []), [{ label: '외국인 선물 순매수 60일 합', color: '#f472b6', values: fsum }],
            { unit: '조', digits: 1, label: '외국인 선물 순매수 60일 합' })}
        ${msMultiChart((H.dates || []), [{ label: '추정 신호', color: '#e2e8f0', values: H.signal || [] }],
            { digits: 2, label: 'CTA 추세 신호' })}
        ${msTable(['외국인 선물 순매수와의 주간 상관', '값'], [
            ['같은 주 (신호 변화 ↔ 그 주 순매수)', `<strong>${sig(wf.corr)}</strong>`],
            ['다음 주 (신호가 선행)', sig(wf.next_week)],
            ['지난 주 (수급이 선행)', sig(wf.prev_week)],
            ['같은 주 · 신호가 롱일 때', sig(wf.when_long)],
            ['같은 주 · 신호가 숏일 때', sig(wf.when_short)],
        ])}
        <p class="fin-note ms-warn">${wf.n_weeks || '—'}주 기준. 기관 ${sig((wc.institution || {}).corr)} · 개인 ${sig((wc.retail || {}).corr)}.
            같은 주 상관은 있지만 다음 주 선행 상관(${sig(wf.next_week)})은 거의 0이라, 이 신호로 다음 주 외국인 수급을 예측하긴 어렵습니다.
            신호 수준과 외국인 60일 합의 상관도 ${sig(R.level_corr_foreign_60d)}로 약합니다. 외국인 선물 계좌에는 현물 헤지·차익·스왑이 섞여 있어 CTA만의 흔적이 아닙니다${disagree
                ? ` — 지금도 모델은 ${L.signal < 0 ? '숏' : '롱'}인데 외국인은 60일간 ${msSignedJo(R.foreign_60d_krw)} 순매수입니다` : ''}.</p>
        <h3 class="fin-sub">다른 시장의 CTA 신호 · 주식·채권·원자재·통화</h3>
        ${MA && MA.assets ? `
        ${msTable(['시장', '구분', '추세 신호', '노출', '롱·숏 전환까지', '모델 손익 20일', '기준일'],
            Object.values(MA.assets).map((a) => [finEsc(a.label_ko), finEsc(a.class_ko),
                `<span class="${a.signal >= 0 ? 'fin-up' : 'fin-down'}">${sig(a.signal)}</span> ${msCtaWord(a.signal)}`,
                pct(a.exposure_pct), a.zero ? pct(a.zero.dist_pct) : '하루 안에 도달 불가', pct(a.pnl_20d_pct, 2), finEsc(a.as_of)]))}
        ${MA.book ? msMultiChart(MA.book.dates, [{ label: '다자산 CTA 모델 누적 손익', color: '#a78bfa', values: MA.book.pnl_pct }],
            { unit: '%', digits: 1, label: '다자산 CTA 모델 누적 손익' }) : ''}
        <p class="fin-note">같은 규칙을 시장마다 적용하고, 코스피200을 포함해 위험을 똑같이 나눈 장부의 손익입니다. 최근 20일 ${pct((MA.book || {}).pnl_20d_pct, 2)} · 고점 대비 ${pct((MA.book || {}).drawdown_pct, 1)}.
            CTA는 시장 하나가 아니라 장부 전체의 손실로 위험을 줄이므로, 이 낙폭이 깊어지면 코스피 포지션도 함께 줄어들 가능성이 큽니다.
            ${MA.proxy ? `실제 CTA 성과와의 대조: ${finEsc(MA.proxy.label_ko)} 수익률과의 상관 일간 ${sig(MA.proxy.daily_corr)} · 주간 ${sig(MA.proxy.weekly_corr)} (최근 ${MA.proxy.n_days}거래일).` : ''}</p>`
        : `<p class="fin-note">${msMissing('다른 시장 가격은 매일 06시대 정기 실행(Yahoo 선물 시세)에서 채워집니다')}</p>`}
        <p class="fin-note">${(C.notes_ko || []).map(finEsc).join(' ')}${(C.rolls || []).length ? ` 롤오버 ${(C.rolls || []).length}회 (선물 종가 사용 시).` : ''}</p>
    </section>`;
};

// --- ④ KRX 파생 수급 --------------------------------------------------------
// The public KRX dashboard identifies the foreign investor's K200 futures and
// options-total flow. It does *not* split that foreign options flow into calls
// and puts, so those two cells stay visibly missing until authenticated KRX
// investor-detail CSVs are supplied. Never infer the split from market volume.
// One card for both put/call ratios. Volume (today's KRX snapshot) and
// trading value (KRX 15007, 2019~) can disagree -- cheap far-OTM puts lift the
// volume ratio without lifting the value ratio -- so they sit together.
// The card opens the value history when there is one (it reaches 2019),
// otherwise the volume log.
const msPcCard = (options) => {
    const vol = Number.isFinite(options.put_call_volume) ? options.put_call_volume : null;
    const rows = msFlowActivityRows();
    const lastR = rows ? rows[rows.length - 1] : null;
    const tv = lastR && Number.isFinite(lastR.pc_tv) ? lastR.pc_tv : null;
    const val = `<span class="ms-pc-pair"><small>거래량</small> ${vol === null ? '—' : vol.toFixed(2)}
        <small>거래대금</small> ${tv === null ? '—' : tv.toFixed(2)}</span>`;
    const sub = [
        '풋 ÷ 콜 · 1보다 크면 풋이 더 많음',
        tv === null ? '' : `거래대금 ${finEsc(lastR.date)} · 2019~ ${msRankLabel(rows.map((r) => r.pc_tv), tv) || '—'} · 콜 ${msKrwEokLevel(lastR.call_tv)} · 풋 ${msKrwEokLevel(lastR.put_tv)}`,
    ].filter(Boolean).join(' · ');
    return msCard('풋/콜 비율', val, sub, tv === null ? 'hist:act:pc_vol' : 'hist:act:pc_tv');
};

const msDerivatives = (D) => {
    const kr = (D.board || {}).kr || {};
    const dashboard = (kr.investor_nets || {}).public_dashboard || {};
    const futuresFlow = ((dashboard.futures || {}).investors || {}).foreign || {};
    const optionsFlow = ((dashboard.options_total || {}).investors || {}).foreign || {};
    const futures = kr.kospi200_futures || {};
    const options = kr.kospi200_options || {};
    const observedAt = (dashboard.futures || {}).observed_at_krx
        || (dashboard.options_total || {}).observed_at_krx || '—';
    const foreignAsOf = (dashboard.futures || {}).as_of
        || (dashboard.options_total || {}).as_of || '—';
    const activityAsOf = kr.as_of || options.bas_dd || '—';
    const sourceNote = (kr.investor_nets || {}).note_ko
        || '공개 대시보드는 옵션 전체만 제공하며 콜/풋별 외국인 수급은 제공하지 않습니다.';

    // CLAUDE_HANDOFF_15007_CALL_PUT_UI.md: options_total is never split into
    // call/put by proportion or demo value. Only kr.investor_nets.detailed_15007
    // .products carries a real call/put split, and only for the days it has an
    // authenticated 15007 export -- most days this is entirely absent.
    // msPick15007 prefers the full normalized history when it is newer than
    // the snapshot's raw-CSV block -- same fields, same validation below.
    const products15007 = msPick15007(D);
    const callP = products15007.options_call || null;
    const putP = products15007.options_put || null;
    const callState = ms15007State(callP);
    const putState = ms15007State(putP);
    const relOk = callState.ok && putState.ok;
    const relKrw = relOk ? putP.foreign.net_krw - callP.foreign.net_krw : null;
    const relLabel = relKrw === null ? '판정 불가' : relKrw > 0 ? '풋 상대 우위' : relKrw < 0 ? '콜 상대 우위' : '동일';
    const has15007Hist = !!(callP || putP);

    const flowRow = (label, data, quality) => [
        finEsc(label),
        msJo(data.sell_krw),
        msJo(data.buy_krw),
        `<span class="${data.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msSignedJo(data.net_krw)}</span>`,
        finEsc(quality),
    ];
    const missingSplitRow = (label, reason) => [
        finEsc(label), '—', '—', '—',
        msMissing(reason) + (has15007Hist ? ` <button class="mm-view-btn" data-ms-modal="kr_15007_hist">추이</button>` : ''),
    ];
    const flowRow15007 = (label, p, state) => state.ok
        ? [finEsc(label), msKrwEokLevel(p.foreign.sell_krw), msKrwEokLevel(p.foreign.buy_krw),
            `<span class="${p.foreign.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msKrwEok(p.foreign.net_krw)}</span>`,
            `실측 · KRX 15007 (${finEsc(p.as_of || '—')}) <button class="mm-view-btn" data-ms-modal="kr_15007_hist">추이</button>`]
        : missingSplitRow(label, state.reason);

    return `
    <section class="fin-block fin-block-wide">
        <h2>KOSPI200 시장 전체 거래 활동</h2>
        <p class="fin-lead">윗줄은 외국인의 당일 순매수(KRX 공개 대시보드·15007, 수급 기준일 ${finEsc(foreignAsOf)})이고, 아랫줄은 투자자 구분 없는 시장 전체 체결 합계입니다. 아랫줄을 외국인 거래로 읽으면 안 됩니다.</p>
        ${msStaleNote('KRX OpenAPI 시장 활동 스냅샷', kr.as_of)}
        <div class="fin-cards ms-cards-4">
            ${msCard('외국인 K200 선물 순매수', `<span class="${futuresFlow.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msSignedJo(futuresFlow.net_krw)}</span>`,
                `매수 ${msJo(futuresFlow.buy_krw)} · 매도 ${msJo(futuresFlow.sell_krw)}`, 'kr_investor')}
            ${msCard('외국인 콜 순매수', callState.ok ? `<span class="${callP.foreign.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msKrwEok(callP.foreign.net_krw)}</span>` : '—',
                callState.ok ? `${finEsc(callP.as_of || '')} · 매수 ${msKrwEokLevel(callP.foreign.buy_krw)} · 매도 ${msKrwEokLevel(callP.foreign.sell_krw)}` : msMissing(callState.reason),
                has15007Hist ? 'kr_15007_hist' : null)}
            ${msCard('외국인 풋 순매수', putState.ok ? `<span class="${putP.foreign.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msKrwEok(putP.foreign.net_krw)}</span>` : '—',
                putState.ok ? `${finEsc(putP.as_of || '')} · 매수 ${msKrwEokLevel(putP.foreign.buy_krw)} · 매도 ${msKrwEokLevel(putP.foreign.sell_krw)}` : msMissing(putState.reason),
                has15007Hist ? 'kr_15007_hist' : null)}
            ${msCard('풋 순매수 − 콜 순매수', relKrw === null ? '—' : `<span class="${relKrw >= 0 ? 'fin-up' : 'fin-down'}">${msKrwEok(relKrw)}</span>`,
                relKrw === null ? msMissing('콜·풋 모두 관측 필요') : `${relLabel} · 당일 거래 흐름의 상대값 — 방향·OI·헤지 판정 아님`,
                has15007Hist ? 'kr_15007_hist' : null)}
            ${msCard('K200 선물 거래대금', msJo(futures.trading_value_krw),
                `거래량 ${msNum(futures.volume)}계약 · ${finEsc(futures.coverage_ko || '')}`, 'hist:act:fut_tv')}
            ${msCard('K200 콜옵션 거래량', Number.isFinite(options.call_volume) ? `${msNum(options.call_volume)}계약` : '—',
                `거래대금 ${msKrwEokLevel(options.call_trading_value_krw)}`, 'hist:act:call_vol')}
            ${msCard('K200 풋옵션 거래량', Number.isFinite(options.put_volume) ? `${msNum(options.put_volume)}계약` : '—',
                `거래대금 ${msKrwEokLevel(options.put_trading_value_krw)}`, 'hist:act:put_vol')}
            ${msPcCard(options)}
        </div>
        <p class="fin-note">시장 활동 기준일 ${finEsc(activityAsOf)} · 선물 ${finEsc(futures.source || '출처 미표기')} · 옵션 ${finEsc(options.source || '출처 미표기')}. 이 보드에서는 한국 OI를 표시하지 않습니다.
            ${msFlowActivityRows() ? ' 거래대금 추이는 KRX 15007 시장 전체 거래대금(2019~)으로, 거래량 추이는 일별 활동 로그로 그립니다.'
                : msHistRows('activity').length < MS_HIST_MIN_OBS ? ' 일별 이력이 쌓이는 중이라 카드를 열면 추이 대신 관측일수가 표시됩니다.' : ' 카드를 열면 일별 추이가 표시됩니다.'}</p>
        ${(callP || putP) ? `
        <h3 class="fin-sub">KOSPI200 콜·풋 시장 전체 거래대금 (체결 상대방 포함 활동 규모)</h3>
        ${msTable(['상품', '시장 전체 매도 거래대금', '시장 전체 매수 거래대금', '거래량', '방향 해석'], [
            ['K200 콜옵션',
                Number.isFinite(callP?.market_total?.sell_krw) ? msKrwEokLevel(callP.market_total.sell_krw) : '—',
                Number.isFinite(callP?.market_total?.buy_krw) ? msKrwEokLevel(callP.market_total.buy_krw) : '—',
                Number.isFinite(options.call_volume) ? `${msNum(options.call_volume)}계약` : '—', '활동 규모만'],
            ['K200 풋옵션',
                Number.isFinite(putP?.market_total?.sell_krw) ? msKrwEokLevel(putP.market_total.sell_krw) : '—',
                Number.isFinite(putP?.market_total?.buy_krw) ? msKrwEokLevel(putP.market_total.buy_krw) : '—',
                Number.isFinite(options.put_volume) ? `${msNum(options.put_volume)}계약` : '—', '활동 규모만'],
        ])}
        <p class="fin-note">시장 전체 매수·매도 거래대금은 체결 상대방을 포함한 활동 규모이며, 매수 우위 신호가 아닙니다.
            콜 기준일 ${finEsc(callP?.as_of || '—')} · 출처 ${finEsc(callP?.source || '—')} · quality ${finEsc(callP?.quality || '—')} ·
            풋 기준일 ${finEsc(putP?.as_of || '—')} · 출처 ${finEsc(putP?.source || '—')} · quality ${finEsc(putP?.quality || '—')}.</p>` : ''}
    </section>

    ${msFactorSection(D, 'options')}


    ${msDirectionSection(D)}

    <section class="fin-block fin-block-wide">
        <h2>외국인 KOSPI200 파생 수급</h2>
        <p class="fin-lead">매도·매수·순매수는 KRX 공개 대시보드(선물)와 인증된 KRX 15007 원자료(콜·풋)의 당일 거래 흐름입니다. 수급 기준일 ${finEsc(foreignAsOf)} · 표출 시각 ${finEsc(observedAt)}.</p>
        ${/^\d{4}-\d{2}-\d{2}$/.test(foreignAsOf) ? msStaleNote('KRX 공개 대시보드 수급', foreignAsOf) : ''}
        ${msTable(['구분', '매도', '매수', '순매수', '데이터 상태'], [
            (() => {
                const r = flowRow('K200 선물', futuresFlow, (dashboard.futures || {}).quality === 'observed' ? '실측' : '—');
                if (msFlowOk(D.flow)) r[4] += ' <button class="mm-view-btn" data-ms-modal="flow_hist:futures">추이</button>';
                return r;
            })(),
            flowRow15007('K200 콜옵션', callP, callState),
            flowRow15007('K200 풋옵션', putP, putState),
            [finEsc('K200 옵션 전체 (참고)'), msKrwEokLevel(optionsFlow.sell_krw), msKrwEokLevel(optionsFlow.buy_krw),
                `<span class="${optionsFlow.net_krw >= 0 ? 'fin-up' : 'fin-down'}">${msKrwEok(optionsFlow.net_krw)}</span>`,
                (dashboard.options_total || {}).quality === 'observed' ? '실측 · 콜/풋 미분리' : '—'],
        ])}
        <p class="fin-note ms-warn">${finEsc(sourceNote)} 콜/풋 행은 옵션 전체를 배분해 추정하지 않으며, KRX 15007 원자료가 있는 날에만 값을 보입니다.
            콜·풋 매수·매도·순매수는 당일 외국인 거래 흐름입니다. 외국인 미결제약정, 신규 포지션, 헤지 목적 또는 다음 가격 방향을 확정하지 않습니다.</p>
    </section>

    ${msCtaSection(D)}

    ${msFlowSection(D)}

    ${msOptionOiSection(D)}

    ${msProgramSection(D)}

    ${msCoveredCallSection(D)}

    ${msExpiryEventSection(D)}



    <p class="mm-disclaimer">${finEsc(kr.disclaimer_ko || '공개·신청 API 기반 관측값입니다. 투자 권유가 아닙니다.')}</p>`;
};

// --- 모달 --------------------------------------------------------------------
const msModalFor = (key, D) => {
    const t = D.transmission || {};
    const m = D.micro || {};
    const kr = (D.board || {}).kr || {};
    if (key === 'kr_investor') {
        const dashboard = (kr.investor_nets || {}).public_dashboard || {};
        const futures = ((dashboard.futures || {}).investors || {}).foreign || {};
        const options = ((dashboard.options_total || {}).investors || {}).foreign || {};
        const products15007 = msPick15007(D);
        const callP = products15007.options_call || null;
        const putP = products15007.options_put || null;
        const callState = ms15007State(callP);
        const putState = ms15007State(putP);
        const row15007 = (label, p, state) => state.ok
            ? [label, msKrwEokLevel(p.foreign.sell_krw), msKrwEokLevel(p.foreign.buy_krw), msKrwEok(p.foreign.net_krw), `KRX 15007 (${finEsc(p.as_of || '—')})`]
            : [label, '—', '—', '—', msMissing(state.reason)];
        return { title: '외국인 KOSPI200 파생 수급 — 원자료 구분',
            html: msTable(['구분', '매도', '매수', '순매수', '출처'], [
                ['K200 선물', msJo(futures.sell_krw), msJo(futures.buy_krw), msSignedJo(futures.net_krw), 'KRX 공개 대시보드'],
                row15007('K200 콜옵션', callP, callState),
                row15007('K200 풋옵션', putP, putState),
                ['K200 옵션 전체', msKrwEokLevel(options.sell_krw), msKrwEokLevel(options.buy_krw), msKrwEok(options.net_krw), 'KRX 공개 대시보드 · 콜/풋 미분리'],
            ]) + (() => {
                const inv = [['foreign', '외국인'], ['institution', '기관'], ['retail', '개인']];
                const f = (dashboard.futures || {}).investors || {};
                const o = (dashboard.options_total || {}).investors || {};
                const rows = inv.map(([k, ko]) => [ko,
                    `<span class="${msSignCls((f[k] || {}).net_krw)}">${msSignedJo((f[k] || {}).net_krw)}</span>`,
                    `<span class="${msSignCls((o[k] || {}).net_krw)}">${msKrwEok((o[k] || {}).net_krw)}</span>`]);
                return `<h3 class="fin-sub">주체별 순매수 · 공개 대시보드 (${finEsc((dashboard.futures || {}).as_of || '—')})</h3>`
                    + msTable(['주체', 'K200 선물', 'K200 옵션 전체'], rows);
            })() + '<p class="fin-note">공개 대시보드의 옵션 전체 금액을 콜·풋으로 나누어 추정하지 않습니다. 콜·풋은 인증된 KRX 15007 원자료가 있는 날에만 값을 보입니다. 매수·매도·순매수는 당일 거래 흐름이며 보유 포지션이나 헤지 방향이 아닙니다.</p>' };
    }
    if (key === 'kr_activity') {
        const futures = kr.kospi200_futures || {};
        const options = kr.kospi200_options || {};
        return { title: 'KOSPI200 시장 전체 거래 활동',
            html: msTable(['상품', '거래량', '거래대금', '범위'], [
                ['K200 선물', `${msNum(futures.volume)}계약`, msJo(futures.trading_value_krw), finEsc(futures.coverage_ko || '—')],
                ['K200 콜옵션', `${msNum(options.call_volume)}계약`, msKrwEokLevel(options.call_trading_value_krw), finEsc(options.coverage_ko || '—')],
                ['K200 풋옵션', `${msNum(options.put_volume)}계약`, msKrwEokLevel(options.put_trading_value_krw), finEsc(options.coverage_ko || '—')],
            ]) + '<p class="fin-note">시장 전체 체결 합계입니다. 외국인·개인·기관별 거래를 뜻하지 않으며 OI도 아닙니다.</p>' };
    }
    // Investor net history for one 15007 product (futures / call / put).
    if (key.startsWith('flow_hist:')) {
        const F = D.flow;
        if (!msFlowOk(F)) return { title: '추이', html: msMissing('KRX 15007 이력 없음') };
        const product = key.slice(10);
        const P = MS_FLOW_PRODUCTS.find((x) => x.key === product) || MS_FLOW_PRODUCTS[0];
        return { title: `${P.ko} 투자자별 순매수 추이 — KRX 15007`, key,
            html: msStaleNote('KRX 15007 투자자별 수급', (F.last_dates || {}).flow)
                + msHistBlock(msFlowHistSpecs(F, P.key))
                + '<p class="fin-note ms-warn">당일 거래대금 순매수입니다. 미결제약정·보유 포지션·헤지 의도가 아닙니다. 네 주체(기타법인 포함)의 합은 0입니다.</p>' };
    }
    if (key.startsWith('oi_hist:')) {
        const F = D.flow;
        const O = msFlowOk(F) ? F.option_oi : null;
        if (!O) return { title: '추이', html: msMissing('옵션 미결제약정 이력 없음') };
        const rows = F.dates.map((date, i) => ({ date, i, quality: 'observed', source: 'KRX 15018 최근월물 옵션' }))
            .filter((r) => Number.isFinite(O.call_oi[r.i]) || Number.isFinite(O.put_oi[r.i]));
        const specs = {
            totals: [{ rows, label: '콜 미결제약정 합계', unit: '계약', pick: (r) => O.call_oi[r.i] },
                { rows, label: '풋 미결제약정 합계', unit: '계약', pick: (r) => O.put_oi[r.i] }],
            pc: [{ rows, label: '풋/콜 미결제약정 비율', unit: '', pick: (r) => O.pc_oi[r.i] }],
            iv: [{ rows, label: 'ATM 내재변동성', unit: '%', pick: (r) => O.atm_iv[r.i] }],
        }[key.slice(8)] || [];
        return { title: `${(specs[0] || {}).label || '옵션'} 추이 — KRX 15018`, key,
            html: msStaleNote('옵션 미결제약정', (F.last_dates || {}).option_oi) + msHistBlock(specs)
                + '<p class="fin-note ms-warn">최근월물 시장 전체 미결제약정입니다 (외국인 보유분 아님). 만기 다음 날 월물이 바뀌어 합계가 끊깁니다.</p>' };
    }
    // KRX 15007 콜/풋 일자별 추이. options_total과 달리 이 계열은 배분 추정이
    // 아니라 인증된 원자료이므로, 관측되지 않은 날은 채우지 않고 그대로 빈다.
    if (key === 'kr_15007_hist') {
        const products15007 = msPick15007(D);
        const callSeries = (products15007.options_call || {}).series || [];
        const putSeries = (products15007.options_put || {}).series || [];
        return { title: '외국인 KOSPI200 콜·풋 순매수 — KRX 15007',
            html: msHistBlock(ms15007Series(callSeries, putSeries))
            + `<p class="fin-note ms-warn">콜·풋 매수·매도·순매수는 당일 외국인 거래 흐름입니다. 외국인 미결제약정, 신규 포지션, 헤지 목적 또는 다음 가격 방향을 확정하지 않습니다.
               풋 순매수 − 콜 순매수는 두 값이 모두 그 날짜의 인증된 관측치일 때만 계산되며, 휴장일이나 15007 미수신일은 채우지 않습니다.</p>` };
    }
    // A metric's own trend, plus the paired one that gives it scale: volume
    // beside turnover, a ratio beside the denominator it is drawn against.
    if (key.startsWith('hist:')) {
        const which = key.slice(5);
        const paired = {
            'act:fut_tv': 'act:fut_vol', 'act:fut_vol': 'act:fut_tv',
            'act:call_tv': 'act:call_vol', 'act:call_vol': 'act:call_tv',
            'act:put_tv': 'act:put_vol', 'act:put_vol': 'act:put_tv',
            'act:pc_vol': 'act:pc_tv', 'act:pc_tv': 'act:pc_vol',
            'lev:ratio': 'lev:kospi_tv',
        }[which];
        const specs = [MS_HIST_SERIES[which], paired ? MS_HIST_SERIES[paired] : null].filter(Boolean);
        if (!specs.length) return { title: '추이', html: '<p class="fin-note">알 수 없는 계열입니다.</p>', key };
        return { title: `${specs[0].label} 추이`,
            html: msHistBlock(specs)
                + '<p class="fin-note">당일 거래 흐름의 추이입니다. 미결제약정(OI)이나 보유 포지션이 아닙니다.</p>', key };
    }
    if (key === 'conc' || key.startsWith('conc:')) {
        const rawPts = (D.conc || {}).points || [];
        const pts = msConcPoints(rawPts);
        const which = key.split(':')[1] || 'top2';
        const spec = {
            top2: { f: 'conc_top2_samsung_hynix_pct', ko: '상위 2 (삼성·하닉)' },
            top5: { f: 'conc_top5_pct', ko: '상위 5' },
            top10: { f: 'conc_top10_pct', ko: '상위 10' },
        }[which] || { f: 'conc_top2_samsung_hynix_pct', ko: '상위 2 (삼성·하닉)' };
        const st = (D.conc || {}).stats || {};
        const latest = (D.conc || {}).latest || {};
        const dates = pts.map((p) => p.date);
        const values = pts.map((p) => Number(p[spec.f]));
        // The constituent names live on the snapshot, not on the history rows,
        // so they describe the latest ranking rather than the whole window.
        const names = { top2: (m.concentration || {}).top5_tickers?.slice(0, 2),
            top5: (m.concentration || {}).top5_tickers,
            top10: (m.concentration || {}).top10_tickers }[which] || [];
        const known = (D.levels || {}).tickers || {};
        (m.stocks || []).forEach((s) => { if (s.ticker && !known[s.ticker]) known[s.ticker] = { label_ko: s.name }; });
        // KRX preferred shares share the first five digits with the common
        // stock, so a name the payload never carried is still recoverable.
        const label = (tk) => {
            const hit = (known[tk] || {}).label_ko;
            if (hit) return `${hit} (${tk})`;
            const base = Object.keys(known).find((k) => k !== tk && k.slice(0, 5) === String(tk).slice(0, 5));
            return base ? `${known[base].label_ko}우 (${tk})` : tk;
        };
        return { title: `코스피 집중도 · ${spec.ko} 시가총액 비중 추이`,
            html: mmLineChart(dates, values, { unit: '%', label: spec.ko })
                + (names.length ? `<p class="ms-lead-strong">구성 종목 · ${names.map((t) => finEsc(label(t))).join(' · ')}</p>` : '')
                + `<p class="fin-note">${pts.length}거래일 (${finEsc(dates[0] || '')} ~ ${finEsc(dates[dates.length - 1] || '')})`
                + (which === 'top2' && Number.isFinite(st.conc_top2_chg_60d)
                    ? ` · 60일 변화 ${st.conc_top2_chg_60d > 0 ? '+' : ''}${st.conc_top2_chg_60d.toFixed(2)}%p` : '')
                + (rawPts.length > pts.length
                    ? ` · 휴장일·빈 목록 행 ${rawPts.length - pts.length}개 제외` : '')
                + ` · quality ${finEsc(latest.quality || '—')} · 출처 ${finEsc(latest.source || '—')}`
                + `. 유니버스 시가총액 대비 비중이며 지수 산출 가중치가 아닙니다. 구성 종목은 최신일(${finEsc(dates[dates.length - 1] || latest.date || '—')}) 기준입니다.</p>` };
    }
    if (key.startsWith('dir:')) {
        const which = key.slice(4);
        const r = m.market_letf_derivatives_ratios || {};
        const b = (r.by_direction || {})[which] || {};
        const ko = { long: '정방향 레버리지 (Long)', inverse: '인버스 (-1X)',
            inverse_2x: '인버스 (-2X)', gobus_inverse_2x: '지수 인버스 (-2X)' }[which] || which;
        const named = (r.top_inverse_gobus_by_tv || []).filter((p) => p.direction === which);
        return { title: `${ko} — 추이와 구성`,
            html: msHistBlock(msDirSeries(which, ko))
            + `<h3 class="fin-sub">오늘 구성</h3>`
            + msTable(['항목', '값'], [
                ['거래대금', msJo(b.trading_value_krw)],
                ['상품 수', `${msNum(b.n_products)}종`],
                ['레버리지·인버스 거래대금 내 비중', `${(b.share_of_lev_tv_pct ?? 0).toFixed(2)}%`],
                ['코스피 현물 거래대금 대비', `${(b.share_of_kospi_tv_pct ?? 0).toFixed(2)}%`],
                ['순자산 프록시(AUM)', msJo(b.aum_proxy_krw)],
            ])
            + (named.length ? `<h4 class="ms-sub-h">거래대금 상위 상품</h4>` + msTable(['상품', '종목코드', '분류', '거래대금'],
                named.map((p) => [finEsc(p.name), finEsc(p.ticker), finEsc(p.category), msJo((p.trading_value_jo || 0) * 1e12)])) : '')
            + `<p class="fin-note">quality ${finEsc(r.quality || '—')} · 관측일 ${finEsc(m.as_of || '—')} · 출처 ${finEsc(r.source || '—')}.
               거래대금이며 미결제약정(OI)이나 보유 포지션이 아닙니다.</p>` };
    }
    if (key === 'alert_letf') {
        const h = (D.alerts || {}).kr_hynix_letf || {};
        const s = h.sample || {};
        return { title: 'SK하이닉스 단일종목 레버·인버스 ETF 비율',
            html: msHistBlock(msStockLetfSeries('000660', 'SK하이닉스'))
            + `<h3 class="fin-sub">오늘 값</h3>`
            + msTable(['항목', '값'], [
                ['오늘 비율', Number.isFinite(h.today_ratio) ? `${(h.today_ratio * 100).toFixed(2)}%` : '—'],
                ['관찰 레벨', finEsc(h.today_level || '—')],
                ['정의', finEsc(h.metric_ko || '—')],
                ['표본 시작', finEsc(s.start || '—')],
                ['표본 거래일', s.n_active_days ? `${msNum(s.n_active_days)}일` : '—'],
            ])
            + (h.levels ? `<h4 class="ms-sub-h">관찰 레벨 구간 (과거 표본 기준)</h4>` + msTable(
                ['레벨', '비율 구간', '표본일', '구간 중앙값', '다음날 -2% 이상 하락 비율'],
                Object.entries(h.levels).map(([k, v]) => [
                    finEsc(k),
                    `${Number.isFinite(v.ratio_min) ? (v.ratio_min * 100).toFixed(0) + '%' : '0%'} ~ ${Number.isFinite(v.ratio_max) ? (v.ratio_max * 100).toFixed(0) + '%' : '이상'}`,
                    `${msNum(v.n)}일`,
                    Number.isFinite(v.ratio_median_in_bucket) ? `${(v.ratio_median_in_bucket * 100).toFixed(1)}%` : '—',
                    Number.isFinite(v.frac_next_down2) ? `${(v.frac_next_down2 * 100).toFixed(1)}%` : '—',
                ]))
                + `<p class="fin-note">표본 ${msNum((h.sample || {}).n_active_days)}일은 통계로 쓰기에 짧습니다. 구간별 하락 비율이 서로 비슷해 이 지표만으로 방향을 예측할 수 없습니다.</p>` : '')
            + `<p class="fin-note">${finEsc(s.note_ko || '')} ${finEsc(h.limitation_ko || '')}
               출처 ${finEsc(h.data_source || '—')} · 관측일 ${finEsc((D.alerts || {}).as_of || '—')}.
               ${msHistRows('stockLetf').filter((r) => r.ticker === '000660').length < MS_HIST_MIN_OBS ? '일별 이력이 아직 쌓이지 않아 오늘 값과 표본 통계만 있습니다.' : '위 추이는 저장된 일별 관측치이며, 아래 표본 통계와는 별개입니다.'}</p>` };
    }
    // Samsung Electronics carries the same single-stock LETF fields as Hynix
    // but has no alert-bucket engine behind it -- just the trend plus today's
    // snapshot from market_microstructure_v1, not the win-rate-by-bucket table.
    if (key.startsWith('stock_letf:')) {
        const ticker = key.slice(11);
        const stocks = Array.isArray(m.stocks) ? m.stocks : [];
        const st = stocks.find((x) => x.ticker === ticker) || {};
        const ko = st.name || ticker;
        const spotTv = st.spot_trading_value_krw ?? st.adv_spot_krw;
        return { title: `${ko} 단일종목 레버·인버스 ETF 비율`,
            html: msHistBlock(msStockLetfSeries(ticker, ko))
            + `<h3 class="fin-sub">오늘 값</h3>`
            + msTable(['항목', '값'], [
                ['LETF 거래대금', msJo(st.letf_trading_value_krw)],
                ['현물 당일 거래대금', msJo(spotTv)],
                ['LETF / 현물 비율', finPct(st.letf_turnover_ratio)],
                ['LETF 합계 순자산 (AUM)', msAumCell(st.letf_aum_sum_krw, st.letf_aum_quality)],
            ])
            + `<p class="fin-note">관측일 ${finEsc(m.as_of || '—')}. 거래대금 기준 관측치이며 보유 포지션이나 다음 가격 방향이 아닙니다.
               ${msHistRows('stockLetf').filter((r) => r.ticker === ticker).length < MS_HIST_MIN_OBS ? '일별 이력이 아직 쌓이지 않아 오늘 값만 있습니다.' : ''}</p>` };
    }
    if (key === 'letf_cat') {
        const cs = m.letf_category_share || {};
        const by = cs.by_category || {};
        const CAT_KO = { index: '지수', sector: '섹터', single_stock: '단일종목 (삼전·하닉)', overseas: '해외' };
        // Sorted by size: the point of this table is that 지수 dwarfs the rest,
        // which an insertion-ordered listing hides.
        const catRows = Object.entries(by).sort((a, b) =>
            (b[1].trading_value_krw || 0) - (a[1].trading_value_krw || 0));
        return { title: '레버리지·인버스 ETF 거래대금 비율 추이',
            html: msHistBlock([MS_HIST_SERIES['lev:ratio'], MS_HIST_SERIES['lev:kospi_tv']])
            + (catRows.length ? `<h3 class="fin-sub">오늘 분류별 거래대금</h3>`
                + msTable(['분류', '상품 수', '거래대금', '레버·인버스 내 비중', '코스피 현물 대비'],
                    catRows.map(([k, v]) => [
                        finEsc(CAT_KO[k] || k), msNum(v.n_products), msJo(v.trading_value_krw),
                        Number.isFinite(v.share_of_lev_tv_pct) ? `${v.share_of_lev_tv_pct.toFixed(1)}%` : '—',
                        Number.isFinite(v.share_of_kospi_tv_pct) ? `${v.share_of_kospi_tv_pct.toFixed(2)}%` : '—',
                    ])) : '')
            + `<p class="fin-note">
               <strong>레버·인버스 내 비중</strong> = 그 분류 ÷ 레버·인버스 ETF 전체(${msJo(cs.levered_inverse_tv_krw)}) — 네 분류를 더하면 100%입니다.<br>
               <strong>코스피 현물 대비</strong> = 그 분류 ÷ 코스피 현물 거래대금(${msJo(cs.kospi_cash_tv_krw)}) — 분모가 다른 시장이라 점유율이 아니고, 다 더해도 100%가 되지 않습니다.</p>` };
    }
    // The chart already shows the shape of this distribution; the modal is for
    // reading exact per-band figures, so it adds the numeric columns the bars
    // cannot carry rather than repeating the bars alone.
    if (key === 'price_level_detail') {
        const { isIndex, isTw, src, pts, rows } = msLevelsCompute(D);
        const who = isTw ? '대만 가권' : isIndex ? '코스피 지수' : ((D.levels || {}).tickers || {})[MS_TICKER]?.label_ko || MS_TICKER;
        const NM = isTw ? MS_TW_NAMES : { retail: '개인', foreign: '외국인', inst: '기관' };
        if (!rows.length) return { title: `${who} 가격대별 상세`, html: `<p class="fin-note">${msMissing('구간별 수급 없음')}</p>`, key };
        return { title: `${who} 가격대별 상세 · ${pts.length}거래일`,
            html: msDivergingBars(rows, {
                legend: ['retail', 'foreign', 'inst'].map((k) => ({ key: k, name: NM[k] })),
            })
            + msTable(['가격대', '거래일', NM.retail, NM.foreign, NM.inst, '합계', '외국인 보유율(평균)'],
                rows.map((r) => {
                    const [rt, fg, it] = r.series.map((s) => s.value);
                    const sum = rt + fg + it;
                    const cell = (v) => `<span class="${v >= 0 ? 'fin-up' : 'fin-down'}">${msEok(v)}</span>`;
                    return [finEsc(r.label), finEsc(r.sub), cell(rt), cell(fg), cell(it), cell(sum),
                        Number.isFinite(r.foreign_hold) ? `${r.foreign_hold.toFixed(2)}%` : '—'];
                }))
            + `<p class="fin-note">표시 구간 ${finEsc(pts[0]?.date || '')} ~ ${finEsc(pts[pts.length - 1]?.date || '')} · 단위 ${isTw ? '억 대만달러' : '억원'}.
               일별 순매수를 종가 레벨에 귀속해 합산한 값이며, 체결 단위 매집도가 아닙니다.
               quality ${finEsc(src.quality || '—')} · 출처 ${finEsc(src.source || '—')}.</p>`, key };
    }
    // One price band, opened from a click on its row in the chart: which days
    // the price sat in that band, and who was buying on each of them. The
    // chart can only show the band's total, which hides a band where one
    // group bought early and sold late back to roughly zero.
    if (key.startsWith('band:')) {
        const { isIndex, isTw, tickers, pts, bins, rows } = msLevelsCompute(D);
        const bi = Number(key.slice(5));
        const band = bins[bi], row = rows[bi];
        if (!band || !row) return null;
        const who = isTw ? '대만 가권' : isIndex ? '코스피 지수' : (tickers[MS_TICKER] || {}).label_ko || MS_TICKER;
        const NM = isTw ? MS_TW_NAMES : { retail: '개인', foreign: '외국인', inst: '기관' };
        const inBand = pts.filter((d) => d.close >= band.price_lo && d.close < band.price_hi);
        const cell = (v) => `<span class="${v >= 0 ? 'fin-up' : 'fin-down'}">${msEok(v)}</span>`;
        return { title: `${who} · ${msNum(band.price_lo)} ~ ${msNum(band.price_hi)} 구간`,
            html: msDivergingBars([row], { legend: ['retail', 'foreign', 'inst'].map((k) => ({ key: k, name: NM[k] })) })
                + `<h3 class="fin-sub">이 구간에 있었던 ${inBand.length}거래일</h3>`
                + msTable(['날짜', '종가', NM.retail, NM.foreign, NM.inst],
                    inBand.map((d) => [finEsc(d.date), msNum(d.close), cell(d._retail), cell(d._foreign), cell(d._inst)]))
                + `<p class="fin-note">단위 ${isTw ? '억 대만달러' : '억원'} · 위 막대는 이 구간 전체 합계, 아래 표는 그 합계를 만든 하루하루입니다.
                   합계가 0에 가까워도 안에서 크게 사고 판 날이 있을 수 있습니다.</p>`, key };
    }
    // "종가일 수급" names one day; a single day's net-buying has no price
    // spread to attribute it to, so this widens to the 5 trading days ending
    // there -- what the price-level chart calls a bin, here a single week is
    // short enough that per-day rows read cleaner than binning them again.
    if (key.startsWith('week:')) {
        const [, ticker, anchorDate] = key.split(':');
        const info = ((D.levels || {}).tickers || {})[ticker];
        const days = (info || {}).days || [];
        const idx = days.findIndex((d) => d.date === anchorDate);
        if (idx < 0) return { title: `${(info || {}).label_ko || ticker} 그 주`, html: `<p class="fin-note">${msMissing('해당 날짜 없음')}</p>`, key };
        const week = days.slice(Math.max(0, idx - 4), idx + 1);
        const rows = week.map((d) => ({
            label: finEsc(d.date), sub: `종가 ${msNum(d.close)}`,
            series: [
                { key: 'retail', name: '개인', value: (d.retail_net_krw || 0) / 1e8 },
                { key: 'foreign', name: '외국인', value: (d.foreign_net_krw || 0) / 1e8 },
                { key: 'inst', name: '기관', value: (d.institution_net_krw || 0) / 1e8 },
            ],
            valueText: `개인 ${msEok((d.retail_net_krw || 0) / 1e8)} · 외인 ${msEok((d.foreign_net_krw || 0) / 1e8)}`,
        }));
        return { title: `${(info || {}).label_ko || ticker} · ${finEsc(anchorDate)} 포함 그 주 (${week.length}거래일)`,
            html: msDivergingBars(rows, { legend: [{ key: 'retail', name: '개인' }, { key: 'foreign', name: '외국인' }, { key: 'inst', name: '기관' }] })
                + msTable(['날짜', '종가', '개인', '외국인', '기관'],
                    week.map((d) => {
                        const cell = (v) => `<span class="${v >= 0 ? 'fin-up' : 'fin-down'}">${msEok(v / 1e8)}</span>`;
                        return [finEsc(d.date), msNum(d.close), cell(d.retail_net_krw || 0), cell(d.foreign_net_krw || 0), cell(d.institution_net_krw || 0)];
                    }))
                + `<p class="fin-note">단위 억원 · 하루하루의 실측 순매수이며 체결 단위 매집도가 아닙니다.</p>`, key };
    }
    if (key === 'letf_products') {
        const stocks = Array.isArray(m.stocks) ? m.stocks : [];
        const sel = stocks.find((x) => x.ticker === MS_STOCK) || stocks[0];
        if (!sel) return null;
        return { title: `${sel.name} 단일종목 ETF 상품별`,
            html: msTable(['상품', '배수', '순자산(AUM)', '거래대금', '방향'],
                (sel.products || []).map((p) => [finEsc(p.name), `${p.L > 0 ? '+' : ''}${p.L}배`,
                    msAumCell(p.aum, p.aum_quality),
                    msJo(p.trading_value), p.direction === 'long' ? '정방향' : '인버스']))
                + '<p class="fin-note">NAV는 공개 스냅샷에 없습니다. 거래대금은 실측이며, 순자산(AUM)은 상품마다 관측 또는 시가총액 기반 프록시로 표시가 갈립니다 — 각 행의 괄호를 확인하세요.</p>' };
    }
    if (key.startsWith('ev:')) {
        const sym = key.slice(3);
        const e = (t.evidence_us || []).find((x) => x.symbol === sym);
        if (!e) return null;
        // rules_ko lists every condition that actually fired for this name;
        // the old single rule_ko string always named downside_put_bid even
        // when the row qualified on a gap or short-change rule instead.
        const rules = Array.isArray(e.rules_ko) && e.rules_ko.length ? e.rules_ko
            : e.rule_ko ? [e.rule_ko] : [];
        return { title: `${sym} — 판정 근거`,
            html: msTable(['항목', '값'], [
                ['P/C 거래량', Number.isFinite(e.put_call_volume) ? e.put_call_volume.toFixed(4) : '—'],
                ['P/C 미결제약정', Number.isFinite(e.put_call_oi) ? e.put_call_oi.toFixed(4) : '—'],
                ['옵션 총 거래량', msNum(e.options_total_volume)],
                ['프리마켓 갭', finPct(e.premarket_gap, 2)],
                ['공매도 잔고 증감', Number.isFinite(e.short_chg_pct) ? `${e.short_chg_pct.toFixed(3)}%` : '—'],
                ['당일 수익률', finPct(e.day_return, 3)],
                ['레짐', (e.regimes || []).join(', ')],
                ['스트레스', finEsc(e.stress_level || '')],
            ]) + (rules.length ? `<h4 class="ms-sub-h">발동 조건</h4><ul class="fin-list">${rules.map((r) => `<li>${finEsc(r)}</li>`).join('')}</ul>` : '')
              + (e.premarket_gap_quality && e.premarket_gap_quality !== 'observed'
                  ? `<p class="fin-note">프리마켓 갭 품질: ${finEsc(e.premarket_gap_quality)}</p>` : '') };
    }
    if (key.startsWith('ch:')) {
        const c = (t.channels || {})[key.slice(3)] || {};
        return { title: '관찰 채널 구성',
            html: msTable(['US', 'KR', 'heat', '연결 유형', 'tier', '레짐'],
                (c.drivers || []).map((d) => [finEsc(d.us), finEsc(d.kr),
                    Number.isFinite(d.heat) ? d.heat.toFixed(3) : '—',
                    finEsc(d.edge_type || ''), finEsc(d.tier || ''), (d.regimes || []).join(', ')]))
            + '<p class="fin-note"><code>etf_beta</code>는 미국 ETF 수익률과 국내 종목의 통계적 연동입니다 — 옵션 포지션이 아닙니다. <code>discovered_corr</code>(tier B)는 상관에서 발견된 것이라 가중이 낮습니다.</p>' };
    }
    if (key === 'alert_vix') {
        const a = (D.alerts || {}).us_vix_to_kr || {};
        const rows = Object.entries(a)
            .filter(([, v]) => typeof v !== 'object')
            .map(([k, v]) => [finEsc(k), finEsc(String(v))]);
        return { title: 'VIX → KR 알림 임계값', html: msTable(['항목', '값'], rows) };
    }
    return null;
};


// --- 가상자산 -------------------------------------------------------------------
// Daily history from crypto_board_v1.json (scripts/crypto/build_crypto_board.py)
// plus a live strip from the worker's /api/crypto-live (60 s KV cache). The live
// numbers are only the top cards; every chart is the daily file, so a chart
// never mixes an intraday print into a series of daily closes.
const MS_CR_WINS = [['90', '3개월'], ['365', '1년'], ['1095', '3년'], ['all', '전체']];
let MS_CR_WIN = '365';
let MS_CR_COIN = 'BTC';
let MS_CR_LIVE = null;
let MS_CR_LIVE_AT = 0;
let MS_CR_LIVE_BUSY = false;

const msCrSeries = (D, key) => Object.entries((((D.crypto || {}).series || {})[key]) || {}).sort((a, b) => (a[0] < b[0] ? -1 : 1));
const msCrWin = (rows) => (MS_CR_WIN === 'all' ? rows : rows.slice(-Number(MS_CR_WIN)));
const msCrDate = (d) => `${d.slice(2, 4)}.${d.slice(5, 7)}.${d.slice(8, 10)}`;
const msCrMa = (vals, n) => vals.map((_, i) => {
    if (i + 1 < n) return null;
    let s = 0;
    for (let k = i - n + 1; k <= i; k += 1) { if (!Number.isFinite(vals[k])) return null; s += vals[k]; }
    return s / n;
});
const msCrPct = (v, dg = 2) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(dg)}%` : '—');
const msCrCls = (v) => (Number.isFinite(v) ? (v >= 0 ? 'ms-cr-up' : 'ms-cr-down') : '');

const msCrFetchLive = async (repaint) => {
    if (MS_CR_LIVE_BUSY || Date.now() - MS_CR_LIVE_AT < 55000) return;
    MS_CR_LIVE_BUSY = true;
    try {
        const r = await fetch('/api/crypto-live', { cache: 'no-store' });
        if (r.ok) { MS_CR_LIVE = await r.json(); MS_CR_LIVE_AT = Date.now(); }
    } catch (_) { /* local static server: no worker -- the cards fall back to the daily file */ }
    MS_CR_LIVE_BUSY = false;
    if (MS_TAB === 'crypto') repaint();
};

const msCryptoLive = (D) => {
    const L = MS_CR_LIVE;
    const last = (k) => { const r = msCrSeries(D, k); return r.length ? r[r.length - 1] : null; };
    const coin = (sym) => {
        const live = L && L[sym.toLowerCase()];
        const usd = live && Number.isFinite(live.usd) ? live.usd : (last(`${sym}_usd`) || [])[1];
        const krw = live && Number.isFinite(live.krw) ? live.krw : (last(`${sym}_krw`) || [])[1];
        const chg = live ? live.usd_change_pct : null;
        return msCard(`${sym} 가격`, `$${mmFmt(usd, 0)}`,
            `${Number.isFinite(krw) ? `${mmFmt(krw / 1e4, 0)}만원` : '—'} · <span class="${msCrCls(chg)}">${msCrPct(chg)}</span> (UTC 0시 대비)`);
    };
    const kp = L && L.btc && Number.isFinite(L.btc.kimchi_pct) ? L.btc.kimchi_pct : (last('BTC_kimchi_pct') || [])[1];
    const kpRows = msCrSeries(D, 'BTC_kimchi_pct').slice(-365).map((r) => r[1]).sort((a, b) => a - b);
    const kpRank = Number.isFinite(kp) && kpRows.length ? Math.round(kpRows.filter((v) => v <= kp).length / kpRows.length * 100) : null;
    const fund = L && Number.isFinite(L.btc_funding_pct) ? L.btc_funding_pct : (last('btc_funding_pct') || [])[1];
    const turn = L && Number.isFinite(L.upbit_turnover_24h_tn) ? L.upbit_turnover_24h_tn : (last('upbit_total_turnover_tn') || [])[1];
    const stable = msCrSeries(D, 'stablecoin_bn');
    const st = stable.length ? stable[stable.length - 1][1] : null;
    const st30 = stable.length > 30 ? (st / stable[stable.length - 31][1] - 1) * 100 : null;
    const asOf = L && L.as_of ? `실시간 ${new Date(L.as_of).toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}` : '일별 종가 (실시간 연결 없음)';
    return `
    <section class="fin-block fin-block-wide">
        <h2>지금</h2>
        <p class="fin-lead">${finEsc(asOf)} · 업비트(원화)·OKX(달러) 시세, 1분 간격으로 갱신합니다.</p>
        <div class="fin-cards">
            ${coin('BTC')}
            ${coin('ETH')}
            ${msCard('김치 프리미엄 (BTC)', `<span class="${msCrCls(kp)}">${msCrPct(kp)}</span>`,
                `업비트 원화가 / (달러가 × 원/달러) − 1${kpRank !== null ? ` · 최근 1년 중 상위 ${100 - kpRank}%` : ''}`)}
            ${msCard('BTC 펀딩비 (연환산)', `<span class="${msCrCls(fund)}">${msCrPct(Number.isFinite(fund) ? fund * 1095 : null, 1)}</span>`,
                `8시간 ${msCrPct(fund, 4)} · 양수 = 롱이 숏에 이자를 냄, 레버리지 롱 쏠림 (OKX 무기한)`)}
            ${msCard('업비트 24시간 거래대금', Number.isFinite(turn) ? `${mmFmt(turn, 2)}조원` : '—', `원화마켓 전 종목${L && L.upbit_krw_markets ? ` ${L.upbit_krw_markets}개` : ''}`)}
            ${msCard('스테이블코인 유통량', Number.isFinite(st) ? `$${mmFmt(st, 0)}B` : '—', `30일 ${msCrPct(st30, 1)} · 코인 시장의 달러 유동성`)}
        </div>
    </section>`;
};

const msCrypto = (D) => {
    if (!D.crypto || !D.crypto.series) {
        return `<section class="fin-block fin-block-wide"><p class="fin-note">가상자산 자료(<code>crypto_board_v1.json</code>)를 찾지 못했습니다. 일일 워크플로가 만듭니다.</p></section>`;
    }
    const notes = D.crypto.notes_ko || {};
    const panel = (p) => `<div class="mm-chart-box">${mmPanelView({ compare_ko: '전일', ...p })}</div>`;
    const sym = MS_CR_COIN;

    const px = msCrWin(msCrSeries(D, `${sym}_usd`));
    const allPx = msCrSeries(D, `${sym}_usd`).map((r) => r[1]);
    const off = allPx.length - px.length;
    const ma50 = msCrMa(allPx, 50).slice(off), ma200 = msCrMa(allPx, 200).slice(off);
    const kim = msCrWin(msCrSeries(D, `${sym}_kimchi_pct`));
    const stable = msCrWin(msCrSeries(D, 'stablecoin_bn'));
    const oi = msCrWin(msCrSeries(D, 'btc_oi_bn'));
    const fund = msCrWin(msCrSeries(D, 'btc_funding_pct'));
    const turnB = Object.fromEntries(msCrSeries(D, 'BTC_upbit_turnover_tn'));
    const turnE = Object.fromEntries(msCrSeries(D, 'ETH_upbit_turnover_tn'));
    const turnDates = msCrWin(Object.keys(turnB).sort());
    const total = Object.fromEntries(msCrSeries(D, 'upbit_total_turnover_tn'));
    const dense = (n) => (n > 400 ? 'lines' : 'bars');

    return `
    ${msCryptoLive(D)}
    <section class="fin-block fin-block-wide">
        <div class="mm-tabs ms-flow-tabs" role="group" aria-label="코인과 기간">
            ${['BTC', 'ETH'].map((c) => `<button class="mm-view-btn ${c === sym ? 'on' : ''}" data-ms-cr-coin="${c}">${c}</button>`).join('')}
            <span style="width:12px"></span>
            ${MS_CR_WINS.map(([id, ko]) => `<button class="mm-view-btn ${id === MS_CR_WIN ? 'on' : ''}" data-ms-cr-win="${id}">${finEsc(ko)}</button>`).join('')}
        </div>
        <h2>${sym} 가격과 이동평균</h2>
        ${panel({ id: 'cr_px', label: `${sym} 가격`, type: 'lines', unit: '달러', dates: px.map((r) => msCrDate(r[0])),
            series: [{ label: `${sym} (달러)`, values: px.map((r) => r[1]) }, { label: '50일선', values: ma50 }, { label: '200일선', values: ma200 }],
            note_ko: `일별 종가(UTC 0시). 가격이 200일선 위면 장기 상승 추세로 봅니다. 출처: ${(D.crypto.sources || {})[`${sym}_usd`] || 'Yahoo'}.` })}
        <h2>김치 프리미엄 (${sym})</h2>
        ${panel({ id: 'cr_kimchi', label: '김치 프리미엄', type: dense(kim.length), unit: '%', dates: kim.map((r) => msCrDate(r[0])),
            series: [{ label: '김치 프리미엄', values: kim.map((r) => r[1]) }],
            note_ko: `${notes.kimchi || ''} 국내 개인 수요가 해외보다 뜨거우면 커지고, 2017년 말·2021년 봄처럼 과열기에는 10~50%까지 벌어졌습니다.` })}
    </section>
    <section class="fin-block fin-block-wide">
        <h2>스테이블코인 유통량</h2>
        ${panel({ id: 'cr_stable', label: '스테이블코인', type: 'lines', unit: '10억달러', dates: stable.map((r) => msCrDate(r[0])),
            series: [{ label: '달러 스테이블코인 합계', values: stable.map((r) => r[1]) }], note_ko: notes.stable || '' })}
        <h2>BTC 선물 레버리지</h2>
        ${panel({ id: 'cr_oi', label: '미결제약정', type: dense(oi.length), unit: '10억달러', dates: oi.map((r) => msCrDate(r[0])),
            series: [{ label: '미결제약정 (OKX)', values: oi.map((r) => r[1]) }], note_ko: notes.oi || '' })}
        ${panel({ id: 'cr_funding', label: '펀딩비', type: dense(fund.length), unit: '%', dates: fund.map((r) => msCrDate(r[0])),
            series: [{ label: '펀딩비 (연환산)', values: fund.map((r) => r[1] * 1095) }],
            note_ko: `${notes.funding || ''} 차트는 8시간 값 × 3 × 365 = 연환산(%)입니다. 연 10%를 넘으면 레버리지 롱이 과열된 구간으로 봅니다.` })}
        <p class="fin-note">OKX가 미결제약정 180일, 펀딩비 약 3개월만 제공해서, 그 이전은 비어 있고 매일 쌓입니다.</p>
    </section>
    <section class="fin-block fin-block-wide">
        <h2>업비트 거래대금</h2>
        ${panel({ id: 'cr_turn', label: '업비트 거래대금', type: turnDates.length > 400 ? 'lines' : 'stack', unit: '조원', dates: turnDates.map(msCrDate),
            series: [{ label: 'BTC', values: turnDates.map((d) => turnB[d] ?? null) }, { label: 'ETH', values: turnDates.map((d) => turnE[d] ?? null) }],
            line: Object.keys(total).length >= 2 ? { label: '원화마켓 전체(24시간)', values: turnDates.map((d) => total[d] ?? null) } : undefined,
            note_ko: `BTC·ETH 원화 일 거래대금(조원, 업비트 일봉). ${notes.upbit || ''}` })}
    </section>`;
};

// The host element is shared with the other finance views (e.g. 기업 재무
// 계산기). Anything that paints after an await or a timer -- the first data
// load, the crypto tab's live refresh -- must first check that this render
// still owns it, or it draws 시장 미시구조 over whatever view the user moved to
// (reported 2026-12-10: the calculator jumped to the 가상자산 tab).
let MS_RENDER_SEQ = 0;
const renderMicrostructure = async (host) => {
    const seq = String(++MS_RENDER_SEQ);
    host.dataset.msSeq = seq;
    const alive = () => host.isConnected && host.dataset.msSeq === seq && !!host.querySelector('[data-ms-root]')
        && MS_RENDER_SEQ === Number(seq);
    host.innerHTML = `<div class="fin-wrap" data-ms-root><p class="fin-loading">시장 미시구조 자료를 받는 중…</p></div>`;
    // /fin_derivatives/<tab> picks the tab (shared links, back/forward). A bare
    // /fin_derivatives keeps whatever tab is set (msOpenTab from the home card).
    const seg = (window.location.pathname.split('/')[2] || '').trim();
    if (seg && MS_TABS.some((t) => t.id === seg)) MS_TAB = seg;

    if (!MS_DATA) {
        const keys = Object.keys(MS_FILES);
        const got = await Promise.all(keys.map((k) => msGet(MS_FILES[k])));
        MS_DATA = {};
        keys.forEach((k, i) => { MS_DATA[k] = got[i]; });
    }
    // The append-only logs are optional: absent until the daily job writes them,
    // so a failure here must not keep the snapshot panels from rendering.
    if (!MS_HIST) {
        const hk = Object.keys(MS_HIST_FILES);
        const hgot = await Promise.all(hk.map((k) => msGetJsonl(MS_HIST_FILES[k])));
        MS_HIST = {};
        hk.forEach((k, i) => { MS_HIST[k] = hgot[i]; });
    }
    if (!alive()) return;  // the user left while the files were loading
    const D = MS_DATA;
    if (!Object.values(D).some(Boolean)) {
        host.innerHTML = finPlaceholder('시장 미시구조', '수급 불균형 · 가격대별 체결 · 해외-국내 선행',
            '스냅샷 JSON을 찾지 못했습니다. 일일 워크플로가 <code>public/data/</code> 에 산출합니다.');
        return;
    }

    // Each tab's own drill-down (which ticker/stock/product/coin you clicked
    // into) restores from the URL path the same way the tab segment above
    // does -- a shared link or the back button should land on the exact
    // thing that was open, not just the tab it lives on. A ticker/stock code
    // is opaque, so the path carries its actual label instead and this looks
    // the code back up ("가격대별 체결의 url에 왜 ?가 들어감, 최대한 이름
    // 반영하면서 들어가야지", 2026-12-04) -- which needs D loaded, so this
    // runs after the fetch above rather than before it like the tab segment
    // does. An unmatched or malformed segment just leaves that tab's state
    // at its default; every reader downstream already tolerates MS_TICKER/
    // MS_STOCK being null. Modal-level state (가격대별 상세 표 등) is
    // deliberately left out -- msModalFor has 15+ dynamic key shapes,
    // several depending on data not loaded yet here, and getting every one
    // right on a cold load is a separate, larger piece of work.
    const levelsTickers = (D.levels || {}).tickers || {};
    const tickerCodeByName = new Map(Object.entries(levelsTickers).map(([code, t]) => [t.label_ko || code, code]));
    const tangleStocks = Array.isArray((D.micro || {}).stocks) ? D.micro.stocks : [];
    const stockCodeByName = new Map(tangleStocks.map((s) => [s.name || s.ticker, s.ticker]));
    const restSegs = window.location.pathname.split('/').slice(3).filter(Boolean)
        .map((s) => { try { return decodeURIComponent(s); } catch { return s; } });
    if (MS_TAB === 'levels') {
        let i = 0;
        if (restSegs[i] === 'high_vol') { MS_UNIVERSE = 'high_vol'; i += 1; }
        // 대만 가권(MS_TW) has no entry in the KR tickers map -- it's its own
        // already-readable symbol, same idea as crypto's BTC/ETH below.
        if (restSegs[i] === MS_TW) MS_TICKER = MS_TW;
        else if (restSegs[i] && tickerCodeByName.has(restSegs[i])) MS_TICKER = tickerCodeByName.get(restSegs[i]);
    } else if (MS_TAB === 'tangle') {
        if (restSegs[0] && stockCodeByName.has(restSegs[0])) MS_STOCK = stockCodeByName.get(restSegs[0]);
    } else if (MS_TAB === 'overseas') {
        if (restSegs[0]) MS_OVERSEAS_GROUP = restSegs[0];
        if (restSegs[1]) MS_OVERSEAS_PRODUCT = restSegs[1];
    } else if (MS_TAB === 'chain' && window.LeaderSuppliers) {
        await window.LeaderSuppliers.load();
        if (!alive()) return;
        window.LeaderSuppliers.restore(restSegs);
    } else if (MS_TAB === 'crypto') {
        if (restSegs[0] === 'BTC' || restSegs[0] === 'ETH') MS_CR_COIN = restSegs[0];
    }

    // Each tab writes only its own drill-down, as path segments carrying the
    // actual name/id rather than a raw code or a query string -- the window/
    // period pickers (MS_PERIOD, MS_CR_WIN, MS_FLOW_WIN, ...) and the
    // 예탁·신용/보유율 toggles stay session-only. Those are chart display
    // settings, not a different thing to look at; what counts as "들어가는
    // 것" here is which instrument this tab is showing. The group segment is
    // written even when it's the default 'hynix' as soon as a product is
    // picked, so the two segments' positions ([group, product]) never need
    // a value check to tell apart on the way back in.
    const syncUrl = (push) => {
        if (!window.location.pathname.startsWith('/fin_derivatives')) return;
        const segs = [];
        if (MS_TAB === 'levels') {
            if (MS_UNIVERSE === 'high_vol') segs.push('high_vol');
            if (MS_TICKER) segs.push(levelsTickers[MS_TICKER]?.label_ko || MS_TICKER);
        } else if (MS_TAB === 'tangle' && MS_STOCK) {
            segs.push(tangleStocks.find((x) => x.ticker === MS_STOCK)?.name || MS_STOCK);
        } else if (MS_TAB === 'overseas') {
            if (MS_OVERSEAS_GROUP !== 'hynix' || MS_OVERSEAS_PRODUCT) segs.push(MS_OVERSEAS_GROUP);
            if (MS_OVERSEAS_PRODUCT) segs.push(MS_OVERSEAS_PRODUCT);
        } else if (MS_TAB === 'chain') {
            segs.push(...(window.LeaderSuppliers ? window.LeaderSuppliers.segments() : []));
        } else if (MS_TAB === 'crypto' && MS_CR_COIN !== 'BTC') {
            segs.push(MS_CR_COIN);
        }
        const want = `/fin_derivatives/${MS_TAB}${segs.length ? `/${segs.map(encodeURIComponent).join('/')}` : ''}`;
        if (window.location.pathname === want) return;
        window.history[push ? 'pushState' : 'replaceState']({ target: 'fin_derivatives' }, '', want);
    };
    syncUrl(false);

    const paint = () => {
        const tab = MS_TABS.find((x) => x.id === MS_TAB) || MS_TABS[0];
        host.innerHTML = `
        <div class="fin-wrap" data-ms-root>
            <div class="fin-head">
                <h1>시장 미시구조</h1>
                <p class="fin-head-en">Market Microstructure</p>
                <p>공개·지연 데이터입니다. 값이 없는 항목은 채우지 않고 비워 둡니다. 투자 권유가 아닙니다.</p>
            </div>
            <div class="mm-tabs" role="tablist">
                ${MS_TABS.map((x) => `<button class="mm-tab ${x.id === MS_TAB ? 'on' : ''}" data-ms-tab="${x.id}">${finEsc(x.label)}</button>`).join('')}
            </div>
            <p class="mm-tab-desc">${finEsc(tab.blurb)}</p>
            ${MS_TAB === 'tangle' ? msTangle(D)
                : MS_TAB === 'overseas' ? msOverseas(D)
                : MS_TAB === 'levels' ? msLevelsTab(D)
                : MS_TAB === 'derivatives' ? msDerivatives(D)
                : MS_TAB === 'crypto' ? msCrypto(D)
                : MS_TAB === 'chain' ? (window.LeaderSuppliers ? window.LeaderSuppliers.html() : '')
                : msUsKr(D)}
            ${MS_MODAL ? `
            <div class="ms-modal-back" data-ms-modal-close="1">
                <div class="ms-modal" role="dialog">
                    <div class="ms-modal-head">
                        <h3>${finEsc(MS_MODAL.title)}</h3>
                        <button class="mm-close" data-ms-modal-close="1" aria-label="닫기">✕</button>
                    </div>
                    ${MS_MODAL.html}
                </div>
            </div>` : ''}
        </div>`;

        const on = (sel, fn) => host.querySelectorAll(sel).forEach((b) => b.addEventListener('click', (e) => fn(b, e)));
        on('[data-ms-tab]', (b) => { MS_TAB = b.dataset.msTab; MS_MODAL = null; syncUrl(true); paint(); });
        on('[data-ms-cr-win]', (b) => { MS_CR_WIN = b.dataset.msCrWin; paint(); });
        on('[data-ms-cr-coin]', (b) => { MS_CR_COIN = b.dataset.msCrCoin; syncUrl(true); paint(); });
        host.querySelector('[data-ms-overseas-group]')?.addEventListener('change', (e) => {
            MS_OVERSEAS_GROUP = e.target.value; MS_OVERSEAS_PRODUCT = null; syncUrl(true); paint();
        });
        host.querySelector('[data-ms-overseas-product]')?.addEventListener('change', (e) => {
            MS_OVERSEAS_PRODUCT = e.target.value; syncUrl(true); paint();
        });
        on('[data-ms-stock]', (b) => {
            MS_STOCK = b.dataset.msStock;
            // The row's own button doubles as ticker-select + drilldown open,
            // so the modal has to look up the ticker that was just picked.
            if (b.dataset.msModal) { MS_MODAL_KEY = b.dataset.msModal; MS_MODAL = msModalFor(MS_MODAL_KEY, D); }
            syncUrl(true);
            paint();
        });
        on('[data-ms-univ]', (b) => { MS_UNIVERSE = b.dataset.msUniv; syncUrl(true); paint(); });
        // The price-level modal is computed from MS_PERIOD, so it has to be
        // rebuilt when the window changes rather than left showing stale bands.
        on('[data-ms-period]', (b) => {
            MS_PERIOD = b.dataset.msPeriod;
            if (MS_MODAL_KEY === 'price_level_detail') MS_MODAL = msModalFor(MS_MODAL_KEY, D);
            paint();
        });
        on('[data-ms-nps-view]', (b) => { MS_NPS_VIEW = b.dataset.msNpsView || 'path'; paint(); });
        on('[data-ms-xm]', (b) => { MS_XM_TARGET = b.dataset.msXm; msXmStore(MS_XM_TARGET); paint(); });
        on('[data-ms-uskr-dir]', (b) => {
            MS_USKR_DIR = MS_USKR_DIRS.includes(b.dataset.msUskrDir) ? b.dataset.msUskrDir : 'kr_us';
            try { localStorage.setItem('ms_uskr_dir', MS_USKR_DIR); } catch (_) { /* private mode */ }
            paint();
        });
        if (MS_TAB === 'uskr' && MS_USKR_DIR === 'us_tw' && MS_TW_DATA === null && window.TwDirection) {
            window.TwDirection.load().then((d) => { MS_TW_DATA = d || false; if (alive() && MS_TAB === 'uskr') paint(); })
                .catch(() => { MS_TW_DATA = false; });
        }
        if (MS_TAB === 'chain' && window.LeaderSuppliers) {
            window.LeaderSuppliers.wire(host, () => { syncUrl(true); paint(); });
            if (!window.LeaderSuppliers.loaded()) {
                window.LeaderSuppliers.load().then(() => { if (alive() && MS_TAB === 'chain') paint(); });
            }
        }
        on('[data-ms-ticker]', (b) => { MS_TICKER = b.dataset.msTicker || null; MS_TAB = 'levels'; syncUrl(true); paint(); });
        on('[data-ms-credit]', () => { MS_CREDIT_ON = !MS_CREDIT_ON; paint(); });
        on('[data-ms-hold]', () => { MS_HOLD_ON = !MS_HOLD_ON; paint(); });
        // The three balance cards jump to the same-date overlay rather than
        // opening a card-specific modal, so 예탁금/신용융자/미수금 stay on
        // the overlay's per-series scale instead of gaining a second,
        // shared-axis chart of their own.
        on('[data-ms-credit-open]', () => {
            MS_TAB = 'levels';
            MS_CREDIT_ON = true;
            syncUrl(true);
            paint();
            host.querySelector('.ms-plc')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
        });
        // :not([data-ms-stock]) because that combination is handled above --
        // otherwise this listener would double-fire on the same click and
        // paint() twice.
        on('[data-ms-modal]:not([data-ms-stock])', (b) => { MS_MODAL_KEY = b.dataset.msModal; MS_MODAL = msModalFor(MS_MODAL_KEY, D); paint(); });
        // Switching the window re-renders the modal that is already open, so the
        // chart changes under the same heading rather than closing.
        on('[data-ms-hist-period]', (b) => {
            MS_HIST_PERIOD = b.dataset.msHistPeriod;
            if (MS_MODAL_KEY) MS_MODAL = msModalFor(MS_MODAL_KEY, D);
            paint();
        });
        on('[data-ms-modal-close]', (b, e) => { if (e.target === b) { MS_MODAL = null; MS_MODAL_KEY = null; paint(); } });
        on('[data-ms-flow-product]', (b) => { MS_FLOW_PRODUCT = b.dataset.msFlowProduct; paint(); });
        on('[data-ms-flow-win]', (b) => { MS_FLOW_WIN = b.dataset.msFlowWin; paint(); });
        on('[data-ms-oi-win]', (b) => { MS_OI_WIN = b.dataset.msOiWin; paint(); });
        on('[data-ms-prog-win]', (b) => { MS_PROG_WIN = b.dataset.msProgWin; paint(); });
        on('[data-ms-cc-win]', (b) => { MS_CC_WIN = b.dataset.msCcWin; paint(); });
        mmWireCharts(host);
        msWireMultiCharts(host);
        msWirePlcHover(host);
        if (MS_TAB === 'crypto') {
            const repaintIfShown = () => { if (alive()) paint(); };
            msCrFetchLive(repaintIfShown);
            // Refresh the live strip while this tab stays on screen.
            clearTimeout(window.__msCrTimer);
            window.__msCrTimer = setTimeout(() => { if (MS_TAB === 'crypto' && alive()) msCrFetchLive(repaintIfShown); }, 60000);
        }
    };
    paint();
};
