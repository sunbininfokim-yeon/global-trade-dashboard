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

  const engine = {
    burnAtSpeed, voyageFuel, detourExtra, bunkerPortCost, noticeDeadline, claimDeadlines, termMismatches,
    overdueInterest, cancellationClaim, creditCheck, swapSettlement, dealPnl, addMonths
  };
  if (typeof module !== 'undefined' && module.exports) module.exports = engine;
  if (typeof window === 'undefined') return;

  // ------------------------------------------------------------------ 화면

  const FUELEU_URL = '/public/data/fueleu_market_v1.json';
  const ROUTES_URL = '/public/data/shipping_capacity_v1.json';
  // 가정값 (실제 시세 아님). 독자가 바꿔 넣는다.
  const PRICE_DEFAULTS = { vlsfo: 560, mgo: 720, hsfo: 450 };
  const EURUSD_DEFAULT = 1.1;
  const VLSFO_MJ_PER_T = 41_000; // MRV 에너지(MJ) → 연료 톤 환산 근사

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
  const musd = v => Number.isFinite(v) ? `$${num(v / 1e6, 2)}M` : '—';
  const kpi = (label, value, note = '', featured = false) =>
    `<article class="shipping-kpi${featured ? ' featured' : ''}"><span class="shipping-kpi-label">${esc(label)}</span><strong>${value}</strong><small>${esc(note)}</small></article>`;
  const panel = (kicker, title, body, extra = '') =>
    `<section class="shipping-panel"><div class="shipping-panel-heading"><div><p class="shipping-panel-kicker">${esc(kicker)}</p><h2>${esc(title)}</h2></div>${extra}</div>${body}</section>`;
  const badge = (text, title) => `<span class="shipping-badge estimated" title="${esc(title)}">${esc(text)}</span>`;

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
    <form class="regcost-form" data-bunker-cost>
      <label>항로<select name="route">${routeOpts}</select></label>
      <label>선박 크기 (MRV 분위수)<select name="size">${SIZE_Q.map(([k, l]) => `<option value="${k}"${k === 'p75' ? ' selected' : ''}>${esc(l)}</option>`).join('')}</select></label>
      <label>운항 속도 (노트)<input name="speed" type="number" min="8" max="24" step="0.5"></label>
      <label>해상 하루 소비량 (t/일)<input name="burn" type="number" min="1" step="1" placeholder="MRV 값 없음 — 직접 입력"></label>
      <label>ECA 구간 비중 (%)<input name="eca" type="number" min="0" max="100" step="1" value="5"></label>
      <label>VLSFO 가격 ($/t, 가정값)<input name="vlsfo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.vlsfo}"></label>
      <label>MGO 가격 ($/t, 가정값)<input name="mgo" type="number" min="0" step="5" value="${PRICE_DEFAULTS.mgo}"></label>
      <label>EU 기항<select name="scope"><option value="none">EU 무관</option><option value="extra_eu" selected>역외↔EU (50%)</option><option value="intra_eu">EU 역내 (100%)</option></select></label>
      <label>EUA 가격 (€/t, 가정값)<input name="eua" type="number" min="0" step="1" value="${window.ShippingRegCost?.DEFAULT_EUA_EUR ?? 80}"></label>
      <label>EUR/USD (가정값)<input name="fx" type="number" min="0.5" step="0.01" value="${EURUSD_DEFAULT}"></label>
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
      const a = rc.voyageCost(fe, { year, fuel: 'hfo', tonnes: v.vlsfoT, scope: input.scope, euaPrice: input.eua, poolPrice: poolPrice ?? 0 });
      const b = v.mgoT > 0 ? rc.voyageCost(fe, { year, fuel: 'mdo_mgo', tonnes: v.mgoT, scope: input.scope, euaPrice: input.eua, poolPrice: poolPrice ?? 0 }) : { total_eur: 0, ets: { cost_eur: 0 }, fueleu: { cost_eur: 0 } };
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
      id: r.id, label_ko: r.name_ko || r.label_ko || r.id, distance: r.model_inputs?.distance_nm_one_way, refSpeed: r.model_inputs?.speed_knots,
      portDaysRoundTrip: r.model_inputs?.port_days_round_trip ?? 4, shipType: ROUTE_SHIP_TYPE(r.id),
      detours: ((r.operational_profile?.detour_comparison?.options) || [])
        .filter(o => o.additional_nm_one_way > 0)
        .map(o => ({ label: o.label_ko, extraNm: o.additional_nm_one_way }))
    })).filter(r => r.distance > 0 && r.refSpeed > 0);
    if (!routes.length) throw new Error('항로 데이터가 비어 있습니다');

    mount.innerHTML = `
      ${panel('VOYAGE BUNKER COST', '항차 하나에 연료비가 얼마나 드나', `${costForm(routes, perDay)}<p class="shipping-note" data-bunker-basis></p><div data-bunker-result></div>`,
        badge('계산기', '연료 가격·EUA 는 가정값, 소비량은 EMSA MRV 공개 데이터'))}
      <p class="shipping-note">해상 하루 소비량은 EMSA MRV ${esc(supply?.year ?? '')}년 보고서(EU 기항 선박의 연간 연료 ÷ 해상 시간)의 선종별 분위수입니다. MRV 에는 선박 크기가 없어 분위수를 크기 대용으로 씁니다. 그 값은 항로의 기준 속도에서의 소비로 보고, 속도를 바꾸면 세제곱 근사로 조정합니다.</p>`;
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
      if (force || !form.speed.value) form.speed.value = route.refSpeed;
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
      if (!(burn > 0)) { out.innerHTML = '<p class="shipping-empty">해상 하루 소비량을 입력하세요.</p>'; return; }
      // 입력한 소비량은 항로 기준 속도에서의 값으로 보고 현재 속도로 조정
      const input = {
        speed, burnAtSpeed: burnAtSpeed(burn, route.refSpeed, speed), eca: Number(form.eca.value), vlsfo: Number(form.vlsfo.value),
        mgo: Number(form.mgo.value), scope: form.scope.value, eua: Number(form.eua.value), fx: Number(form.fx.value)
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

  // ---------------------------------------------------------- 2. 트레이드 흐름 데모

  // Fratelli Cosulich GT&C (Edition January 2026) 의 수치. 데모의 공급자 약관으로 쓴다.
  const REF_AVG = 575; // 계약 시점의 인도 월 지수 월평균 예상치 (가정)
  const SUPPLIER_GTC = { qty_tolerance_pct: 5, quality_notice_days: 7, quality_full_claim_days: 30, suit_time_bar_months: 3,
    payment_days: 30, late_interest_pct_per_30d: 2, cancellation_fee_usd_mt: 6, liability_cap_usd: 500_000 };

  const tradeForm = () => `
    <form class="regcost-form" data-bunker-trade>
      <label>수량 (t, VLSFO)<input name="qty" type="number" min="100" step="100" value="1500"></label>
      <label>매수가 — 공급자 ($/t, 월평균 575 기준)<input name="buy" type="number" min="0" step="1" value="552"></label>
      <label>매도가 — 선주 ($/t)<input name="sell" type="number" min="0" step="1" value="560"></label>
      <label>싱가포르 ETA (현지)<input name="eta" type="datetime-local" value="2026-12-21T08:00"></label>
      <label>선주 신용 한도 ($)<input name="limit" type="number" min="0" step="50000" value="1500000"></label>
      <label>선주 기존 미수 ($)<input name="exposure" type="number" min="0" step="50000" value="600000"></label>
      <label>선주에게 준 품질 클레임 기간 (일)<input name="sq" type="number" min="1" step="1" value="14"></label>
      <label>선주 지불 기일 (일)<input name="sp" type="number" min="0" step="1" value="30"></label>
      <label>선주 수량 허용오차 (±%)<input name="st" type="number" min="0" step="0.5" value="5"></label>
      <label>인도 월 실제 월평균 ($/t, 계약 시 예상 575)<input name="avg" type="number" min="0" step="1" value="600"></label>
      <label>스왑 헤지<select name="hedge"><option value="buy" selected>매수 스왑 @$575</option><option value="none">헤지 안 함</option></select></label>
    </form>`;

  const fmtDt = d => d ? new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Singapore', dateStyle: 'medium', timeStyle: 'short' }).format(d) : '—';

  const tradeResult = f => {
    const qty = +f.qty.value, buy = +f.buy.value, sell = +f.sell.value;
    const etaLocal = f.eta.value;
    const eta = new Date(`${etaLocal}:00+08:00`);
    const sellValue = qty * sell;
    const credit = creditCheck(+f.exposure.value, sellValue, +f.limit.value);
    const ours = { ...SUPPLIER_GTC, quality_notice_days: +f.sq.value, payment_days: +f.sp.value, qty_tolerance_pct: +f.st.value };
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
    const avg = +f.avg.value;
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

    return `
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
      ${panel('TRADE FLOW DEMO', '벙커 트레이더의 거래 한 건', `<p class="shipping-note">선주 선박이 싱가포르에서 VLSFO 를 받는다. 트레이더는 공급자에게서 사서(공급자 약관) 선주에게 판다(자사 약관). 값을 바꿔 신용·약관·헤지가 어떻게 반응하는지 보세요.</p>${tradeForm()}<div data-bunker-trade-result></div>`,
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

  // ---------------------------------------------------------- 진입점

  const VIEWS = { shipping_bunker: renderCost, shipping_bunker_trade: renderTrade, shipping_bunker_market: renderMarket };

  const render = (mount, view = 'shipping_bunker') => {
    Promise.resolve((VIEWS[view] || renderCost)(mount)).catch(e => {
      console.error('Bunker view failed:', e);
      mount.innerHTML = `<div class="shipping-error"><strong>벙커 화면을 불러오지 못했습니다.</strong><p>${esc(e.message)}</p></div>`;
    });
  };

  window.ShippingBunker = { render, engine };
})();
