// 해운 › 벙커(선박유): 항차 연료비·우회·주유지·약관 기한·트레이드 손익 엔진.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const b = require(path.join(here, '../../New for anti/shipping-bunker.js'));

const close = (a, e, where, tol = 1e-9) => assert.ok(Math.abs(a - e) <= tol * Math.max(1, Math.abs(e)), `${where}: ${a} != ${e}`);

// Fratelli Cosulich GT&C (Edition January 2026) 수치
const cosulich = { qty_tolerance_pct: 5, quality_notice_days: 7, quality_full_claim_days: 30, suit_time_bar_months: 3,
  payment_days: 30, late_interest_pct_per_30d: 2, cancellation_fee_usd_mt: 6, liability_cap_usd: 500000 };

test('속도 세제곱 근사: 17→14노트면 하루 소비가 (14/17)^3 배', () => {
  close(b.burnAtSpeed(100, 17, 14), 100 * Math.pow(14 / 17, 3), 'burn');
  close(b.burnAtSpeed(100, 17, 17), 100, 'same speed');
});

test('항차 연료: 거리/속도로 해상일수, ECA 비중은 MGO, 정박은 MGO', () => {
  const r = b.voyageFuel({ distanceNm: 10200, speedKn: 17, burnPerSeaDay: 90, portDays: 5, portBurnPerDay: 6,
    ecaSharePct: 10, prices: { vlsfo: 560, mgo: 720 } });
  close(r.seaDays, 25, 'sea days');                 // 10200 / (17*24)
  close(r.vlsfoT, 25 * 90 * 0.9, 'vlsfo');
  close(r.mgoT, 25 * 90 * 0.1 + 30, 'mgo');
  close(r.costUsd, r.vlsfoT * 560 + r.mgoT * 720, 'cost');
  close(r.costPerDayUsd, r.costUsd / 30, 'per day');
  assert.throws(() => b.voyageFuel({ distanceNm: 0, speedKn: 17, burnPerSeaDay: 90, prices: { vlsfo: 1, mgo: 1 } }));
});

test('희망봉 우회 3,500nm @17노트, 90t/일 → 약 8.6일·772t', () => {
  const d = b.detourExtra({ extraNm: 3500, speedKn: 17, burnPerSeaDay: 90, priceUsd: 560 });
  close(d.days, 3500 / 408, 'days');
  close(d.fuelT, 3500 / 408 * 90, 'fuel');
  close(d.costUsd, 3500 / 408 * 90 * 560, 'cost');
});

test('주유지 비교: 싼 항구도 이탈 거리 연료를 더하면 비싸질 수 있다', () => {
  const near = b.bunkerPortCost({ qtyT: 3000, priceUsd: 565, speedKn: 17, burnPerSeaDay: 90 });
  const far = b.bunkerPortCost({ qtyT: 3000, priceUsd: 560, deviationNm: 600, speedKn: 17, burnPerSeaDay: 90 });
  assert.equal(near.total, 3000 * 565);
  assert.ok(far.total > near.total, 'deviation eats the $5/t discount');
});

test('통지 마감: 72시간, 토·일 제외 (싱가포르 현지 기준)', () => {
  // 월 2026-12-14 12:00 SGT → 수 12-09 12:00 SGT
  const d = b.noticeDeadline(new Date('2026-12-14T04:00:00Z'), 72, { tz: 'Asia/Singapore' });
  assert.equal(d.toISOString(), '2026-12-09T04:00:00.000Z');
  const h = b.noticeDeadline(new Date('2026-12-11T04:00:00Z'), 72, { tz: 'Asia/Singapore', holidays: ['2026-12-09'] });
  assert.equal(h.toISOString(), '2026-12-07T04:00:00.000Z');
  const plain = b.noticeDeadline(new Date('2026-12-14T04:00:00Z'), 72, { excludeWeekends: false });
  assert.equal(plain.toISOString(), '2026-12-11T04:00:00.000Z');
});

test('클레임 기한: 품질 7일·상세 30일·제소 3개월·지불 30일, 월말은 말일', () => {
  const r = b.claimDeadlines(new Date('2026-11-30T02:00:00Z'), cosulich);
  assert.equal(r.qualityNoticeBy.toISOString(), '2026-12-07T02:00:00.000Z');
  assert.equal(r.qualityFullClaimBy.toISOString(), '2026-12-30T02:00:00.000Z');
  assert.equal(r.suitBy.toISOString(), '2027-02-28T02:00:00.000Z');
  assert.equal(r.paymentDue.toISOString(), '2026-12-30T02:00:00.000Z');
});

test('back-to-back: 같은 약관이면 경고 없음, 선주에게 14일·45일을 주면 두 건', () => {
  assert.deepEqual(b.termMismatches(cosulich, cosulich), []);
  const r = b.termMismatches(cosulich, { ...cosulich, quality_notice_days: 14, payment_days: 45 });
  assert.deepEqual(r.map(m => m.term), ['품질 클레임 통지 기간', '지불 기일']);
  const tol = b.termMismatches(cosulich, { ...cosulich, qty_tolerance_pct: 2 });
  assert.deepEqual(tol.map(m => m.term), ['수량 허용오차']);
});

test('연체 이자 30일당 2% 복리, 취소 청구액, 신용 검사', () => {
  assert.equal(b.overdueInterest(100000, 30, 2), 2000);
  assert.equal(b.overdueInterest(100000, 60, 2), 4040);
  assert.equal(b.overdueInterest(100000, 0, 2), 0);
  assert.equal(b.cancellationClaim(500, 6, 620, 600), 13000);
  assert.equal(b.cancellationClaim(500, 6, 600, 650), 3000);
  assert.deepEqual(b.creditCheck(600000, 840000, 1500000), { ok: true, utilisationPct: 96 });
  assert.deepEqual(b.creditCheck(1000000, 840000, 1500000), { ok: false, utilisationPct: 122.67 });
  assert.equal(b.creditCheck(0, 1, 0).ok, false);
});

test('스왑이 월평균 연동 공급가 변동을 상쇄해 계약 시점 마진을 지킨다', () => {
  const qty = 1500, sell = 560, buyAtRef = 552, ref = 575, avg = 600;
  const buyFloating = avg + (buyAtRef - ref);           // 577
  const unhedged = b.dealPnl({ qtyT: qty, buyPrice: buyFloating, sellPrice: sell });
  assert.equal(unhedged.total, -25500);                // 1500 × (560 − 577)
  const hedged = b.dealPnl({ qtyT: qty, buyPrice: buyFloating, sellPrice: sell, hedge: { side: 'buy', fixed: ref, average: avg, qtyT: qty } });
  assert.equal(hedged.hedge, 37500);                    // 1500 × (600 − 575)
  assert.equal(hedged.total, qty * (sell - buyAtRef));  // 12,000 고정
  assert.equal(b.swapSettlement('sell', 575, 600, 1000), -25000);
});

test('역내 아시아 근사 항해거리: 대권거리 × 1.1, 공개 항해거리와 대략 맞는다', () => {
  close(b.seaDistanceNm('busan', 'shanghai'), b.greatCircleNm(b.HUB_COORDS.busan, b.HUB_COORDS.shanghai) * 1.1, 'factor');
  const near = (a, c, lo, hi) => { const d = b.seaDistanceNm(a, c); assert.ok(d >= lo && d <= hi, `${a}-${c} ${d}`); };
  near('busan', 'shanghai', 430, 560);          // 공개 항해거리 약 470 nm
  near('shanghai', 'singapore', 2000, 2450);    // 약 2,200 nm
  near('hong_kong', 'singapore', 1300, 1650);   // 약 1,450 nm
  close(b.seaDistanceNm('busan', 'shanghai'), b.seaDistanceNm('shanghai', 'busan'), 'symmetric');
  assert.throws(() => b.seaDistanceNm('busan', 'atlantis'));
});

test('루프 거리는 마지막 항에서 첫 항으로 돌아오는 구간까지 더한다', () => {
  const loop = ['busan', 'shanghai', 'hong_kong', 'singapore'];
  const legs = b.seaDistanceNm('busan', 'shanghai') + b.seaDistanceNm('shanghai', 'hong_kong')
    + b.seaDistanceNm('hong_kong', 'singapore') + b.seaDistanceNm('singapore', 'busan');
  close(b.loopDistanceNm(loop), legs, 'loop');
});

test('봉쇄 캐스케이드 연료: 그 달 메운 선복을 항로 비중대로 나눠 연료로, 유휴선·신조선 몫은 순증', () => {
  const trades = [
    { id: 'ne', name_ko: '아시아↔북유럽', additional_teu: 600, intensityLow: 0.002, intensityHigh: 0.005, seaShare: 0.9 },
    { id: 'med', name_ko: '아시아↔지중해', additional_teu: 400, intensityLow: 0.003, intensityHigh: 0.006, seaShare: 0.8 }
  ];
  const month = { demand_gap_teu: 500, idle_used_teu: 100, deliveries_used_teu: 50, pulled_by_donor_teu: { intra_asia: 40 }, intra_asia_capacity_change_pct: -1.5 };
  const r = b.cascadeFuel({ trades, totalAdditionalTeu: 1000, month });
  close(r.rows[0].teu, 300, 'ne teu');
  close(r.rows[0].fuelLow, 300 * 30.4 * 0.9 * 0.002, 'ne low');
  close(r.rows[1].fuelHigh, 200 * 30.4 * 0.8 * 0.006, 'med high');
  close(r.fuelLow, r.rows[0].fuelLow + r.rows[1].fuelLow, 'sum');
  close(r.freshShare, 0.3, 'fresh share');
  close(r.netNewHigh + r.movedHigh, r.fuelHigh, 'split adds up');
  assert.equal(r.intraAsiaPulledTeu, 40);
  assert.equal(r.intraAsiaChangePct, -1.5);
  const zero = b.cascadeFuel({ trades, totalAdditionalTeu: 1000, month: { demand_gap_teu: 0 } });
  assert.equal(zero.fuelHigh, 0); assert.equal(zero.freshShare, 0);
});
