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
const wells = read('ccus_ep.json').areas;
const register = read('norway_fields_sodir.json');
const show = (id) => { F.pick(id); return F.panel(); };
const idOf = (name) => fields.find((f) => f.name.includes(name)).id;
test.beforeEach(() => F.install(fields, wells, register));

test('every field opens, with a discovery year and Korean labels for every figure', () => {
    assert.ok(fields.length >= 139);
    for (const f of fields) {
        assert.ok(f.detail.discovery_year, f.name);
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        F.pick(f.id);
        assert.doesNotMatch(F.panel(), /undefined|NaN|>null/, f.name);
    }
});

test('without the register the page still opens on GEM figures and says so', () => {
    F.install(fields, wells, null);
    for (const f of fields) assert.doesNotMatch(show(f.id), /undefined|NaN|>null/, f.name);
    F.unpick();
    assert.match(F.panel(), /해양청 자료를 불러오지 못해/);
});

test('every facility is joined or listed as not joined, and no record is used twice', () => {
    const open = register.unlinked.map((u) => u.id);
    assert.deepEqual([...Object.keys(register.fields), ...open].sort(), fields.map((f) => f.id).sort());
    const ids = Object.values(register.fields).map((r) => `${r.kind} ${r.id}`);
    assert.equal(new Set(ids).size, ids.length);
    for (const id of open) assert.match(show(id), /연결하지 못했습니다/);
});

test('fields only the register lists are drawn from it alone, once, and say so', () => {
    const extra = Object.entries(register.extra);
    assert.deepEqual(extra.map(([, r]) => r.name).sort(), register.register_only.map(([n]) => n).sort());
    const taken = new Set(Object.values(register.fields).filter((r) => r.kind === 'field').map((r) => r.id));
    const at = new Set();
    for (const [id, r] of extra) {
        assert.ok(!taken.has(r.id), r.name);
        assert.ok(r.pos[0] > 1 && r.pos[0] < 32 && r.pos[1] > 56 && r.pos[1] < 74, r.name);
        at.add(r.pos.join());
        const html = show(id);
        assert.doesNotMatch(html, /undefined|NaN|>null|data-field-site/, r.name);
        assert.match(html, /해양청 자료만 표시합니다/, r.name);
        assert.deepEqual(F.current().pos, r.pos);
    }
    assert.equal(at.size, extra.length);
    assert.match(show('sodir:' + extra.find(([, r]) => r.name === 'ENOCH')[1].id), /노르웨이 몫은 20%.*더하면 안 됩니다/);
});

test('output is the published sum: years follow months, zeros and negatives stay', () => {
    let below = 0;
    for (const r of [...Object.values(register.fields), ...Object.values(register.extra)]) {
        if (!r.annual) continue;
        for (const row of [...r.annual.map((y) => y.slice(2)), ...r.monthly.map((m) => m.slice(1))]) {
            assert.ok(Math.abs(row[0] + row[1] + row[2] + row[3] - row[4]) < 0.001, r.name);
            if (row.some((v) => v < 0)) below += 1;
        }
        const year = r.annual.find((y) => y[0] === 2025);
        const months = r.monthly.filter((m) => m[0].startsWith('2025'));
        if (year && year[1] === months.length) assert.ok(Math.abs(months.reduce((a, m) => a + m[5], 0) - year[6]) < 0.0001, r.name);
    }
    assert.ok(below > 0);
});

test('a disagreement between the two sources is shown with both names', () => {
    for (const [id, r] of Object.entries(register.fields)) {
        const html = show(id);
        if (r.gem_stage) assert.match(html, /단계가 출처마다 다릅니다/, r.name);
        if (r.diff.length) assert.match(html, new RegExp(`대조 · ${r.diff.length}개 다름`), r.name);
        if (r.discovery_diff) assert.match(html, /발견 연도는 해양청/, r.name);
    }
});

test('an approved plan is never called an investment decision, nor a fall in output a natural decline', () => {
    const html = show(idOf('Breidablikk'));
    assert.match(html, /<span>개발 승인<\/span><b>2021년/);
    assert.match(html, /투자 결정\(FID\) 2020년은 Global Energy Monitor/);
    for (const f of fields) assert.doesNotMatch(show(f.id).replaceAll('자연 감퇴율이 아닙니다', ''), /감퇴/);
});

test('a small output is not rounded to zero', () => {
    const [id, r] = Object.entries(register.extra).find(([, x]) => x.name === 'ENOCH');
    assert.ok(r.recent.now[4] > 0 && r.recent.before[4] > 0);
    assert.doesNotMatch(show(id), /12개월은 0[,입]/);
});

test('a discovery inside another field does not borrow that field output', () => {
    const html = show(idOf('16/4-13 S'));
    assert.match(html, /이곳 실적으로 표시하지 않습니다/);
    assert.doesNotMatch(html, /<h4>연간 생산량/);
});

test('the two discoveries named Carmen stay apart', () => {
    F.pick(idOf('Carmen'));
    const [lon, lat] = F.current().pos;
    assert.ok(Math.abs(lon - 3.162) < 0.01 && Math.abs(lat - 61.019) < 0.01);
    assert.match(F.panel(), /539.3 km/);
});

test('a field without output says so instead of showing zero', () => {
    const f = fields.find((x) => x.status === 'discovered' && !x.metrics.some((m) => m.kind === 'production'));
    F.pick(f.id);
    assert.match(F.panel(), /생산 기록이 없습니다/);
});

test('contingent resources are not called reserves', () => {
    F.pick(fields.find((x) => x.metrics.some((m) => m.basis === 'oil / 5F')).id);
    assert.match(F.panel(), /조건부 자원량\(5F 등급\)/);
    for (const [id, r] of Object.entries(register.fields)) if (r.kind === 'discovery') assert.doesNotMatch(show(id), /<h4>매장량 · /, r.name);
});

test('a well joins the field its register names, and no other', () => {
    const drilled = fields.filter((f) => { F.pick(f.id); return F.panel().includes('2026년 시추</h4>'); });
    assert.deepEqual(drilled.map((f) => f.name.trim()), ['35/10-10 S (Carmen) Oil and Gas Field (Norway)']);
});
