// 유망 지역: picking a commodity frames the areas on screen, and leaves the world view alone when they are worldwide.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '../../New for anti');
const asked = [];
global.window = {};
global.fetch = async (url) => {
    asked.push(url);
    return { ok: true, json: async () => JSON.parse(fs.readFileSync(path.join(ROOT, url), 'utf8')) };
};
require('../../New for anti/resource-monitor-potential.js');
const V = window.ResourceMonitorPotential;
const open = async (commodity, kind) => {
    V.choose(commodity, kind);
    await V.load(commodity);
    return V.extent(commodity);
};
const inside = ([[w, s], [e, n]], lon, lat) => lon >= w && lon <= e && lat >= s && lat <= n;

test('a layer on one country frames that country', async () => {
    const canada = await open('nickel', 'rank');
    assert.ok(inside(canada, -75, 55) && !inside(canada, 10, 50));
    assert.ok(canada[1][0] - canada[0][0] < 110);
    const appalachia = await open('lithium', 'est');
    assert.ok(inside(appalachia, -80, 36) && appalachia[1][0] - appalachia[0][0] < 30);
    const bushveld = await open('platinum', 'est');
    assert.ok(inside(bushveld, 30, -20) && bushveld[1][0] - bushveld[0][0] < 10);
});

test('the United States and Australia are framed across the Pacific', async () => {
    const both = await open('zinc', 'rank');
    assert.ok(inside(both, 135, -25) && inside(both, 360 - 90, 40), JSON.stringify(both));
    assert.ok(both[1][0] - both[0][0] < 240);
});

test('Alaska across the date line does not stretch the frame round the world', async () => {
    const usa = await open('gold', 'focus');
    assert.ok(usa && usa[1][0] - usa[0][0] < 150, JSON.stringify(usa));
});

test('worldwide kinds keep the world view', async () => {
    for (const [c, kind] of [['copper', 'est'], ['potash', 'est'], ['gold', 'dep'], ['rare_earths', 'dep']]) assert.equal(await open(c, kind), null, c);
});

test('two requests at once download a file once', async () => {
    V.choose('graphite', 'rank');
    await Promise.all([V.load('graphite'), V.load('graphite')]);
    assert.equal(asked.filter((u) => u.endsWith('canada_graphite.json')).length, 1);
});
