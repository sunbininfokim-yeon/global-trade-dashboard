"""Offline: the two CISA chart payloads as the endpoints answered on 2026-12-11."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

PRICE = {"thisYear": [91.19, 90.58, 92.3, 93.7, 94.39, 92.57, 91.07, 92.1, 92.16, 90.77, 89.84], "thisY": 2026, "yearMin": 80,
         "lastYear": [96.17, 95.79, 94.86, 93.16, 90.8, 89.51, 95.87, 94.02, 93.63, 92.34, 91.95, 91.87], "yearMax": 100, "lastY": 2025}
CRUDE = {"thisYear": [218.66, 223.08, 226.93, 229.25, 223.53, 227.25, 208.98, 204.05, 205.59, 199.42], "thisY": 2026, "yearMin": 180,
         "lastYear": [225.71, 232.82, 238.18, 235.81, 232.07, 228.31, 215.48, 211.96, 209.53, 205.46, 203.6, 188.12], "yearMax": 240, "lastY": 2025}


class SeriesTests(unittest.TestCase):
    def test_price_index(self):
        s = build.series(PRICE)
        self.assertEqual(len(s["points"]), 23)
        self.assertEqual(s["latest"], {"month": "2026-11", "value": 89.84, "yoy_pct": round((89.84 / 91.95 - 1) * 100, 2)})
        self.assertEqual(s["points"][0], {"month": "2025-01", "value": 96.17})

    def test_crude_yoy(self):
        s = build.series(CRUDE)
        self.assertEqual(s["latest"]["month"], "2026-10")
        self.assertAlmostEqual(s["latest"]["yoy_pct"], -2.94, places=2)

    def test_bad_payload(self):
        with self.assertRaises(ValueError):
            build.series({"thisYear": [], "thisY": 2026, "lastYear": [], "lastY": 2025})


LIST = ("<li><a href='content.html?articleId=2b8c6c8b9db4fdaa068964290fffb68aee0f896b3f12c873b37cae3405949e11&columnId=17b6a9a214c94ccc28e56d4d1a2dbb5acef3e73da431ddc0a849a4dcfc487d04' target='_blank' title='2026年12月第1周主要市场价格'>2026年12月第1周主要市场价格</a><span>2026-12-04</span></li>"
        "<li><a href='content.html?articleId=76cb5039b709c0e6468babc7e392c5426e08d68a12f824eadc7ecf261ef3bc74&columnId=17b6a9a214c94ccc28e56d4d1a2dbb5acef3e73da431ddc0a849a4dcfc487d04' target='_blank' title='2026年12月份本周（2026年11月30日-12月4日）国内市场八个品种价格及指数'>2026年12月份本周…</a><span>2026-12-04</span></li>"
        "<li><a href='content.html?articleId=72de59d520833832c9cc3f6230b1c678549aa861a9ff6b3ce9106a112905217f&columnId=17b6a9a214c94ccc28e56d4d1a2dbb5acef3e73da431ddc0a849a4dcfc487d04' target='_blank' title='2026年11月第4周主要市场价格'>2026年11月第4周主要市场价格</a><span>2026-11-27</span></li>")
ARTICLE = ('<div class=\'article_main\' align=\'center\'><p style="text-align: center;"><img src="https://www.chinaisa.org.cn/gxportalFile/image/2026/12/04/1796347980283036368.png" title="1796347980283036368.png" alt="image.png"/></p></div>')


class WeeklyPriceTests(unittest.TestCase):
    def test_newest_of_each_kind(self):
        items = build.price_items(LIST)
        self.assertEqual([(i["kind"], i["date"]) for i in items], [("main_markets", "2026-12-04"), ("eight_items", "2026-12-04")])
        self.assertTrue(items[1]["article_url"].endswith("columnId=17b6a9a214c94ccc28e56d4d1a2dbb5acef3e73da431ddc0a849a4dcfc487d04"))

    def test_image(self):
        self.assertEqual(build.image_of(ARTICLE), "https://www.chinaisa.org.cn/gxportalFile/image/2026/12/04/1796347980283036368.png")
        self.assertIsNone(build.image_of("<p>no table</p>"))


if __name__ == "__main__":
    unittest.main()
