// Phone, 390 x 844: 원자재 opens the crop monitor, whose render waits for many
// files. Leaving for 자원 모니터 while it runs, or after it settles, must leave
// neither its panel nor its layers behind, and a country and a field must open.
//
//   node --test tests/resource-monitor/mobile-switch.test.cjs
//
// Needs playwright and a Chrome (CHROME_PATH, or playwright's own). CDN_DIR may
// point at a node_modules with deck.gl, maplibre-gl, chart.js and
// @supabase/supabase-js when unpkg and jsdelivr are out of reach.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '../../New for anti');
const TYPE = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
const CDN = [[/deck\.gl@/, 'deck.gl/dist.min.js'], [/maplibre-gl\.js/, 'maplibre-gl/dist/maplibre-gl.js'], [/maplibre-gl\.css/, 'maplibre-gl/dist/maplibre-gl.css'], [/chart\.js/, 'chart.js/dist/chart.umd.js'], [/supabase/, '@supabase/supabase-js/dist/umd/supabase.js']];
const ABQAIQ = 'gem-goget:L100000314119';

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

// 'loading' is the case that broke on 2026-12-22: the crop render is held in the
// middle of its files, the user leaves, and only then do the files arrive.
for (const when of ['at once', 'loading', 'after 6.5 s']) {
    test(`원자재 -> 자원 모니터, ${when}`, { timeout: 90000 }, async () => {
        const page = await browser.newPage({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, deviceScaleFactor: 1 });
        const errors = [];
        page.on('pageerror', (e) => errors.push(e.message));
        if (process.env.CDN_DIR) {
            await page.route(/unpkg\.com|cdn\.jsdelivr\.net/, (route) => {
                const hit = CDN.find(([re]) => re.test(route.request().url()));
                return hit ? route.fulfill({ path: path.join(process.env.CDN_DIR, hit[1]), contentType: hit[1].endsWith('css') ? 'text/css' : 'text/javascript' }) : route.abort();
            });
        }
        let release;
        const held = new Promise((ok) => { release = ok; });
        const CROP_FILES = /\/public\/data\/[^?]*(climate_global|sst|sea_ice|city_wx)/i;
        if (when === 'loading') await page.route(CROP_FILES, async (route) => { await held; await route.continue(); });
        await page.goto(base);
        // app.js sets __deckgl on its last lines: before that its menus are not wired.
        await page.waitForFunction(() => window.__deckgl && window.ResourceMonitor, null, { timeout: 40000 })
            .catch((e) => { throw new Error(`app.js did not finish: ${e.message}\npage errors: ${errors.join(' | ') || 'none'}`); });
        const asked = when === 'loading' ? page.waitForRequest(CROP_FILES, { timeout: 20000 }) : null;
        await page.evaluate(() => { document.querySelector('[data-target="climate"]').click(); });
        if (asked) await asked;
        if (when === 'after 6.5 s') {
            await page.waitForTimeout(6500);
            // The check below would mean nothing if this id had changed.
            assert.equal(await page.evaluate(() => document.getElementById('climate-forecast-panel').getClientRects().length > 0), true, 'crop panel opened first');
        }
        await page.evaluate(() => { document.querySelector('[data-target="resource_monitor"]').click(); });
        await page.waitForSelector('#resource-monitor-content .rm-summary', { timeout: 40000 });
        release();
        await page.waitForTimeout(3000); // what is left of the crop render would finish here

        const seen = await page.evaluate(() => {
            const shown = (el) => !!el && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden';
            return { crop: shown(document.getElementById('climate-forecast-panel')), resource: shown(document.getElementById('resource-monitor-content')), layers: (window.__deckgl.props.layers || []).flat(9).filter(Boolean).map((l) => l.id) };
        });
        assert.equal(seen.crop, false, 'crop panel is gone');
        assert.equal(seen.resource, true, 'resource monitor is on screen');
        assert.ok(seen.layers.length && seen.layers.every((id) => id.startsWith('resource-monitor')), `only its own layers: ${seen.layers}`);

        await page.evaluate(() => ResourceMonitor.selectCountry('SAU'));
        await page.evaluate((id) => ResourceMonitor.selectFacility(id), ABQAIQ);
        await page.waitForFunction(() => /Abqaiq/.test(document.querySelector('.rm-detail h3')?.textContent || ''), null, { timeout: 15000 });
        assert.deepEqual(errors, []);
        await page.close();
    });
}
