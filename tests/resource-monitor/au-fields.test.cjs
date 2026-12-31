// 호주 유·가스전 화면: each state's record is named and dated, a gap in reporting is not an
// ending, and a site without a stated production type is never called conventional.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const sites = read('resource_monitor/countries/AUS.json').filter((f) => f.facility_type === 'oil_gas_field');
const register = read('au_fields_official.json');
const placed = sites.filter((f) => Number.isFinite(f.location.lon) || register.fields[f.id]?.pos);
const show = (id) => { F.pick(id); return F.panel(); };
const named = (name) => sites.find((f) => f.name.startsWith(name)).id;
test.beforeEach(() => F.install(sites, [], register, 'AUS'));

test('every field opens with Korean labels', () => {
    for (const f of placed) {
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        assert.doesNotMatch(show(f.id), /undefined|NaN|>null|MILLION|NSTA|해양청 원본/, f.name);
    }
    for (const id of Object.keys(register.extra)) assert.doesNotMatch(show(id), /undefined|NaN|>null|data-field-site/, id);
});

test('an unstated type is not called conventional', () => {
    for (const f of placed) {
        if (!f.detail.production_type && !register.fields[f.id]?.kind) assert.match(show(f.id), /유형 미기재 ·/, f.name);
    }
    for (const [id, e] of Object.entries(register.extra)) if (!e.kind) assert.match(show(id), /유형 미기재 ·/, id);
});

test('an unknown status is not drawn as closed, and an old one carries its date', () => {
    for (const f of placed) {
        if (f.status === 'unknown' && !register.fields[f.id]?.stage) assert.match(show(f.id), /<span>상태<\/span><b>상태 미확인/, f.name);
    }
    const [id] = Object.entries(register.extra).find(([, e]) => e.as_of);
    assert.match(show(id), /2019\.04\.11 기준/);
});

test('a position borrowed from a borehole says so', () => {
    for (const [id, r] of Object.entries(register.fields)) if (r.pos) assert.match(show(id), /유전의 중심은 아닙니다/, r.name);
});

test('reserves name their class and are not mixed with contingent resources', () => {
    const [id] = Object.entries(register.fields).find(([, r]) => r.tables && r.annual);
    assert.match(show(id), /2C는 조건부 자원량이며 매장량이 아닙니다/);
});

test('the Commonwealth fields far offshore are shown', () => {
    for (const n of ['Ichthys', 'Prelude', 'Crux', 'Barossa', 'Laminaria East']) assert.ok(show(named(n)).includes('해상'), n);
});
