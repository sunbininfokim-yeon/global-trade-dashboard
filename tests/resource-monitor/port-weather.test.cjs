const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const test = require('node:test');

const root = path.resolve(__dirname, '../../New for anti');
const read = (f) => fs.readFileSync(path.join(root, f), 'utf8');
const data = JSON.parse(read('public/data/port_weather_v1.json'));
const start = data.ports.port1374.start || 1700002800;
let hour = start;
class Clock extends Date { static now() { return hour * 1000; } }
const window = {};
const fetch = async (url) => ({ ok: true, json: () => JSON.parse(read(url)) });
vm.runInNewContext(read('resource-monitor-detail.js'), { window, fetch, console, Date: Clock });
const X = window.ResourceMonitorDetail;

test('PortWatch ID, lane and commodity boundaries', async () => {
    await X.loadPorts();
    const ids = new Set(X.cargoPorts(['coal','iron_ore']).map(p => p.portid));
    for (const s of Object.values(data.ports)) {
        assert.ok(ids.has(s.lane), s.name);
        assert.ok([0,72].includes(s.hours.length));
    }
    const p = X.findPort('lane:RUS_PAC');
    const file = X.peek('port_weather_v1.json');
    file.ports.port1374 = {...data.ports.port1374, start, hours: Array.from({length:72}, (_, i) =>
        [i ? 15 : 5, 15, 15000, 1, 8, i ? 3 : 1, 1, i ? ['berth_wind'] : ['gust']])};
    assert.equal(X.weather(p, 'coal').site.name, '보스토치니');
    assert.equal(X.weather(p, 'iron_ore').now[5], 1);
    assert.equal(X.weather(p, 'crude'), null);
    assert.equal(X.weather(X.findPort('port787'), 'coal'), null);
    assert.match(X.portHtml(p, [], 'coal', 'coal'), /접안 풍속 기준 초과/);
    assert.doesNotMatch(X.portHtml(p, [], 'oil', 'crude'), /rm-wx/);
    hour += 3600;
    assert.equal(X.weather(p, 'coal').now[5], 3);
    hour += 29 * 3600;
    assert.equal(X.weather(p, 'coal').now, undefined);
    assert.match(X.portHtml(p, [], 'coal', 'coal'), /판단 보류/);
    assert.doesNotMatch(X.portHtml(p, [], 'coal', 'coal'), /rm-wx-values/);
});
