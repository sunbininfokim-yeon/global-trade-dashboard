const { test, before } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const app = path.resolve(__dirname, '../../..');
global.window = {};
global.fetch = async url => ({
    ok: true,
    json: async () => JSON.parse(fs.readFileSync(path.join(app, url), 'utf8')),
});
require(path.join(app, 'resource-monitor-pipelines.js'));
const pipes = window.ResourceMonitorPipes;
class Layer {
    constructor(props) { Object.assign(this, props); }
}
function lines(iso) {
    return pipes.layers({ PathLayer: Layer, ScatterplotLayer: Layer }, { commodity: 'oil_gas', iso })
        .find(layer => layer.id === 'resource-monitor-pipes').data;
}
before(async () => { await pipes.load(); });

test('schematic rows remain searchable in both country lists only', async () => {
    for (const iso of ['ISR', 'JOR']) {
        await pipes.loadCountry(iso);
        const html = pipes.countryHtml(iso, 'gas', {limit: Infinity});
        assert.match(html, /Israel Jordan Gas Pipeline[^<]*<[^]*?직선·모식도/);
        assert.doesNotMatch(html, /data-rm-pipe="P0480"/);
        assert.ok(!lines(iso).some(x => x.route.key === 'P0480'));
    }
    assert.equal(pipes.find('P0480'), null);
});

test('capacity and surface agree on hover and in the detail panel', async () => {
    await pipes.loadCountry('IRN');
    const iran = pipes.countryHtml('IRN', 'oil', {limit: Infinity});
    assert.match(iran, /Danan- Dehloran Oil Pipeline[^]*?3,000 bpd · 48 km · 직선·모식도/);
    assert.equal(pipes.find('P6093'), null);
    await pipes.loadCountry('BOL');
    const object = lines('BOL').find(x => x.route.key === 'P5428');
    const tip = pipes.tooltip({object, layer: {id: 'resource-monitor-pipes'}});
    for (const html of [tip, pipes.detailHtml(object.route, String)]) {
        assert.match(html, /하루 3,000배럴/);
        assert.match(html, /육상[^]*?추정/);
    }
    const sea = pipes.find('turkstream');
    assert.match(pipes.detailHtml(sea, String), /해저 <b[^>]*>추정/);
    assert.doesNotMatch(pipes.detailHtml(pipes.find('kr-gas-trunk'), String), /추정/);
    assert.ok(lines('KOR').some(x => x.route.national && x.sea === true));
});

test('actual flow is shown apart from capacity, and its absence is said', () => {
    const detail = key => pipes.detailHtml(pipes.find(key), String);
    assert.match(detail('trans-alaska'), /실제 물동량[^]*2025년 하루 평균 46\.3만배럴/);
    assert.match(detail('medgaz'), /실제 물동량[^]*하루 약 [\d.]+백만 ㎥[^]*최근 1주 평균/);
    assert.match(detail('langeled'), /공개된 실적을 찾지 못했습니다/);
    assert.match(detail('east-west-saudi'), /2026-10-06 하루 580만배럴/);
    assert.doesNotMatch(detail('kr-gas-trunk'), /실제 물동량/);
    assert.match(pipes.countryHtml('USA', 'gas', {limit: 1}), /USA → MEX[^]*6,600백만 cf/);
});

test('Saudi parallel capacity records keep source values and units', () => {
    const html = pipes.detailHtml(pipes.find('east-west-saudi'), String);
    assert.match(html, /구간별 용량/);
    assert.match(html, /5,000,000 bpd/);
    assert.match(html, /2,000,000 bpd/);
    assert.doesNotMatch(html, /700만|7,000,000| \+ /);
});
