// 노르웨이 전통 유·가스전 화면: every figure keeps its unit, year and class, a
// missing one is never drawn as zero, and wells join a field by name only.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const shard = read('resource_monitor/countries/NOR.json');
const fields = (Array.isArray(shard) ? shard : shard.facilities).filter((f) => f.facility_type === 'oil_gas_field' && f.detail.production_type === 'conventional');
test.before(() => F.install(fields, read('ccus_ep.json').areas));

test('every field opens, with a discovery year and Korean labels for every figure', () => {
    assert.ok(fields.length >= 139);
    for (const f of fields) {
        assert.ok(f.detail.discovery_year, f.name);
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        F.pick(f.id);
        assert.doesNotMatch(F.panel(), /undefined|NaN|>null/, f.name);
    }
});

test('a field without output says so instead of showing zero', () => {
    const f = fields.find((x) => x.status === 'discovered' && !x.metrics.some((m) => m.kind === 'production'));
    F.pick(f.id);
    assert.match(F.panel(), /생산을 시작하기 전입니다/);
});

test('contingent resources are not called reserves', () => {
    F.pick(fields.find((x) => x.metrics.some((m) => m.basis === 'oil / 5F')).id);
    assert.match(F.panel(), /조건부 자원량\(5F 등급\)/);
});

test('a well joins the field its register names, and no other', () => {
    const drilled = fields.filter((f) => { F.pick(f.id); return F.panel().includes('2026년 시추</h4>'); });
    assert.deepEqual(drilled.map((f) => f.name.trim()), ['35/10-10 S (Carmen) Oil and Gas Field (Norway)']);
});
