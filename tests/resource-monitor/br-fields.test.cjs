// 브라질 유·가스전 화면: a contract phase is not output, a merged field is not a closed one,
// and GEM's "unconventional" is never presented as the regulator's class.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const DATA = path.resolve(__dirname, '../../New for anti/public/data');
const read = (p) => JSON.parse(fs.readFileSync(path.join(DATA, p), 'utf8'));
global.window = {};
require('../../New for anti/resource-monitor-fields.js');
const F = window.ResourceFields;
const sites = read('resource_monitor/countries/BRA.json').filter((f) => f.facility_type === 'oil_gas_field');
const register = read('br_fields_anp.json');
const placed = sites.filter((f) => Number.isFinite(f.location.lon) || register.fields[f.id]?.pos);
const show = (id) => { F.pick(id); return F.panel(); };
const named = (name) => sites.find((f) => f.name.startsWith(name)).id;
test.beforeEach(() => F.install(sites, [], register, 'BRA'));

test('every field opens with Korean labels', () => {
    for (const f of placed) {
        for (const m of f.metrics) assert.ok(F.basisLabel(m.basis.split(' / ')[1]), `${f.name}: ${m.basis}`);
        assert.doesNotMatch(show(f.id), /undefined|NaN|>null|NSTA|해양청 원본|(million|billion|thousand) (m³|bbl|boe|tons)/, f.name);
    }
    for (const id of Object.keys(register.extra)) assert.doesNotMatch(show(id), /undefined|NaN|>null|data-field-site/, id);
});

test('the stage says it comes from output, not from the contract phase', () => {
    const html = show(named('Badejo '));
    assert.match(html, /<span>상태<\/span><b>중단/);
    assert.match(html, /계약 단계라 실제 생산과 다를 수 있습니다.*계약 상태는 생산 단계/s);
});

test('a merged field is not shown as closed', () => {
    const html = show(named('Baleia Azul'));
    assert.match(html, /Jubarte 이름으로 기록됩니다\. 생산이 끝났다는 뜻은 아닙니다/);
    assert.doesNotMatch(html, /<span>상태<\/span><b>중단/);
});

test('the class behind unconventional is stated', () => {
    F.unpick();
    assert.match(F.panel(), /ANP는 전통형과 비전통형을 나누지 않습니다/);
    assert.equal(sites.filter((f) => f.detail.production_type === 'unconventional').length, 29);
    assert.match(show(named('Tupi Oil')), /공식 자료로 확인하지 못했습니다/);
    for (const r of [...Object.values(register.fields), ...Object.values(register.extra)]) assert.ok(!('kind' in r));
});

test('two contracts on one field are not added twice', () => {
    assert.match(show(named('Itapu Eco')), /이미 들어 있으니 더하면 안 됩니다/);
    const total = register.fields[named('Itapu Oil')], eco = register.fields[named('Itapu Eco')];
    const of = (r) => r.annual.find((y) => y[0] === 2024)[2];
    assert.ok(of(total) > of(eco));
});

test('an ECO contract is not ranked beside the field that already includes it', () => {
    F.setStage('operating');
    F.unpick();
    F.change({ matches: () => true, value: 'oil' });
    const top = [...F.panel().matchAll(/<span class="ec-name">([^<]*)<\/span>/g)].map((m) => m[1]);
    assert.ok(top.includes('Buzios'), top.join());
    assert.ok(!top.some((n) => / Eco\b/.test(n)), top.join());
    for (const id of sites.filter((f) => /^(Atapu|Buzios|Itapu|Sepia) Eco /.test(f.name)).map((f) => f.id)) assert.match(show(id), /이미 들어 있으니 더하면 안 됩니다/);
});
