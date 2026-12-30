"""Offline smoke check for the generated study preview."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    errors = []
    page = browser.new_page()
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(3500)
    for width in (1100, 375):
        page.set_viewport_size({"width": width, "height": 840})
        page.goto(Path(sys.argv[1]).resolve().as_uri())
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if width == 1100:
            page.screenshot(path=str(Path(sys.argv[1]).with_suffix('.png')), full_page=True)
        for iso,n in [('USA',56),('AUS',4),('GBR',3),('CAN',4),('BRA',3),
                      ('JPN',2),('KOR',2),('IDN',2),('MYS',2),('NOR',33)]:
            page.select_option('[data-area-filter="country"]',iso)
            assert page.locator('.chartmap button').count()==n, iso
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),iso
            if iso=='USA':
                assert '359,839.7' in page.inner_text('#atlas')
                page.locator('.rm-study-detail summary').click()
                assert '-16,814.5' in page.inner_text('#atlas')
                page.locator('[data-area-pick="power-parish"]').last.click()
                assert '8호기' in page.inner_text('.rm-study-detail')
                assert '359,839.7' in page.inner_text('.rm-study-detail')
                assert '수송량 미확인' in page.inner_text('.rm-study-detail')
                page.locator('[data-area-pick="epa-1013810"]').last.click()
                assert '359,839.7' in page.inner_text('.rm-study-detail')
                page.select_option('[data-area-filter="sea"]','gulf')
                page.select_option('[data-area-filter="theme"]','ep')
                assert page.locator('.chartmap button').count()>=34
            if iso=='AUS':
                assert '지하수' in page.inner_text('#atlas')
                page.select_option('[data-area-filter="stage"]','dry')
                assert not page.locator('.chartmap button').count() and '부적합' in page.inner_text('#atlas')
            if iso=='KOR':
                assert '동해가스전' in page.inner_text('#atlas')
                assert not page.locator('[data-area-pick="asia-donghae"]').count()
        page.select_option('[data-area-filter="sea"]','polar')
        assert page.locator('.chartmap button').count()==3
        page.select_option('[data-area-filter="sea"]','north')
        assert page.locator('.chartmap button').count()>=28
        page.select_option('[data-area-filter="selected"]','10650')
        assert '물이 차' in page.inner_text('#atlas')
        page.select_option('[data-area-filter="stage"]','dry')
        page.select_option('[data-area-filter="selected"]','10650')
        page.locator('.rm-neighbors > summary').click()
        near=page.locator('.rm-neighbors [data-area-pick="10552"]')
        assert '26.2 km' in near.inner_text(), near.inner_text()
        near.click()
        assert '25/7-13' in page.inner_text('.rm-study-detail h4')
        assert page.input_value('[data-area-filter="stage"]')=='all'
        page.select_option('[data-area-filter="theme"]','ccus')
        page.select_option('[data-area-filter="stage"]','candidate')
        assert page.locator('.chartmap button').count()==4
        page.locator('[data-page="ccus"]').click()
        assert page.locator("aside button").count() == 15
        assert "209,781" in page.inner_text("#detail")
        assert '555,644' in page.inner_text('#detail .rm-capture')
        assert '85.6%' in page.inner_text('#detail .rm-capture')
        assert '정기 정비' in page.inner_text('#detail .rm-capture')
        assert '미확인' in page.inner_text('#detail .rm-capture tbody tr:last-child')
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_text("Parish Generating Station", exact=False).first.click()
        assert "8호기" in page.inner_text("#detail")
        for tab in ["ccus", "ep", "reports", "carbon"]:
            page.locator('[data-page="'+tab+'"]').click()
            if tab == "carbon":
                assert "80.86" in page.inner_text("#market")
                page.locator('[data-market=kau]').click()
                assert "30,350" in page.inner_text("#market")
                page.locator('#market input').press('Home')
                assert "29,550" in page.inner_text("#market")
                assert '97.4%' in page.inner_text('#impact')
            if tab == "ep":
                assert page.locator("aside button").count() == 19
                for btn in page.locator("aside button").all():
                    btn.click()
                    assert page.locator('#detail article').count()
                    if page.evaluate('id=>!!data.sites[id].monthly',btn.get_attribute('data-id')):
                        assert page.locator("#detail tbody tr").count() == 13
            if tab == "reports":
                assert page.locator("#feed article").count() == page.evaluate("data.sources.length")
                page.select_option("[data-month]", "2026-12")
                assert "2026-05-08 시추 허가" in page.inner_text("#feed")
                with page.expect_download() as download:
                    page.locator('[data-month-draft]').click()
                report=download.value.path().read_text(encoding="utf8")
                assert "2026-11" in report and "2026-05-08" in report and "Rav" in report
                page.select_option("[data-topic]", "ccus")
                assert 'Northern Lights' in page.inner_text('#feed')
                assert 'Rav' not in page.inner_text('#feed')
                page.select_option("[data-month]", "2026-10")
                assert "209,781" in page.inner_text("#feed")
                assert "232,809" not in page.inner_text("#feed")
                page.select_option("[data-topic]", "policy")
                assert '최종 규칙' in page.inner_text('#feed') and '규칙안' in page.inner_text('#feed')
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(width, "OK")
    assert not errors, errors
    browser.close()
