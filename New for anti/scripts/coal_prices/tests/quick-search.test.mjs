import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildAlternatives, searchAlternatives } from '../../../coal-quick-search.mjs';

const data = {
    hba: { periods: [
        { end: '2026-10-14', url: 'u1', grades: [
            { name: 'HBA', gar: 6322, usd_per_t: 122.52 }, { name: 'HBA II', gar: 4100, usd_per_t: 60 },
        ] },
        { end: '2026-10-31', url: 'u2', grades: [{ name: 'HBA II', gar: 4100, usd_per_t: 66.1 }] },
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
    assert.equal(hba2.asOf, '2026-10-31');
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

test('per-GJ comparison never mixes GAR and NAR', () => {
    const gar = searchAlternatives(buildAlternatives(data), { ...base, compare: 'gj_gar' });
    assert.ok(gar.ranked.every((r) => r.basis === 'GAR'));
    assert.ok(gar.excluded.some((r) => r.basis === 'NAR'));
    const nar = searchAlternatives(buildAlternatives(data), { ...base, compare: 'gj_nar' });
    assert.ok(nar.ranked.every((r) => r.basis === 'NAR'));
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
