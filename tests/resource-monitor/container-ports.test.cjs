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

test('every listed port is in PortWatch, and only India and Türkiye have local ports', async () => {
    await C.load();
    const list = json('container_ports_v1.json').ports;
    const nodes = new Map(json('global_lanes_v1.json').ports.map((n) => [n.node, n]));
    assert.equal(new Set(list.map((p) => p.portid)).size, list.length);
    C.reset();
    // A weekly refresh may drop a small port; the liner ports must stay.
    for (const p of list.filter((x) => x.tier === 'liner')) assert.ok(C.find(p.portid), p.name);
    for (const p of list) {
        if (p.tier === 'local') { assert.ok(['IND', 'TUR'].includes(p.iso3), p.name); assert.equal(p.node, null); }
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
    C.setPick('iso:XXX');
    assert.equal(C.pick(), 'all');
});

test('detail: calls, tonnes, period and depth; missing is 없음; no TEU figure, no ship class, no bulk weather', () => {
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
        assert.match(t, /날씨 자료가 아직 없습니다/);
        assert.doesNotMatch(t, /[\d,.]+\s*(만|억)?\s*TEU|파나막스|접안|undefined|NaN|null/, p.name);
    }
    assert.doesNotMatch(C.listHtml(nameOf), /undefined|NaN|null/);
    // The other port screens load the weather file themselves; this module must not name it in code.
    assert.doesNotMatch(read('resource-monitor-containers.js').replace(/^\s*\/\/.*$/gm, ''), /port_weather/);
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
        assert.ok(all > 90, `ports drawn: ${all}`);
        assert.ok(await layer('resource-monitor-lanes') > 30);
        await shot('all');
        await press('[data-rm-cpick="asia_eu"]');
        assert.equal(await layer('resource-monitor-lanes-detour'), 2);
        assert.ok(await layer('resource-monitor-ports') < all);
        await shot('asia-europe');
        await press('[data-rm-cpick="iso:IND"]');
        assert.ok(await layer('resource-monitor-ports') > 12);
        await shot('india');
        await press('[data-rm-wport="port777"]');
        assert.equal(await page.locator('.rm-detail h3').textContent(), '문드라');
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
