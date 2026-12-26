import json
import unittest
from datetime import date

from us_exec import korean, officials, text, truth, voices
import voices as run

FEED = b"""<rss><channel><item><title>Trade chief Greer speaks with 'Squawk Box' - CNBC</title><link>https://news.google.com/rss/articles/a</link>
<pubDate>Thu, 12 Nov 2026 13:00:00 GMT</pubDate><source url="https://www.cnbc.com">CNBC</source></item></channel></rss>"""


class Interviews(unittest.TestCase):
    def kind(self, title, name="Jamieson Greer"):
        return voices.interview_kind(title, name)

    def test_feed_drops_the_outlet_from_the_title(self):
        row = voices.parse_feed(FEED)[0]
        self.assertEqual((row["title"], row["outlet"], row["date"]), ("Trade chief Greer speaks with 'Squawk Box'", "CNBC", "2026-11-12"))

    def test_interviews_and_press_conferences(self):
        self.assertEqual(self.kind("Trump trade chief Greer speaks with 'Squawk Box' as tariff threats rise"), "interview")
        self.assertEqual(self.kind("Watch CNBC's full interview with Energy Secretary Chris Wright", "Chris Wright"), "interview")
        self.assertEqual(self.kind('Transcript: Attorney General Todd Blanche on "Face the Nation with Margaret Brennan"', "Todd Blanche"), "interview")
        self.assertEqual(self.kind("Secretary of State Marco Rubio Remarks to the Press", "Marco Rubio"), "press")

    def test_not_an_interview(self):
        self.assertIsNone(self.kind("Greer says Trump tariffs refunds should go to workers"))
        self.assertIsNone(self.kind("Senate Wants Bessent, Greer to Testify Next"))
        self.assertIsNone(self.kind("Lutnick calls on Financial Times to retract Samsung stake story", "Howard Lutnick"))
        self.assertIsNone(self.kind("Under-fire DHS boss Markwayne Mullin sidelined by White House after disastrous TV interviews", "Markwayne Mullin"))

    def test_someone_else_with_the_surname(self):
        self.assertIsNone(self.kind("Judy Greer interview: Being a stepmom helped her"))
        self.assertIsNone(self.kind("Q&A: Greer Stothers, author"))


class Posts(unittest.TestCase):
    def test_the_number_carries_the_time(self):
        self.assertEqual(voices.posted_at("20" + "0" * 17).year, 2025)

    def test_only_our_accounts(self):
        text = 'see https:\\/\\/x.com\\/secrollins\\/status\\/2135746933436158398 and https://x.com/other/status/2135746933436158399'
        self.assertEqual(voices.statuses(text, ["SecRollins"]), {"2135746933436158398": "SecRollins"})

    def test_oembed_text(self):
        row = voices.read_oembed({"author_name": "Secretary Brooke Rollins", "author_url": "https://x.com/SecRollins",
                                  "html": '<blockquote><p lang="en">Cotton &amp; corn<br>today <a href="https://t.co/ab">https://t.co/ab</a></p>&mdash; x</blockquote>'})
        self.assertEqual((row["handle"], row["text"]), ("SecRollins", "Cotton & corn\ntoday"))

    def test_grok_supplies_addresses_only(self):
        sent = {}

        def post(url, **kw):
            sent.update(json.loads(kw["data"]), auth=kw["headers"]["Authorization"])
            return json.dumps({"output": [{"content": [{"text": "He said X. https://x.com/SecRollins/status/2135746933436158398 https://x.com/SecRollins/status/1135746933436158398"}]}]}).encode()

        found = voices.ask_grok(["SecRollins"], date(2026, 12, 20), date(2026, 12, 26), "k", post=post)
        self.assertEqual(found, {"2135746933436158398": "SecRollins"})  # the invented old number falls outside the period
        self.assertEqual(sent["tools"][0]["allowed_x_handles"], ["SecRollins"])
        self.assertEqual(sent["auth"], "Bearer k")


class Roster(unittest.TestCase):
    CONFIG = {"officials": [{"dept": "treasury", "rank": "secretary", "office": "재무장관", "office_en": "x", "name": "Scott Bessent", "x": "SecScottBessent"},
                            {"dept": "interior", "rank": "bureau", "office": "지질조사국장", "office_en": "x", "name": "Ned Mamula"}]}
    PLUM = officials.read_plum("Agency,Position Title,Position Status,First Name,Last Name,Begin Date,Vacate Date\nDOI,DIRECTOR,Historical,NED,MAMULA,10/14/2025,05/01/2026\n")

    def test_new_secretary_loses_the_old_account(self):
        cabinet = {"us_cabinet": {"offices": [{"office_id": "cabinet:treasury", "name": "Jane Doe", "source_url": "https://home.treasury.gov/"}]}}
        person = officials.roster(self.CONFIG, self.PLUM, cabinet)[0]
        self.assertEqual((person["name"], person.get("x"), person["changed"]), ("Jane Doe", None, True))

    def test_departure_is_noticed(self):
        person = officials.roster(self.CONFIG, self.PLUM, {})[1]
        self.assertIsNone(person["basis"])
        self.assertEqual(person["left"], "2026-05-01")

    def test_names_compare_across_sources(self):
        self.assertEqual(officials.plain("Robert F. Kennedy Jr."), officials.plain("ROBERT KENNEDY"))

    def test_config_is_complete(self):
        rows = json.loads(officials.CONFIG.read_text("utf-8"))["officials"]
        self.assertEqual(len({r["dept"] for r in rows}), 17)
        self.assertTrue(all(sum(r["dept"] == d and r["rank"] == "secretary" for r in rows) for d in {r["dept"] for r in rows}))
        handles = [r["x"].lower() for r in rows if r.get("x")]
        self.assertEqual(len(handles), len(set(handles)))


class Congress(unittest.TestCase):
    def test_testimony_is_its_own_kind(self):
        self.assertEqual(voices.interview_kind("Bessent testifies before Senate Finance Committee", "Scott Bessent"), "testimony")
        self.assertEqual(voices.interview_kind("Treasury Secretary Bessent House Financial Services Committee hearing", "Scott Bessent"), "testimony")
        self.assertIsNone(voices.interview_kind("Bessent to testify next week", "Scott Bessent"))

    def test_reports_for_congress(self):
        row = lambda title, origin="list", kind="other": text.to_congress({"title": title, "origin": origin, "type": kind})  # noqa: E731
        self.assertTrue(row("CFIUS Annual Report to Congress, Calendar Year 2025"))
        self.assertTrue(row("National Strategy", "cmr"))
        self.assertFalse(row("Multimodal Freight Office: DOT Should Report to Congress on Progress", "gao", "oversight"))
        self.assertFalse(row("Treasury Bulletin"))


class Lists(unittest.TestCase):
    RAW = """{|
|-
| rowspan="2" | Attorney General
| [[Todd Blanche]]
| August 10, 2026<br />{{small|(Confirmed August 8, 2026, 50-49)}}
|
|-
| Deputy Attorney General
| [[Todd Blanche]]
| March 6, 2025
| August 10, 2026
|-
| Civil Rights
| [[File:Harmeet Dhillon 2025.jpg|75px]]<br />[[Harmeet Dhillon]]
| April 7, 2025
| November 5, 2026
|-
| Financial Markets
| George Hunter McMaster II
| TBD<br />{{small|(Confirmed* August 7, 2026, 51-47)}}
|
|}
"""

    def test_terms(self):
        self.assertIn(None, officials.terms(self.RAW, "Todd Blanche"))
        self.assertEqual(officials.terms(self.RAW, "Harmeet Dhillon"), ["2026-11-05"])
        self.assertEqual(officials.terms(self.RAW, "George Hunter McMaster II"), [None])
        self.assertEqual(officials.terms(self.RAW, "Kash Patel"), [])

    def test_someone_who_left_is_marked_even_when_plum_still_lists_them(self):
        plum = officials.read_plum("Agency,Position Title,Position Status,First Name,Last Name,Begin Date,Vacate Date\nDOJ,AAG,Filled,HARMEET,DHILLON,04/06/2025,\n")
        config = {"officials": [{"dept": "justice", "rank": "bureau", "office": "민권 차관보", "office_en": "x", "name": "Harmeet Dhillon"}]}
        person = officials.roster(config, plum, {}, {"justice": self.RAW})[0]
        self.assertEqual((person["basis"], person["left"]), (None, "2026-11-05"))
        config["officials"][0].update(since="2026-12-01", source="https://www.justice.gov/crt")
        self.assertEqual(officials.roster(config, plum, {}, {"justice": self.RAW})[0]["basis"]["url"], "https://www.justice.gov/crt")


class Tasks(unittest.TestCase):
    PEOPLE = [{"id": "a", "name": "A Bee", "rank": "secretary", "x": "abee"}, {"id": "c", "name": "C Dee", "rank": "bureau"}, {"id": "e", "name": "E Eff", "rank": "bureau"}]

    def test_secretaries_alone_others_together_and_grok_replaces_account_searches(self):
        done = {f"b:a:{q[0]}": "x" for q in run.QUARTERS}
        state = {"checked": {"n:a": "2026-12-24T00:00:00", **done}}
        found = run.tasks(self.PEOPLE, state, date(2026, 12, 25), False)
        self.assertEqual([t[3] for t in found], [["x:abee"], ["n:c", "n:e"], ["b:c:2026-01-01", "b:e:2026-01-01"], ["n:a"]])
        self.assertTrue(found[3][2].endswith("when:3d"))
        self.assertNotIn("post", [t[0] for t in run.tasks(self.PEOPLE, state, date(2026, 12, 25), True)])

    def test_the_president_has_searches_of_his_own_and_leaves_room_for_others(self):
        boss = {"id": "donald-trump", "name": "Donald Trump", "rank": "president", "truth": "realDonaldTrump"}
        found = run.tasks([boss, *self.PEOPLE], {"checked": {}}, date(2026, 12, 25), True)
        marks = [t[3][0] for t in found if t[1] == ["donald-trump"]]
        self.assertTrue({"n:donald-trump", "i:donald-trump", "b:donald-trump:2026-01-01", "bi:donald-trump:2026-01-01"} <= set(marks))
        self.assertFalse(any("donald-trump" in t[1] and len(t[1]) > 1 for t in found))
        rows = [{"title": t, "outlet": o, "site": "", "date": "2026-12-01", "link": "l"} for t, o in
                [("Press Gaggle: Donald Trump Speaks to Reporters Before Marine One Departure", "Roll Call"), ("Trump press conference: 5 takeaways", "Vox"),
                 ("Full transcript: President Trump interview with NBC", "NBC News"), ("FULL INTERVIEW President Trump Youngstown", "YouTube"), ("Donald Trump Jr. interview on Newsmax", "Newsmax")]]
        self.assertEqual([r["outlet"] for r in voices.interviews(rows, boss)], ["Roll Call", "NBC News"])

    def test_truth_feed(self):
        def item(number, kind="original", said="&lt;p&gt;TARIFFS are &amp;amp; will be great!&lt;/p&gt;&lt;p&gt;Thank &lt;a&gt;&lt;span&gt;yo&lt;/span&gt;&lt;span&gt;u&lt;/span&gt;&lt;/a&gt;&lt;/p&gt;&lt;p&gt;View image&lt;/p&gt;"):
            return (f'<item><title>x</title><pubDate>Fri, 25 Dec 2026 00:07:33 +0000</pubDate><description>{said}</description><dc:creator>Donald J. Trump</dc:creator>'
                    f'<ts:originalId>{number}</ts:originalId><ts:originalUrl>https://truthsocial.com/@realDonaldTrump/{number}</ts:originalUrl><a:postType>{kind}</a:postType><a:removed>false</a:removed></item>')
        feed = ('<rss xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:ts="https://truthsocial.com/ns" xmlns:a="https://www.trumpstruth.org/rss-extensions"><channel>'
                + item(1) + item(2, "repost") + item(3, said="https://t.co/x").replace("<title>x</title>", "<title>Video post from December 24, 2026</title>") + "</channel></rss>")
        [row] = truth.parse(feed.encode())
        self.assertEqual((row["id"], row["text"], row["at"]), ("t1", "TARIFFS are & will be great!\nThank you", "2026-12-25T00:07:33+00:00"))

    def test_whole_translation(self):
        def post(model, body, key):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps([{"key": "1", "ko": "하나. 둘."}, {"key": "9", "ko": "x"}])}]}}]}
        self.assertEqual(korean.whole([{"key": "1", "text": "One. Two."}], key="k", post=post), {"done": {"1": "하나. 둘."}, "error": None})

    def test_judge_keeps_only_answered_items(self):
        def post(model, body, key):
            return {"candidates": [{"content": {"parts": [{"text": json.dumps([{"key": "1", "spoke": True}, {"key": "9", "spoke": True}])}]}}]}
        self.assertEqual(korean.judge([{"key": "1"}, {"key": "2"}], key="k", post=post), {"1": True})
        self.assertEqual(korean.judge([{"key": "1"}], key="", post=post), {})


if __name__ == "__main__":
    unittest.main()
