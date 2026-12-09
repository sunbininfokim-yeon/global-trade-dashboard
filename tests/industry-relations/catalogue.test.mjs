import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import {
    companyId, companyPaths, industryGroups, krxCode, observationBands, positionedNodes,
} from '../../New for anti/industry-relations/model.mjs';

const data = JSON.parse(readFileSync(new URL(
    '../../New for anti/public/data/industry_relations_v1.json', import.meta.url)));

test('the published catalogue preserves source-backed routes and valid observations', () => {
    assert.equal(data.schema, 'calculator_industry_relations_v1');
    assert.equal(data.skipped_unresolved, 0);
    assert.equal(new Set(data.paths.map(({ id }) => id)).size, data.paths.length);
    for (const path of data.paths) {
        assert.ok(data.themes[path.theme]);
        assert.ok(path.nodes.every((id) => data.nodes[id]));
        assert.ok(path.nodes.length <= 4);
        assert.equal(new Set(path.nodes).size, path.nodes.length);
        assert.deepEqual(path.steps.map((step) => step.from), path.nodes.slice(0, -1));
        assert.deepEqual(path.steps.map((step) => step.to), path.nodes.slice(1));
        assert.ok(path.steps.every(({ source }) => new URL(source).protocol === 'https:'));
        for (const measure of path.measures) {
            for (const { n, up, down, r } of observationBands(data, measure)) {
                if (n === undefined) continue;
                assert.ok(Number.isInteger(n) && n > 0);
                assert.ok(up >= 0 && down >= 0 && up + down <= 1.0001);
                assert.ok(Math.abs(r) <= 1);
            }
        }
    }
});

test('normalizes held tickers and places a searched supplier between actual neighbours', () => {
    const holdings = ['005930.KS', '066970.KQ', '006260', 'SPY'].map(krxCode);
    const groups = industryGroups(data, holdings);
    assert.ok(groups.some((g) => g.id === 'semiconductors' && g.holdings.includes('005930')));
    assert.ok(groups.some((g) => g.id === 'power_equipment' && g.holdings.includes('006260')));
    assert.equal(companyId(data, { yahoo: '012200.KS' }), '012200');
    assert.equal(companyId(data, { unlisted: true, name_ko: '한국수력원자력(주)' }), 'nuclear:khnp');

    const path = companyPaths(data, '012200').find((p) => p.nodes.length === 4);
    const nodes = positionedNodes(path, '012200');
    assert.deepEqual(nodes.map(({ offset }) => offset), [-2, -1, 0, 1]);
    assert.deepEqual(nodes.map(({ id }) => data.nodes[id].name),
        ['현대차', '현대트랜시스', '계양전기', '에스비비테크']);
});

test('separates disclosed non-price paths from a price comparison with limited validation', () => {
    const shares = companyPaths(data, '001440').find((p) => p.nodes.includes('legacy:hoban_industrial'));
    assert.equal(shares.category, 'ownership');
    assert.equal(shares.measures.length, 0);

    const cons = companyPaths(data, '192820').find((p) => p.nodes.includes('beauty:guday'));
    assert.equal(cons.category, 'other');
    assert.equal(cons.measures.length, 0);

    const path = data.paths.find((p) => p.id === 'beauty:amore_silicon');
    const m = path.measures[0];
    assert.deepEqual(m.validation, { state: 'watch', selected: [41, 60], n: 184, independent: 10 });
    assert.deepEqual(Object.keys(m.observations), ['1-5', '6-10', '11-20', '21-40', '41-60', '61-120', '121-180']);
});
