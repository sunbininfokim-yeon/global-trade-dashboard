import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildAlternatives, searchAlternatives, kcalOnBasis, GAR_NAR_GAP_KCAL } from '../../../coal-quick-search.mjs';

const data = {
    hba: { periods: [
        { start: '2026-11-15', end: '2026-11-30', url: 'u1', grades: [
            { name: 'HBA', gar: 6322, usd_per_t: 122.52 }, { name: 'HBA II', gar: 4100, usd_per_t: 60 },
        ] },
        { start: '2026-12-01', end: '2026-12-14', url: 'u2', grades: [
            { name: 'HBA', gar: 6322, usd_per_t: 122.52 }, { name: 'HBA II', gar: 4100, usd_per_t: 66.1 },
        ] },
    ] },
    worldbank: { source_url: 'wb', series: [
        { id: 'coal_australian', points: [['2026-09', 147.1], ['2026-10', 152.3]] },
        { id: 'coal_south_african', points: [['2026-10', 100.0]] },
    ] },
};
const base = { tonnes: 50000, mode: 'depart', departDate: '2026-12-02', today: '2026-12-02', speed: 12, portDays: 3, compare: 'landed', freightPer1000nm: null };

test('builds one alternative per series with the newest HBA price', () => {
    const alts = buildAlternatives(data);
    assert.equal(alts.length, 4);
    const hba2 = alts.find((a) => a.id === 'hba:HBA II');
    assert.equal(hba2.fob, 66.1);
    assert.equal(hba2.asOf, '2026-12-14');
});

test('landed ranking without freight is FOB order and totals use tonnes', () => {
    const { ranked } = searchAlternatives(buildAlternatives(data), base);
    assert.deepEqual(ranked.map((r) => r.id), ['hba:HBA II', 'wb:coal_south_african', 'hba:HBA', 'wb:coal_australian']);
    assert.equal(ranked[0].rank, 1);
    assert.equal(ranked[0].total, 66.1 * 50000);
    assert.equal(ranked[0].freight, null);
});

test('depart mode gives an arrival date; days = nm / (24 * speed) + port days', () => {
    const { ranked } = searchAlternatives(buildAlternatives(data), base);
    const indo = ranked.find((r) => r.voyage === 'indonesia');
    assert.ok(Math.abs(indo.days - (2570 / 288 + 3)) < 1e-9);
    assert.equal(indo.eta, '2026-12-14'); // ceil(11.92) = 12 days
});

test('arrive mode drops alternatives that cannot make the deadline', () => {
    const { ranked, excluded } = searchAlternatives(buildAlternatives(data), { ...base, mode: 'arrive', arriveBy: '2026-12-20' });
    assert.ok(ranked.every((r) => r.voyage === 'indonesia' || r.voyage === 'australia'));
    assert.ok(excluded.some((r) => r.voyage === 'south_africa' && /도달 불가/.test(r.excluded)));
    assert.ok(ranked.every((r) => r.latestDepart >= '2026-12-02'));
});

test('per-GJ ranks every alternative on one basis using the approximate conversion', () => {
    const alts = buildAlternatives(data);
    for (const compare of ['gj_nar', 'gj_gar']) {
        const { ranked, excluded } = searchAlternatives(alts, { ...base, compare });
        assert.equal(ranked.length, 4);
        assert.equal(excluded.length, 0);
        const target = compare === 'gj_gar' ? 'GAR' : 'NAR';
        for (const row of ranked) {
            assert.equal(row.compareBasis, target);
            assert.equal(row.converted, row.basis !== target);
        }
        const values = ranked.map((r) => r.perGj);
        assert.deepEqual(values, [...values].sort((a, b) => a - b));
    }
    const zaf = searchAlternatives(alts, { ...base, compare: 'gj_gar' }).ranked.find((r) => r.voyage === 'south_africa');
    assert.equal(zaf.compareKcal, 6000 + GAR_NAR_GAP_KCAL);
});

test('same-country grades are all ranked, and price nature is labelled', () => {
    const { ranked } = searchAlternatives(buildAlternatives(data), { ...base, compare: 'gj_nar' });
    assert.equal(ranked.filter((r) => r.voyage === 'indonesia').length, 2);
    assert.ok(ranked.filter((r) => r.voyage === 'indonesia').every((r) => r.natureLabel === '정부 기준가'));
    assert.ok(ranked.filter((r) => r.voyage !== 'indonesia').every((r) => r.natureLabel === '시장 월평균'));
});

test('kcalOnBasis converts both ways and leaves the same basis alone', () => {
    assert.deepEqual(kcalOnBasis(6322, 'GAR', 'NAR'), { kcal: 6022, converted: true });
    assert.deepEqual(kcalOnBasis(6000, 'NAR', 'GAR'), { kcal: 6300, converted: true });
    assert.deepEqual(kcalOnBasis(6000, 'NAR', 'NAR'), { kcal: 6000, converted: false });
});

test('freight is rate x distance / 1000 and changes the order', () => {
    const { ranked } = searchAlternatives(buildAlternatives(data), { ...base, freightPer1000nm: 5 });
    const zaf = ranked.find((r) => r.voyage === 'south_africa');
    assert.ok(Math.abs(zaf.freight - 5 * 7.32) < 1e-9);
    assert.ok(Math.abs(zaf.perTonne - (100 + 36.6)) < 1e-9);
});

test('fastest ranks by delivery days', () => {
    const { ranked } = searchAlternatives(buildAlternatives(data), { ...base, compare: 'fastest' });
    assert.equal(ranked[0].voyage, 'indonesia');
});

test('bad inputs return an error instead of a ranking', () => {
    assert.ok(searchAlternatives([], { ...base, tonnes: 0 }).error);
    assert.ok(searchAlternatives([], { ...base, speed: 0 }).error);
    assert.ok(searchAlternatives([], { ...base, mode: 'arrive', arriveBy: '' }).error);
    assert.ok(searchAlternatives([], { ...base, freightPer1000nm: -1 }).error);
});


test('expired HBA never ranks, and a future HBA does not displace the currently effective price', () => {
    const now = { ...base, today: '2026-11-29' };
    const active = searchAlternatives(buildAlternatives(data, now.today), now);
    assert.equal(active.ranked.find((r) => r.id === 'hba:HBA II').fob, 60);
    const expired = searchAlternatives(buildAlternatives(data), { ...base, today: '2026-12-15' });
    assert.equal(expired.ranked.some((r) => r.voyage === 'indonesia'), false);
    assert.equal(expired.excluded.filter((r) => /만료일/.test(r.excluded)).length, 2);
});

test('stale monthly data and sources that failed to refresh cannot produce a recommendation', () => {
    const got = searchAlternatives(buildAlternatives(data), { ...base, today: '2027-02-01' });
    assert.equal(got.ranked.length, 0);
    assert.equal(got.excluded.filter((r) => /최신 월평균/.test(r.excluded)).length, 2);
    const outage = searchAlternatives(buildAlternatives({ ...data, worldbank: { ...data.worldbank, status: 'error' } }), base);
    assert.equal(outage.excluded.filter((r) => /갱신 실패/.test(r.excluded)).length, 2);
});
