// 미국 멕시코만 화면: assets are not fields, the type is shown only where GEM states it,
// and a stop in output is not a closure.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const all = read('resource_monitor/countries/USA.json');
const sites = all.filter((f) => f.facility_type === 'oil_gas_field' && f.name.includes('(Federal offshore, United States)'));
const register = read('us_gulf_fields_bsee.json');
const placed = sites.filter((f) => Number.isFinite(f.location.lon) || register.fields[f.id]?.pos);
const show = (id) => { F.pick(id); return F.panel(); };
const named = (name) => sites.find((f) => f.name.startsWith(name)).id;
test.beforeEach(() => F.install(all, [], register, 'USA'));

test('only federal Gulf assets are listed', () => {
    assert.equal(sites.length, 201);
    F.unpick();
    assert.match(F.panel(), new RegExp(`모든 유형 ${placed.length + Object.keys(register.extra).length}<`));
});

test('every field opens with Korean labels', () => {
    for (const f of placed) {
        for (const m of register.fields[f.id].gem.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        assert.doesNotMatch(show(f.id), /undefined|NaN|>null|NSTA|ANP|해양청 원본|(million|billion|thousand) (m³|bbl|boe|cubic)/, f.name);
    }
    for (const id of Object.keys(register.extra)) assert.doesNotMatch(show(id), /undefined|NaN|>null|data-field-site/, id);
});

test('the detail carried for the screen equals the facility files', () => {
    const files = fs.readdirSync(path.join(DATA, 'resource_monitor/facility_details/USA'));
    const details = Object.assign({}, ...files.map((n) => read('resource_monitor/facility_details/USA/' + n)));
    for (const f of sites) {
        const { gem } = register.fields[f.id];
        assert.deepEqual(gem.metrics, details[f.id].metrics, f.name);
        assert.deepEqual(gem.owners, details[f.id].owners || [], f.name);
        for (const [k, v] of Object.entries(gem.detail)) assert.deepEqual(v, details[f.id].detail[k] ?? null, `${f.name} ${k}`);
    }
});

test('a type nobody states is not called conventional', () => {
    for (const f of placed) if (!register.fields[f.id].gem.detail.production_type) assert.match(show(f.id), /유형 미기재 ·/, f.name);
    for (const id of Object.keys(register.extra)) assert.match(show(id), /유형 미기재 ·/, id);
});

test('an asset that is part of a field says the figures are the whole field', () => {
    for (const f of placed) if (register.fields[f.id].how === 'part') assert.match(show(f.id), /유전 전체 값입니다/, f.name);
});

test('a field held by several companies is ranked once', () => {
    F.unpick();
    assert.equal(F.panel().match(/Tahiti\/Cae\/Tong[^<]*<\/span><span class="rm-count">[\d,]/g).length, 1);
});

test('Tiberius is not given the output of Hadrian South', () => {
    const html = show(named('Tiberius'));
    assert.match(html, /BSEE 자료에 이 이름이 없습니다/);
    assert.match(html, /KC964 004/);
    assert.doesNotMatch(html, /Hadrian/);
});
