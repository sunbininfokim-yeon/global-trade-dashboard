"""Run the actual resource panel and loaders with an offline map host."""
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

app = Path(__file__).resolve().parents[3]
files = re.findall(r'<script src="(resource-monitor[^"?]*\.js)', (app/'index.html').read_text())
sites = json.loads((app/'public/data/ccus_ep.json').read_text())['sites']


def route(req):
    name = urlparse(req.request.url).path.lstrip('/')
    if not name:
        req.fulfill(content_type='text/html', body='<div id="resource-monitor-content"></div><div id="resource-monitor-legend"></div>')
    elif name in ('energy-carbon.html','energy-carbon.js','resource-monitor-study.js','resource-monitor-fields.js','resource-monitor-links.js','resource-monitor-ep.js','policy-ccus.html','resource-monitor-ccus.js'):
        req.fulfill(path=app/name)
    elif re.fullmatch(r'public/data/[\w./-]+\.json', name) and '..' not in name:
        if (app/name).is_file():
            return req.fulfill(path=app/name)
        data = subprocess.run(['git','show','HEAD:New for anti/'+name], cwd=app, capture_output=True)
        req.fulfill(content_type='application/json', body=data.stdout, status=404 if data.returncode else 200)
    else:
        req.abort()


def open_map(p):
    """CCUS > Petra Nova > its West Ranch record: the study map, on the United States."""
    p.click('[data-rm-group="ccus"]')
    p.click('.rm-links [data-link-pick="petra-nova"]')
    p.click('[data-link-area]')


with sync_playwright() as pw:
    b = pw.chromium.launch(channel='chrome', headless=True)
    p = b.new_page()
    errors = []
    p.on('pageerror', lambda e: (errors.append(str(e)), print(e)))
    p.route('**/*', route)
    p.goto('https://local.test/')
    p.set_default_timeout(6500)
    p.evaluate("""() => {window.CommodityArticles={mount(){},unmount(){},paint(){}}}""")
    for file in files:
        p.add_script_tag(path=app/file)
    p.evaluate("""async () => {
        const stub = new Proxy({isActive:()=>true,worldGeo:()=>({features:[]}),worldBaseLayers:()=>[]},
          {get:(obj,key)=>obj[key]||function(){}});
        await ResourceMonitor.mount(stub);
    }""")
    p.wait_for_selector('[data-rm-group="ccus"]')
    open_map(p)
    assert p.locator('a[href="/policy-ccus.html"]').count()==1
    assert p.locator('a[href="/energy-carbon.html"]').count()==1
    assert '359,839.7' in p.inner_text('.rm-study-detail')
    p.select_option('[data-area-filter="country"]','KOR')
    p.select_option('[data-area-filter="selected"]','asia-hadong')
    p.click('.rm-study-detail [data-rm-study]')
    p.wait_for_function("()=>ResourceMonitor.state().powerId==='gcpt:L100000103485' && document.querySelector('section.rm-ccus')")
    p.evaluate("()=>ResourceMonitor.selectCountry(null)")
    open_map(p)
    p.select_option('[data-area-filter="country"]','NOR')
    p.select_option('[data-area-filter="stage"]','dry')
    assert '건공' in p.inner_text('.rm-study-detail')
    p.select_option('[data-area-filter="stage"]','inject')
    assert '주입 중' in p.inner_text('.rm-study-detail')
    p.evaluate("()=>ResourceMonitor.selectCountry('SAU')")
    assert not p.locator('.rm-study-choices').count(), 'opening a country leaves the study map'
    p.evaluate("()=>ResourceMonitor.selectCountry(null)")
    for fid, site in sites.items():
        open_map(p)
        p.wait_for_selector('button[data-rm-study]',state='attached')
        p.evaluate("""id=>document.querySelector('[data-rm-study="'+id+'"]').click()""", fid)
        p.wait_for_function("""id=>{
            const s=ResourceMonitor.state();
            return (s.powerId||s.facilityId)===id && document.querySelector('section.rm-ccus');
        }""",arg=fid)
        assert site['name'] in p.inner_text('section.rm-ccus')
        if 'bd3-2026Q3' in site['refs']:
            assert '67.16%' in p.inner_text('section.rm-capture')
            assert '555,644' in p.inner_text('section.rm-capture')
        p.evaluate("()=>ResourceMonitor.selectCountry(null)")
    p.goto('https://local.test/policy-ccus.html')
    p.select_option('[data-region]','AUS')
    assert p.locator('article').count()==5
    p.select_option('[data-topic]','ccus')
    assert p.locator('article').count()==3
    p.select_option('[data-month]','2024-05')
    assert p.locator('article').count()==1 and '지하수' in p.inner_text('[data-results]')
    with p.expect_download() as download:
        p.click('[data-month-draft]')
    doc=download.value
    assert doc.suggested_filename=='ccus-ep-2024-05-AUS-ccus.md'
    raw=doc.path().read_text(encoding='utf8')
    assert '지하수' in raw and 'https://' in raw and '스카버러' not in raw
    p.select_option('[data-region]','CAN')
    assert not p.locator('[data-month-draft]').count()
    p.select_option('[data-month]','2026-07')
    with p.expect_download() as download:
        p.click('[data-month-draft]')
    july=download.value.path().read_text(encoding='utf8')
    assert '2026-Q2' in july and '정기 정비' in july and '2026-Q3' not in july
    p.goto('https://local.test/energy-carbon.html')
    p.wait_for_selector('#carbon-impact b')
    assert '124.5' in p.inner_text('#carbon-impact')
    assert not errors, errors
    print('Verified',len(sites),'panel links')
    b.close()
