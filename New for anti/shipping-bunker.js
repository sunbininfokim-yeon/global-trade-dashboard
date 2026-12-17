// 해운 › 벙커(선박유): 항차 연료비·우회 비용 / 트레이드 흐름 데모 / 시장 데이터.
//
// 연료 소비 기본값은 EMSA MRV 공개 데이터(선종별 해상일당 연료 분위수,
// fueleu_market_v1.json)에서 읽는다. 규제비용은 shipping-regcost.js 엔진을 그대로 쓴다.
// 연료 가격은 가정값이다 -- Platts 등 유료 지수는 싣지 않는다. 트레이드 데모의 회사·계약은 모두 가상이다.
(() => {
  // ------------------------------------------------------------------ 엔진

  const DAY_MS = 86_400_000;
  const HOUR_MS = 3_600_000;
  const round2 = x => Math.round((x + Number.EPSILON) * 100) / 100;

  /** 속도를 바꾸면 하루 소비량은 대략 속도의 세제곱에 비례한다 (해운 관행상 근사). */
  const burnAtSpeed = (refBurn, refSpeed, speed) => refBurn * Math.pow(speed / refSpeed, 3);

  /**
   * 한 방향 항차의 연료량·연료비.
   * ECA 구간 비중만큼은 MGO(0.1%S), 나머지는 VLSFO. 정박 중 연료는 MGO 로 본다(EU 정박 0.1%S 규정 근사).
   */
  const voyageFuel = ({ distanceNm, speedKn, burnPerSeaDay, portDays = 0, portBurnPerDay = 0, ecaSharePct = 0, prices }) => {
    if (!(distanceNm > 0) || !(speedKn > 0) || !(burnPerSeaDay > 0)) throw new Error('거리·속도·소비량은 0보다 커야 합니다');
    const seaDays = distanceNm / (speedKn * 24);
    const seaFuel = seaDays * burnPerSeaDay;
    const eca = Math.min(Math.max(ecaSharePct, 0), 100) / 100;
    const mgoT = seaFuel * eca + portDays * portBurnPerDay;
    const vlsfoT = seaFuel * (1 - eca);
    const costUsd = vlsfoT * prices.vlsfo + mgoT * prices.mgo;
    return { seaDays, portDays, totalDays: seaDays + portDays, vlsfoT, mgoT, fuelT: vlsfoT + mgoT, costUsd, costPerDayUsd: costUsd / (seaDays + portDays) };
  };

  /** 우회: 추가 거리만큼 더 걷는 날수와 연료·연료비. */
  const detourExtra = ({ extraNm, speedKn, burnPerSeaDay, priceUsd }) => {
    const days = extraNm / (speedKn * 24);
    const fuelT = days * burnPerSeaDay;
    return { days, fuelT, costUsd: fuelT * priceUsd };
  };

  /** 주유지 비교: 연료값 + 들르느라 더 쓰는 연료(이탈 거리)를 합친 실제 비용. */
  const bunkerPortCost = ({ qtyT, priceUsd, deviationNm = 0, speedKn, burnPerSeaDay, portFeeUsd = 0 }) => {
    const devFuel = deviationNm > 0 ? deviationNm / (speedKn * 24) * burnPerSeaDay : 0;
    return { fuelBill: qtyT * priceUsd, deviationCost: devFuel * priceUsd, portFeeUsd, total: qtyT * priceUsd + devFuel * priceUsd + portFeeUsd };
  };

  // 약관(GT&C) 계산 -- 수치 예시는 Fratelli Cosulich GT&C (Edition January 2026) 에서 읽음
  const addDays = (d, n) => new Date(d.getTime() + n * DAY_MS);
  const addMonths = (d, n) => {
    const r = new Date(d.getTime());
    const day = r.getUTCDate();
    r.setUTCDate(1);
    r.setUTCMonth(r.getUTCMonth() + n);
    r.setUTCDate(Math.min(day, new Date(Date.UTC(r.getUTCFullYear(), r.getUTCMonth() + 1, 0)).getUTCDate()));
    return r;
  };
  const localDay = (d, tz) => {
    const parts = new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', weekday: 'short' }).formatToParts(d);
    const get = t => (parts.find(p => p.type === t) || {}).value || '';
    return { ymd: `${get('year')}-${get('month')}-${get('day')}`, weekday: ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].indexOf(get('weekday')) };
  };

  /** ETA 기준 통지 마감. 토·일·공휴일 시간은 세지 않고 거슬러 올라간다 (약관 6.1 방식). */
  const noticeDeadline = (eta, hours, { excludeWeekends = true, holidays = [], tz = 'UTC' } = {}) => {
    const skip = new Set(holidays);
    let t = eta.getTime();
    let counted = 0;
    for (let i = 0; i < 24 * 60 && counted < hours; i++) {
      t -= HOUR_MS;
      if (!excludeWeekends) { counted++; continue; }
      const { ymd, weekday } = localDay(new Date(t), tz);
      if (weekday === 0 || weekday === 6 || skip.has(ymd)) continue;
      counted++;
    }
    return new Date(t);
  };

  const claimDeadlines = (deliveredAt, g) => ({
    qualityNoticeBy: addDays(deliveredAt, g.quality_notice_days),
    qualityFullClaimBy: g.quality_full_claim_days != null ? addDays(deliveredAt, g.quality_full_claim_days) : null,
    suitBy: g.suit_time_bar_months != null ? addMonths(deliveredAt, g.suit_time_bar_months) : null,
    paymentDue: addDays(deliveredAt, g.payment_days)
  });

  /** back-to-back: 매도(선주에게 준 조건)가 매수(공급자에게 받은 조건)보다 우리에게 불리한 항목. */
  const termMismatches = (buy, sell) => {
    const out = [];
    const gt = (a, b) => a != null && b != null && a > b;
    if (gt(sell.quality_notice_days, buy.quality_notice_days))
      out.push({ term: '품질 클레임 통지 기간', buy: `${buy.quality_notice_days}일`, sell: `${sell.quality_notice_days}일`,
        risk: `인도 후 ${buy.quality_notice_days + 1}~${sell.quality_notice_days}일째 들어온 클레임은 공급자에게 넘길 수 없다` });
    if (gt(buy.qty_tolerance_pct, sell.qty_tolerance_pct))
      out.push({ term: '수량 허용오차', buy: `±${buy.qty_tolerance_pct}%`, sell: `±${sell.qty_tolerance_pct}%`,
        risk: '공급자가 오차 안에서 적게 실어도 선주에게는 약속 위반이 될 수 있다' });
    if (gt(sell.suit_time_bar_months, buy.suit_time_bar_months))
      out.push({ term: '제소 기한', buy: `${buy.suit_time_bar_months}개월`, sell: `${sell.suit_time_bar_months}개월`, risk: '공급자 쪽 권리가 먼저 소멸한다' });
    if (gt(sell.liability_cap_usd, buy.liability_cap_usd))
      out.push({ term: '책임 한도', buy: `$${buy.liability_cap_usd.toLocaleString()}`, sell: `$${sell.liability_cap_usd.toLocaleString()}`, risk: '차액만큼 우리가 떠안는다' });
    if (gt(sell.payment_days, buy.payment_days))
      out.push({ term: '지불 기일', buy: `${buy.payment_days}일`, sell: `${sell.payment_days}일`,
        risk: `${sell.payment_days - buy.payment_days}일 동안 공급자 대금을 먼저 대야 한다 (운전자금)` });
    return out;
  };

  /** 연체 이자: 30일당 p% 복리, 30일 미만 구간은 비례 복리로 근사. */
  const overdueInterest = (principal, daysLate, pctPer30d) =>
    daysLate <= 0 ? 0 : round2(principal * (Math.pow(1 + pctPer30d / 100, daysLate / 30) - 1));

  /** 취소 청구액: MT당 취소료 + 재판매 손실 (약관 15.1 방식). */
  const cancellationClaim = (qtyT, feePerT, contractPrice, resalePrice) =>
    round2(qtyT * feePerT + qtyT * Math.max(0, contractPrice - resalePrice));

  /** 신용 검사: 기존 노출 + 신규 매도가 한도 안인가. 한도가 없으면 승인 필요. */
  const creditCheck = (exposure, newAmount, limit) => {
    if (!(limit > 0)) return { ok: false, utilisationPct: null };
    const after = exposure + newAmount;
    return { ok: after <= limit, utilisationPct: round2(after / limit * 100) };
  };

  /** 장외 스왑: 매수(고정가 지불·월평균 수취) 쪽이 받는 금액. 음수면 지불. */
  const swapSettlement = (side, fixedPrice, monthlyAverage, qtyT) =>
    round2((side === 'buy' ? 1 : -1) * (monthlyAverage - fixedPrice) * qtyT);

  /** 물리 거래 손익 + 헤지 손익. 매도 가격이 지수 연동이면 월평균이 바뀔 때 마진이 흔들리고 스왑이 그걸 상쇄한다. */
  const dealPnl = ({ qtyT, buyPrice, sellPrice, hedge }) => {
    const physical = round2(qtyT * (sellPrice - buyPrice));
    const hedgePnl = hedge ? swapSettlement(hedge.side, hedge.fixed, hedge.average, hedge.qtyT) : 0;
    return { physical, hedge: hedgePnl, total: round2(physical + hedgePnl) };
  };

  // 역내 아시아 허브 항만 좌표 (공개 지도 기준 대략 위치, 소수 둘째 자리)
  const HUB_COORDS = {
    busan: [35.10, 129.04], shanghai: [30.62, 122.07], ningbo: [29.93, 121.88], qingdao: [36.02, 120.25],
    shenzhen: [22.50, 113.88], guangzhou: [22.70, 113.65], hong_kong: [22.33, 114.12], singapore: [1.26, 103.82],
    port_klang: [3.00, 101.37], tanjung_pelepas: [1.36, 103.55], kaohsiung: [22.60, 120.28], tokyo: [35.60, 139.80],
    cai_mep: [10.53, 107.03], laem_chabang: [13.08, 100.88]
  };
  // 대권거리는 육지를 돌아가는 실제 항로보다 짧다. 역내 아시아 항로의 우회 계수로 1.1 을 쓴다 (근사: 부산–상하이·상하이–싱가포르는 공개 항해거리와 5% 안, 부산–도쿄처럼 해협을 돌아가는 구간은 15% 가까이 짧게 나옴).
  const SEA_ROUTE_FACTOR = 1.1;
  const greatCircleNm = ([lat1, lon1], [lat2, lon2]) => {
    const r = Math.PI / 180;
    const dLat = (lat2 - lat1) * r, dLon = (lon2 - lon1) * r;
    const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dLon / 2) ** 2;
    return 2 * 3440.065 * Math.asin(Math.sqrt(h));
  };
  const seaDistanceNm = (a, b) => {
    if (!HUB_COORDS[a] || !HUB_COORDS[b]) throw new Error(`알 수 없는 항만: ${a}, ${b}`);
    return greatCircleNm(HUB_COORDS[a], HUB_COORDS[b]) * SEA_ROUTE_FACTOR;
  };
  /** 기항 순서대로 도는 루프(마지막 항에서 첫 항으로 돌아옴)의 총거리. */
  const loopDistanceNm = ports => ports.reduce((sum, p, i) => sum + seaDistanceNm(p, ports[(i + 1) % ports.length]), 0);

  /**
   * 봉쇄 캐스케이드의 연료 환산.
   * trades: 우회 영향 항로 [{ id, name_ko, additional_teu, intensityLow, intensityHigh, seaShare }]
   *   intensity = TEU 선복 1개가 해상에서 하루 태우는 연료 (t/TEU/일) = 선박 하루 소비 ÷ 선박 TEU
   * month: 캐스케이드 한 달 { demand_gap_teu, idle_used_teu, deliveries_used_teu, pulled_by_donor_teu, intra_asia_capacity_change_pct }
   * 그 달에 메운 선복(demand_gap)을 항로별 추가 선복 비중대로 나눠 연료로 바꾼다.
   */
  const DAYS_PER_MONTH = 30.4;
  const cascadeFuel = ({ trades, totalAdditionalTeu, month }) => {
    const gap = month.demand_gap_teu || 0;
    const rows = trades.map(t => {
      const teu = totalAdditionalTeu > 0 ? gap * t.additional_teu / totalAdditionalTeu : 0;
      const k = teu * DAYS_PER_MONTH * t.seaShare;
      return { id: t.id, name_ko: t.name_ko, teu, fuelLow: k * t.intensityLow, fuelHigh: k * t.intensityHigh };
    });
    const fuelLow = rows.reduce((s, r) => s + r.fuelLow, 0);
    const fuelHigh = rows.reduce((s, r) => s + r.fuelHigh, 0);
    // 유휴선·신조선이 메운 몫은 원래 연료를 쓰지 않던 배 → 세계 전체로도 순증.
    // 다른 항로에서 빼 온 몫은 그 항로에서 쓰던 연료가 옮겨 온 것.
    const fresh = (month.idle_used_teu || 0) + (month.deliveries_used_teu || 0);
    const freshShare = gap > 0 ? Math.min(1, fresh / gap) : 0;
    const donors = month.pulled_by_donor_teu || {};
    return {
      gapTeu: gap, rows, fuelLow, fuelHigh, freshShare,
      netNewLow: fuelLow * freshShare, netNewHigh: fuelHigh * freshShare,
      movedLow: fuelLow * (1 - freshShare), movedHigh: fuelHigh * (1 - freshShare),
      intraAsiaPulledTeu: donors.intra_asia || 0,
      intraAsiaChangePct: month.intra_asia_capacity_change_pct || 0
    };
  };

  const engine = {
    cascadeFuel, DAYS_PER_MONTH,
    HUB_COORDS, SEA_ROUTE_FACTOR, greatCircleNm, seaDistanceNm, loopDistanceNm,
    burnAtSpeed, voyageFuel, detourExtra, bunkerPortCost, noticeDeadline, claimDeadlines, termMismatches,
    overdueInterest, cancellationClaim, creditCheck, swapSettlement, dealPnl, addMonths
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = engine;
  if (typeof window === 'undefined') return;

  // ------------------------------------------------------------------ 화면

  const FUELEU_URL = '/public/data/fueleu_market_v1.json';
  const ROUTES_URL = '/public/data/shipping_capacity_v1.json';
  // 선박유 기본값 = 브렌트 연동 추정 (무료로 받을 수 있는 벙커 시세가 없어서). 독자가 바꿔 넣을 수 있다.
  // 배율 = G20 VLSFO 연평균 ÷ 브렌트 연평균 (Ship & Bunker 연간 분석, 브렌트는 FRED/EIA):
  //   2024 $626 ÷ $80.53 = 7.77, 2025 $535 ÷ $69.10 = 7.74, 2026(연중) $829 ÷ $96.44 = 8.60 → 평균 8.04.
  //   더하는 스프레드($29~122/t)보다 곱하는 배율(7.7~8.6)이 덜 흔들려서 배율을 쓴다.
  // MGO는 2025년 한 해만 확인(G20 MGO $754 ÷ $69.10 = 10.91). HSFO는 이전 가정의 VLSFO 대비 비율 0.80.
  const BRENT_LINK = { vlsfo: 8.04, mgo: 10.91, hsfoPerVlsfo: 0.8 };
  const PRICE_DEFAULTS = { vlsfo: 560, mgo: 720, hsfo: 450, basis: 'fallback', brent: null };
  const round5 = x => Math.round(x / 5) * 5;
  const pricesReady = (typeof fetch === 'function'
    ? fetch('/public/data/oil_balance_v1.json', { cache: 'no-cache' }).then(r => (r.ok ? r.json() : null))
    : Promise.resolve(null))
    .then(d => {
      const b = d?.brent_last;
      if (!b || !Number.isFinite(Number(b.value))) return;
      PRICE_DEFAULTS.vlsfo = round5(b.value * BRENT_LINK.vlsfo);
      PRICE_DEFAULTS.mgo = round5(b.value * BRENT_LINK.mgo);
      PRICE_DEFAULTS.hsfo = round5(PRICE_DEFAULTS.vlsfo * BRENT_LINK.hsfoPerVlsfo);
      PRICE_DEFAULTS.basis = 'brent';
      PRICE_DEFAULTS.brent = { value: Number(b.value), date: b.date };
    })
    .catch(() => {});
  // Shown next to every price input: where the default came from.
  const priceHint = () => PRICE_DEFAULTS.basis === 'brent'
    ? `, 브렌트 $${PRICE_DEFAULTS.brent.value.toFixed(2)}(${PRICE_DEFAULTS.brent.date}) 연동 추정`
    : ', 가정값';
  const EURUSD_DEFAULT = 1.1;
  const VLSFO_MJ_PER_T = 41_000; // MRV 에너지(MJ) → 연료 톤 환산 근사

  // 유럽을 오가는 항로만 EU ETS·FuelEU 대상 (역외↔EU 50%)
  const ROUTE_EU_SCOPE = id => (/europe|rotterdam|mediterranean/.test(id) ? 'extra_eu' : 'none');
  const ROUTE_SHIP_TYPE = id =>
    /container/.test(id) ? 'Container ship' : /lng/.test(id) ? 'LNG carrier' : /crude/.test(id) ? 'Oil tanker' : 'Bulk carrier';
  const SHIP_TYPE_KO = {
    'Container ship': '컨테이너선', 'Bulk carrier': '벌크선', 'Oil tanker': '유조선', 'Chemical tanker': '케미컬 탱커',
    'LNG carrier': 'LNG선', 'Ro-pax ship': '로팍스', 'General cargo ship': '일반화물선', 'Vehicle carrier': '자동차운반선',
    'Gas carrier': '가스운반선', 'Passenger ship (Cruise Passenger ship)': '크루즈선', 'Ro-ro ship': '로로선',
    'Refrigerated cargo carrier': '냉동선', 'Other ship types': '기타', 'Container/ro-ro cargo ship': '컨테이너·로로선',
    'Passenger ship': '여객선', 'Combination carrier': '겸용선'
  };
  const SIZE_Q = [['p25', '소형 (하위 25%)'], ['p50', '중간 (중앙값)'], ['p75', '대형 (상위 25%)'], ['p90', '초대형 (상위 10%)']];

  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (v, d = 0) => Number.isFinite(v) ? Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d, minimumFractionDigits: d }) : '—';
  const usd = (v, d = 0) => Number.isFinite(v) ? `${v < 0 ? '−' : ''}$${num(Math.abs(v), d)}` : '—';
  const musd = v => Number.isFinite(v) ? `$${num(v / 1e6, Math.abs(v) >= 1e7 ? 0 : 2)}M` : '—';
  const kpi = (label, value, note = '', featured = false) =>
    `<article class="shipping-kpi${featured ? ' featured' : ''}"><span class="shipping-kpi-label">${esc(label)}</span><strong>${value}</strong><small>${esc(note)}</small></article>`;
  const panel = (kicker, title, body, extra = '') =>
    `<section class="shipping-panel"><div class="shipping-panel-heading"><div><p class="shipping-panel-kicker">${esc(kicker)}</p><h2>${esc(title)}</h2></div>${extra}</div>${body}</section>`;
  const badge = (text, title) => `<span class="shipping-badge estimated" title="${esc(title)}">${esc(text)}</span>`;

  // 빈 칸·음수·범위 밖 입력을 조용히 0 으로 계산하지 않고, 무엇을 고쳐야 하는지 알려 준다
  // 받침 유무로 조사를 고른다 (가격을 / 비중은 / 수량을 / 값을)
  const josa = (word, withBatchim, without) => {
    const c = word.charCodeAt(word.length - 1) - 0xac00;
    return word + (c >= 0 && c <= 11171 && c % 28 !== 0 ? withBatchim : without);
  };
  const readNumber = (el, label, { min = 0, max = Infinity, positive = false } = {}) => {
    const raw = String(el.value ?? '').trim();
    const v = Number(raw);
    if (raw === '' || !Number.isFinite(v)) return { error: `${josa(label, '을', '를')} 입력하세요.` };
    if (positive ? v <= 0 : v < min) return { error: `${josa(label, '은', '는')} ${positive ? '0보다 커야' : `${min} 이상이어야`} 합니다.` };
    if (v > max) return { error: `${josa(label, '은', '는')} ${max} 이하여야 합니다.` };
    return { value: v };
  };
  const firstError = fields => Object.values(fields).find(f => f.error)?.error;
  const valuesOf = fields => Object.fromEntries(Object.entries(fields).map(([k, f]) => [k, f.value]));
  const inputError = msg => `<p class="shipping-empty bunker-input-error">${esc(msg)}</p>`;

  const cache = {};
  const load = url => {
    cache[url] = cache[url] || fetch(url, { cache: 'no-cache' })
      .then(r => { if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.json(); })
      .catch(e => { delete cache[url]; throw e; });
    return cache[url];
  };

  const latestSupply = market => {
    const years = Object.keys(market?.supply || {}).sort();
    const year = years[years.length - 1];
    return year ? { year, ...market.supply[year] } : null;
  };

  // ---------------------------------------------------------- 1. 항차 연료비

  const costForm = (routes, perDay) => {
    const routeOpts = routes.map(r => `<option value="${esc(r.id)}">${esc(r.label_ko)}</option>`).join('');
    return `
    <form data-bunker-cost>
      <div class="regcost-form bunker-main-inputs">
        <label>항로<select name="route">${routeOpts}</select></label>
        <label>배 크기<select name="size">${SIZE_Q.map(([k, l]) => `<option value="${k}"${k === 'p75' ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
        <label>속도 <output name="speedOut"></output><input name="speed" type="range" min="10" max="22" step="0.5"></label>
      </div>
      <details class="bunker-adv"><summary>가정값 바꾸기 — 연료 가격·하루 소비량·ECA·EU 규제</summary>
        <div class="regcost-form">
          <label>해상 하루 소비량 (t/일, 기준 속도)<input name="burn" type="number" min="1" step="1" placeholder="MRV 값 없음 — 직접 입력"></label>
          <label>ECA 구간 비중 (%)<input name="eca" type="number" min="0" max="100" step="1" value="5"></label>
          <label>VLSFO 가격 ($/t${priceHint()})<input name="vlsfo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.vlsfo}"></label>
          <label>MGO 가격 ($/t${priceHint()})<input name="mgo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.mgo}"></label>
          <label>EU 기항<select name="scope"><option value="none">EU 무관</option><option value="extra_eu" selected>역외↔EU (50%)</option><option value="intra_eu">EU 역내 (100%)</option></select></label>
          <label>EUA 가격 (€/t)<input name="eua" type="number" min="0" step="1" value="${window.ShippingRegCost?.DEFAULT_EUA_EUR ?? 80}"></label>
          <label>EUR/USD<input name="fx" type="number" min="0.5" step="0.01" value="${EURUSD_DEFAULT}"></label>
        </div>
        <p class="shipping-note">가격·EUA·환율은 모두 가정값입니다 (유료 시세는 싣지 않음).</p>
      </details>
    </form>`;
  };

  const costResult = (input, route, perDay, poolPrice) => {
    const v = voyageFuel({
      distanceNm: route.distance, speedKn: input.speed, burnPerSeaDay: input.burnAtSpeed,
      portDays: route.portDaysRoundTrip / 2, portBurnPerDay: Math.max(2, input.burnAtSpeed * 0.08),
      ecaSharePct: input.eca, prices: { vlsfo: input.vlsfo, mgo: input.mgo }
    });
    const rc = window.ShippingRegCost?.engine;
    const fe = window.ShippingFuelEU?.engine;
    let regUsd = 0, regNote = 'EU 무관 항차';
    if (input.scope !== 'none' && rc && fe) {
      const year = 2026;
      const none = { total_eur: 0, ets: { cost_eur: 0 }, fueleu: { cost_eur: 0 } };
      const a = v.vlsfoT > 0 ? rc.voyageCost(fe, { year, fuel: 'hfo', tonnes: v.vlsfoT, scope: input.scope, euaPrice: input.eua, poolPrice: poolPrice ?? 0 }) : none;
      const b = v.mgoT > 0 ? rc.voyageCost(fe, { year, fuel: 'mdo_mgo', tonnes: v.mgoT, scope: input.scope, euaPrice: input.eua, poolPrice: poolPrice ?? 0 }) : none;
      const eur = a.total_eur + b.total_eur;
      regUsd = eur * input.fx;
      regNote = `ETS €${num(a.ets.cost_eur + b.ets.cost_eur)} + FuelEU €${num(a.fueleu.cost_eur + b.fueleu.cost_eur)} (2026년 기준)`;
    }
    const total = v.costUsd + regUsd;

    const detours = route.detours.map(o => {
      const d = detourExtra({ extraNm: o.extraNm, speedKn: input.speed, burnPerSeaDay: input.burnAtSpeed, priceUsd: input.vlsfo });
      return `<tr><td>${esc(o.label)}<br><small>+${num(o.extraNm)} nm · +${num(d.days, 1)}일</small></td>
        <td style="text-align:right">+${num(d.fuelT)} t</td><td style="text-align:right;font-weight:600">+${usd(d.costUsd)}<br><small>연료비 +${num(d.costUsd / v.costUsd * 100, 0)}%</small></td></tr>`;
    }).join('');

    const speeds = [input.speed - 3, input.speed - 1.5, input.speed, input.speed + 1.5].filter(s => s >= 8);
    const sweep = speeds.map(s => {
      const burn = burnAtSpeed(input.burnAtSpeed, input.speed, s);
      const r = voyageFuel({ distanceNm: route.distance, speedKn: s, burnPerSeaDay: burn, ecaSharePct: input.eca, prices: { vlsfo: input.vlsfo, mgo: input.mgo } });
      return `<tr${s === input.speed ? ' class="is-selected"' : ''}><td>${num(s, 1)} kn</td><td style="text-align:right">${num(burn, 1)} t</td><td style="text-align:right">${num(r.seaDays, 1)}일</td>
        <td style="text-align:right">${num(r.fuelT)} t</td><td style="text-align:right;font-weight:600">${usd(r.costUsd)}</td></tr>`;
    }).join('');

    return `
      <p class="bunker-headline">${esc(input.shipLabel)} 한 척이 <b>${esc(route.label_ko)}</b> 구간을 <b>${num(input.speed, 1)}노트</b>로 편도 운항하면
        <b>${num(v.totalDays, 0)}일</b> 동안 연료 <b>${num(v.fuelT)}톤</b>을 씁니다. 연료비는 <b>${musd(v.costUsd)}</b>, 하루 <b>${usd(v.costPerDayUsd)}</b>꼴${regUsd > 0 ? `이고, EU 규제비용을 더하면 <b>${musd(total)}</b>` : ''}입니다.</p>
      <div class="shipping-kpi-grid">
        ${kpi('편도 항차 총비용', musd(total), '연료비 + EU 규제비용', true)}
        ${kpi('연료비', musd(v.costUsd), `VLSFO ${num(v.vlsfoT)} t · MGO ${num(v.mgoT)} t`)}
        ${kpi('하루 연료비', usd(v.costPerDayUsd), `해상 ${num(v.seaDays, 1)}일 + 정박 ${num(v.portDays, 1)}일`)}
        ${kpi('EU 규제비용', usd(regUsd), regNote)}
      </div>
      <div style="margin-top:16px;display:flex;flex-direction:column;gap:16px">
        ${panel('SLOW STEAMING', '속도를 낮추면', `<div class="shipping-table-wrap"><table class="shipping-table compact-table">
          <thead><tr><th>속도</th><th style="text-align:right">하루 소비</th><th style="text-align:right">해상 일수</th><th style="text-align:right">연료</th><th style="text-align:right">연료비</th></tr></thead>
          <tbody>${sweep}</tbody></table></div>
          <p class="shipping-note">하루 소비량은 속도의 세제곱에 비례한다고 근사했습니다. 느리게 가면 연료비는 줄지만 일수가 늘어 같은 물동량에 배가 더 필요합니다.</p>`)}
        ${panel('DETOUR', '우회하면 더 드는 연료', route.detours.length ? `<div class="shipping-table-wrap"><table class="shipping-table compact-table">
          <thead><tr><th>경로</th><th style="text-align:right">추가 연료</th><th style="text-align:right">추가 연료비</th></tr></thead>
          <tbody>${detours}</tbody></table></div>
          <p class="shipping-note">편도 기준, VLSFO 가격으로 계산. 우회 거리는 해운 › 봉쇄 시뮬레이터와 같은 항로 가정값입니다.</p>`
          : '<p class="shipping-empty">이 항로에는 우회 경로 가정이 없습니다.</p>')}
      </div>`;
  };

  const renderCost = async mount => {
    mount.innerHTML = '<p class="shipping-empty">항로와 MRV 데이터를 불러오는 중…</p>';
    const [market, cap] = await Promise.all([load(FUELEU_URL), load(ROUTES_URL)]);
    const supply = latestSupply(market);
    const perDay = supply?.fuel_per_sea_day || {};
    const top = market?.prices?.latest_topbar;
    const poolPrice = Number.isFinite(top?.value_eur_per_tco2e) ? top.value_eur_per_tco2e : null;
    const routes = (cap.routes || []).map(r => ({
      id: r.id, label_ko: r.name_ko || r.label_ko || r.id, euScope: ROUTE_EU_SCOPE(r.id), distance: r.model_inputs?.distance_nm_one_way, refSpeed: r.model_inputs?.speed_knots,
      portDaysRoundTrip: r.model_inputs?.port_days_round_trip ?? 4, shipType: ROUTE_SHIP_TYPE(r.id),
      detours: ((r.operational_profile?.detour_comparison?.options) || [])
        .filter(o => o.additional_nm_one_way > 0)
        .map(o => ({ label: o.label_ko, extraNm: o.additional_nm_one_way }))
    })).filter(r => r.distance > 0 && r.refSpeed > 0);
    if (!routes.length) throw new Error('항로 데이터가 비어 있습니다');

    mount.innerHTML = `
      <nav class="shipping-subtabs bunker-mode" aria-label="항로 종류">
        <button type="button" class="shipping-subtab active" data-bunker-mode="ocean" aria-current="page">원양 항로</button>
        <button type="button" class="shipping-subtab" data-bunker-mode="asia" aria-current="false">역내 아시아</button>
      </nav>
      <div data-bunker-pane="asia" hidden></div>
      <div data-bunker-pane="ocean">
      ${panel('VOYAGE BUNKER COST', '배 한 척이 항차 하나에 연료를 얼마나 쓰나', `${costForm(routes, perDay)}<p class="shipping-note" data-bunker-basis></p><div data-bunker-result></div>`,
        badge('계산기', '연료 가격·EUA 는 가정값, 소비량은 EMSA MRV 공개 데이터'))}
      <p class="shipping-note">해상 하루 소비량은 EMSA MRV ${esc(supply?.year ?? '')}년 보고서(EU 기항 선박의 연간 연료 ÷ 해상 시간)의 선종별 분위수입니다. MRV 에는 선박 크기가 없어 분위수를 크기 대용으로 씁니다. 그 값은 항로의 기준 속도에서의 소비로 보고, 속도를 바꾸면 세제곱 근사로 조정합니다.</p>
      </div>`;
    let asiaDone = false;
    mount.querySelectorAll('[data-bunker-mode]').forEach(btn => btn.addEventListener('click', () => {
      const mode = btn.dataset.bunkerMode;
      mount.querySelectorAll('[data-bunker-mode]').forEach(b => { const on = b === btn; b.classList.toggle('active', on); b.setAttribute('aria-current', on ? 'page' : 'false'); });
      mount.querySelectorAll('[data-bunker-pane]').forEach(p => { p.hidden = p.dataset.bunkerPane !== mode; });
      if (mode === 'asia' && !asiaDone) { asiaDone = true; renderIntraAsiaFuel(mount.querySelector('[data-bunker-pane="asia"]')); }
    }));
    const form = mount.querySelector('[data-bunker-cost]');
    const basis = mount.querySelector('[data-bunker-basis]');
    const out = mount.querySelector('[data-bunker-result]');
    let lastPreset = null;

    const presetBurn = route => {
      const q = perDay[route.shipType];
      const v = q?.[form.size.value];
      return Number.isFinite(v) ? Math.round(v * 10) / 10 : null;
    };
    const syncPreset = (force) => {
      const route = routes.find(r => r.id === form.route.value);
      if (force) { form.speed.value = route.refSpeed; form.scope.value = route.euScope; }
      const preset = presetBurn(route);
      if (force || String(lastPreset) === form.burn.value || !form.burn.value) form.burn.value = preset ?? '';
      lastPreset = preset;
      basis.textContent = preset != null
        ? `${SHIP_TYPE_KO[route.shipType]} · MRV ${SIZE_Q.find(([k]) => k === form.size.value)[1]} ${num(preset, 1)} t/일 (${num(route.refSpeed, 1)}노트 기준, ${num(perDay[route.shipType].ships)}척)`
        : `${SHIP_TYPE_KO[route.shipType]}의 MRV 하루 소비량은 다음 주간 갱신 때 들어옵니다. 지금은 직접 입력하세요.`;
    };
    const update = () => {
      const route = routes.find(r => r.id === form.route.value);
      const speed = Number(form.speed.value), burn = Number(form.burn.value);
      form.speedOut.value = `${num(speed, 1)}노트 (기준 ${num(route.refSpeed, 1)})`;
      if (!(burn > 0)) {
        form.querySelector('.bunker-adv').open = true;
        out.innerHTML = '<p class="shipping-empty">이 선종의 MRV 하루 소비량이 아직 없습니다. "가정값 바꾸기"에서 해상 하루 소비량을 입력하세요.</p>';
        return;
      }
      const eu = form.scope.value !== 'none';
      const fields = {
        eca: readNumber(form.eca, 'ECA 구간 비중', { max: 100 }),
        vlsfo: readNumber(form.vlsfo, 'VLSFO 가격'),
        mgo: readNumber(form.mgo, 'MGO 가격'),
        eua: eu ? readNumber(form.eua, 'EUA 가격') : { value: 0 },
        fx: eu ? readNumber(form.fx, 'EUR/USD 환율', { positive: true }) : { value: 1 }
      };
      const bad = firstError(fields);
      if (bad) { form.querySelector('.bunker-adv').open = true; out.innerHTML = inputError(bad); return; }
      // 입력한 소비량은 항로 기준 속도에서의 값으로 보고 현재 속도로 조정
      const input = {
        shipLabel: `${SIZE_Q.find(([k]) => k === form.size.value)[1].split(' ')[0]} ${SHIP_TYPE_KO[route.shipType]}`,
        speed, burnAtSpeed: burnAtSpeed(burn, route.refSpeed, speed), scope: form.scope.value, ...valuesOf(fields)
      };
      try { out.innerHTML = costResult(input, route, perDay, poolPrice); }
      catch (e) { out.innerHTML = `<p class="shipping-empty">${esc(e.message)}</p>`; }
    };
    form.route.addEventListener('change', () => { syncPreset(true); update(); });
    form.size.addEventListener('change', () => { syncPreset(false); update(); });
    form.addEventListener('input', e => { if (e.target !== form.route && e.target !== form.size) update(); });
    syncPreset(true);
    update();
  };

  // ---------------------------------------------------------- 1b. 역내 아시아 연료

  const INTRA_ASIA_URL = '/public/data/intra_asia_shipping_v1.json';
  const HUB_KO = {
    busan: '부산', shanghai: '상하이', ningbo: '닝보', qingdao: '칭다오', shenzhen: '선전', guangzhou: '광저우', hong_kong: '홍콩',
    singapore: '싱가포르', port_klang: '포트클랑', tanjung_pelepas: '탄중펠레파스', kaohsiung: '가오슝', tokyo: '도쿄', cai_mep: '까이멥', laem_chabang: '램차방'
  };
  // 대표 구간 (편도). 컨테이너 역내 서비스가 흔히 잇는 허브 쌍.
  const INTRA_LANES = [
    ['busan', 'shanghai'], ['qingdao', 'busan'], ['busan', 'tokyo'], ['shanghai', 'hong_kong'], ['kaohsiung', 'hong_kong'],
    ['hong_kong', 'singapore'], ['shenzhen', 'singapore'], ['shanghai', 'singapore'], ['busan', 'singapore'],
    ['singapore', 'port_klang'], ['singapore', 'laem_chabang'], ['hong_kong', 'cai_mep']
  ];
  const DEFAULT_LOOP = ['busan', 'shanghai', 'hong_kong', 'singapore'];
  // 지도에 이름을 붙일 허브 (가까운 항만끼리 이름이 겹치지 않게 대표만). 나머지는 표·직접 고르기에서 쓴다.
  const MAP_HUBS = ['busan', 'shanghai', 'qingdao', 'tokyo', 'hong_kong', 'kaohsiung', 'singapore', 'port_klang', 'laem_chabang', 'cai_mep'];
  const INTRA_REF_SPEED = 15; // 역내 피더선 기준 속도 (가정)

  const asiaMap = (hubs, lanes, loop, calls) => {
    const W = 760, H = 500, lon0 = 99, lon1 = 142, lat0 = 0, lat1 = 38;
    const X = lon => 40 + (lon - lon0) / (lon1 - lon0) * (W - 80);
    const Y = lat => 30 + (lat1 - lat) / (lat1 - lat0) * (H - 60);
    const maxFuel = Math.max(...lanes.map(l => l.fuelT), 1);
    const maxCalls = Math.max(...Object.values(calls).filter(Number.isFinite), 1);
    const inLoop = (a, b) => loop.some((p, i) => { const q = loop[(i + 1) % loop.length]; return (p === a && q === b) || (p === b && q === a); });
    const line = l => {
      const [la, lo] = HUB_COORDS[l.a], [lb, lob] = HUB_COORDS[l.b];
      const w = 1.5 + 7 * l.fuelT / maxFuel;
      return `<line x1="${X(lo).toFixed(1)}" y1="${Y(la).toFixed(1)}" x2="${X(lob).toFixed(1)}" y2="${Y(lb).toFixed(1)}" stroke="${inLoop(l.a, l.b) ? '#fbbf24' : '#38bdf8'}" stroke-opacity="${inLoop(l.a, l.b) ? 0.9 : 0.45}" stroke-width="${w.toFixed(1)}" stroke-linecap="round"><title>${esc(`${HUB_KO[l.a]} ↔ ${HUB_KO[l.b]}: ${num(l.nm)} nm, 편도 연료 ${num(l.fuelT)} t`)}</title></line>`;
    };
    const dot = id => {
      const [la, lo] = HUB_COORDS[id];
      const c = calls[id];
      const r = 4 + (Number.isFinite(c) ? 8 * Math.sqrt(c / maxCalls) : 0);
      const left = ['singapore', 'port_klang', 'laem_chabang', 'qingdao'].includes(id);
      return `<g><circle cx="${X(lo).toFixed(1)}" cy="${Y(la).toFixed(1)}" r="${r.toFixed(1)}" fill="#0f172a" stroke="#e2e8f0" stroke-width="1.5"><title>${esc(`${HUB_KO[id]}${Number.isFinite(c) ? ` · 컨테이너선 하루 ${num(c, 0)}척 기항 (최근 7일 평균)` : ''}`)}</title></circle>
        <text x="${(X(lo) + (left ? -r - 4 : r + 4)).toFixed(1)}" y="${(Y(la) + 4).toFixed(1)}" text-anchor="${left ? 'end' : 'start'}" font-size="13" fill="#e2e8f0">${esc(HUB_KO[id])}</text></g>`;
    };
    return `<svg class="bunker-asia-map" viewBox="0 0 ${W} ${H}" role="img" aria-label="역내 아시아 허브 항만과 구간별 연료 소비">
      ${lanes.map(line).join('')}${hubs.map(dot).join('')}
      <text x="${W - 20}" y="${H - 12}" text-anchor="end" font-size="11" fill="#94a3b8">개략도 · 선 굵기 = 편도 연료 · 노란 선 = 예시 루프 · 원 크기 = 하루 기항 척수</text>
    </svg>`;
  };

  const renderIntraAsiaFuel = async (mount, { compact = false } = {}) => {
    mount.innerHTML = '<p class="shipping-empty">역내 아시아 허브와 MRV 데이터를 불러오는 중…</p>';
    const [market, monitor] = await Promise.all([load(FUELEU_URL), load(INTRA_ASIA_URL).catch(() => null)]);
    const perDay = latestSupply(market)?.fuel_per_sea_day?.['Container ship'];
    if (!perDay) throw new Error('컨테이너선 MRV 하루 소비량이 없습니다');
    const calls = {};
    (monitor?.hub_ports || []).forEach(h => { calls[h.id] = h.metrics?.container_port_calls?.current_7d_mean; });
    const hubs = Object.keys(HUB_COORDS);
    const hubOpts = sel => hubs.map(h => `<option value="${h}"${h === sel ? ' selected' : ''}>${esc(HUB_KO[h])}</option>`).join('');

    mount.innerHTML = panel('INTRA-ASIA BUNKER', '역내 아시아 항로에서 배가 쓰는 연료', `
      <form data-asia-fuel>
        <div class="regcost-form bunker-main-inputs">
          <label>배 크기<select name="size">${SIZE_Q.map(([k, l]) => `<option value="${k}"${k === 'p25' ? ' selected' : ''}>${esc(l)}${k === 'p25' ? ' · 피더' : ''}</option>`).join('')}</select></label>
          <label>속도 <output name="speedOut"></output><input name="speed" type="range" min="10" max="20" step="0.5" value="${INTRA_REF_SPEED}"></label>
          <label>VLSFO 가격 ($/t${priceHint()})<input name="vlsfo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.vlsfo}"></label>
        </div>
      </form>
      <p class="bunker-headline" data-asia-headline></p>
      <div data-asia-map></div>
      <div class="shipping-kpi-grid" data-asia-kpis style="margin-top:12px"></div>
      <h3 class="bunker-subhead">구간별 편도 연료</h3>
      <div class="shipping-table-wrap"><table class="shipping-table compact-table"><thead><tr><th>구간</th><th style="text-align:right">거리 (근사)</th><th style="text-align:right">해상 일수</th><th style="text-align:right">연료</th><th style="text-align:right">연료비</th></tr></thead><tbody data-asia-rows></tbody></table></div>
      <h3 class="bunker-subhead">직접 고르기</h3>
      <div class="regcost-form"><label>출발<select data-asia-from>${hubOpts('busan')}</select></label><label>도착<select data-asia-to>${hubOpts('singapore')}</select></label></div>
      <p class="bunker-headline" data-asia-pick></p>
      <p class="shipping-note">거리는 항만 좌표의 대권거리 × ${SEA_ROUTE_FACTOR} 근사라 실제 항로와 ±15% 정도 다를 수 있습니다. 하루 소비량은 EMSA MRV 컨테이너선 분위수(EU 기항 선박 기준)를 ${INTRA_REF_SPEED}노트 기준으로 보고 속도의 세제곱으로 조정했습니다. 원 크기는 IMF PortWatch 기항 척수(해운 › 역내 아시아와 같은 관측값)입니다. 정박 중 연료는 빼고 해상 항해만 계산했습니다.</p>`,
      badge('추정', 'MRV 분위수 × 근사 거리, 가격은 가정값'));

    const f = mount.querySelector('[data-asia-fuel]');
    const update = () => {
      const speed = +f.speed.value;
      const sizeLabel = SIZE_Q.find(([k]) => k === f.size.value)[1].split(' ')[0];
      f.speedOut.value = `${num(speed, 1)}노트`;
      const priceField = readNumber(f.vlsfo, 'VLSFO 가격');
      const headlineEl = mount.querySelector('[data-asia-headline]');
      if (priceField.error) { headlineEl.innerHTML = inputError(priceField.error); return; }
      const price = priceField.value;
      const burn = burnAtSpeed(perDay[f.size.value], INTRA_REF_SPEED, speed);
      const leg = (a, b) => {
        const nm = seaDistanceNm(a, b);
        const days = nm / (speed * 24);
        return { a, b, nm, days, fuelT: days * burn, cost: days * burn * price };
      };
      const lanes = INTRA_LANES.map(([a, b]) => leg(a, b));
      const loopLegs = DEFAULT_LOOP.map((p, i) => leg(p, DEFAULT_LOOP[(i + 1) % DEFAULT_LOOP.length]));
      const loop = loopLegs.reduce((t, l) => ({ nm: t.nm + l.nm, days: t.days + l.days, fuelT: t.fuelT + l.fuelT, cost: t.cost + l.cost }), { nm: 0, days: 0, fuelT: 0, cost: 0 });
      const loopName = DEFAULT_LOOP.concat(DEFAULT_LOOP[0]).map(p => HUB_KO[p]).join('→');

      mount.querySelector('[data-asia-headline]').innerHTML =
        `${esc(sizeLabel)} 컨테이너선이 <b>${esc(loopName)}</b> 루프(약 ${num(loop.nm)} nm)를 <b>${num(speed, 1)}노트</b>로 한 바퀴 돌면 해상 <b>${num(loop.days, 1)}일</b>, 연료 <b>${num(loop.fuelT)}톤</b>, 연료비 <b>${usd(loop.cost)}</b>입니다.`;
      const onMap = l => MAP_HUBS.includes(l.a) && MAP_HUBS.includes(l.b);
      mount.querySelector('[data-asia-map]').innerHTML = asiaMap(MAP_HUBS, lanes.filter(onMap).concat(loopLegs.filter(l => !INTRA_LANES.some(([a, b]) => (a === l.a && b === l.b) || (a === l.b && b === l.a)))), DEFAULT_LOOP, calls);
      mount.querySelector('[data-asia-kpis]').innerHTML = [
        kpi('해상 하루 소비', `${num(burn, 1)} t`, `MRV ${sizeLabel} · ${num(speed, 1)}노트`, true),
        kpi('하루 연료비', usd(burn * price), `VLSFO $${num(price)}/t 가정`),
        kpi('루프 한 바퀴', `${num(loop.fuelT)} t`, `${num(loop.days, 1)}일 · ${usd(loop.cost)}`),
        kpi('주 1회 서비스 1년', musd(loop.cost * 52), '같은 루프를 매주 한 번 돌 때 연료비')
      ].join('');
      mount.querySelector('[data-asia-rows]').innerHTML = lanes.sort((x, y) => x.nm - y.nm).map(l => `<tr><td>${esc(HUB_KO[l.a])} → ${esc(HUB_KO[l.b])}</td>
        <td style="text-align:right">${num(l.nm)} nm</td><td style="text-align:right">${num(l.days, 1)}일</td>
        <td style="text-align:right">${num(l.fuelT)} t</td><td style="text-align:right;font-weight:600">${usd(l.cost)}</td></tr>`).join('');
      const a = mount.querySelector('[data-asia-from]').value, b = mount.querySelector('[data-asia-to]').value;
      const pick = mount.querySelector('[data-asia-pick]');
      if (a === b) { pick.textContent = '출발과 도착을 다르게 고르세요.'; return; }
      const p = leg(a, b);
      pick.innerHTML = `<b>${esc(HUB_KO[a])} → ${esc(HUB_KO[b])}</b>: 약 ${num(p.nm)} nm, 해상 ${num(p.days, 1)}일, 연료 <b>${num(p.fuelT)}톤</b>, 연료비 <b>${usd(p.cost)}</b>`;
    };
    mount.addEventListener('input', update);
    mount.addEventListener('change', update);
    update();
  };

  // ---------------------------------------------------------- 2. 트레이드 흐름 데모

  // Fratelli Cosulich GT&C (Edition January 2026) 의 수치. 데모의 공급자 약관으로 쓴다.
  const REF_AVG = 575; // 계약 시점의 인도 월 지수 월평균 예상치 (가정)
  const SUPPLIER_GTC = { qty_tolerance_pct: 5, quality_notice_days: 7, quality_full_claim_days: 30, suit_time_bar_months: 3,
    payment_days: 30, late_interest_pct_per_30d: 2, cancellation_fee_usd_mt: 6, liability_cap_usd: 500_000 };

  const tradeForm = () => `
    <details class="bunker-trade-form" open><summary>조건 바꿔 보기</summary>
    <form data-bunker-trade>
      <fieldset><legend>거래</legend><div class="regcost-form">
        <label>수량 (t, VLSFO)<input name="qty" type="number" min="100" step="100" value="1500"></label>
        <label>공급자에게 사는 값 ($/t)<input name="buy" type="number" min="0" step="1" value="552"></label>
        <label>선주에게 파는 값 ($/t)<input name="sell" type="number" min="0" step="1" value="560"></label>
        <label>싱가포르 도착 예정 (현지)<input name="eta" type="datetime-local" value="2026-12-21T08:00"></label>
      </div></fieldset>
      <fieldset><legend>선주 신용</legend><div class="regcost-form">
        <label>신용 한도 ($)<input name="limit" type="number" min="0" step="50000" value="1500000"></label>
        <label>이미 받을 돈 ($)<input name="exposure" type="number" min="0" step="50000" value="600000"></label>
      </div></fieldset>
      <fieldset><legend>선주에게 준 약관 (공급자 약관: 클레임 7일·지불 30일·오차 ±5%)</legend><div class="regcost-form">
        <label>품질 클레임 기간 (일)<input name="sq" type="number" min="1" step="1" value="14"></label>
        <label>지불 기일 (일)<input name="sp" type="number" min="0" step="1" value="30"></label>
        <label>수량 허용오차 (±%)<input name="st" type="number" min="0" step="0.5" value="5"></label>
      </div></fieldset>
      <fieldset><legend>가격 변동과 헤지 (공급가 = 인도 월 지수 월평균 + 프리미엄, 계약 때 월평균 예상 $575)</legend><div class="regcost-form">
        <label>실제 월평균 ($/t)<input name="avg" type="number" min="0" step="1" value="600"></label>
        <label>스왑 헤지<select name="hedge"><option value="buy" selected>매수 스왑 @$575</option><option value="none">헤지 안 함</option></select></label>
      </div></fieldset>
    </form></details>`;

  const fmtDt = d => d ? new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Singapore', dateStyle: 'medium', timeStyle: 'short' }).format(d) : '—';

  const tradeResult = f => {
    const fields = {
      qty: readNumber(f.qty, '수량', { positive: true }),
      buy: readNumber(f.buy, '공급자에게 사는 값', { positive: true }),
      sell: readNumber(f.sell, '선주에게 파는 값', { positive: true }),
      limit: readNumber(f.limit, '신용 한도'),
      exposure: readNumber(f.exposure, '이미 받을 돈'),
      sq: readNumber(f.sq, '품질 클레임 기간', { positive: true }),
      sp: readNumber(f.sp, '지불 기일'),
      st: readNumber(f.st, '수량 허용오차', { max: 100 }),
      avg: readNumber(f.avg, '실제 월평균', { positive: true })
    };
    const bad = firstError(fields);
    if (bad) return inputError(bad);
    const eta = new Date(`${f.eta.value}:00+08:00`);
    if (!f.eta.value || Number.isNaN(eta.getTime())) return inputError('싱가포르 도착 예정 시각을 입력하세요.');
    const { qty, buy, sell } = valuesOf(fields);
    const sellValue = qty * sell;
    const credit = creditCheck(fields.exposure.value, sellValue, fields.limit.value);
    const ours = { ...SUPPLIER_GTC, quality_notice_days: fields.sq.value, payment_days: fields.sp.value, qty_tolerance_pct: fields.st.value };
    const mism = termMismatches(SUPPLIER_GTC, ours);
    const ready = noticeDeadline(eta, 72, { tz: 'Asia/Singapore' });
    const final = noticeDeadline(eta, 48, { tz: 'Asia/Singapore' });
    const delivered = new Date(eta.getTime() + 10 * HOUR_MS);
    const buyDl = claimDeadlines(delivered, SUPPLIER_GTC);
    const sellDl = claimDeadlines(delivered, ours);
    // 데모 구조: 선주에게는 고정가로 팔고, 공급자에게서는 '인도 월 지수 월평균 + 프리미엄'으로 산다.
    // 계약 시점의 월평균 예상치(REF_AVG)에서 공급가 = 입력한 매수가가 되도록 프리미엄을 정한다.
    // 매수 스왑(고정 REF_AVG 지불, 월평균 수취)이 공급가 변동을 상쇄해 마진을 고정한다.
    const premium = buy - REF_AVG;
    const avg = fields.avg.value;
    const buyFloating = avg + premium;
    const unhedged = dealPnl({ qtyT: qty, buyPrice: buyFloating, sellPrice: sell });
    const hedged = f.hedge.value === 'buy'
      ? dealPnl({ qtyT: qty, buyPrice: buyFloating, sellPrice: sell, hedge: { side: 'buy', fixed: REF_AVG, average: avg, qtyT: qty } })
      : unhedged;
    const cancel = cancellationClaim(qty, SUPPLIER_GTC.cancellation_fee_usd_mt, sell, sell - 15);
    const late = overdueInterest(sellValue, 45, SUPPLIER_GTC.late_interest_pct_per_30d);

    const steps = [
      ['계약 입력', '트레이더', `매수 ${num(qty)} t: 월평균 + 프리미엄 (공급자, 가상) / 매도 고정 $${num(sell)} (선주, 가상)`],
      ['신용 검사', '자동', credit.ok ? `한도 사용률 ${num(credit.utilisationPct, 1)}% — 통과` : `한도 사용률 ${num(credit.utilisationPct, 1)}% — 리스크 승인 필요`, credit.ok ? 'ok' : 'warn'],
      ['약관 대조', '자동', mism.length ? `불일치 ${mism.length}건 — 아래 경고 확인` : '불일치 없음', mism.length ? 'warn' : 'ok'],
      ['확정·헤지', '트레이더·리스크', f.hedge.value === 'buy' ? `매수 스왑 ${num(qty)} t @ $${REF_AVG} 로 공급가(월평균 연동) 고정` : '헤지 없음 — 공급가가 월평균 따라 움직임', f.hedge.value === 'buy' ? 'ok' : 'warn'],
      ['인도 통지', '오퍼레이션', `준비 통지 ${fmtDt(ready)} · 최종 ${fmtDt(final)} 까지`],
      ['인도·BDN', '오퍼레이션', `BDN·샘플 봉인 번호 기록, 수량 이의는 호스 연결 중에만`],
      ['청구·결제', '리스크', `선주 결제 기일 ${fmtDt(sellDl.paymentDue)} · 공급자 지급 ${fmtDt(buyDl.paymentDue)}`]
    ];

    const verdict = [
      credit.ok ? null : '선주 신용 한도 초과(리스크 승인 필요)',
      mism.length ? `약관 불일치 ${mism.length}건(우리가 떠안는 위험)` : null,
      f.hedge.value === 'buy' ? null : '헤지 없음(공급가 변동에 노출)'
    ].filter(Boolean);
    const headline = `<p class="bunker-headline">VLSFO <b>${num(qty)}톤</b>을 $${num(buy)}에 사서 $${num(sell)}에 팔면 계약 때 마진은 <b>${usd(qty * (sell - buy))}</b>입니다.
      월평균이 $${num(avg)}${avg === REF_AVG ? '로 예상대로면' : `로 ${avg > REF_AVG ? '오르면' : '내리면'}`} 헤지 없이는 <b>${usd(unhedged.total)}</b>, ${f.hedge.value === 'buy' ? `스왑을 걸어 두면 <b>${usd(hedged.total)}</b>` : '스왑이 없어 그대로'}입니다.
      ${verdict.length ? `확인할 점: ${esc(verdict.join(' · '))}.` : '신용·약관·헤지 모두 문제없습니다.'}</p>`;

    return `${headline}
      <ol class="bunker-flow">${steps.map(([t, who, d, st]) => `<li class="${st || ''}"><strong>${esc(t)}</strong><span>${esc(who)}</span><p>${esc(d)}</p></li>`).join('')}</ol>
      <div class="shipping-kpi-grid" style="margin-top:16px">
        ${kpi('계약 시점 마진', usd(qty * (sell - buy)), `${num(qty)} t × $${num(sell - buy)} (월평균 $${REF_AVG} 가정)`, true)}
        ${kpi('헤지 없을 때 손익', usd(unhedged.total), `월평균 $${num(avg)} → 공급가 $${num(buyFloating, 0)} (월평균 + 프리미엄 ${premium >= 0 ? '+' : '−'}$${num(Math.abs(premium))})`)}
        ${kpi('스왑 포함 손익', usd(hedged.total), f.hedge.value === 'buy' ? `물리 ${usd(hedged.physical)} + 스왑 ${usd(hedged.hedge)}` : '헤지 없음')}
        ${kpi('선주 신용 사용률', `${num(credit.utilisationPct, 1)}%`, credit.ok ? '한도 안' : '한도 초과 → 승인 대기')}
      </div>
      <div class="shipping-grid two-columns" style="margin-top:16px">
        ${panel('BACK-TO-BACK', '약관 불일치 경고', mism.length
          ? `<ul class="bunker-warn">${mism.map(m => `<li><strong>${esc(m.term)}</strong> 공급자 ${esc(m.buy)} / 선주 ${esc(m.sell)}<br><small>${esc(m.risk)}</small></li>`).join('')}</ul>`
          : '<p class="shipping-empty">매수·매도 조건이 맞물립니다.</p>')}
        ${panel('DEADLINES', '인도 후 기한 (인도 = ETA + 10시간 가정)', `<div class="shipping-definition-list">
          <div><span>공급자에게 품질 클레임 통지</span><strong>${fmtDt(buyDl.qualityNoticeBy)}</strong></div>
          <div><span>선주가 우리에게 통지할 수 있는 마지막 날</span><strong>${fmtDt(sellDl.qualityNoticeBy)}</strong></div>
          <div><span>공급자 상대 제소 기한</span><strong>${fmtDt(buyDl.suitBy)}</strong></div>
          <div><span>선주 45일 연체 시 이자 (30일당 2%)</span><strong>${usd(late)}</strong></div>
          <div><span>선주가 확정 후 취소하면 (재판매 −$15/t)</span><strong>${usd(cancel)}</strong></div>
        </div>`)}
      </div>
      <p class="shipping-note">공급자 조건은 공개된 Fratelli Cosulich 일반약관(2026년 1월판)의 수치를 예시로 썼습니다: 수량 ±5%, 품질 클레임 7일 통지·30일 상세, 제소 3개월, 지불 30일, 연체 30일당 2%, 취소 $6/t, 책임 한도 $500,000. 회사·선박·가격은 모두 가상입니다.</p>`;
  };

  const renderTrade = mount => {
    mount.innerHTML = `
      ${panel('TRADE FLOW DEMO', '벙커 트레이더의 거래 한 건', `<p class="shipping-note">선주의 배가 싱가포르에서 VLSFO 를 받습니다. 트레이더는 공급자에게서 사서(공급자 약관) 선주에게 팝니다(우리 약관). 아래 "조건 바꿔 보기"에서 값을 바꾸면 신용·약관·헤지가 바로 반응합니다.</p><div data-bunker-trade-result></div>${tradeForm()}`,
        badge('데모', '가상 회사·가상 가격, 약관 수치는 공개 약관 예시'))}`;
    const f = mount.querySelector('[data-bunker-trade]');
    const out = mount.querySelector('[data-bunker-trade-result]');
    const update = () => {
      try { out.innerHTML = tradeResult(f); } catch (e) { out.innerHTML = `<p class="shipping-empty">${esc(e.message)}</p>`; }
    };
    f.addEventListener('input', update);
    update();
  };

  // ---------------------------------------------------------- 3. 시장 데이터

  const renderMarket = async mount => {
    mount.innerHTML = '<p class="shipping-empty">MRV 데이터를 불러오는 중…</p>';
    const market = await load(FUELEU_URL);
    const years = Object.keys(market.supply || {}).sort();
    const latest = years[years.length - 1], prev = years[years.length - 2];
    const cur = market.supply[latest], old = prev ? market.supply[prev] : null;
    const rows = Object.entries(cur.by_ship_type || {})
      .map(([type, v]) => {
        const p = old?.by_ship_type?.[type];
        // 척수가 크게 달라졌으면 선종 분류가 바뀐 것이라 증감률을 보이지 않는다
        const comparable = p && p.ships > 0 && v.ships / p.ships > 0.8 && v.ships / p.ships < 1.25;
        return { type, ships: v.ships, fuelT: v.energy_mj / VLSFO_MJ_PER_T, prevT: comparable ? p.energy_mj / VLSFO_MJ_PER_T : null };
      })
      .sort((a, b) => b.fuelT - a.fuelT);
    const total = rows.reduce((s, r) => s + r.fuelT, 0);
    const max = rows[0]?.fuelT || 1;
    const perDay = cur.fuel_per_sea_day || {};

    mount.innerHTML = `
      <div class="shipping-kpi-grid">
        ${kpi(`EU 관련 항차 연료 소비 (${latest})`, `${num(total / 1e6, 1)}백만 t`, `${num(cur.total?.ships)}척, VLSFO 환산`, true)}
        ${kpi('VLSFO $560/t 가정 시 연료 시장', `$${num(total * 560 / 1e9, 1)}B`, '가정 가격 × 환산 연료량')}
        ${kpi('컨테이너선 중앙값', `${num(perDay['Container ship']?.p50, 1)} t/일`, '해상 하루 소비')}
        ${kpi('평균 온실가스 집약도', `${num(cur.total?.avg_intensity, 2)}`, 'gCO2e/MJ · FuelEU 한도 89.34')}
      </div>
      ${panel('EMSA MRV', `선종별 연료 소비 (${latest}년, EU 관련 항차)`, `
        <div class="bunker-bars">${rows.slice(0, 12).map(r => `
          <div class="bunker-bar-row"><span>${esc(SHIP_TYPE_KO[r.type] || r.type)}</span>
            <div class="bunker-bar"><i style="width:${(r.fuelT / max * 100).toFixed(1)}%"></i></div>
            <strong>${num(r.fuelT / 1e6, 2)}M t</strong>
            <small>${r.prevT ? `${r.fuelT >= r.prevT ? '+' : ''}${num((r.fuelT / r.prevT - 1) * 100, 1)}% vs ${prev} · ` : ''}${num(r.ships)}척</small></div>`).join('')}
        </div>
        <p class="shipping-note">척수가 20% 넘게 달라진 선종은 분류가 바뀐 것으로 보고 전년 대비를 생략했습니다. EMSA MRV 는 EU 항구를 오가는 5,000GT 이상 선박의 연료 사용을 보고받습니다. 에너지(MJ)를 VLSFO 발열량(약 41 GJ/t)으로 나눠 톤으로 환산했습니다. 세계 전체가 아니라 EU 관련 항차만입니다. <a class="bunker-link" href="${esc(cur.source_url)}" target="_blank" rel="noopener">EMSA 원자료 ↗</a></p>`)}
      ${Object.keys(perDay).length ? panel('FUEL PER SEA DAY', '선종별 해상 하루 연료 소비 (MRV 분위수)', `<div class="shipping-table-wrap"><table class="shipping-table compact-table">
        <thead><tr><th>선종</th><th style="text-align:right">척수</th>${SIZE_Q.map(([, l]) => `<th style="text-align:right">${esc(l.split(' ')[0])}</th>`).join('')}</tr></thead>
        <tbody>${Object.entries(perDay).map(([t, q]) => `<tr><td>${esc(SHIP_TYPE_KO[t] || t)}</td><td style="text-align:right">${num(q.ships)}</td>${SIZE_Q.map(([k]) => `<td style="text-align:right">${num(q[k], 1)} t</td>`).join('')}</tr>`).join('')}</tbody>
      </table></div><p class="shipping-note">연간 연료 ÷ 해상 시간(1,000시간 이상 운항 선박). 정박 중 연료가 섞여 순수 항해 소비보다 약간 높게 나옵니다.</p>`) : ''}
      <p class="shipping-note">싱가포르 MPA 월간 벙커 판매량과 로테르담 분기 판매량은 다음 단계에서 추가할 예정입니다.</p>`;
  };

  // ---------------------------------------------------------- 4. 봉쇄 시 연료 수요 (시뮬레이터 컨테이너 흐름 → 연료)

  const CASCADE_SCN_COLOR = { mild: '#94a3b8', base: '#38bdf8', stress: '#fbbf24' };

  /** 엔진 데이터에서 영향 항로별 연료 강도를 만든다. 대표 항로가 없는 항로는 나머지 평균을 쓴다. */
  const cascadeTrades = cap => {
    const cascade = cap.container_cascade;
    const routeById = Object.fromEntries((cap.routes || []).map(r => [r.id, r]));
    const known = [];
    const rows = (cascade.affected_trades || []).map(t => {
      const r = routeById[t.engine_route_id];
      const opt = (r?.operational_profile?.detour_comparison?.options || []).find(o => o.id === 'cape_good_hope');
      const fuel = opt?.detour_fuel, loop = opt?.weekly_service_loop;
      if (!fuel || !loop) return { ...t, derived: false };
      const teu = (loop.teu_per_ship_min + loop.teu_per_ship_max) / 2;
      const row = {
        ...t, derived: true, shipTeu: teu, burnLow: fuel.fuel_per_sea_day_low, burnHigh: fuel.fuel_per_sea_day_high,
        intensityLow: fuel.fuel_per_sea_day_low / teu, intensityHigh: fuel.fuel_per_sea_day_high / teu,
        seaShare: 1 - (r.model_inputs?.port_days_round_trip ?? 0) / opt.cycle_days_round_trip,
        euScope: fuel.eu_regulation_scope
      };
      known.push(row);
      return row;
    });
    const avg = key => known.reduce((s, r) => s + r[key], 0) / Math.max(1, known.length);
    return rows.map(r => r.derived ? r : {
      ...r, intensityLow: avg('intensityLow'), intensityHigh: avg('intensityHigh'), seaShare: avg('seaShare'), euScope: 'extra_eu'
    });
  };

  // 개월별 쌓은 막대: 순증(유휴선·신조선 몫) + 다른 항로에서 옮겨 온 몫 (상·하한의 중간값),
  // 그 위에 역내 아시아 선복 변화(%)를 선으로. 시간이 지나며 무엇이 바뀌는지 한눈에 보이게 한다.
  const fuelBars = (series, selected) => {
    const W = 720, H = 230, left = 44, right = 44, top = 30, bottom = 26, n = series.length;
    const max = Math.max(...series.map(x => x.fresh + x.moved), 1);
    const minPct = Math.min(-1, ...series.map(x => x.intraPct));
    const bw = (W - left - right) / n;
    const y = v => top + (1 - v / max) * (H - top - bottom);
    const yp = v => top + (v / minPct) * (H - top - bottom); // 0% 위, 최저 % 아래
    const cx = i => left + i * bw + bw / 2;
    const bars = series.map((x, i) => {
      const on = i === selected, w = bw * 0.62, x0 = cx(i) - w / 2;
      const yFresh = y(x.fresh), yAll = y(x.fresh + x.moved);
      return `<g opacity="${on ? 1 : 0.7}"><rect x="${x0.toFixed(1)}" y="${yFresh.toFixed(1)}" width="${w.toFixed(1)}" height="${(y(0) - yFresh).toFixed(1)}" fill="#34d399" rx="2"/>
        <rect x="${x0.toFixed(1)}" y="${yAll.toFixed(1)}" width="${w.toFixed(1)}" height="${(yFresh - yAll).toFixed(1)}" fill="#a78bfa" rx="2"/>
        ${on ? `<rect x="${(x0 - 3).toFixed(1)}" y="${(yAll - 3).toFixed(1)}" width="${(w + 6).toFixed(1)}" height="${(y(0) - yAll + 3).toFixed(1)}" fill="none" stroke="#f1f5f9" stroke-width="1.5" rx="3"/>` : ''}
        <title>${esc(`${i}개월 차: 월 약 ${num((x.fresh + x.moved) / 1e4, 1)}만 t (순증 ${num(x.fresh / 1e4, 1)}만 · 옮겨 옴 ${num(x.moved / 1e4, 1)}만) · 역내 아시아 선복 ${num(x.intraPct, 1)}%`)}</title></g>
        ${i % 3 === 0 || on ? `<text x="${cx(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="11" fill="${on ? '#f1f5f9' : '#94a3b8'}">${i}</text>` : ''}`;
    }).join('');
    const line = series.map((x, i) => `${i ? 'L' : 'M'}${cx(i).toFixed(1)} ${yp(x.intraPct).toFixed(1)}`).join(' ');
    return `<svg class="bunker-cascade-bars" viewBox="0 0 ${W} ${H}" role="img" aria-label="봉쇄 후 개월별 추가 연료(순증·옮겨 온 몫)와 역내 아시아 선복 변화">
      <text x="${left}" y="14" font-size="11" fill="#cbd5e1">월 추가 연료 <tspan fill="#34d399">■ 순증</tspan> <tspan fill="#a78bfa">■ 옮겨 온 몫</tspan> <tspan fill="#fbbf24">— 역내 아시아 선복(오른쪽 축)</tspan> <tspan fill="#94a3b8">· 가로축 = 봉쇄 후 개월</tspan></text>
      <text x="${left - 6}" y="${(y(max) + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#94a3b8">${num(max / 1e4, 0)}만 t</text>
      <text x="${left - 6}" y="${(y(0) + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#94a3b8">0</text>
      <text x="${W - right + 6}" y="${(yp(0) + 4).toFixed(1)}" font-size="10" fill="#fbbf24">0%</text>
      <text x="${W - right + 6}" y="${(yp(minPct) + 4).toFixed(1)}" font-size="10" fill="#fbbf24">${num(minPct, 1)}%</text>
      ${bars}
      <path d="${line}" fill="none" stroke="#fbbf24" stroke-width="2" stroke-linejoin="round"/>
      ${series.map((x, i) => `<circle cx="${cx(i).toFixed(1)}" cy="${yp(x.intraPct).toFixed(1)}" r="${i === selected ? 4 : 2.2}" fill="#fbbf24"/>`).join('')}
    </svg>`;
  };

  const renderCascadeFuel = async mount => {
    mount.innerHTML = '<p class="shipping-empty">봉쇄 캐스케이드 데이터를 불러오는 중…</p>';
    const [cap, market] = await Promise.all([load(ROUTES_URL), load(FUELEU_URL).catch(() => null)]);
    const cascade = cap.container_cascade;
    if (!cascade?.scenarios?.length) throw new Error('컨테이너 캐스케이드 데이터가 없습니다');
    const trades = cascadeTrades(cap);
    const top = market?.prices?.latest_topbar;
    const poolPrice = Number.isFinite(top?.value_eur_per_tco2e) ? top.value_eur_per_tco2e : 0;
    const scenarios = cascade.scenarios;
    const months = scenarios[0].months.length - 1;

    mount.innerHTML = panel('BLOCKADE → BUNKER DEMAND', '홍해(수에즈)가 막히면 연료 수요는 어떻게 바뀌나', `
      <form data-cascade-fuel>
        <div class="bunker-scn" role="group" aria-label="시나리오">${scenarios.map(sc => `<button type="button" data-scn="${esc(sc.id)}" aria-pressed="${sc.id === 'base'}"><span class="shipping-color-dot" style="background:${CASCADE_SCN_COLOR[sc.id] || '#38bdf8'}"></span>${esc(sc.label_ko)}</button>`).join('')}</div>
        <div class="regcost-form bunker-main-inputs">
          <label>봉쇄 후 <output name="monthOut"></output><input name="month" type="range" min="0" max="${months}" step="1" value="3"></label>
          <label>VLSFO 가격 ($/t${priceHint()})<input name="vlsfo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.vlsfo}"></label>
          <label>EUA 가격 (€/t, 가정값)<input name="eua" type="number" min="0" step="1" value="${window.ShippingRegCost?.DEFAULT_EUA_EUR ?? 80}"></label>
        </div>
      </form>
      <p class="bunker-headline" data-cf-headline></p>
      <div class="shipping-kpi-grid" data-cf-kpis></div>
      <h3 class="bunker-subhead">늘어난 연료는 순증인가, 옮겨 온 것인가</h3>
      <div class="bunker-split" data-cf-split></div>
      <div data-cf-bars style="margin-top:14px"></div>
      <h3 class="bunker-subhead">항로별 추가 연료 (선택한 달)</h3>
      <div class="shipping-table-wrap"><table class="shipping-table compact-table"><thead><tr><th>항로</th><th style="text-align:right">더 투입한 선복</th><th style="text-align:right">월 추가 연료</th><th style="text-align:right">월 추가 연료비</th></tr></thead><tbody data-cf-rows></tbody></table></div>
      <p class="shipping-note">선복·시나리오·월별 흐름은 해운 › 봉쇄 시뮬레이터의 컨테이너 흐름(캐스케이딩) 모델 값을 그대로 씁니다. 연료는 "그 달 더 투입된 선복 × TEU당 해상 하루 연료 × 30.4일 × 해상 비중"입니다. TEU당 연료 = EMSA MRV 컨테이너선 하루 소비(중앙값~상위 10%) ÷ 그 항로 대표 선형 TEU(주간 서비스 루프 가정)이고, 대표 항로가 없는 항로는 두 아시아–유럽 항로 평균을 씁니다. 역내 아시아 벙커 수요는 빠진 선복 비율만큼 준다고 가정했습니다. 가격·EUA 는 가정값입니다.</p>`,
      badge('모델 추정', '시뮬레이터 캐스케이드 × MRV 연료 강도, 가격은 가정값'));

    const f = mount.querySelector('[data-cascade-fuel]');
    let scn = 'base';
    const rc = window.ShippingRegCost?.engine, fe = window.ShippingFuelEU?.engine;
    const update = () => {
      const sc = scenarios.find(x => x.id === scn) || scenarios[0];
      const m = +f.month.value;
      f.monthOut.value = `${m}개월 차`;
      const price = readNumber(f.vlsfo, 'VLSFO 가격'), eua = readNumber(f.eua, 'EUA 가격');
      const headline = mount.querySelector('[data-cf-headline]');
      if (price.error || eua.error) { headline.innerHTML = inputError(price.error || eua.error); return; }
      const r = cascadeFuel({ trades, totalAdditionalTeu: cascade.total_additional_teu, month: sc.months[m] });
      const p = price.value;
      // EU ETS·FuelEU: 우회 항로가 모두 유럽 기항이라 역외↔EU 50% 로 본다 (2026년 규정)
      const regPerT = rc && fe ? rc.voyageCost(fe, { year: 2026, fuel: 'hfo', tonnes: 1000, scope: 'extra_eu', euaPrice: eua.value, poolPrice }).total_eur / 1000 : 0;
      const man = v => num(v / 1e4, v < 1e5 ? 1 : 0);
      const kt = v => `${man(v)}만 t`;
      const rng = (lo, hi, fmt) => fmt === kt ? `${man(lo)}만–${man(hi)}만 t` : `${fmt(lo)}–${fmt(hi)}`;

      headline.innerHTML = m === 0
        ? '봉쇄 전(0개월 차)입니다. 슬라이더를 오른쪽으로 옮겨 보세요.'
        : `<b>${esc(sc.label_ko)}</b> 시나리오 <b>${m}개월 차</b>: 아시아–유럽 배들이 희망봉으로 돌면서 <b>${num(r.gapTeu / 1e6, 2)}M TEU</b>를 더 투입해야 하고, 그 배들이 매달 연료 <b>약 ${man((r.fuelLow + r.fuelHigh) / 2)}만 t</b>(${rng(r.fuelLow, r.fuelHigh, kt)}), 돈으로 <b>약 ${musd((r.fuelLow + r.fuelHigh) / 2 * p)}</b>를 더 씁니다. 그중 <b>${num(r.freshShare * 100, 0)}%</b>는 세계 전체로 늘어난 연료입니다.
           ${r.intraAsiaPulledTeu >= 500
             ? `이 선복을 메우려 역내 아시아에서 <b>${num(r.intraAsiaPulledTeu / 1e4, 1)}만 TEU</b>를 빼 와 역내 선복이 <b>${num(Math.abs(r.intraAsiaChangePct), 1)}%</b> 줄고, 역내 아시아 벙커 수요도 그만큼 줄어든다고 볼 수 있습니다.`
             : '이 시점에는 신조선 인도가 차출분을 메워 역내 아시아 선복이 원래 수준으로 돌아왔습니다.'}`;

      mount.querySelector('[data-cf-kpis]').innerHTML = [
        kpi('월 추가 연료 (중간값)', `약 ${man((r.fuelLow + r.fuelHigh) / 2)}만 t`, `범위 ${rng(r.fuelLow, r.fuelHigh, kt)} · 연 약 ${num((r.fuelLow + r.fuelHigh) * 6 / 1e6, 1)}M t`, true),
        kpi('월 추가 연료비', `약 ${musd((r.fuelLow + r.fuelHigh) / 2 * p)}`, `범위 ${rng(r.fuelLow * p, r.fuelHigh * p, musd)} · VLSFO $${num(p)}/t 가정`),
        kpi('월 EU 규제비용 추가', `약 ${musd((r.fuelLow + r.fuelHigh) / 2 * regPerT * 1.1)}`, `범위 ${rng(r.fuelLow * regPerT * 1.1, r.fuelHigh * regPerT * 1.1, musd)} · ETS+FuelEU, 역외↔EU 50%, 2026, 환율 1.1 가정`),
        kpi('역내 아시아 선복', r.intraAsiaPulledTeu >= 500 ? `−${num(Math.abs(r.intraAsiaChangePct), 1)}%` : '원상 복구', r.intraAsiaPulledTeu >= 500 ? `${num(r.intraAsiaPulledTeu / 1e4, 1)}만 TEU 차출 → 역내 벙커 수요 비슷한 비율 감소` : '신조선 인도로 차출분 대체')
      ].join('');

      const series = sc.months.map(mo => {
        const x = cascadeFuel({ trades, totalAdditionalTeu: cascade.total_additional_teu, month: mo });
        return { fresh: (x.netNewLow + x.netNewHigh) / 2, moved: (x.movedLow + x.movedHigh) / 2, intraPct: x.intraAsiaChangePct };
      });
      mount.querySelector('[data-cf-bars]').innerHTML = fuelBars(series, m);

      const fresh = r.freshShare * 100;
      mount.querySelector('[data-cf-split]').innerHTML = r.gapTeu > 0 ? `
        <div class="bunker-split-bar"><i style="width:${fresh.toFixed(1)}%"></i><b style="width:${(100 - fresh).toFixed(1)}%"></b></div>
        <div class="bunker-split-legend">
          <span><i class="dot fresh"></i>세계 전체 순증 ${num(fresh, 0)}% — 유휴선·신조선이 메운 몫, 월 ${rng(r.netNewLow, r.netNewHigh, kt)}</span>
          <span><i class="dot moved"></i>다른 항로에서 옮겨 온 몫 ${num(100 - fresh, 0)}% — 태평양·역내 아시아·기타 항로에서 빼 온 배, 월 ${rng(r.movedLow, r.movedHigh, kt)}</span>
        </div>
        <p class="shipping-note">옮겨 온 몫은 그 배가 원래 항로에서 쓰던 연료가 우회 항로로 이동한 것이라, 세계 벙커 판매량을 늘리지 않고 <b>어느 항구에서 넣느냐</b>를 바꿉니다. 봉쇄 초기에는 옮겨 온 몫이 크지만, 신조선 인도가 쌓이면서 빼 온 배가 원래 항로로 돌아가 순증 비중이 커집니다 (아래 막대의 초록 부분).</p>` : '<p class="shipping-empty">봉쇄 전이라 추가 투입이 없습니다.</p>';

      mount.querySelector('[data-cf-rows]').innerHTML = r.rows.map(x => `<tr><td>${esc(x.name_ko)}</td>
        <td style="text-align:right">${num(x.teu / 1e4, 1)}만 TEU</td><td style="text-align:right">${rng(x.fuelLow, x.fuelHigh, kt)}</td>
        <td style="text-align:right;font-weight:600">${rng(x.fuelLow * p, x.fuelHigh * p, musd)}</td></tr>`).join('');
    };
    f.addEventListener('input', update);
    f.querySelectorAll('[data-scn]').forEach(btn => btn.addEventListener('click', () => {
      scn = btn.dataset.scn;
      f.querySelectorAll('[data-scn]').forEach(b => b.setAttribute('aria-pressed', String(b === btn)));
      update();
    }));
    update();
  };

  // ---------------------------------------------------------- 진입점

  const VIEWS = { shipping_bunker: renderCost, shipping_bunker_cascade: renderCascadeFuel, shipping_bunker_trade: renderTrade, shipping_bunker_market: renderMarket };

  const render = (mount, view = 'shipping_bunker') => {
    pricesReady.then(() => (VIEWS[view] || renderCost)(mount)).catch(e => {
      console.error('Bunker view failed:', e);
      mount.innerHTML = `<div class="shipping-error"><strong>벙커 화면을 불러오지 못했습니다.</strong><p>${esc(e.message)}</p></div>`;
    });
  };

  // 해운 › 역내 아시아 화면 아래에 붙이는 연료 패널
  const renderIntraAsiaPanel = mount => pricesReady.then(() => renderIntraAsiaFuel(mount)).catch(e => {
    console.error('Intra-Asia bunker panel failed:', e);
    mount.innerHTML = '';
  });

  // PRICE_DEFAULTS: the global container flow page prices a lane's voyage with the same assumptions.
  window.ShippingBunker = { render, renderIntraAsiaPanel, engine, PRICE_DEFAULTS, BRENT_LINK, pricesReady };
})();
