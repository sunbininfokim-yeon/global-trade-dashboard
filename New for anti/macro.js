// Macro monitor for Global Trade Dashboard -- world map, per-country
// indicator chips, and the drawer with history charts and status panels.
//
// Split out of app.js (2026-08-20). app.js is shared by several parallel
// sessions, and a squash merge replaces whole regions rather than diffing
// them, which has silently deleted unrelated work from main before (see
// trade.js). This domain calls nothing outside itself.
//
// Loaded BEFORE market-microstructure.js and calculator.js, which call
// mmLineChart and mmFmt from here. Non-module scripts share one global scope,
// so these top-level declarations are visible to them the same as before.
// Relies on globals still in app.js: finEsc and the DOM helpers.

// === 매크로 모니터 =========================================================
//
// Engine and schema are Cursor's (scripts/macro_monitor); this file only draws.
// The map is the view -- no side dashboards -- so a country opens as an overlay
// on top of the globe rather than pushing it aside.
let MM_INDEX = null;
let MM_COUNTRY = null;          // currently opened country payload
let MM_TAB = 'liquidity';
let MM_CHART = null;            // { indicatorId, window }
let MM_CPI_STRUCTURE = null;    // U.S. CPI relationship map/snapshot, loaded on demand
const MM_CPI_CONTRIB = {};      // file -> us/kr_cpi_contrib_v1.json: item contributions, loaded when the tab opens
const MM_CPI_CONTRIB_PROMISE = {};
// #1149 US CPI watch files (small; read once when a US CPI card opens):
//   internal  us_cpi_internal_watch_v1.json  each item's MoM against its own prior-36-month P90 (BLS, monthly)
//   watch     us_cpi_watch_v1.json           external prices before the next CPI (weekly + release D-3)
//   food      us_cpi_food_watch_v1.json      USDA wholesale egg alert (weekdays)
//   evidence  us_cpi_release_evidence_v1.json  after a release: unusual CPI moves set against external prices
const MM_CPI_WATCH = {};
let MM_CPI_WATCH_STARTED = false;
let MM_CPI_STRUCTURE_PROMISE = null;
let MM_CPI_STRUCTURE_ERROR = '';
let MM_QUALITY_PROMISE = null;  // U.S. official-document layer; loaded only for USA
let MM_STATEMENT_DIFF_PROMISE = null;  // FOMC statement wording diffs; loaded only for USA
let MM_CB_PROMISE = null;       // KOR/JPN/GBR/EMU policy-board panel (cb_policy_v1.json)
let MM_FOMC_OPEN = false;       // U.S. policy panel: is the meeting-detail fold under the rate decision open

const mmFetch = async (iso3) => {
    const q = iso3 ? `?country=${encodeURIComponent(iso3)}` : '';
    const res = await fetch(`/api/macro-monitor${q}`);
    if (!res.ok) throw new Error(`매크로 데이터를 못 받았습니다 (${res.status})`);
    return res.json();
};

// us_macro_quality_v1.json is built from point-in-time official-release
// extracts (build_us_macro_quality.py), not the FRED/Yahoo overlay the rest
// of the country pack uses -- fetched as its own static asset rather than
// folded into /api/macro-monitor, which has no notion of this document layer.
const mmQualityFetch = async () => {
    if (!MM_QUALITY_PROMISE) {
        MM_QUALITY_PROMISE = fetch('/public/data/us_macro_quality_v1.json', { cache: 'no-cache' })
            .then((res) => {
                if (!res.ok) throw new Error(`정책 문서 데이터를 못 받았습니다 (${res.status})`);
                return res.json();
            });
    }
    return MM_QUALITY_PROMISE;
};

// fomc_statement_diff_v1.json is a word-level redline between each meeting's
// operative text and the previous one (build_fomc_statement_diff.py) -- its
// own file so a wording-diff refresh never touches the vote/roster document
// above, same split as that doc has from macro_monitor_v1.json.
const mmStatementDiffFetch = async () => {
    if (!MM_STATEMENT_DIFF_PROMISE) {
        MM_STATEMENT_DIFF_PROMISE = fetch('/public/data/fomc_statement_diff_v1.json', { cache: 'no-cache' })
            .then((res) => {
                if (!res.ok) throw new Error(`성명서 문구 비교 데이터를 못 받았습니다 (${res.status})`);
                return res.json();
            });
    }
    return MM_STATEMENT_DIFF_PROMISE;
};

// us_cpi_contrib_v1.json (wire_us_cpi_contrib.py) / kr_cpi_contrib_v1.json (wire_kr_cpi_contrib.py): every
// weighted CPI item's contribution, 25 months, headline and core, MoM and YoY -- 0.6-1.3 MB, so a file is read
// only when its 기여도 tab is opened. The card names its file (ind.cpi_contrib.file).
const mmCpiContribFetch = (file) => {
    if (!MM_CPI_CONTRIB_PROMISE[file]) {
        MM_CPI_CONTRIB_PROMISE[file] = fetch(`/${file}`, { cache: 'no-cache' })
            .then((res) => {
                if (!res.ok) throw new Error(`기여도 데이터를 못 받았습니다 (${res.status})`);
                return res.json();
            })
            .then((doc) => { MM_CPI_CONTRIB[file] = doc; if (MM_CHART) mmPaint(); return doc; })
            .catch((err) => { MM_CPI_CONTRIB[file] = { error: String(err.message || err) }; if (MM_CHART) mmPaint(); });
    }
    return MM_CPI_CONTRIB_PROMISE[file];
};

// cb_policy_v1.json: the policy-board panels of the Bank of Korea, Bank of Japan,
// Bank of England and ECB (build_cb_policy.py) -- one file, fetched once, read for
// KOR / JPN / GBR / EMU only.
const mmCbPolicyFetch = async () => {
    if (!MM_CB_PROMISE) {
        MM_CB_PROMISE = fetch('/public/data/cb_policy_v1.json', { cache: 'no-cache' })
            .then((res) => {
                if (!res.ok) throw new Error(`정책위원회 데이터를 못 받았습니다 (${res.status})`);
                return res.json();
            });
    }
    return MM_CB_PROMISE;
};

const mmDelta = (v) => {
    if (v === null || v === undefined || !Number.isFinite(v)) return '';
    const cls = v > 0 ? 'mm-up' : (v < 0 ? 'mm-down' : 'mm-flat');
    const sign = v > 0 ? '+' : '';
    return `<span class="mm-delta ${cls}">${sign}${v.toFixed(1)}%</span>`;
};

// Most of this pack is synthetic. Without a visible state a fixture and a real
// quote look identical, and the per-metric note ("당국 공표·추정") then reads as
// a source claim for a number nobody fetched. The badge carries the state; the
// note stays as the metric's definition.
const MM_STATUS = {
    live: { label: '실데이터', cls: 'live' },
    live_latest: { label: '최근값 실데이터', cls: 'latest' },
    official_snapshot: { label: '공식 문서 스냅샷', cls: 'official' },
    delayed_official: { label: '공식 지연 데이터', cls: 'delayed' },
    demo: { label: '합성 데모', cls: 'demo' },
    unknown: { label: '상태 미확인', cls: 'unknown' },
};
const mmStatus = (s) => MM_STATUS[s] || MM_STATUS.unknown;
const mmStatusBadge = (s) => {
    const st = mmStatus(s);
    return `<span class="mm-data-status mm-data-status-${st.cls}">${st.label}</span>`;
};
// A synthetic series has no observation behind it, so its note has to be read
// as "what this metric means", never as "where this number came from".
// A monthly inflation print is read as four numbers: this month's YoY and MoM,
// each against what the market expected. Consensus has no free public source,
// so its slot renders as a dash -- an empty expectation is information, an
// invented one is not.
const mmPrintPair = (item) => {
    const modes = item.modes || {};
    if (!modes.yoy && !modes.mom) return '';
    const f = item.forecast || {};
    const cell = (mode, fc, tag) => {
        if (!mode) return '';
        const exp = Number.isFinite(fc) ? `${fc.toFixed(2)}%` : '—';
        return `<span class="mm-print">
            <span class="mm-print-tag">${tag}</span>
            <span class="mm-print-act">${finEsc(mode.display ?? '—')}</span>
            <span class="mm-print-exp">(${exp})</span>
        </span>`;
    };
    return `<span class="mm-prints">
        ${cell(modes.yoy, f.yoy_pct, 'YoY')}
        ${cell(modes.mom, f.mom_pct, 'MoM')}
    </span>`;
};

const mmNoteWithState = (item) => {
    const note = item.note_ko || '';
    if (item.data_status !== 'demo') return note;
    return `${note ? note + ' ' : ''}— 이 값은 합성 데모입니다. 위 설명은 지표의 정의이지 이 숫자의 출처가 아닙니다.`;
};

const mmFmt = (v, digits) => {
    if (!Number.isFinite(v)) return '—';
    const a = Math.abs(v);
    const dg = digits ?? (a >= 1000 ? 0 : (a >= 10 ? 1 : 2));
    return v.toLocaleString('ko-KR', { minimumFractionDigits: dg, maximumFractionDigits: dg });
};

// Inline SVG rather than a charting library: the drawer opens and closes on
// every chip click, and avoiding a canvas lifecycle at that rate is worth more
// than the features a library would add. Hover is wired after paint (mmWire).
const MM_W = 760, MM_H = 260, MM_L = 52, MM_R = 16, MM_T = 14, MM_B = 30;

// The Fed balance sheet drawn as two stacks -- what it bought, and who ended
// up holding the cash it paid with -- plus reserves as a share of GDP.
//
// The total-assets line answers "how big" but not "made of what", and the
// composition is where the liquidity signal is: the same 6.7T means different
// things depending on whether the liabilities sit in reserve balances (banks'
// usable cash) or in currency and the TGA, which are not. Reserve balances are
// the bottom band, against the axis, because the question is how much room is
// left before reserves get scarce -- a band floating on three others has no
// readable distance to zero.
//
// Both sides total the same by construction, so they share one y-scale. Drawing
// them to separate scales would make the taller-looking side the bigger one and
// invite a comparison that is not there.
const MM_BS_H = 210, MM_BS_T = 12, MM_BS_B = 26;

const mmStackSide = (side, dates, hi, sideIdx) => {
    const layers = side.layers || [];
    const n = dates.length;

    // A week missing any layer cannot be stacked -- the bands above it would
    // slide down and silently misattribute the gap to a neighbour.
    const ok = [];
    for (let i = 0; i < n; i++) {
        if (layers.every((l) => Number.isFinite((l.values || [])[i]))) ok.push(i);
    }
    if (!ok.length) return '<p class="fin-note">완전한 주차가 없어 누적 그래프를 그릴 수 없습니다.</p>';

    const sx = (k) => MM_L + (k / Math.max(ok.length - 1, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_BS_T + (1 - v / hi) * (MM_BS_H - MM_BS_T - MM_BS_B);

    // Each band is its own closed polygon between the running total below it
    // and the running total including it, so the fills abut exactly.
    let below = new Array(ok.length).fill(0);
    const bands = layers.map((l) => {
        const above = ok.map((i, k) => below[k] + l.values[i]);
        const up = above.map((v, k) => `${sx(k).toFixed(1)},${sy(v).toFixed(1)}`);
        const down = below.map((v, k) => `${sx(k).toFixed(1)},${sy(v).toFixed(1)}`).reverse();
        below = above;
        return `<polygon points="${up.concat(down).join(' ')}" fill="${finEsc(l.color)}" fill-opacity="0.85"/>`;
    }).join('');

    const ticks = [0, 0.5, 1].map((t) => hi * t);
    const last = ok.length - 1;

    return `
    <div class="mm-bs-side" data-mm-bs="${sideIdx}"
         data-rows='${finEsc(JSON.stringify(ok))}'>
        <div class="mm-bs-head">
            <span class="mm-bs-title">${finEsc(side.label_ko || '')}</span>
            <span class="mm-bs-sub">${finEsc(side.note_ko || '')}</span>
        </div>
        <svg class="mm-chart mm-bs-chart" viewBox="0 0 ${MM_W} ${MM_BS_H}" preserveAspectRatio="none"
             role="img" aria-label="${finEsc(side.label_ko || '')} 구성 누적 그래프">
            ${ticks.map((t) => `
                <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t, 1)}</text>`).join('')}
            ${bands}
            ${[0, Math.floor(last / 2), last].map((k) => `<text x="${sx(k).toFixed(1)}" y="${MM_BS_H - 7}"
                class="mm-tick" text-anchor="${k === 0 ? 'start' : (k === last ? 'end' : 'middle')}">${finEsc(dates[ok[k]] || '')}</text>`).join('')}
            <line class="mm-cross mm-bs-cross" x1="0" y1="${MM_BS_T}" x2="0" y2="${MM_BS_H - MM_BS_B}" style="display:none"/>
        </svg>
    </div>`;
};

// Assets and liabilities as two separate blocks -- separate tabs, separate
// scroll position, separate scale -- rather than one panel with both stacks
// glued together. Each still scales to its own max rather than a shared one:
// once they are no longer side by side for a visual "same total" check, a
// shared scale only wastes vertical room in whichever block has the smaller
// swing across the window.
const mmBalanceSideBlock = (side, dates, suffix = '조') => {
    let hi = 0;
    dates.forEach((_, i) => {
        const tot = (side.layers || []).reduce(
            (acc, l) => acc + (Number.isFinite(l.values[i]) ? l.values[i] : 0), 0);
        if (tot > hi) hi = tot;
    });
    hi *= 1.04;

    return `
    <div class="mm-bs mm-bs-solo" data-mm-bs-root="1"
         data-dates='${finEsc(JSON.stringify(dates))}'
         data-side='${finEsc(JSON.stringify({
             label_ko: side.label_ko,
             suffix,
             layers: (side.layers || []).map((l) => ({ label_ko: l.label_ko, color: l.color, values: l.values })),
         }))}'>
        ${mmStackSide(side, dates, hi, 0)}
        <div class="mm-bs-tip" style="display:none"></div>
    </div>`;
};

// One tab per side of any stacked block: the Fed and the other central banks (부채 / 자산), and
// Korea's money aggregates (one side, M1 -> L). The unit suffix and the source come from the block.
const mmBalanceSideView = (ind, sideId) => {
    const bs = ind.balance_sheet || {};
    const side = (bs.sides || []).find((s) => s.id === sideId);
    if (!side) return '<p class="fin-note">구성 자료가 없습니다.</p>';
    const src = bs.source ? ` 출처: ${finEsc(bs.source)}${bs.asof ? ` · ${finEsc(bs.asof)} 기준` : ''}.` : '';
    return `
    ${mmBalanceSideBlock(side, bs.dates || [], bs.unit_suffix || '조')}
    <p class="fin-note">${finEsc(bs.stack_note_ko || '')} ${finEsc(bs.sampling_note_ko || '')}${src}</p>`;
};

const mmBalanceAssetsView = (ind) => {
    const bs = ind.balance_sheet;
    const side = ((bs || {}).sides || []).find((s) => s.id === 'assets');
    if (!side) return '<p class="fin-note">자산 구성 자료가 없습니다.</p>';
    return `
    ${mmBalanceSideBlock(side, bs.dates || [])}
    <p class="fin-note">${finEsc(bs.stack_note_ko || '')} ${finEsc(bs.sampling_note_ko || '')}</p>`;
};

// The reserves/GDP ratio used to repeat here as a full chart under the stack
// AND as a mini spark in the rail (mmReservesRatioRail) -- the same number
// twice on one screen. The rail already carries it, so the tab body stays to
// just the stack.
const mmBalanceLiabilitiesView = (ind) => {
    const bs = ind.balance_sheet;
    const side = ((bs || {}).sides || []).find((s) => s.id === 'liabilities');
    if (!side) return '<p class="fin-note">부채 구성 자료가 없습니다.</p>';
    return `
    ${mmBalanceSideBlock(side, bs.dates || [])}
    <p class="fin-note">${finEsc(bs.stack_note_ko || '')} ${finEsc(bs.sampling_note_ko || '')}</p>`;
};

// Hovering a stack reads that block's own composition at the hovered week --
// each block is a separate tab now, so there is never a second stack visible
// to pair it with.
const mmWireBalanceHover = (root) => {
    const dates = JSON.parse(root.getAttribute('data-dates') || '[]');
    const side = JSON.parse(root.getAttribute('data-side') || 'null');
    const tip = root.querySelector('.mm-bs-tip');
    const panel = root.querySelector('.mm-bs-side');
    if (!tip || !panel || !side) return;

    const rows = JSON.parse(panel.getAttribute('data-rows') || '[]');
    const svg = panel.querySelector('svg');
    if (!svg || !rows.length) return;

    const cross = panel.querySelector('.mm-bs-cross');
    const hide = () => {
        tip.style.display = 'none';
        if (cross) cross.style.display = 'none';
    };

    svg.addEventListener('mousemove', (ev) => {
        const box = svg.getBoundingClientRect();
        const frac = (ev.clientX - box.left) / box.width;
        const span = (MM_W - MM_L - MM_R) / MM_W;
        const k = Math.round(((frac - MM_L / MM_W) / span) * (rows.length - 1));
        const kk = Math.max(0, Math.min(rows.length - 1, k));
        const i = rows[kk];
        const x = MM_L + (kk / Math.max(rows.length - 1, 1)) * (MM_W - MM_L - MM_R);

        if (cross) { cross.setAttribute('x1', x); cross.setAttribute('x2', x); cross.style.display = ''; }

        const rowsOut = side.layers.map((l) => [l, l.values[i]]).filter(([, v]) => Number.isFinite(v));
        const tot = rowsOut.reduce((a, [, v]) => a + v, 0);
        tip.innerHTML = `
            <div class="mm-bs-tip-date">${finEsc(dates[i] || '')}</div>
            <div class="mm-bs-tip-side">
                <div class="mm-bs-tip-head">${finEsc(side.label_ko)}<b>${mmFmt(tot, 2)}${finEsc(side.suffix || '조')}</b></div>
                ${rowsOut.slice().reverse().map(([l, v]) => `
                    <div class="mm-bs-tip-row">
                        <i style="background:${finEsc(l.color)}"></i>
                        <span>${finEsc(l.label_ko)}</span>
                        <b>${mmFmt(v, 2)}${finEsc(side.suffix || '조')}</b>
                        <em>${tot ? (v / tot * 100).toFixed(1) : '—'}%</em>
                    </div>`).join('')}
            </div>`;

        tip.style.display = '';
        const rootBox = root.getBoundingClientRect();
        const px = ev.clientX - rootBox.left;
        tip.style.left = `${px > rootBox.width * 0.55 ? px - tip.offsetWidth - 14 : px + 14}px`;
        tip.style.top = `${Math.max(4, ev.clientY - rootBox.top - 40)}px`;
    });
    svg.addEventListener('mouseleave', hide);
};

// US general elections are on a fixed public schedule (first Tue after first
// Mon in Nov), not something to fetch or estimate -- presidential years are
// divisible by 4, midterms are the even years between. Shaded as the 3 months
// running into the vote, matching how a pre-election cash drawdown would
// actually show up in TGA: a fiscal decision made ahead of it, not on the day.
const mmUsElectionBands = (dates) => {
    if (!dates.length) return [];
    const years = dates.map((d) => Number(String(d).slice(0, 4)));
    const yLo = Math.min(...years), yHi = Math.max(...years);
    const months = [];
    for (let y = yLo - 1; y <= yHi + 1; y++) {
        if (y % 2 !== 0) continue;
        const kind = y % 4 === 0 ? 'president' : 'midterm';
        for (let m = 9; m <= 11; m++) months.push({ ym: `${y}-${String(m).padStart(2, '0')}`, kind });
    }
    const bands = [];
    let cur = null;
    dates.forEach((d, i) => {
        const ym = String(d).slice(0, 7);
        const hit = months.find((m) => m.ym === ym);
        if (hit) {
            if (cur && cur.kind === hit.kind && i === cur.end + 1) cur.end = i;
            else { if (cur) bands.push(cur); cur = { start: i, end: i, kind: hit.kind }; }
        } else if (cur) { bands.push(cur); cur = null; }
    });
    if (cur) bands.push(cur);
    return bands;
};

// Monthly Fed purchases/runoff, Treasuries and MBS as two diverging bar
// series sharing a zero line: above is net buying (QE-style), below is net
// runoff (QT-style), for 280+ months back through QE1 -- the sign already
// carries what "QE" or "QT" would have labelled, without this repo curating
// a policy-era calendar it doesn't have and would otherwise be guessing at.
const MM_QQ_H = 220, MM_QQ_T = 12, MM_QQ_B = 24;

// A percentile of a plain array, index-based (no interpolation -- fine at
// this sample size and this is a display cap, not a statistic reported
// anywhere).
const mmPct = (sortedArr, q) => sortedArr[Math.min(sortedArr.length - 1, Math.floor(sortedArr.length * q))];

const mmQeQtBars = (qq, window) => {
    const allRows = qq.rows || [];
    if (!allRows.length) return '<p class="fin-note">매입·런오프 시계열이 없습니다.</p>';

    const years = window === '20y' ? 20 : 5;
    const cutoff = allRows[allRows.length - 1].month.slice(0, 4) - years;
    const rows = allRows.filter((r) => Number(r.month.slice(0, 4)) > cutoff);
    const n = rows.length;

    // COVID's two emergency months are ~5-10x every other month on record;
    // scaling the axis to fit them would flatten every ordinary QE/QT month
    // into a hairline. Cap is computed from whatever window is on screen
    // (not a fixed COVID date) so it adapts if the window changes or new
    // months arrive -- a bar past the cap is drawn clipped, marked with a
    // break, and labelled with its real value rather than hidden.
    const magnitudes = rows.flatMap((r) => [Math.abs(r.treasuries_bn), Math.abs(r.mbs_bn)])
        .filter(Number.isFinite).sort((a, b) => a - b);
    const cap = magnitudes.length ? mmPct(magnitudes, 0.95) * 2.2 : 0;
    const hasBreak = magnitudes.length && magnitudes[magnitudes.length - 1] > cap;

    const clamp = (v) => Math.max(-cap, Math.min(cap, v));
    const allVals = rows.flatMap((r) => [clamp(r.treasuries_bn), clamp(r.mbs_bn)]).filter(Number.isFinite);
    let lo = Math.min(0, ...allVals), hi = Math.max(0, ...allVals);
    const pad = (hi - lo || 1) * 0.1;
    lo -= pad; hi += pad;

    const sx = (i) => MM_L + (i / Math.max(n - 1, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_QQ_T + (1 - (v - lo) / (hi - lo)) * (MM_QQ_H - MM_QQ_T - MM_QQ_B);
    const zero = sy(0);
    const colW = (MM_W - MM_L - MM_R) / n;
    const bw = Math.max(colW * 0.42, 0.6);

    // A short zigzag at the clipped edge -- the standard "broken axis" mark
    // -- plus the real value written past it, so clipping a bar never hides
    // its number, only its height.
    const breakMark = (x, y, up) => {
        const s = 3.2, dir = up ? -1 : 1;
        const pts = [[x - bw / 2 - 1, y], [x - bw / 4, y + dir * s], [x, y - dir * s],
                     [x + bw / 4, y + dir * s], [x + bw / 2 + 1, y]];
        return `<polyline points="${pts.map(([px, py]) => `${px.toFixed(1)},${py.toFixed(1)}`).join(' ')}" class="mm-qq-break"/>`;
    };

    const bar = (i, v, dx, cls) => {
        if (!Number.isFinite(v) || v === 0) return '';
        const clipped = Math.abs(v) > cap;
        const drawV = clamp(v);
        const y = sy(drawV);
        const x = sx(i) + dx;
        const rect = `<rect class="${cls}${clipped ? ' mm-qq-clipped' : ''}" x="${(x - bw / 2).toFixed(2)}" y="${Math.min(y, zero).toFixed(1)}"
            width="${bw.toFixed(2)}" height="${Math.max(Math.abs(zero - y), 0.5).toFixed(1)}"/>`;
        if (!clipped) return rect;
        return rect + breakMark(x, y, v > 0)
            + `<text x="${x.toFixed(1)}" y="${(v > 0 ? y - 5 : y + 11).toFixed(1)}" class="mm-qq-clip-label"
                text-anchor="middle">${v > 0 ? '+' : ''}${v.toFixed(0)}B</text>`;
    };

    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const yearTicks = [];
    let lastYear = null;
    const yearStep = years > 10 ? 2 : 1;
    rows.forEach((r, i) => {
        const y = r.month.slice(0, 4);
        if (y !== lastYear && Number(y) % yearStep === 0) { yearTicks.push({ i, y }); lastYear = y; }
        else if (y !== lastYear) lastYear = y;
    });

    return `
    <div class="mm-chart-box mm-qq-box" data-mm-qeqt-root="1"
         data-rows='${finEsc(JSON.stringify(rows))}'>
        <svg class="mm-chart mm-qq-chart" viewBox="0 0 ${MM_W} ${MM_QQ_H}" preserveAspectRatio="none" role="img"
             aria-label="연준 국채·MBS 월별 매입·런오프">
            ${ticks.map((t) => `
                <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t, 0)}</text>`).join('')}
            ${rows.map((r, i) => bar(i, r.treasuries_bn, -bw * 0.55, 'mm-qq-bar mm-qq-treas')
                + bar(i, r.mbs_bn, bw * 0.55, 'mm-qq-bar mm-qq-mbs')).join('')}
            <line x1="${MM_L}" y1="${zero.toFixed(1)}" x2="${MM_W - MM_R}" y2="${zero.toFixed(1)}" class="mm-zero"/>
            ${yearTicks.map((t) => `<text x="${sx(t.i).toFixed(1)}" y="${MM_QQ_H - 8}" class="mm-tick" text-anchor="middle">${t.y}</text>`).join('')}
            <line class="mm-cross mm-qq-cross" x1="0" y1="${MM_QQ_T}" x2="0" y2="${MM_QQ_H - MM_QQ_B}" style="display:none"/>
        </svg>
        <div class="mm-qq-legend">
            <span><i class="mm-qq-swatch mm-qq-treas"></i>국채</span>
            <span><i class="mm-qq-swatch mm-qq-mbs"></i>MBS</span>
            <span class="mm-qq-legend-note">위 = 순매입 · 아래 = 런오프(만기상환 후 미재투자)${hasBreak ? ' · ⌇ 표시는 축을 벗어난 값(실제값 표기)' : ''}</span>
        </div>
    </div>`;
};

// Treasury buckets share their colors with the assets stack's own SOMA
// bands (mmBalanceStack); MBS gets its own shades off the same purple the
// assets stack already uses for MBS as a whole, so a reader who has seen
// that chart recognizes the palette here.
const MM_QQ_BUCKET_META = {
    treasuries: {
        le_1y: { label: '국채 ≤1년', color: '#38bdf8' },
        '1_5y': { label: '국채 1–5년', color: '#0ea5e9' },
        '5_10y': { label: '국채 5–10년', color: '#0369a1' },
        gt_10y: { label: '국채 >10년', color: '#0c4a6e' },
    },
    mbs: {
        '30yr': { label: 'MBS 30년물', color: '#8b5cf6' },
        '15yr': { label: 'MBS 15년물', color: '#a78bfa' },
        other: { label: 'MBS 기타', color: '#c4b5fd' },
    },
};

// Slice size is each bucket's share of gross activity (sum of magnitudes) --
// a pie can't show a bucket buying while another runs off in the same wedge
// set, so sign lives in the label/legend instead, and the wedge only ever
// answers "how much of this month's total activity was in this bucket."
const mmQeQtPie = (buckets) => {
    const rows = [];
    for (const product of ['treasuries', 'mbs']) {
        const vals = buckets[product] || {};
        for (const [bid, v] of Object.entries(vals)) {
            if (!Number.isFinite(v) || v === 0) continue;
            const meta = (MM_QQ_BUCKET_META[product] || {})[bid];
            if (!meta) continue;
            rows.push({ ...meta, value: v });
        }
    }
    if (!rows.length) return { svg: '', rows: [] };

    const total = rows.reduce((a, r) => a + Math.abs(r.value), 0);
    const R = 46, CX = 52, CY = 52;
    let angle = -Math.PI / 2;
    const arcs = rows.map((r) => {
        const frac = Math.abs(r.value) / total;
        const a0 = angle;
        angle += frac * Math.PI * 2;
        const a1 = angle;
        const large = (a1 - a0) > Math.PI ? 1 : 0;
        const x0 = CX + R * Math.cos(a0), y0 = CY + R * Math.sin(a0);
        const x1 = CX + R * Math.cos(a1), y1 = CY + R * Math.sin(a1);
        // A single-bucket month (frac ~1) draws as a degenerate arc back to
        // its own start point -- drawn as a full circle instead so one active
        // bucket doesn't render as an invisible sliver.
        if (frac > 0.9995) {
            return `<circle cx="${CX}" cy="${CY}" r="${R}" fill="${finEsc(r.color)}"/>`;
        }
        return `<path d="M${CX},${CY} L${x0.toFixed(2)},${y0.toFixed(2)} A${R},${R} 0 ${large} 1 ${x1.toFixed(2)},${y1.toFixed(2)} Z" fill="${finEsc(r.color)}"/>`;
    }).join('');

    return {
        svg: `<svg class="mm-qq-pie" viewBox="0 0 104 104" role="img" aria-label="이번 달 매입·런오프 구성">${arcs}</svg>`,
        rows: rows.map((r) => ({ ...r, share: total ? Math.abs(r.value) / total * 100 : 0 })),
    };
};

// Empty state before any hover, and the filled state after -- same shape so
// hovering only ever swaps numbers in, never restructures the panel.
const mmQeQtRailBody = (row) => {
    if (!row) {
        return `<p class="mm-news-empty">막대 위에 마우스를 올리면 그 달의 국채·MBS 매입·런오프 금액과 비중이 여기 표시됩니다.</p>`;
    }
    const t = row.treasuries_bn, m = row.mbs_bn;
    const totalAbs = Math.abs(t) + Math.abs(m);
    const share = (v) => totalAbs ? `${(Math.abs(v) / totalAbs * 100).toFixed(0)}%` : '—';
    const row1 = (label, v) => `
        <div class="mm-qq-rail-row">
            <span>${finEsc(label)}</span>
            <b class="${v > 0 ? 'mm-up' : (v < 0 ? 'mm-down' : '')}">${v >= 0 ? '+' : ''}${v.toFixed(1)}B</b>
            <em>${share(v)}</em>
        </div>`;

    // Bucket detail only exists for the recent window this repo has pulled
    // CUSIP-level holdings for; older months keep the two-line product-only
    // breakdown with no pie, rather than a pie with invented slices.
    const pie = row.buckets ? mmQeQtPie(row.buckets) : null;

    return `
        <p class="mm-qq-rail-month">${finEsc(row.month)}</p>
        ${row1('국채', t)}
        ${row1('MBS', m)}
        ${pie && pie.rows.length ? `
        <div class="mm-qq-pie-wrap">
            ${pie.svg}
            <div class="mm-qq-pie-legend">
                ${pie.rows.map((r) => `
                    <div class="mm-qq-pie-row">
                        <i style="background:${finEsc(r.color)}"></i>
                        <span>${finEsc(r.label)}</span>
                        <b class="${r.value > 0 ? 'mm-up' : 'mm-down'}">${r.value >= 0 ? '+' : ''}${r.value.toFixed(1)}B</b>
                        <em>${r.share.toFixed(0)}%</em>
                    </div>`).join('')}
            </div>
        </div>
        <p class="mm-qq-rail-note">만기별·상품별 매입 비중 (뉴욕연준 SOMA 실측, 위 국채·MBS 합계와 회계 기준 차이로 소폭 다를 수 있음)</p>`
        : (row.buckets === undefined ? '' : '<p class="mm-qq-rail-note">이 달은 만기별 세부 자료가 없습니다.</p>')}`;
};

const mmQeQtRail = (row) => `
    <aside class="mm-news mm-qq-rail" id="mm-qeqt-rail">
        <p class="mm-news-head">매입·런오프 상세</p>
        <div id="mm-qeqt-rail-body">${mmQeQtRailBody(row)}</div>
        <p class="mm-news-foot">FRED TREAST·WSHOMCB 실측 · 월간</p>
    </aside>`;

const mmWireQeQtHover = (root) => {
    const box = root.querySelector('[data-mm-qeqt-root]');
    const railBody = root.querySelector('#mm-qeqt-rail-body');
    if (!box || !railBody) return;
    const rows = JSON.parse(box.getAttribute('data-rows') || '[]');
    const svg = box.querySelector('svg');
    const cross = box.querySelector('.mm-qq-cross');
    if (!svg || !rows.length) return;

    svg.addEventListener('mousemove', (ev) => {
        const b = svg.getBoundingClientRect();
        const frac = (ev.clientX - b.left) / b.width;
        const span = (MM_W - MM_L - MM_R) / MM_W;
        const i = Math.round(((frac - MM_L / MM_W) / span) * (rows.length - 1));
        const ii = Math.max(0, Math.min(rows.length - 1, i));
        const x = MM_L + (ii / Math.max(rows.length - 1, 1)) * (MM_W - MM_L - MM_R);
        if (cross) { cross.setAttribute('x1', x); cross.setAttribute('x2', x); cross.style.display = ''; }
        railBody.innerHTML = mmQeQtRailBody(rows[ii]);
    });
    svg.addEventListener('mouseleave', () => {
        if (cross) cross.style.display = 'none';
        railBody.innerHTML = mmQeQtRailBody(null);
    });
};

// Monthly prints (CPI, PCE) are discrete releases, not a continuous level: a
// line between two months implies values in between that were never measured,
// and MoM in particular crosses zero every few months, where a filled line
// reads as one shape instead of alternating months of rises and falls.
const mmBarSeries = (dates, values, opts = {}) => {
    const idx = values.map((v, i) => [i, v]).filter(([, v]) => Number.isFinite(v));
    if (!idx.length) return '<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>';

    const ys = idx.map(([, y]) => y);
    let lo = Math.min(...ys, 0), hi = Math.max(...ys, 0);
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.08;
    lo -= pad; hi += pad;

    const n = values.length;
    const sx = (i) => MM_L + (i / Math.max(n - 1, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const bw = Math.max((MM_W - MM_L - MM_R) / Math.max(n, 1) * 0.72, 1);
    const zero = sy(0);

    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];

    return `
    <div class="mm-chart-box" data-mm-chart-box="1"
         data-dates='${finEsc(JSON.stringify(dates))}'
         data-values='${finEsc(JSON.stringify(values.map((v) => Number.isFinite(v) ? v : null)))}'
         data-geom='${finEsc(JSON.stringify({ lo, hi, n }))}'
         data-unit="${finEsc(opts.unit || '')}">
        <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img"
             aria-label="${finEsc(opts.label || '월별 시계열')} 막대 차트">
            ${ticks.map((t) => `
                <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t)}</text>`).join('')}
            ${idx.map(([i, v]) => {
                const y = sy(v);
                return `<rect class="mm-bar-col${v < 0 ? ' neg' : ''}"
                    x="${(sx(i) - bw / 2).toFixed(1)}" y="${Math.min(y, zero).toFixed(1)}"
                    width="${bw.toFixed(1)}" height="${Math.max(Math.abs(zero - y), 0.6).toFixed(1)}"/>`;
            }).join('')}
            <line x1="${MM_L}" y1="${zero.toFixed(1)}" x2="${MM_W - MM_R}" y2="${zero.toFixed(1)}" class="mm-zero"/>
            ${xAt.map((i) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
                text-anchor="${i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle')}">${finEsc(dates[i] || '')}</text>`).join('')}
            <line class="mm-cross" x1="0" y1="${MM_T}" x2="0" y2="${MM_H - MM_B}" style="display:none"/>
            <circle class="mm-hover-dot" r="4" style="display:none"/>
        </svg>
        <div class="mm-tip-box" style="display:none"></div>
    </div>`;
};

// Detail panels a pipeline attaches to a card (ind.panels): grouped bars, a signed stack with a
// balance line, lines, or a ranked list (bank by bank). One renderer for all of them, so a new
// breakdown is data, not code. First used by the Korean bank credit cards (kr_bank_credit.py).
const MM_PANEL_COLORS = ['#38bdf8', '#f97316', '#a78bfa', '#34d399', '#fb7185', '#facc15', '#e879f9', '#94a3b8'];
const mmPanelNum = (v, unit) => (Number.isFinite(v)
    ? `${v.toLocaleString(undefined, { maximumFractionDigits: Math.abs(v) >= 100 ? 0 : 2 })}${unit === '%' ? '%' : unit ? ` ${unit}` : ''}`
    : '—');

// Observed dots of one quantity against another (reserves against the EFFR-IORB gap), coloured by year so the
// path is readable; no fitted curve. p.xrefs: vertical guide lines.
const mmPanelScatter = (p, note) => {
    const pts = (p.points || []).filter((q) => Number.isFinite(q.x) && Number.isFinite(q.y));
    if (!pts.length) return `<p class="fin-note">그릴 수 있는 관측치가 없습니다.</p>${note}`;
    const span = (vs) => { const a = Math.min(...vs), b = Math.max(...vs), pad = (b - a || 1) * 0.08; return [a - pad, b + pad]; };
    const [x0, x1] = span([...pts.map((q) => q.x), ...(p.xrefs || []).map((r) => r.value)]);
    const [y0, y1] = span(pts.map((q) => q.y));
    const sx = (v) => MM_L + (v - x0) / (x1 - x0) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - y0) / (y1 - y0)) * (MM_H - MM_T - MM_B);
    const years = [...new Set(pts.map((q) => q.date.slice(0, 4)))];
    const color = (d) => MM_PANEL_COLORS[years.indexOf(d.slice(0, 4)) % MM_PANEL_COLORS.length];
    const last = pts[pts.length - 1];
    const at = [0, 0.25, 0.5, 0.75, 1];
    return `
    <p class="mm-view-title">${finEsc(last.date)} 기준 · ${mmPanelNum(last.x, p.x_unit)}, ${mmPanelNum(last.y, p.unit)} (흰 테두리 점)</p>
    <div class="mm-panel-legend">${years.map((y) => `<span class="mm-panel-key"><i style="background:${color(y)}"></i>${y}</span>`).join('')}</div>
    <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="${finEsc(p.label || '')}">
        ${at.map((t) => { const v = y0 + (y1 - y0) * t; return `<line x1="${MM_L}" y1="${sy(v).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(v).toFixed(1)}" class="mm-grid"/><text x="${MM_L - 7}" y="${(sy(v) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${(Math.round(v * 10) / 10 || 0).toFixed(1)}</text>`; }).join('')}
        ${at.map((t) => { const v = x0 + (x1 - x0) * t; return `<text x="${sx(v).toFixed(1)}" y="${MM_H - 8}" class="mm-tick" text-anchor="middle">${v.toFixed(1)}</text>`; }).join('')}
        ${(p.xrefs || []).map((r) => `<line x1="${sx(r.value).toFixed(1)}" y1="${MM_T}" x2="${sx(r.value).toFixed(1)}" y2="${MM_H - MM_B}" class="mm-panel-ref"/><text x="${(sx(r.value) + 4).toFixed(1)}" y="${MM_T + 11}" class="mm-tick">${finEsc(r.label)}</text>`).join('')}
        ${pts.map((q) => `<circle cx="${sx(q.x).toFixed(1)}" cy="${sy(q.y).toFixed(1)}" r="${q === last ? 5 : 3}" fill="${color(q.date)}" fill-opacity="${q === last ? 1 : 0.65}"${q === last ? ' stroke="#fff" stroke-width="1.5"' : ''}><title>${finEsc(`${q.date} · ${mmPanelNum(q.x, p.x_unit)} · ${mmPanelNum(q.y, p.unit)}`)}</title></circle>`).join('')}
    </svg>
    <p class="fin-note">가로 ${finEsc(p.x_label || '')} · 세로 ${finEsc(p.y_label || '')}</p>${note}`;
};

// Employment by industry (macro_monitor/employment.py): the panel carries levels in thousands; the change against the
// previous period or a year earlier is taken here, for the period picked on the bars.
const mmJobsView = (p, note) => {
    const yr = p.freq === 'Q' ? 4 : 12;
    const lag = MM_CHART?.jobsBasis === 'yoy' ? yr : 1;
    const dates = p.dates || [], rows = p.rows || [];
    const at = dates.map((_, i) => i).filter((i) => i >= yr);
    if (!at.length) return `<p class="fin-note">산업별 자료가 없습니다.</p>${note}`;
    const chg = (vals, i) => (Number.isFinite(vals[i]) && Number.isFinite(vals[i - lag]) ? vals[i] - vals[i - lag] : null);
    const cur = at.includes(dates.indexOf(MM_CHART?.jobsMonth)) ? dates.indexOf(MM_CHART.jobsMonth) : at[at.length - 1];
    const tops = rows.map((_, k) => k).filter((k) => rows[k].parent === undefined);
    const pal = [...MM_CPI_GROUP_COLORS, '#94a3b8', '#b45309', '#4ade80', '#be123c', '#0369a1', '#4d7c0f', '#7c3aed', '#fda4af', '#475569'];
    const color = new Map(tops.map((k, i) => [k, pal[i % pal.length]]));
    const kr = (v, d = 1) => {                                  // thousands -> 만 명 / 천 명
        if (Math.abs(v) < 0.05) return '0';
        const a = Math.abs(v), s = v > 0 ? '+' : v < 0 ? '−' : '';
        return a >= 10 ? `${s}${(a / 10).toLocaleString(undefined, { maximumFractionDigits: d })}만` : `${s}${a.toLocaleString(undefined, { maximumFractionDigits: 1 })}천`;
    };
    const basisKo = lag === 1 ? (p.freq === 'Q' ? '전분기비' : '전월비') : '전년비';

    const W = 640, H = 190, pad = 22;
    let hi = 0, lo = 0;
    const cols = at.map((i) => {
        let up = 0, dn = 0;
        const segs = tops.map((k) => {
            const v = chg(rows[k].values, i);
            if (!v) return null;
            const from = v > 0 ? up : dn;
            if (v > 0) up += v; else dn += v;
            return { k, from, to: from + v };
        }).filter(Boolean);
        const net = chg(p.total, i);
        hi = Math.max(hi, up, net || 0); lo = Math.min(lo, dn, net || 0);
        return { i, segs, net };
    });
    const y = (v) => pad + (hi - v) / ((hi - lo) || 1) * (H - 2 * pad);
    const bw = (W - 20) / cols.length;
    const every = Math.ceil(cols.length / 9);
    const svg = `<svg class="mm-cpi-months" viewBox="0 0 ${W} ${H}" role="img" aria-label="산업별 고용 증감 막대">
        ${cols.map((c, n) => {
            const x = 10 + n * bw, sel = c.i === cur;
            return `<g class="mm-cpi-month${sel ? ' on' : ''}" data-mm-jobs-month="${finEsc(dates[c.i])}" style="cursor:pointer">
                <rect x="${x.toFixed(1)}" y="0" width="${bw.toFixed(1)}" height="${H}" fill="${sel ? 'rgba(148,163,184,0.18)' : 'transparent'}"/>
                ${c.segs.map((s) => `<rect x="${(x + 1).toFixed(1)}" y="${y(Math.max(s.from, s.to)).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${Math.max(0.5, Math.abs(y(s.from) - y(s.to))).toFixed(1)}" fill="${color.get(s.k)}"/>`).join('')}
                ${Number.isFinite(c.net) ? `<circle cx="${(x + bw / 2).toFixed(1)}" cy="${y(c.net).toFixed(1)}" r="3" fill="#e2e8f0" stroke="#0f172a"/>` : ''}
                ${(n % every === 0 && Math.abs(c.i - cur) >= every / 2) || sel ? `<text x="${(x + bw / 2).toFixed(1)}" y="${H - 4}" text-anchor="middle" font-size="9" fill="${sel ? '#e2e8f0' : '#64748b'}">${finEsc(dates[c.i].slice(2))}</text>` : ''}
                <title>${finEsc(dates[c.i])} 전체 ${Number.isFinite(c.net) ? kr(c.net) : '—'} 명</title></g>`;
        }).join('')}
        <line x1="10" x2="${W - 10}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="#64748b" stroke-width="1"/></svg>`;

    const line = (k, sub) => ({ k, sub, d: chg(rows[k].values, cur), v: rows[k].values[cur], v0: rows[k].values[cur - lag] });
    const main = tops.map((k) => line(k, false)).filter((r) => Number.isFinite(r.d)).sort((a, b) => b.d - a.d);
    const list = main.flatMap((r) => [r, ...rows.map((_, k) => k).filter((k) => rows[k].parent === r.k).map((k) => line(k, true))
        .filter((x) => Number.isFinite(x.d)).sort((a, b) => b.d - a.d)]);
    const top = Math.max(...list.map((r) => Math.abs(r.d)), 1e-9);
    const tot = p.total[cur], net = chg(p.total, cur);
    const plus = main.filter((r) => r.d > 0), minus = main.filter((r) => r.d < 0);
    const names = (rs) => rs.slice(0, 2).map((r) => `${rows[r.k].label} ${kr(r.d)}`).join(', ');
    const pos = at.indexOf(cur);
    const nav = (n, sign) => `<button type="button" class="pf-mode-btn" data-mm-jobs-month="${finEsc(dates[at[Math.min(at.length - 1, Math.max(0, n))]])}" ${n < 0 || n >= at.length ? 'disabled' : ''} aria-label="${sign === '◀' ? '이전' : '다음'}">${sign}</button>`;
    return `
        <div class="mm-cpi-head">
            ${nav(pos - 1, '◀')}<b>${finEsc(dates[cur])}</b>${nav(pos + 1, '▶')}
            <div class="pf-mode">
                <button type="button" class="pf-mode-btn ${lag === 1 ? 'on' : ''}" data-mm-jobs-basis="prev">${p.freq === 'Q' ? '전분기비' : '전월비'}</button>
                <button type="button" class="pf-mode-btn ${lag === 1 ? '' : 'on'}" data-mm-jobs-basis="yoy">전년비</button>
            </div>
            <span class="mm-cpi-sum">전체 <b>${Number.isFinite(net) ? kr(net) : '—'} 명</b></span>
        </div>
        <p class="mm-jobs-sum">늘어난 산업 ${plus.length}개${plus.length ? ` (${finEsc(names(plus))})` : ''} · 줄어든 산업 ${minus.length}개${minus.length ? ` (${finEsc(names(minus.slice().reverse()))})` : ''}</p>
        <p class="mm-view-title">산업별 증감 (막대 = 산업, 점 = 전체 · 막대를 누르면 그 ${p.freq === 'Q' ? '분기' : '달'}로)</p>
        ${svg}
        <div class="co-table-wrap mm-table"><table class="co-table mm-cpi-table mm-jobs-table">
            <thead><tr><th>산업</th><th>${basisKo} (명)</th><th></th><th>증감률</th><th>전체 중 비중</th></tr></thead>
            <tbody>${list.map((r) => `<tr class="${r.sub ? 'mm-jobs-sub' : ''}">
                <td class="co-label">${r.sub ? '└ ' : `<i style="background:${color.get(r.k)}"></i>`}${finEsc(rows[r.k].label)}</td>
                <td>${kr(r.d)}</td>
                <td class="mm-jobs-barcell"><span class="mm-jobs-bar ${r.d < 0 ? 'neg' : ''}" style="width:${(Math.abs(r.d) / top * 50).toFixed(1)}%"></span></td>
                <td>${r.v0 > 0 ? `${r.d > 0 ? '+' : r.d < 0 ? '−' : ''}${Math.abs(r.d / r.v0 * 100).toFixed(lag === 1 ? 2 : 1)}%` : '—'}</td>
                <td>${tot > 0 ? `${(r.v / tot * 100).toFixed(1)}%` : '—'}</td></tr>`).join('')}</tbody></table></div>${note}`;
};

// A plain table: head [..], rows [[cell, ..]], a cell being text or {text, url}.
const mmPanelTable = (p, note) => `
    <div class="co-table-wrap mm-table"><table class="co-table mm-panel-table">
        <thead><tr>${(p.head || []).map((h) => `<th>${finEsc(h)}</th>`).join('')}</tr></thead>
        <tbody>${(p.rows || []).map((r) => `<tr>${r.map((c) => (c && c.url
            ? `<td><a class="mm-quality-link" href="${finEsc(c.url)}" target="_blank" rel="noopener noreferrer">${finEsc(c.text)} ↗</a></td>`
            : `<td>${finEsc(c)}</td>`)).join('')}</tr>`).join('')}</tbody></table></div>${note}`;

const mmPanelView = (p) => {
    if (!p) return '<p class="fin-note">패널 데이터가 없습니다.</p>';
    const note = p.note_ko ? `<p class="fin-note">${finEsc(p.note_ko)}${p.source_url ? ` <a class="mm-quality-link" href="${finEsc(p.source_url)}" target="_blank" rel="noopener noreferrer">${finEsc(p.source_label || '원문')} ↗</a>` : ''}</p>` : '';
    // Several charts on one tab, stacked on the same date axis (SOMA with TGA underneath).
    if (p.type === 'charts') {
        return `${(p.charts || []).map((c) => `<div class="mm-panel-stacked"><p class="mm-panel-sub">${finEsc(c.title_ko || (c.series || [])[0]?.label || c.label || '')}</p>${mmPanelView(c)}</div>`).join('')}${note}`;
    }
    if (p.type === 'scatter') return mmPanelScatter(p, note);
    if (p.type === 'jobs') return mmJobsView(p, note);
    if (p.type === 'table') return mmPanelTable(p, note);
    if (p.type === 'hbar') {
        const rows = p.rows || [];
        const hi = Math.max(...rows.map((r) => Math.abs(r.value) || 0), 1e-9);
        return `
        <p class="mm-view-title">${finEsc(p.asof || '')} 기준 · 높은 순</p>
        <div class="mm-panel-hbars">${rows.map((r) => `
            <div class="mm-panel-hrow">
                <span class="mm-panel-hlabel">${finEsc(r.label)}</span>
                <span class="mm-panel-htrack"><span class="mm-panel-hfill" style="width:${(Math.abs(r.value) / hi * 100).toFixed(1)}%"></span></span>
                <span class="mm-panel-hval">${mmPanelNum(r.value, p.unit)}</span>
                <span class="mm-panel-hsub">${finEsc(r.sub || '')}</span>
            </div>`).join('')}</div>${note}`;
    }

    const dates = p.dates || [];
    const series = p.series || [];
    const line = p.line && (p.line.values || []).some(Number.isFinite) ? p.line : null;
    const n = dates.length;
    if (!n || !series.length) return `<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>${note}`;

    // y range: stacks add up per sign; bars and lines take every value
    let vals = [];
    if (p.type === 'stack') {
        for (let i = 0; i < n; i += 1) {
            let pos = 0, neg = 0;
            series.forEach((s) => { const v = s.values[i]; if (Number.isFinite(v)) { if (v >= 0) pos += v; else neg += v; } });
            vals.push(pos, neg);
        }
    } else {
        series.forEach((s) => vals.push(...s.values.filter(Number.isFinite)));
    }
    if (line) vals.push(...line.values.filter(Number.isFinite));
    const refs = (p.refs || []).filter((r) => Number.isFinite(r.value));      // labelled guide lines, kept in range
    vals.push(...refs.map((r) => r.value));
    // p.log: a log axis for lines that grow at very different rates (an index where one line went x9), so
    // equal ratios look equal. Only when every value is positive.
    const logAx = p.log && p.type === 'lines' && vals.every((v) => v > 0);
    const tf = logAx ? Math.log : (v) => v;
    const inv = logAx ? Math.exp : (v) => v;
    let lo = Math.min(...vals.map(tf), p.type === 'lines' ? Infinity : 0), hi = Math.max(...vals.map(tf), p.type === 'lines' ? -Infinity : 0);
    if (!Number.isFinite(lo) || !Number.isFinite(hi)) return `<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>${note}`;
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.08; lo -= p.type === 'lines' ? pad : (lo < 0 ? pad : 0); hi += pad;

    const plotW = MM_W - MM_L - MM_R;
    const slot = plotW / n;
    const cx = (i) => MM_L + slot * (i + 0.5);
    const sy = (v) => MM_T + (1 - (tf(v) - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const zero = logAx ? MM_H - MM_B : sy(Math.max(lo, Math.min(0, hi)));
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => inv(lo + (hi - lo) * t));
    const step = Math.max(1, Math.ceil(n / 8));

    let marks = '';
    if (p.type === 'bars') {
        const k = series.length, bw = Math.max(slot * 0.8 / k, 1);
        series.forEach((s, j) => s.values.forEach((v, i) => {
            if (!Number.isFinite(v)) return;
            const x = cx(i) - slot * 0.4 + j * bw, y = sy(v);
            marks += `<rect x="${x.toFixed(1)}" y="${Math.min(y, zero).toFixed(1)}" width="${(bw * 0.9).toFixed(1)}" height="${Math.max(Math.abs(zero - y), 0.6).toFixed(1)}" fill="${MM_PANEL_COLORS[j % MM_PANEL_COLORS.length]}"><title>${finEsc(`${dates[i]} ${s.label} ${mmPanelNum(v, p.unit)}`)}</title></rect>`;
        }));
    } else if (p.type === 'stack') {
        const bw = Math.max(slot * 0.62, 1);
        for (let i = 0; i < n; i += 1) {
            let pos = 0, neg = 0;
            series.forEach((s, j) => {
                const v = s.values[i];
                if (!Number.isFinite(v) || v === 0) return;
                const from = v >= 0 ? pos : neg, to = from + v;
                if (v >= 0) pos = to; else neg = to;
                const y1 = sy(Math.max(from, to)), y2 = sy(Math.min(from, to));
                marks += `<rect x="${(cx(i) - bw / 2).toFixed(1)}" y="${y1.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(y2 - y1, 0.6).toFixed(1)}" fill="${MM_PANEL_COLORS[j % MM_PANEL_COLORS.length]}"><title>${finEsc(`${dates[i]} ${s.label} ${mmPanelNum(v, p.unit)}`)}</title></rect>`;
            });
        }
    } else {
        // p.markers: a dot on every observation, so a quarterly line on a monthly axis shows where its
        // points really are (the line between them is only a guide).
        series.forEach((s, j) => {
            const color = MM_PANEL_COLORS[j % MM_PANEL_COLORS.length];
            const d = s.values.map((v, i) => (Number.isFinite(v) ? `${cx(i).toFixed(1)},${sy(v).toFixed(1)}` : null)).filter(Boolean);
            if (d.length) marks += `<polyline points="${d.join(' ')}" fill="none" stroke="${color}" stroke-width="${p.markers ? 1.6 : 2}"/>`;
            if (p.markers) s.values.forEach((v, i) => { if (Number.isFinite(v)) marks += `<circle cx="${cx(i).toFixed(1)}" cy="${sy(v).toFixed(1)}" r="2.4" fill="${color}"><title>${finEsc(`${dates[i]} ${s.label} ${mmPanelNum(v, p.unit)}`)}</title></circle>`; });
        });
    }
    if (line) {
        const d = line.values.map((v, i) => (Number.isFinite(v) ? `${cx(i).toFixed(1)},${sy(v).toFixed(1)}` : null)).filter(Boolean);
        marks += `<polyline points="${d.join(' ')}" fill="none" stroke="#e2e8f0" stroke-width="2" stroke-dasharray="${p.type === 'stack' ? '' : '4 3'}"/>`;
        line.values.forEach((v, i) => { if (Number.isFinite(v)) marks += `<circle cx="${cx(i).toFixed(1)}" cy="${sy(v).toFixed(1)}" r="2.6" fill="#e2e8f0"><title>${finEsc(`${dates[i]} ${line.label} ${mmPanelNum(v, p.unit)}`)}</title></circle>`; });
    }

    const all = [...series.map((s, j) => ({ ...s, color: MM_PANEL_COLORS[j % MM_PANEL_COLORS.length] })), ...(line ? [{ ...line, color: '#e2e8f0' }] : [])];
    const lastIdx = (s) => { for (let i = s.values.length - 1; i >= 0; i -= 1) if (Number.isFinite(s.values[i])) return i; return -1; };
    // p.legend_index: the legend reads that slot, not the last, and shows no change -- for an x axis that is
    // not time (price bands), where "the last slot vs the one before" means nothing.
    const fixedIdx = Number.isInteger(p.legend_index) && p.legend_index >= 0 && p.legend_index < n ? p.legend_index : null;
    const legend = all.map((s) => {
        const i = fixedIdx ?? lastIdx(s);
        let k = i - 1;                                           // the previous observation, not the previous slot
        while (k >= 0 && !Number.isFinite(s.values[k])) k -= 1;
        const prev = fixedIdx === null && k >= 0 ? s.values[k] : null;
        const chg = Number.isFinite(prev) && i >= 0 ? s.values[i] - prev : null;
        return `<span class="mm-panel-key"><i style="background:${s.color}"></i>${finEsc(s.label)} <b>${i >= 0 ? mmPanelNum(s.values[i], p.unit) : '—'}</b>${Number.isFinite(chg) ? `<em>${chg >= 0 ? '+' : ''}${chg.toFixed(2)}</em>` : ''}</span>`;
    }).join('');

    return `
    <p class="mm-view-title">${p.view_title_ko ? finEsc(p.view_title_ko) : `${finEsc(dates[n - 1] || '')} 기준 · ${finEsc(p.compare_ko || '직전 분기')} 대비`}</p>
    <div class="mm-panel-legend">${legend}</div>
    <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="${finEsc(p.label || '')}">
        ${ticks.map((t) => `<line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
            <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t)}</text>`).join('')}
        ${marks}
        ${refs.map((r) => `<line x1="${MM_L}" y1="${sy(r.value).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(r.value).toFixed(1)}" class="mm-panel-ref"/><text x="${MM_L + 6}" y="${(sy(r.value) - 5).toFixed(1)}" class="mm-tick">${finEsc(r.label || '')}</text>`).join('')}
        ${p.type !== 'lines' ? `<line x1="${MM_L}" y1="${zero.toFixed(1)}" x2="${MM_W - MM_R}" y2="${zero.toFixed(1)}" class="mm-zero"/>` : ''}
        ${dates.map((d, i) => (i % step === 0 || i === n - 1 ? `<text x="${cx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick" text-anchor="middle">${finEsc(d)}</text>` : '')).join('')}
    </svg>${note}`;
};

// Bars or a line. A price, a yield or an index is a continuous level -- a line is honest. A growth
// rate, an inflation print or a flow (trade balance, jobs added, exports in won) is one number per
// release period: a line between two months draws values that were never measured, and the sign
// of a change matters more than its slope. So the discrete releases get bars, in every country,
// unless the engine already gave the indicator its own panel (stack, components, fiscal pair).
//
// Rates that are themselves levels (unemployment rate, output gap, breakeven inflation, a nowcast
// that is revised daily) stay lines: they are states, not changes.
const MM_LEVEL_IDS = new Set(['bei_10y', 'bei_5y', 'gdpnow', 'sahm', 'unemployment', 'youth_unemployment', 'inactivity_rate',
    'capex_gdp_ratio', 'gdp_gap', 'net_funding_demand', 'electricity_generation']);
const MM_DISCRETE_TIERS = new Set(['quarterly', 'annual', 'yearly', 'semiannual']);
const MM_FLOW_IDS = new Set(['current_account', 'trade_balance', 'au_trade_balance', 'ca_trade_balance', 'vn_trade_balance',
    'employment_change', 'nfp', 'building_approvals', 'tractor_sales', 'two_wheeler_sales', 'fx_intervention', 'export_krw',
    'semi_export_krw', 'nodx_sgd', 'export_il', 'export_hk', 'export_tw', 'foreign_equity_flow_za',
    'load_shedding_hours', 'auto_loans']);
// An amount that is drawn as bars (exports) also shows its growth: the same monthly history, this month
// against the same month a year earlier, as a line under the bars. Nothing extra is stored -- the rate is
// computed from the amount series, so it can never disagree with it. The card opts in with `yoy_line`.
const mmYoyPanel = (ind, win) => {
    const h = (ind.history || {})['10y'];
    if (!ind.yoy_line || !h || !Array.isArray(h.values) || !Array.isArray(h.dates)) return '';
    // "the same month a year earlier" is looked up by date, not by position: a month the source did not
    // publish (or that had no exchange rate) is a hole in the series, and counting 12 steps back would
    // then compare the wrong months.
    const byMonth = new Map();
    h.dates.forEach((d, i) => { if (Number.isFinite(h.values[i])) byMonth.set(String(d).slice(0, 7), h.values[i]); });
    const prior = (d) => { const y = Number(String(d).slice(0, 4)); return `${y - 1}${String(d).slice(4, 7)}`; };
    const rows = h.dates.map((d, i) => {
        const v = h.values[i];
        const p = byMonth.get(prior(d));
        return { d, y: Number.isFinite(v) && Number.isFinite(p) && p !== 0 ? (v / p - 1) * 100 : null };
    }).filter((r) => r.y !== null);
    // A quarterly amount (Taiwan's exports are a balance-of-payments quarter) compares a quarter with the
    // same quarter a year earlier, and five years is 20 of them, not 60.
    const gaps = h.dates.slice(1).map((d, i) => Date.parse(d) - Date.parse(h.dates[i])).sort((a, b) => a - b);
    const quarterly = gaps.length > 0 && gaps[Math.floor(gaps.length / 2)] > 45 * 864e5;
    const shown = win === '10y' ? rows : rows.slice(quarterly ? -20 : -60);
    if (shown.length < (quarterly ? 4 : 6)) return '';
    const same = quarterly ? '전년 동기' : '전년 동월';
    return `
        <p class="mm-view-title">${same} 대비 성장률 (%)</p>
        ${mmLineChart(shown.map((r) => r.d), shown.map((r) => r.y), { unit: '%', label: `${ind.label_ko} ${same} 대비` })}
        <p class="fin-note">위 금액을 ${quarterly ? '1년 전 같은 분기와' : '12개월 전 같은 달과'} 비교한 변화율입니다(같은 시계열에서 계산).</p>`;
};

const mmUseBars = (ind) => {
    const ct = ind.chart_type;
    if (ct === 'bar') return true;
    if (ct && ct !== 'line' && ct !== 'line+components') return false;      // status, stack, fiscal_dual_line: their own panels
    // (line+components is GDP: its history is a growth rate, its breakdown has a separate view)
    if (MM_LEVEL_IDS.has(ind.id)) return false;
    if (MM_FLOW_IDS.has(ind.id)) return true;
    // A quarterly or yearly release (debt, GDP levels, ...) is a handful of separate prints; a line
    // between them draws months that were never measured (2026-11 사용자 지시: 분기 자료는 막대).
    if (MM_DISCRETE_TIERS.has(ind.refresh_tier)) return true;
    const pct = ind.unit === '%' || ind.unit === 'pct';
    if (!pct) return false;
    // a growth rate of anything (M2 YoY, household credit YoY) is a per-period change too
    return ind.category === 'inflation' || ind.category === 'growth' || ind.category === 'jobs' || /_(yoy|qoq|mom)(_[a-z]{2})?$/.test(ind.id);
};

// Same fetch and computation as app.js's openChartModal (the 원자재/금융 home
// chart modal): daily bars over the /api/macro?source=yfinance Worker route,
// 5/20/60/120/240-day running-sum averages. Ported rather than shared because
// that modal is Chart.js datasets and this drawer is hand-drawn SVG paths --
// the fetch and the O(1)-per-point running sum are identical, only what
// happens to the numbers afterward differs.
const MM_MA_SPECS = [
    { window: 5, label: '5일선', color: '#f87171' },
    { window: 20, label: '20일선', color: '#facc15' },
    { window: 30, label: '30일선', color: '#fb923c' },
    { window: 60, label: '60일선', color: '#4ade80' },
    { window: 120, label: '120일선', color: '#60a5fa' },
    { window: 200, label: '200일선', color: '#c084fc' },
];
// Display window vs fetch window: every range pulls at least a year more
// than it shows, so the 200-day line is already running at the left edge
// instead of starting 200 sessions into the chart. The worker's yfinance
// route takes 'Ny' ranges as-is, so no worker change was needed for these.
const MM_PRICE_RANGES = [
    { id: '3mo', label: '3개월', days: 92, fetch: '2y' },
    { id: '6mo', label: '6개월', days: 183, fetch: '2y' },
    { id: '1y', label: '1년', days: 366, fetch: '2y' },
    { id: '2y', label: '2년', days: 731, fetch: '3y' },
    { id: '5y', label: '5년', days: 1827, fetch: '6y' },
    { id: '10y', label: '10년', days: 3653, fetch: '11y' },
];
const mmPriceRange = (id) => MM_PRICE_RANGES.find((r) => r.id === id) || MM_PRICE_RANGES[2];
const MM_MA_CACHE = new Map();  // "symbol:range" -> { dates, close } | 'loading' | Error

// range is the same '5y'/'10y' window string the rest of the drawer already
// uses (windowOpts) -- MA240 only needs ~1 trading year of run-up, but once
// the toggle exists there's no reason its two options should mean something
// different here than they do on every other tab.
// Where each equity index's daily closes come from. Most carry a yahoo:
// source already; these don't, or Yahoo serves no history for them (it
// returns a single bar for 000300.SS / HSTECH.HK / ^VNINDEX.VN). eastmoney
// and moex go through the worker, which reshapes them into Yahoo's JSON.
// TOPIX and KASE have no free daily source found, so they keep the plain
// fixture '추이' line.
const MM_DAILY_OVERRIDE = {
    kospi: ['yahoo', '^KS11'], kosdaq: ['yahoo', '^KQ11'],
    csi300: ['eastmoney', '1.000300'], hstech: ['eastmoney', '124.HSTECH'], vnindex: ['eastmoney', '100.VNINDEX'],
    moex_index: ['moex', 'IMOEX'], rtsi: ['moex', 'RTSI'],
};
const MM_DAILY_SRC_LABEL = { yahoo: 'Yahoo Finance', eastmoney: 'Eastmoney', moex: 'MOEX ISS' };
const mmDailySource = (ind) => {
    if (!ind || ind.category !== 'equity') return null;
    const o = MM_DAILY_OVERRIDE[ind.id];
    if (o) return { kind: o[0], id: o[1] };
    const src = String(ind.source || '');
    return src.startsWith('yahoo:') ? { kind: 'yahoo', id: src.slice('yahoo:'.length) } : null;
};
const mmDailyUrl = (src, range) => (src.kind === 'yahoo'
    ? `/api/macro?source=yfinance&symbol=${encodeURIComponent(src.id)}&interval=1d&range=${encodeURIComponent(range)}`
    : `/api/macro?source=${src.kind}&secid=${encodeURIComponent(src.id)}&range=${encodeURIComponent(range)}`);

const mmFetchDailyForMa = (src, range) => {
    const key = `${src.kind}:${src.id}:${range}`;
    const cached = MM_MA_CACHE.get(key);
    if (cached && cached !== 'loading') return cached;
    if (cached === 'loading') return null;
    MM_MA_CACHE.set(key, 'loading');
    fetch(mmDailyUrl(src, range))
        .then((res) => res.json())
        .then((result) => {
            const chart = (result.chart || {}).result || [];
            const row = chart[0];
            if (!row) throw new Error(result.error || 'no chart data');
            const ts = row.timestamp || [];
            const closes = ((row.indicators || {}).quote || [{}])[0].close || [];
            const dates = [], close = [];
            for (let i = 0; i < ts.length; i++) {
                if (closes[i] === null || closes[i] === undefined) continue;
                const d = new Date(ts[i] * 1000);
                dates.push(`${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`);
                close.push(closes[i]);
            }
            MM_MA_CACHE.set(key, { dates, close });
        })
        .catch((err) => MM_MA_CACHE.set(key, err))
        // The fetch is fire-and-forget from the view's point of view: this
        // repaints once the promise lands so the loading state resolves into
        // a chart without the reader having to reopen the tab.
        .finally(() => { if (MM_CHART) mmPaint(); });
    return null;
};

const mmPriceMaChart = (src, label, rangeId) => {
    const rng = mmPriceRange(rangeId);
    const data = mmFetchDailyForMa(src, rng.fetch);
    if (data instanceof Error) {
        return `<p class="fin-note">일봉 데이터를 못 받았습니다 — ${finEsc(data.message)}</p>`;
    }
    if (!data) {
        return `<p class="fin-loading">${finEsc(label)} 일봉을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>`;
    }
    const { dates, close } = data;
    if (close.length < 2) return '<p class="fin-note">일봉이 부족합니다.</p>';

    const mas = MM_MA_SPECS.map((spec) => {
        let sum = 0;
        const series = close.map((v, i) => {
            sum += v;
            if (i >= spec.window) sum -= close[i - spec.window];
            return i >= spec.window - 1 ? sum / spec.window : null;
        });
        return { ...spec, series };
    });

    // Cut to the display window only after the averages are computed.
    const dn = (iso) => { const [y, m, d] = iso.split('-').map(Number); return Date.UTC(y, m - 1, d) / 86400000; };
    const cutoff = dn(dates[dates.length - 1]) - rng.days;
    let i0 = dates.findIndex((d) => dn(d) >= cutoff);
    if (i0 < 0) i0 = 0;
    const px = close.slice(i0), dd = dates.slice(i0);
    const mv = mas.map((m) => ({ ...m, series: m.series.slice(i0) }));
    const n = px.length;

    const allVals = px.concat(...mv.map((m) => m.series)).filter(Number.isFinite);
    let lo = Math.min(...allVals), hi = Math.max(...allVals);
    const pad = (hi - lo) * 0.06 || 1;
    lo -= pad; hi += pad;
    const sx = (i) => MM_L + (i / Math.max(n - 1, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const path = (arr) => {
        let d = '', pen = false;
        for (let i = 0; i < arr.length; i++) {
            const v = arr[i];
            if (!Number.isFinite(v)) { pen = false; continue; }
            d += `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`;
            pen = true;
        }
        return d;
    };
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const xAt = [0, 0.25, 0.5, 0.75, 1].map((t) => Math.round(t * (n - 1)));
    const chg = (px[n - 1] / px[0] - 1) * 100;
    const last = mv.map((m) => m.series[n - 1]);

    return `
    <div class="mm-px-head">
        <span class="mm-px-last">${mmFmt(px[n - 1], 2)}</span>
        <span class="${chg >= 0 ? 'mm-tm-upt' : 'mm-tm-dnt'}">${chg >= 0 ? '+' : ''}${chg.toFixed(2)}% · ${finEsc(rng.label)}</span>
        <span class="mm-px-date">${finEsc(dd[n - 1])} 종가</span>
    </div>
    <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img"
         aria-label="${finEsc(label)} 주가 및 이동평균">
        ${ticks.map((t) => `
            <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
            <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t)}</text>`).join('')}
        ${mv.map((m) => `<path d="${path(m.series)}" fill="none" stroke="${finEsc(m.color)}" stroke-width="1.2" opacity=".9"/>`).join('')}
        <path d="${path(px)}" class="mm-px-line"/>
        ${xAt.map((i, k) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
            text-anchor="${k === 0 ? 'start' : (k === xAt.length - 1 ? 'end' : 'middle')}">${finEsc(dd[i] || '')}</text>`).join('')}
    </svg>
    <div class="mm-ma-legend">
        <span class="mm-ma-key"><i style="background:#f8fafc"></i>주가</span>
        ${mv.map((m, k) => `<span class="mm-ma-key"><i style="background:${finEsc(m.color)}"></i>${finEsc(m.label)}${Number.isFinite(last[k]) ? ` ${mmFmt(last[k], 2)}` : ''}</span>`).join('')}
    </div>
    <p class="fin-note">일별 종가 · ${finEsc(rng.label)}(${n}거래일) · ${finEsc(MM_DAILY_SRC_LABEL[src.kind] || '')} ${finEsc(src.id)}. 이동평균은 단순이동평균(SMA)이고, 표시 구간 앞의 일봉까지 넣어 계산해 왼쪽 끝부터 이어집니다.</p>`;
};

const mmEquityMaView = (ind, rangeId) => {
    const src = mmDailySource(ind);
    if (!src) return '<p class="fin-note">연결된 시세 심볼이 없습니다.</p>';
    return mmPriceMaChart(src, ind.label_ko, rangeId);
};

// Constituent treemap (Investing.com-style): sectors first, then companies
// inside each sector, both laid out squarified by market cap. Positions are
// computed in a fixed 1000x560 unit box and emitted as percentages; text is
// sized in cqw against the wrapper, so the same markup scales from the full
// drawer down to a phone without measuring anything at render time.
// Data: public/data/equity_heatmap_v1.json (build_equity_heatmap.py, daily
// after the US close). Only indices listed there get a treemap.
let MM_HEAT_DOC = null, MM_HEAT_PROMISE = null, MM_HEAT_PERIOD = 'd1';
let MM_HEAT_STOCK = null, MM_STOCK_RANGE = '1y';
const MM_HEAT_PERIODS = { d1: '1일', w1: '1주', m1: '1개월' };
const MM_TREEMAP_KEY = { ndx: 'ndx', spx: 'spx', kospi: 'kospi', kosdaq: 'kosdaq', nikkei: 'nikkei', taiex: 'taiex' };
// mc is in billions of the index's own currency.
const mmCapFmt = (mc, ccy) => {
    if (!Number.isFinite(mc)) return '—';
    if (ccy === 'KRW') return `${(mc / 1000).toFixed(1)}조원`;
    if (ccy === 'JPY') return `${(mc / 1000).toFixed(1)}조엔`;
    if (ccy === 'TWD') return `${Math.round(mc * 10).toLocaleString()}억 대만달러`;
    return mc >= 1000 ? `$${(mc / 1000).toFixed(2)}T` : `$${mc.toFixed(0)}B`;
};
const mmHeatDocFetch = () => {
    if (!MM_HEAT_PROMISE) {
        MM_HEAT_PROMISE = fetch('/public/data/equity_heatmap_v1.json', { cache: 'no-cache' })
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
            .then((d) => { MM_HEAT_DOC = d; })
            .catch((e) => { MM_HEAT_DOC = e; })
            .finally(() => { if (MM_CHART) mmPaint(); });
    }
    return MM_HEAT_DOC;
};

const mmSquarify = (items, x, y, w, h) => {
    // items: [{ v, ... }] sorted desc; returns same objects with x,y,w,h.
    const out = [];
    let rest = items.filter((it) => it.v > 0);
    while (rest.length) {
        const total = rest.reduce((a, b) => a + b.v, 0);
        const short = Math.min(w, h);
        const scale = (w * h) / total;
        let row = [], best = Infinity;
        for (const it of rest) {
            const cand = row.concat(it);
            const sum = cand.reduce((a, b) => a + b.v, 0) * scale;
            const side = sum / short;
            const worst = Math.max(...cand.map((c) => {
                const len = (c.v * scale) / side;
                return Math.max(side / len, len / side);
            }));
            if (worst > best) break;
            best = worst; row = cand;
        }
        const rowArea = row.reduce((a, b) => a + b.v, 0) * scale;
        const thick = rowArea / short;
        let off = 0;
        for (const it of row) {
            const len = (it.v * scale) / thick;
            if (w >= h) out.push({ ...it, x, y: y + off, w: thick, h: len });
            else out.push({ ...it, x: x + off, y, w: len, h: thick });
            off += len;
        }
        if (w >= h) { x += thick; w -= thick; } else { y += thick; h -= thick; }
        rest = rest.slice(row.length);
    }
    return out;
};

const mmHeatColor = (p) => {
    if (!Number.isFinite(p)) return 'rgb(51,65,85)';
    const t = Math.min(Math.abs(p) / 3, 1);
    const base = [51, 65, 85];
    const tgt = p >= 0 ? [220, 38, 38] : [37, 99, 235];
    const mix = base.map((b, i) => Math.round(b + (tgt[i] - b) * (0.25 + 0.75 * t) * (Math.abs(p) < 0.01 ? 0 : 1)));
    return `rgb(${mix.join(',')})`;
};

const mmEquityTreemap = (ind) => {
    const key = MM_TREEMAP_KEY[ind.id];
    if (!key) return '';
    const doc = mmHeatDocFetch();
    if (doc instanceof Error) return `<p class="fin-note">구성종목 데이터를 못 받았습니다 — ${finEsc(doc.message)}</p>`;
    if (!doc) return '<p class="fin-loading">구성종목 히트맵을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    const idx = (doc.indices || {})[key];
    if (!idx || !(idx.rows || []).length) return '';
    const per = MM_HEAT_PERIODS[MM_HEAT_PERIOD] ? MM_HEAT_PERIOD : 'd1';
    const sign = (p) => (Number.isFinite(p) ? `${p > 0 ? '+' : ''}${p.toFixed(2)}%` : '—');
    const W = 1000, H = 560, HEAD = 15, GAP = 1;

    // Nikkei 225 is price-weighted: its boxes use the official weight.
    const sz = (r) => (idx.size_by === 'w' ? (r.w || 0) : (r.mc || 0));
    const bySec = new Map();
    idx.rows.forEach((r) => {
        if (!bySec.has(r.sec)) bySec.set(r.sec, []);
        bySec.get(r.sec).push(r);
    });
    const sectors = [...bySec.entries()].map(([name, rows]) => {
        const mc = rows.reduce((a, b) => a + sz(b), 0);
        const wsum = rows.filter((r) => Number.isFinite(r[per])).reduce((a, b) => a + sz(b) * b[per], 0);
        return { name, rows: rows.sort((a, b) => sz(b) - sz(a)), v: mc, pct: wsum / mc };
    }).sort((a, b) => b.v - a.v);
    const totalPct = sectors.reduce((a, b) => a + b.v * b.pct, 0) / sectors.reduce((a, b) => a + b.v, 0);

    const pc = (v, of) => `${(v / of * 100).toFixed(3)}%`;
    const box = (x, y, w, h) => `left:${pc(x, W)};top:${pc(y, H)};width:${pc(w, W)};height:${pc(h, H)}`;
    let html = '';
    mmSquarify(sectors, 0, 0, W, H).forEach((sec) => {
        const head = sec.h > 40 && sec.w > 50 ? HEAD : 0;
        html += `<div class="mm-tm-sec" style="${box(sec.x, sec.y, sec.w, sec.h)}">`
            + (head ? `<div class="mm-tm-sec-head"><span>${finEsc(sec.name)}</span><span class="${sec.pct >= 0 ? 'mm-tm-upt' : 'mm-tm-dnt'}">${sign(sec.pct)}</span></div>` : '')
            + '</div>';
        const inner = mmSquarify(sec.rows.map((r) => ({ ...r, v: sz(r) })),
            sec.x + GAP, sec.y + head + GAP, Math.max(sec.w - 2 * GAP, 1), Math.max(sec.h - head - 2 * GAP, 1));
        inner.forEach((c) => {
            const p = c[per];
            const fs = Math.max(6, Math.min(c.w / 4.2, c.h / 2.4, 34));
            const showTick = c.w >= 24 && c.h >= 14;
            const showPct = showTick && c.h >= 26;
            const tip = `${c.s} ${c.n} · ${sec.name} · 시총 ${mmCapFmt(c.mc, idx.ccy)}${c.w ? ` · 지수 비중 ${c.w}%` : ''} · 종가 ${c.px} · ${MM_HEAT_PERIODS[per]} ${sign(p)}`;
            html += `<div class="mm-tm-cell${MM_HEAT_STOCK === c.s ? ' on' : ''}" data-mm-heat-stock="${finEsc(c.s)}" title="${finEsc(tip)}" style="${box(c.x + GAP / 2, c.y + GAP / 2, Math.max(c.w - GAP, 0.5), Math.max(c.h - GAP, 0.5))};background:${mmHeatColor(p)};font-size:${(fs / 10).toFixed(2)}cqw">`
                + (showTick ? `<b>${finEsc(c.l || c.s)}</b>` : '')
                + (showPct ? `<span>${sign(p)}</span>` : '')
                + '</div>';
        });
    });

    const legend = [-3, -2, -1, 0, 1, 2, 3];
    return `
    <div class="mm-tm-bar">
        <span class="mm-tm-title">${finEsc(idx.label_ko)} 구성종목 · ${finEsc(idx.as_of || doc.as_of)} 종가 기준${idx.stale ? ' (갱신 실패, 이전 값)' : ''} · 전체(${idx.size_by === 'w' ? '편입비중' : '시총'}가중) <b class="${totalPct >= 0 ? 'mm-tm-upt' : 'mm-tm-dnt'}">${sign(totalPct)}</b></span>
        <span class="mm-tm-toggle">
            <span class="mm-tm-toggle-lab">등락률</span>
            ${Object.entries(MM_HEAT_PERIODS).map(([k, lab]) => `<button type="button" class="${per === k ? 'active' : ''}" data-mm-heat-period="${k}">${lab}</button>`).join('')}
        </span>
    </div>
    <div class="mm-tm-wrap"><div class="mm-tm">${html}</div></div>
    <div class="mm-tm-legend">
        <span>-3%</span>${legend.map((p) => `<i style="background:${mmHeatColor(p)}"></i>`).join('')}<span>+3%</span>
        <span class="mm-heat-scale">박스 크기 = ${idx.size_by === 'w' ? `지수 편입 비중${idx.weight_as_of ? ` (${finEsc(idx.weight_as_of)} 기준)` : ''}` : '시가총액'} · ${idx.n}종목 · 종목을 클릭하면 아래에 주가·이동평균 차트</span>
    </div>
    ${(() => {
        const st = MM_HEAT_STOCK && idx.rows.find((r) => r.s === MM_HEAT_STOCK);
        if (!st) return '';
        return `
    <div class="mm-stock-panel">
        <div class="mm-stock-top">
            <span class="mm-stock-name"><b>${finEsc(st.s)}</b> ${finEsc(st.n)} <em>${finEsc(st.sec)} · 시총 ${mmCapFmt(st.mc, idx.ccy)}</em></span>
            <span class="pf-mode">
                ${MM_PRICE_RANGES.map((r) => `<button type="button" class="pf-mode-btn ${MM_STOCK_RANGE === r.id ? 'on' : ''}" data-mm-stock-range="${r.id}">${r.label}</button>`).join('')}
            </span>
            <button type="button" class="mm-close" data-mm-heat-stock-close="1" aria-label="종목 차트 닫기">✕</button>
        </div>
        ${mmPriceMaChart({ kind: 'yahoo', id: ({ KRW: st.s + (key === 'kosdaq' ? '.KQ' : '.KS'), JPY: `${st.s}.T`, TWD: `${st.s}.TW` })[idx.ccy] || st.s.replace(/\./g, '-') }, st.n, MM_STOCK_RANGE)}
    </div>`;
    })()}
    <p class="fin-note">${finEsc(doc.note_ko || '')} 평일 한국시간 아침 7시 30분 갱신(미국·한국·일본·대만 모두 전 거래일 종가) · 구성: 나스닥·S&P CSV·네이버 시총 순위·닛케이 공식 비중·대만증권거래소 · 종가: Yahoo Finance.</p>
    <p class="mm-view-title mm-tm-cal-title">지수 일별 등락 · 최근 1년</p>`;
};

// One trading day per cell, one week per column, Mon-Fri down the side --
// GitHub-contribution layout, so a run of red weeks or a single crash day
// shows up without reading a line chart. Reuses the MA tab's daily fetch
// (same /api/macro yfinance proxy and cache); '2y' is pulled so the first
// cell of the 12-month window still has a previous close to compare with.
// Colour scale is clamped per index at its own 95th-percentile |move|
// (floor 1%): a fixed ±3% would paint VIX almost all saturated and a
// low-vol index almost all grey.
// Korean market convention, as on the treemap above it: red up, blue down.
const MM_HEAT_UP = '239,68,68', MM_HEAT_DOWN = '59,130,246';
const MM_HEAT_DAYS = ['월', '화', '수', '목', '금'];

const mmEquityHeatmapView = (ind) => {
    const src = mmDailySource(ind);
    if (!src) return '<p class="fin-note">연결된 시세 심볼이 없습니다.</p>';
    const symbol = src.id;
    const data = mmFetchDailyForMa(src, '2y');
    if (data instanceof Error) {
        return `<p class="fin-note">일봉 데이터를 못 받았습니다 — ${finEsc(data.message)}</p>`;
    }
    if (!data) {
        return '<p class="fin-loading">일봉을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>';
    }
    const { dates, close } = data;
    if (close.length < 3) return '<p class="fin-note">일봉이 부족해 히트맵을 그릴 수 없습니다.</p>';

    const dayNum = (iso) => { const [y, m, d] = iso.split('-').map(Number); return Date.UTC(y, m - 1, d) / 86400000; };
    const lastDay = dayNum(dates[dates.length - 1]);
    const rows = [];
    for (let i = 1; i < close.length; i++) {
        const dn = dayNum(dates[i]);
        if (lastDay - dn > 365) continue;
        const wd = (new Date(dn * 86400000).getUTCDay() + 6) % 7;  // Mon=0
        if (wd > 4) continue;  // a stray weekend print (some exchanges) has no row
        rows.push({ date: dates[i], dn, wd, close: close[i], prev: close[i - 1], pct: (close[i] / close[i - 1] - 1) * 100 });
    }
    if (!rows.length) return '<p class="fin-note">최근 1년 거래일이 없습니다.</p>';

    const abs = rows.map((r) => Math.abs(r.pct)).sort((a, b) => a - b);
    const clamp = Math.max(1, Math.ceil(abs[Math.floor(abs.length * 0.95)] * 2) / 2);
    const fill = (p) => {
        const t = Math.min(Math.abs(p) / clamp, 1);
        if (t < 0.02) return 'rgba(100,116,139,.28)';
        return `rgba(${p > 0 ? MM_HEAT_UP : MM_HEAT_DOWN},${(0.18 + 0.82 * t).toFixed(2)})`;
    };

    // Week columns are anchored to Monday of the first row's week.
    const firstMon = rows[0].dn - rows[0].wd;
    const C = 13, G = 2, LX = 22, TY = 16;
    const nWeeks = Math.floor((lastDay - firstMon) / 7) + 1;
    const W = LX + nWeeks * (C + G), H = TY + 5 * (C + G) + 2;
    const sign = (p) => `${p > 0 ? '+' : ''}${p.toFixed(2)}%`;

    let monthLabels = '', prevMonth = '';
    rows.forEach((r) => {
        const m = r.date.slice(0, 7);
        if (m === prevMonth) return;
        prevMonth = m;
        const col = Math.floor((r.dn - firstMon) / 7);
        monthLabels += `<text x="${LX + col * (C + G)}" y="10" class="mm-tick">${Number(m.slice(5))}월</text>`;
    });

    const cells = rows.map((r) => {
        const col = Math.floor((r.dn - firstMon) / 7);
        return `<rect x="${LX + col * (C + G)}" y="${TY + r.wd * (C + G)}" width="${C}" height="${C}" rx="2"
            fill="${fill(r.pct)}"><title>${r.date} (${MM_HEAT_DAYS[r.wd]}) · 종가 ${mmFmt(r.close, 2)} · ${sign(r.pct)}</title></rect>`;
    }).join('');

    const up = rows.filter((r) => r.pct > 0).length, down = rows.filter((r) => r.pct < 0).length;
    const best = rows.reduce((a, b) => (b.pct > a.pct ? b : a));
    const worst = rows.reduce((a, b) => (b.pct < a.pct ? b : a));
    const yr = (rows[rows.length - 1].close / rows[0].prev - 1) * 100;
    const legendSteps = [-1, -0.5, 0, 0.5, 1].map((t) => t * clamp);

    return `
    <svg class="mm-heatmap" viewBox="0 0 ${W} ${H}" role="img"
         aria-label="${finEsc(ind.label_ko)} 최근 1년 일별 등락 히트맵">
        ${monthLabels}
        ${[0, 2, 4].map((d) => `<text x="0" y="${TY + d * (C + G) + C - 3}" class="mm-tick">${MM_HEAT_DAYS[d]}</text>`).join('')}
        ${cells}
    </svg>
    <div class="mm-heat-legend">
        <span>하락</span>
        ${legendSteps.map((p) => `<i style="background:${fill(p)}" title="${sign(p)}"></i>`).join('')}
        <span>상승</span>
        <span class="mm-heat-scale">색 최대 ±${clamp}%</span>
    </div>
    <div class="mm-heat-stats">
        <span>상승 <b class="mm-tm-upt">${up}일</b> · 하락 <b class="mm-tm-dnt">${down}일</b></span>
        <span>최대 상승 <b class="mm-tm-upt">${sign(best.pct)}</b> ${finEsc(best.date)}</span>
        <span>최대 하락 <b class="mm-tm-dnt">${sign(worst.pct)}</b> ${finEsc(worst.date)}</span>
        <span>1년 누적 <b class="${yr >= 0 ? 'mm-tm-upt' : 'mm-tm-dnt'}">${sign(yr)}</b></span>
    </div>
    <p class="fin-note">전일 종가 대비 등락률 · 최근 1년 ${rows.length}거래일 · ${finEsc(MM_DAILY_SRC_LABEL[src.kind] || '')} ${finEsc(symbol)}. 칸에 마우스를 올리면 날짜·종가·등락률이 나옵니다. 휴장일은 빈칸입니다.</p>`;
};

const mmLineChart = (dates, values, opts = {}) => {
    const idx = values.map((v, i) => [i, v]).filter(([, v]) => Number.isFinite(v));
    if (idx.length < 2) return '<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>';
    const ma = Array.isArray(opts.ma5) ? opts.ma5 : null;

    const ths = (opts.thresholds || []).filter((t) => t && Number.isFinite(t.level));
    // Every threshold has to be in view even if the series never gets near
    // it -- "설비투자 18% 초과" means nothing if the axis tops out at 15% and
    // the line is drawn off the top of the chart.
    const ys = idx.map(([, y]) => y).concat(ma ? ma.filter(Number.isFinite) : [])
        .concat(ths.map((t) => t.level));
    let lo = Math.min(...ys), hi = Math.max(...ys);
    if (lo === hi) { lo -= 1; hi += 1; }
    const pad = (hi - lo) * 0.08;
    lo -= pad; hi += pad;
    // A series that crosses zero reads wrong without the zero line on the axis.
    if (lo > 0 && lo < (hi - lo) * 0.5) lo = 0;

    const n = values.length;
    const sx = (i) => MM_L + (i / Math.max(n - 1, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);

    const path = (arr, loI = 0, hiI = arr.length - 1) => {
        let dstr = '', pen = false;
        for (let i = loI; i <= hiI; i++) {
            const v = arr[i];
            if (!Number.isFinite(v)) { pen = false; continue; }
            dstr += `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`;
            pen = true;
        }
        return dstr;
    };

    const line = path(values);
    // One closed fill per unbroken run. A single polygon over a series with
    // gaps joined the runs' ends through the baseline and drew a wedge across
    // days that have no value.
    let area = '';
    for (let i = 0; i < n; i++) {
        if (!Number.isFinite(values[i])) continue;
        let j = i;
        while (j + 1 < n && Number.isFinite(values[j + 1])) j++;
        area += `${path(values, i, j)}L${sx(j).toFixed(1)},${sy(lo).toFixed(1)}L${sx(i).toFixed(1)},${sy(lo).toFixed(1)}Z`;
        i = j;
    }

    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];
    const bands = opts.electionBands ? mmUsElectionBands(dates) : [];

    // _pin_latest() (macro_monitor/live_overlay.py) only overwrites the last
    // realFromEnd points; everything before that is fixture_synth wearing the
    // same "live_latest" badge. Drawing it as one uninterrupted line reads as
    // a real trend -- or a real cliff, if the fixture tail happens to sit far
    // from the one real value, which is exactly what on_rrp did. The synthetic
    // run gets its own muted/dashed style and the real tail gets a marker, so
    // the eye doesn't read a drop that never happened.
    const realFromEnd = Number.isInteger(opts.realFromEnd) && opts.realFromEnd > 0 && opts.realFromEnd < n
        ? opts.realFromEnd : null;
    const realStartIdx = realFromEnd ? n - realFromEnd : null;

    return `
    <div class="mm-chart-box" data-mm-chart-box="1"
         data-dates='${finEsc(JSON.stringify(dates))}'
         data-values='${finEsc(JSON.stringify(values.map((v) => Number.isFinite(v) ? v : null)))}'
         ${ma ? `data-ma='${finEsc(JSON.stringify(ma.map((v) => Number.isFinite(v) ? v : null)))}'` : ''}
         data-geom='${finEsc(JSON.stringify({ lo, hi, n }))}'
         data-unit="${finEsc(opts.unit || '')}">
        <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img"
             aria-label="${finEsc(opts.label || '시계열')} 차트">
            <defs><linearGradient id="mmg" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stop-color="#38bdf8" stop-opacity="0.26"/>
                <stop offset="100%" stop-color="#38bdf8" stop-opacity="0"/>
            </linearGradient></defs>
            ${bands.map((b) => `<rect x="${sx(b.start).toFixed(1)}" y="${MM_T}"
                width="${(sx(b.end) - sx(b.start) + 1).toFixed(1)}" height="${(MM_H - MM_T - MM_B).toFixed(1)}"
                class="mm-election-band mm-election-${b.kind}"><title>${b.kind === 'president' ? '대통령선거' : '중간선거'} 직전 3개월</title></rect>`).join('')}
            ${ticks.map((t) => `
                <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t)}</text>`).join('')}
            ${(lo < 0 && hi > 0) ? `<line x1="${MM_L}" y1="${sy(0).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(0).toFixed(1)}" class="mm-zero"/>` : ''}
            ${ths.map((t) => `
                <line x1="${MM_L}" y1="${sy(t.level).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t.level).toFixed(1)}" class="mm-threshold"/>
                <text x="${MM_W - MM_R}" y="${(sy(t.level) - 5).toFixed(1)}" class="mm-threshold-tag" text-anchor="end">${finEsc(t.label_ko || '')}</text>`).join('')}
            <path d="${area}" fill="url(#mmg)"/>
            ${ma ? `<path d="${path(ma)}" class="mm-ma"/>` : ''}
            ${realFromEnd ? `
                <path d="${path(values, 0, realStartIdx)}" class="mm-line mm-line-synthetic"/>
                <line x1="${sx(realStartIdx).toFixed(1)}" y1="${MM_T}" x2="${sx(realStartIdx).toFixed(1)}" y2="${MM_H - MM_B}" class="mm-real-divider"/>
                <circle cx="${sx(n - 1).toFixed(1)}" cy="${sy(values[n - 1]).toFixed(1)}" r="4" class="mm-real-point">
                    <title>실측값 (이전 구간은 합성)</title>
                </circle>`
                : `<path d="${line}" class="mm-line"/>`}
            ${xAt.map((i) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
                text-anchor="${i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle')}">${finEsc(dates[i] || '')}</text>`).join('')}
            <line class="mm-cross" x1="0" y1="${MM_T}" x2="0" y2="${MM_H - MM_B}" style="display:none"/>
            <circle class="mm-hover-dot" r="4" style="display:none"/>
        </svg>
        <div class="mm-tip-box" style="display:none"></div>
        ${ma ? `<p class="mm-legend-note"><i class="mm-swatch-ma"></i>${finEsc(opts.maLabel || 'MA5 (5기간 이동평균)')}</p>` : ''}
        ${bands.length ? `<p class="mm-legend-note">
            <i class="mm-swatch mm-swatch-president"></i>대통령선거 직전 3개월
            <i class="mm-swatch mm-swatch-midterm"></i>중간선거 직전 3개월
        </p>` : ''}
        ${realFromEnd ? `<p class="mm-legend-note mm-legend-warn">
            <i class="mm-swatch mm-swatch-synthetic"></i>회색 구간은 합성 데이터 · 마지막 점(●)만 실측치입니다
        </p>` : ''}
    </div>`;
};

// Sovereign debt and interest mix currency amounts with ratios.  Putting both
// on the normal one-axis chart would hide the percentage series completely,
// so these two fiscal cards always receive independently-scaled left/right
// axes.  Both paths are solid: the snapshot contains observed annual points,
// not a fitted relationship or a forecast.
const mmFiscalDualLineChart = (dates, primary, secondary, opts = {}) => {
    const finite = (xs) => xs.filter(Number.isFinite);
    const left = finite(primary), right = finite(secondary);
    if (left.length < 2 || right.length < 2) return '<p class="fin-note">그릴 수 있는 공식 연간 시계열이 충분하지 않습니다.</p>';
    const bounds = (xs, zero) => {
        let lo = Math.min(...xs, ...(zero ? [0] : [])), hi = Math.max(...xs);
        if (lo === hi) { lo -= 1; hi += 1; }
        const pad = (hi - lo) * 0.08;
        return [zero && lo >= 0 ? 0 : lo - pad, hi + pad];
    };
    // Bars start at zero: a bar cut off above zero exaggerates every change.
    const [lLo, lHi] = bounds(left, !!opts.bars), [rLo, rHi] = bounds(right);
    const n = Math.max(dates.length, primary.length, secondary.length);
    const sx = (i) => MM_L + (i / Math.max(n - 1, 1)) * (MM_W - MM_L - MM_R - 32);
    const syL = (v) => MM_T + (1 - (v - lLo) / (lHi - lLo)) * (MM_H - MM_T - MM_B);
    const syR = (v) => MM_T + (1 - (v - rLo) / (rHi - rLo)) * (MM_H - MM_T - MM_B);
    const path = (arr, sy) => {
        let d = '', pen = false;
        for (let i = 0; i < n; i++) {
            const value = arr[i];
            if (!Number.isFinite(value)) { pen = false; continue; }
            d += `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(value).toFixed(1)}`;
            pen = true;
        }
        return d;
    };
    const ticks = [0, .25, .5, .75, 1];
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];
    const rightX = MM_W - MM_R - 32;
    return `
    <div class="mm-chart-box mm-fiscal-chart">
        <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img"
             aria-label="${finEsc(opts.primaryLabel || '금액')}와 ${finEsc(opts.secondaryLabel || '비율')}의 이중축 시계열">
            ${ticks.map((t) => {
                const leftTick = lLo + (lHi - lLo) * t;
                const rightTick = rLo + (rHi - rLo) * t;
                const y = syL(leftTick);
                return `<line x1="${MM_L}" y1="${y.toFixed(1)}" x2="${rightX}" y2="${y.toFixed(1)}" class="mm-grid"/>
                    <text x="${MM_L - 7}" y="${(y + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(leftTick)}</text>
                    <text x="${rightX + 7}" y="${(y + 3.5).toFixed(1)}" class="mm-tick mm-fiscal-right-tick">${mmFmt(rightTick)}%</text>`;
            }).join('')}
            ${opts.bars ? primary.map((v, i) => {
                if (!Number.isFinite(v)) return '';
                const w = Math.max((MM_W - MM_L - MM_R - 32) / Math.max(n, 1) * 0.6, 2);
                const base = syL(Math.max(lLo, 0));
                return `<rect class="mm-fiscal-bar" x="${(sx(i) - w / 2).toFixed(1)}" y="${Math.min(syL(v), base).toFixed(1)}"
                    width="${w.toFixed(1)}" height="${Math.max(Math.abs(base - syL(v)), 0.6).toFixed(1)}"><title>${finEsc(dates[i] || '')} ${mmFmt(v)}</title></rect>`;
            }).join('') : `<path d="${path(primary, syL)}" class="mm-line mm-fiscal-primary"/>`}
            <path d="${path(secondary, syR)}" class="mm-line mm-fiscal-secondary"/>
            ${xAt.map((i) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
                text-anchor="${i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle')}">${finEsc(dates[i] || '')}</text>`).join('')}
        </svg>
        <p class="mm-legend-note mm-fiscal-legend">
            <i class="mm-swatch mm-fiscal-primary-swatch"></i>${finEsc(opts.primaryLabel || '금액')} (왼쪽 축 · ${finEsc(opts.primaryUnit || '')})
            <i class="mm-swatch mm-fiscal-secondary-swatch"></i>${finEsc(opts.secondaryLabel || '비율')} (오른쪽 축 · ${finEsc(opts.secondaryUnit || '%')})
        </p>
        <p class="fin-note">두 축은 단위가 달라 각각의 범위로 그렸습니다. 선의 기울기 크기를 서로 직접 비교하지 마세요.</p>
    </div>`;
};

// Grouped bars for a handful of labelled values -- QRA compare, energy mix,
// FedWatch outcomes and maturity buckets all reduce to this shape.
// Contributions to real GDP growth by expenditure component (gdp_contrib.py):
// one stacked bar per quarter -- positive parts stacked up from zero,
// negative parts down -- with the published growth rate as a dot, and the
// latest quarter as a table whose sum is checked against the headline.
const MM_CONTRIB_COLORS = {
    pce: '#38bdf8', investment: '#a78bfa', construction: '#818cf8', ipp: '#c4b5fd', inventories: '#f472b6',
    government: '#34d399', net_exports: '#fbbf24',
    goods: '#fb923c', services: '#38bdf8', manufacturing: '#fb923c', other: '#94a3b8', taxes: '#64748b',
};
const mmContribView = (c, side = '') => {
    if (!c || !(c.parts || []).length) return '<p class="fin-note">기여도 자료가 없습니다.</p>';
    const n = c.periods.length;
    const W = 640, H = 240, padL = 34, padR = 8, padT = 10, padB = 24;
    let hi = 0, lo = 0;
    for (let i = 0; i < n; i++) {
        let up = 0, dn = 0;
        c.parts.forEach((p) => { const v = p.values[i] || 0; if (v >= 0) up += v; else dn += v; });
        hi = Math.max(hi, up, c.total[i]); lo = Math.min(lo, dn, c.total[i]);
    }
    const span = (hi - lo) || 1; hi += span * 0.05; lo -= span * 0.05;
    const y = (v) => padT + (hi - v) / (hi - lo) * (H - padT - padB);
    const bw = (W - padL - padR) / n;
    const color = (id) => MM_CONTRIB_COLORS[id] || '#94a3b8';
    let bars = '';
    for (let i = 0; i < n; i++) {
        let up = 0, dn = 0;
        const x = padL + i * bw + bw * 0.15, w = bw * 0.7;
        c.parts.forEach((p) => {
            const v = p.values[i] || 0;
            if (!v) return;
            const a = v >= 0 ? up : dn, b = a + v;
            if (v >= 0) up = b; else dn = b;
            bars += `<rect x="${x.toFixed(1)}" y="${Math.min(y(a), y(b)).toFixed(1)}" width="${w.toFixed(1)}"
                height="${Math.max(0.5, Math.abs(y(a) - y(b))).toFixed(1)}" fill="${color(p.id)}" opacity="0.88">
                <title>${finEsc(c.periods[i])} · ${finEsc(p.label_ko)} ${v > 0 ? '+' : ''}${v.toFixed(2)}%p</title></rect>`;
        });
        const t = c.total[i];
        bars += `<circle cx="${(x + w / 2).toFixed(1)}" cy="${y(t).toFixed(1)}" r="3.2" fill="#f8fafc" stroke="#0f172a" stroke-width="1.2">
            <title>${finEsc(c.periods[i])} · GDP ${t > 0 ? '+' : ''}${t.toFixed(2)}%</title></circle>`;
        if (i % 4 === n % 4 || i === n - 1) {
            bars += `<text x="${(x + w / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10" fill="#64748b">${finEsc(c.periods[i])}</text>`;
        }
    }
    const ticks = [lo, 0, hi].map((v) => `<text x="${padL - 4}" y="${(y(v) + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${v.toFixed(1)}</text>`).join('');
    const zero = `<line x1="${padL}" x2="${W - padR}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="#334155" stroke-width="1"/>`;
    const legend = c.parts.map((p) => `<span class="mm-contrib-key"><i style="background:${color(p.id)}"></i>${finEsc(p.label_ko)}</span>`).join('')
        + `<span class="mm-contrib-key"><i class="mm-contrib-dot"></i>${finEsc(c.total_label_ko || 'GDP 성장률')}</span>`;
    const lt = c.latest || {};
    const sign = (v) => `${v > 0 ? '+' : ''}${Number(v).toFixed(2)}`;
    const rows = c.parts.map((p) => {
        const v = p.values[p.values.length - 1];
        return `<tr><td><i class="mm-contrib-sw" style="background:${color(p.id)}"></i>${finEsc(p.label_ko)}</td><td class="${v < 0 ? 'neg' : 'pos'}">${sign(v)}</td></tr>`;
    }).join('');
    const links = (c.source_urls || []).map((u, k) => `<a class="mm-quality-link" href="${finEsc(u)}" target="_blank" rel="noopener noreferrer">원자료${k ? ' ' + (k + 1) : ''} ↗</a>`).join(' ');
    return `
        <div class="mm-contrib">
            <p class="mm-view-title">실질GDP 성장 기여도${side ? ' · ' + finEsc(side) : ''} · ${finEsc(c.basis_ko || '')}${c.computed ? ' · <span class="mm-contrib-computed">계산값</span>' : ''}</p>
            <div class="mm-contrib-legend">${legend}</div>
            <svg viewBox="0 0 ${W} ${H}" class="mm-contrib-chart" role="img" aria-label="GDP 성장 기여도">${zero}${ticks}${bars}</svg>
            <table class="mm-contrib-table">
                <thead><tr><th>${finEsc(lt.period || '')}</th><th>%p</th></tr></thead>
                <tbody>${rows}</tbody>
                <tfoot>
                    <tr><td>항목 합계</td><td>${sign(lt.sum_parts)}</td></tr>
                    <tr><td>${finEsc(c.total_label_ko || '발표 GDP 성장률')}</td><td>${sign(lt.total)}</td></tr>
                    ${Math.abs(lt.residual || 0) >= 0.01 ? `<tr class="mm-contrib-res"><td>잔차(반올림·연쇄가중·재고·불일치 등)</td><td>${sign(lt.residual)}</td></tr>` : ''}
                </tfoot>
            </table>
            ${(c.detail || []).length ? `
            <p class="mm-view-title mm-contrib-detail-title">${finEsc(lt.period || '')} 업종별 (%p, 큰 순)</p>
            <div class="mm-contrib-detail">${(c.detail.some((d) => String(d.label_ko).startsWith('  '))
                    ? c.detail                                     // nested (Korea): keep the parent/child order
                    : [...c.detail].sort((a, b) => b.value - a.value))   // flat (BEA): largest first, as BEA charts it
                .map((d) => `<div class="mm-contrib-drow${String(d.label_ko).startsWith('  ') ? ' sub' : ''}">
                    <i class="mm-contrib-sw" style="background:${color(d.group)}"></i>
                    <span>${finEsc(String(d.label_ko).trim())}</span>
                    <span class="mm-contrib-dbar"><b class="${d.value < 0 ? 'neg' : 'pos'}" style="width:${Math.min(100, Math.abs(d.value) / Math.max(...c.detail.map((x) => Math.abs(x.value)), 0.01) * 100).toFixed(0)}%"></b></span>
                    <span class="${d.value < 0 ? 'neg' : 'pos'}">${sign(d.value)}</span></div>`).join('')}</div>` : ''}
            <p class="fin-note">${finEsc(c.note_ko || '')}${c.note_ko ? ' ' : ''}출처: ${finEsc(c.source || '')}. 막대 위 마우스를 올리면 분기별 값이 나옵니다. ${links}</p>
        </div>`;
};

// Release-frequency official series (Japan growth diagnostics): the actual
// quarterly observations as lines -- the main series plus any comparison or
// component lines -- with the formula, sign rule, vintage and sources.
const MM_OFFICIAL_COLORS = ['#38bdf8', '#fbbf24', '#a78bfa', '#34d399'];
const mmOfficialView = (ind) => {
    const oh = ind.official_history || {};
    const lines = [{ id: 'main', label_ko: oh.label_ko || ind.label_ko, dates: oh.dates || [], values: oh.values || [] },
        ...(oh.extra_lines || [])];
    const cutoff = (() => { const d = new Date(); d.setFullYear(d.getFullYear() - 12); return d.toISOString().slice(0, 10); })();
    const pts = lines.map((l) => (l.dates || []).map((d, i) => [d, l.values[i]]).filter(([d, v]) => d >= cutoff && v != null && Number.isFinite(Number(v))));
    const all = pts.flat();
    if (!all.length) return '<p class="fin-note">원자료가 없습니다.</p>';
    const W = 640, H = 230, pl = 36, pr = 10, pt = 10, pb = 24;
    const t = (d) => new Date(d).getTime();
    const x0 = Math.min(...all.map(([d]) => t(d))), x1 = Math.max(...all.map(([d]) => t(d)));
    let lo = Math.min(0, ...all.map(([, v]) => Number(v))), hi = Math.max(0, ...all.map(([, v]) => Number(v)));
    const pad = (hi - lo || 1) * 0.08; lo -= pad; hi += pad;
    const X = (d) => pl + (t(d) - x0) / ((x1 - x0) || 1) * (W - pl - pr);
    const Y = (v) => pt + (hi - v) / (hi - lo) * (H - pt - pb);
    const paths = pts.map((p, k) => {
        if (!p.length) return '';
        const stepLine = lines[k].step;
        let dstr = '';
        p.forEach(([d, v], i) => {
            const x = X(d).toFixed(1), y = Y(Number(v)).toFixed(1);
            if (i === 0) dstr += `M${x},${y}`;
            else dstr += stepLine ? `H${x}V${y}` : `L${x},${y}`;
        });
        const [ld, lv] = p[p.length - 1];
        return `<path d="${dstr}" fill="none" stroke="${MM_OFFICIAL_COLORS[k % 4]}" stroke-width="${k ? 1.4 : 2}" ${k ? 'stroke-dasharray="4 3"' : ''}/>
            <circle cx="${X(ld).toFixed(1)}" cy="${Y(Number(lv)).toFixed(1)}" r="3" fill="${MM_OFFICIAL_COLORS[k % 4]}"><title>${finEsc(lines[k].label_ko)} ${finEsc(ld)} ${Number(lv).toFixed(2)}</title></circle>`;
    }).join('');
    const years = [];
    for (let y = new Date(x0).getFullYear() + 1; y <= new Date(x1).getFullYear(); y += 2) years.push(y);
    const axis = years.map((y) => `<text x="${X(`${y}-01-01`).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="10" fill="#64748b">${y}</text>`).join('')
        + [lo, 0, hi].map((v) => `<text x="${pl - 4}" y="${(Y(v) + 3).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${v.toFixed(1)}</text>`).join('')
        + `<line x1="${pl}" x2="${W - pr}" y1="${Y(0).toFixed(1)}" y2="${Y(0).toFixed(1)}" stroke="#334155"/>`;
    const legend = lines.map((l, k) => pts[k].length ? `<span class="mm-contrib-key"><i style="background:${MM_OFFICIAL_COLORS[k % 4]}"></i>${finEsc(l.label_ko)}</span>` : '').join('');
    const rows = lines.map((l, k) => {
        const p = pts[k];
        if (!p.length) return '';
        const [d, v] = p[p.length - 1];
        return `<tr><td><i class="mm-contrib-sw" style="background:${MM_OFFICIAL_COLORS[k % 4]}"></i>${finEsc(l.label_ko)}</td><td>${finEsc(d)}</td><td>${Number(v).toFixed(2)}</td></tr>`;
    }).join('');
    const links = (ind.source_urls || []).map((u, k) => `<a class="mm-quality-link" href="${finEsc(u)}" target="_blank" rel="noopener noreferrer">원자료 ${k + 1} ↗</a>`).join(' ');
    return `
        <div class="mm-offdata">
            <p class="mm-view-title">${finEsc(ind.label_ko)} · 분기 원자료 (최근 12년)</p>
            <div class="mm-contrib-legend">${legend}</div>
            <svg viewBox="0 0 ${W} ${H}" class="mm-contrib-chart" role="img" aria-label="${finEsc(ind.label_ko)} 원자료">${axis}${paths}</svg>
            <table class="mm-contrib-table"><thead><tr><th>계열</th><th>기준</th><th>%</th></tr></thead><tbody>${rows}</tbody></table>
            ${ind.formula_ko ? `<p class="fin-note"><b>산식</b> ${finEsc(ind.formula_ko)}</p>` : ''}
            ${ind.sign_convention_ko ? `<p class="fin-note"><b>부호</b> ${finEsc(ind.sign_convention_ko)}</p>` : ''}
            <p class="fin-note">출처: ${finEsc(ind.source || '')}${ind.esri_vintage ? ` · 내각부 GDP 회차 ${finEsc(ind.esri_vintage)}` : ''}${ind.retrieved_at ? ` · 수집 ${finEsc(String(ind.retrieved_at).slice(0, 10))}` : ''}. ${links}</p>
        </div>`;
};

// Two growth lines on one axis: the country (solid) against the benchmark (dashed), once as YoY and
// once as cumulative growth since a base month, with the gap at the last month.
const mmTwoLineChart = (m, names) => {
    const n = m.dates.length;
    const all = m.kr.concat(m.us).filter(Number.isFinite);
    if (n < 2 || !all.length) return '<p class="fin-note">그릴 수 있는 시계열이 없습니다.</p>';
    let lo = Math.min(0, ...all), hi = Math.max(0, ...all);
    const pad = (hi - lo || 1) * 0.08; lo -= pad; hi += pad;
    const sx = (i) => MM_L + (i / (n - 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const path = (arr) => arr.map((v, i) => Number.isFinite(v) ? `${sx(i).toFixed(1)},${sy(v).toFixed(1)}` : null)
        .filter(Boolean).map((p, k) => (k ? 'L' : 'M') + p).join('');
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];
    const k = n - 1;
    return `
    <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="${finEsc(m.label_ko)}">
        ${ticks.map((t) => `<line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
            <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t, 1)}</text>`).join('')}
        <line x1="${MM_L}" y1="${sy(0).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(0).toFixed(1)}" class="mm-zero"/>
        <path d="${path(m.us)}" fill="none" stroke="#94a3b8" stroke-width="1.8" stroke-dasharray="5 4"/>
        <path d="${path(m.kr)}" fill="none" stroke="#38bdf8" stroke-width="2.2"/>
        <circle cx="${sx(k).toFixed(1)}" cy="${sy(m.kr[k]).toFixed(1)}" r="3.2" fill="#38bdf8"><title>${finEsc(names.kr)} ${finEsc(m.dates[k])} ${mmFmt(m.kr[k], 1)}%</title></circle>
        <circle cx="${sx(k).toFixed(1)}" cy="${sy(m.us[k]).toFixed(1)}" r="3.2" fill="#94a3b8"><title>${finEsc(names.us)} ${finEsc(m.dates[k])} ${mmFmt(m.us[k], 1)}%</title></circle>
        ${xAt.map((i) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick"
            text-anchor="${i === 0 ? 'start' : (i === n - 1 ? 'end' : 'middle')}">${finEsc((m.dates[i] || '').slice(0, 7))}</text>`).join('')}
    </svg>`;
};

const mmBenchmarkView = (b) => {
    if (!b || !b.modes) return '<p class="fin-note">비교 자료가 없습니다.</p>';
    const names = b.series_ko || { kr: '한국', us: '미국' };
    const block = (m) => {
        const k = m.dates.length - 1;
        return `
        <p class="mm-view-title">${finEsc(m.label_ko)} · ${finEsc((m.dates[k] || '').slice(0, 7))}
            <b style="color:#38bdf8">${finEsc(names.kr)} ${mmFmt(m.kr[k], 1)}%</b> ·
            <b style="color:#94a3b8">${finEsc(names.us)} ${mmFmt(m.us[k], 1)}%</b> ·
            차이 <b>${m.gap[k] >= 0 ? '+' : ''}${mmFmt(m.gap[k], 1)}%p</b></p>
        <div class="mm-chart-box">${mmTwoLineChart(m, names)}</div>`;
    };
    return `
    <p class="mm-legend-note"><i class="mm-swatch" style="background:#38bdf8"></i>${finEsc(names.kr)} (실선)
        <i class="mm-swatch" style="background:#94a3b8"></i>${finEsc(names.us)} (점선)</p>
    ${b.modes.cum ? block(b.modes.cum) : ''}
    ${b.modes.yoy ? block(b.modes.yoy) : ''}
    <p class="fin-note">${finEsc(b.note_ko || '')} 출처: ${finEsc(b.source || '')}.</p>`;
};

// Government debt and public institutions' debt side by side, one pair of bars per year -- side by side,
// not stacked, because their sum double-counts what the two owe each other.
const mmDebtGroupsView = (g) => {
    const years = g.years || [], series = g.series || [];
    const all = series.flatMap((s) => s.values).filter(Number.isFinite);
    if (!years.length || !all.length) return '<p class="fin-note">자료가 없습니다.</p>';
    const hi = Math.max(...all) * 1.08;
    const n = years.length, m = series.length;
    const slot = (MM_W - MM_L - MM_R) / n;
    const bw = Math.min(slot * 0.8 / m, 46);
    const sy = (v) => MM_T + (1 - v / hi) * (MM_H - MM_T - MM_B);
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => hi * t);
    const bars = years.map((y, i) => series.map((s, j) => {
        const v = s.values[i];
        if (!Number.isFinite(v)) return '';
        const x = MM_L + slot * i + (slot - bw * m) / 2 + bw * j;
        return `<rect x="${x.toFixed(1)}" y="${sy(v).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${(sy(0) - sy(v)).toFixed(1)}"
            fill="${finEsc(s.color)}" fill-opacity="0.9"><title>${finEsc(y)} ${finEsc(s.label_ko)} ${mmFmt(v, 1)}${finEsc(g.unit_suffix || '')}</title></rect>
            <text x="${(x + bw / 2 - 1).toFixed(1)}" y="${(sy(v) - 4).toFixed(1)}" class="mm-tick" text-anchor="middle">${mmFmt(v, 0)}</text>`;
    }).join('') + `<text x="${(MM_L + slot * i + slot / 2).toFixed(1)}" y="${MM_H - 8}" class="mm-tick" text-anchor="middle">${finEsc(y)}</text>`).join('');
    const legend = series.map((s) => `<i class="mm-swatch" style="background:${finEsc(s.color)}"></i>${finEsc(s.label_ko)}`).join(' ');
    const bd = g.breakdown;
    const bdHtml = bd && (bd.rows || []).length ? `<p class="mm-view-title">${finEsc(bd.label_ko)}</p>${mmBars(bd.rows.map((r) => ({
        label: r.label_ko, value: r.value, display: `${mmFmt(r.value, 1)}${g.unit_suffix || ''}` })), { compact: true })}` : '';
    return `
    <p class="mm-view-title">${finEsc(g.label_ko || '')} (${finEsc(g.unit_suffix || '')})</p>
    <p class="mm-legend-note">${legend}</p>
    <div class="mm-chart-box"><svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="${finEsc(g.label_ko || '')}">
        ${ticks.map((t) => `<line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
            <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t, 0)}</text>`).join('')}
        ${bars}
    </svg></div>
    ${bdHtml}
    <p class="fin-note">${finEsc(g.note_ko || '')} 출처: ${finEsc(g.source || '')}.</p>`;
};

const mmBars = (rows, opts = {}) => {
    const vals = rows.map((r) => Number(r.value)).filter(Number.isFinite);
    if (!vals.length) return '<p class="fin-note">표시할 값이 없습니다.</p>';
    const hi = Math.max(...vals, 0), lo = Math.min(...vals, 0);
    const span = (hi - lo) || 1;
    return `
    <div class="mm-bars ${opts.compact ? 'mm-bars-compact' : ''}">
        ${rows.map((r) => {
            const v = Number(r.value);
            const w = Number.isFinite(v) ? Math.abs(v) / span * 100 : 0;
            return `
            <div class="mm-bar-row${r.highlight ? ' mm-bar-hi' : ''}">
                <span class="mm-bar-label">${finEsc(r.label)}${r.sub ? `<span class="mm-bar-sub">${finEsc(r.sub)}</span>` : ''}</span>
                <span class="mm-bar-track"><span class="mm-bar-fill${v < 0 ? ' mm-bar-neg' : ''}" style="width:${w.toFixed(1)}%"></span></span>
                <span class="mm-bar-value">${finEsc(r.display ?? (mmFmt(v) + (opts.unit || '')))}</span>
            </div>`;
        }).join('')}
    </div>`;
};

// The Treasury's FX report is a three-test rule, and the designation only means
// something once you know which tests a country actually tripped. The published
// pack carries the outcome ("관찰대상") but not the per-test figures, so the
// tests are listed with their thresholds and each is marked 미공개 rather than
// filled with a plausible number.
// Thresholds as of the 2024-06 semiannual report ($20bn / 2% / 2%, verified
// 2026-08-14) -- Treasury has moved these before (the trade-surplus bar was
// $15bn in earlier vintages) and will again, so re-check against the current
// report before trusting this without a date check.
// Thresholds match the report currently wired in (July 2026): $15B and 3% of
// GDP. Treasury has moved these over time -- $20B and 2% in earlier reports
// -- so this isn't a fixed constant to set once; it has to track whichever
// edition wire_us_fx_watch.py last pulled from, or the panel would show a
// threshold the badge above it was never actually tested against.
const MM_FX_WATCH_TESTS = [
    { ko: '대미 무역흑자', rule: '150억 달러 이상', key: 'trade_surplus_bn' },
    { ko: '경상수지 흑자', rule: 'GDP 대비 3% 이상', key: 'current_account_pct_gdp' },
    { ko: '일방향 외환개입', rule: '12개월 중 8개월 이상 지속 · GDP 대비 2% 이상', key: 'fx_intervention_pct_gdp' },
];

const mmFxWatchView = (ind) => {
    const c = ind.criteria || {};
    const met = MM_FX_WATCH_TESTS.filter((t) => c[t.key] && c[t.key].met === true).length;
    const known = MM_FX_WATCH_TESTS.filter((t) => c[t.key] && typeof c[t.key].met === 'boolean').length;
    return `
    <div class="mm-status-view">
        <div class="mm-status-headline">
            <span class="mm-status-big">${finEsc(ind.display || '—')}</span>
            <span class="mm-status-sub">${known ? `3개 요건 중 ${met}개 충족` : '요건별 충족 여부 미공개'}</span>
        </div>
        <div class="mm-crit-list">
            ${MM_FX_WATCH_TESTS.map((t) => {
                const hit = c[t.key] || {};
                const state = hit.met === true ? 'on' : (hit.met === false ? 'off' : 'unknown');
                const mark = state === 'on' ? '충족' : (state === 'off' ? '미충족' : '미공개');
                return `<div class="mm-crit mm-crit-${state}">
                    <span class="mm-crit-dot" aria-hidden="true"></span>
                    <span class="mm-crit-body">
                        <strong>${finEsc(t.ko)}</strong>
                        <span class="mm-crit-rule">기준 ${finEsc(t.rule)}</span>
                    </span>
                    <span class="mm-crit-mark">${mark}${hit.display ? ` · ${finEsc(hit.display)}` : ''}</span>
                </div>`;
            }).join('')}
        </div>
        <p class="fin-note">
            2개 이상 충족하면 관찰대상, 3개 모두 충족하면 환율조작국입니다.
            ${finEsc(ind.monitoring_note_ko || ind.manipulator_note_ko || '')}
        </p>
    </div>`;
};

const mmRatingView = (ind) => {
    const rows = (ind.components || []).filter((c) => c.rating);
    if (!rows.length) return `<p class="fin-note">${finEsc(ind.display || '—')}</p>`;
    return `
    <div class="mm-status-view">
        <div class="mm-status-headline">
            <span class="mm-status-big">${finEsc(ind.display || '—')}</span>
            <span class="mm-status-sub">3대 평가사 현재 등급</span>
        </div>
        <div class="mm-rating-grid">
            ${rows.map((r) => `
                <div class="mm-rating-cell">
                    <span class="mm-rating-agency">${finEsc(r.label_ko || r.agency || r.id)}</span>
                    <span class="mm-rating-grade">${finEsc(r.rating)}</span>
                    <span class="mm-rating-outlook">${finEsc(r.outlook || '—')}</span>
                </div>`).join('')}
        </div>
        <p class="fin-note">등급은 사건이 있을 때만 바뀝니다. 추세선이 아니라 현재 상태와 전망으로 읽습니다.</p>
    </div>`;
};

const mmStatusView = (ind) => {
    if (ind.id === 'us_fx_watch') return mmFxWatchView(ind);
    if ((ind.components || []).some((c) => c.rating)) return mmRatingView(ind);
    return `
    <div class="mm-status-view">
        <div class="mm-status-headline">
            <span class="mm-status-big">${finEsc(ind.display || '—')}</span>
        </div>
        <p class="fin-note">상태 지표입니다. 시계열 추세로 읽지 않습니다.</p>
    </div>`;
};

const MM_CPI_RELATION_TYPES = {
    measurement_link: {
        label: '측정상 연결', icon: '◇', cls: 'measurement',
        state: '방법론으로 확인', stateCls: 'measured',
    },
    common_driver: {
        label: '공통 요인', icon: '◎', cls: 'common',
        state: '구조 후보', stateCls: 'candidate',
    },
    external_input_required: {
        label: '외부 입력 필요', icon: '⊕', cls: 'external',
        state: '외부 데이터 미결합', stateCls: 'candidate',
    },
    market_hypothesis: {
        label: '시장 가설', icon: '⇢', cls: 'hypothesis',
        state: '검증 전 후보 경로', stateCls: 'candidate',
    },
};

const mmCpiWatchLoad = () => {
    if (MM_CPI_WATCH_STARTED) return;
    MM_CPI_WATCH_STARTED = true;
    [['internal', 'us_cpi_internal_watch_v1.json'], ['watch', 'us_cpi_watch_v1.json'], ['food', 'us_cpi_food_watch_v1.json'],
        ['evidence', 'us_cpi_release_evidence_v1.json']]
        .forEach(([k, f]) => fetch(`/public/data/${f}`, { cache: 'no-cache' })
            .then((r) => (r.ok ? r.json() : null)).catch(() => null)
            .then((doc) => { MM_CPI_WATCH[k] = doc || false; if (MM_CHART) mmPaint(); }));
};

// "Today" in US Eastern time, as the watch files' expiry dates are written.
const mmEasternToday = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }).format(new Date());

const MM_CPI_WATCH_LABELS = {
    all_items: '전체', core: '근원', food: '식품', food_at_home: '가정식', energy: '에너지', core_goods: '근원 상품',
    core_services: '근원 서비스', shelter: '주거', rent_primary: '임차료', owners_equivalent_rent: '자가주거비(OER)',
    new_vehicles: '신차', used_cars_and_trucks: '중고차', motor_vehicle_parts: '자동차 부품', motor_vehicle_maintenance: '자동차 정비',
    motor_vehicle_insurance: '자동차 보험', motor_fuel: '자동차 연료', medical_care: '의료', medical_care_commodities: '의약품',
    education_communication: '교육·통신', college_tuition: '대학 등록금', public_transportation: '대중교통',
};

// Below the TOP/BOTTOM lists: which items rose faster than their own recent past (an editorial screen, not a
// forecast), shown only when the file is about the same CPI month as the card.
const mmCpiInternalBlock = (ref) => {
    mmCpiWatchLoad();
    const w = MM_CPI_WATCH.internal;
    if (!w || w.reference_period !== ref) return '';
    const items = Object.entries(w.items || {});
    const hot = items.filter(([, x]) => x.positive_spike);
    const pct = (v) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(2)}%` : '—');
    const veh = w.vehicle_watch || {};
    return `
    <div class="mm-cpi-watch">
        <p class="mm-view-title">내부 점검 · ${finEsc(ref)} · 품목별 전월비가 자기 직전 36개월의 상위 10%(P90)를 넘었는가</p>
        ${hot.length ? `<div class="mm-cpi-watch-rows">${hot.map(([k, x]) => `
            <div class="mm-cpi-watch-row"><span>${finEsc(MM_CPI_WATCH_LABELS[k] || k)}</span>
                <b>${pct(x.mom_pct)}</b><em>기준 ${pct(x.prior_p90_pct)} · 3개월 평균 ${pct(x.avg_3m_mom_pct)}</em></div>`).join('')}</div>`
        : `<p class="fin-note">점검한 ${items.length}개 품목 중 자기 기준을 넘은 품목이 없습니다.</p>`}
        <p class="fin-note">자동차: ${finEsc(veh.label_ko || '—')}${(veh.check_next || []).length ? ` · 다음에 볼 것: ${finEsc(veh.check_next.join(', '))}` : ''}.
            점검 ${items.length}개 품목(계절조정 전월비, BLS). 편집 기준의 관찰이며 다음 달 전망이 아닙니다.</p>
    </div>`;
};

// #1236 monthly CPI watch basket (us_cpi_internal_watch_v1.json -> monthly_focus). BLS retail indexes by group,
// each row optionally pointing at an external price the dashboard already collects (USDA, EIA, PPI, rate orders).
// The external value is read from its own file through monthly_focus.source_feeds, never copied, so its date
// and the CPI month are shown apart. Not a forecast, not a contribution -- the weights live in the contrib tab.
const MM_CPI_FOCUS_GROUPS = {
    grocery: '식료품(가정식)', restaurants: '외식', services: '서비스', nonfood_goods: '비식품 상품',
    energy: '에너지', healthcare: '의료',
};
const MM_CPI_LINK_REL = {
    input_cost: '원가 자료', same_product_different_sample: '같은 품목 · 다른 표본',
    one_product_in_basket: '바구니 중 한 품목', local_rate_event: '지역 요율 시행',
    different_market_sample: '다른 시장 표본', upstream_wholesale: '도매(상류) 가격',
    promotion_sample_in_basket: '광고 특가 표본', producer_price_context: '생산자물가(PPI) 비교',
    reference_only: '참고 자료',
};
const mmMonthsApart = (a, b) => {
    const [ya, ma] = String(a).split('-').map(Number), [yb, mb] = String(b).split('-').map(Number);
    return (yb * 12 + mb) - (ya * 12 + ma);
};
const mmSignPct = (v, d = 1) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(d)}%` : '—');
// The row a focus link points at: source_feeds[feed] names the file and the path to its array.
const mmCpiFeedRow = (focus, link) => {
    const feed = (focus.source_feeds || {})[link.feed];
    if (!feed) return null;
    const doc = { 'us_cpi_watch_v1.json': MM_CPI_WATCH.watch, 'us_cpi_food_watch_v1.json': MM_CPI_WATCH.food }[feed.file];
    if (!doc) return null;
    let arr = doc;
    for (const k of feed.rows_path || []) arr = arr && arr[k];
    return Array.isArray(arr) ? arr.find((r) => r && r.id === link.row_id) || null : null;
};
// One line for an external observation, whatever file it came from. Empty string = show the link only.
const mmCpiExtValue = (row, cpiRef) => {
    const o = row.observation || {};
    if (row.status === 'unavailable' || o.status === 'source_unavailable') return '이번 수집 실패';
    if (o.status === 'source_link_only') return '';
    if (Number.isFinite(o.usd_per_gallon)) return `${o.observed_on} $${o.usd_per_gallon.toFixed(3)}/갤런 · 전월 같은 주 대비 ${mmSignPct(o.prior_month_matched_weeks_pct)}`;
    if (Number.isFinite(o.cents_per_dozen)) return `${o.reference_date} ${o.cents_per_dozen}¢/다스 · 직전 보고 대비 ${mmSignPct(o.change_pct)}`;
    if (Number.isFinite(o.price) && o.report_date) return `${o.report_date} 광고가 $${o.price.toFixed(2)} · 직전 광고 주 대비 ${mmSignPct(o.change_pct)}`;
    if (Number.isFinite(o.price)) return `${o.reference_date} ${o.price}${row.unit ? ` (${row.unit.replace(/_/g, ' ')})` : ''} · 직전 대비 ${mmSignPct(o.change_pct)}`;
    if (Number.isFinite(o.mom_pct) && o.reference_period) {
        // PPI more than a month behind the CPI month says nothing about it: hide the number, keep the link.
        if (cpiRef && mmMonthsApart(o.reference_period, cpiRef) > 1) return `PPI ${o.reference_period}분 — CPI ${cpiRef}보다 오래돼 숨김`;
        return `PPI ${o.reference_period} 전월비 ${mmSignPct(o.mom_pct, 2)}${o.adjustment === 'NSA' ? ' (계절조정 전)' : ''}`;
    }
    if ((o.events || []).length) return o.events.map((ev) => `${ev.jurisdiction} ${ev.provider} ${ev.effective_on} 시행`).join(' · ');
    return '';
};
const mmCpiFocusLinks = (focus, r) => {
    const links = r.external_links || [];
    if (!links.length) return '';
    const items = links.map((l) => {
        const rel = MM_CPI_LINK_REL[l.relationship] || l.relationship || '';
        if (l.relationship === 'reference_only') {
            return `<li><a href="${finEsc(l.source_url)}" target="_blank" rel="noopener noreferrer">${finEsc(l.label_ko)}</a>
                <span>${finEsc(rel)} · ${finEsc(l.note_ko || '')}</span></li>`;
        }
        const row = mmCpiFeedRow(focus, l);
        if (!row) return `<li><span>${finEsc(rel)} · 자료 불러오는 중 또는 없음</span></li>`;
        const val = mmCpiExtValue(row, focus.reference_period);
        return `<li><a href="${finEsc(row.source_url || row.latest_pdf_url || '#')}" target="_blank" rel="noopener noreferrer">${finEsc(row.label_ko || row.id)}</a>
            <span>${finEsc(rel)}${val ? ` · ${finEsc(val)}` : ' · 수치 없이 원문 링크만'}</span></li>`;
    }).join('');
    return `<details class="mm-cpi-focus-ext"><summary>외부 자료 ${links.length}</summary><ul>${items}</ul></details>`;
};
const mmCpiFocusBlock = (ref, ind) => {
    const w = MM_CPI_WATCH.internal;
    const focus = w && w.monthly_focus;
    if (!focus || focus.reference_period !== ref) return '';
    const core = ind && ind.id === 'core_cpi_yoy';
    const groups = (focus.groups || []).filter((g) => (g.rows || []).length && !(core && g.basket === 'headline_only'));
    if (!groups.length) return '';
    const total = groups.reduce((n, g) => n + g.rows.length, 0);
    const expected = groups.reduce((n, g) => n + (g.expected_rows || g.rows.length), 0);
    const row = (r) => {
        const observed = r.data_status === 'observed';
        return `
        <div class="mm-cpi-focus-row${r.parent_item_id ? ' child' : ''}${r.positive_sa_spike ? ' spike' : ''}">
            <span>${finEsc(r.label_ko)}${r.mom_adjustment === 'NSA' ? ' <i class="mm-cpi-nsa" title="계절조정 전 전월비 (BLS 발표표와 같은 기준)">NSA</i>' : ''}</span>
            <b>${observed ? mmSignPct(r.mom_pct, 2) : '미발표'}</b>
            ${(observed && Number.isFinite(r.yoy_pct)) || r.positive_sa_spike ? `<em>${[
                observed && Number.isFinite(r.yoy_pct) ? `전년비 ${mmSignPct(r.yoy_pct)}` : '',
                r.positive_sa_spike ? '자기 직전 36개월 상위 10%(P90) 초과' : ''].filter(Boolean).join(' · ')}</em>` : ''}
            ${mmCpiFocusLinks(focus, r)}
        </div>`;
    };
    return `
    <div class="mm-cpi-watch mm-cpi-focus">
        <p class="mm-view-title">월간 감시 바구니 · ${finEsc(ref)} · ${core ? '근원 CPI 대상 그룹' : '전체 그룹'} ${total}개 품목</p>
        ${groups.map((g) => {
            const hot = g.rows.filter((r) => r.positive_sa_spike).length;
            return `<details class="mm-cpi-focus-group"${hot ? ' open' : ''}>
                <summary>${finEsc(MM_CPI_FOCUS_GROUPS[g.id] || g.id)} <span>${g.rows.length}개${hot ? ` · 기준 초과 ${hot}` : ''}</span></summary>
                ${g.rows.map(row).join('')}
            </details>`;
        }).join('')}
        <p class="fin-note">BLS CPI-U 소매 물가지수, 전월비는 계절조정(SA) 기본이며 NSA 표시는 BLS 발표표와 같은 비계절조정입니다.
            외부 자료는 각자의 관측일 기준이고 CPI ${finEsc(ref)}분과 같은 기간이 아닙니다. 가중치·기여도는 기여도 탭에서 보세요.
            예측·인과·기여도 자료가 아닙니다.${total < expected ? ` 감시 대상 ${expected}개 중 ${expected - total}개는 이번 기준월 값이 아직 없습니다.` : ''}</p>
    </div>`;
};

// Right rail of the US CPI cards, above the news: the USDA egg alert (headline CPI only) and, in the week before
// a release, the external prices to check (gasoline and utility items left out for core CPI). Each is shown only
// until the CPI it points at is published or its own expiry date passes.
const MM_CPI_ENERGY_WATCH = new Set(['eia_gasoline', 'electricity_rate_actions', 'utility_gas_rate_actions']);
const mmCpiWatchRail = (ind) => {
    if (!mmIsCpiStructureIndicator(ind)) return '';
    mmCpiWatchLoad();
    const published = (ind.movers || {}).reference_period || '';
    const today = mmEasternToday();
    const out = [];
    const food = MM_CPI_WATCH.food;
    if (ind.id === 'cpi_yoy' && food) {
        (food.alerts || []).filter((a) => today <= a.expires_on_us_eastern && a.target_cpi_reference_period > published).forEach((a) => {
            const ext = (food.external_prices || []).find((e) => e.id === a.id) || {};
            const t = ext.target || {}, o = ext.observation || {};
            out.push(`
            <div class="mm-cpi-alert">
                <p class="mm-cpi-alert-title">${finEsc(a.title_ko)}</p>
                <p class="mm-cpi-alert-line">다음 발표에서 볼 CPI: ${finEsc(t.label_ko || '계란')} (${finEsc(a.target_cpi_reference_period)}분)</p>
                <p class="mm-cpi-alert-line">USDA ${finEsc(o.reference_date || '')} ${Number.isFinite(o.cents_per_dozen) ? `${o.cents_per_dozen}¢/다스` : ''}
                    (${finEsc(o.prior_reference_date || '')} ${Number.isFinite(o.prior_cents_per_dozen) ? `${o.prior_cents_per_dozen}¢` : ''} 대비 ${Number.isFinite(o.change_pct) ? `+${o.change_pct.toFixed(1)}%` : '—'})</p>
                <p class="mm-cpi-alert-line">직전 CPI 계란(${finEsc(t.reference_period || '')}): 전월비 ${Number.isFinite(t.mom_pct) ? `${t.mom_pct >= 0 ? '+' : ''}${t.mom_pct.toFixed(2)}%` : '—'}${Number.isFinite(t.approx_weight_pct) ? ` · 가중치 약 ${t.approx_weight_pct.toFixed(2)}%` : ''}</p>
                <p class="mm-news-meta"><a href="${finEsc(a.source_url)}" target="_blank" rel="noopener noreferrer">USDA AMS 2843 원문</a> · 시장 관찰이며 CPI 전망 아님</p>
            </div>`);
        });
    }
    const watch = MM_CPI_WATCH.watch;
    const b = watch && watch.briefing;
    if (b && today < b.hide_on_or_after_eastern && b.target_reference_period > published) {
        // Heating oil and propane are headline-only rows (#1222): appended on the headline card, never on core.
        let ids = [...(b.news_ids || []), ...(ind.id === 'cpi_yoy' ? (b.headline_only_news_ids || []) : [])];
        // Rent or OER picked in the movers list: Zillow first (link only -- its numbers stay withheld).
        if (MM_CPI_RENT_IDS.has(MM_CHART?.cpiItemId)) ids = ['zori', ...ids.filter((id) => id !== 'zori')];
        const rows = [...new Set(ids)].map((id) => (watch.external_prices || []).find((e) => e.id === id))
            .filter((e) => e && !(ind.id === 'core_cpi_yoy' && MM_CPI_ENERGY_WATCH.has(e.id)));
        const obs = (e) => {
            const o = e.observation || {};
            if (o.status === 'source_link_only') return '수치 공개 보류 · 원문 링크';
            if (Number.isFinite(o.usd_per_gallon)) return `${o.observed_on} $${o.usd_per_gallon.toFixed(3)}/갤런${Number.isFinite(o.week_over_week_pct) ? ` · 전주비 ${o.week_over_week_pct >= 0 ? '+' : ''}${o.week_over_week_pct.toFixed(1)}%` : ''}${Number.isFinite(o.prior_month_matched_weeks_pct) ? ` · 전월 같은 주 대비 ${o.prior_month_matched_weeks_pct >= 0 ? '+' : ''}${o.prior_month_matched_weeks_pct.toFixed(1)}%` : ''}`;
            if (Number.isFinite(o.mom_pct)) return `${o.reference_period} 전월비 ${o.mom_pct >= 0 ? '+' : ''}${o.mom_pct.toFixed(2)}%${Number.isFinite(o.yoy_pct) ? ` · 전년비 ${o.yoy_pct >= 0 ? '+' : ''}${o.yoy_pct.toFixed(1)}%` : ''}`;
            if ((o.events || []).length) return o.events.map((ev) => `${ev.jurisdiction} ${ev.provider} ${ev.effective_on} 시행`).join(' · ');
            return '';
        };
        if (rows.length) out.push(`
            <div class="mm-cpi-ext">
                <p class="mm-news-head">${finEsc(b.target_reference_period)} CPI 발표(${finEsc(b.release_date)}) 전 확인할 시세</p>
                ${rows.map((e) => `<a class="mm-news-item" href="${finEsc(e.source_url)}" target="_blank" rel="noopener noreferrer">
                    <span class="mm-news-title">${finEsc(e.label_ko)} — ${finEsc(obs(e))}</span>
                    <span class="mm-news-meta">${finEsc(e.role_ko || '')} · ${finEsc(e.watch_ko || '')}</span></a>`).join('')}
                <p class="mm-news-foot">${finEsc(b.as_of_eastern)} 수집 · 전망 아님</p>
            </div>`);
    }
    out.push(mmCpiEvidenceRail(ind, published));
    return out.join('');
};

const MM_CPI_RENT_IDS = new Set(['rent_primary', 'owners_equivalent_rent', 'shelter']);
const MM_CPI_EVIDENCE_STATUS = {
    captured_before_release: '발표 전 수집본', retrospective_latest_vintage: '발표 후 대조(최신 개정치)',
    individual_wholesale_quote_only: '도매가 1건 · 월 소매 대조 아님', verified_local_effective_orders: '그 달 시행된 지역 요율',
    link_only: '원문 링크만', withheld_or_not_comparable_monthly: '수치 공개 보류', no_verified_external_evidence: '검증된 외부 자료 없음',
    source_unavailable: '원본 접속 실패',
};
const MM_CPI_DIRECTION = { same_direction: '같은 방향', opposite_direction: '반대 방향', flat: '외부 가격 보합' };
// After a release (#1149 stage 2): the items whose MoM left their own 36-month P10/P90 band, each set against
// the external price collected for that month. Separate from the pre-release card above, which expires on release.
const mmCpiEvidenceRail = (ind, published) => {
    const ev = MM_CPI_WATCH.evidence;
    if (!ev || !published || ev.reference_period !== published) return '';
    const rows = (ev.rows || []).filter((r) => !(ind.id === 'core_cpi_yoy' && r.headline_only));
    const unmapped = (ev.unmapped_spike_ids || []).length;
    if (!rows.length && !unmapped) return '';
    const line = (r) => {
        const x = r.external_evidence || {};
        const bits = [MM_CPI_EVIDENCE_STATUS[x.status] || x.status];
        if (Number.isFinite(x.change_pct)) bits.push(`외부 ${mmSignPct(x.change_pct)}${x.latest_quote_date ? ` (${x.latest_quote_date})` : x.observed_through ? ` (${x.observed_through})` : ''}`);
        if (x.direction_check) bits.push(MM_CPI_DIRECTION[x.direction_check] || x.direction_check);
        if ((x.events || []).length) bits.push(x.events.map((e) => `${e.jurisdiction} ${e.provider} ${e.effective_on}`).join(', '));
        const title = `${r.label_ko} ${r.direction === 'up' ? '▲' : '▼'} ${mmSignPct(r.mom_pct, 2)}`;
        return x.source_url
            ? `<a class="mm-news-item" href="${finEsc(x.source_url)}" target="_blank" rel="noopener noreferrer"><span class="mm-news-title">${finEsc(title)}</span><span class="mm-news-meta">${finEsc(bits.join(' · '))}</span></a>`
            : `<div class="mm-news-item"><span class="mm-news-title">${finEsc(title)}</span><span class="mm-news-meta">${finEsc(bits.join(' · '))}</span></div>`;
    };
    return `
        <div class="mm-cpi-ext mm-cpi-release-cmp">
            <p class="mm-news-head">이번 CPI 움직임과 대조 · ${finEsc(ev.reference_period)}분 (${finEsc(ev.release_date || '')} 발표)</p>
            ${rows.map(line).join('') || '<p class="fin-note">자기 기준을 벗어난 품목 중 외부 자료가 연결된 품목이 없습니다.</p>'}
            <p class="mm-news-foot">전월비(계절조정)가 자기 직전 36개월 P10/P90 밖으로 나간 품목만.${unmapped ? ` 외부 자료가 없는 품목 ${unmapped}개 제외.` : ''}
                방향 비교일 뿐 원인·전망이 아닙니다.</p>
        </div>`;
};

const mmIsCpiStructureIndicator = (ind) => (
    MM_COUNTRY?.country?.iso3 === 'USA'
    && ['cpi_yoy', 'core_cpi_yoy'].includes(String(ind?.id || ''))
);

const mmCpiInlineStructure = (ind) => (
    ind?.cpi_structure
    || ind?.relationship_structure
    || (Array.isArray(ind?.relationship_catalog) ? ind : null)
    || (Array.isArray(ind?.relationships) ? ind : null)
    || MM_COUNTRY?.country?.cpi_structure
    || MM_COUNTRY?.cpi_structure
    || null
);

// Prefer the release-vintage snapshot when it is published. The checked-in
// map is a metadata-only fallback, so the UI still explains configured paths
// without pretending that current effects or validations were calculated.
const mmEnsureCpiStructure = async (ind) => {
    const inline = mmCpiInlineStructure(ind);
    if (inline) {
        MM_CPI_STRUCTURE = inline;
        MM_CPI_STRUCTURE_ERROR = '';
        return inline;
    }
    if (MM_CPI_STRUCTURE) return MM_CPI_STRUCTURE;
    if (MM_CPI_STRUCTURE_PROMISE) return MM_CPI_STRUCTURE_PROMISE;

    const candidates = [
        '/public/data/us_cpi_structure_v1.json',
        '/scripts/macro_monitor/config/cpi_structure.map.json',
    ];
    MM_CPI_STRUCTURE_ERROR = '';
    MM_CPI_STRUCTURE_PROMISE = (async () => {
        let lastError = null;
        for (const url of candidates) {
            try {
                const res = await fetch(url, { cache: 'no-cache' });
                if (!res.ok) throw new Error(`${res.status}`);
                const doc = await res.json();
                const rows = doc.relationship_catalog || doc.relationships;
                if (!Array.isArray(rows)) throw new Error('relationship 배열 없음');
                return doc;
            } catch (err) {
                lastError = err;
            }
        }
        throw new Error(`CPI 관계 지도를 못 받았습니다${lastError ? ` (${lastError.message})` : ''}`);
    })()
        .then((doc) => {
            MM_CPI_STRUCTURE = doc;
            return doc;
        })
        .catch((err) => {
            MM_CPI_STRUCTURE_ERROR = err.message;
            throw err;
        })
        .finally(() => {
            MM_CPI_STRUCTURE_PROMISE = null;
            if (MM_CHART && ['cpi_yoy', 'core_cpi_yoy'].includes(MM_CHART.indicatorId)) mmPaint();
        });
    return MM_CPI_STRUCTURE_PROMISE;
};

const mmCpiEndpointIds = (relation, side) => {
    const ids = relation?.[`${side}_ids`];
    if (Array.isArray(ids)) return ids.map(String);
    const rows = relation?.[`${side}s`];
    return Array.isArray(rows) ? rows.map((row) => String(row?.id || '')).filter(Boolean) : [];
};

const mmCpiItemIndex = (doc) => {
    const index = new Map();
    const add = (row) => {
        if (!row?.id) return;
        const id = String(row.id);
        index.set(id, { ...index.get(id), ...row, id });
    };
    [...(doc?.driver_frontier || []), ...(doc?.items || []), ...(doc?.mapped_components || [])].forEach(add);
    (doc?.relationship_catalog || []).forEach((rel) => {
        [...(rel.sources || []), ...(rel.targets || [])].forEach(add);
    });
    return index;
};

const mmCpiRelationshipIndex = (doc) => {
    const index = new Map();
    const rows = doc?.relationship_catalog || doc?.relationships || [];
    rows.forEach((relation) => {
        const itemIds = new Set([
            ...mmCpiEndpointIds(relation, 'source'),
            ...mmCpiEndpointIds(relation, 'target'),
        ]);
        itemIds.forEach((itemId) => {
            if (!index.has(itemId)) index.set(itemId, []);
            index.get(itemId).push(relation);
        });
    });
    return index;
};

const mmCpiRelationsForItem = (doc, itemId) => (
    mmCpiRelationshipIndex(doc).get(String(itemId || '')) || []
);

const mmCpiItemLabel = (itemId, items, fallback = '') => (
    items.get(String(itemId || ''))?.label_ko || fallback || String(itemId || '')
);

const mmCpiLagText = (lag) => {
    if (!Array.isArray(lag) || !lag.length) return '고정 시차 없음';
    if (lag.length === 1) return `${lag[0]}개월`;
    const sorted = lag.map(Number).filter(Number.isFinite).sort((a, b) => a - b);
    if (!sorted.length) return '고정 시차 없음';
    return `${sorted[0]}–${sorted[sorted.length - 1]}개월 후보`;
};

const mmCpiPathNode = (itemId, items, selectedId) => `
    <span class="mm-cpi-node ${itemId === selectedId ? 'is-selected' : ''}">
        ${finEsc(mmCpiItemLabel(itemId, items))}
    </span>`;

const mmCpiPathCard = (relation, items, selectedId) => {
    const type = MM_CPI_RELATION_TYPES[relation.type] || {
        label: relation.type || '관계', icon: '·', cls: 'unknown', state: '상태 미확인', stateCls: 'candidate',
    };
    const sources = mmCpiEndpointIds(relation, 'source');
    const targets = mmCpiEndpointIds(relation, 'target');
    const neutral = ['measurement_link', 'common_driver'].includes(relation.type);
    const mapping = relation.mapping_status && relation.mapping_status !== 'mapped'
        ? `<span class="mm-cpi-map-state">${finEsc(relation.mapping_status)}</span>` : '';
    return `
    <article class="mm-cpi-path mm-cpi-path-${type.cls}">
        <div class="mm-cpi-path-head">
            <span class="mm-cpi-type"><i aria-hidden="true">${type.icon}</i>${finEsc(type.label)}</span>
            <span class="mm-cpi-evidence mm-cpi-evidence-${type.stateCls}">${finEsc(type.state)}</span>
        </div>
        <div class="mm-cpi-flow" aria-label="${finEsc(type.label)} 관계 흐름">
            <div class="mm-cpi-node-group"><small>출발 항목</small>${sources.map((id) => mmCpiPathNode(id, items, selectedId)).join('')}</div>
            <span class="mm-cpi-arrow" aria-hidden="true">${neutral ? '—' : '→'}</span>
            <div class="mm-cpi-relation-hub"><strong>${type.icon}</strong><span>${finEsc(type.label)}</span><small>${finEsc(mmCpiLagText(relation.lag_months))}</small></div>
            <span class="mm-cpi-arrow" aria-hidden="true">${neutral ? '—' : '→'}</span>
            <div class="mm-cpi-node-group"><small>연결 항목</small>${targets.map((id) => mmCpiPathNode(id, items, selectedId)).join('')}</div>
        </div>
        <p class="mm-cpi-mechanism">${finEsc(relation.mechanism_ko || '')}</p>
        <details class="mm-cpi-validation">
            <summary>근거·검증 조건 ${mapping}</summary>
            ${relation.evidence_status ? `<p><b>현재 근거</b> ${finEsc(relation.evidence_status)}</p>` : ''}
            ${relation.validation_required ? `<p><b>추가 검증</b> ${finEsc(relation.validation_required)}</p>` : ''}
            ${relation.evidence_source ? `<p><b>근거 출처</b> ${finEsc(relation.evidence_source)}</p>` : ''}
        </details>
    </article>`;
};

const mmCpiPathPanel = (ind, movers) => {
    if (!mmIsCpiStructureIndicator(ind)) return '';
    const doc = mmCpiInlineStructure(ind) || MM_CPI_STRUCTURE;
    if (!doc) {
        if (MM_CPI_STRUCTURE_ERROR) return `<section class="mm-cpi-panel mm-cpi-panel-error">
            <p>${finEsc(MM_CPI_STRUCTURE_ERROR)}</p><span>항목 수치는 그대로 표시되며 관계 경로만 사용할 수 없습니다.</span>
        </section>`;
        return `<section class="mm-cpi-panel mm-cpi-panel-loading">CPI 관계 지도를 불러오는 중…<span class="mm-cpi-spinner"></span></section>`;
    }

    const items = mmCpiItemIndex(doc);
    const relationIndex = mmCpiRelationshipIndex(doc);
    const moverRows = [...(movers.up || []), ...(movers.down || [])];
    const requested = MM_CHART?.cpiItemId;
    const selected = moverRows.find((row) => row.id === requested)
        || moverRows.find((row) => (relationIndex.get(row.id) || []).length)
        || moverRows[0]
        || null;
    if (selected && MM_CHART) MM_CHART.cpiItemId = selected.id;
    if (!selected) return '<section class="mm-cpi-panel"><p class="fin-note">선택할 CPI 항목이 없습니다.</p></section>';

    const relations = mmCpiRelationsForItem(doc, selected.id);
    const policy = doc.relationship_policy || doc.mapping_policy || {};
    const configuredRule = String(policy.rule_ko || policy.rule || '');
    const policyText = /[가-힣]/.test(configuredRule) ? configuredRule
        : '표시된 관계는 인과관계·방향 신호·예측이 아닙니다. 시장 가설은 시점 보존 표본외 검증을 통과하기 전까지 후보 경로로만 읽습니다.';
    return `
    <section class="mm-cpi-panel" aria-live="polite">
        <div class="mm-cpi-panel-head">
            <div><span class="mm-cpi-kicker">선택 항목</span><h4>${finEsc(mmCpiItemLabel(selected.id, items, selected.label_ko))}</h4></div>
            <span class="mm-cpi-count">관계 ${relations.length}개</span>
        </div>
        <div class="mm-cpi-legend" aria-label="관계 상태 범례">
            <span class="mm-cpi-evidence mm-cpi-evidence-measured">측정상 연결</span>
            <span class="mm-cpi-evidence mm-cpi-evidence-candidate">검증 전 후보</span>
        </div>
        ${relations.length ? relations.map((relation) => mmCpiPathCard(relation, items, selected.id)).join('')
            : '<p class="mm-cpi-empty">이 항목에 직접 연결된 관계 정의가 없습니다. 상·하위 CPI 항목을 자동으로 인과 연결하지 않습니다.</p>'}
        <p class="mm-cpi-policy">${finEsc(policyText)}</p>
    </section>`;
};

// Which items moved most in the latest print. Ranked on each item's own MoM,
// not on its weighted contribution to the headline -- the published artifact
// carries no relative-importance weights, and calling an unweighted mover a
// "contribution" would overstate how much it moved the index.
const mmMoversView = (ind) => {
    const mv0 = ind.movers || {};
    const hasYoy = (mv0.yoy_up || []).length > 0;
    const basis = hasYoy && MM_CHART && MM_CHART.moverBasis === 'yoy' ? 'yoy' : 'mom';
    const mv = basis === 'yoy' ? { ...mv0, up: mv0.yoy_up || [], down: mv0.yoy_down || [] } : mv0;
    const doc = mmCpiInlineStructure(ind) || MM_CPI_STRUCTURE;
    const relationIndex = doc ? mmCpiRelationshipIndex(doc) : null;
    const moverRows = [...(mv.up || []), ...(mv.down || [])];
    if (doc && MM_CHART && mmIsCpiStructureIndicator(ind)
        && !moverRows.some((row) => row.id === MM_CHART.cpiItemId)) {
        MM_CHART.cpiItemId = moverRows.find((row) => (relationIndex.get(row.id) || []).length)?.id
            || moverRows[0]?.id
            || null;
    }
    const row = (r, dir) => {
        const interactive = mmIsCpiStructureIndicator(ind);
        const selected = MM_CHART?.cpiItemId === r.id;
        const relationCount = relationIndex ? (relationIndex.get(r.id) || []).length : null;
        const tag = interactive ? 'button' : 'div';
        return `
        <${tag} ${interactive ? 'type="button"' : ''} class="mm-mover mm-mover-${dir} ${selected ? 'is-selected' : ''}"
                ${interactive ? `data-mm-cpi-item="${finEsc(r.id)}" aria-pressed="${selected}"` : ''}>
            <span class="mm-mover-name">${finEsc(r.label_ko)}</span>
            ${basis === 'yoy'
                ? `<span class="mm-mover-mom">${r.yoy_pct >= 0 ? '+' : ''}${r.yoy_pct.toFixed(1)}%</span>
            <span class="mm-mover-yoy">전월비 ${r.mom_pct >= 0 ? '+' : ''}${r.mom_pct.toFixed(2)}%</span>`
                : `<span class="mm-mover-mom">${r.mom_pct >= 0 ? '+' : ''}${r.mom_pct.toFixed(2)}%</span>
            <span class="mm-mover-yoy">YoY ${r.yoy_pct === null ? '—' : `${r.yoy_pct >= 0 ? '+' : ''}${r.yoy_pct.toFixed(1)}%`}</span>`}
            ${interactive ? `<span class="mm-mover-path-count">${relationCount === null ? '경로 확인' : `경로 ${relationCount}`}</span>` : ''}
        </${tag}>`;
    };
    if (!(mv.up || []).length && !(mv.down || []).length) {
        return `<p class="fin-note">${finEsc('항목별 변동 자료가 없습니다.')}</p>`;
    }
    const n = Math.max((mv.up || []).length, (mv.down || []).length);
    return `
    ${hasYoy ? `<div class="pf-mode mm-mover-basis">
        <button type="button" class="pf-mode-btn ${basis === 'mom' ? 'on' : ''}" data-mm-mover-basis="mom">전월비 순</button>
        <button type="button" class="pf-mode-btn ${basis === 'yoy' ? 'on' : ''}" data-mm-mover-basis="yoy">전년비 순</button>
    </div>` : ''}
    <div class="mm-movers">
        <div class="mm-mover-col">
            <h4 class="mm-mover-head">가장 오른 항목 TOP${n}</h4>
            ${(mv.up || []).map((r) => row(r, 'up')).join('')}
        </div>
        <div class="mm-mover-col">
            <h4 class="mm-mover-head">가장 내린 항목 TOP${n}</h4>
            ${(mv.down || []).map((r) => row(r, 'down')).join('')}
        </div>
    </div>
    ${mmCpiPathPanel(ind, mv)}
    ${mmIsCpiStructureIndicator(ind) ? mmCpiInternalBlock(mv0.reference_period) + mmCpiFocusBlock(mv0.reference_period, ind) : ''}
    <p class="fin-note">${finEsc(mv.reference_period || '')} 발표 기준. ${finEsc(mv.note_ko || '')}${basis === 'yoy' ? ' (지금은 같은 항목을 전년 동월 대비로 정렬)' : ''}</p>`;
};

// US CPI contributions: which parts of the basket added how many percentage points, for any of the
// last 25 months. Three panels on one tab -- the months as stacked bars (click one to read it), the
// eight groups as one stacked bar, and the whole hierarchy as an expandable table (or every item flat).
const MM_CPI_GROUP_COLORS = ['#f59e0b', '#60a5fa', '#a78bfa', '#34d399', '#f472b6', '#22d3ee', '#fb7185', '#a3e635',
    '#fbbf24', '#818cf8', '#2dd4bf', '#e879f9'];

const mmCpiName = (n) => n.name_ko || n.name;

// 상승·하락 TOP5 from the contribution file: every leaf item (458 in Korea, the published US items),
// ranked by its own price change or by how many points it added to the index. A tiny-weight item can
// top the price list (fresh vegetables) without moving the index -- the contribution ranking is there
// for that, and each row shows both.
const mmCpiMoversView = (ind, mode) => {
    const meta = ind.cpi_contrib || {};
    const file = meta.file || 'public/data/us_cpi_contrib_v1.json';
    const doc = MM_CPI_CONTRIB[file];
    if (!doc) { mmCpiContribFetch(file); return '<p class="fin-note">품목 데이터를 불러오는 중입니다…</p>'; }
    if (doc.error) return `<p class="fin-note">${finEsc(doc.error)}</p>`;
    const basket = (doc.baskets || {})[meta.basket] || {};
    const months = (doc.months || []).filter((m) => basket[m] && basket[m][mode]);
    if (!months.length) return '<p class="fin-note">이 달의 품목 자료가 없습니다.</p>';
    const month = months.includes(MM_CHART.cpiMonth) ? MM_CHART.cpiMonth : months[months.length - 1];
    const nodes = doc.nodes || [];
    const hasKids = new Set(nodes.map((n) => n.parent).filter((v) => v !== null && v !== undefined));
    const top = (k) => { let x = k; while (nodes[x] && nodes[x].parent !== null && nodes[x].parent !== 0) x = nodes[x].parent; return x; };
    const rows = basket[month][mode].rows || {};
    const items = Object.entries(rows).map(([k, r]) => ({ k: Number(k), pct: r[0], pp: r[1], w: r[2] }))
        .filter((x) => !hasKids.has(x.k) && Number.isFinite(x.pct) && x.w > 0);
    const rank = MM_CHART.cpiRank === 'pp' ? 'pp' : 'pct';
    const key = (x) => (rank === 'pp' ? x.pp : x.pct);
    const sorted = items.slice().sort((a, b) => key(b) - key(a));
    const N = 5;
    const up = sorted.slice(0, N).filter((x) => key(x) > 0);
    const down = sorted.slice(-N).reverse().filter((x) => key(x) < 0);
    const modeKo = mode === 'mom' ? '전월비' : '전년비';
    const sg = (v, d) => `${v > 0 ? '+' : ''}${v.toFixed(d)}`;
    const name = (k) => nodes[k].name_ko || nodes[k].name;
    const row = (x, dir) => `
        <div class="mm-mover mm-mover-${dir}" title="${finEsc(nodes[x.k].name || '')}">
            <span class="mm-mover-name">${finEsc(name(x.k))}<span class="mm-mover-group"> · ${finEsc(name(top(x.k)))}</span></span>
            <span class="mm-mover-mom">${rank === 'pp' ? `${sg(x.pp, 3)}%p` : `${sg(x.pct, 1)}%`}</span>
            <span class="mm-mover-yoy">${rank === 'pp' ? `${modeKo} ${sg(x.pct, 1)}%` : `기여 ${sg(x.pp, 3)}%p`} · 가중치 ${x.w.toFixed(2)}%</span>
        </div>`;
    return `
    <div class="pf-mode mm-mover-basis">
        <button type="button" class="pf-mode-btn ${rank === 'pct' ? 'on' : ''}" data-mm-cpi-rank="pct">${modeKo} 상승률 순</button>
        <button type="button" class="pf-mode-btn ${rank === 'pp' ? 'on' : ''}" data-mm-cpi-rank="pp">기여도 순</button>
    </div>
    <div class="mm-movers">
        <div class="mm-mover-col"><h4 class="mm-mover-head">가장 오른 품목 TOP${N}</h4>${up.map((x) => row(x, 'up')).join('') || '<p class="fin-note">없음</p>'}</div>
        <div class="mm-mover-col"><h4 class="mm-mover-head">가장 내린 품목 TOP${N}</h4>${down.map((x) => row(x, 'down')).join('') || '<p class="fin-note">없음</p>'}</div>
    </div>
    <p class="fin-note">${finEsc(month)} · ${modeKo} · 세부 품목 ${items.length}개 중 순위${meta.basket === 'core' ? ' (근원 바스켓)' : ''}.
        상승률 순은 가중치가 아주 작은 품목도 위로 올라올 수 있어, 지수를 실제로 얼마나 움직였는지는 '기여도 순'으로 보세요.
        위 '${finEsc(modeKo)}' 버튼과 기여도 탭에서 고른 달을 따릅니다.</p>
    ${mmIsCpiStructureIndicator(ind) ? mmCpiLatestBlocks(ind, String(month).slice(0, 7)) : ''}`;
};

// The internal check and the monthly basket describe the card's latest published CPI month. The ranking
// above can sit on an earlier month (YoY for 2026-10 does not exist: BLS published no 2025-10 CPI, so the
// view opens on 2026-09), which hid both blocks until the reader switched to MoM and stepped forward.
// Follow the ranking's month when the files cover it, otherwise fall back to the card's own month.
const mmCpiLatestBlocks = (ind, month) => {
    const own = (ind.movers || {}).reference_period || '';
    const blocks = (ref) => mmCpiInternalBlock(ref) + mmCpiFocusBlock(ref, ind);
    const here = blocks(month);
    if (here || !own || own === month) return here;
    const latest = blocks(own);
    return latest ? `<p class="fin-note">아래 내부 점검·감시 바구니는 최신 발표월 ${finEsc(own)} 기준입니다 (위 순위는 ${finEsc(month)}).</p>${latest}` : '';
};

const mmCpiContribView = (ind, mode) => {
    const meta = ind.cpi_contrib || {};
    const file = meta.file || 'public/data/us_cpi_contrib_v1.json';
    const doc = MM_CPI_CONTRIB[file];
    if (!doc) {
        mmCpiContribFetch(file);
        return '<p class="fin-note">기여도 데이터를 불러오는 중입니다…</p>';
    }
    if (doc.error) return `<p class="fin-note">${finEsc(doc.error)}</p>`;
    // Node numbers belong to one file: opening the other country's card starts collapsed.
    if (MM_CHART.cpiFile !== file) { MM_CHART.cpiFile = file; MM_CHART.cpiOpen = new Set(); }
    const basket = (doc.baskets || {})[meta.basket] || {};
    const months = (doc.months || []).filter((m) => basket[m] && basket[m][mode]);
    if (!months.length) return '<p class="fin-note">이 달의 기여도 자료가 없습니다.</p>';
    const month = months.includes(MM_CHART.cpiMonth) ? MM_CHART.cpiMonth : months[months.length - 1];
    MM_CHART.cpiMonth = month;
    const nodes = doc.nodes || [];
    const kids = nodes.map(() => []);
    nodes.forEach((n, k) => { if (n.parent !== null && n.parent !== undefined) kids[n.parent].push(k); });
    const isCore = meta.basket === 'core';
    const groups = kids[0].filter((k) => !isCore || nodes[k].core);
    const color = new Map(groups.map((k, i) => [k, MM_CPI_GROUP_COLORS[i % MM_CPI_GROUP_COLORS.length]]));
    const rowsOf = (m) => ((basket[m] || {})[mode] || {}).rows || {};
    const cur = basket[month][mode];
    const rows = rowsOf(month);
    const pp = (v, d = 2) => {
        if (!Number.isFinite(v)) return '—';
        const t = (Math.abs(v) < 0.5 * 10 ** -d ? 0 : v).toFixed(d);      // no "-0.00"
        return `${v > 0 && Number(t) !== 0 ? '+' : ''}${t}`;
    };
    const modeKo = mode === 'mom' ? '전월비' : '전년비';

    // Months: stacked bars of the top-level groups (8 US, 12 Korea), positives up and negatives down.
    const W = 640, H = 170, pad = 22;
    let hi = 0, lo = 0;
    months.forEach((m) => {
        const r = rowsOf(m);
        let up = 0, dn = 0;
        groups.forEach((k) => { const c = (r[k] || [])[1] || 0; if (c > 0) up += c; else dn += c; });
        hi = Math.max(hi, up); lo = Math.min(lo, dn);
    });
    const span = (hi - lo) || 1;
    const y = (v) => pad + (hi - v) / span * (H - 2 * pad);
    const bw = (W - 20) / months.length;
    const bars = months.map((m, i) => {
        const r = rowsOf(m);
        let up = 0, dn = 0;
        const x = 10 + i * bw;
        const segs = groups.map((k) => {
            const c = (r[k] || [])[1] || 0;
            if (!c) return '';
            const from = c > 0 ? up : dn;
            const to = from + c;
            if (c > 0) up = to; else dn = to;
            const y1 = y(Math.max(from, to)), y2 = y(Math.min(from, to));
            return `<rect x="${(x + 1).toFixed(1)}" y="${y1.toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${Math.max(0.5, y2 - y1).toFixed(1)}" fill="${color.get(k)}"/>`;
        }).join('');
        const pub = (basket[m][mode] || {}).published_pct;
        const sel = m === month;
        return `<g class="mm-cpi-month${sel ? ' on' : ''}" data-mm-cpi-month="${m}" style="cursor:pointer">
            <rect x="${x.toFixed(1)}" y="0" width="${bw.toFixed(1)}" height="${H}" fill="${sel ? 'rgba(148,163,184,0.18)' : 'transparent'}"/>
            ${segs}
            ${Number.isFinite(pub) ? `<circle cx="${(x + bw / 2).toFixed(1)}" cy="${y(pub).toFixed(1)}" r="2.4" fill="#e2e8f0"/>` : ''}
            ${(i % 3 === 0 || sel) ? `<text x="${(x + bw / 2).toFixed(1)}" y="${H - 4}" text-anchor="middle" font-size="9" fill="${sel ? '#e2e8f0' : '#64748b'}">${m.slice(2).replace('-', '.')}</text>` : ''}
            <title>${m} 공표 ${pp(pub)}%</title>
        </g>`;
    }).join('');
    const monthsSvg = `<svg viewBox="0 0 ${W} ${H}" class="mm-cpi-months" role="img" aria-label="월별 기여도">
        <line x1="10" x2="${W - 10}" y1="${y(0).toFixed(1)}" y2="${y(0).toFixed(1)}" stroke="#475569" stroke-width="0.6"/>
        ${bars}</svg>`;

    // This month: the groups as one stacked bar (shares of the positive and negative sides).
    const g = groups.map((k) => ({ k, c: (rows[k] || [])[1] || 0 })).sort((a, b) => b.c - a.c);
    const pos = g.filter((x) => x.c > 0).reduce((a, x) => a + x.c, 0);
    const neg = -g.filter((x) => x.c < 0).reduce((a, x) => a + x.c, 0);
    const tot = pos + neg || 1;
    const strip = `<div class="mm-cpi-strip">${g.filter((x) => x.c).map((x) => `<span style="width:${(Math.abs(x.c) / tot * 100).toFixed(2)}%;background:${color.get(x.k)};${x.c < 0 ? 'opacity:0.45;' : ''}" title="${finEsc(mmCpiName(nodes[x.k]))} ${pp(x.c)}%p"></span>`).join('')}</div>
        <div class="mm-cpi-legend">${g.map((x) => `<span><i style="background:${color.get(x.k)}"></i>${finEsc(mmCpiName(nodes[x.k]))} <b>${pp(x.c)}</b></span>`).join('')}</div>`;

    // Hierarchy (expandable) or every item flat.
    const open = MM_CHART.cpiOpen || (MM_CHART.cpiOpen = new Set());
    const flat = MM_CHART.cpiFlat === true;
    const maxAbs = Math.max(...Object.values(rows).map((r) => Math.abs(r[1] || 0)), 0.0001);
    const line = (k, depth) => {
        const r = rows[k];
        if (!r) return '';
        const has = kids[k].some((c) => rows[c]);
        const isOpen = open.has(k);
        const c = r[1] || 0;
        const w = Math.abs(c) / maxAbs * 100;
        return `<tr class="mm-cpi-row lv${Math.min(depth, 4)}">
            <td class="co-label" style="padding-left:${6 + depth * 14}px">
                ${has && !flat ? `<button type="button" class="mm-cpi-tog" data-mm-cpi-node="${k}">${isOpen ? '▾' : '▸'}</button>` : '<span class="mm-cpi-tog-sp"></span>'}
                ${finEsc(mmCpiName(nodes[k]))}</td>
            <td>${Number.isFinite(r[2]) ? r[2].toFixed(2) : '—'}%</td>
            <td>${Number.isFinite(r[0]) ? `${pp(r[0])}%` : '<small>상위 따름</small>'}</td>
            <td>${pp(c, 3)}</td>
            <td class="mm-cpi-barcell"><span class="mm-cpi-bar ${c < 0 ? 'neg' : ''}" style="width:${w.toFixed(1)}%"></span></td>
        </tr>`;
    };
    const walk = (k, depth) => {
        const ch = kids[k].filter((c) => rows[c]).sort((a, b) => (rows[b][1] || 0) - (rows[a][1] || 0));
        return ch.map((c) => line(c, depth) + (open.has(c) ? walk(c, depth + 1) : '')).join('');
    };
    const leafIds = Object.keys(rows).map(Number).filter((k) => !kids[k].some((c) => rows[c]));
    const body = flat
        ? leafIds.sort((a, b) => (rows[b][1] || 0) - (rows[a][1] || 0)).map((k) => line(k, 0)).join('')
        : walk(0, 0);
    const i = months.indexOf(month);
    return `
        <div class="mm-cpi-head">
            <button type="button" class="pf-mode-btn" data-mm-cpi-month="${months[Math.max(0, i - 1)]}" ${i === 0 ? 'disabled' : ''}>◀</button>
            <b>${month}</b> ${modeKo}
            <button type="button" class="pf-mode-btn" data-mm-cpi-month="${months[Math.min(months.length - 1, i + 1)]}" ${i === months.length - 1 ? 'disabled' : ''}>▶</button>
            <span class="mm-cpi-sum">공표 <b>${pp(cur.published_pct)}%</b> · 항목 합계 ${pp(cur.sum_pp)}%p · 잔차 ${pp(cur.residual_pp)}%p</span>
        </div>
        <p class="mm-view-title">월별 기여도 (막대 = ${groups.length}개 대분류, 점 = 공표치 · 막대를 누르면 그 달로)</p>
        ${monthsSvg}
        <p class="mm-view-title">${month} 대분류 기여도 (%p)</p>
        ${strip}
        <div class="mm-cpi-tools">
            <button type="button" class="pf-mode-btn ${flat ? '' : 'on'}" data-mm-cpi-flat="0">계층</button>
            <button type="button" class="pf-mode-btn ${flat ? 'on' : ''}" data-mm-cpi-flat="1">세부 품목 전체 (${leafIds.length}개)</button>
            ${flat ? '' : `<button type="button" class="pf-mode-btn" data-mm-cpi-expand="all">모두 펼치기</button>
            <button type="button" class="pf-mode-btn" data-mm-cpi-expand="none">접기</button>`}
        </div>
        <div class="co-table-wrap mm-table"><table class="co-table mm-cpi-table">
            <thead><tr><th>항목</th><th>가중치</th><th>${modeKo}</th><th>기여도(%p)</th><th></th></tr></thead>
            <tbody>${body}</tbody></table></div>
        <p class="fin-note">${finEsc(doc.method_ko || '')}${isCore ? ` ${finEsc(doc.core_note_ko || '근원은 식품·가정용 에너지·자동차 연료를 뺀 품목을 근원 지수 안의 비중으로 다시 나눈 값입니다.')}` : ''} ${finEsc(doc.weights_note_ko || `가중치는 BLS 상대중요도(${doc.weights_december || ''}년 12월 기준까지). 출처: BLS.`)}</p>`;
};

// US Treasury coupon auctions: each tenor's newest result next to the change
// from that tenor's previous auction. Shares are of the competitive amount
// awarded (dealer takedown convention); no tail -- WI yields are licensed.
// good: which direction reads as stronger demand ('up' / 'down'); none for
// yields, where a move says more about the market than about the auction.
const mmSigned = (v, digits, unit, good) => {
    if (!Number.isFinite(v)) return '';
    const cls = !good || v === 0 ? 'mm-flat' : ((v > 0) === (good === 'up') ? 'mm-up' : 'mm-down');
    return `<span class="${cls}">${v > 0 ? '+' : ''}${mmFmt(v, digits)}${unit}</span>`;
};

const mmAuctionsView = (ind) => {
    const a = ind.auctions || {};
    const tenor = (t) => t.replace('y', '년');
    const rowHtml = (r, withDelta) => `
        <tr>
            <td class="co-label">${finEsc(tenor(r.tenor))}${r.reopening ? ' <small>재발행</small>' : ''}</td>
            <td>${finEsc(r.date)}</td>
            <td>${mmFmt(r.offering_bn, 0)}B</td>
            <td>${mmFmt(r.high_yield, 3)}%${withDelta ? `<br><small>${mmSigned(r.d_yield_bp, 1, 'bp')}</small>` : ''}</td>
            <td>${mmFmt(r.bid_to_cover, 2)}배${withDelta ? `<br><small>${mmSigned(r.d_bid_to_cover, 2, '', 'up')}</small>` : ''}</td>
            <td>${mmFmt(r.pd_pct, 1)}%${withDelta ? `<br><small>${mmSigned(r.d_pd_pp, 1, '%p', 'down')}</small>` : ''}</td>
            <td>${mmFmt(r.direct_pct, 1)}%</td>
            <td>${mmFmt(r.indirect_pct, 1)}%${withDelta ? `<br><small>${mmSigned(r.d_indirect_pp, 1, '%p', 'up')}</small>` : ''}</td>
        </tr>`;
    const head = `<thead><tr><th>만기</th><th>입찰일</th><th>발행액</th><th>낙찰금리</th><th>응찰률</th><th>딜러</th><th>직접</th><th>간접</th></tr></thead>`;
    return `
        <p class="mm-view-title">만기별 최근 입찰 (아래 작은 숫자는 같은 만기 직전 입찰 대비)</p>
        <div class="co-table-wrap mm-table"><table class="co-table">${head}
            <tbody>${(a.latest_by_tenor || []).map((r) => rowHtml(r, true)).join('')}</tbody></table></div>
        <p class="mm-view-title">최근 입찰 15건</p>
        <div class="co-table-wrap mm-table"><table class="co-table">${head}
            <tbody>${(a.recent || []).map((r) => rowHtml(r, false)).join('')}</tbody></table></div>
        <p class="fin-note">${finEsc(a.basis_ko || '')} 딜러 비율이 낮고 간접 비율이 높을수록 수요가 강했다는 뜻입니다. 출처: TreasuryDirect.</p>`;
};

const mmBuybacksView = (ind) => {
    const rows = (ind.buybacks || {}).rows || [];
    return `
        <div class="co-table-wrap mm-table"><table class="co-table">
            <thead><tr><th>날짜</th><th>목적</th><th>대상</th><th>매입 신청</th><th>한도</th><th>매입</th><th>신청/한도</th></tr></thead>
            <tbody>${rows.map((r) => `
                <tr>
                    <td class="co-label">${finEsc(r.date)}</td>
                    <td>${finEsc(r.type_ko || '')}</td>
                    <td>${finEsc(`${r.security_type_ko || ''} ${r.bucket_ko || ''}`)}</td>
                    <td>${mmFmt(r.offered_bn, 1)}B</td>
                    <td>${mmFmt(r.max_bn, 1)}B</td>
                    <td>${mmFmt(r.accepted_bn, 1)}B</td>
                    <td>${Number.isFinite(r.offered_to_max) ? `${mmFmt(r.offered_to_max, 1)}배` : '—'}</td>
                </tr>`).join('')}</tbody></table></div>
        <p class="fin-note">재무부가 시장에서 기존 국채를 되사는 입찰입니다. 신청/한도가 높을수록 팔고 싶은 물량이 많았다는 뜻입니다. 출처: Fiscal Data.</p>`;
};

// 장기물 수요: offers against the maximum in every 10~20y / 20~30y nominal buyback, one dot per
// operation. The background is shaded by the per-operation maximum in force (Treasury raised it from
// $2B to $6B for 2026-09-09 .. 11-04), so a regime change reads without a hand-drawn annotation.
const MM_BB_COLORS = { '10Y to 20Y': '#38bdf8', '20Y to 30Y': '#f59e0b' };
const mmBuybackDemandView = (ind) => {
    const le = (ind.buybacks || {}).long_end || {};
    const series = Object.entries(le).filter(([, v]) => (v.points || []).length);
    const all = series.flatMap(([, v]) => v.points);
    if (all.length < 2) return '<p class="fin-note">장기물 바이백 기록이 없습니다.</p>';
    const t = (d) => Date.parse(`${d}T00:00:00Z`);
    const t0 = Math.min(...all.map((p) => t(p.date))), t1 = Math.max(...all.map((p) => t(p.date)));
    const hi = Math.max(...all.map((p) => p.offered_to_max), 2) * 1.08;
    const sx = (d) => MM_L + ((t(d) - t0) / Math.max(t1 - t0, 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - v / hi) * (MM_H - MM_T - MM_B);
    // Regimes of the maximum in force, across both buckets in date order.
    const byDate = [...all].sort((a, b) => a.date.localeCompare(b.date));
    const regimes = [];
    byDate.forEach((p) => {
        const r = regimes[regimes.length - 1];
        if (r && r.max === p.max_bn) r.to = p.date;
        else regimes.push({ max: p.max_bn, from: p.date, to: p.date });
    });
    const maxes = [...new Set(regimes.map((r) => r.max))].sort((a, b) => a - b);
    const shade = (m) => (maxes.length > 1 ? 0.05 + 0.13 * (maxes.indexOf(m) / (maxes.length - 1)) : 0.06);
    const bands = regimes.map((r, i) => {
        const x0 = i === 0 ? MM_L : (sx(regimes[i - 1].to) + sx(r.from)) / 2;
        const x1 = i === regimes.length - 1 ? MM_W - MM_R : (sx(r.to) + sx(regimes[i + 1].from)) / 2;
        return `<rect x="${x0.toFixed(1)}" y="${MM_T}" width="${Math.max(x1 - x0, 1).toFixed(1)}" height="${MM_H - MM_T - MM_B}"
            fill="#a78bfa" fill-opacity="${shade(r.max).toFixed(2)}"><title>회당 한도 $${mmFmt(r.max, 1)}B · ${finEsc(r.from)} ~ ${finEsc(r.to)}</title></rect>
            ${x1 - x0 > 60 ? `<text x="${((x0 + x1) / 2).toFixed(1)}" y="${MM_T + 12}" class="mm-tick" text-anchor="middle">한도 $${mmFmt(r.max, 1)}B</text>` : ''}`;
    }).join('');
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((k) => hi * k);
    const years = [];
    for (let y = new Date(t0).getUTCFullYear() + 1; y <= new Date(t1).getUTCFullYear(); y++) years.push(`${y}-01-01`);
    const lines = series.map(([b, v]) => {
        const c = MM_BB_COLORS[b] || '#94a3b8';
        const pts = v.points;
        const d = pts.map((p, i) => `${i ? 'L' : 'M'}${sx(p.date).toFixed(1)},${sy(p.offered_to_max).toFixed(1)}`).join('');
        return `<path d="${d}" fill="none" stroke="${c}" stroke-width="1.4" stroke-opacity="0.55"/>
            ${pts.map((p) => `<circle cx="${sx(p.date).toFixed(1)}" cy="${sy(p.offered_to_max).toFixed(1)}" r="3.2" fill="${c}">
                <title>${finEsc(p.date)} ${finEsc(v.bucket_ko)} · 신청 $${mmFmt(p.offered_bn, 1)}B / 한도 $${mmFmt(p.max_bn, 1)}B = ${mmFmt(p.offered_to_max, 2)}배 · 매입 $${mmFmt(p.accepted_bn, 2)}B</title></circle>`).join('')}`;
    }).join('');
    const recent = [...all].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 6);
    const bucketOf = (p) => series.find(([, v]) => v.points.includes(p));
    return `
        <div class="mm-chart-box">
            <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="장기물 바이백 신청/한도 배수">
                ${bands}
                ${ticks.map((v) => `
                    <line x1="${MM_L}" y1="${sy(v).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(v).toFixed(1)}" class="mm-grid"/>
                    <text x="${MM_L - 7}" y="${(sy(v) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(v, 0)}배</text>`).join('')}
                <line x1="${MM_L}" y1="${sy(1).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(1).toFixed(1)}" class="mm-threshold"/>
                <text x="${MM_L + 6}" y="${(sy(1) - 5).toFixed(1)}" class="mm-threshold-tag" text-anchor="start">1배 = 신청이 한도와 같음</text>
                ${lines}
                ${years.map((y) => `<text x="${sx(y).toFixed(1)}" y="${MM_H - 8}" class="mm-tick" text-anchor="middle">${y.slice(0, 4)}</text>`).join('')}
            </svg>
            <p class="mm-legend-note">${series.map(([b, v]) => `<i class="mm-bb-dot" style="background:${MM_BB_COLORS[b] || '#94a3b8'}"></i>${finEsc(v.bucket_ko)}`).join(' ')}
                <i class="mm-bb-band"></i>배경 진하기 = 회당 최대 매입 한도</p>
        </div>
        <div class="co-table-wrap mm-table"><table class="co-table">
            <thead><tr><th>날짜</th><th>만기</th><th>매도 신청</th><th>한도</th><th>매입</th><th>신청/한도</th></tr></thead>
            <tbody>${recent.map((p) => `<tr><td class="co-label">${finEsc(p.date)}</td><td>${finEsc((bucketOf(p) || [, {}])[1].bucket_ko || '')}</td>
                <td>${mmFmt(p.offered_bn, 1)}B</td><td>${mmFmt(p.max_bn, 1)}B</td><td>${mmFmt(p.accepted_bn, 2)}B</td>
                <td>${mmFmt(p.offered_to_max, 2)}배</td></tr>`).join('')}</tbody></table></div>
        <p class="fin-note">재무부가 장기 비지표물을 되사는 유동성 지원 바이백에서, 시장이 팔겠다고 낸 물량을 회당 최대 매입 한도로 나눈 값입니다.
            1배 아래면 한도만큼 팔 사람이 없었다는 뜻입니다. 출처: Fiscal Data buybacks_operations.</p>`;
};

// 툴키트 반응: the 30-year yield with each official debt-management action (refunding statement,
// buyback change) marked, and how far the yield moved 1, 5 and 20 trading days after it. A record of
// what happened next, not a claim that the action caused it.
const MM_TK_COLORS = { refunding: '#a78bfa', buyback: '#f59e0b' };
const mmToolkitView = (ind) => {
    const tk = ind.toolkit || {};
    const dates = (tk.series || {}).dates || [], vals = (tk.series || {}).values || [];
    const n = dates.length;
    if (n < 2) return '<p class="fin-note">30년물 금리 시계열이 없습니다.</p>';
    let lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = (hi - lo) * 0.1 || 0.1; lo -= pad; hi += pad;
    const sx = (i) => MM_L + (i / (n - 1)) * (MM_W - MM_L - MM_R);
    const sy = (v) => MM_T + (1 - (v - lo) / (hi - lo)) * (MM_H - MM_T - MM_B);
    const line = vals.map((v, i) => `${i ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join('');
    // 10-year term premium on its own right-hand axis: the thing the toolkit is aimed at.
    const tpv = ((tk.term_premium || {}).values || []);
    const tpOk = tpv.filter(Number.isFinite);
    let tpLine = '', tpTicks = '';
    if (tpOk.length > 1) {
        let tlo = Math.min(...tpOk), thi = Math.max(...tpOk);
        const tpad = (thi - tlo) * 0.1 || 0.1; tlo -= tpad; thi += tpad;
        const ty = (v) => MM_T + (1 - (v - tlo) / (thi - tlo)) * (MM_H - MM_T - MM_B);
        let pen = false;
        tpLine = tpv.map((v, i) => { if (!Number.isFinite(v)) { pen = false; return ''; } const c = `${pen ? 'L' : 'M'}${sx(i).toFixed(1)},${ty(v).toFixed(1)}`; pen = true; return c; }).join('');
        tpTicks = [0, 0.5, 1].map((t) => tlo + (thi - tlo) * t).map((v) =>
            `<text x="${MM_W - MM_R - 2}" y="${(ty(v) - 3).toFixed(1)}" class="mm-tick mm-tk-tp-tick" text-anchor="end">TP ${mmFmt(v, 2)}%</text>`).join('');
    }
    const ev = (tk.events || []).map((e, k) => ({ ...e, k: k + 1, i: dates.indexOf(e.on) })).filter((e) => e.i >= 0);
    const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => lo + (hi - lo) * t);
    const xAt = [0, Math.floor((n - 1) / 2), n - 1];
    const bp = (v) => (Number.isFinite(v) ? `<span class="${v > 0 ? 'fin-up' : v < 0 ? 'fin-down' : ''}">${v > 0 ? '+' : ''}${v}bp</span>` : '—');
    return `
        <div class="mm-chart-box">
            <svg class="mm-chart" viewBox="0 0 ${MM_W} ${MM_H}" preserveAspectRatio="none" role="img" aria-label="30년물 금리와 재무부 조치">
                ${ticks.map((t) => `
                    <line x1="${MM_L}" y1="${sy(t).toFixed(1)}" x2="${MM_W - MM_R}" y2="${sy(t).toFixed(1)}" class="mm-grid"/>
                    <text x="${MM_L - 7}" y="${(sy(t) + 3.5).toFixed(1)}" class="mm-tick" text-anchor="end">${mmFmt(t, 2)}%</text>`).join('')}
                ${ev.map((e) => `
                    <line x1="${sx(e.i).toFixed(1)}" y1="${MM_T}" x2="${sx(e.i).toFixed(1)}" y2="${MM_H - MM_B}" stroke="${MM_TK_COLORS[e.kind] || '#94a3b8'}" stroke-dasharray="3 3" stroke-width="1.2"/>
                    <circle cx="${sx(e.i).toFixed(1)}" cy="${MM_T + 8}" r="7" fill="${MM_TK_COLORS[e.kind] || '#94a3b8'}"><title>${finEsc(`${e.on} ${e.title}`)}</title></circle>
                    <text x="${sx(e.i).toFixed(1)}" y="${MM_T + 11.5}" class="mm-tk-num" text-anchor="middle">${e.k}</text>`).join('')}
                <path d="${line}" class="mm-line"/>
                ${tpLine ? `<path d="${tpLine}" class="mm-tk-tp"/>${tpTicks}` : ''}
                ${vals.map((v, i) => `<circle cx="${sx(i).toFixed(1)}" cy="${sy(v).toFixed(1)}" r="5" fill="transparent"><title>${finEsc(dates[i])} ${mmFmt(v, 2)}%</title></circle>`).join('')}
                ${xAt.map((i) => `<text x="${sx(i).toFixed(1)}" y="${MM_H - 8}" class="mm-tick" text-anchor="${i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}">${finEsc(dates[i])}</text>`).join('')}
            </svg>
            <p class="mm-legend-note"><i class="mm-bb-dot" style="background:#38bdf8"></i>30년물 금리(왼쪽 축)
                ${tpLine ? '<i class="mm-tk-tp-key"></i>10년 기간 프리미엄(오른쪽 축)' : ''}
                <i class="mm-bb-dot" style="background:${MM_TK_COLORS.refunding}"></i>분기 발행계획
                <i class="mm-bb-dot" style="background:${MM_TK_COLORS.buyback}"></i>바이백 조치</p>
        </div>
        <div class="co-table-wrap mm-table"><table class="co-table">
            <thead><tr><th>#</th><th>날짜</th><th>조치</th><th>30Y 5일</th><th>30Y 20일</th>${tpLine ? '<th>TP 5일</th><th>TP 20일</th>' : ''}</tr></thead>
            <tbody>${ev.map((e) => `<tr><td>${e.k}</td><td class="co-label" title="${finEsc(`직전 30년물 ${mmFmt(e.before_pct, 2)}% · 1일 ${Number.isFinite(e.d1_bp) ? e.d1_bp : '—'}bp`)}">${finEsc(e.on)}</td>
                <td class="mm-tk-title"><a href="${finEsc(e.url)}" target="_blank" rel="noopener noreferrer">${finEsc(e.title)}</a></td>
                <td>${bp(e.d5_bp)}</td><td>${bp(e.d20_bp)}</td>${tpLine ? `<td>${bp(e.tp_d5_bp)}</td><td>${bp(e.tp_d20_bp)}</td>` : ''}</tr>`).join('')}</tbody></table></div>
        <p class="fin-note">재무부의 국채 관리 조치(공식 발표·집행일)와 그 뒤 30년물 금리 변화(조치 직전 종가 대비, 거래일 기준)입니다.
            조치가 금리를 움직였다는 인과 추정이 아니라 그다음에 일어난 일의 기록입니다. 금리: ${finEsc(tk.source || 'FRED DGS30')}.
            ${tpLine ? `TP = 10년 기간 프리미엄(장기 보유에 요구하는 추가 금리, ${finEsc((tk.term_premium || {}).source || '')}) -- 재무부 툴키트가 겨누는 대상입니다.` : ''}</p>`;
};

// 발행계획 문구 변화: the latest quarterly refunding policy statement against the previous one, section by
// section, as a word-level redline (same renderer as the FOMC statement). Month names and years are left out
// of the word counts -- every statement moves its quarter forward.
const mmRefundingDiffView = (ind) => {
    const r = ind.refunding_diff;
    if (!r || !(r.sections || []).length) return '<p class="fin-note">비교할 두 분기 성명이 아직 없습니다.</p>';
    return `
        <p class="mm-view-title">${finEsc(r.previous.date)} → ${finEsc(r.current.date)} 분기 발행계획 성명 · 바뀐 단어 ${Number(r.changed_word_count || 0)}개(월·연도 제외)</p>
        ${r.sections.map((sec) => `
            <div class="mm-quality-card mm-quality-wide mm-rf-sec">
                <span class="mm-quality-label">${finEsc(sec.header_ko)}${sec.new_section ? ' · 새 섹션' : sec.dropped_section ? ' · 빠진 섹션' : ''}</span>
                <strong>${Number(sec.changed_word_count || 0)}단어 변경</strong>
                <p class="mm-quality-redline">${mmRedline(sec.segments || [])}</p>
            </div>`).join('')}
        <p class="fin-note">취소선은 직전 성명에만 있던 표현, 강조는 이번에 새로 들어간 표현입니다. 첫 문단(이번 분기 입찰 금액·날짜)과
            입찰 규모 표는 매 분기 바뀌므로 뺐습니다. 원문: <a class="mm-quality-link" href="${finEsc(r.current.url)}" target="_blank" rel="noopener noreferrer">이번 ↗</a> ·
            <a class="mm-quality-link" href="${finEsc(r.previous.url)}" target="_blank" rel="noopener noreferrer">직전 ↗</a></p>`;
};

// The WAM card's side rail: Treasury's debt-management releases as they come (refunding, buybacks,
// issuance, and speeches or statements whose text is about debt management), newest first.
const MM_TK_KIND_COLOR = { refunding: '#a78bfa', buyback: '#f59e0b', issuance: '#38bdf8', speech: '#f472b6', policy: '#94a3b8' };
const mmToolkitRail = (ind) => {
    const items = ind.toolkit_feed || [];
    if (!items.length) return mmNewsRail(ind);
    return `
    <aside class="mm-news mm-bb-rail">
        <p class="mm-news-head">재무부 툴키트 피드</p>
        ${items.map((it) => `
            <a class="mm-news-item" href="${finEsc(it.url)}" target="_blank" rel="noopener noreferrer">
                <span class="mm-news-title"><i class="mm-tk-kind" style="background:${MM_TK_KIND_COLOR[it.kind] || '#94a3b8'}">${finEsc(it.kind_ko || it.kind)}</i>${finEsc(it.title)}</span>
                <span class="mm-news-meta">${finEsc(it.date)}${(it.terms || []).length ? ` · ${finEsc(it.terms.slice(0, 4).join(', '))}` : ''}</span>
            </a>`).join('')}
        <p class="mm-news-foot">재무부 보도자료(GovDelivery 공식 RSS·보도자료 목록)를 매일 모읍니다. 발언·성명은 본문에 국채 관리 용어가 둘 이상일 때만.</p>
    </aside>`;
};

// 매입 종목: which securities Treasury actually bought back -- totals by maturity year since the program
// began (liquidity support vs cash management), and the latest purchases with their prices.
const mmBuybackSecsView = (ind) => {
    const s = (ind.buybacks || {}).securities;
    if (!s || !(s.recent || []).length) return '<p class="fin-note">종목별 매입 내역이 없습니다.</p>';
    const ys = s.by_maturity_year || [];
    const hi = Math.max(...ys.map((y) => y.par_bn), 1e-9);
    return `
        <p class="mm-view-title">${finEsc(s.since)} 이후 누적 매입 $${mmFmt(s.total_bn, 0)}B · 평균 매입가 ${mmFmt(s.avg_price, 1)} (액면 100 기준)</p>
        <div class="mm-bb-years">${ys.map((y) => `
            <div class="mm-bb-ycol" title="${finEsc(`${y.year}년 만기: 합계 $${mmFmt(y.par_bn, 2)}B · 유동성 지원 $${mmFmt(y.liquidity_bn, 2)}B`)}">
                <span class="mm-bb-ybar"><i class="liq" style="height:${(y.liquidity_bn / hi * 100).toFixed(1)}%"></i><i class="cash" style="height:${((y.par_bn - y.liquidity_bn) / hi * 100).toFixed(1)}%"></i></span>
                <span class="mm-bb-ylab">${finEsc(y.year.slice(2))}</span>
            </div>`).join('')}</div>
        <p class="mm-legend-note"><i class="mm-bb-dot" style="background:#a78bfa"></i>유동성 지원 <i class="mm-bb-dot" style="background:#38bdf8"></i>현금 관리 · 가로축 = 만기 연도</p>
        <div class="co-table-wrap mm-table"><table class="co-table">
            <thead><tr><th>날짜</th><th>만기</th><th>쿠폰</th><th>매입</th><th>가격</th><th>구간</th></tr></thead>
            <tbody>${s.recent.slice(0, 20).map((r) => `<tr><td class="co-label">${finEsc(r.date)}</td><td>${finEsc(r.maturity)}</td>
                <td>${mmFmt(r.coupon_pct, 3)}%</td><td>$${mmFmt(r.par_bn, 2)}B</td><td>${Number.isFinite(r.price) ? mmFmt(r.price, 2) : '—'}</td>
                <td>${finEsc(r.bucket_ko || '')}</td></tr>`).join('')}</tbody></table></div>
        <p class="fin-note">재무부가 실제로 되산 종목(매입액 0인 응찰 종목은 제외)입니다. 가격이 100보다 한참 낮은 종목은 저금리 때 발행된 저쿠폰 채권으로,
            액면보다 적은 현금으로 부채 액면을 줄입니다. 출처: Fiscal Data buybacks_security_details.</p>`;
};

// The buyback card's side rail: this quarter's ceilings and how much has been used, the next
// operations on Treasury's tentative calendar, official announcements, then headlines.
const mmBuybackRail = (ind) => {
    const b = ind.buybacks || {};
    const q = b.quarter, cal = b.calendar;
    const quarter = q && (q.items || []).some((i) => Number.isFinite(i.ceiling_bn)) ? `
        <p class="mm-news-head">이번 분기 한도 사용 <span class="mm-bb-sub">${finEsc(q.start)} ~ ${finEsc(q.end)}</span></p>
        ${q.items.filter((i) => Number.isFinite(i.ceiling_bn)).map((i) => `
            <div class="mm-bb-q">
                <span class="mm-bb-q-label">${finEsc(i.type_ko)}</span>
                <span class="mm-bb-q-bar"><i style="width:${Math.min(100, (i.share || 0) * 100).toFixed(1)}%"></i></span>
                <span class="mm-bb-q-val">$${mmFmt(i.used_bn, 1)}B / $${mmFmt(i.ceiling_bn, 0)}B</span>
            </div>`).join('')}` : '';
    const upcoming = cal && (cal.upcoming || []).length ? `
        <p class="mm-news-head">다가오는 바이백 <span class="mm-bb-sub">재무부 잠정 일정</span></p>
        <table class="mm-bb-cal"><tbody>${cal.upcoming.slice(0, 6).map((o) => `
            <tr><td>${finEsc(o.date.slice(5))}</td><td>${finEsc(`${o.security_type_ko === '물가연동' ? '물가연동 ' : ''}${o.bucket_ko}`)}</td>
                <td>$${mmFmt(o.max_bn, o.max_bn < 1 ? 2 : 1)}B</td></tr>`).join('')}</tbody></table>
        ${cal.pdf ? `<p class="mm-news-foot"><a href="${finEsc(cal.pdf)}" target="_blank" rel="noopener noreferrer">전체 일정(PDF)</a> · ${cal.upcoming.length}회 남음</p>` : ''}` : '';
    const official = (b.official || []).map((o) => ({ ...o, source: '재무부', published_at: o.date }));
    const press = b.news || [];
    const news = official.length || press.length ? `
        <p class="mm-news-head">관련 뉴스</p>${mmNewsToggle(official, press, '재무부 발표가 없습니다.', '관련 기사가 없습니다.')}` : '';
    if (!quarter && !upcoming && !news) return mmNewsRail(ind);
    return `
    <aside class="mm-news mm-bb-rail">
        ${quarter}${upcoming}${news}
        <p class="mm-news-foot">뉴스는 Google 뉴스 검색(제목·매체·날짜만) · 투자 권유 아님</p>
    </aside>`;
};

// Which panels an indicator can show, in the order they should appear. The
// engine names the primary view (ui.click_view); chart_type covers the rest.
const mmViewsFor = (ind) => {
    const views = [];
    const cv = (ind.ui || {}).click_view;
    const has = (a) => Array.isArray(a) && a.length;

    // A rating and a watch-list designation are states, not quantities. Drawing
    // them as a line asks the reader to see a slope in AA -> AA, and the engine
    // even emits change_1m_pct on them (-100% for a rating that never moved).
    // These get their own panel and no history tab.
    if (ind.chart_type === 'status') {
        return [{ id: 'status', label: '상태' }];
    }

    if (cv === 'compare_bar_table' && has((ind.compare || {}).series)) {
        views.push({ id: 'compare', label: '비교' });
    }
    if (cv === 'energy_mix' && has((ind.energy_mix || {}).series)) {
        views.push({ id: 'mix', label: '연료 비중' });
    }
    if (ind.chart_type === 'stack' && has(ind.components)) {
        views.push({ id: 'stack', label: '구성' });
    }
    if (has((ind.rate_path || {}).meetings)) {
        views.push({ id: 'rate_path', label: '회의별 경로' });
    }
    if ((ind.chart_type === 'bar' || ind.rate_path) && has(ind.outcomes)) {
        views.push({ id: 'outcomes', label: '확률' });
    }
    // US CPI carries real item contributions; the unweighted top/bottom-3 list would only repeat a
    // worse version of the same question, so it gives way.
    if (ind.cpi_contrib) {
        views.push({ id: 'cpi_contrib', label: '기여도' });
        views.push({ id: 'cpi_movers', label: '상승·하락' });
    } else if (has((ind.movers || {}).up) || has((ind.movers || {}).down)) {
        views.push({ id: 'movers', label: '항목별' });
    }
    if (has((ind.auctions || {}).latest_by_tenor)) views.push({ id: 'auctions', label: '입찰 결과' });
    if (has((ind.buybacks || {}).rows)) views.push({ id: 'buybacks', label: '바이백 내역' });
    if (Object.values((ind.buybacks || {}).long_end || {}).some((v) => has(v.points))) views.push({ id: 'buyback_demand', label: '장기물 수요' });
    if (has(((ind.buybacks || {}).securities || {}).recent)) views.push({ id: 'buyback_secs', label: '매입 종목' });
    // Assets and liabilities are two separate blocks -- two tabs -- not one
    // panel with both stacks in it. 부채 first: the reserves-against-the-axis
    // question is what this card exists to answer.
    // A central bank's stack replaces its '추이' tab (the total is the top of the stack); a stack of
    // something else (Korea's M1 -> L) is an extra tab after the card's own chart.
    const bsSides = ((ind.balance_sheet || {}).sides || []);
    const hasBalanceSheet = bsSides.some((s) => s.id === 'assets' || s.id === 'liabilities');
    if (hasBalanceSheet) {
        ['liabilities', 'assets'].forEach((sid) => {
            if (bsSides.some((s) => s.id === sid)) views.push({ id: `balance_${sid}`, label: sid === 'assets' ? '자산' : '부채' });
        });
    }
    // fed_ust_ops carries a monthly, signed purchases/runoff series in place
    // of the generic '추이' -- that generic tab was drawing a fixture history
    // array frozen around -29B, untouched by the headline's earlier switch to
    // real data, because the two lived in separate fields. Real data replaces
    // both here, not just the number on top.
    const hasQeQt = has((ind.qe_qt_history || {}).rows);
    if (hasQeQt) {
        views.push({ id: 'qeqt', label: '매입 추이' });
    }
    // A plain level line is redundant once the level is already visible as
    // the top of a stack -- skipped here so fed_total_assets doesn't carry
    // both '추이' and '자산'/'부채' saying the same 6.7T two different ways.
    const daily = mmDailySource(ind);
    if (!daily && !hasBalanceSheet && !hasQeQt && (has(((ind.history || {})['5y'] || {}).values) || ind.modes)) {
        views.push({ id: 'history', label: '추이' });
    }
    bsSides.filter((s) => s.id !== 'assets' && s.id !== 'liabilities')
        .forEach((s) => views.push({ id: `balance_${s.id}`, label: s.tab_ko || s.label_ko }));
    if (ind.benchmark && ind.benchmark.modes) views.push({ id: 'benchmark', label: '미국 대비' });
    if (ind.debt_groups && has(ind.debt_groups.years)) views.push({ id: 'debt_groups', label: '정부·공공기관' });
    // Pipeline-attached breakdowns (부문별, 연체 흐름, 은행별, ...), one tab each.
    (ind.panels || []).forEach((p) => views.push({ id: `panel:${p.id}`, label: p.label }));
    if (((ind.toolkit || {}).series || {}).dates?.length) views.push({ id: 'toolkit', label: '툴키트 반응' });
    if (((ind.refunding_diff || {}).sections || []).length) views.push({ id: 'refunding_diff', label: '발행계획 문구 변화' });
    // 5/20/60/120/240-day moving averages are a daily-chart convention
    // (Korean HTS terminology) and meaningless on the 5-year monthly bars
    // every other indicator uses -- a 240-period average over monthly data
    // would need 20 years of history to draw a single point. Offered only
    // for the equity indices that actually have a Yahoo symbol behind them
    // (source starts "yahoo:"); the equity ids with no live source yet
    // (csi300, hsi, sensex, ...) have no daily bars to compute this from
    // either, and this tab would just be a permanent loading spinner for them.
    // For equity indices with real daily bars, '추이' IS the price + MA
    // chart (one tab, range-selectable) instead of the monthly fixture line
    // next to a separate 이동평균 tab.
    if (daily) {
        views.push({ id: 'ma', label: '추이' });
        views.push({ id: 'heatmap', label: '일별 히트맵' });
    }
    // Secondary panels come last so the engine's primary view stays default.
    const sv = (ind.ui || {}).secondary_view;
    // fed_total_assets shares this ui flag with qra_issuance, but its own
    // maturity split is no longer a separate tab -- it's the colour bands in
    // 자산's own stack (and the mini rail beside it). A second, static "만기별"
    // tab next to that would just repeat the same four numbers.
    if (sv === 'maturity_components' && has(ind.components) && !hasBalanceSheet) {
        views.push({ id: 'components', label: '만기별' });
    } else if (has(ind.components) && !views.some((v) => v.id === 'stack')
               && ind.chart_type === 'line+components') {
        views.push({ id: 'components', label: '구성' });
    }
    if (ind.official_history && has(ind.official_history.values)) views.push({ id: 'official', label: '원자료·산식' });
    if (ind.contrib && has(ind.contrib.parts)) views.push({ id: 'contrib', label: ind.contrib_industry ? '지출 기여도' : '기여도' });
    if (ind.contrib_industry && has(ind.contrib_industry.parts)) views.push({ id: 'contrib_ind', label: '산업 기여도' });
    // A card whose point is its breakdown (several series drawn together) opens on that panel.
    const fp = (ind.ui || {}).first_panel;
    const at = fp ? views.findIndex((v) => v.id === `panel:${fp}`) : -1;
    if (at > 0) views.unshift(...views.splice(at, 1));
    return views.length ? views : [{ id: 'history', label: '추이' }];
};

// GDP arrives as two series under `modes`; the drawer swaps between them
// rather than showing an annualised figure the engine deliberately dropped.
const mmModeSeries = (ind, mode) => {
    const m = (ind.modes || {})[mode];
    return m || null;
};

const mmCompareView = (ind) => {
    const c = ind.compare || {};
    const rows = (c.series || []).map((s) => ({
        label: s.label_ko,
        sub: s.period,
        value: s.value,
        display: `${mmFmt(s.value, 0)}B`,
        highlight: s.id === 'current',
    }));
    const table = c.table || [];
    return `
        ${c.title_ko ? `<p class="mm-view-title">${finEsc(c.title_ko)}</p>` : ''}
        ${mmBars(rows, { unit: 'B' })}
        ${table.length ? `
        <div class="co-table-wrap mm-table">
            <table class="co-table">
                <thead><tr>
                    <th>구분</th><th>대상 분기</th><th>순발행 ($B)</th><th>기말 현금 ($B)</th><th>공시일</th>
                </tr></thead>
                <tbody>
                    ${table.map((r) => `
                        <tr>
                            <td class="co-label">${finEsc(r.label_ko)}</td>
                            <td>${finEsc(r.period || '—')}</td>
                            <td>${mmFmt(r.net_borrowing_bn, 0)}</td>
                            <td>${mmFmt(r.end_cash_bn, 0)}</td>
                            <td>${finEsc(r.announcement_date || '—')}</td>
                        </tr>`).join('')}
                </tbody>
            </table>
        </div>` : ''}
        ${c.note_ko ? `<p class="fin-note">${finEsc(c.note_ko)}</p>` : ''}`;
};

const mmMixView = (ind) => {
    const em = ind.energy_mix || {};
    const rows = (em.series || []).map((s) => ({
        label: s.label_ko || s.id,
        value: s.value,
        display: `${mmFmt(s.value, 1)}%${Number.isFinite(s.twh) ? ` · ${mmFmt(s.twh, 0)}TWh` : ''}`,
    }));
    return `
        <p class="mm-view-title">연료별 발전 비중${em.asof_year ? ` · ${em.asof_year}년` : ''}</p>
        ${mmBars(rows, { unit: '%' })}
        <p class="fin-note">발전량 기준 비중입니다. 설비용량이 아니라 실제로 만들어낸 전력의 몫입니다.</p>`;
};

// T-bill rows (kind 'bill') sit on their own scale: a quarter's gross bill
// auctions are ~4x the whole coupon table, so on one axis every coupon bar
// would shrink to a sliver. They get their own block with their own note.
const mmComponentsView = (ind, title) => {
    const rows = ind.components || [];
    const toBar = (c) => ({
        label: c.label_ko || c.id,
        value: c.value,
        display: c.display ?? (mmFmt(c.value, 0) + (c.unit === 'pct' ? '%' : '')),
        sub: Number.isFinite(c.n_auctions) ? `${c.n_auctions}회` : undefined,
    });
    const bills = rows.filter((c) => c.kind === 'bill');
    const main = mmBars(rows.filter((c) => c.kind !== 'bill').map(toBar), {})
        + (title ? `<p class="fin-note">${finEsc(title)}</p>` : '');
    const tb = ind.tbill;
    if (!bills.length || !tb) return main;
    const md = (iso) => { const [, m, d] = String(iso).split('-'); return `${Number(m)}/${Number(d)}`; };
    const span = tb.complete
        ? `분기 전체 ${md(tb.window.start)}~${md(tb.window.end)}`
        : `${md(tb.window.start)}~${md(tb.through_auction_date)} 공시분 · 분기 미완`;
    return `${main}
        <p class="mm-view-title mm-tbill-title">T-bill 경매 · ${finEsc(span)}</p>
        ${mmBars(bills.map(toBar), {})}
        <p class="fin-note">${finEsc(tb.note_ko || '')}${tb.source_url ? ` <a class="mm-quality-link" href="${finEsc(tb.source_url)}" target="_blank" rel="noopener noreferrer">Fiscal Data ↗</a>` : ''}</p>`;
};

const mmOutcomesView = (ind) => {
    const rows = (ind.outcomes || []).map((o) => ({
        label: o.label_ko,
        value: o.prob,
        display: `${mmFmt(o.prob, 0)}%`,
        highlight: o.prob === Math.max(...ind.outcomes.map((x) => x.prob)),
    }));
    return `
        <p class="mm-view-title">회의 결과별 시장 내재 확률</p>
        ${mmBars(rows, { unit: '%' })}
        <p class="fin-note">선물 가격에서 역산한 확률입니다. 예측이 아니라 시장이 지금 무엇에 값을 매기고 있는지입니다.</p>`;
};

// Fed policy path from fed funds futures (wire_us_monetary.py): every meeting the contracts reach, the rate
// going in and coming out, the odds of that meeting's move and the likeliest target range after it.
const mmRatePathView = (ind) => {
    const rp = ind.rate_path || {};
    const rows = rp.meetings || [];
    const bp = (v) => (Number.isFinite(v) ? `${v > 0 ? '+' : ''}${Math.round(v)}bp` : '—');
    const moveKo = { '+0': '동결', '+25': '인상', '-25': '인하', '+50': '50bp 인상', '-50': '50bp 인하' };
    const odds = (o) => Object.entries(o || {}).sort((a, b) => b[1] - a[1])
        .map(([k, v]) => `${finEsc(moveKo[k] || `${k}bp`)} ${Math.round(v * 100)}%`).join(' · ');
    const maxCum = Math.max(...rows.map((r) => Math.abs(r.cum_bp || 0)), 1);
    const body = rows.map((r) => {
        const top = (r.range_odds || [])[0] || {};
        const w = Math.abs(r.cum_bp || 0) / maxCum * 100;
        return `<tr>
            <td class="co-label">${finEsc(r.date)}</td>
            <td>${mmFmt(r.pre, 2)}% → <b>${mmFmt(r.post, 2)}%</b></td>
            <td>${bp(r.change_bp)}</td>
            <td>${odds(r.move_odds)}</td>
            <td>${bp(r.cum_bp)}</td>
            <td>${finEsc(top.range || '')} <small>${Number.isFinite(top.p) ? `${Math.round(top.p * 100)}%` : ''}</small></td>
            <td class="mm-cpi-barcell"><span class="mm-cpi-bar ${r.cum_bp < 0 ? 'neg' : ''}" style="width:${w.toFixed(1)}%"></span></td>
        </tr>`;
    }).join('');
    return `
        <p class="mm-view-title">회의별 내재 금리 (실효금리 ${mmFmt(rp.effr, 2)}% · 목표범위 ${mmFmt(rp.target_lower, 2)}–${mmFmt((rp.target_lower || 0) + 0.25, 2)}% · ${finEsc(rp.as_of || '')} 종가)</p>
        <div class="co-table-wrap mm-table"><table class="co-table">
            <thead><tr><th>결정일</th><th>회의 전 → 후</th><th>이번 회의</th><th>이번 회의 확률</th><th>지금 대비</th><th>가장 유력한 범위</th><th></th></tr></thead>
            <tbody>${body}</tbody></table></div>
        <p class="fin-note">${finEsc(rp.method_ko || '')} 여러 회의에 걸친 범위 확률은 누적 변화폭을 인접한 두 칸에 나눈 단순화이고, CME FedWatch의 확률 나무와는 조금 다를 수 있습니다. 출처: CBOT 30일 연방기금 선물(Yahoo Finance 종가).</p>`;
};

const mmChartDrawer = () => {
    if (!MM_CHART || !MM_COUNTRY) return '';
    const ind = (MM_COUNTRY.country.indicators || []).find((x) => x.id === MM_CHART.indicatorId);
    if (!ind) return '';

    const views = mmViewsFor(ind);
    const view = views.some((v) => v.id === MM_CHART.view) ? MM_CHART.view : views[0].id;
    MM_CHART.view = view;

    const dual = (ind.ui || {}).dual;
    const mode = MM_CHART.mode || (ind.ui || {}).default || (dual ? dual[0] : null);
    // Headline/core swap the series without closing the drawer. Only offered
    // when both peers are actually in this country's indicator list -- a switch
    // to a series that is not there would just blank the panel.
    const byId = new Map((MM_COUNTRY.country.indicators || []).map((i) => [i.id, i]));
    const rawPeers = ind.peers;
    const peers = rawPeers && (rawPeers.options || []).filter((o) => byId.has(o.id)).length > 1
        ? { ...rawPeers, options: rawPeers.options.filter((o) => byId.has(o.id)) }
        : null;
    const modeSeries = dual ? mmModeSeries(ind, mode) : null;

    // qeqt spans 2003-present (23+ years), so 5y/10y (built for shorter
    // fixture-era series) would either show almost nothing or almost
    // everything -- 5y/20y actually brackets "recent" against "across
    // multiple QE/QT cycles" for this one.
    const windowOpts = view === 'qeqt' ? ['5y', '20y']
        : view === 'ma' ? MM_PRICE_RANGES.map((r) => r.id) : ['5y', '10y'];
    const showWindow = view === 'history' || view === 'qeqt' || view === 'ma';

    let body = '';
    if (view === 'ma') body = mmEquityMaView(ind, windowOpts.includes(MM_CHART.window) ? MM_CHART.window : '1y');
    else if (view === 'heatmap') body = mmEquityTreemap(ind) + mmEquityHeatmapView(ind);
    else if (view.startsWith('balance_')) body = mmBalanceSideView(ind, view.slice('balance_'.length));
    else if (view === 'benchmark') body = mmBenchmarkView(ind.benchmark);
    else if (view === 'debt_groups') body = mmDebtGroupsView(ind.debt_groups);
    else if (view === 'qeqt') body = mmQeQtBars(ind.qe_qt_history, MM_CHART.window || '5y');
    else if (view === 'movers') body = mmMoversView(ind);
    else if (view === 'cpi_contrib') body = mmCpiContribView(ind, mode || 'yoy');
    else if (view === 'cpi_movers') body = mmCpiMoversView(ind, mode || 'yoy');
    else if (view === 'auctions') body = mmAuctionsView(ind);
    else if (view === 'buybacks') body = mmBuybacksView(ind);
    else if (view === 'buyback_demand') body = mmBuybackDemandView(ind);
    else if (view === 'buyback_secs') body = mmBuybackSecsView(ind);
    else if (view === 'toolkit') body = mmToolkitView(ind);
    else if (view === 'refunding_diff') body = mmRefundingDiffView(ind);
    else if (view === 'status') body = mmStatusView(ind);
    else if (view === 'compare') body = mmCompareView(ind);
    else if (view === 'mix') body = mmMixView(ind);
    else if (view === 'outcomes') body = mmOutcomesView(ind);
    else if (view === 'rate_path') body = mmRatePathView(ind);
    else if (view === 'stack') body = mmComponentsView(ind, '연준이 보유한 국채를 잔존만기로 나눈 잔액입니다. 시장금리가 아니라 대차대조표입니다.');
    else if (view === 'contrib') body = mmContribView(ind.contrib);
    else if (view === 'contrib_ind') body = mmContribView(ind.contrib_industry, '산업별');
    else if (view === 'official') body = mmOfficialView(ind);
    else if (view.startsWith('panel:')) body = mmPanelView((ind.panels || []).find((p) => `panel:${p.id}` === view));
    else if (view === 'components') body = mmComponentsView(ind, ind.components_note_ko || (ind.chart_type === 'line+components' ? '' : '만기별 발행 구성입니다.'));
    else {
        const src = modeSeries || ind;
        const hist = (src.history || {})[MM_CHART.window] || {};
        const fiscal = ind.fiscal_compare || null;
        const secondaryHist = fiscal && (fiscal.secondary_history || {})[MM_CHART.window];
        if (ind.chart_type === 'fiscal_dual_line' && secondaryHist) {
            body = mmFiscalDualLineChart(hist.dates || [], hist.values || [], secondaryHist.values || [], {
                primaryLabel: fiscal.primary_label_ko || src.label_ko || ind.label_ko,
                primaryUnit: fiscal.primary_unit || src.unit || '',
                secondaryLabel: fiscal.secondary_label_ko || '비율',
                secondaryUnit: fiscal.secondary_unit || '%',
                bars: MM_DISCRETE_TIERS.has(ind.refresh_tier),
            });
        } else if (mmUseBars(ind)) {
            body = mmBarSeries(hist.dates || [], hist.values || [], {
                unit: src.unit === 'pct' ? '%' : (src.unit || ''),
                label: src.label_ko || ind.label_ko,
            });
        } else
        // VIX and other fear gauges have no moving average by design: a smoothed
        // fear index invites reading a trend into what is meant to be a level.
        body = mmLineChart(hist.dates || [], hist.values || [], {
            ma5: hist.ma5,
            unit: src.unit === 'pct' ? '%' : (src.unit || ''),
            label: src.label_ko || ind.label_ko,
            electionBands: ind.id === 'tga',
            realFromEnd: hist.real_points_from_end,
            thresholds: Array.isArray(ind.thresholds) && ind.thresholds.length
                ? ind.thresholds.filter((t) => t.kind === 'threshold')
                : ((ind.reference || {}).kind === 'threshold' ? [ind.reference] : []),
        });
        // A series that is not a plain observed print says so under the chart
        // (QRA: announced quarterly estimates, not outturns).
        if (ind.history_note_ko) body += `<p class="fin-note">${finEsc(ind.history_note_ko)}</p>`;
        body += mmYoyPanel(ind, MM_CHART.window);
    }

    // With a mode selected the header has to follow it. The label carries the
    // engine's default window ("근원 CPI YoY"), so on MoM the title claimed YoY
    // while the bars below were monthly, and the value beside it stayed the YoY
    // print. The mode buttons already name the window, so the title drops the
    // suffix and the value comes from the active series.
    const modeLabel = modeSeries ? (modeSeries.label_ko || String(mode).toUpperCase()) : null;
    const title = modeLabel
        ? `${finEsc(ind.label_ko.replace(/\s*(YoY|MoM|QoQ)\s*$/i, ''))} <span class="mm-drawer-mode">${finEsc(modeLabel)}</span>`
        : finEsc(ind.label_ko);

    const meta = [
        (modeSeries ? modeSeries.display : ind.display) != null
            ? String(modeSeries ? modeSeries.display : ind.display) : null,
        ind.asof ? `기준 ${ind.asof}` : null,
        ind.source ? (typeof ind.source === 'string' ? ind.source : ind.source.name) : null,
        ind.refresh_tier || null,
    ].filter(Boolean);

    return `
    <div class="mm-drawer" role="dialog" aria-label="${finEsc(ind.label_ko)}">
        <div class="mm-drawer-head">
            <div>
                <h3>${title} ${mmStatusBadge(ind.data_status)}</h3>
                <p class="mm-drawer-sub">${meta.map((m) => finEsc(m)).join(' · ')}</p>
            </div>
            <div class="mm-drawer-actions">
                <div class="mm-toggle-grid">
                    ${peers ? `<div class="pf-mode">
                        ${peers.options.map((o) => `<button type="button" class="pf-mode-btn ${o.id === ind.id ? 'on' : ''}"
                            data-mm-peer="${finEsc(o.id)}">${finEsc(o.label_ko)}</button>`).join('')}
                    </div>` : ''}
                    ${dual ? `<div class="pf-mode">
                        ${dual.map((m) => `<button type="button" class="pf-mode-btn ${m === mode ? 'on' : ''}"
                            data-mm-mode="${finEsc(m)}">${finEsc(((ind.modes || {})[m] || {}).label_ko || m.toUpperCase())}</button>`).join('')}
                    </div>` : ''}
                    ${showWindow ? `<div class="pf-mode">
                        ${windowOpts.map((w) => `<button type="button" class="pf-mode-btn ${MM_CHART.window === w ? 'on' : ''}"
                            data-mm-window="${w}">${finEsc(view === 'ma' ? mmPriceRange(w).label : w.replace('y', '년'))}</button>`).join('')}
                    </div>` : ''}
                </div>
                <button class="mm-close" data-mm-chart-close="1" aria-label="닫기">✕</button>
            </div>
        </div>

        ${views.length > 1 ? `<div class="mm-views">
            ${views.map((v) => `<button class="mm-view-btn ${v.id === view ? 'on' : ''}"
                data-mm-view="${finEsc(v.id)}">${finEsc(v.label)}</button>`).join('')}
        </div>` : ''}

        <div class="mm-drawer-body${view === 'heatmap' ? ' mm-drawer-body-full' : ''}">
            <div class="mm-drawer-main">
                ${body}
                ${mmNoteWithState(ind) ? `<p class="fin-note mm-note">${finEsc(mmNoteWithState(ind))}</p>` : ''}
                ${(() => {
                    // Threshold lines already render on the chart above (each
                    // with its own label); these notes are only their
                    // citations. Anything else under `reference` still falls
                    // back to a readable string -- but never a raw JSON dump,
                    // which is what an object here rendered as before.
                    const list = Array.isArray(ind.thresholds) && ind.thresholds.length
                        ? ind.thresholds
                        : (ind.reference && ind.reference.kind === 'threshold' ? [ind.reference] : []);
                    if (list.length) {
                        return list.filter((t) => t.source_ko).map((t) =>
                            `<p class="fin-note">기준선(${finEsc(t.label_ko || '')}): ${finEsc(t.source_ko)}</p>`).join('');
                    }
                    if (typeof ind.reference === 'string') return `<p class="fin-note">${finEsc(ind.reference)}</p>`;
                    return '';
                })()}
            </div>
            ${view === 'heatmap' ? ''
                : view === 'qeqt' ? mmQeQtRail(null)
                : view === 'balance_liabilities' && (ind.balance_sheet || {}).ratio
                ? mmReservesRatioRail(ind.balance_sheet.ratio, ind.balance_sheet.dates || [])
                : view === 'balance_assets' && ind.id === 'fed_total_assets'
                ? mmSomaMaturityRail(ind)
                : view.startsWith('balance_')
                ? mmBsLatestRail(ind.balance_sheet, view.slice('balance_'.length))
                : ind.id === 'ust_buybacks'
                ? mmBuybackRail(ind)
                : ind.id === 'ust_debt_wam'
                ? mmToolkitRail(ind)
                : mmNewsRail(ind)}
        </div>
    </div>`;
};

// Every other stack's rail: the last date's layers, largest first, with each one's share.
const mmBsLatestRail = (bs, sideId) => {
    const side = ((bs || {}).sides || []).find((s) => s.id === sideId);
    if (!side) return mmNewsRail({});
    const last = (l) => {
        for (let i = l.values.length - 1; i >= 0; i--) if (Number.isFinite(l.values[i])) return l.values[i];
        return null;
    };
    const rows = side.layers.map((l) => [l, last(l)]).filter(([, v]) => v !== null);
    const total = rows.reduce((a, [, v]) => a + v, 0);
    const suf = bs.unit_suffix || '조';
    const dg = total >= 10 ? 1 : 2;              // one precision for the whole list: 0.77조 파운드 needs two
    return `
    <aside class="mm-news mm-soma-rail">
        <p class="mm-news-head">${finEsc(/구성$/.test(side.label_ko) ? side.label_ko : `${side.label_ko} 구성`)}</p>
        <div class="mm-ratio-rail-now">${mmFmt(total, dg)}${finEsc(suf)}</div>
        ${rows.slice().sort((a, b) => b[1] - a[1]).map(([l, v]) => `
            <div class="mm-bs-tip-row" title="${finEsc(l.note_ko || '')}">
                <i style="background:${finEsc(l.color)}"></i>
                <span>${finEsc(l.label_ko)}</span>
                <b>${mmFmt(v, dg)}</b>
                <em>${total ? (v / total * 100).toFixed(1) : '—'}%</em>
            </div>`).join('')}
        <p class="mm-news-foot">${finEsc(bs.asof || '')} 기준 · 항목에 마우스를 올리면 설명</p>
    </aside>`;
};

// 자산's rail carries the SOMA maturity split instead of news -- read from
// balance_sheet's own layers (live, CUSIP-derived), not the fed_ust_le_1y-
// style `components` field, which is still the old seeded-fixture numbers
// nothing has repointed since the stack itself moved to real data.
const mmSomaMaturityRail = (ind) => {
    const bs = ind.balance_sheet;
    const side = ((bs || {}).sides || []).find((s) => s.id === 'assets');
    const buckets = (side ? side.layers : []).filter((l) => l.id.startsWith('treasuries_'));
    if (!buckets.length) return mmNewsRail({});

    const last = (l) => {
        for (let i = l.values.length - 1; i >= 0; i--) {
            if (Number.isFinite(l.values[i])) return l.values[i];
        }
        return null;
    };
    const rows = buckets.map((l) => [l, last(l)]).filter(([, v]) => v !== null);
    const total = rows.reduce((a, [, v]) => a + v, 0);

    return `
    <aside class="mm-news mm-soma-rail">
        <p class="mm-news-head">국채(SOMA) 만기 구성</p>
        <div class="mm-ratio-rail-now">${mmFmt(total, 2)}조</div>
        ${rows.map(([l, v]) => `
            <div class="mm-bs-tip-row">
                <i style="background:${finEsc(l.color)}"></i>
                <span>${finEsc((l.label_ko || '').replace('국채 ', '').replace(' (SOMA)', ''))}</span>
                <b>${mmFmt(v, 2)}조</b>
                <em>${total ? (v / total * 100).toFixed(1) : '—'}%</em>
            </div>`).join('')}
        <p class="mm-news-foot">${finEsc(bs.asof || '')} 기준 · 비중 뉴욕연준 SOMA 실측</p>
    </aside>`;
};

// The news API is not wired yet. An empty rail that says so is honest; a
// spinner that never resolves is not, and fabricated articles would be worse.
// The 부채 tab's rail carries the reserves/GDP number instead of the news
// stub: that ratio is the one figure the stack itself cannot show (a stack
// draws levels, not a ratio against an outside series), and it belongs next
// to the liabilities it is computed from rather than buried under the chart.
const mmReservesRatioRail = (r, dates) => {
    const vals = r.values || [];
    const idx = vals.map((v, i) => [i, v]).filter(([, v]) => Number.isFinite(v));
    if (!idx.length) return mmNewsRail({});
    const [li, lv] = idx[idx.length - 1];
    const th = Number.isFinite(r.threshold_pct) ? r.threshold_pct : null;
    const under = th !== null && lv < th;

    const RW = 160, RH = 60, RT = 4, RB = 4;
    const sx = (i) => (i / Math.max(vals.length - 1, 1)) * RW;
    const ys = idx.map(([, v]) => v).concat(th === null ? [] : [th]);
    let lo = Math.min(...ys), hi = Math.max(...ys);
    const pad = (hi - lo || 1) * 0.15;
    lo = Math.max(0, lo - pad); hi += pad;
    const sy = (v) => RT + (1 - (v - lo) / (hi - lo)) * (RH - RT - RB);
    const path = idx.map(([i, v], k) => `${k ? 'L' : 'M'}${sx(i).toFixed(1)},${sy(v).toFixed(1)}`).join('');

    return `
    <aside class="mm-news mm-ratio-rail">
        <p class="mm-news-head">${finEsc(r.label_ko || '')}</p>
        <div class="mm-ratio-rail-now ${under ? 'is-under' : ''}">${mmFmt(lv, 2)}%</div>
        <svg class="mm-ratio-rail-spark" viewBox="0 0 ${RW} ${RH}" preserveAspectRatio="none" role="img" aria-label="추이">
            ${th === null ? '' : `<line x1="0" y1="${sy(th).toFixed(1)}" x2="${RW}" y2="${sy(th).toFixed(1)}" class="mm-threshold"/>`}
            <path d="${path}" class="mm-ratio-line"/>
            <circle cx="${sx(li).toFixed(1)}" cy="${sy(lv).toFixed(1)}" r="2.6" class="mm-ratio-dot"/>
        </svg>
        <p class="mm-news-empty">${finEsc(r.threshold_note_ko || '')}</p>
        <p class="mm-news-foot">${finEsc(dates[li] || '')} 기준 · ${finEsc(r.threshold_label_ko || '')}</p>
    </aside>`;
};

let MM_NEWS_SEQ = 0;
const mmNewsItems = (items) => items.map((it) => `
            <a class="mm-news-item" href="${finEsc(it.url)}" target="_blank" rel="noopener noreferrer">
                <span class="mm-news-title">${it.key_ko ? `<b class="mm-news-key">핵심 · ${finEsc(it.key_ko)}</b>` : ''}${finEsc(it.title)}</span>
                <span class="mm-news-meta">${finEsc(it.source || '')}${it.published_at ? ` · ${finEsc(String(it.published_at).slice(0, 10))}` : ''}</span>
            </a>`).join('');

// A card can carry a small summary block above its news (the SOMA card's duration: how much of the Treasury
// market's rate risk the Fed holds, and what QT hands back to private holders month by month).
const mmDurationBlock = (r) => {
    if (!r || !(r.rows || []).length) return '';
    const bars = r.bars || [];
    const hi = Math.max(...bars.map((b) => Math.abs(b.value) || 0), 1e-9);
    return `
        <div class="mm-dur">
            <p class="mm-news-head">${finEsc(r.title || '')} <span class="mm-news-meta">${finEsc(r.asof || '')}</span></p>
            ${r.rows.map((x) => `<div class="mm-dur-row"><span>${finEsc(x.label)}</span><b>${finEsc(x.value)}</b></div>`).join('')}
            ${bars.length ? `<div class="mm-dur-bars">${bars.map((b) => {
                const h = `${(Math.abs(b.value) / hi * 100).toFixed(0)}%`;
                return `<span class="mm-dur-bar" title="${finEsc(`${b.date} ${b.value >= 0 ? '+' : ''}${b.value}십억$`)}">
                    <span class="mm-dur-h top">${b.value > 0 ? `<i class="up" style="height:${h}"></i>` : ''}</span>
                    <span class="mm-dur-h bot">${b.value < 0 ? `<i class="dn" style="height:${h}"></i>` : ''}</span></span>`;
            }).join('')}</div>
                <div class="mm-dur-axis"><span>${finEsc(bars[0].date)}</span><span>${finEsc(bars[bars.length - 1].date)}</span></div>` : ''}
            ${r.note_ko ? `<p class="mm-news-foot">${finEsc(r.note_ko)}</p>` : ''}
        </div>`;
};

// Official releases first (wire_card_news.py: Fed, BEA, Treasury, BLS links), press articles behind a
// toggle (free Google News RSS). The toggle is two radio buttons and CSS -- no handler, survives re-render.
// One toggle for every RSS rail: 기관 (the issuing institution's own releases) vs 뉴스 (press). Two radio
// buttons and CSS -- no handler, survives re-render. Institutions open first when they have anything.
const mmNewsToggle = (official, press, emptyOff = '이 지표의 기관 발표 피드가 없습니다.', emptyPress = '최근 45일 관련 기사가 없습니다.') => {
    const n = ++MM_NEWS_SEQ;
    const first = official.length ? 'off' : 'press';
    return `
        <div class="mm-news-tabs">
            <input type="radio" class="mm-nt-off" id="mm-nt-off-${n}" name="mm-nt-${n}" ${first === 'off' ? 'checked' : ''}>
            <label for="mm-nt-off-${n}">기관 발표 ${official.length}</label>
            <input type="radio" class="mm-nt-press" id="mm-nt-press-${n}" name="mm-nt-${n}" ${first === 'press' ? 'checked' : ''}>
            <label for="mm-nt-press-${n}">뉴스 ${press.length}</label>
            <div class="mm-news-list mm-news-off">${official.length ? mmNewsItems(official) : `<p class="mm-news-empty">${emptyOff}</p>`}</div>
            <div class="mm-news-list mm-news-press">${press.length ? mmNewsItems(press) : `<p class="mm-news-empty">${emptyPress}</p>`}</div>
        </div>`;
};

const mmNewsRail = (ind) => {
    const official = Array.isArray(ind.news_official) ? ind.news_official : [];
    const press = [...(Array.isArray(ind.news_press) ? ind.news_press : []), ...(Array.isArray(ind.news) ? ind.news : [])];
    if (official.length || press.length) {
        return `
    <aside class="mm-news">${mmDurationBlock(ind.duration_rail)}${mmCpiWatchRail(ind)}
        <p class="mm-news-head">관련 뉴스</p>${mmNewsToggle(official, press)}
        <p class="mm-news-foot">기관 발표 = 지표를 내는 기관의 원문(피드가 없는 곳은 최신 발표 링크) · 언론 기사 = Google 뉴스(무료) · 투자 권유 아님</p>
    </aside>`;
    }
    return `
    <aside class="mm-news">${mmDurationBlock(ind.duration_rail)}${mmCpiWatchRail(ind)}
        <p class="mm-news-head">관련 뉴스</p>
        <p class="mm-news-empty">관련 뉴스 없음 · API 연결 대기</p>
        ${ind.news_query ? `<p class="mm-news-q">검색어: <code>${finEsc(ind.news_query)}</code></p>` : ''}
        <p class="mm-news-foot">투자 권유 아님 · 뉴스 요약은 참고용</p>
    </aside>`;
};

// Central bank head + finance minister only. Financial-supervision chiefs are
// deliberately left out, and Korea's slot is the finance ministry rather than
// the budget office or the financial regulator. China names two people per
// institution -- party secretary and governor/minister -- with separate
// appointment dates even when it is the same person.
const mmPerson = (p) => `${finEsc(p.title_ko || '')} <strong>${finEsc(p.name_ko || '')}</strong>`
    + (p.appointed ? `<span class="mm-off-date">${finEsc(p.appointed)} 임명</span>` : '');

const mmOfficialSlot = (slot) => {
    if (!slot) return '';
    const people = Array.isArray(slot.set) ? slot.set : [slot];
    return `
    <div class="mm-official">
        <span class="mm-off-inst">${finEsc(slot.institution_ko || '')}</span>
        ${people.map((p) => `<span class="mm-off-person">${mmPerson(p)}</span>`).join('')}
    </div>`;
};

const mmOfficials = (off) => {
    if (!off || (!off.central_bank && !off.finance)) return '';
    return `
    <div class="mm-officials">
        ${mmOfficialSlot(off.central_bank)}
        ${mmOfficialSlot(off.finance)}
        ${off.asof ? `<span class="mm-off-asof">${finEsc(off.asof)} 기준</span>` : ''}
    </div>`;
};

const mmExcerpt = (value, max = 210) => {
    const text = String(value || '').replace(/\s+/g, ' ').trim();
    return text.length > max ? `${text.slice(0, max).trimEnd()}…` : text;
};

// This is an evidence panel, not an FOMC forecast panel. It lives inside the
// existing U.S. overlay so the published vote and the Beige Book context are
// read next to the ordinary macro indicators rather than as a second dashboard.
// Renders a word-level redline: struck-through text for what a statement
// dropped, highlighted text for what it added in the same spot. Segments
// come pre-split from build_fomc_statement_diff.py's difflib pass, so this
// only has to map each op to markup -- no diffing logic lives in the UI.
const mmRedline = (segments) => segments.map((seg) => {
    if (seg.op === 'equal') return finEsc(seg.text);
    if (seg.op === 'replace') return `<del>${finEsc(seg.before)}</del><ins>${finEsc(seg.after)}</ins>`;
    if (seg.op === 'delete') return `<del>${finEsc(seg.before)}</del>`;
    if (seg.op === 'insert') return `<ins>${finEsc(seg.after)}</ins>`;
    return '';
}).join('');

const mmStatementDiffHtml = (diffDoc) => {
    const diffs = (diffDoc && Array.isArray(diffDoc.diffs)) ? diffDoc.diffs : [];
    if (!diffs.length) return '';
    const latest = diffs[diffs.length - 1];
    const body = mmRedline(latest.segments || []);
    return `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">성명서 문구 변화</span>
        <strong>${finEsc(latest.previous_meeting)} → ${finEsc(latest.current_meeting)} · ${Number(latest.changed_word_count || 0)}단어 변경</strong>
        <details class="mm-quality-details">
            <summary>문구 비교 보기</summary>
            <p class="mm-quality-redline">${body}</p>
        </details>
        <p class="mm-quality-muted">경제 진단 문단만 비교합니다. 투표 명단·절차 문구는 제외했습니다.</p>
    </div>`;
};

// The rate decision itself (what the Committee did to the target range) and
// the SEP medians. Both come straight from the Fed's own statement/projection
// pages (build_fomc_collect.py / build_fomc_sep.py) -- nothing here is
// derived by the UI. The SEP "federal funds rate" row is the median of
// participants' individual projections (the dot plot's middle dot), not a
// Committee commitment and not a market-implied path, and is captioned so.
const mmFmtRange = (lo, hi) => `${Number(lo).toFixed(2)}–${Number(hi).toFixed(2)}%`;

const mmFomcDecisionHtml = (policy, extra = {}) => {
    const dec = policy.decision;
    const sep = policy.sep;
    if (!dec && !sep) return '';
    const actionKo = { raise: '인상', lower: '인하', maintain: '동결' };
    let moveHtml = '';
    let head = '';
    if (dec) {
        const bp = Number(dec.change_bp || 0);
        const move = dec.action === 'maintain' ? '동결' : `${actionKo[dec.action] || dec.action} ${bp > 0 ? '+' : ''}${bp}bp`;
        const prior = dec.action === 'maintain'
            ? '직전 회의와 같은 범위'
            : `직전 범위 ${mmFmtRange(dec.prior_range_low, dec.prior_range_high)}`;
        const history = (policy.decision_history || []).slice(-6).map((row) => {
            const tag = row.action === 'maintain' ? '동결' : `${actionKo[row.action] || row.action} ${row.change_bp > 0 ? '+' : ''}${row.change_bp}bp`;
            return `<span>${finEsc(String(row.meeting_date).slice(2))} · ${finEsc(tag)}</span>`;
        }).join('');
        moveHtml = `<strong class="mm-fomc-move mm-fomc-${finEsc(dec.action)}">${finEsc(dec.meeting_date)} · ${finEsc(move)} → ${finEsc(mmFmtRange(dec.range_low, dec.range_high))}</strong>`;
        head = `
        <p>${finEsc(prior)}${dec.source_url ? ` · <a class="mm-quality-link" href="${finEsc(dec.source_url)}" target="_blank" rel="noopener noreferrer">결정문 ↗</a>` : ''}</p>
        ${history ? `<div class="mm-quality-names">${history}</div>` : ''}`;
    } else {
        moveHtml = '<span class="mm-quality-muted">최근 회의 결정문에서 금리 결정 문장을 찾지 못했습니다.</span>';
    }

    let table = '';
    if (sep && Array.isArray(sep.variables) && sep.variables.length) {
        const years = sep.years || [];
        const yearLabel = (y) => (y === 'Longer run' ? '장기' : y);
        const monthKo = { March: '3월', June: '6월', September: '9월', December: '12월' };
        const cell = (variable, y) => {
            const now = (variable.median || {})[y];
            if (now === null || now === undefined) return '<td class="mm-sep-na">—</td>';
            const before = variable.prior_median ? variable.prior_median[y] : null;
            const tip = `중심경향 ${(variable.central_tendency || {})[y] || '—'} · 범위 ${(variable.range || {})[y] || '—'}`;
            let sub = '';
            if (before !== null && before !== undefined) {
                const diff = Math.round((now - before) * 10) / 10;
                const mark = diff > 0 ? `<b class="mm-sep-up">▲${diff.toFixed(1)}</b>` : (diff < 0 ? `<b class="mm-sep-down">▼${Math.abs(diff).toFixed(1)}</b>` : '<b>—</b>');
                sub = `<small>${finEsc(monthKo[variable.prior_period] || variable.prior_period || '직전')} ${Number(before).toFixed(1)} ${mark}</small>`;
            }
            return `<td title="${finEsc(tip)}">${Number(now).toFixed(1)}${sub}</td>`;
        };
        table = `
        <details class="mm-quality-details">
            <summary>경제전망(SEP) 중앙값 · ${finEsc(sep.meeting_date)} 회의</summary>
            <div class="mm-sep-scroll"><table class="mm-sep-table">
                <thead><tr><th></th>${years.map((y) => `<th>${finEsc(yearLabel(y))}</th>`).join('')}</tr></thead>
                <tbody>${sep.variables.map((v) => `<tr><th>${finEsc(v.label_ko)}</th>${years.map((y) => cell(v, y)).join('')}</tr>`).join('')}</tbody>
            </table></div>
            <p class="mm-quality-muted">참가자 개별 전망의 중앙값(%)입니다. 정책금리 행은 점도표의 중앙값이며 위원회의 약속도, 시장이 반영한 경로도 아닙니다. 칸에 마우스를 올리면 중심경향·범위가 보입니다.</p>
        </details>`;
    }
    // The rate decision is the headline; everything else about the meeting
    // (SEP, minutes, the named vote, roster, statement redline) sits in a fold
    // under it. The panel used to show all of it at once and ran several
    // screens long. The open state lives in MM_FOMC_OPEN so a repaint (opening
    // a chart, switching tabs) does not snap it shut.
    const open = MM_FOMC_OPEN;
    return `
    <div class="mm-quality-card mm-quality-wide mm-fomc-decision mm-fomc-fold${open ? ' is-open' : ''}">
        <button type="button" class="mm-fomc-toggle" data-mm-fomc-toggle="1" aria-expanded="${open}" aria-controls="mm-fomc-detail">
            <span class="mm-fomc-toggle-main">
                <span class="mm-quality-label">금리 결정 · 경제전망</span>
                ${moveHtml}
            </span>
            <span class="mm-fomc-more"><span class="mm-fomc-more-off">의사록 · 표결 · 전망 보기 ▾</span><span class="mm-fomc-more-on">접기 ▴</span></span>
        </button>
        ${head}
        ${extra.summary ? `<p class="mm-quality-muted mm-fomc-summary">${finEsc(extra.summary)}</p>` : ''}
        <div class="mm-fomc-detail" id="mm-fomc-detail"${open ? '' : ' hidden'}>
            ${table}
            ${extra.detail || ''}
        </div>
    </div>`;
};

// FOMC minutes: when they came out, what's next, and the discussion sentences
// the Fed itself qualifies by how many participants held the view ("Many",
// "Some", "A few" ...). The sentences are shown verbatim, grouped by that
// wording only -- no topic tagging, no scoring, no hawk/dove reading -- and the
// wording is the Fed's, not ours (build_fomc_minutes.py).
// 의사록 비교: the latest minutes against the previous ones -- which topics were mentioned more or
// less (per 1,000 words, a fixed lexicon) and, where the minutes tag sentences by how many members
// held a view, how those shares moved. A comparison of wording, not a hawk/dove score.
const MM_MC_GROUP_KO = {
    all: '전원·거의 전원', most: '대부분·과반', many: '많은', several: '여럿', some: '일부', few: '소수', unqualified: '수량 표현 없음',
};
const mmMinutesCompareHtml = (mc) => {
    if (!mc || !Array.isArray(mc.topics) || !mc.topics.length) return '';
    const P = mc.previous || {}, C = mc.current || {};
    const sgn = (v) => (Math.abs(v) < 0.05 ? '0.0' : `${v > 0 ? '+' : ''}${v.toFixed(1)}`);
    const max = Math.max(...mc.topics.map((t) => Math.max(t.prev_per_1k, t.cur_per_1k)), 1);
    const bar = (v, cls) => `<span class="mm-mc-bar ${cls}" style="width:${(v / max * 100).toFixed(1)}%"></span>`;
    const rows = mc.topics.map((t) => `
        <div class="mm-mc-row">
            <span class="mm-mc-name">${finEsc(t.label_ko)}</span>
            <span class="mm-mc-bars">${bar(t.prev_per_1k, 'prev')}${bar(t.cur_per_1k, 'cur')}</span>
            <span class="mm-mc-val">${t.prev_per_1k.toFixed(1)} → <b>${t.cur_per_1k.toFixed(1)}</b>
                <em class="${t.change_per_1k > 0 ? 'fin-up' : t.change_per_1k < 0 ? 'fin-down' : ''}">${sgn(t.change_per_1k)}</em></span>
        </div>`).join('');
    const examples = mc.topics.filter((t) => t.new_sentence).map((t) => `
        <p class="mm-cb-para"><b>${finEsc(t.label_ko)}</b> · ${finEsc(t.new_sentence)}</p>`).join('');
    const groups = (mc.groups || []).length ? `
        <p class="mm-quality-muted"><b>문장 수량 표현 비중</b> (직전 → 이번):
            ${mc.groups.map((g) => `${finEsc(MM_MC_GROUP_KO[g.group] || g.group)} ${g.prev_share.toFixed(0)}% → <b>${g.cur_share.toFixed(0)}%</b>`).join(' · ')}</p>` : '';
    return `
        <details class="mm-quality-details mm-mc">
            <summary>의사록 비교 · ${finEsc(P.meeting_date || '')} → ${finEsc(C.meeting_date || '')} (주제 언급 빈도)</summary>
            <div class="mm-mc-legend"><span><i class="mm-mc-bar prev"></i>${finEsc(P.meeting_date || '직전')}</span>
                <span><i class="mm-mc-bar cur"></i>${finEsc(C.meeting_date || '이번')}</span>
                <span class="mm-quality-muted">${finEsc(mc.unit_ko || '')} · 많이 바뀐 순</span></div>
            ${rows}
            ${groups}
            ${examples ? `<p class="mm-quality-muted"><b>많이 늘어난 주제 — 이번 의사록에만 있는 문장</b></p>${examples}` : ''}
            <p class="mm-quality-muted">${finEsc(mc.note_ko || '')}
                분량: 직전 ${(P.words || 0).toLocaleString('ko-KR')} → 이번 ${(C.words || 0).toLocaleString('ko-KR')}${mc.unit_ko && mc.unit_ko.includes('어절') ? '어절' : '단어'}.</p>
        </details>`;
};

const mmFomcMinutesHtml = (policy) => {
    const block = policy.minutes;
    if (!block || (!block.latest && !block.pending)) return '';
    const latest = block.latest;
    const pending = block.pending;

    const groups = [
        ['all', '전원 · 거의 전원 (All / Almost all)'],
        ['most', '대부분 (Most / A majority)'],
        ['many', '다수 (Many)'],
        ['several', '여럿 (Several / Various)'],
        ['some', '일부 (Some)'],
        ['few', '소수 (A few / A couple / 인원 표기)'],
        ['unqualified', '수량 표현 없음 (Participants / Members ...)'],
    ];
    const sectionKo = { policy_actions: '결정 논의', participants_views: '경제 전망 논의' };

    let head = '';
    if (latest) {
        head = `
        <strong>${finEsc(latest.meeting_date)} 회의 의사록${latest.released_on ? ` · ${finEsc(latest.released_on)} 공개` : ''}</strong>
        <p>${latest.source_url ? `<a class="mm-quality-link" href="${finEsc(latest.source_url)}" target="_blank" rel="noopener noreferrer">의사록 원문 ↗</a>` : ''}</p>`;
    }
    const next = pending
        ? `<p class="mm-quality-muted">${finEsc(pending.meeting_date)} 회의 의사록: ${finEsc(pending.expected_release)} 공개 예상 (결정일 +3주 기준의 예상일이며, 실제 공개일은 연준 캘린더에 공개 후 표시됩니다)</p>`
        : '';

    let body = '';
    const statements = latest && Array.isArray(latest.statements) ? latest.statements : [];
    // 핵심 발췌: the decision paragraph and the statements the minutes attribute to
    // all / most / many participants -- quoted as written, picked only by the
    // Fed's own quantifier, not by topic or tone.
    const decisionPara = latest && (latest.policy_actions_text || [])[0];
    const broad = statements.filter((row) => ['all', 'most', 'many'].includes(row.group));
    const highlights = (decisionPara || broad.length) ? `
        <div class="mm-minutes-highlights">
            <p class="mm-view-title">핵심 발췌 (원문)</p>
            ${decisionPara ? `<blockquote class="mm-minutes-quote"><span class="mm-minutes-tag">결정</span>${finEsc(decisionPara)}</blockquote>` : ''}
            ${broad.map((row) => `<blockquote class="mm-minutes-quote"><span class="mm-minutes-tag">${finEsc(({ all: '전원', most: '대부분·과반', many: '다수' })[row.group] || row.group)}</span>${finEsc(row.text)}</blockquote>`).join('')}
            <p class="mm-quality-muted">결정 문단과, 의사록이 '전원·대부분·과반·다수(All/Most/A majority/Many)'로 표현한 문장만 원문 그대로 옮겼습니다. 번역·해석·주제 선별 없음.</p>
        </div>` : '';
    if (statements.length) {
        const sections = groups.map(([key, label]) => {
            const rows = statements.filter((row) => row.group === key);
            if (!rows.length) return '';
            return `
            <details class="mm-minutes-group">
                <summary>${finEsc(label)} · ${rows.length}문장</summary>
                <ul class="mm-minutes-list">${rows.map((row) => `
                    <li><span class="mm-minutes-tag">${finEsc(sectionKo[row.section] || row.section)}</span>${finEsc(row.text)}</li>`).join('')}
                </ul>
            </details>`;
        }).join('');
        body = `
        <details class="mm-quality-details">
            <summary>참가자 수 표현별 문장 보기 · ${statements.length}문장</summary>
            ${sections}
            <p class="mm-quality-muted">의사록 원문 문장을 그대로 옮겼고, 분류는 문장 첫머리의 수량 표현(연준이 쓴 단어)만 따릅니다. 주제 분류·점수·성향 판단이 아니며, 전문은 원문 링크에서 확인하세요.</p>
        </details>`;
    }
    return `
    <div class="mm-quality-card mm-quality-wide mm-fomc-minutes">
        <span class="mm-quality-label">FOMC 의사록</span>
        ${head}
        ${next}
        ${highlights}
        ${mmMinutesCompareHtml(block.compare)}
        ${body}
    </div>`;
};


// === 한국은행 금통위 · 일본은행 정책위원회 ================================
//
// Same shape as the FOMC panel: the rate decision is the head, and the meeting's
// detail (named vote, redline, forecasts, calendar, members) opens under it.
// Everything comes from the bank's own release (build_cb_policy.py); the redline
// is a comparison of wording, not a hawk/dove score. The banks differ in what
// they publish, and the panel says so instead of filling the gap: the BOJ and the
// BoE name who voted for and against, the BOK names only the dissenters, and the
// ECB publishes no votes at all -- only how far members agreed.
const MM_CB_ISO = ['KOR', 'JPN', 'GBR', 'EMU', 'AUS'];
const MM_CB_QUANT_KO = { all: '전원', 'almost all': '거의 전원', most: '대부분', many: '다수', some: '일부', 'a large majority of': '압도적 다수', 'a majority of': '과반' };
const MM_CB_ACTION_KO = { raise: '인상', lower: '인하', maintain: '동결' };
const MM_CB_DIR_KO = { higher: '인상 선호', lower: '인하 선호', hold: '동결 선호' };
const MM_CB_FOR_SOURCE_KO = {
    statement: '성명서에 명시',
    unanimous_all_present: '만장일치 — 출석 위원 전원',
    minutes_attendance: '의사록 출석자에서 반대 위원을 뺀 명단 (결정문은 반대 위원만 실명)',
    roster_inferred: '현재 위원 명단에서 반대 위원을 뺀 추정 (의사록 공개 전)',
    minutes_vote_paragraph: '의사록의 표결 문단에 실명으로 기재 (인원수는 요약의 표결 수와 대조)',
    member_views: '의사록의 위원별 견해(표결 그룹)에 실명으로 기재',
};
const mmCbPct = (v) => (Number.isFinite(v) ? `${Number(v).toFixed(2)}%` : '—');
const mmCbMove = (d) => {
    if (!d.action) return `${mmCbPct(d.rate_pct)} 유지 여부 미확인`;
    return d.action === 'maintain'
        ? `동결 → ${mmCbPct(d.rate_pct)}`
        : `${MM_CB_ACTION_KO[d.action]} ${d.change_bp > 0 ? '+' : ''}${d.change_bp}bp → ${mmCbPct(d.rate_pct)}`;
};

// The ECB publishes no votes. The account of a meeting says how far members agreed with the
// proposal ("all members agreed", "almost all members supported") and, where members held
// another view, gives it its own paragraph -- both are shown as written.
const mmCbConsensusHtml = (cb) => {
    const v = cb.votes;
    const ag = v.agreement;
    const notes = v.notes || [];
    const hist = (v.history || []).map((h) => {
        const q = h.quantifier ? (MM_CB_QUANT_KO[h.quantifier] || h.quantifier) : '문장 없음';
        return `<span>${finEsc(String(h.meeting_date).slice(2))} · ${finEsc(q + (h.notes ? ` · 다른 견해 ${h.notes}건` : ''))}</span>`;
    }).join('');
    return `
    <div class="mm-quality-card">
        <span class="mm-quality-label">표결 · ${finEsc(v.meeting_date)} 회의 요약</span>
        <strong>표결 비공개 — 합의 기록만</strong>
        <p class="mm-quality-muted">${finEsc(v.note_ko || '')}</p>
        ${ag ? `<details class="mm-quality-details" open><summary>합의 문장 · ${finEsc(MM_CB_QUANT_KO[ag.quantifier] || ag.quantifier)} (원문)</summary>
            <p class="mm-cb-para">${finEsc(ag.sentence)}</p></details>`
            : '<p class="mm-quality-muted">이 회의 요약에서 합의 문장을 찾지 못했습니다.</p>'}
        ${notes.length ? `<details class="mm-quality-details"><summary>다른 견해를 적은 문단 ${notes.length}건 (원문)</summary>
            ${notes.map((n) => `<p class="mm-cb-para">${finEsc(n.text)}</p>`).join('')}</details>`
            : '<p class="mm-quality-muted">다른 견해를 적은 문단은 없습니다.</p>'}
        ${hist ? `<div class="mm-quality-names">${hist}</div>` : ''}
        ${v.account_url ? `<a class="mm-quality-link" href="${finEsc(v.account_url)}" target="_blank" rel="noopener noreferrer">회의 요약 원문 ↗</a>` : ''}
    </div>`;
};

const mmCbVotesHtml = (cb) => {
    const v = cb.votes;
    if (v && v.kind === 'consensus_only') return mmCbConsensusHtml(cb);
    if (!v) {
        return `<div class="mm-quality-card"><span class="mm-quality-label">공개 표결</span>
            <p class="mm-quality-muted">이 회의의 결정문에는 표결 문장이 없습니다.</p></div>`;
    }
    const forNames = Array.isArray(v.for) ? v.for.map((x) => x.name) : null;
    const forCount = forNames ? forNames.length : v.for_count;
    const against = v.against || [];
    const againstN = against.length || v.against_count || 0;      // the RBA gives counts, no names
    const dissentLine = against.map((a) => {
        const alt = Number.isFinite(a.alt_rate_pct) ? ` · ${mmCbPct(a.alt_rate_pct)} 제안` : '';
        const dir = a.direction ? ` (${MM_CB_DIR_KO[a.direction] || a.direction})` : '';
        return `<span>${finEsc(a.name)}${finEsc(dir)}${finEsc(alt)}</span>`;
    }).join('');
    const reasons = against.filter((a) => a.reason);
    const assess = (v.assessment_dissents || []);
    const hist = (cb.vote_history || []).slice(-6).map((row) => {
        const tally = row.unanimous ? '만장일치' : `${row.for_count}-${row.against_count}`;
        const who = row.dissenters.length ? ` · ${row.dissenters.join(', ')}` : '';
        return `<span>${finEsc(String(row.meeting_date).slice(2))} · ${finEsc(tally + who)}</span>`;
    }).join('');
    return `
    <div class="mm-quality-card">
        <span class="mm-quality-label">공개 표결 · ${finEsc(v.meeting_date)}</span>
        <strong>${againstN ? `반대 ${againstN}명` : '반대 없음'}${forCount != null ? ` · 찬성 ${forCount}명` : ''}</strong>
        ${against.length ? `<div class="mm-quality-names">${dissentLine}</div>` : ''}
        ${reasons.length ? `<details class="mm-quality-details"><summary>반대 사유 (원문)</summary>
            ${reasons.map((a) => `<p>${finEsc(a.reason)}</p>`).join('')}</details>` : ''}
        ${assess.length ? `<details class="mm-quality-details"><summary>전망 문구에 반대한 위원 (원문)</summary>
            ${assess.map((a) => `<p>${finEsc(a.text)}</p>`).join('')}</details>` : ''}
        ${forNames ? `<details class="mm-quality-details"><summary>찬성 위원 명단</summary>
            <p>${forNames.map(finEsc).join(' · ')}</p>
            <p class="mm-quality-muted">${finEsc(MM_CB_FOR_SOURCE_KO[v.for_source] || v.for_source || '')}</p></details>`
            : '<p class="mm-quality-muted">찬성 위원 명단은 확인되지 않았습니다.</p>'}
        ${(v.absent || []).length ? `<p class="mm-quality-muted">결석 ${v.absent.map(finEsc).join(', ')}</p>` : ''}
        ${v.source === 'minutes' ? '<p class="mm-quality-muted">결정문에 표결 문장이 없는 회의라 의사록 심의결과의 기재로 채웠습니다.</p>' : ''}
        ${(v.earlier_steps || []).length ? `<details class="mm-quality-details"><summary>이 회의는 표결을 두 번 했습니다 — 앞선 표결 (원문)</summary>
            ${v.earlier_steps.map((t) => `<p class="mm-cb-para">${finEsc(t)}</p>`).join('')}</details>` : ''}
        ${(v.notes || []).length ? `<details class="mm-quality-details"><summary>표결에 붙은 설명 (원문)</summary>
            ${v.notes.map((t) => `<p class="mm-cb-para">${finEsc(t)}</p>`).join('')}</details>` : ''}
        ${hist ? `<div class="mm-quality-names">${hist}</div>` : ''}
        ${cb.vote_history_note_ko ? `<p class="mm-quality-muted">${finEsc(cb.vote_history_note_ko)}</p>` : ''}
    </div>`;
};

const mmCbScheduleHtml = (cb) => {
    const sc = cb.schedule || {};
    const statusKo = { released: '공개됨', scheduled: '공개 예정', expected: '공개 예상' };
    const basisKo = (r) => (r.basis === 'boj_calendar' ? '일본은행 공식 일정'
        : (r.basis === 'bok_board' ? '한국은행 게시일'
            : (r.basis === 'boe_page' ? '영란은행 페이지 게시일'
                : (r.basis === 'ecb_account' ? 'ECB 회의 요약 페이지 기준' + (r.status === 'released' ? '' : ' (직전 요약 페이지가 예고한 날짜)')
                    : r.basis === 'rba_two_weeks' ? '결정 2주 뒤 공개 원칙 기준' : (String(r.basis).startsWith('recent_lag') ? '최근 공개 간격 기준 예상일이며 실제 게시 후 확정됩니다' : '성명서 기재')))));
    const rows = (cb.releases || []).map((r) => `
        <li><b>${finEsc(String(r.meeting_date).slice(2))}</b> 회의 ${finEsc(r.kind_ko)} · ${finEsc(r.date)}
            <span class="mm-cb-badge mm-cb-${finEsc(r.status)}">${finEsc(statusKo[r.status] || r.status)}</span>
            <small>${finEsc(basisKo(r))}</small>${r.source_url ? ` <a class="mm-quality-link" href="${finEsc(r.source_url)}" target="_blank" rel="noopener noreferrer">원문 ↗</a>` : ''}</li>`).join('');
    return `
    <div class="mm-quality-card">
        <span class="mm-quality-label">일정 · 공개</span>
        <strong>${sc.next_meeting_date ? `다음 회의 ${finEsc(sc.next_meeting_date)}` : '다음 회의 일정 미공개'}</strong>
        ${sc.next_meeting_days && sc.next_meeting_days.length > 1 ? `<p class="mm-quality-muted">${sc.next_meeting_days.map(finEsc).join(' ~ ')}</p>` : ''}
        ${sc.next_outlook_release ? `<p class="mm-quality-muted">전망보고서 ${finEsc(sc.next_outlook_release)} 공개 예정</p>` : ''}
        ${rows ? `<ul class="mm-cb-list">${rows}</ul>` : ''}
    </div>`;
};

const mmCbRosterHtml = (cb) => {
    const r = cb.roster || {};
    if (!Array.isArray(r.members) || !r.members.length) return '';
    return `
    <div class="mm-quality-card">
        <span class="mm-quality-label">위원 명단</span>
        <strong>${r.members.length}명</strong>
        <details class="mm-quality-details"><summary>보기</summary>
            <p>${r.members.map((m) => finEsc(m.role ? `${m.name} (${m.role})` : m.name)).join(' · ')}</p>
            <p class="mm-quality-muted">${finEsc(r.source || '')}${r.asof ? ` · ${finEsc(r.asof)} 기준` : ''}</p></details>
    </div>`;
};

// Bank of England Monetary Policy Report: the forecast summary (Table 3.A / 3.B) as the Bank prints it --
// a central projection, or scenarios where the MPC published scenarios -- and the annual tables of Annex 1.
const mmCbProjFmt = (v) => (Number.isFinite(v) ? Number(v).toFixed(1) : '—');
const mmCbProjCell = (c) => {
    if (!c || !Number.isFinite(c.value)) return '<td class="mm-sep-na">—</td>';
    let sub = '';
    if (Number.isFinite(c.prior)) {
        const diff = Math.round((c.value - c.prior) * 10) / 10;
        const mark = diff > 0 ? `<b class="mm-sep-up">▲${diff.toFixed(1)}</b>` : (diff < 0 ? `<b class="mm-sep-down">▼${Math.abs(diff).toFixed(1)}</b>` : '<b>—</b>');
        sub = `<small>직전 ${mmCbProjFmt(c.prior)} ${mark}</small>`;
    }
    return `<td>${mmCbProjFmt(c.value)}${sub}</td>`;
};
const mmCbProjTable = (t) => (t.blocks || []).map((b) => `
    ${b.name ? `<p class="mm-quality-muted"><b>${finEsc(b.name)}</b></p>` : ''}
    <div class="mm-sep-scroll"><table class="mm-sep-table">
        <thead><tr><th></th>${(t.columns || []).map((c) => `<th>${finEsc(c)}</th>`).join('')}</tr></thead>
        <tbody>${b.rows.map((r) => `<tr><th>${finEsc(r.label_ko || r.label_en)}${r.label_ko ? `<small>${finEsc(r.label_en)}</small>` : ''}</th>${r.values.map(mmCbProjCell).join('')}</tr>`).join('')}</tbody>
    </table></div>`).join('');

const mmCbProjectionHtml = (o) => {
    const t = o.summary;
    if (!t) return '';
    const scenarios = (t.blocks || []).filter((b) => b.name).map((b) => b.name);
    const defs = [];
    (t.general_en || []).forEach((g) => defs.push(`<li>${finEsc(g)}</li>`));
    ((t.blocks || [])[0] || { rows: [] }).rows.forEach((r) => { if (r.definition_en) defs.push(`<li><b>${finEsc(r.label_en)}</b> ${finEsc(r.definition_en)}</li>`); });
    const link = (u, txt) => `<a class="mm-quality-link" href="${finEsc(u)}" target="_blank" rel="noopener noreferrer">${txt} ↗</a>`;
    return `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">경제·물가 전망 · ${finEsc(o.meeting_date)} ${finEsc(o.title || '통화정책보고서')}${o.forecast_round ? ' (이번 회의와 함께 발표)' : ''}</span>
        <details class="mm-quality-details" open><summary>${finEsc(t.title)}</summary>
            ${mmCbProjTable(t)}
            <p class="mm-quality-muted">MPC 전망을 보고서에 실린 그대로 옮겼습니다. 분기는 그 시점의 전년 동기 대비입니다.${scenarios.length > 1 ? ` 이 보고서는 시나리오(${finEsc(scenarios.join(' · '))})를 함께 냈습니다.` : ''}${t.prior_note_en ? ` 작은 글씨는 직전 보고서의 같은 시점 전망입니다(원문 각주: "${finEsc(t.prior_note_en)}")` : ''} · ${link(o.source_url, '보고서 원문')}</p>
            ${defs.length ? `<details class="mm-cb-more"><summary>지표 정의 (원문 각주)</summary><ul class="mm-minutes-list">${defs.join('')}</ul></details>` : ''}
        </details>
        ${(o.annual || []).length ? `<details class="mm-quality-details"><summary>연도별 중심 전망 (부록 1 · ${(o.annual || []).length}개 표)</summary>
            ${o.annual.map((a) => `<p class="mm-quality-muted"><b>${finEsc(a.title)}</b></p>${mmCbProjTable(a)}`).join('')}</details>` : ''}
        ${o.previous ? `<details class="mm-quality-details"><summary>직전 보고서 · ${finEsc(o.previous.meeting_date)} ${finEsc(o.previous.title || '')}</summary>
            ${mmCbProjTable(o.previous.summary)}<p class="mm-quality-muted">${link(o.previous.source_url, '원문')}</p></details>` : ''}
    </div>`;
};

const mmCbOutlookHtml = (cb) => {
    const o = cb.outlook;
    if (!o) return '';
    if (o.kind === 'projection_blocks') return mmCbProjectionHtml(o);
    if (o.kind === 'forecast_table') {
        const vars = [['real_gdp', '실질 GDP'], ['cpi', '소비자물가(신선식품 제외)'], ['core_cpi', '참고: 근원(식품·에너지 제외)']];
        const cell = (c, prior) => {
            if (!c) return '<td class="mm-sep-na">—</td>';
            const range = c.single ? '확정·단일값' : `범위 ${Number(c.range_low).toFixed(1)}~${Number(c.range_high).toFixed(1)}`;
            let sub = `<small>${finEsc(range)}`;
            if (prior && Number.isFinite(prior.median)) {
                const diff = Math.round((c.median - prior.median) * 10) / 10;
                const mark = diff > 0 ? `<b class="mm-sep-up">▲${diff.toFixed(1)}</b>` : (diff < 0 ? `<b class="mm-sep-down">▼${Math.abs(diff).toFixed(1)}</b>` : '<b>—</b>');
                sub += ` · 직전 ${Number(prior.median).toFixed(1)} ${mark}`;
            }
            return `<td>${Number(c.median).toFixed(1)}${sub}</small></td>`;
        };
        return `
        <div class="mm-quality-card mm-quality-wide">
            <span class="mm-quality-label">경제·물가 전망 · ${finEsc(o.meeting_date)} 전망보고서</span>
            <details class="mm-quality-details" open><summary>정책위원 다수 전망 (중앙값 · 범위)</summary>
                <div class="mm-sep-scroll"><table class="mm-sep-table">
                    <thead><tr><th>회계연도</th>${vars.map(([, l]) => `<th>${finEsc(l)}</th>`).join('')}</tr></thead>
                    <tbody>${(o.years || []).map((y) => `<tr><th>FY${finEsc(y.fiscal_year)}</th>${vars.map(([k]) => cell(y[k], y.prior && y.prior[k])).join('')}</tr>`).join('')}</tbody>
                </table></div>
                <p class="mm-quality-muted">전년 대비 %. 중앙값 아래 작은 글씨는 위원 다수 전망 범위(최고·최저 제외)와 직전 전망${o.prior_made_in ? `(${finEsc(o.prior_made_in)})` : ''} 대비 변화입니다. 보고서에 실린 수치를 그대로 옮겼습니다.</p>
            </details>
        </div>`;
    }
    if (o.kind === 'sentences') {
        const tb = o.table;
        const fmtVal = (v, unit) => (unit === '억달러' || unit === '만명' ? Number(v).toLocaleString('en-US') : Number(v).toFixed(1));
        let tableHtml = '';
        if (tb && Array.isArray(tb.rows) && tb.rows.length) {
            const years = tb.years || [];
            const cell = (row, i) => {
                const v = (row.values || [])[i];
                if (!v) return '<td class="mm-sep-na">—</td>';
                let sub = '';
                if (Number.isFinite(v.prior)) {
                    const diff = Math.round((v.value - v.prior) * 10) / 10;
                    const mark = diff > 0 ? `<b class="mm-sep-up">▲${Math.abs(diff).toLocaleString('en-US')}</b>` : (diff < 0 ? `<b class="mm-sep-down">▼${Math.abs(diff).toLocaleString('en-US')}</b>` : '<b>—</b>');
                    sub = `<small>직전 ${fmtVal(v.prior, row.unit)} ${mark}</small>`;
                }
                return `<td>${fmtVal(v.value, row.unit)}${sub}</td>`;
            };
            const heads = years.map((y, i) => {
                const fc = ((tb.rows[0] || {}).values || [])[i];
                return `<th>${finEsc(y)}${fc && fc.forecast ? '<small>전망</small>' : ''}</th>`;
            }).join('');
            tableHtml = `
            <details class="mm-quality-details" open><summary>${tb.title_ko ? `${finEsc(tb.title_ko)} · ${finEsc(tb.meeting_date)}` : `한국은행 경제전망 · ${finEsc(tb.meeting_date)} 발표`}</summary>
                <div class="mm-sep-scroll"><table class="mm-sep-table">
                    <thead><tr><th></th>${heads}</tr></thead>
                    <tbody>${tb.rows.map((row) => `<tr><th>${finEsc(row.label_ko)}<small>${finEsc(row.unit)}</small></th>${years.map((y, i) => cell(row, i)).join('')}</tr>`).join('')}</tbody>
                </table></div>
                <p class="mm-quality-muted">${tb.note_ko ? finEsc(tb.note_ko) : `전년 대비 %(경상수지 억 달러, 취업자수 증감 만 명). 작은 글씨는 직전 전망${tb.prior_made_in ? `(${finEsc(tb.prior_made_in)}월)` : ''} 값과 그 대비 변화입니다. 발표 자료의 표를 열·괄호 개수로 짝지어 읽었고, 개수가 맞지 않는 행은 싣지 않았습니다`} · <a class="mm-quality-link" href="${finEsc(tb.source_url)}" target="_blank" rel="noopener noreferrer">원문 ↗</a></p>
            </details>`;
        }
        const hasSentences = Array.isArray(o.sentences) && o.sentences.length;
        if (!tableHtml && !hasSentences) return '';
        return `
        <div class="mm-quality-card mm-quality-wide">
            <span class="mm-quality-label">성장·물가 전망 · ${finEsc(o.meeting_date)}${o.forecast_round ? ' (정기 경제전망 회의)' : ''}</span>
            ${tableHtml}
            ${hasSentences ? `<details class="mm-quality-details" ${tableHtml ? '' : 'open'}><summary>${finEsc(o.sentences_label_ko || '이번 결정문의 전망 서술')} ${o.sentences.length}${finEsc(o.sentences_unit_ko || '문장')}</summary>
                <ul class="mm-minutes-list">${o.sentences.map((t) => `<li>${finEsc(t)}</li>`).join('')}</ul>
                <p class="mm-quality-muted">${finEsc(o.sentences_note_ko || '결정문 문장을 그대로 옮겼습니다.')}</p>
            </details>` : ''}
        </div>`;
    }
    return '';
};


const MM_CB_GROUPS = [
    ['all', '전원 · 거의 전원'], ['most', '대부분'], ['many', '다수'], ['some', '일부 · 여럿'],
    ['few', '소수 · 한 명'], ['unqualified', '수량 표현 없음'],
];
const MM_CB_STANCE_KO = { raise: '인상 의견', hold: '동결 · 유지 의견', lower: '인하 의견' };

// One discussion block: the sentence that opens with a member-count phrase, plus what
// followed it (a staff reply, the member's own statement). Verbatim; the phrase is the
// Committee's wording, not a label of ours.
const mmCbBlock = (b) => {
    const rest = Array.isArray(b.followups) ? b.followups : (Array.isArray(b.statement) ? b.statement : []);
    return `<li><span class="mm-minutes-tag">${finEsc(b.quantifier)}</span>${finEsc(b.text || b.heading || '')}
        ${rest.length ? `<details class="mm-cb-more"><summary>이어지는 내용 ${rest.length}단락</summary>${rest.map((t) => `<p>${finEsc(t)}</p>`).join('')}</details>` : ''}</li>`;
};

const mmCbGroupedBlocks = (blocks) => MM_CB_GROUPS.map(([key, label]) => {
    const rows = blocks.filter((b) => b.group === key);
    if (!rows.length) return '';
    return `<details class="mm-minutes-group"><summary>${finEsc(label)} · ${rows.length}건</summary>
        <ul class="mm-minutes-list">${rows.map(mmCbBlock).join('')}</ul></details>`;
}).join('');

// Bank of England: every member's own account of their vote, grouped by how they voted
// (published from the November 2025 meeting).
const mmCbMemberViewsHtml = (cb) => {
    const mv = cb.member_views;
    if (!mv || !(mv.groups || []).length) return '';
    const total = mv.groups.reduce((n, g) => n + g.members.length, 0);
    return `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">위원별 견해 · ${finEsc(mv.meeting_date)}</span>
        <strong>${total}명이 각자 쓴 표결 사유</strong>
        <p class="mm-quality-muted">위원이 자기 표결의 이유를 직접 쓴 글입니다(2025-11 회의부터 공개). 표결 그룹별로, 원문(영어) 그대로 옮겼으며 요약·평가가 아닙니다.</p>
        ${mv.groups.map((g) => `<details class="mm-minutes-group"><summary>${finEsc(g.label)} · ${g.members.length}명</summary>
            <ul class="mm-minutes-list">${g.members.map((m) => `<li><b>${finEsc(m.name)}</b>${m.paragraphs.map((t) => `<p class="mm-cb-para">${finEsc(t)}</p>`).join('')}</li>`).join('')}</ul></details>`).join('')}
    </div>`;
};

const mmCbMinutesHtml = (cb) => {
    const mi = cb.minutes;
    if (!mi) return '';
    const link = (mi.page_url || mi.source_url)
        ? ` · <a class="mm-quality-link" href="${finEsc(mi.page_url || mi.source_url)}" target="_blank" rel="noopener noreferrer">의사록 원문 ↗</a>` : '';
    const isSections = mi.kind === 'sections';
    const headNote = isSections
        ? (cb.iso3 === 'EMU'
            ? 'ECB 정책이사회의 논의를 위원 이름 없이 서술한 회의 요약(account)입니다. 회의 약 4주 뒤 공개되며, 아래는 원문(영어) 그대로이고 요약·평가가 아닙니다'
            : '위원회의 논의를 서술한 의사록입니다. 위원 개인의 견해는 따로 실립니다. 아래는 원문(영어) 그대로이고 요약·평가가 아닙니다')
        : '위원 이름은 밝히지 않고 "일부 위원" 같은 수 표현으로만 옮깁니다. 아래는 원문 그대로이며 요약·평가가 아닙니다';
    const head = `<strong>${finEsc(mi.meeting_date)} ${cb.iso3 === 'EMU' ? '회의 요약(Account)' : '회의 의사록'}${mi.released_on ? ` · ${finEsc(mi.released_on)} 공개` : ''}</strong>
        <p class="mm-quality-muted">${finEsc(headNote)}${link}</p>`;
    let body = '';
    if (isSections) {
        const para = (p) => (typeof p === 'string' ? p : `${p.n != null ? `${p.n}. ` : ''}${p.text}`);
        body = (mi.sections || []).map((sec) => `
            <details class="mm-minutes-group"><summary>${finEsc(sec.heading || sec.part || '개요')} · ${(sec.paragraphs || []).length}단락</summary>
                ${(sec.paragraphs || []).map((p) => `<p class="mm-cb-para">${finEsc(para(p))}</p>`).join('')}</details>`).join('');
        if ((mi.present || []).length) {
            body += `<details class="mm-quality-details"><summary>참석 위원 · ${mi.present.length}명</summary>
                <p>${mi.present.map(finEsc).join(' · ')}</p>
                ${mi.treasury_representative ? `<p class="mm-quality-muted">재무부 대표 ${finEsc(mi.treasury_representative)} 배석</p>` : ''}</details>`;
        }
    } else if (cb.iso3 === 'KOR') {
        const op = mi.opinions || {};
        const members = op.members || [];
        const stanceRows = ['raise', 'hold', 'lower'].map((k) => {
            const rows = members.filter((m) => m.stance === k);
            if (!rows.length) return '';
            return `<details class="mm-minutes-group"><summary>${MM_CB_STANCE_KO[k]} · ${rows.length}명</summary>
                <ul class="mm-minutes-list">${rows.map(mmCbBlock).join('')}</ul></details>`;
        }).join('');
        const subs = ((mi.discussion || {}).subsections || []).filter((x) => (x.blocks || []).length).map((sub) => `
            <details class="mm-minutes-group"><summary>${finEsc(sub.title)} · ${sub.blocks.length}건</summary>
                <ul class="mm-minutes-list">${sub.blocks.map(mmCbBlock).join('')}</ul></details>`).join('');
        body = `
            ${op.distribution ? `<p class="mm-cb-dist">${finEsc(op.distribution)}</p>` : ''}
            <details class="mm-quality-details"><summary>위원별 의견 개진 · ${members.length}명 (발언 원문)</summary>${stanceRows}
                ${op.conclusion ? `<p class="mm-quality-muted">${finEsc(op.conclusion)}</p>` : ''}</details>
            <details class="mm-quality-details"><summary>토의 내용 (동향보고회의)</summary>${subs}</details>`;
    } else {
        const decisionLabel = { majority: '다수결', unanimous: '만장일치' };
        const votes = (mi.votes || []).map((v) => `
            <li><b>${finEsc(v.item)}. ${finEsc(v.title)}</b>${v.decision ? ` · ${finEsc(decisionLabel[v.decision] || v.decision)}` : ''}
                ${(v.ballots || []).map((bl) => `<small>${bl.label ? `${finEsc(bl.label.slice(0, 120))}<br>` : ''}찬성 ${bl.for.length}명${bl.against.length ? ` · 반대 ${bl.against.map(finEsc).join(', ')}` : ''}${bl.absent.length ? ` · 결석 ${bl.absent.map(finEsc).join(', ')}` : ''}</small>`).join('')}
                ${(v.notes || []).map((n) => `<small>${finEsc(n)}</small>`).join('')}</li>`).join('');
        body = `
            <details class="mm-quality-details"><summary>통화정책 논의 · ${(mi.policy || []).length}건 (수 표현별)</summary>${mmCbGroupedBlocks(mi.policy || [])}</details>
            <details class="mm-quality-details"><summary>경제·물가 논의 · ${(mi.economy || []).length}건 (수 표현별)</summary>${mmCbGroupedBlocks(mi.economy || [])}</details>
            <details class="mm-quality-details"><summary>이 회의의 표결 전부 · ${(mi.votes || []).length}건 (정책금리 외 결정 포함)</summary>
                <ul class="mm-cb-list">${votes}</ul></details>
            ${(mi.staff || []).length ? `<details class="mm-quality-details"><summary>사무국 보고 요약 · ${mi.staff.length}절</summary>
                ${mi.staff.map((x) => `${x.heading ? `<p class="mm-quality-muted"><b>${finEsc(x.heading)}</b></p>` : ''}<p class="mm-cb-para">${finEsc(x.text)}</p>`).join('')}</details>` : ''}
            ${(mi.government || []).length ? `<details class="mm-quality-details"><summary>정부 대표 발언</summary>
                ${mi.government.map((x) => `<p class="mm-cb-para">${finEsc(x.text)}</p>`).join('')}</details>` : ''}`;
    }
    return `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">${cb.iso3 === 'EMU' ? '회의 요약(Account)' : '의사록'}</span>
        ${head}
        ${mmMinutesCompareHtml(cb.minutes_compare)}
        ${body}
    </div>`;
};

const mmCbOpinionsHtml = (cb) => {
    const op = cb.opinions;
    if (!op || !Array.isArray(op.sections) || !op.sections.length) return '';
    const total = op.sections.reduce((n, sec) => n + sec.subsections.reduce((m, x) => m + x.bullets.length, 0), 0);
    const sections = op.sections.map((sec) => `
        <details class="mm-minutes-group"><summary>${finEsc(sec.heading)} · ${sec.subsections.reduce((m, x) => m + x.bullets.length, 0)}건</summary>
            ${sec.subsections.map((sub) => `${sub.heading ? `<p class="mm-quality-muted"><b>${finEsc(sub.heading)}</b></p>` : ''}
                <ul class="mm-minutes-list">${sub.bullets.map((t) => `<li>${finEsc(t)}</li>`).join('')}</ul>`).join('')}
        </details>`).join('');
    return `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">주요 의견 요약 (Summary of Opinions)</span>
        <strong>${finEsc(op.meeting_date)} 회의 · ${finEsc(op.released_on)} 공개</strong>
        <p class="mm-quality-muted">위원과 정부 대표가 회의에서 낸 의견을 각자 요약해 총재가 편집한 글입니다. 발언자는 밝히지 않으며 원문(영어)을 그대로 옮겼습니다 · <a class="mm-quality-link" href="${finEsc(op.source_url)}" target="_blank" rel="noopener noreferrer">원문 ↗</a></p>
        <details class="mm-quality-details"><summary>의견 ${total}건 보기</summary>${sections}</details>
    </div>`;
};

const mmCbDiffsHtml = (cb) => (cb.statement_diffs || []).map((d) => `
    <div class="mm-quality-card mm-quality-wide">
        <span class="mm-quality-label">문구 변화 · ${finEsc(d.kind_ko)}</span>
        <strong>${finEsc(d.previous_meeting)} → ${finEsc(d.current_meeting)} · ${Number(d.changed_word_count || 0)}단어 변경</strong>
        <details class="mm-quality-details"><summary>문구 비교 보기</summary>
            <p class="mm-quality-redline">${mmRedline(d.segments || [])}</p></details>
        <p class="mm-quality-muted">${finEsc(d.kind === 'bank_view' ? '전망보고서 요약끼리 비교합니다.' : ((cb.iso3 === 'GBR' || cb.iso3 === 'EMU') ? '직전 회의의 같은 문서와 비교합니다.' : '직전 같은 형식의 문서와 비교합니다(회의마다 성명서 구성이 달라 형식이 같은 회의끼리만 비교).'))} 원문: <a class="mm-quality-link" href="${finEsc(d.current_source_url)}" target="_blank" rel="noopener noreferrer">최근 ↗</a> · <a class="mm-quality-link" href="${finEsc(d.previous_source_url)}" target="_blank" rel="noopener noreferrer">직전 ↗</a></p>
    </div>`).join('');

// ECB 인선 (EMU only): the board, who replaces whom, the candidates, and the
// finance ministers / central bank governors / audit chiefs of the big euro
// economies with the government that appointed them. Hand-curated
// (public/data/ecb_personnel_v1.json) -- appointments are news, not a feed.
let MM_ECB_PEOPLE_PROMISE = null;
const mmEcbPeopleFetch = () => {
    if (!MM_ECB_PEOPLE_PROMISE) {
        MM_ECB_PEOPLE_PROMISE = fetch('/public/data/ecb_personnel_v1.json', { cache: 'no-cache' })
            .then((r) => (r.ok ? r.json() : null)).catch(() => null);
    }
    return MM_ECB_PEOPLE_PROMISE;
};
const MM_ECB_FLAG = { DE: '🇩🇪', FR: '🇫🇷', IT: '🇮🇹', ES: '🇪🇸', NL: '🇳🇱', BE: '🇧🇪', AT: '🇦🇹', IE: '🇮🇪', PT: '🇵🇹', GR: '🇬🇷', HR: '🇭🇷', FI: '🇫🇮' };
const MM_ECB_NAT_KO = { DE: '독일', FR: '프랑스', IT: '이탈리아', ES: '스페인', NL: '네덜란드', BE: '벨기에', AT: '오스트리아', IE: '아일랜드', PT: '포르투갈', GR: '그리스', HR: '크로아티아', FI: '핀란드' };
const mmEcbNat = (iso) => `${MM_ECB_FLAG[iso] || ''} ${finEsc(MM_ECB_NAT_KO[iso] || iso || '')}`;
const mmEcbYm = (d) => (d ? finEsc(String(d).slice(0, 7).replace('-', '.')) : '—');
const mmEcbPerson = (p) => `<strong>${finEsc(p.name_ko || p.name)}</strong><span class="mm-ecb-en">${finEsc(p.name || '')}</span>`;

const mmEcbPeoplePanel = (doc) => {
    if (!doc || !doc.board) return '';
    const board = doc.board.map((b) => [
        finEsc(b.post_ko),
        `${mmEcbPerson(b)}`,
        mmEcbNat(b.nat),
        `${mmEcbYm(b.term_start)} ~ ${mmEcbYm(b.term_end)}${b.term_note_ko ? `<br><span class="mm-ecb-muted">${finEsc(b.term_note_ko)}</span>` : ''}`,
        b.successor ? `→ ${mmEcbPerson(b.successor)} ${mmEcbNat(b.successor.nat)}<br><span class="mm-ecb-tag">${finEsc(b.successor.status_ko || '')}</span>` : '<span class="mm-ecb-muted">—</span>',
    ]);
    const cand = (rows) => rows.map((c) => [
        `<span class="mm-ecb-tag mm-ecb-${finEsc(c.status)}">${finEsc(c.status_ko)}</span>`,
        mmEcbPerson(c), mmEcbNat(c.nat), finEsc(c.role_ko || ''), `<span class="mm-ecb-muted">${finEsc(c.note_ko || '')}</span>`,
    ]);
    const table = (head, rows) => `<div class="fin-table-wrap"><table class="fin-table mm-ecb-table">
        <thead><tr>${head.map((h) => `<th>${finEsc(h)}</th>`).join('')}</tr></thead>
        <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    const countries = (doc.countries || []).map((c) => `
        <div class="mm-ecb-country">
            <h5>${MM_ECB_FLAG[c.iso] || ''} ${finEsc(c.country_ko)} <span class="mm-ecb-muted">· ${finEsc(c.gov_ko || '')}</span></h5>
            ${table(['구분', '직책', '이름', '정당', '취임', '임기 끝', '임명 정권'], (c.posts || []).map((p) => [
                `<span class="mm-ecb-tag">${finEsc(p.role || '')}</span>`,
                finEsc(p.post_ko),
                `${mmEcbPerson(p)}${p.verified === false ? ' <span class="mm-ecb-tag mm-ecb-check">확인 필요</span>' : ''}${p.note_ko ? `<br><span class="mm-ecb-muted">${finEsc(p.note_ko)}</span>` : ''}`,
                finEsc(p.party || '—'), mmEcbYm(p.since), p.term_end && /^\d/.test(p.term_end) ? mmEcbYm(p.term_end) : finEsc(p.term_end || '—'), finEsc(p.appointed_ko || '—'),
            ]))}
        </div>`).join('');
    return `
    <section class="mm-quality mm-ecb" aria-label="ECB 인선">
        <details class="mm-ecb-fold">
            <summary>
                <span class="mm-quality-kicker">ECB 인선 · ${finEsc(doc.as_of || '')} 기준</span>
                <strong>${finEsc(doc.headline_ko || 'ECB 인선')}</strong>
                <span class="mm-ecb-more">펼치기</span>
            </summary>
            <h4>집행이사회 · 현재와 후임</h4>
            ${table(['직책', '현직', '국적', '임기', '후임'], board)}
            <p class="fin-note">${finEsc(doc.deal_ko || '')}</p>
            <h4>총재 후보</h4>
            ${table(['상태', '이름', '국적', '경력', '비고'], cand((doc.candidates || {}).president || []))}
            <h4>집행이사 후보</h4>
            ${table(['상태', '이름', '국적', '경력', '비고'], cand((doc.candidates || {}).board || []))}
            <h4>일정</h4>
            <ul class="mm-ecb-timeline">${(doc.timeline || []).map((t) => `<li><b>${finEsc(t.date)}</b> ${finEsc(t.text_ko)}</li>`).join('')}</ul>
            ${(doc.deciders || []).length ? `<p class="fin-note">${doc.deciders.map((d) => `${finEsc(d.post_ko)}: ${finEsc(d.name_ko)} ${mmEcbNat(d.nat)} (${finEsc(d.note_ko || '')})`).join(' · ')}</p>` : ''}
            <h4>주요국 재정·통화 핵심 직책</h4>
            <p class="fin-note">재무·예산 장관, 중앙은행 총재, 국채관리청장, 독립 재정감시기구장. 감사원장은 실제 권한이 큰 프랑스·이탈리아·포르투갈만 넣었습니다.</p>
            ${countries}
            <p class="fin-note">${finEsc(doc.note_ko || '')} 출처: ${(doc.sources || []).map((x) => `<a class="mm-quality-link" href="${finEsc(x.url)}" target="_blank" rel="noopener noreferrer">${finEsc(x.label)}</a>`).join(' · ')}</p>
        </details>
    </section>`;
};

const mmCbPolicyPanel = (cb) => {
    if (!cb || !cb.decision) return '';
    const d = cb.decision;
    const open = MM_FOMC_OPEN;
    const history = (cb.decision_history || []).slice(-6).map((row) => {
        const tag = row.action === 'maintain' ? '동결' : `${MM_CB_ACTION_KO[row.action] || row.action} ${row.change_bp > 0 ? '+' : ''}${row.change_bp}bp`;
        return `<span>${finEsc(String(row.meeting_date).slice(2))} · ${finEsc(tag)}</span>`;
    }).join('');
    const v = cb.votes;
    const against = v ? (v.against || []) : [];
    const releaseNote = (cb.releases || []).filter((r) => r.status !== 'released').slice(0, 2)
        .map((r) => `${String(r.meeting_date).slice(2)}회의 ${r.kind_ko} ${r.date} ${r.status === 'expected' ? '공개 예상' : '공개 예정'}`);
    const consensus = v && v.kind === 'consensus_only';
    const summary = [
        consensus ? (v.agreement ? `표결 비공개 · 합의 표현 "${MM_CB_QUANT_KO[v.agreement.quantifier] || v.agreement.quantifier}"` : '표결 비공개')
            : (v ? (against.length ? `반대 ${against.length}명 (${against.map((a) => a.name).join(', ')})` : (v.against_count ? `반대 ${v.against_count}명 (실명 비공개)` : '반대 없음')) : null),
        d.majority ? `표결 ${d.majority}` : null,
        ...releaseNote,
        cb.schedule && cb.schedule.next_meeting_date ? (cb.iso3 === 'AUS' && cb.schedule.next_meeting_date < new Date().toISOString().slice(0, 10) ? `${cb.schedule.next_meeting_date} 회의 결과는 아직 반영 전` : `다음 회의 ${cb.schedule.next_meeting_date}`) : null,
    ].filter(Boolean).join(' · ');
    const also = d.also
        ? ` · 재대출(MRO) ${mmCbPct(d.also.mro_pct)} · 한계대출(MLF) ${mmCbPct(d.also.mlf_pct)}${d.also.effective_date ? ` · ${d.also.effective_date} 적용` : ''}` : '';
    const prior = (Number.isFinite(d.prior_rate_pct)
        ? (d.action === 'maintain' ? '직전 회의와 같은 수준' : `직전 ${mmCbPct(d.prior_rate_pct)}`) : '직전 수준 미확인') + also;
    return `
    <section class="mm-quality" aria-label="${finEsc(cb.bank_ko)} 정책 결정">
        <div class="mm-quality-head">
            <div>
                <p class="mm-quality-kicker">공식 문서 · 공개 표결</p>
                <h3>${finEsc(cb.bank_ko)}</h3>
            </div>
            <span class="mm-quality-status">성향 점수 아님</span>
        </div>
        <div class="mm-quality-grid">
            <div class="mm-quality-card mm-quality-wide mm-fomc-decision mm-fomc-fold${open ? ' is-open' : ''}">
                <button type="button" class="mm-fomc-toggle" data-mm-fomc-toggle="1" aria-expanded="${open}" aria-controls="mm-cb-detail">
                    <span class="mm-fomc-toggle-main">
                        <span class="mm-quality-label">${finEsc(cb.rate_label_ko)} 결정</span>
                        <strong class="mm-fomc-move mm-fomc-${finEsc(d.action || 'maintain')}">${finEsc(d.meeting_date)} · ${finEsc(mmCbMove(d))}</strong>
                    </span>
                    <span class="mm-fomc-more"><span class="mm-fomc-more-off">표결 · 문구 · 전망 보기 ▾</span><span class="mm-fomc-more-on">접기 ▴</span></span>
                </button>
                <p>${finEsc(prior)}${d.source_url ? ` · <a class="mm-quality-link" href="${finEsc(d.source_url)}" target="_blank" rel="noopener noreferrer">결정문 ↗</a>` : ''}</p>
                ${history ? `<div class="mm-quality-names">${history}</div>` : ''}
                ${summary ? `<p class="mm-quality-muted mm-fomc-summary">${finEsc(summary)}</p>` : ''}
                <div class="mm-fomc-detail" id="mm-cb-detail"${open ? '' : ' hidden'}>
                    <div class="mm-fomc-detail-grid">
                        ${(cb.reasons_ko || []).length ? `<div class="mm-quality-card"><span class="mm-quality-label">결정 배경 요약</span><ul class="mm-cb-list">${cb.reasons_ko.map((t) => `<li>${finEsc(t)}</li>`).join('')}</ul></div>` : ''}
                        ${mmCbVotesHtml(cb)}
                        ${mmCbScheduleHtml(cb)}
                        ${mmCbMemberViewsHtml(cb)}
                        ${mmCbMinutesHtml(cb)}
                        ${mmCbOpinionsHtml(cb)}
                        ${mmCbOutlookHtml(cb)}
                        ${mmCbDiffsHtml(cb)}
                        ${mmCbRosterHtml(cb)}
                    </div>
                </div>
            </div>
        </div>
        <p class="mm-quality-foot">${finEsc({
            KOR: '한국은행 결정문은 반대 위원만 실명으로 밝힙니다. 찬성 명단은 의사록 출석자에서 반대 위원을 뺀 것입니다.',
            JPN: '일본은행 성명서는 찬성·반대 위원 실명과 반대 사유를 그대로 싣습니다. 원문은 영어입니다.',
            GBR: '영란은행 의사록은 표결 문단에 찬성·반대 위원 실명과 반대 위원이 원한 금리를 싣고, 2025-11 회의부터 위원별 사유도 싣습니다. 원문은 영어입니다.',
            AUS: 'RBA는 표결 인원수만 공개합니다. RBA 사이트가 자동 접속을 막아 회의마다 사람이 원문을 확인해 넣습니다.',
            EMU: 'ECB는 위원별 표결을 공개하지 않습니다. 결정과 성명은 당일, 회의 요약(account)은 약 4주 뒤 공개되며 아래는 그 원문입니다. 원문은 영어입니다.',
        }[cb.iso3] || '')} 문구 비교와 전망 수치는 공식 문서를 옮긴 것이며 다음 결정을 예측하지 않습니다.</p>
    </section>`;
};

// The next FOMC meeting at a glance (schedule.preview, build_fomc_preview.py):
// dates, SEP or not, the communications blackout, the decision time in Korea,
// the last decision and dot-plot median, and official releases around it.
// Dates only -- no rate expectations (FedWatch is licensed).
const mmEtToKst = (isoDate, hhmm) => {
    // New York's UTC offset on that day, then +9h for Korea (both handle DST)
    const noonUtc = new Date(`${isoDate}T12:00:00Z`);
    const ny = new Date(noonUtc.toLocaleString('en-US', { timeZone: 'America/New_York' }));
    const offsetH = Math.round((ny - new Date(noonUtc.toLocaleString('en-US', { timeZone: 'UTC' }))) / 3600000);
    const [h, m] = hhmm.split(':').map(Number);
    const utc = new Date(Date.UTC(...isoDate.split('-').map((x, i) => (i === 1 ? Number(x) - 1 : Number(x))), h - offsetH, m));
    const kst = new Date(utc.getTime() + 9 * 3600000);
    return `${kst.getUTCMonth() + 1}/${kst.getUTCDate()} ${String(kst.getUTCHours()).padStart(2, '0')}:${String(kst.getUTCMinutes()).padStart(2, '0')}`;
};
const mmFomcPreviewHtml = (policy) => {
    const sch = policy.schedule || {};
    const pv = sch.preview;
    if (!pv || !pv.next_meeting) return '';
    const nm = pv.next_meeting;
    const today = new Date().toISOString().slice(0, 10);
    const dday = Math.round((new Date(nm.end) - new Date(today)) / 86400000);
    const md = (iso) => { const [, m, d] = String(iso).split('-'); return `${Number(m)}/${Number(d)}`; };
    const bo = pv.blackout || {};
    const inBlackout = bo.start && today >= bo.start && today <= bo.end;
    const dec = policy.decision || {};
    const votes = (policy.current_votes || []);
    const vFor = votes.filter((v) => v.vote === 'for').length, vAgainst = votes.filter((v) => v.vote === 'against').length;
    const ff = ((policy.sep || {}).variables || []).find((v) => v.id === 'fed_funds_rate');
    const sepYear = ff ? Object.keys(ff.median || {})[0] : null;
    const actionKo = ({ raise: '인상', lower: '인하', maintain: '동결' })[dec.action] || dec.action;
    const recap = dec.meeting_date ? `${md(dec.meeting_date)} 결정: ${finEsc(actionKo)}${dec.change_bp ? ` ${dec.change_bp > 0 ? '+' : ''}${dec.change_bp}bp` : ''} → ${dec.range_low}~${dec.range_high}%`
        + (votes.length ? ` · 표결 찬성 ${vFor} / 반대 ${vAgainst}` : '')
        + (ff && sepYear ? ` · 점도표 ${finEsc(sepYear)}년 말 중앙값 ${ff.median[sepYear]}%${(policy.sep || {}).meeting_date ? ` (${md(policy.sep.meeting_date)} 점도표)` : ''}` : '') : '';
    const rows = [];
    if (sch.next_beige_book_estimate && sch.next_beige_book_estimate >= today) {
        rows.push({ date: sch.next_beige_book_estimate, title: '베이지북 (추정일)', rel: 'before', src: 'Fed' });
    }
    (pv.releases || []).forEach((r) => rows.push({ date: r.date, title: r.title, rel: r.relative, src: r.source, time: r.time }));
    rows.sort((a, b) => a.date.localeCompare(b.date));
    const relKo = { before: '결정 전', same_day: '결정 당일', after: '결정 후' };
    return `
    <div class="mm-quality-card mm-quality-wide mm-fomc-preview">
        <span class="mm-quality-label">다음 FOMC</span>
        <strong>${md(nm.start)}~${md(nm.end)} 회의 ${dday >= 0 ? `· D-${dday}` : ''}
            <span class="mm-fomc-badge">${nm.sep ? '점도표(SEP) 발표' : '점도표 없음'}</span></strong>
        <p>결정 발표 ${md(nm.end)} ${finEsc(nm.statement_time_et || '2:00 p.m.')} ET = 한국 ${mmEtToKst(nm.end, '14:00')}
            ${bo.start ? ` · 블랙아웃 ${md(bo.start)}~${md(bo.end)}${inBlackout ? ' <b class="mm-fomc-live">진행 중</b>' : ''}` : ''}</p>
        ${recap ? `<p class="mm-quality-muted">${recap}</p>` : ''}
        ${rows.length ? `<ul class="mm-fomc-cal">${rows.map((r) => `
            <li><span class="mm-fomc-cal-date">${md(r.date)}${r.time ? ` ${finEsc(r.time)}` : ''}</span>
                <span class="mm-fomc-cal-rel ${r.rel}">${relKo[r.rel] || ''}</span>
                <span>${finEsc(r.title)}</span><span class="mm-quality-muted">${finEsc(r.src || '')}</span></li>`).join('')}</ul>` : ''}
        <p class="mm-quality-muted">${finEsc(bo.note_ko || '')} ${finEsc(pv.releases_note_ko || '')} 회의별 금리 확률은 금리 탭의 '금리 경로 (선물 내재)' 카드에 있습니다(연방기금 선물로 직접 계산, CME FedWatch 수치 아님).
            <a class="mm-quality-link" href="${finEsc(nm.source_url || 'https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm')}" target="_blank" rel="noopener noreferrer">연준 캘린더 ↗</a></p>
    </div>`;
};

const mmUsPolicyQuality = (quality, statementDiff) => {
    if (!quality || quality.schema_version !== 'us-macro-quality-v1') return '';
    const policy = quality.policy_committee || {};
    const cmp = policy.comparison || {};
    const roster = policy.current_roster || {};
    const schedule = policy.schedule || {};
    const currentVotes = Array.isArray(policy.current_votes) ? policy.current_votes : [];
    const votesFor = currentVotes.filter((v) => v.vote === 'for');
    const votesAgainst = currentVotes.filter((v) => v.vote === 'against');
    const documents = ((quality.official_documents || {}).items || []);
    const latestStatement = documents.find((row) => row.document_type === 'fomc_statement');
    const beige = documents.find((row) => row.document_type === 'beige_book' && row.extracted_evidence);
    const evidence = (beige || {}).extracted_evidence || {};
    const dissent = cmp.current_dissents || {};
    const direction = Object.entries(dissent.directions || {}).map(([key, value]) => {
        const label = ({ tighter: '인상 선호', easier: '인하 선호', other_public_dissent: '기타 공개 반대' })[key] || key;
        return `${label} ${value}명`;
    }).join(' · ') || '공개 반대 없음';
    const transitions = cmp.public_vote_transitions || [];
    const sections = evidence.national_sections || [];
    const districts = evidence.districts || [];
    const sourceDate = beige ? String(beige.reference_period || '').slice(0, 10) : '';

    const votesRosterHtml = `
            <div class="mm-quality-card">
                <span class="mm-quality-label">FOMC 공개 표결</span>
                <strong>${finEsc(cmp.previous_meeting || '—')} → ${finEsc(cmp.current_meeting || '—')}</strong>
                <p>반대 ${Number(dissent.count || 0)}명 · ${finEsc(direction)}</p>
                ${transitions.length ? `<div class="mm-quality-names">${transitions.map((row) =>
                    `<span>${finEsc(row.name)} · ${finEsc(({ tighter: '인상 선호', easier: '인하 선호' })[row.to_direction] || '공개 반대')}</span>`
                ).join('')}</div>` : '<span class="mm-quality-muted">직전 회의 대비 공개 표결 변화 없음</span>'}
                ${currentVotes.length ? `<details class="mm-quality-details">
                    <summary>찬성·반대 위원 명단 전체 보기</summary>
                    <p><b>찬성 ${votesFor.length}명</b> ${votesFor.map((v) => finEsc(v.name)).join(' · ')}${votesFor.length && votesFor[0].inferred ? ' <i>(성명서에 명단이 없어 현재 위원 명단에서 반대자를 제외해 역산 — 실제 표결 당시 명단과 다를 수 있음)</i>' : ''}</p>
                    <p><b>반대 ${votesAgainst.length}명</b> ${votesAgainst.map((v) => `${finEsc(v.name)}(${finEsc(({ tighter: '인상', easier: '인하' })[v.dissent_direction] || '기타')})`).join(' · ')}</p>
                </details>` : ''}
                ${schedule.next_meeting_date ? `<p class="mm-quality-muted">다음 FOMC ${finEsc(schedule.next_meeting_date)}</p>` : ''}
                ${latestStatement ? `<a class="mm-quality-link" href="${finEsc(latestStatement.source_url)}" target="_blank" rel="noopener noreferrer">최근 결정문 보기 ↗</a>` : ''}
            </div>
            <div class="mm-quality-card">
                <span class="mm-quality-label">투표권 구성</span>
                <strong>${finEsc(String(roster.roster_year || ''))}년 ${Array.isArray(roster.members) ? roster.members.length : 0}명</strong>
                <p>${roster.source && String(roster.source).startsWith('fallback_')
                    ? `연준 공식 위원 명단 조회 실패 — ${finEsc(roster.as_of || '')} 성명서 표결 명단으로 대체 (구성이 실제보다 오래됐을 수 있음)`
                    : `연준 공식 위원 명단 페이지 기준 (${finEsc(roster.as_of || '')})`}</p>
                ${Array.isArray(roster.members) && roster.members.length ? `<details class="mm-quality-details">
                    <summary>현재 투표권자 보기</summary>
                    <p>${roster.members.map((member) => `${member.name} (${member.role})`).join(' · ')}</p>
                </details>` : ''}
            </div>
`;
    const mins = policy.minutes || {};
    const summary = [
        cmp.current_meeting ? `반대 ${Number(dissent.count || 0)}명 (${direction})` : null,
        mins.latest ? `의사록 ${mins.latest.meeting_date}분${mins.latest.released_on ? ` ${mins.latest.released_on} 공개` : ''}` : null,
        mins.pending ? `다음 의사록 ${mins.pending.expected_release} 공개 예상` : null,
        schedule.next_meeting_date ? `다음 FOMC ${schedule.next_meeting_date}` : null,
    ].filter(Boolean).join(' · ');
    const detail = `
        <div class="mm-fomc-detail-grid">
            ${mmFomcMinutesHtml(policy)}
            ${votesRosterHtml}
            ${mmStatementDiffHtml(statementDiff)}
        </div>`;
    // No decision/SEP block (statement not parsed): show the detail plainly
    // rather than hiding the minutes and the vote behind a fold with no head.
    const fomcFold = mmFomcDecisionHtml(policy, { summary, detail }) || detail;

    if (!cmp.current_meeting && !beige && !roster.members) return '';
    return `
    <section class="mm-quality" aria-label="미국 정책 및 현장 진단">
        <div class="mm-quality-head">
            <div>
                <p class="mm-quality-kicker">공식 문서 · 공개 표결</p>
                <h3>정책·현장 진단</h3>
            </div>
            <span class="mm-quality-status">예측·성향 점수 아님</span>
        </div>
        <div class="mm-quality-grid">
            ${mmFomcPreviewHtml(policy)}
            ${fomcFold}
            <div class="mm-quality-card mm-quality-beige">
                <span class="mm-quality-label">Beige Book ${finEsc(sourceDate)}</span>
                <strong>${districts.length ? `12개 District 현장 의견` : '공식 현장 보고서'}</strong>
                ${sections.length ? `<details class="mm-quality-details">
                    <summary>전국 요약 보기</summary>
                    ${sections.map((section) => `<p><b>${finEsc(section.section)}</b> ${finEsc(mmExcerpt(section.text))}</p>`).join('')}
                </details>` : '<p class="mm-quality-muted">발행본 수집 대기</p>'}
                ${schedule.next_beige_book_estimate ? `<p class="mm-quality-muted" title="${finEsc(schedule.beige_book_note_ko || '')}">다음 예상 ${finEsc(schedule.next_beige_book_estimate)} (추정)</p>` : ''}
                ${beige ? `<a class="mm-quality-link" href="${finEsc(beige.source_url)}" target="_blank" rel="noopener noreferrer">원문 보기 ↗</a>` : ''}
            </div>
        </div>
        <p class="mm-quality-foot">공개 표결은 회의 당시의 행동 기록이고, Beige Book은 접촉자 의견입니다. 둘 다 다음 회의나 시장의 방향을 자동 예측하지 않습니다.</p>
    </section>`;
};

// Source and licence footnotes (config/source_notices_v1.json). Some licences
// (Singapore ODL, Indonesia BPS) make the attribution a condition of use, so
// these print as plain text under the cards, not behind a fold.
const mmSourceNotices = (notices) => {
    const rows = (notices || []).filter((n) => n && n.text);
    if (!rows.length) return '';
    return `<div class="mm-source-notices">${rows.map((n) => `<p>${finEsc(n.text)}${
        /^https:\/\//.test(n.url || '') ? ` <a href="${finEsc(n.url)}" target="_blank" rel="noopener noreferrer">↗</a>` : ''}</p>`).join('')}</div>`;
};

// Cards without an observed source carry hidden: true (apply_hidden_flags.py,
// recomputed on every refresh, so a card that gets real data reappears by
// itself). A tab whose cards are all hidden is disabled like an absent one.
const mmShown = (x) => x && !x.hidden;
const mmVisibleCats = (c) => (c.active_categories || [])
    .filter((id) => ((c.categories || {})[id] || []).some(mmShown));

const mmOverlay = () => {
    if (!MM_COUNTRY) return '';
    const c = MM_COUNTRY.country;
    const tabs = (MM_INDEX.ui && MM_INDEX.ui.category_tabs) || [];
    const visibleCats = mmVisibleCats(c);
    const active = visibleCats.includes(MM_TAB) ? MM_TAB : visibleCats[0] || 'liquidity';
    MM_TAB = active;
    const chips = ((c.categories || {})[active] || []).filter(mmShown);
    const headlines = (c.headlines || []).filter(mmShown);
    const tabMeta = tabs.find((t) => t.id === active) || {};
    const lim = c.limitations || {};

    return `
    <div class="mm-overlay" role="dialog" aria-label="${finEsc(c.name_ko)} 매크로">
        <div class="mm-head">
            <div class="mm-title">
                <h2>${finEsc(c.name_ko)}
                    ${c.benchmark ? '<span class="mm-badge">벤치마크</span>' : ''}</h2>
                <p>${finEsc(c.name_en || '')} · 기준 ${finEsc(c.asof || '')} · 키트 <code>${finEsc(c.kit || '')}</code></p>
                ${mmOfficials(c.officials)}
            </div>
            <button class="mm-close" data-mm-close="1" aria-label="닫기">✕</button>
        </div>

        ${c.iso3 === 'TWN' && MM_COUNTRY.twDirection && window.TwDirection
            ? `<div class="mm-tw-dir">${window.TwDirection.html(MM_COUNTRY.twDirection)}</div>` : ''}

        ${headlines.length ? `
        <div class="mm-headlines">
            ${headlines.map((h) => `
                <button class="mm-headline" data-mm-tab="${finEsc(h.category)}"
                        title="${finEsc(mmStatus(h.data_status).label)}">
                    <span class="mm-headline-label">
                        <i class="mm-headline-dot mm-data-status-${mmStatus(h.data_status).cls}"></i>${finEsc(h.label_ko)}
                    </span>
                    <span class="mm-headline-value">${finEsc(h.display ?? '—')}</span>
                </button>`).join('')}
        </div>` : ''}

        ${c.iso3 === 'USA' ? mmUsPolicyQuality(MM_COUNTRY.quality, MM_COUNTRY.statementDiff) : ''}
        ${c.iso3 === 'EMU' ? mmEcbPeoplePanel(MM_COUNTRY.ecbPeople) : ''}
        ${MM_CB_ISO.includes(c.iso3) ? mmCbPolicyPanel(MM_COUNTRY.cbPolicy) : ''}

        <div class="mm-tabs" role="tablist">
            ${tabs.map((t) => {
                const on = t.id === active;
                const has = visibleCats.includes(t.id);
                return `<button class="mm-tab ${on ? 'on' : ''}" data-mm-tab="${finEsc(t.id)}"
                        ${has ? '' : 'disabled'} role="tab">${finEsc(t.label_ko)}</button>`;
            }).join('')}
        </div>
        ${tabMeta.description_ko ? `<p class="mm-tab-desc">${finEsc(tabMeta.description_ko)}</p>` : ''}

        <div class="mm-chips">
            ${chips.length ? chips.map((ch) => `
                <button class="mm-chip" data-mm-chip="${finEsc(ch.id)}">
                    <span class="mm-chip-head">
                        <span class="mm-chip-label">${finEsc(ch.label_ko)}</span>
                        ${mmStatusBadge(ch.data_status)}
                    </span>
                    ${ch.modes ? mmPrintPair(ch)
                        : `<span class="mm-chip-value">${finEsc(ch.display ?? '—')}</span>`}
                    ${ch.chart_type === 'status' ? '' : `
                        <span class="mm-chip-foot">
                            ${mmDelta(ch.change_1m_pct)}<span class="mm-chip-win">1M</span>
                            ${mmDelta(ch.change_1y_pct)}<span class="mm-chip-win">1Y</span>
                        </span>
                    `}
                    ${mmNoteWithState(ch) ? `<span class="mm-chip-note">${finEsc(mmNoteWithState(ch))}</span>` : ''}
                </button>`).join('')
              : '<p class="fin-note">이 항목은 이 국가에서 아직 제공되지 않습니다.</p>'}
        </div>

        ${mmChartDrawer()}

        ${(lim.items || []).length ? `
        <details class="mm-limits">
            <summary>${finEsc(lim.title_ko || '해석의 한계')}</summary>
            ${lim.items.map((it) => `
                <div class="mm-limit">
                    <strong>${finEsc(it.title_ko)}</strong>
                    <p>${finEsc(it.body_ko)}</p>
                </div>`).join('')}
        </details>` : ''}

        ${mmSourceNotices(c.source_notices)}
        <p class="mm-disclaimer">${finEsc(MM_COUNTRY.disclaimer_ko || MM_INDEX.disclaimer_ko || '')}</p>
    </div>`;
};

// Re-run after every paint: mmPaint replaces innerHTML, so listeners attached
// to the previous SVG are gone with it.
const mmWireCharts = (host) => {
    host.querySelectorAll('[data-mm-bs-root]').forEach(mmWireBalanceHover);
    if (host.querySelector('[data-mm-qeqt-root]')) mmWireQeQtHover(host);
    host.querySelectorAll('[data-mm-chart-box]').forEach((box) => {
        const svg = box.querySelector('svg');
        const cross = box.querySelector('.mm-cross');
        const dot = box.querySelector('.mm-hover-dot');
        const tip = box.querySelector('.mm-tip-box');
        if (!svg || !cross || !dot || !tip) return;

        let dates, values, ma, geom, unit;
        try {
            dates = JSON.parse(box.dataset.dates);
            values = JSON.parse(box.dataset.values);
            ma = box.dataset.ma ? JSON.parse(box.dataset.ma) : null;
            geom = JSON.parse(box.dataset.geom);
            unit = box.dataset.unit || '';
        } catch (_) { return; }

        const hide = () => {
            cross.style.display = 'none';
            dot.style.display = 'none';
            tip.style.display = 'none';
        };

        svg.addEventListener('mousemove', (e) => {
            const r = svg.getBoundingClientRect();
            if (!r.width) return;
            // Pointer is in CSS pixels; the chart is drawn in viewBox units.
            const vx = (e.clientX - r.left) / r.width * MM_W;
            const t = (vx - MM_L) / (MM_W - MM_L - MM_R);
            let i = Math.round(t * (geom.n - 1));
            i = Math.max(0, Math.min(geom.n - 1, i));
            if (!Number.isFinite(values[i])) { hide(); return; }

            const px = MM_L + (i / Math.max(geom.n - 1, 1)) * (MM_W - MM_L - MM_R);
            const py = MM_T + (1 - (values[i] - geom.lo) / (geom.hi - geom.lo)) * (MM_H - MM_T - MM_B);
            cross.setAttribute('x1', px); cross.setAttribute('x2', px);
            cross.style.display = '';
            dot.setAttribute('cx', px); dot.setAttribute('cy', py);
            dot.style.display = '';

            const maTxt = (ma && Number.isFinite(ma[i])) ? `<span class="mm-tip-ma">MA5 ${mmFmt(ma[i])}${unit}</span>` : '';
            tip.innerHTML = `<span class="mm-tip-date">${finEsc(dates[i] || '')}</span>`
                + `<span class="mm-tip-val">${mmFmt(values[i])}${unit}</span>${maTxt}`;
            tip.style.display = '';
            // Flip before the tooltip would run off the right edge.
            const leftPct = px / MM_W * 100;
            tip.style.left = `${Math.min(Math.max(leftPct, 4), 78)}%`;
        });
        svg.addEventListener('mouseleave', hide);
    });
};

const mmPaint = () => {
    const host = document.getElementById('macro-layer');
    if (!host) return;
    // mmOverlay() rebuilds .mm-overlay (the actual scrollable panel) from
    // scratch on every repaint, including a click on a card's own view/
    // window/mode toggle (자산/부채, 5y/10y, ...) -- a fresh element always
    // starts at scrollTop 0, so without this the whole panel visibly jumped
    // back to the top on every one of those clicks ("토글 누르면 위로
    // 올라가는" 2026-10-08). Carry the old scroll position over so an
    // in-place toggle stays in place.
    const prevScrollTop = host.querySelector('.mm-overlay')?.scrollTop || 0;
    host.innerHTML = MM_COUNTRY ? mmOverlay() : `
        <div class="mm-hint">
            <span class="mm-hint-dot"></span>
            국가를 클릭하세요 · <strong>미국</strong>은 벤치마크입니다
            <span class="mm-hint-count">${(MM_INDEX?.countries_index || []).length}개국</span>
        </div>`;
    host.classList.toggle('mm-open', !!MM_COUNTRY);
    const nextOverlay = host.querySelector('.mm-overlay');
    if (nextOverlay) nextOverlay.scrollTop = prevScrollTop;
    mmWireCharts(host);
};

const mmOpenCountry = async (iso3) => {
    const host = document.getElementById('macro-layer');
    if (host) {
        host.innerHTML = `<div class="mm-overlay"><p class="fin-loading">${finEsc(iso3)} 지표를 받는 중…</p></div>`;
        host.classList.add('mm-open');
    }
    try {
        // The quality/policy-document fetch is USA-only and independent of
        // the country pack -- fetched alongside it, not blocking it, since a
        // slow or missing document snapshot should never delay the ordinary
        // indicator overlay every other country also needs.
        const isCb = MM_CB_ISO.includes(iso3);
        // 미국 → 대만 다음 거래일 방향 (market-microstructure.js TwDirection):
        // Taiwan only, fetched alongside the pack, and a failure just hides it.
        const twDir = iso3 === 'TWN' && window.TwDirection ? window.TwDirection.load().catch(() => null) : Promise.resolve(null);
        const [countryPayload, quality, statementDiff, cbDoc, ecbPeople, twDirection] = await Promise.all([
            mmFetch(iso3),
            iso3 === 'USA' ? mmQualityFetch().catch(() => null) : Promise.resolve(null),
            iso3 === 'USA' ? mmStatementDiffFetch().catch(() => null) : Promise.resolve(null),
            isCb ? mmCbPolicyFetch().catch(() => null) : Promise.resolve(null),
            iso3 === 'EMU' ? mmEcbPeopleFetch() : Promise.resolve(null),
            twDir,
        ]);
        MM_COUNTRY = countryPayload;
        if (quality) MM_COUNTRY.quality = quality;
        if (statementDiff) MM_COUNTRY.statementDiff = statementDiff;
        if (cbDoc && cbDoc[iso3]) MM_COUNTRY.cbPolicy = cbDoc[iso3];
        if (ecbPeople) MM_COUNTRY.ecbPeople = ecbPeople;
        if (twDirection) MM_COUNTRY.twDirection = twDirection;
        MM_TAB = mmVisibleCats(MM_COUNTRY.country)[0] || 'liquidity';
        MM_CHART = null;
    } catch (err) {
        if (host) host.innerHTML = `<div class="mm-overlay"><p class="fin-p">${finEsc(err.message)}</p>
            <button class="mm-close" data-mm-close="1">✕</button></div>`;
        return;
    }
    mmPaint();
};

// === 야간 위성 베이스맵 ====================================================
//
// 매크로 지도는 벡터 베이스맵(worldBaseLayers) 대신 NASA 의 VIIRS Black Marble
// 야간광 타일을 깐다 -- 우주에서 밤의 지구를 본 그림. 평면 MapView 이므로
// EPSG:3857 타일이 그대로 맞는다 (_GlobeView 였다면 래스터가 구부러지지 않아
// 불가능했다).
//
// 타일은 NASA 에 직접 붙지 않는다. 브라우저가 gibs.earthdata.nasa.gov 에 닿는지에
// 그림이 통째로 걸리면 안 된다 -- 사내망 차단, 광고 차단기, 임베드 CSP 어느
// 하나만 걸려도 지도가 검게 남는다. 두 단계로 읽는다:
//
//   z0-5  → public/night/ 에 커밋해 둔 정적 타일 (tools/ops/fetch_night_tiles.py).
//           세계 지도 화면 전체가 여기서 나오므로 외부 의존이 아예 없다.
//   그 위 → /api/night-tile 워커 프록시 (엣지 캐시). 확대했을 때만 탄다.
//
// Black Marble 은 연간 합성이라 내용이 바뀌지 않는다. 그래서 받아 두는 게 맞다.
//
// 남극은 소스에서 빼는 게 아니라 타일 extent 로 잘라 낸다: Black Marble 은 극지
// 타일도 내려주지만 야간광이 없어 검은 띠만 남는다.
// 되돌리기 스위치. 야간광이 마음에 안 들거나 타일 경로가 통째로 죽었을 때,
// 배포를 되돌리지 않고 예전 벡터 베이스맵으로 돌아갈 수 있어야 한다.
//
//   ?night=off  → 이 브라우저에서 끈다 (선택이 localStorage 에 남는다)
//   ?night=on   → 다시 켠다
//
// 기본값은 켜짐. 끄면 매크로 지도는 다른 화면과 같은 worldBaseLayers 로 돌아가고
// 핀 색도 예전 회색·하늘색으로 돌아간다.
const MM_NIGHT_KEY = 'mm.night';
const mmNightEnabled = () => {
    try {
        const q = new URLSearchParams(location.search).get('night');
        if (q === 'off' || q === '0') { localStorage.setItem(MM_NIGHT_KEY, 'off'); return false; }
        if (q === 'on' || q === '1') { localStorage.removeItem(MM_NIGHT_KEY); return true; }
        return localStorage.getItem(MM_NIGHT_KEY) !== 'off';
    } catch (_) {
        return true;   // 사생활 보호 모드 등 localStorage 가 막힌 브라우저
    }
};

// 받아 두는 타일은 상류 그대로 png 다 (fetch_night_tiles.py). 프록시 경로의
// .jpg 는 경로 표기일 뿐이고, 실제 Content-Type 은 워커가 상류에서 물려준다.
const MM_NIGHT_LOCAL_URL = (z, y, x) => `/public/night/${z}/${y}/${x}.png`;
const MM_NIGHT_PROXY_URL = (z, y, x) => `/api/night-tile/${z}/${y}/${x}.jpg`;

// 받아 둔 타일이 있는지는 매니페스트 한 장으로 판단한다. 그냥 타일부터 찔러
// 보면 안 되는 이유: wrangler 의 not_found_handling 이 single-page-application
// 이라 없는 경로가 404 가 아니라 index.html 200 으로 돌아온다. 그러면 타일마다
// HTML 을 한 장씩 받아 이미지 디코드 실패로 버리는 낭비가 된다.
// (fetch_night_tiles.py 가 다 받은 뒤 manifest.json 을 쓴다.)
let MM_NIGHT_LOCAL_MAX_Z = -1;          // -1 = 받아 둔 타일 없음
let MM_NIGHT_LOCAL_PROMISE = null;

const mmNightLocalReady = () => {
    if (!MM_NIGHT_LOCAL_PROMISE) {
        MM_NIGHT_LOCAL_PROMISE = fetch('/public/night/manifest.json', { cache: 'no-cache' })
            .then((res) => (res.ok ? res.json() : null))
            .then((doc) => {
                const z = Number(doc && doc.max_zoom);
                MM_NIGHT_LOCAL_MAX_Z = Number.isFinite(z) ? z : -1;
            })
            .catch(() => { MM_NIGHT_LOCAL_MAX_Z = -1; });
    }
    return MM_NIGHT_LOCAL_PROMISE;
};

// 두 경로를 순서대로 시도해야 해서 URL 템플릿(data)이 아니라 getTileData 를 쓴다.
// BitmapLayer 는 HTMLImageElement 를 그대로 받는다.
const mmLoadTileImage = (url, signal) => new Promise((resolve, reject) => {
    const img = new Image();
    img.decoding = 'async';
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(url));
    if (signal) {
        signal.addEventListener('abort', () => {
            img.src = '';           // 진행 중인 요청을 끊는다
            reject(new Error('aborted'));
        }, { once: true });
    }
    img.src = url;
});

// mmNightBaseLayers draws every tile twice -- once plain, once as the
// additive-blend "boost" layer (CLAUDE.md, 2026-09-04 가산 합성 결정). Each is
// its own deck.gl TileLayer, so without this cache every visible tile was
// decoded TWICE (two separate <img> elements, two async image decodes) for
// identical bytes -- real, doubled CPU work on exactly the content that
// dominates first paint ("지도 로딩이 너무 늦다", 2026-10-16). Cached by
// z/y/x, shared across both layers; a tile that fails is evicted so it gets
// retried on the next request rather than staying permanently broken.
const MM_NIGHT_TILE_CACHE = new Map();

const mmNightTileData = async ({ index }) => {
    const { x, y, z } = index;
    const key = `${z}/${y}/${x}`;
    const cached = MM_NIGHT_TILE_CACHE.get(key);
    if (cached) return cached;
    const promise = (async () => {
        await mmNightLocalReady();
        if (z <= MM_NIGHT_LOCAL_MAX_Z) {
            try {
                return await mmLoadTileImage(MM_NIGHT_LOCAL_URL(z, y, x));
            } catch (_) {
                // 아직 받아 두지 않았거나 그 줌만 빠진 경우. 프록시로 넘어간다.
            }
        }
        return mmLoadTileImage(MM_NIGHT_PROXY_URL(z, y, x));
    })();
    promise.catch(() => { MM_NIGHT_TILE_CACHE.delete(key); });
    MM_NIGHT_TILE_CACHE.set(key, promise);
    return promise;
};
const MM_NIGHT_EXTENT = [-180, -58, 180, 84];

// 남극을 잘라 낸 자리(-58°)에서 위성 사진이 끊긴다. 그 아래 바다색이 사진 속
// 바다와 조금이라도 다르면 가로줄이 하나 그어진 것처럼 보인다. 두 번은 눈대중으로
// 색을 골라 봤고 두 번 다 어긋났다 (2026-09-04). 추측을 그만두고 실제 타일에서
// 읽는다: 남빙양 한복판 타일의 픽셀을 재서 그 색을 그대로 바다로 쓴다.
//
// 기본값은 읽기 전에 쓰는 값이다. 측정이 끝나면 덮인다.
let MM_NIGHT_SEA = [16, 20, 48, 255];
// 페이드는 사진 쪽을 지운다. 마지막 3°에 걸쳐 사진을 바다색으로 덮어 두면,
// 색이 조금 어긋나도 경계가 선으로 보이지 않는다. 3° 위(-55°)면 티에라델푸에고
// 남단만 살짝 걸린다 -- 더 넓히면 남미 끝의 불빛이 지워진다.
const MM_NIGHT_FADE_FROM = -55;

// 타일이 끝내 오지 않을 때(오프라인·GIBS 장애·CSP)를 위한 스위치. 실패가 쌓이면
// 벡터 실루엣으로 내려앉고, 지도는 여전히 클릭 가능한 상태로 남는다.
let MM_NIGHT_TILES = true;
let MM_NIGHT_TILE_ERRORS = 0;

// 같은 타일을 두 번 그린다: 한 번은 그대로, 한 번은 가산 합성으로 위에 얹는다.
// 이게 육지의 어두운 청회색까지 같이 들어올려 지구가 보라빛으로 뜨는 것은 맞다.
// 한 번 순수 대비(캔버스 필터)로 바꿔 봤는데 -- 육지는 검게 눌리고 불빛만 남아
// 원본에 가까웠지만, 화면이 너무 비어 보였다. 사용자가 보라빛 쪽을 택했다
// (2026-09-04). 세기는 MM_NIGHT_BOOST 하나로 조절한다: 0 이면 원본 그대로.
const MM_NIGHT_BOOST = 0.85;

const mmNightTileLayer = (boost = false) => new deck.TileLayer({
    id: boost ? 'macro-night-tiles-boost' : 'macro-night-tiles',
    getTileData: mmNightTileData,
    tileSize: 256,
    // 이 야간광 합성은 z1-8 만 발행된다. z0 을 부르면 상류가 404 다.
    minZoom: 1,
    maxZoom: 8,
    extent: MM_NIGHT_EXTENT,
    refinementStrategy: 'best-available',
    pickable: false,
    opacity: boost ? MM_NIGHT_BOOST : 1,
    // 가산 합성 파라미터는 luma v9 표기. 이름이 안 먹는 번들에서도 최악이 그냥
    // 한 겹 더 덮이는 것이라 그림은 여전히 밝아진다.
    parameters: boost ? {
        blend: true,
        blendColorSrcFactor: 'src-alpha',
        blendColorDstFactor: 'one',
        blendColorOperation: 'add',
        blendAlphaSrcFactor: 'one',
        blendAlphaDstFactor: 'one',
        blendAlphaOperation: 'add',
    } : undefined,
    onTileError: () => {
        if (boost) return;   // 실패는 한 번만 센다
        MM_NIGHT_TILE_ERRORS += 1;
        // 한두 장은 늘 흔들린다. 여섯 장이 연달아 실패하면 소스 자체가 없는 것.
        if (MM_NIGHT_TILE_ERRORS >= 6 && MM_NIGHT_TILES) {
            MM_NIGHT_TILES = false;
            mmDrawMap();
        }
    },
    renderSubLayers: (props) => {
        const bbox = props.tile.boundingBox;
        if (!props.data || !bbox) return null;
        return new deck.BitmapLayer(props, {
            data: null,
            image: props.data,
            bounds: [bbox[0][0], bbox[0][1], bbox[1][0], bbox[1][1]],
        });
    },
});

// 경계용 세로 그라디언트 한 장. 캔버스로 즉석에서 만든다 -- 이미지 파일을
// 하나 더 두고 관리할 만한 물건이 아니다.
let MM_NIGHT_FADE_IMG = null;
const mmNightFadeImage = () => {
    if (MM_NIGHT_FADE_IMG) return MM_NIGHT_FADE_IMG;
    const cv = document.createElement('canvas');
    cv.width = 1;
    cv.height = 128;
    const ctx = cv.getContext('2d');
    const [r, g, b] = MM_NIGHT_SEA;
    const grad = ctx.createLinearGradient(0, 0, 0, 128);
    // 위는 투명(사진 그대로), 아래로 갈수록 바다색으로 덮인다. 경계에 닿을 때는
    // 이미 바다색이므로, 그 아래 바다와 이어져 선이 생기지 않는다.
    grad.addColorStop(0, `rgba(${r}, ${g}, ${b}, 0)`);
    grad.addColorStop(1, `rgba(${r}, ${g}, ${b}, 1)`);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 1, 128);
    MM_NIGHT_FADE_IMG = cv;
    return cv;
};

// 남빙양 한복판(z2 · 남태평양) 타일에서 바다 픽셀을 읽어 바다색을 맞춘다.
// 화면에는 가산 합성이 한 겹 더 얹히므로 그만큼 곱해 준다 -- 그래야 사진 속
// 바다와 사진 밖 바다가 같은 색이 된다.
let MM_SEA_CALIBRATED = false;
const mmCalibrateSea = async () => {
    if (MM_SEA_CALIBRATED) return;
    MM_SEA_CALIBRATED = true;
    try {
        const img = await mmLoadTileImage(MM_NIGHT_PROXY_URL(2, 2, 0));
        const cv = document.createElement('canvas');
        cv.width = 256;
        cv.height = 256;
        const ctx = cv.getContext('2d', { willReadFrequently: true });
        ctx.drawImage(img, 0, 0, 256, 256);
        // 타일 왼쪽 아래 = 남위 50°대의 남태평양. 육지가 없는 자리다.
        const d = ctx.getImageData(4, 232, 24, 20).data;
        let r = 0, g = 0, b = 0, n = 0;
        for (let i = 0; i < d.length; i += 4) { r += d[i]; g += d[i + 1]; b += d[i + 2]; n += 1; }
        const k = 1 + MM_NIGHT_BOOST;
        const px = (v) => Math.round(Math.min(255, (v / n) * k));
        MM_NIGHT_SEA = [px(r), px(g), px(b), 255];
        MM_NIGHT_FADE_IMG = null;       // 새 색으로 다시 만든다
        // 캔버스 뒤 배경(사진도 바다 사각형도 없는 자리)까지 같은 색으로.
        const hex = `#${MM_NIGHT_SEA.slice(0, 3).map((v) => v.toString(16).padStart(2, '0')).join('')}`;
        const host = (typeof mapContainer !== 'undefined' && mapContainer) || document.getElementById('map');
        if (host) {
            host.style.background = hex;
            const cnv = host.querySelector('canvas');
            if (cnv) cnv.style.background = hex;
        }
        if (document.body.classList.contains('macro-mode')) mmDrawMap();
    } catch (_) {
        // 타일을 못 읽으면 기본값 그대로 간다. 경계가 약간 보일 뿐이다.
    }
};

/**
 * 바다(검은 하늘) → 대륙 실루엣 → 야간광 타일 → 국경선.
 *
 * 실루엣을 타일 밑에 먼저 까는 이유: 타일은 비동기로 채워지고, 그동안 화면이
 * 완전한 검정이면 지도가 죽은 것처럼 보인다. 타일이 덮으면 보이지 않는다.
 */
const mmNightBaseLayers = () => {
    const layers = [
        new SolidPolygonLayer({
            id: 'macro-night-sea',
            // 사진이 덮는 구간만이 아니라 세계 전체를 덮는다. 그러지 않으면
            // 사진 밖이 캔버스 배경(거의 검정)으로 남아 경계가 드러난다.
            data: [[[-180, -85], [180, -85], [180, 85], [-180, 85]]],
            getPolygon: (d) => d,
            filled: true,
            stroked: false,
            pickable: false,
            getFillColor: MM_NIGHT_SEA,
        }),
        new GeoJsonLayer({
            id: 'macro-night-land',
            data: worldGeo(),
            stroked: false,
            filled: true,
            pickable: false,
            getFillColor: MM_NIGHT_TILES ? [11, 16, 26, 255] : [16, 22, 34, 255],
        }),
    ];
    // TileLayer/BitmapLayer 는 deck 스크립팅 번들에 들어 있지만, 번들이 바뀌어
    // 빠지면 조용히 빈 지도가 된다. 없으면 벡터 실루엣으로 간다.
    if (MM_NIGHT_TILES && deck.TileLayer && deck.BitmapLayer) {
        layers.push(mmNightTileLayer(), mmNightTileLayer(true));
        // 사진이 끊기는 자리를 덮는 페이드. 타일 위, 국경선 아래.
        if (deck.BitmapLayer) {
            layers.push(new deck.BitmapLayer({
                id: 'macro-night-south-fade',
                image: mmNightFadeImage(),
                bounds: [-180, MM_NIGHT_EXTENT[1], 180, MM_NIGHT_FADE_FROM],
                pickable: false,
            }));
        }
    } else {
        MM_NIGHT_TILES = false;
    }
    layers.push(new GeoJsonLayer({
        id: 'macro-night-borders',
        data: worldGeo(),
        stroked: true,
        filled: false,
        pickable: false,
        lineWidthMinPixels: 0.6,
        // 위성 사진 위에서 국경선은 안내선이지 그림이 아니다. 타일이 없을 때만
        // 대륙 형태를 대신 읽어야 하므로 진해진다.
        getLineColor: MM_NIGHT_TILES ? [122, 156, 200, 38] : [122, 156, 200, 130],
    }));
    return layers;
};

// 휠·드래그로 들어온 새 시점. 이걸 받아 두지 않으면 deck 은 통제된 viewState 를
// 그대로 다시 그려서, 확대·이동이 통째로 먹지 않는다 (2026-09-04 확인 -- 매크로
// 지도만 onViewStateChange 가 없었다). 지도가 좌우로 이어져 있으므로 줌 범위는
// 다른 화면과 같은 값을 쓴다.
const mmViewStateChange = ({ viewState }) => {
    currentViewState = clampGlobeView(viewState);
    deckgl.setProps({ viewState: currentViewState });
};

const mmDrawMap = () => {
    const rows = (MM_INDEX?.countries_index || []).filter((c) => c.coords);
    const night = mmNightEnabled();
    deckgl.setProps({
        // 지도를 좌우로 이어 붙인다. 한 번 꺼 봤더니(대륙을 한 번씩만) 세계가
        // 판 가운데 작게 뜨고 좌우가 검게 남았다 -- 사용자가 이어 붙인 쪽을
        // 택했다 (2026-09-04). 이어 붙이면 어느 줌에서도 가로가 꽉 찬다.
        views: [new MapView({ id: 'map', controller: true, repeat: true })],
        viewState: currentViewState,
        controller: { dragRotate: false, touchRotate: false },
        onViewStateChange: mmViewStateChange,
        onHover: null,
        getTooltip: ({ object }) => object && object.name_ko
            ? { html: `<div class="mm-tip">${finEsc(object.name_ko)}${object.benchmark ? ' · 벤치마크' : ''}</div>` }
            : null,
        onClick: ({ object }) => { if (object && object.iso3) mmOpenCountry(object.iso3); },
        layers: [
            ...(night ? mmNightBaseLayers() : worldBaseLayers({ id: 'macro' })),
            // 도시 불빛 위에서 회색 점은 그냥 사라진다. 헤일로를 한 겹 먼저 깔아
            // 마커가 스스로 빛나는 것처럼 보이게 한다 -- 픽킹은 위의 점만 받는다.
            // 벡터 베이스맵으로 돌아갔을 때는 필요 없다 (data 를 비운다).
            new ScatterplotLayer({
                id: 'macro-pin-glow',
                data: night ? rows : [],
                pickable: false,
                stroked: false,
                filled: true,
                radiusMinPixels: 20,
                radiusMaxPixels: 58,
                getPosition: (d) => [d.coords.lon, d.coords.lat],
                getRadius: (d) => d.benchmark ? 520000 : 380000,
                getFillColor: (d) => d.benchmark ? [56, 189, 248, 52] : [255, 197, 120, 42],
            }),
            new ScatterplotLayer({
                id: 'macro-pins',
                data: rows,
                pickable: true,
                stroked: true,
                filled: true,
                opacity: 0.95,
                radiusMinPixels: night ? 7 : 9,
                radiusMaxPixels: night ? 22 : 26,
                lineWidthMinPixels: night ? 1.5 : 2,
                getPosition: (d) => [d.coords.lon, d.coords.lat],
                // The benchmark is the one everything else is read against, so
                // it is the only marker that differs.
                getRadius: (d) => (d.benchmark ? 200000 : 130000) * (night ? 1 : 1.15),
                // 위성 야간광이 호박색이라 마커도 같은 온도로 맞춘다. 벤치마크만
                // 찬 하늘색으로 떨어뜨려 한눈에 갈린다. 벡터로 돌아가면 예전 팔레트.
                getFillColor: (d) => (night
                    ? (d.benchmark ? [125, 211, 252, 245] : [255, 224, 170, 225])
                    : (d.benchmark ? [56, 189, 248, 230] : [148, 163, 184, 200])),
                getLineColor: (d) => (night
                    ? (d.benchmark ? [255, 255, 255, 235] : [255, 236, 200, 110])
                    : (d.benchmark ? [255, 255, 255, 230] : [255, 255, 255, 120])),
                updateTriggers: { getFillColor: night, getLineColor: night, getRadius: night },
                autoHighlight: true,
                highlightColor: [186, 230, 253, 235],
            }),
        ],
    });
};

const renderMacroMonitor = async () => {
    currentCommodity = 'macro_monitor';
    stopTradeAnim();
    stopRotation();
    document.body.classList.remove('trade-map-mode', 'shipping-mode', 'finance-mode');
    document.body.classList.add('macro-mode');
    // 캔버스 뒤 배경색은 야간광일 때만 검게 간다 (킬 스위치로 꺼지면 예전 그대로).
    document.body.classList.toggle('macro-night', mmNightEnabled());
    togglePanels({ left: false, right: false, chart: false, map: true });
    if (mapContainer) {
        mapContainer.style.display = 'block';
        mapContainer.style.pointerEvents = 'auto';
    }

    let host = document.getElementById('macro-layer');
    if (!host) {
        host = document.createElement('div');
        host.id = 'macro-layer';
        (mapContainer || document.body).appendChild(host);
        host.addEventListener('click', (e) => {
            const t = e.target instanceof Element ? e.target : null;
            if (!t) return;
            if (t.closest('[data-mm-close]')) { MM_COUNTRY = null; MM_CHART = null; mmPaint(); return; }
            if (t.closest('[data-mm-chart-close]')) { MM_CHART = null; mmPaint(); return; }
            const fold = t.closest('[data-mm-fomc-toggle]');
            if (fold) {
                MM_FOMC_OPEN = !MM_FOMC_OPEN;
                fold.setAttribute('aria-expanded', String(MM_FOMC_OPEN));
                const card = fold.closest('.mm-fomc-fold');
                if (card) {
                    card.classList.toggle('is-open', MM_FOMC_OPEN);
                    const detailEl = card.querySelector('.mm-fomc-detail');
                    if (detailEl) detailEl.hidden = !MM_FOMC_OPEN;
                }
                return;
            }
            const tab = t.closest('[data-mm-tab]');
            if (tab) { MM_TAB = tab.getAttribute('data-mm-tab'); MM_CHART = null; mmPaint(); return; }
            const chip = t.closest('[data-mm-chip]');
            if (chip) {
                const id = chip.getAttribute('data-mm-chip');
                MM_CHART = (MM_CHART && MM_CHART.indicatorId === id)
                    ? null : { indicatorId: id, window: '5y', view: null, mode: null };
                const ind = (MM_COUNTRY?.country?.indicators || []).find((row) => row.id === id);
                if (MM_CHART && mmIsCpiStructureIndicator(ind)) {
                    mmEnsureCpiStructure(ind).catch(() => {});
                }
                mmPaint();
                return;
            }
            const cpiItem = t.closest('[data-mm-cpi-item]');
            if (cpiItem && MM_CHART) {
                MM_CHART.cpiItemId = cpiItem.getAttribute('data-mm-cpi-item');
                MM_CHART.view = 'movers';
                mmPaint();
                return;
            }
            const win = t.closest('[data-mm-window]');
            if (win && MM_CHART) { MM_CHART.window = win.getAttribute('data-mm-window'); mmPaint(); return; }
            const hp = t.closest('[data-mm-heat-period]');
            if (hp && MM_CHART) { MM_HEAT_PERIOD = hp.getAttribute('data-mm-heat-period'); mmPaint(); return; }
            const hs = t.closest('[data-mm-heat-stock]');
            if (hs && MM_CHART) {
                const sym = hs.getAttribute('data-mm-heat-stock');
                MM_HEAT_STOCK = MM_HEAT_STOCK === sym ? null : sym;
                mmPaint();
                const panel = document.querySelector('.mm-stock-panel');
                if (panel) panel.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
                return;
            }
            if (t.closest('[data-mm-heat-stock-close]') && MM_CHART) { MM_HEAT_STOCK = null; mmPaint(); return; }
            const sr = t.closest('[data-mm-stock-range]');
            if (sr && MM_CHART) { MM_STOCK_RANGE = sr.getAttribute('data-mm-stock-range'); mmPaint(); return; }
            const vw = t.closest('[data-mm-view]');
            if (vw && MM_CHART) { MM_CHART.view = vw.getAttribute('data-mm-view'); mmPaint(); return; }
            const mb = t.closest('[data-mm-mover-basis]');
            if (mb && MM_CHART) { MM_CHART.moverBasis = mb.getAttribute('data-mm-mover-basis'); mmPaint(); return; }
            const cr = t.closest('[data-mm-cpi-rank]');
            if (cr && MM_CHART) { MM_CHART.cpiRank = cr.getAttribute('data-mm-cpi-rank'); mmPaint(); return; }
            const jm = t.closest('[data-mm-jobs-month]');
            if (jm && MM_CHART) { MM_CHART.jobsMonth = jm.getAttribute('data-mm-jobs-month'); mmPaint(); return; }
            const jb = t.closest('[data-mm-jobs-basis]');
            if (jb && MM_CHART) { MM_CHART.jobsBasis = jb.getAttribute('data-mm-jobs-basis'); mmPaint(); return; }
            const cm = t.closest('[data-mm-cpi-month]');
            if (cm && MM_CHART) { MM_CHART.cpiMonth = cm.getAttribute('data-mm-cpi-month'); mmPaint(); return; }
            const cn = t.closest('[data-mm-cpi-node]');
            if (cn && MM_CHART) {
                const k = Number(cn.getAttribute('data-mm-cpi-node'));
                const open = MM_CHART.cpiOpen || (MM_CHART.cpiOpen = new Set());
                if (open.has(k)) open.delete(k); else open.add(k);
                mmPaint();
                return;
            }
            const cf = t.closest('[data-mm-cpi-flat]');
            if (cf && MM_CHART) { MM_CHART.cpiFlat = cf.getAttribute('data-mm-cpi-flat') === '1'; mmPaint(); return; }
            const ce = t.closest('[data-mm-cpi-expand]');
            if (ce && MM_CHART) {
                const all = ce.getAttribute('data-mm-cpi-expand') === 'all';
                const doc = MM_CPI_CONTRIB[MM_CHART.cpiFile] || {};
                MM_CHART.cpiOpen = new Set(all && doc.nodes ? doc.nodes.map((_, k) => k) : []);
                mmPaint();
                return;
            }
            const md = t.closest('[data-mm-mode]');
            if (md && MM_CHART) { MM_CHART.mode = md.getAttribute('data-mm-mode'); mmPaint(); return; }
            // Swapping headline for core keeps the window, view and YoY/MoM
            // choice -- those are what the reader set up to make the comparison.
            const pr = t.closest('[data-mm-peer]');
            if (pr && MM_CHART) {
                MM_CHART = { ...MM_CHART, indicatorId: pr.getAttribute('data-mm-peer') };
                mmPaint();
                return;
            }
        });
    }

    currentViewState = clampGlobeView({ ...currentViewState, zoom: GLOBE_ZOOM });
    // 바다색은 실제 타일에서 잰다 (한 번). 실패해도 기본값으로 그려진다.
    if (mmNightEnabled()) mmCalibrateSea();

    // 지도(야간광 타일 포함)는 MM_INDEX 가 없어도 그릴 수 있다 -- mmDrawMap 의
    // rows 는 `MM_INDEX?.countries_index || []` 로 이미 비어 있는 경우를
    // 방어한다. 예전에는 /api/macro-monitor 인덱스 응답을 기다린 "다음에" 지도를
    // 그리기 시작해서, 타일 요청 자체가 그 왕복만큼 늦게 시작됐다 ("지도 로딩이
    // 너무 늦다", 2026-10-16) -- 핀 마커만 인덱스가 있어야 찍히지, 베이스맵은
    // 필요 없다. 여기서 먼저 그려서 타일이 인덱스 응답과 동시에 받아지게 하고,
    // 인덱스가 도착하면 같은 mmDrawMap 을 다시 불러 핀을 얹는다.
    mmDrawMap();

    if (!MM_INDEX) {
        host.innerHTML = `<div class="mm-hint">매크로 지표를 받는 중…</div>`;
        try {
            MM_INDEX = await mmFetch(null);
        } catch (err) {
            host.innerHTML = `<div class="mm-hint mm-hint-warn">${finEsc(err.message)}</div>`;
            return;
        }
    }
    MM_COUNTRY = null;
    MM_CHART = null;
    mmDrawMap();
    mmPaint();
};
