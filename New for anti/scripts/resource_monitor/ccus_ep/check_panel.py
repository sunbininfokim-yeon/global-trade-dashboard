"""Run the actual resource panel and loaders with an offline map host."""
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

app = Path(__file__).resolve().parents[3]
files = re.findall(r'<script src="(resource-monitor[^"?]*\.js)', (app/'index.html').read_text())
sites = json.loads((app/'public/data/resource_monitor/ccus_ep.json').read_text())['sites']


def route(req):
    name = urlparse(req.request.url).path.lstrip('/')
    if not name:
        req.fulfill(content_type='text/html', body='<div id="resource-monitor-content"></div><div id="resource-monitor-legend"></div>')
    elif name in ('energy-carbon.html','energy-carbon.js','resource-monitor-study.js','policy-ccus.html','resource-monitor-ccus.js'):
        req.fulfill(path=app/name)
    elif re.fullmatch(r'public/data/[\w./-]+\.json', name) and '..' not in name:
        if (app/name).is_file():
            return req.fulfill(path=app/name)
        data = subprocess.run(['git','show','HEAD:New for anti/'+name], cwd=app, capture_output=True)
        req.fulfill(content_type='application/json', body=data.stdout, status=404 if data.returncode else 200)
    else:
        req.abort()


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
    p.click('[data-area-open]')
    assert '359,839.7' in p.inner_text('.rm-study-detail')
    p.select_option('[data-area-filter="country"]','KOR')
    p.select_option('[data-area-filter="selected"]','asia-hadong')
    p.click('.rm-study-detail [data-rm-study]')
    p.wait_for_function("()=>ResourceMonitor.state().powerId==='gcpt:L100000103485' && document.querySelector('section.rm-ccus')")
    p.evaluate("()=>ResourceMonitor.selectCountry(null)")
    p.click('[data-area-open]')
    p.select_option('[data-area-filter="country"]','NOR')
    p.select_option('[data-area-filter="stage"]','dry')
    assert '건공' in p.inner_text('.rm-study-detail')
    p.select_option('[data-area-filter="stage"]','inject')
    assert '주입 중' in p.inner_text('.rm-study-detail')
    p.click('[data-area-back]')
    for fid, site in sites.items():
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
    p.goto('https://local.test/energy-carbon.html')
    p.wait_for_selector('[data-market="eua"]')
    p.click('[data-market="kau"]')
    assert '30,350' in p.inner_text('[data-energy-carbon]')
    assert '124.5' in p.inner_text('#carbon-impact')
    assert not errors, errors
    print('Verified',len(sites),'panel links')
    b.close()
