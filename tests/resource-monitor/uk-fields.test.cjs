// 영국 전통 유·가스전 화면: GEM's figures keep GEM's unit and year, NSTA adds dates only,
// and switching country never carries one country's rows or filters into the other.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const usable = (iso) => read(`resource_monitor/countries/${iso}.json`).filter((f) => f.facility_type === 'oil_gas_field' && f.detail.production_type === 'conventional' && Number.isFinite(f.location.lon));
const uk = usable('GBR');
const norway = usable('NOR');
const register = read('uk_fields_nsta.json');
const wells = read('ccus_ep.json').areas;
const show = (id) => { F.pick(id); return F.panel(); };
const named = (name) => uk.find((f) => f.name.startsWith(name)).id;
test.beforeEach(() => F.install(uk, wells, register, 'GBR'));

test('every UK field opens with Korean labels, and none borrows the Norwegian register', () => {
    for (const f of uk) {
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        assert.doesNotMatch(show(f.id), /undefined|NaN|>null|해양청 원본|Sm³ 석유환산/, f.name);
    }
});

test('onshore and offshore split the counts, the list and the map', () => {
    const drawn = () => { let n; F.layer({ ScatterplotLayer: class { constructor(o) { n = o.data.length; } } }); return n; };
    const count = (s) => uk.filter((f) => f.location.setting === s).length;
    assert.equal(drawn(), uk.length);
    F.setWhere('onshore');
    assert.equal(drawn(), count('onshore'));
    assert.match(F.panel(), /data-field-where="onshore" aria-pressed="true"/);
    assert.match(show(named('Wytch Farm')), /· 육상/);
    F.setWhere('offshore');
    assert.equal(drawn(), count('offshore'));
    // A pick outside the filter must still open.
    assert.match(show(named('Malton')), /NSTA 승인·생산 목록은 해상만 다룹니다/);
    assert.equal(drawn(), uk.length);
});

test('a disagreement is shown with both names and no verdict', () => {
    let n = 0;
    for (const [id, r] of Object.entries(register.fields)) {
        if (!uk.some((f) => f.id === id)) continue;
        const html = show(id);
        for (const [what] of r.diff) {
            n += 1;
            assert.match(html, what === 'start' ? /생산 개시는 NSTA \d{4}년, Global Energy Monitor \d{4}년/ : /NSTA 생산 목록\(2026/, r.names[0]);
        }
    }
    assert.ok(n > 30);
    assert.doesNotMatch(show(named('Tern')), /폐쇄됐습니다|생산이 끝났습니다/);
});

test('a phase does not take the dates of the whole field', () => {
    const html = show(named('Clair Ridge'));
    assert.match(html, /‘CLAIR’ 한 유전으로 셉니다/);
    assert.match(html, /<span>개발 승인<\/span><b>미확인/);
    assert.match(html, /<span>생산 개시<\/span><b>2018년/);
});

test('a cancelled project is an undeveloped discovery, not a closed field', () => {
    assert.match(show(named('Perth')), /<span>상태<\/span><b>발견 · 미개발/);
});

test('contingent and prospective volumes are never called reserves', () => {
    const f = uk.find((x) => x.metrics.some((m) => /Prospective/.test(m.basis)));
    assert.match(show(f.id), /탐사 자원량\(P50\) · 발견 전 추정/);
});

test('the page says why the two countries are not compared', () => {
    F.unpick();
    assert.match(F.panel(), /노르웨이와 바로 비교하지 않는 이유/);
    assert.match(F.panel(), /영국 전통 유·가스전/);
});

test('without the NSTA lists the page still opens and says so', () => {
    F.install(uk, wells, null, 'GBR');
    for (const f of uk) assert.doesNotMatch(show(f.id), /undefined|NaN|>null/, f.name);
    F.unpick();
    assert.match(F.panel(), /NSTA 자료를 불러오지 못해/);
});

test('switching country swaps the rows and starts the filters over', () => {
    F.install(norway, wells, read('norway_fields_sodir.json'));
    assert.match(F.panel(), /노르웨이 전통 유·가스전/);
    assert.doesNotMatch(F.panel(), /data-field-where/);
    F.open('GBR');
    assert.ok(F.ready('GBR') && F.ready('NOR'));
    F.setWhere('onshore');
    F.open('NOR');
    F.open('GBR');
    assert.match(F.panel(), /data-field-where="all" aria-pressed="true"/);
    assert.equal(F.current(), null);
});

test('fields the Norwegian list also carries say they must not be added', () => {
    const both = Object.values(read('norway_fields_sodir.json').extra).filter((r) => r.also_uk);
    assert.equal(both.length, 3);
    for (const r of both) {
        const f = uk.find((x) => x.name.toLowerCase().startsWith(`${r.name.toLowerCase()} `));
        assert.match(show(f.id), /국경에 걸친 유·가스전입니다/, r.name);
    }
    assert.doesNotMatch(show(named('Enochdhu')), /국경에 걸친/);
});
