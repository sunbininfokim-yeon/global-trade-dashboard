// 유·가스전 E&P and CCUS: the two menus, and the three joins between them --
// assessed area <-> field, field <-> CO₂ project -- each followed by pressing it.
//
//   node --test tests/resource-monitor/ep-ccus.test.cjs
//
// Needs playwright and a Chrome, as mobile-switch.test.cjs does (CHROME_PATH, CDN_DIR).
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../../New for anti');
const TYPE = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
const CDN = [[/deck\.gl@/, 'deck.gl/dist.min.js'], [/maplibre-gl\.js/, 'maplibre-gl/dist/maplibre-gl.js'], [/maplibre-gl\.css/, 'maplibre-gl/dist/maplibre-gl.css'], [/chart\.js/, 'chart.js/dist/chart.umd.js'], [/supabase/, '@supabase/supabase-js/dist/umd/supabase.js']];
const TUPI = 'gem-goget:L100000300452';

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
    browser = await chromium.launch({
        ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}),
        args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'], // the map needs WebGL; a CI machine has no GPU
    });
});
test.after(async () => { await browser?.close(); server?.close(); });

for (const [name, options] of [['desktop', { viewport: { width: 1440, height: 900 } }], ['phone', { viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true }]]) {
    test(`E&P and CCUS, ${name}`, { timeout: 90000 }, async () => {
        const page = await browser.newPage(options);
        const errors = [];
        page.on('pageerror', (e) => errors.push(e.message));
        if (process.env.CDN_DIR) {
            await page.route(/unpkg\.com|cdn\.jsdelivr\.net/, (route) => {
                const hit = CDN.find(([re]) => re.test(route.request().url()));
                return hit ? route.fulfill({ path: path.join(process.env.CDN_DIR, hit[1]), contentType: hit[1].endsWith('css') ? 'text/css' : 'text/javascript' }) : route.abort();
            });
        }
        const press = async (sel) => { await page.waitForSelector(sel, { state: 'attached', timeout: 20000 }); await page.evaluate((s) => document.querySelector(s).click(), sel); };
        const text = (sel) => page.locator(sel).first().innerText();
        await page.goto(base);
        await page.waitForFunction(() => window.__deckgl && window.ResourceMonitor, null, { timeout: 40000 });
        await page.evaluate(() => { document.querySelector('[data-target="resource_monitor"]').click(); });

        // The four steps, in order.
        await press('[data-rm-group="ep"]');
        await page.waitForSelector('[data-rm-zone]');
        for (const [step, sel] of [[2, '[data-area-filter="country"]'], [3, '[data-field-stage="discovered"][aria-pressed="true"]'], [4, '[data-field-stage="operating"][aria-pressed="true"]']]) {
            await press(`[data-ep-step="${step}"]`);
            await page.waitForSelector(sel, { state: 'attached' });
            assert.equal(await page.getAttribute('.rm-flow [aria-pressed="true"]', 'data-ep-step'), String(step));
            assert.equal(await page.getAttribute('.rm-menu .is-on', 'data-rm-group'), 'ep');
        }

        // CO₂ project -> its field -> back to the project.
        await press('[data-rm-group="ccus"]');
        await press('.rm-links [data-link-pick="santos"]');
        await press('[data-link-site]');
        await page.waitForFunction((id) => ResourceMonitor.state().facilityId === id, TUPI);
        await press('.rm-ep-join [data-link-pick="santos"]');
        assert.match(await text('.rm-study-detail h3'), /산투스/);

        // Field -> the assessed areas around it -> the fields inside that area.
        await press('[data-link-site]');
        await page.waitForFunction((id) => ResourceMonitor.state().facilityId === id, TUPI);
        await press('[data-ep-around]');
        await press('[data-ep-zone]');
        await page.waitForSelector(`[data-ep-site], .rm-ep-join h4 b`, { state: 'attached' });
        assert.match(await text('.rm-detail h3'), /Santos/);
        assert.ok(await page.evaluate((id) => window.__deckgl.props.layers.flat(9).find((l) => l?.id === 'rm-zone-fields')?.props.data.some((r) => r[0] === id), TUPI), 'Tupi lies in the area it was opened from');

        await press('[data-rm-close]'); // an area's page has no menu, as elsewhere
        // The other CCUS pages, then out again with nothing left on the map.
        for (const part of ['storage', 'product']) {
            await press('[data-rm-group="ccus"]');
            await press(`[data-ccus-open="${part}"]`);
            await page.waitForSelector(`[data-ccus-open="${part}"][aria-pressed="true"]`, { state: 'attached' });
        }
        await press('[data-rm-group="energy"]');
        await page.waitForTimeout(300);
        const ids = await page.evaluate(() => window.__deckgl.props.layers.flat(9).filter(Boolean).map((l) => l.id));
        assert.ok(ids.every((id) => id.startsWith('resource-monitor')), `study layers are gone: ${ids}`);
        assert.ok(await page.evaluate(() => { const e = document.getElementById('resource-monitor-content'); return e.scrollWidth <= e.clientWidth; }), 'no sideways scroll');
        assert.deepEqual(errors, []);
        await page.close();
    });
}
