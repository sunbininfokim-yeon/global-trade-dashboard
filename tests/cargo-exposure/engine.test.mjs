// 해운 › 해협 노출도 엔진: 국가 쌍 교역을 해협별 비중으로 다시 묶는다.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(import.meta.url);
const E = require(path.join(here, '../../New for anti/cargo-exposure.js'));

const bulk = {
  countries: [{ iso3: 'KOR', name_ko: '한국' }, { iso3: 'SAU', name_ko: '사우디' }, { iso3: 'USA', name_ko: '미국' }, { iso3: 'CAN', name_ko: '캐나다' }],
  segments: [{ id: 'crude', name_ko: '원유', color: '#000' }],
  corridors: [{ id: 'hormuz', name_ko: '호르무즈' }, { id: 'panama', name_ko: '파나마' }, { id: 'cape_good_hope', name_ko: '희망봉' }],
  pairs: [
    { segment: 'crude', origin: 'SAU', destination: 'KOR', t: 60, sea_t: 60, mix: [{ sea_t: 60, lane: 'SAU|KOR' }] },
    // 반대 방향 키로만 저장된 항로도 찾는다
    { segment: 'crude', origin: 'USA', destination: 'KOR', t: 30, sea_t: 30, mix: [{ sea_t: 20, lane: 'USA|KOR' }, { sea_t: 10, lane: 'USA|KOR#panama' }] },
    // 육로(파이프라인)는 분모에만 들어간다
    { segment: 'crude', origin: 'CAN', destination: 'USA', t: 100, sea_t: null, mix: [] }
  ]
};
const bulkLanes = { lanes: [
  { key: 'KOR|SAU', a: 'KOR', b: 'SAU', corridors: ['hormuz'], closure_detours: { hormuz: { no_alternative: true } }, path: [] },
  { key: 'USA|KOR', a: 'USA', b: 'KOR', corridors: ['panama'], closure_detours: { panama: { no_alternative: false, extra_nm: 4000 } }, path: [] },
  { key: 'USA|KOR#panama', a: 'USA', b: 'KOR', corridors: ['cape_good_hope'], closure_detours: {}, path: [] }
] };
const container = {
  countries: [{ iso3: 'KOR', name_ko: '한국' }, { iso3: 'DEU', name_ko: '독일' }],
  corridors: [{ id: 'suez', name_ko: '수에즈' }],
  pairs: [
    { origin: 'KOR', destination: 'DEU', container_core_usd_annualized: 100, legs: [{ a: 'KOR', b: 'DEU', share: 0.8 }, { a: 'KOR', b: 'DEU_X', share: 0.2 }] }
  ]
};
const containerLanes = { lanes: [
  { a: 'DEU', b: 'KOR', corridors: ['suez'], closure_detours: { suez: { no_alternative: false, extra_nm: 3500 } }, path: [] },
  { a: 'KOR', b: 'DEU_X', overland: true, corridors: ['suez'], closure_detours: {}, path: [] }
] };

const model = E.build({ bulk, bulkLanes, container, containerLanes });

test('희망봉은 해협 목록에서 빠진다', () => {
  assert.deepEqual(model.corridors.map(c => c.id), ['hormuz', 'panama', 'suez']);
});

test('수입 비중: 분모는 국가 쌍 전체, 반대 방향 항로 키도 찾는다', () => {
  const crude = E.countryMatrix(model, 'KOR', 'import').find(r => r.segment.id === 'crude');
  assert.equal(crude.total, 90);
  assert.equal(crude.cells.hormuz.q, 60);
  assert.equal(crude.cells.hormuz.share, 60 / 90);
  assert.equal(crude.cells.hormuz.stranded_share, 60 / 90);
  assert.equal(crude.cells.panama.q, 20);          // 파나마를 못 지나는 선형 몫(10)은 빠진다
  assert.equal(crude.cells.panama.avg_extra_nm, 4000);
  assert.equal(crude.cells.panama.stranded_share, 0);
  assert.deepEqual(crude.cells.hormuz.partners, [['SAU', 60]]);
});

test('수출 쪽도 같은 국가 쌍으로 센다', () => {
  const sau = E.countryMatrix(model, 'SAU', 'export')[0];
  assert.equal(sau.cells.hormuz.share, 1);
});

test('육로만 있는 교역은 해협 칸이 없다', () => {
  const usa = E.countryMatrix(model, 'USA', 'import').find(r => r.segment.id === 'crude');
  assert.equal(usa.total, 100);
  assert.deepEqual(usa.cells, {});
});

test('컨테이너: 육로 구간은 분자에서 빠지고 분모에는 남는다', () => {
  const deu = E.countryMatrix(model, 'DEU', 'import').find(r => r.segment.id === E.CONTAINER);
  assert.equal(deu.total, 100);
  assert.equal(deu.cells.suez.q, 80);
  assert.equal(deu.cells.suez.share, 0.8);
});

test('해협 순위와 합계, 항로 목록', () => {
  const rank = E.corridorRanking(model, 'hormuz', 'crude', 'import');
  assert.equal(rank[0].iso3, 'KOR');
  assert.equal(E.corridorRanking(model, 'hormuz', 'crude', 'import', { minTotal: 100 }).length, 0);
  const totals = E.corridorTotals(model, 'suez');
  assert.deepEqual(totals.map(t => [t.segment.id, t.q]), [[E.CONTAINER, 80]]);
  const lanes = E.corridorLanes(model, 'hormuz', 'crude');
  assert.equal(lanes.length, 1);
  assert.equal(lanes[0].q, 60);
});

test('해협 안쪽 나라: 바다 교역 대부분이 우회로 없이 그 해협을 지나면 따로 둔다', () => {
  assert.equal(E.insideCorridor(model, 'SAU', 'hormuz'), true);
  assert.equal(E.insideCorridor(model, 'KOR', 'hormuz'), false);   // 60/90, 미국산은 우회 가능
  assert.equal(E.insideCorridor(model, 'USA', 'panama'), false);   // 우회로가 있으면 안쪽이 아니다
});

test('봉쇄 영향: 우회로 없는 몫은 끊기고 나머지는 지연, 기간·강도에 비례', () => {
  const r = E.closureImpact(model, 'hormuz', { days: 73, closure: 1, iso: 'KOR' });   // 73일 = 1/5년
  const crude = r.segments.find(s => s.segment.id === 'crude');
  assert.equal(crude.cut_q, 60 / 5);
  assert.equal(crude.delayed_q, 0);
  assert.deepEqual(crude.importers.map(i => i.iso3), ['KOR']);
  const kor = r.country.find(x => x.segment.id === 'crude');
  assert.equal(kor.cut_q, 12);
  assert.equal(kor.per_day_cut, 60 / 365);
  const half = E.closureImpact(model, 'panama', { days: 73, closure: 0.5, iso: 'KOR' });
  const p = half.segments.find(s => s.segment.id === 'crude');
  assert.equal(p.cut_q, 0);
  assert.equal(p.delayed_q, 20 / 5 / 2);
  assert.equal(p.extra_days, 4000 / (13 * 24));
});

test('소비 대비: 에너지는 발열량으로 PJ 환산해 기간 수요와 비교', () => {
  // LNG 1백만t × 49.2 GJ/t = 49.2 PJ, 연 492 PJ 수요의 73일분(98.4 PJ) 대비 50%
  assert.equal(E.consumptionShare({ q: 1e6, segId: 'lng', days: 73, demandPj: 492 }), 0.5);
  assert.equal(E.consumptionShare({ q: 1e6, segId: 'lpg', days: 73, demandPj: 492 }), null);   // LPG는 소비 자료 없음
  assert.equal(E.consumptionShare({ q: 1e6, segId: 'coal', days: 365, demandPj: 0 }), null);
});

test('사건: 여러 해협을 함께 막아도 한 항로는 한 번만, 선종별 강도', () => {
  // 한 해협만 막을 때는 해협별 계산과 같다
  const one = E.eventImpact(model, { corridors: ['hormuz'], days: 73, intensity: 1, iso: 'KOR' });
  assert.equal(one.segments.find(s => s.segment.id === 'crude').cut_q, 12);
  // 호르무즈+파나마: 사우디산은 끊기고 미국산은 우회, 미국산 우회분(파나마 경유 20)만 지연
  const both = E.eventImpact(model, { corridors: ['hormuz', 'panama'], days: 73, intensity: 1, iso: 'KOR' });
  const crude = both.segments.find(s => s.segment.id === 'crude');
  assert.equal(crude.cut_q, 12);
  assert.equal(crude.delayed_q, 4);
  assert.equal(crude.avg_extra_nm, 4000);
  // 강도는 화물별 함수로 줄 수 있다 (컨테이너 90% 감소, 벌크 50%)
  const war = E.eventImpact(model, { corridors: ['suez'], days: 365, intensity: seg => (seg.unit === 'usd' ? 0.9 : 0.5) });
  assert.equal(war.segments.find(s => s.segment.id === E.CONTAINER).delayed_q, 80 * 0.9);
  assert.equal(war.lanes.length, 1);
});

test('항로 보기: 지나는 해협별 비중·우회로·선형', () => {
  const r = E.routeView(model, { seg: 'crude', origin: 'USA', dest: 'KOR' });
  assert.equal(r.total, 30);
  const panama = r.corridors.find(c => c.id === 'panama');
  assert.equal(panama.share, 20 / 30);
  assert.equal(panama.stranded_share, 0);
  assert.equal(panama.avg_extra_nm, 4000);
  assert.equal(r.corridors.some(c => c.id === 'cape_good_hope'), false);
});

test('소비 대비: 석유는 열량, 곡물은 톤 그대로', () => {
  // 원유 1백만t × 42.7 GJ/t = 42.7 PJ, 연 427 PJ의 36.5일분(42.7 PJ) → 100%
  assert.equal(Math.round(E.consumptionShare({ q: 1e6, segId: 'crude', days: 36.5, demandPj: 427 }) * 1000) / 1000, 1);
  assert.equal(E.consumptionShare({ q: 5e5, segId: 'grain', days: 365, demandT: 1e6 }), 0.5);
  assert.equal(E.consumptionShare({ q: 5e5, segId: 'grain', days: 365, demandPj: 100 }), null);   // 곡물은 톤 자료만
  assert.equal(E.consumptionShare({ q: 1, segId: 'lpg', days: 365, demandPj: 100 }), null);
});
