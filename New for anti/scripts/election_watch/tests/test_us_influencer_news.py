import json
import unittest
from datetime import datetime, timedelta, timezone

import refresh_us_influencer_news as mod

NOW = datetime(2026, 12, 26, 13, 0, tzinfo=timezone.utc)
CONFIG = json.loads(mod.CONFIG.read_text(encoding="utf-8"))


def row(title, url="https://www.thenation.com/a", **extra):
    return {"date": "2026-12-26T12:03:04.000Z", "url": url, "title": title, "lang": "en", "desc": "secret body", "image": "https://x/y.jpg", **extra}


def lines(*rows):
    return "\n".join(json.dumps(r) for r in rows).encode()


class InfluencerNewsTest(unittest.TestCase):
    def setUp(self):
        self.matcher = mod.Matcher(CONFIG)

    def pick(self, *args, **kwargs):
        return mod.article(row(*args, **kwargs), self.matcher, NOW)

    def test_only_title_outlet_and_link_are_kept(self):
        item = self.pick("Cenk Uygur backs Ro Khanna &amp; others")
        self.assertEqual(item["title"], "Cenk Uygur backs Ro Khanna & others")
        self.assertEqual((item["publisher"], item["camps"], item["voices"]), ("The Nation", ["left"], ["Cenk Uygur"]))
        self.assertNotIn("secret body", json.dumps(item))
        self.assertNotIn("image", item)
        self.assertEqual(self.pick("Hasan Piker and AOC - The Nation")["title"], "Hasan Piker and AOC")

    def test_surnames_need_political_context(self):
        self.assertEqual(self.pick("Loomer tells Vance to switch parties")["voices"], ["Laura Loomer"])
        self.assertIsNone(self.pick("Fuentes scores twice in league win"))
        self.assertIsNone(self.pick("Loomers and weavers meet in Vermont"))
        self.assertIsNone(self.pick("A crystal ball for 2028 Democrats"))

    def test_unknown_outlets_old_rows_and_unsafe_links_are_dropped(self):
        self.assertIsNone(self.pick("Hasan Piker on 2028", "https://example.org/a"))
        self.assertIsNone(self.pick("Hasan Piker on 2028", "https://notcnn.com/a"))
        self.assertIsNone(self.pick("Hasan Piker on 2028", "javascript:alert(1)"))
        self.assertIsNone(self.pick("Hasan Piker on 2028", date="2026-01-28T11:01:11.000Z"))
        self.assertEqual(self.pick("Hasan Piker on 2028", "https://edition.cnn.com/a")["publisher"], "CNN")

    def test_failed_minute_is_retried_next_time_and_missing_is_normal(self):
        bad = NOW - timedelta(hours=2)

        def reader(minute):
            if minute == bad:
                raise OSError("reset")
            return lines(row("Tucker Carlson and Vance")) if minute.minute == 1 else None

        first = mod.refresh(CONFIG, {}, NOW, reader=reader, days=0.25)
        self.assertEqual((first["stats"]["failed"], len(first["items"])), (1, 1))
        self.assertEqual(datetime.fromisoformat(first["through"]), bad)
        seen = []

        def again(minute):
            seen.append(minute)
            return lines(row("Tucker Carlson and Vance"), row("Hasan Piker on AOC"))

        second = mod.refresh(CONFIG, first, NOW + timedelta(hours=1), reader=again)
        self.assertIn(bad, seen)
        self.assertEqual(min(seen), bad - mod.OVERLAP)
        self.assertEqual(len(second["items"]), 2)

    def test_total_outage_keeps_the_previous_snapshot(self):
        with self.assertRaises(RuntimeError):
            mod.refresh(CONFIG, {}, NOW, reader=lambda minute: None, days=0.1)


if __name__ == "__main__":
    unittest.main()
