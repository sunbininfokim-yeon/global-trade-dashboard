"""feed_probe: one site's targets run one after another; page text is readable."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import feed_probe  # noqa: E402


class FeedProbeTest(unittest.TestCase):
    def test_site_groups_subdomains(self):
        self.assertEqual(feed_probe.site_of("https://aqygzj.mofcom.gov.cn/"), "mofcom.gov.cn")
        self.assertEqual(feed_probe.site_of("https://www.mofcom.gov.cn/zcfb/"), "mofcom.gov.cn")
        self.assertEqual(feed_probe.site_of("https://www.bis.gov/press"), "bis.gov")
        self.assertNotEqual(feed_probe.site_of("https://gss.mof.gov.cn/"), feed_probe.site_of("https://www.mofcom.gov.cn/"))

    def test_visible_text_skips_navigation(self):
        html = "<nav>首页 政策发布</nav><script>var x=1</script><p>商务部公告2026年第59号 经批准，自2026年11月28日起</p>"
        self.assertEqual(feed_probe.visible_text(html, 12, r"商务部公告"), "商务部公告2026年第5")
        self.assertNotIn("var x", feed_probe.visible_text(html, 200))


if __name__ == "__main__":
    unittest.main()
