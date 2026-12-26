import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import x_news as run
from us_exec import voices, x_news

BESSENT = {"id": "scott-bessent", "name": "Scott Bessent", "rank": "secretary", "x": "SecScottBessent", "office_en": "Secretary of the Treasury", "office": "재무장관", "dept": "treasury"}


def report(key, title, outlet="Local Paper", day="2026-12-20", **more):
    return {"id": key, "person": "scott-bessent", "title": title, "outlet": outlet, "date": day, "url": "https://a.example/" + key, "tells": "says", **more}


class Evidence(unittest.TestCase):
    NUMBER = next(str(n << 22) for n in [int((__import__("datetime").datetime(2026, 12, 19, tzinfo=__import__("datetime").timezone.utc).timestamp() * 1000 - 1288834974657))])

    def page(self, text, link=""):
        return f"<html><nav><p>Bessent on X</p></nav><p>{text}</p>{link}</html>"

    def test_the_article_itself_must_say_who_wrote_it_on_x(self):
        found = lambda text: x_news.evidence(self.page(text), BESSENT, "2026-12-20")["said"]  # noqa: E731
        self.assertIn("in a post on X", found('Talks went well. "We are close," Bessent wrote in a post on X on Friday.'))
        self.assertIn("Bessent", found("Bessent defended the plan. He tweeted that it would work."))
        self.assertIsNone(found("Critics attacked the plan on X. Bessent did not reply."))
        self.assertIsNone(found("Bessent spoke at the G20 about X-ray machines."))

    def test_the_post_is_the_officials_own_and_recent(self):
        link = f'<a href="https://twitter.com/SecScottBessent/status/{self.NUMBER}?ref=1">x</a><a href="https://x.com/critic/status/{self.NUMBER[:-1]}1">y</a>'
        self.assertEqual(x_news.evidence(self.page("t", link), BESSENT, "2026-12-20")["posts"], [self.NUMBER])
        self.assertEqual(x_news.evidence(self.page("t", link), BESSENT, "2027-02-20")["posts"], [])

    def test_headlines_name_the_official_and_come_from_the_press(self):
        rows = [{"title": t, "outlet": "O", "site": s, "date": "2026-12-20", "link": "l"} for t, s in
                [("Bessent says on X that talks are close", "https://o.example"), ("Bessent post", "https://x.com"), ("Gold rises", "https://o.example")]]
        self.assertEqual([r["title"] for r in x_news.reports(rows, BESSENT)], ["Bessent says on X that talks are close"])


class Stories(unittest.TestCase):
    def test_one_post_or_one_subject_is_one_story(self):
        rows = [report("a", "Bessent: tariffs on coal are here", posts=["1"]), report("b", "Treasury chief's message rattles markets", posts=["1"]),
                report("c", "Coal levy defended by Bessent"), report("d", "Bessent praises Argentina"), report("e", "Senator hits back at Bessent")]
        answer = [{"key": k, "post": 0, "official": k != "e", "story": s} for k, s in [("a", "new1"), ("b", "new9"), ("c", "new1"), ("d", "new2"), ("e", "new1")]]
        answer[0]["post"] = answer[1]["post"] = 1
        x_news.group(rows, [], BESSENT, {"1": "Coal tariffs are here."}, lambda *_: answer)
        self.assertEqual([r.get("story") for r in rows], ["a", "a", "a", "d", None])
        late = [report("f", "Bessent coal tariff: what to know", day="2026-12-22"), report("g", "Bessent on coal again", day="2027-01-20")]
        x_news.group(late, rows, BESSENT, {}, lambda *_: [{"key": k, "post": 0, "official": True, "story": "a"} for k in "fg"])
        self.assertEqual([r["story"] for r in late], ["a", "g"])  # a month later it is news again

    def test_words_of_the_headline_catch_what_the_model_splits(self):
        rows = [report("a", "Bessent announces sanctions on Iranian oil network"), report("b", "Bessent: new sanctions hit Iranian oil network")]
        x_news.group(rows, [], BESSENT, {}, lambda *_: [{"key": "a", "post": 0, "official": True, "story": "new1"}, {"key": "b", "post": 0, "official": True, "story": "new2"}])
        self.assertEqual({r["story"] for r in rows}, {"a"})

    def test_without_an_answer_the_report_waits(self):
        rows = [report("a", "Bessent on X")]
        x_news.group(rows, [], BESSENT, {}, lambda *_: None)
        self.assertNotIn("ok", rows[0])

    def test_a_headline_about_something_else_never_represents_the_post(self):
        rows = [report("a", "Bessent faces calls to resign", "Reuters", tells="other"), report("b", "Bessent says truce is extended")]
        self.assertEqual([r["id"] for r in x_news.pick(rows, BESSENT)], ["b"])
        self.assertEqual(x_news.pick(rows[:1], BESSENT), [])

    def test_headlines_are_compared_with_the_post_story_by_story(self):
        rows = [report("a", "Bessent says truce is extended", post="1"), report("b", "Bessent was right at 16"), report("c", "Yuan jumps after truce")]
        for row in rows:
            del row["tells"]
        seen = []
        ask = lambda _p, items, _s: seen.extend(items) or [{"key": "k", "says": [1], "adds": [3]}]  # noqa: E731
        x_news.headlines({"k": rows}, {"scott-bessent": "Scott Bessent"}, {"1": "Truce extended to July."}, ask)
        self.assertEqual([r["tells"] for r in rows], ["says", "other", "adds"])
        self.assertEqual(seen[0]["post"], "Truce extended to July.")
        self.assertEqual(x_news.headlines({"k": rows}, {}, {}, ask), 0)

    def test_stories_with_the_same_shown_headline_are_joined(self):
        rows = [report("a", "Bessent blasts Buffett's shameless smear"), report("b", "Bessent blasts Buffett's 'shameless smear' over taxes"), report("c", "Bessent honors truckers")]
        found = x_news.join({r["id"]: [r] for r in rows}, {"scott-bessent": BESSENT})
        self.assertEqual({k: len(v) for k, v in found.items()}, {"a": 2, "c": 1})

    def test_one_report_is_shown_and_a_second_only_with_another_angle(self):
        rows = [report("a", "Bessent says coal tariff will boost mines", "Yahoo Finance", "2026-12-19"), report("b", "Bessent says coal tariff will boost miners", "Local Paper", "2026-12-19"),
                report("c", "Bessent says coal tariff to boost mines", "Reuters")]
        self.assertEqual([r["id"] for r in x_news.pick(rows, BESSENT)], ["c"])
        rows.append(report("d", "Steelmakers warn of higher costs after Treasury message", "Bloomberg", tells="adds"))
        self.assertEqual([r["id"] for r in x_news.pick(rows, BESSENT)], ["c", "d"])
        self.assertEqual(len(x_news.pick([dict(r, title="Bessent says coal tariff will boost mines") for r in rows], BESSENT)), 1)


class Tasks(unittest.TestCase):
    def test_longest_unchecked_first_and_only_people_with_an_account(self):
        people = [BESSENT, {**BESSENT, "id": "b", "name": "Chris Wright"}] + [{"id": f"d{i}", "name": f"Dep Uty{i}", "rank": "deputy", "x": f"u{i}"} for i in range(5)] + [{"id": "no", "name": "No X", "rank": "deputy"}, {"id": "t", "name": "Donald Trump", "rank": "president"}]
        found = run.tasks(people, {"scott-bessent": "2026-12-24T00:00:00+00:00"}, date(2026, 12, 26))
        self.assertEqual([len(g) for g, _ in found], [1, 4, 1, 1])
        self.assertEqual(found[-1][0][0]["id"], "scott-bessent")
        self.assertIn("when:4d", found[-1][1])
        self.assertFalse(any(p["id"] in ("no", "t") for g, _ in found for p in g))


if __name__ == "__main__":
    unittest.main()
