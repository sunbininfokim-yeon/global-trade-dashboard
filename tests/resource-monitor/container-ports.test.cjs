// 자원 모니터 › 항만 › 컨테이너: port list, wording rules, and the screen at three widths.
//
//   node --test tests/resource-monitor/container-ports.test.cjs
//
// CDN_DIR and CHROME_PATH as in mobile-switch.test.cjs.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '../../New for anti');
const read = (f) => fs.readFileSync(path.join(ROOT, f), 'utf8');
const json = (f) => JSON.parse(read(`public/data/${f}`));
const asked = [];
const window = {};
const box = vm.createContext({ window, console, Intl, fetch: async (url) => { asked.push(url); return { ok: true, json: async () => JSON.parse(read(url)) }; } });
for (const f of ['resource-monitor-detail.js', 'resource-monitor-containers.js']) vm.runInContext(read(f), box);
const C = window.ResourceMonitorContainers;
const X = window.ResourceMonitorDetail;
const KO = { IND: '인도', TUR: '튀르키예' };
const nameOf = (iso) => KO[iso] || iso;
const text = (html) => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('every listed port is in PortWatch, and ports without lanes are local or more', async () => {
    await C.load();
    const list = json('container_ports_v1.json').ports;
    const nodes = new Map(json('global_lanes_v1.json').ports.map((n) => [n.node, n]));
    assert.equal(new Set(list.map((p) => p.portid)).size, list.length);
    C.reset();
    // A weekly refresh may drop a small port; the liner ports must stay.
    for (const p of list.filter((x) => x.tier === 'liner')) assert.ok(C.find(p.portid), p.name);
    for (const p of list) {
        assert.ok(['pacific', 'indian', 'atlantic'].includes(p.sea), p.name);
        if (p.tier !== 'liner') { assert.equal(p.tier === 'local', ['KOR', 'TUR', 'IND', 'CHN'].includes(p.iso3), p.name); assert.equal(p.node, null); }
        else assert.equal(nodes.get(p.node)?.iso3, p.iso3, p.name);
    }
    assert.deepEqual(list.filter((p) => p.rep).map((p) => p.node).sort(), [...nodes.keys()].sort(), 'one representative port per lane node');
});

test('a port has the lanes of the data and no others', () => {
    C.reset();
    assert.ok(C.lanes('port1065').length > 20, 'Busan');
    assert.ok(C.lanes('port1065').every((l) => (l.a === 'KOR' || l.b === 'KOR') && !l.overland && l.t > 0));
    assert.equal(C.lanes('port777').length, 0, 'Mundra has no lane data');
    assert.match(text(C.detailHtml(C.find('port777'), nameOf)), /항로 자료 없음/);
    assert.match(text(C.detailHtml(C.find('port824'), nameOf)), /대표 항만 상하이 기준/, 'Ningbo is shown on the lanes of its area');
    for (const t of C.TRADES) { C.setPick(t.id); assert.ok(C.lanes().length, t.id); assert.ok(C.ports().every((p) => p.tier === 'liner'), t.id); }
    C.setPick('asia_eu');
    assert.equal(C.detours().length, 2);
    C.setPick('sea:pacific');
    assert.ok(C.ports().length > 60 && C.ports().every((p) => p.sea === 'pacific') && C.lanes().length);
    C.setPick('iso:XXX');
    assert.equal(C.pick(), 'all');
});

test('detail: calls, tonnes, period and depth; missing is 없음; no TEU figure, no ship class, no berth verdict', () => {
    C.reset();
    const busan = X.allPorts().find((p) => p.portid === 'port1065').year.container;
    const html = text(C.detailHtml(C.find('port1065'), nameOf));
    assert.ok(html.includes(`${busan.calls.toLocaleString('ko-KR')}회`));
    assert.ok(html.includes(X.tons(busan.import_t)) && html.includes(X.tons(busan.export_t)));
    assert.match(html, /기준 기간 \d{4}-\d\d-\d\d부터 365일/);
    assert.match(html, /화물 부두 [\d.]+m/);
    for (const id of ['port2150', 'port207', 'port2037', 'port2328']) assert.match(text(C.detailHtml(C.find(id), nameOf)), /수심 자료 없음/, id);
    assert.match(text(C.detailHtml({ ...C.find('port1065'), calls: null, box: null }, nameOf)), /기항 수 없음 수입 추정 없음 수출 추정 없음/);
    for (const p of C.ports()) {
        const t = text(C.detailHtml(p, nameOf));
        assert.doesNotMatch(t, /[\d,.]+\s*(만|억)?\s*TEU|파나막스|영향 낮음|중단 위험|undefined|NaN|null/, p.name);
    }
    assert.doesNotMatch(C.listHtml(nameOf), /undefined|NaN|null/);
    // The other port screens load the weather file themselves; this module must not name it in code.
    assert.doesNotMatch(read('resource-monitor-containers.js').replace(/^\s*\/\/.*$/gm, ''), /port_weather/);
});

test('weather: this hour, whole days ahead, missing as 없음, and nothing from a stale file', async () => {
    const at = Date.UTC(2026, 11, 31, 1, 20) / 1000; // 10:20 KST
    const start = Date.UTC(2026, 11, 31, 0) / 1000;
    const day = (n) => Date.UTC(2026, 11, 30 + n, 15) / 1000; // midnight KST, n days after 31 December
    const site = { point: [0, 0], start, air_grid: [129, 35, 3], sea_grid: [129, 35, 5], days: Array.from({ length: 8 }, (_, i) => [day(i + 1), 10 + i, 20, 9000, 1.5, 2.5, 7]),
        hours: Array.from({ length: 54 }, (_, i) => [i, i + 1, 12000, 0, 0.5, 4]) };
    const file = { schema: 'container_weather_v1', ports: { port1065: site, port446: { ...site, sea_grid: null, hours: site.hours.map((h) => [...h.slice(0, 4), null, null]) } } };
    box.at = at;
    vm.runInContext('RealDate = Date; Date = class extends RealDate { static now() { return at * 1000; } };', box);
    const real = box.fetch;
    box.fetch = async () => ({ ok: true, json: async () => file });
    await C.loadWeather();
    const html = text(C.detailHtml(C.find('port1065'), nameOf));
    assert.match(html, /12\/31 10시 KST 풍속 1 m\/s 돌풍 2 m\/s 유의파고 0.5 m 파주기 4 초 강수 0 mm 시정 12 km/);
    assert.match(html, /1일 후 01\/01 10 20 2.5 1.5 .*7일 후 01\/07 16/);
    assert.doesNotMatch(html, /8일 후/);
    assert.match(html, /판정하지 않습니다/);
    const river = C.detailHtml(C.find('port446'), nameOf);
    assert.match(text(river), /유의파고 없음 파주기 없음/);
    assert.doesNotMatch(river, /marine-weather-api/);
    box.at = at + 16 * 3600; // 02:20 KST the next day: that day is today now
    assert.match(text(C.detailHtml(C.find('port1065'), nameOf)), /1일 후 01\/02 11 /);
    box.at = at + 31 * 3600;
    assert.equal(C.weather(C.find('port1065')), null);
    assert.match(text(C.detailHtml(C.find('port1065'), nameOf)), /최신 날씨 예보가 없습니다/);
    box.fetch = async () => ({ ok: false, status: 404 });
    box.at = at;
    box.console = { error() {} };
    await C.loadWeather();
    assert.ok(C.weather(C.find('port1065')), 'a failed reload keeps the copy it has');
    box.fetch = real;
    vm.runInContext('Date = RealDate;', box);
});

test('congestion only from a recent official count; arrivals are never called congestion', async () => {
    box.at = Date.UTC(2026, 11, 31, 3) / 1000;
    vm.runInContext('RealDate = Date; Date = class extends RealDate { static now() { return at * 1000; } };', box);
    const real = box.fetch;
    const la = { source: 'BTS', url: 'https://data.bts.gov/d/x', cadence: 'weekly', day: '2026-12-15', count: 3, n: 52, base: 1, cuts: [0, 2, 3, 4], grade: 4, series: [['2026-12-08', 1], ['2026-12-15', 3]] };
    const file = (queue) => ({ schema: 'container_queue_v1', queue, arrivals: { port1065: { end: '2026-12-25', last: 150, base: 200, pct: -25, label: 'less', weeks: [] }, port709: { end: '2026-12-25', last: 0, base: 0, pct: null, label: null, weeks: [] } } });
    const use = async (f) => { box.fetch = async () => ({ ok: true, json: async () => f }); await C.loadQueue(); };
    await use(file({ port664: la }));
    const html = (id) => text(C.detailHtml(C.find(id), nameOf));
    assert.match(html('port664'), /혼잡도 혼잡 선석을 기다리는 컨테이너선 3척/);
    assert.match(html('port664'), /주의 2척, 혼잡 3척, 심각 4척부터/);
    assert.match(html('port1065'), /혼잡도 자료 없음/);
    assert.match(html('port1065'), /최근 7일 150회 · 평소보다 적음 평소 7일 200회 \(-25%\)/);
    assert.match(html('port709'), /기항이 적어 평소와 비교하지 않습니다/);
    C.reset();
    assert.match(text(C.listHtml(nameOf)), /혼잡도를 볼 수 있는 항만 1곳/);
    await use(file({ port664: { ...la, day: '2026-11-20' } }));
    assert.match(html('port664'), /혼잡도 자료 없음/, 'an old count is not shown as current');
    await use(file({ port664: { ...la, grade: null, cuts: null } }));
    assert.match(html('port664'), /혼잡도 자료 없음/);
    box.fetch = real;
    vm.runInContext('Date = RealDate;', box);
});

// ---- the real page ------------------------------------------------------
const TYPE = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
const CDN = [[/deck\.gl@/, 'deck.gl/dist.min.js'], [/maplibre-gl\.js/, 'maplibre-gl/dist/maplibre-gl.js'], [/maplibre-gl\.css/, 'maplibre-gl/dist/maplibre-gl.css'], [/chart\.js/, 'chart.js/dist/chart.umd.js'], [/supabase/, '@supabase/supabase-js/dist/umd/supabase.js']];
let server; let browser; let base;
test.before(async () => {
    server = http.createServer((req, res) => {
        const name = decodeURIComponent(new URL(req.url, 'http://x').pathname);
        const file = path.join(ROOT, name);
        if (name.startsWith('/api/')) { res.writeHead(404).end(); return; }
        const real = file.startsWith(ROOT) && fs.existsSync(file) && fs.statSync(file).isFile() ? file : path.extname(name) ? null : path.join(ROOT, 'index.html');
        if (!real) { res.writeHead(404).end(); return; }
        res.writeHead(200, { 'content-type': TYPE[path.extname(real)] || 'application/octet-stream' });
        fs.createReadStream(real).pipe(res);
    });
    await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
    base = `http://127.0.0.1:${server.address().port}`;
    const { chromium } = require('playwright');
    browser = await chromium.launch({ ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}), args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
});
test.after(async () => { await browser?.close(); server?.close(); });

for (const [width, height] of [[1280, 860], [390, 844], [320, 700]]) {
    test(`toggle, trade, India, port and back at ${width}px`, { timeout: 90000 }, async () => {
        const phone = width < 700;
        const page = await browser.newPage({ viewport: { width, height }, hasTouch: phone, isMobile: phone, deviceScaleFactor: 1 });
        const errors = [];
        page.on('pageerror', (e) => errors.push(e.message));
        if (process.env.CDN_DIR) {
            await page.route(/unpkg\.com|cdn\.jsdelivr\.net/, (route) => {
                const hit = CDN.find(([re]) => re.test(route.request().url()));
                return hit ? route.fulfill({ path: path.join(process.env.CDN_DIR, hit[1]), contentType: hit[1].endsWith('css') ? 'text/css' : 'text/javascript' }) : route.abort();
            });
        }
        const shot = async (name) => { if (process.env.SHOT_DIR) { await page.waitForTimeout(900); await page.screenshot({ path: path.join(process.env.SHOT_DIR, `${width}-${name}.png`) }); } };
        const press = (sel) => page.locator(`#resource-monitor-content ${sel}`).first().click();
        const layer = (id) => page.evaluate((x) => (window.__deckgl.props.layers || []).flat(9).filter(Boolean).find((l) => l.id === x)?.props.data.length ?? null, id);
        await page.goto(base);
        await page.waitForFunction(() => window.__deckgl && window.ResourceMonitor, null, { timeout: 40000 });
        await page.evaluate(() => { document.querySelector('[data-target="resource_monitor"]').click(); });
        await page.waitForSelector('#resource-monitor-content .rm-summary', { timeout: 40000 });
        await press('[data-rm-group="port"]');
        const chips = await page.locator('#resource-monitor-content [data-rm-menu]').allTextContents();
        assert.deepEqual(chips.slice(-2), ['보크사이트', '컨테이너']);
        await press('[data-rm-menu^="container"]');
        await page.waitForSelector('#resource-monitor-content [data-rm-cpick]', { timeout: 40000 });
        const all = await layer('resource-monitor-ports');
        assert.ok(all > 250, `ports drawn: ${all}`);
        assert.ok(await layer('resource-monitor-lanes') > 30);
        await shot('all');
        await press('[data-rm-cpick="asia_eu"]');
        assert.equal(await layer('resource-monitor-lanes-detour'), 2);
        assert.ok(await layer('resource-monitor-ports') < all);
        await shot('asia-europe');
        await press('[data-rm-cpick="sea:pacific"]');
        assert.ok(await layer('resource-monitor-ports') > 60);
        await shot('pacific');
        await press('[data-rm-cpick="iso:CHN"]');
        await shot('china');
        await press('[data-rm-cpick="iso:IND"]');
        assert.ok(await layer('resource-monitor-ports') > 12);
        await shot('india');
        await press('[data-rm-wport="port777"]');
        assert.equal(await page.locator('.rm-detail h3').textContent(), '문드라');
        assert.equal(await page.locator('[data-rm-cweather]').count(), 1);
        assert.equal(await layer('resource-monitor-lanes'), 0);
        await shot('mundra');
        await press('[data-rm-wx-back]');
        assert.equal(await page.locator('[data-rm-cpick="iso:IND"]').getAttribute('aria-pressed'), 'true', 'back keeps the pick');
        await press('[data-rm-cpick="all"]');
        await press('[data-rm-wport="port1065"]');
        assert.ok(await layer('resource-monitor-lanes') > 20);
        await shot('busan');
        assert.ok(await page.evaluate(() => { const el = document.getElementById('resource-monitor-content'); return el.scrollWidth <= el.clientWidth + 1; }), 'no sideways scroll');
        await press('[data-rm-wx-back]');
        await press('[data-rm-menu="ports:coal::coal"]');
        await page.waitForFunction(() => /석탄/.test(document.querySelector('#resource-monitor-content .rm-summary')?.textContent || ''), null, { timeout: 20000 });
        assert.equal(await page.locator('[data-rm-cpick]').count(), 0);
        assert.deepEqual(errors, []);
        await page.close();
    });
}
