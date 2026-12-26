"""The MOFCOM notice watcher: list parsing, matching against the catalogue, status."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from export_controls import watch
from export_controls.catalogue import load as load_catalogue

# Headlines as the 2026 notice list printed them on 2026-12-26 (feed_probe run),
# trimmed to the shape the parser reads.
GG_HTML = """<html><body><ul class="txtList_01">
<li><a href="./art/2026/art_2a24f517d28a445bb64c4ff3ede15ca8.html" title="商务部公告2026年第68号 公布将德国辛德豪瑟材料有限公司移出出口管制管控名单">商务部公告2026年第68号 公布将德国辛德豪瑟材料...</a><span>2026-12-18</span></li>
<li><a href="./art/2026/art_d232fdc20b5a49bb9358369e7898afde.html">2027年甘草及甘草制品出口配额招标公告</a><span>2026-12-10</span></li>
<li><a href="./art/2026/art_fc4036b0e6b046e0a84c5579ce09e5b0.html">公布继续调整实施商务部公告2024年第46号的决定</a><span>2026-11-24</span></li>
<li><a href="./art/2026/art_a07d112c0b994050900d5de039df828a.html">商务部、海关总署公告2026年第58号 公布继续暂停实施商务部、海关总署公告2025年第55号、56号、57号、58号及商务部公告2025年第61号、62号的决定</a><span>2026-11-09</span></li>
<li><a href="./art/2026/art_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.html">商务部 海关总署公告2027年第1号 公布暂停实施部分稀土相关物项出口管制措施的决定</a><span>2027-01-05</span></li>
<li><a href="/zfxxgk/zfwzgznb/art/2026/art_a32f1f3a3adb431993d9cf0924743845.html">2025年度网站工作年度报表</a></li>
</ul></body></html>"""

AQ_HTML = """<html><body>
<a href="https://aqygzj.mofcom.gov.cn/gywm/art/2014/art_10cb9b9b10ef40678ca0e7b533428487.html">联系方式</a>
<a href="https://aqygzj.mofcom.gov.cn/flzc/gzjgfxwj/art/2026/art_8c23705c60ee412586404b0c3cdf2836.html">中华人民共和国商务部令二〇二六年第4号 关于继续暂停对韩华海洋株式会社5家美国相关子公司实施反制措施2个月的决定</a>
<a href="https://aqygzj.mofcom.gov.cn/gzdt/art/2026/art_8d4f05199d5a4464a9ff9fad0d7b49b4.html">中德出口管制交流在德国埃施伯恩举行</a>
</body></html>"""

TARIFF_HTML = """<html><body>
<a href="./202611/t20261109_4004260.htm">国务院关税税则委员会关于调整对原产于美国的进口商品加征关税措施的公告</a>
<a href="./202612/t20261211_4006372.htm">关于平潭综合实验区货物进出口税收政策的通知</a>
</body></html>"""

CONFIG = {
    "delay_seconds": 6,
    "keep_days": 120,
    "sources": [
        {"id": "mofcom_gg", "site": "mofcom", "label_ko": "공고", "url": "https://www.mofcom.gov.cn/zcfb/blgg/gg/{year}/index.html",
         "item_href_re": "/zcfb/blgg/gg/\\d{4}/art/\\d{4}/art_[0-9a-f]+\\.html"},
        {"id": "aqygzj_home", "site": "mofcom", "label_ko": "통제국", "url": "https://aqygzj.mofcom.gov.cn/",
         "item_href_re": "aqygzj\\.mofcom\\.gov\\.cn/(?:gzdt|zhxx|qdml|flzc)(?:/[a-z]+)?/art/\\d{4}/art_[0-9a-f]+\\.html"},
        {"id": "mof_tariff_commission", "site": "mof", "label_ko": "관세", "url": "https://gss.mof.gov.cn/gzdt/zhengcefabu/index.htm",
         "item_href_re": "/gzdt/zhengcefabu/\\d{6}/t\\d{8}_\\d+\\.htm", "date_from_url_re": "/t(\\d{4})(\\d{2})(\\d{2})_",
         "title_re": "加征关税|反制|对原产于美国|关税措施"},
        {"id": "customs_gg", "site": "customs", "label_ko": "해관", "url": "http://www.customs.gov.cn/x", "item_href_re": "x",
         "enabled": False, "probe_ko": "412"},
    ],
}
PAGES = {"mofcom_gg": GG_HTML, "aqygzj_home": AQ_HTML, "mof_tariff_commission": TARIFF_HTML}


def fake_fetcher(pages):
    def fetch(url):
        for key, src in (("mofcom_gg", "gg/"), ("aqygzj_home", "aqygzj"), ("mof_tariff_commission", "gss.")):
            if src in url:
                body = pages.get(key)
                if body is None:
                    return {"status": None, "body": b"", "error": "ConnectionResetError"}
                return {"status": 200, "body": body.encode("utf-8"), "final": url}
        return {"status": 404, "body": b""}
    return fetch


class ParseTest(unittest.TestCase):
    def test_list_page_titles_dates_and_links(self):
        src = CONFIG["sources"][0]
        url = "https://www.mofcom.gov.cn/zcfb/blgg/gg/2026/index.html"
        items = watch.parse_list(GG_HTML, src, url)
        self.assertEqual(len(items), 5)  # the site report outside gg/ is dropped
        first = items[0]
        # The title attribute is fuller than the truncated anchor text.
        self.assertIn("移出出口管制管控名单", first["title"])
        self.assertEqual(first["date"], "2026-12-18")
        self.assertTrue(first["url"].startswith("https://www.mofcom.gov.cn/zcfb/blgg/gg/2026/art/2026/"))

    def test_tariff_commission_date_comes_from_the_url(self):
        src = CONFIG["sources"][2]
        items = watch.parse_list(TARIFF_HTML, src, "https://gss.mof.gov.cn/gzdt/zhengcefabu/index.htm")
        self.assertEqual(items[0]["date"], "2026-11-09")
        c = watch.classify(items[0])
        self.assertTrue(c["control"] and c["targets_us"])
        self.assertFalse(watch.classify(items[1])["control"])

    def test_numbers_commodities_change_words(self):
        c = watch.classify({"title": "商务部、海关总署公告2026年第58号 公布继续暂停实施商务部、海关总署公告2025年第55号", "url": "u"})
        self.assertEqual(c["numbers"], ["2025-55", "2026-58"])
        self.assertTrue(c["change"])
        c = watch.classify({"title": "公布暂停实施部分稀土相关物项出口管制措施的决定", "url": "u"})
        self.assertEqual(c["commodities"], ["rare_earths"])
        self.assertFalse(watch.classify({"title": "2027年甘草及甘草制品出口配额招标公告", "url": "u"})["control"])


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.doc = load_catalogue()
        self.index = watch.catalogue_index(self.doc)

    def test_catalogue_numbers_are_indexed(self):
        # chn-rare-earths cites 2026년 58호; the US-targeted rows cite 2024년 46호.
        self.assertIn("chn-rare-earths", self.index["numbers"]["2026-58"])
        self.assertIn("chn-gallium", self.index["numbers"]["2024-46"])

    def run_build(self, pages, previous=None, now=None):
        now = now or datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
        statuses, items = watch.collect(CONFIG, fetcher=fake_fetcher(pages), sleep=lambda s: None, today=now.date())
        return watch.build(CONFIG, self.doc, statuses, items, previous, now)

    def test_candidates(self):
        body = self.run_build(PAGES)
        self.assertEqual(body["status"], "ok")
        statuses = {c["url"]: c for c in body["recent"]}
        # 58호 is cited by chn-rare-earths (on another section's URL): its own
        # number is known, so it is not a candidate though it names 继续暂停.
        c58 = statuses["https://www.mofcom.gov.cn/zcfb/blgg/gg/2026/art/2026/art_a07d112c0b994050900d5de039df828a.html"]
        self.assertEqual(c58["status"], "known")
        self.assertIn("chn-rare-earths", c58["row_ids"])
        # A suspension on rare earths with a new number -> update for the rare-earth row.
        c1 = next(c for c in body["candidates"] if "2027-1" in c["numbers"])
        self.assertEqual(c1["status"], "update")
        self.assertEqual(c1["row_ids"], ["chn-rare-earths"])
        draft = c1["pending_update_draft"]
        self.assertTrue(draft["note_ko"] and draft["sources"][0]["url"].startswith("https://"))
        # The 46호 decision names a cited notice and a change word -> update for its rows.
        c46 = next(c for c in body["candidates"] if c["numbers"] == ["2024-46"])
        self.assertIn("chn-graphite", c46["row_ids"])
        # Export-control list removal with no catalogue link -> new.
        c68 = next(c for c in body["candidates"] if "2026-68" in c["numbers"])
        self.assertEqual(c68["status"], "new")
        # A ministerial order in Chinese numerals gets a number too.
        self.assertTrue(any("order-2026-4" in c["numbers"] for c in body["candidates"]))
        # Tariff commission's retaliatory-duty notice is caught with its own words.
        self.assertTrue(any("加征关税" in c["title"] for c in body["candidates"]))
        # Quota tender and dialogue news are not candidates.
        self.assertFalse(any("甘草" in c["title"] for c in body["candidates"]))
        self.assertFalse(any("中德出口管制交流" in c["title"] for c in body["candidates"]))
        # Disabled customs shows as disabled, and does not make the run partial.
        self.assertEqual([s["status"] for s in body["sources"] if s["id"] == "customs_gg"], ["disabled"])

    def test_baseline_dedupe_and_acknowledged(self):
        cfg = {**CONFIG, "baseline_on": "2026-12-20", "acknowledged": [
            {"url": "https://www.mofcom.gov.cn/zcfb/blgg/gg/2026/art/2026/art_fc4036b0e6b046e0a84c5579ce09e5b0.html", "row_ids": ["chn-gallium"]}]}
        dup = AQ_HTML.replace("</body>", '<li><a href="https://aqygzj.mofcom.gov.cn/flzc/gzjgfxwj/art/2026/art_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.html">'
                                       "商务部公告2026年第68号 公布将德国辛德豪瑟材料有限公司移出出口管制管控名单</a></li></body>")
        now = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
        statuses, items = watch.collect(cfg, fetcher=fake_fetcher({**PAGES, "aqygzj_home": dup}), sleep=lambda s: None, today=now.date())
        body = watch.build(cfg, self.doc, statuses, items, None, now)
        recent = {c["url"]: c for c in body["recent"]}
        c68 = next(c for c in body["recent"] if "2026-68" in c["numbers"])
        # One entry for 68호, the other section's URL kept as also_at; dated
        # before the baseline, no commodity, not about the US -> baseline.
        self.assertEqual(sum("2026-68" in c["numbers"] for c in body["recent"]), 1)
        self.assertEqual(c68["status"], "baseline")
        # The acknowledged URL is known.
        self.assertEqual(recent["https://www.mofcom.gov.cn/zcfb/blgg/gg/2026/art/2026/art_fc4036b0e6b046e0a84c5579ce09e5b0.html"]["status"], "known")
        # A US-targeted order before the baseline is still a candidate.
        self.assertTrue(any("order-2026-4" in c["numbers"] for c in body["candidates"]))

    def test_us_china_sources_count_as_cited(self):
        uscn = {"events": [{"title_ko": "상무부령 2026년 4호", "sources": [
            {"label": "상무부령 2026년 4호", "url": "https://aqygzj.mofcom.gov.cn/flzc/gzjgfxwj/art/2026/art_8c23705c60ee412586404b0c3cdf2836.html"}]}]}
        index = watch.catalogue_index(self.doc, us_china=uscn)
        self.assertIn("order-2026-4", index["numbers"])
        item = watch.classify({"title": "中华人民共和国商务部令二〇二六年第4号 关于继续暂停", "url": "https://aqygzj.mofcom.gov.cn/x/art/2026/art_c.html"})
        self.assertEqual(item["own_number"], "order-2026-4")
        self.assertEqual(watch.compare(item, index)["status"], "known")

    def test_mofcom_unreachable_is_said_not_hidden(self):
        body = self.run_build({"mof_tariff_commission": TARIFF_HTML})
        self.assertEqual(body["status"], "mofcom_unreachable")
        self.assertEqual(body["status_ko"], "상무부 접속 불가")
        md = watch.markdown(body)
        self.assertIn("상무부 접속 불가", md)

    def test_quiet_rerun_keeps_digest_and_first_seen(self):
        first = self.run_build(PAGES)
        later = self.run_build(PAGES, previous=first, now=datetime(2026, 12, 27, 12, tzinfo=timezone.utc))
        self.assertEqual(first["digest"], later["digest"])
        url = first["candidates"][0]["url"]
        self.assertEqual(later["first_seen"][url], "2026-12-26")

    def test_candidate_dropped_from_list_is_kept_for_a_while(self):
        first = self.run_build(PAGES)
        later = self.run_build({**PAGES, "mofcom_gg": "<html></html>"}, previous=first,
                               now=datetime(2027, 1, 2, tzinfo=timezone.utc))
        gone = [c for c in later["candidates"] if c.get("still_listed") is False]
        self.assertTrue(gone)

    def test_deadlines_flag_stale_rows(self):
        doc = {"controls": [
            {"id": "a", "country_ko": "중국", "level": "restricted", "review_valid_until": "2027-01-10", "verified_at": "2026-12-06"},
            {"id": "b", "country_ko": "중국", "level": "restricted", "review_valid_until": "2026-12-01", "verified_at": "2026-11-01"},
            {"id": "c", "country_ko": "중국", "level": "restricted", "review_valid_until": "2026-12-01", "verified_at": "2026-12-20"},
            {"id": "d", "country_ko": "중국", "level": "restricted", "review_valid_until": "2027-06-01"},
        ]}
        out = {d["id"]: d for d in watch.deadlines(doc, date(2026, 12, 26))}
        self.assertEqual(out["a"]["days_left"], 15)
        self.assertFalse(out["a"]["stale"])
        self.assertTrue(out["b"]["stale"])
        self.assertFalse(out["c"]["stale"])  # re-checked after the date
        self.assertNotIn("d", out)


class CommittedOutputTest(unittest.TestCase):
    def test_committed_watch_file_has_the_contract(self):
        path = watch.OUT_JSON
        if not path.exists():
            self.skipTest("watch.json not written yet")
        body = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(body["schema_version"], watch.SCHEMA)
        self.assertIn(body["status"], watch.STATUS_KO)
        for c in body["candidates"]:
            self.assertTrue(c["url"].startswith("http"))
            self.assertIn(c["status"], {"new", "update"})
            self.assertTrue(c["pending_update_draft"]["note_ko"])

    def test_sources_file_parses(self):
        cfg = watch.load_sources()
        ids = [s["id"] for s in cfg["sources"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("mofcom_gg", ids)


if __name__ == "__main__":
    unittest.main()
