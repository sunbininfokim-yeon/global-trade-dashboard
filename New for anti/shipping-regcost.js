// 해운 › 탈탄소 규제 비용 › 규제 비용 한눈에: one voyage's EU ETS and FuelEU cost.
//
// FuelEU is not re-implemented here: the compliance balance and penalty come
// from window.ShippingFuelEU.engine (itself held to tools/fueleu/engine.py).
// The ETS obligation is the same expression as shipping-carbon.js's
// `obligation` (emissions x route weight x phase factor); emissions use the
// FuelEU tank-to-wake factors so both regimes read the same fuel the same way.
(() => {
  // Directive 2003/87/EC as amended by (EU) 2023/959: 40% of 2024 emissions,
  // 70% of 2025, all from 2026; CH4 and N2O are covered from 2026.
  const ETS_PHASE = year => (year <= 2024 ? 0.4 : year === 2025 ? 0.7 : 1);
  const ETS_NON_CO2_FROM = 2026;
  const GWP = { CH4: 25, N2O: 298 };
  // Same split for both regimes: voyages within the EU and time at berth in
  // full, voyages into or out of the EU at half.
  const SCOPES = {
    extra_eu: { label: '역외↔EU 항차 (50%)', share: 0.5 },
    intra_eu: { label: 'EU 역내 항차 (100%)', share: 1 },
    at_berth: { label: 'EU 항만 정박 (100%)', share: 1 }
  };

  const etsTonnesPerFuelTonne = (factors, year) => {
    const slip = factors.slip / 100;
    if (year < ETS_NON_CO2_FROM) return (1 - slip) * factors.cf_co2;
    return (1 - slip) * (factors.cf_co2 + factors.cf_ch4 * GWP.CH4 + factors.cf_n2o * GWP.N2O) + slip * GWP.CH4;
  };

  const voyageCost = (fueleu, { year, fuel, tonnes, scope, euaPrice, poolPrice }) => {
    if (!SCOPES[scope]) throw new Error('항차 범위를 확인하세요');
    if (!(tonnes > 0)) throw new Error('연료량은 0보다 커야 합니다');
    if (!(euaPrice >= 0) || !(poolPrice >= 0)) throw new Error('가격은 0 이상이어야 합니다');
    const factors = fueleu.FUELS[fuel];
    if (!factors) throw new Error(`알 수 없는 연료: ${fuel}`);
    const share = SCOPES[scope].share;

    const emissions = tonnes * etsTonnesPerFuelTonne(factors, year);
    const phase = ETS_PHASE(year);
    const obligation = emissions * share * phase;
    const ets = { emissions_tco2e: emissions, scope_share: share, phase_factor: phase, obligation_eua: obligation, cost_eur: obligation * euaPrice };

    const r = fueleu.ship([{ fuel, tonnes, scope }], year);
    const deficit = Math.max(0, -r.compliance_balance_tco2e);
    const poolCost = deficit * poolPrice;
    const cheaper = deficit === 0 ? null : (poolCost <= r.penalty_eur ? 'pool' : 'penalty');
    const fuelEu = {
      ghg_intensity: r.ghg_intensity, target: r.target, energy_mj: r.energy_mj,
      compliance_balance_tco2e: r.compliance_balance_tco2e,
      pool_cost_eur: poolCost, penalty_eur: r.penalty_eur, cheaper,
      cost_eur: deficit === 0 ? 0 : Math.min(poolCost, r.penalty_eur),
      surplus_value_eur: r.compliance_balance_tco2e > 0 ? r.compliance_balance_tco2e * poolPrice : 0
    };
    const total = ets.cost_eur + fuelEu.cost_eur;
    return { year, fuel, tonnes, scope, ets, fueleu: fuelEu, total_eur: total, per_fuel_tonne_eur: total / tonnes };
  };

  const engine = { voyageCost, etsTonnesPerFuelTonne, ETS_PHASE, SCOPES };
  if (typeof module !== 'undefined' && module.exports) module.exports = engine;
  if (typeof window === 'undefined') return;

  // ---------------------------------------------------------------------- UI

  const DATA_URL = '/public/data/fueleu_market_v1.json';
  // Not a market price: real EEX auction prices are not redistributed here
  // (see shipping-carbon.js). The reader can type the price they want.
  const DEFAULT_EUA_EUR = 80;
  const YEARS = [2025, 2026, 2027, 2028, 2029, 2030, 2035];
  const SWEEP_YEARS = [2025, 2026, 2030, 2035];

  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const num = (v, d = 0) => Number.isFinite(v) ? Number(v).toLocaleString('ko-KR', { maximumFractionDigits: d, minimumFractionDigits: d }) : '—';
  const eur = (v, d = 0) => Number.isFinite(v) ? `€${num(v, d)}` : '—';
  const kpi = (label, value, note = '', featured = false) =>
    `<article class="shipping-kpi${featured ? ' featured' : ''}"><span class="shipping-kpi-label">${esc(label)}</span><strong>${value}</strong><small>${esc(note)}</small></article>`;
  const panel = (kicker, title, body, extra = '') =>
    `<section class="shipping-panel"><div class="shipping-panel-heading"><div><p class="shipping-panel-kicker">${esc(kicker)}</p><h2>${esc(title)}</h2></div>${extra}</div>${body}</section>`;
  const row = (label, value) => `<div><span>${esc(label)}</span><strong>${value}</strong></div>`;

  let marketPromise = null;
  const loadMarket = () => {
    marketPromise = marketPromise || fetch(DATA_URL, { cache: 'no-cache' })
      .then(response => { if (!response.ok) throw new Error(`HTTP ${response.status}`); return response.json(); })
      .catch(error => { marketPromise = null; throw error; });
    return marketPromise;
  };

  const form = (fueleu, poolPrice) => `
    <form class="regcost-form" data-regcost-form>
      <label>보고연도<select name="year">${YEARS.map(y => `<option value="${y}"${y === 2026 ? ' selected' : ''}>${y}</option>`).join('')}</select></label>
      <label>연료<select name="fuel">${Object.entries(fueleu.FUELS).map(([key, f]) => `<option value="${key}"${key === 'hfo' ? ' selected' : ''}>${esc(f.label)}</option>`).join('')}</select></label>
      <label>항차 연료 사용량 (t)<input name="tonnes" type="number" min="1" step="100" value="4200"></label>
      <label>항차 범위<select name="scope">${Object.entries(SCOPES).map(([key, s]) => `<option value="${key}">${esc(s.label)}</option>`).join('')}</select></label>
      <label>EUA 가격 (€/t, 가정값)<input name="eua" type="number" min="0" step="1" value="${DEFAULT_EUA_EUR}"></label>
      <label>FuelEU 풀링 가격 (€/tCO2e)<input name="pool" type="number" min="0" step="1" value="${Number.isFinite(poolPrice) ? poolPrice : ''}"></label>
    </form>`;

  const readForm = root => {
    const f = new FormData(root.querySelector('[data-regcost-form]'));
    return {
      year: Number(f.get('year')), fuel: f.get('fuel'), tonnes: Number(f.get('tonnes')), scope: f.get('scope'),
      euaPrice: Number(f.get('eua')), poolPrice: Number(f.get('pool'))
    };
  };

  const resultHtml = (fueleu, input, poolSource) => {
    const r = voyageCost(fueleu, input);
    const fe = r.fueleu;
    const surplus = fe.compliance_balance_tco2e > 0;
    const sweep = SWEEP_YEARS.map(year => ({ year, ...voyageCost(fueleu, { ...input, year }) }));
    return `
      <div class="shipping-kpi-grid">
        ${kpi('규제 비용 합계', eur(r.total_eur), `연료 1t당 ${eur(r.per_fuel_tonne_eur, 1)}`, true)}
        ${kpi('EU ETS 배출권', eur(r.ets.cost_eur), `${num(r.ets.obligation_eua, 0)} EUA × €${num(input.euaPrice)}`)}
        ${kpi('FuelEU 부족분', surplus ? '잉여' : eur(fe.cost_eur), surplus
          ? `${num(fe.compliance_balance_tco2e, 1)} tCO2e 잉여 · 풀링 시 약 ${eur(fe.surplus_value_eur)}`
          : `${fe.cheaper === 'pool' ? '풀링 매입' : '부담금 납부'}이 더 쌈`)}
        ${kpi('FuelEU 집약도', `${num(fe.ghg_intensity, 2)}`, `한도 ${num(fe.target, 2)} gCO2e/MJ`)}
      </div>
      <div class="shipping-grid two-columns" style="margin-top:16px">
        ${panel('EU ETS', '배출권 의무', `<div class="shipping-definition-list">
          ${row('항차 배출량', `${num(r.ets.emissions_tco2e, 0)} tCO2e`)}
          ${row('항차 범위 비중', `${num(r.ets.scope_share * 100)}%`)}
          ${row(`${r.year}년 단계 비율`, `${num(r.ets.phase_factor * 100)}%`)}
          ${row('제출 의무', `${num(r.ets.obligation_eua, 0)} EUA`)}
          ${row('비용', eur(r.ets.cost_eur))}
        </div><p class="shipping-note">${r.year < 2026 ? '2025년까지는 CO₂만 대상입니다.' : '2026년부터 CH₄·N₂O(메탄 슬립 포함)도 대상입니다.'} 배출계수는 FuelEU의 연소(TtW) 계수를 씁니다.</p>`)}
        ${panel('FUELEU MARITIME', '온실가스 집약도 준수', `<div class="shipping-definition-list">
          ${row('준수잔액', `${num(fe.compliance_balance_tco2e, 1)} tCO2e`)}
          ${row('풀링 매입 시', surplus ? '—' : eur(fe.pool_cost_eur))}
          ${row('부담금 납부 시', surplus ? '—' : eur(fe.penalty_eur))}
          ${row('적용 비용', surplus ? '0 (잉여)' : eur(fe.cost_eur))}
        </div><p class="shipping-note">부담금은 규정식(부족 에너지 × €2,400/t VLSFO 환산)입니다. 풀링 가격 기본값은 ${esc(poolSource)}로, 공개 호가 지수이며 체결가가 아닙니다.</p>`)}
      </div>
      ${panel('YEAR SWEEP', '같은 항차, 연도별 규제 비용', `<div class="shipping-table-wrap"><table class="shipping-table compact-table">
        <thead><tr><th>연도</th><th style="text-align:right">ETS</th><th style="text-align:right">FuelEU</th><th style="text-align:right">합계</th><th style="text-align:right">FuelEU 한도</th></tr></thead>
        <tbody>${sweep.map(s => `<tr${s.year === r.year ? ' class="is-selected"' : ''}>
          <td>${s.year}</td><td style="text-align:right">${eur(s.ets.cost_eur)}</td>
          <td style="text-align:right">${s.fueleu.compliance_balance_tco2e > 0 ? '잉여' : eur(s.fueleu.cost_eur)}</td>
          <td style="text-align:right;font-weight:600">${eur(s.total_eur)}</td>
          <td style="text-align:right">${num(s.fueleu.target, 2)}</td></tr>`).join('')}</tbody>
      </table></div><p class="shipping-note">가격은 같다고 두고 규정 일정만 바꿉니다. ETS는 2026년에 전액 적용, FuelEU 한도는 2030년(−6%)·2035년(−14.5%)에 강화됩니다.</p>`)}`;
  };

  const render = mount => {
    const fueleu = window.ShippingFuelEU?.engine;
    if (!fueleu) {
      mount.innerHTML = '<div class="shipping-error"><strong>FuelEU 계산 모듈을 불러오지 못했습니다.</strong></div>';
      return;
    }
    mount.innerHTML = '<p class="shipping-empty">풀링 가격을 불러오는 중…</p>';
    loadMarket().catch(() => null).then(market => {
      const top = market?.prices?.latest_topbar;
      const poolPrice = Number.isFinite(top?.value_eur_per_tco2e) ? top.value_eur_per_tco2e : null;
      const poolSource = poolPrice !== null ? `OceanScore OPX ${top.compliance_year}년분 최신값 €${num(poolPrice, 2)}` : '입력값';
      mount.innerHTML = `
        ${panel('VOYAGE COMPLIANCE COST', '항차 하나의 규제 비용', `${form(fueleu, poolPrice)}<div data-regcost-result></div>`,
          '<span class="shipping-badge estimated" title="EUA 가격은 가정값, 풀링 가격은 공개 호가 지수">계산기</span>')}
        <p class="shipping-note">EU 기항 항차 하나에 EU ETS 배출권과 FuelEU 부족분이 함께 붙습니다. 세부 조달·헤지와 풀링 판단은 옆 탭(EU ETS 탄소금융, FuelEU 풀링)에서 봅니다.</p>`;
      const result = mount.querySelector('[data-regcost-result]');
      const update = () => {
        try {
          result.innerHTML = resultHtml(fueleu, readForm(mount), poolSource);
        } catch (error) {
          result.innerHTML = `<p class="shipping-empty">${esc(error.message)}</p>`;
        }
      };
      mount.querySelector('[data-regcost-form]').addEventListener('input', update);
      update();
    });
  };

  window.ShippingRegCost = { render, engine, loadMarket, DEFAULT_EUA_EUR };
})();
