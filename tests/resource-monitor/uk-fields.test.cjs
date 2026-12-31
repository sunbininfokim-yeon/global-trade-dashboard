// 영국 유·가스전 화면: NSTA's status and output lead, GEM's differing figures stay beside them,
// each product keeps its own unit, and switching country never carries rows or filters across.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const usable = (iso) => read(`resource_monitor/countries/${iso}.json`).filter((f) => f.facility_type === 'oil_gas_field');
const all = usable('GBR');
const uk = all.filter((f) => Number.isFinite(f.location.lon));
const norway = usable('NOR');
const register = read('uk_fields_nsta.json');
const extra = Object.entries(register.extra);
const wells = read('ccus_ep.json').areas;
const show = (id) => { F.pick(id); return F.panel(); };
const named = (name) => uk.find((f) => f.name.startsWith(name)).id;
const drawn = () => { let n; F.layer({ ScatterplotLayer: class { constructor(o) { n = o.data.length; } } }); return n; };
test.beforeEach(() => F.install(all, wells, register, 'GBR'));

test('every UK field opens with Korean labels, and none borrows the Norwegian register', () => {
    for (const f of uk) {
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        assert.doesNotMatch(show(f.id), /undefined|NaN|>null|해양청 원본|Sm³ 석유환산/, f.name);
    }
    for (const [id, e] of extra) {
        const html = show(id);
        assert.doesNotMatch(html, /undefined|NaN|>null|data-field-site/, e.name);
        assert.match(html, /NSTA 자료만 표시합니다/, e.name);
    }
});

test('onshore and offshore split the counts, the list and the map', () => {
    assert.equal(drawn(), uk.length + extra.length);
    const count = (s) => uk.filter((f) => f.location.setting === s).length + extra.filter(([, e]) => e.setting === s).length;
    for (const s of ['onshore', 'offshore']) {
        F.setWhere(s);
        assert.equal(drawn(), count(s));
        assert.match(F.panel(), new RegExp(`data-field-where="${s}" aria-pressed="true"`));
    }
    // A pick outside the filter must still open.
    assert.match(show(named('Malton')), /· 육상/);
    assert.equal(drawn(), uk.length + extra.length);
});

test('a stage taken from output says so, and a different GEM stage is shown', () => {
    let apart = 0;
    for (const f of uk) {
        const r = register.fields[f.id];
        if (!r) { assert.match(show(f.id), /NSTA 자료에 이 이름이 없습니다/, f.name); continue; }
        const html = show(f.id);
        if (r.stage_from) assert.match(html, /최근 12개월 안에 생산했는지로 판단/, f.name);
        if (r.gem_stage) { apart += 1; assert.match(html, /단계가 출처마다 다릅니다/, f.name); }
    }
    assert.ok(apart > 40);
});

test('a phase does not take the dates of the whole field', () => {
    const html = show(named('Clair Ridge'));
    assert.match(html, /‘CLAIR’ 한 유전으로 관리합니다/);
    assert.match(html, /<span>개발 승인<\/span><b>미확인/);
    assert.match(html, /<span>생산 개시<\/span><b>2018년/);
});

test('oil and gas are never summed, and a fall is not called a natural decline', () => {
    const html = show(named('Buzzard'));
    assert.match(html, /천 m³\/년/);
    assert.match(html, /백만 Sm³\/년/);
    assert.doesNotMatch(html.replaceAll('자연 감퇴율이 아닙니다', ''), /감퇴|석유환산/);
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
    assert.doesNotMatch(F.panel(), /단계는 해양청/);
});

test('without the NSTA data the page still opens and says so', () => {
    F.install(all, wells, null, 'GBR');
    for (const f of uk) assert.doesNotMatch(show(f.id), /undefined|NaN|>null/, f.name);
    F.unpick();
    assert.match(F.panel(), /NSTA 자료를 불러오지 못해/);
});

test('switching country swaps the rows and starts the filters over', () => {
    F.install(norway, wells, read('norway_fields_sodir.json'));
    assert.match(F.panel(), /노르웨이 전통 유·가스전/);
    assert.doesNotMatch(F.panel(), /data-field-where|data-field-kind/);
    F.open('GBR');
    assert.ok(F.ready('GBR') && F.ready('NOR'));
    F.setWhere('onshore');
    F.open('NOR');
    F.open('GBR');
    assert.match(F.panel(), /data-field-where="all" aria-pressed="true"/);
    assert.equal(F.current(), null);
});

test('fields the Norwegian list also carries say they must not be added', () => {
    for (const r of Object.values(read('norway_fields_sodir.json').extra).filter((x) => x.also_uk)) {
        const f = uk.find((x) => x.name.toLowerCase().startsWith(`${r.name.toLowerCase()} `));
        assert.match(show(f.id), /국경에 걸친 유·가스전입니다/, r.name);
    }
    assert.doesNotMatch(show(named('Enochdhu')), /국경에 걸친/);
});
