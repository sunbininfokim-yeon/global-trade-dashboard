// 규제 비용 한눈에: ETS obligation + FuelEU cost for one voyage.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const fueleu = require(path.join(here, '../../New for anti/shipping-fueleu.js'));
const regcost = require(path.join(here, '../../New for anti/shipping-regcost.js'));

const close = (a, b, where) => assert.ok(Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(b)), `${where}: ${a} != ${b}`);
const base = { year: 2026, fuel: 'hfo', tonnes: 4200, scope: 'extra_eu', euaPrice: 80, poolPrice: 83.15 };

test('ETS obligation = emissions x 50% route weight x phase, priced at the EUA input', () => {
  const r = regcost.voyageCost(fueleu, base);
  const f = fueleu.FUELS.hfo;
  const perTonne = f.cf_co2 + f.cf_ch4 * 25 + f.cf_n2o * 298;
  close(r.ets.emissions_tco2e, 4200 * perTonne, 'emissions');
  close(r.ets.obligation_eua, 4200 * perTonne * 0.5, 'obligation');
  close(r.ets.cost_eur, 4200 * perTonne * 0.5 * 80, 'cost');
});

test('ETS phase-in and CO2-only years follow the directive', () => {
  assert.equal(regcost.ETS_PHASE(2024), 0.4);
  assert.equal(regcost.ETS_PHASE(2025), 0.7);
  assert.equal(regcost.ETS_PHASE(2030), 1);
  const co2 = regcost.voyageCost(fueleu, { ...base, year: 2025 });
  close(co2.ets.emissions_tco2e, 4200 * fueleu.FUELS.hfo.cf_co2, 'CO2 only in 2025');
  // LNG slip counts as CH4 from 2026.
  const lng = fueleu.FUELS.lng_otto_ms;
  const slip = lng.slip / 100;
  close(regcost.etsTonnesPerFuelTonne(lng, 2026),
    (1 - slip) * (lng.cf_co2 + lng.cf_ch4 * 25 + lng.cf_n2o * 298) + slip * 25, 'slip');
});

test('FuelEU numbers are the FuelEU engine\'s own, and the cheaper of pool vs penalty is applied', () => {
  const r = regcost.voyageCost(fueleu, base);
  const direct = fueleu.ship([{ fuel: 'hfo', tonnes: 4200, scope: 'extra_eu' }], 2026);
  close(r.fueleu.compliance_balance_tco2e, direct.compliance_balance_tco2e, 'balance');
  close(r.fueleu.penalty_eur, direct.penalty_eur, 'penalty');
  assert.ok(r.fueleu.compliance_balance_tco2e < 0, 'HFO is short in 2026');
  close(r.fueleu.pool_cost_eur, -direct.compliance_balance_tco2e * 83.15, 'pool');
  close(r.fueleu.cost_eur, Math.min(r.fueleu.pool_cost_eur, r.fueleu.penalty_eur), 'applied');
  assert.equal(r.fueleu.cheaper, 'pool');
  close(r.total_eur, r.ets.cost_eur + r.fueleu.cost_eur, 'total');
});

test('a surplus fuel costs nothing under FuelEU and reports what the surplus could sell for', () => {
  const r = regcost.voyageCost(fueleu, { ...base, fuel: 'lng_diesel_ss' });
  assert.ok(r.fueleu.compliance_balance_tco2e > 0);
  assert.equal(r.fueleu.cost_eur, 0);
  assert.equal(r.fueleu.cheaper, null);
  close(r.fueleu.surplus_value_eur, r.fueleu.compliance_balance_tco2e * 83.15, 'surplus value');
});

test('intra-EU voyages count in full under both regimes', () => {
  const half = regcost.voyageCost(fueleu, base);
  const full = regcost.voyageCost(fueleu, { ...base, scope: 'intra_eu' });
  close(full.ets.obligation_eua, half.ets.obligation_eua * 2, 'ETS doubles');
  close(full.fueleu.compliance_balance_tco2e, half.fueleu.compliance_balance_tco2e * 2, 'FuelEU doubles');
});

test('bad input fails loudly', () => {
  assert.throws(() => regcost.voyageCost(fueleu, { ...base, scope: 'nowhere' }), /항차 범위/);
  assert.throws(() => regcost.voyageCost(fueleu, { ...base, tonnes: 0 }), /연료량/);
  assert.throws(() => regcost.voyageCost(fueleu, { ...base, euaPrice: -1 }), /가격/);
});
