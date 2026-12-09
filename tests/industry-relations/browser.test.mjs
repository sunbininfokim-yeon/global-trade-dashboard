import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import test from 'node:test';

const root = new URL('../../New for anti/', import.meta.url);
const catalogue = '/public/data/industry_relations_v1.json';
const playwright = process.env.INDUSTRY_RELATIONS_PLAYWRIGHT;

test('both real calculator entry points show their relationship panels in Chromium', { skip: !playwright }, async () => {
    const { chromium } = await import(pathToFileURL(playwright).href);
    const browser = await chromium.launch({
        ...(process.env.INDUSTRY_RELATIONS_CHROMIUM ? { executablePath: process.env.INDUSTRY_RELATIONS_CHROMIUM } : {}),
    });
    const fixture = `
<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>.hidden { display: none; }</style>
<title>Calculator integration test</title><main id="view"></main>
<script>
  window.finEsc = String;
  window.finDataPaths = (name) => name;
  window.loadFirstJson = async (name) => ({
    'risk_profiles_v1.json': {profiles: {balanced: {label_ko: '균형형', blurb_ko: '균형형'}}},
    'dart_corp_codes_v1.json': {index: {'012200': ['0', '계양전기'], '006260': ['1', 'LS']}},
  })[name] || null;
</script>
<script src="/portfolio.js"></script><script src="/calculator.js"></script>
`;
    try {
        const page = await browser.newPage({ viewport: { width: 390, height: 850 } });
        page.setDefaultTimeout(6000);
        const catalogueRequests = [];
        const errors = [];
        page.on('pageerror', (error) => errors.push(error.message));
        await page.route('**/*', async (route) => {
            const { pathname } = new URL(route.request().url());
            if (pathname === '/') return route.fulfill({ contentType: 'text/html', body: fixture });
            if (pathname.startsWith('/api/')) return route.fulfill({ status: 404 });
            if (pathname === catalogue) {
                catalogueRequests.push(route.request().url());
                return route.fulfill({
                    contentType: 'application/json',
                    body: readFileSync(new URL(pathname.slice(1), root), 'utf8'),
                });
            }
            if (/^\/(?:portfolio\.js|calculator\.js|industry-relations\/(?:model\.mjs|view\.mjs|view\.css))$/.test(pathname)) {
                return route.fulfill({
                    contentType: pathname.endsWith('.css') ? 'text/css' : 'application/javascript',
                    body: readFileSync(new URL(pathname.slice(1), root), 'utf8'),
                });
            }
            return route.abort();
        });

        await page.goto('https://industry-relations.test/');
        await page.evaluate(() => renderCompanyCalc(document.querySelector('#view')));
        await page.locator('#co-q').fill('계양전기');
        await page.locator('#co-sug .pf-sug-item').first().click();
        await page.locator('#co-out').getByText('계양전기는 아직 DART 데이터가 없습니다').waitFor();
        const details = page.locator('#co-industry details');
        await details.locator('summary').waitFor();
        assert.equal(await details.getAttribute('open'), null);
        assert.equal(catalogueRequests.length, 0);
        await details.locator('summary').click();
        const focus = details.locator('.ir-focus');
        await focus.getByText('계양전기', { exact: true }).waitFor();
        assert.deepEqual(await details.locator('.ir-node strong').allTextContents(),
            ['현대차', '현대트랜시스', '계양전기', '에스비비테크']);
        await page.waitForFunction(() => {
            const viewport = document.querySelector('.ir-viewport');
            const focus = viewport.querySelector('.ir-focus');
            const bounds = viewport.getBoundingClientRect();
            const card = focus.getBoundingClientRect();
            return Math.abs((bounds.x + bounds.width / 2) - (card.x + card.width / 2)) < 3;
        });
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
        await details.getByRole('button', { name: '121~180거래일' }).click();
        assert.equal(await details.getByRole('button', { name: '121~180거래일' }).getAttribute('aria-pressed'), 'true');

        await page.locator('#co-q').fill('006260');
        await page.locator('#co-sug .pf-sug-item').first().click();
        await details.locator('summary').click();
        await details.locator('.ir-focus').getByText('LS', { exact: true }).waitFor();
        await details.getByText('이 관계에 연결된 주가 관측 자료가 없습니다.').waitFor();

        await page.evaluate(() => {
            localStorage.setItem('portfolioLab.view', 'manual');
            localStorage.setItem('portfolioLab.v1', JSON.stringify({
                risk_profile: 'balanced', positions: [
                    { id: 'samsung', side: 'long', mode: 'value', value: 1000,
                        inst: { yahoo: '005930.KS', name_ko: '삼성전자', asset_class: 'equity' } },
                ],
            }));
            return renderPortfolioLab(document.querySelector('#view'));
        });
        const portfolio = page.locator('#pf-industry');
        await portfolio.getByRole('heading', { name: '산업별 연관기업' }).waitFor();
        await portfolio.getByRole('button', { name: '반도체', exact: true }).click();
        await portfolio.locator('.ir-focus').getByText('삼성전자', { exact: true }).waitFor();
        await page.locator('#pf-form .pf-del').click();
        await portfolio.getByText('국내 보유 종목을 추가하면 산업별 연결이 표시됩니다.').waitFor();
        assert.deepEqual(catalogueRequests, ['https://industry-relations.test' + catalogue]);
        assert.deepEqual(errors, []);
    } finally {
        await browser.close();
    }
});
