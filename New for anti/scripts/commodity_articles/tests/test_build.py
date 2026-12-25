import importlib.util
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import classify as C  # noqa: E402

spec = importlib.util.spec_from_file_location("commodity_articles_build", Path(__file__).resolve().parents[1] / "build.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


def site(name, iso, goods):
    return {"id": f"{iso}:{name}", "name": name, "country_iso3": iso, "commodities": goods}


SITES = [site("Los Bronces", "CHL", ["copper"]), site("Flood Oil and Gas Field (Alberta, Canada)", "CAN", ["gas"]), site("Jordan Coal Mine", "USA", ["coal"]),
         site("Timah Nickel", "IDN", ["nickel"]), site("Cote", "CAN", ["gold"]), site("Nickel West", "AUS", ["nickel"])]


def found(title, countries, goods):
    table = B.name_table(SITES, {("jordan",)})
    return [f["name"] for f in B.facilities_in(title, countries, goods, table, 5)]


class Link(unittest.TestCase):
    def test_name_country_and_commodity_must_all_fit(self):
        self.assertEqual(found("Chile orders suspension of Los Bronces copper mine", ["CHL"], ["copper"]), ["Los Bronces"])
        self.assertEqual(found("Los Bronces copper mine", ["PER"], ["copper"]), [])
        self.assertEqual(found("PT Timah posts record profits", ["IDN"], ["tin"]), [])

    def test_everyday_words_and_places_are_not_facilities(self):
        self.assertEqual(found("European gas slides on LNG flood and milder weather", [], ["gas"]), [])
        self.assertEqual(found("Jordan coal imports rise", ["USA"], ["thermal_coal"]), [])
        self.assertEqual(found("West nickel output", ["AUS"], ["nickel"]), [])

    def test_accents_fold_and_a_lone_name_needs_a_mining_word_beside_it(self):
        self.assertEqual(found("Iamgold nearly doubles Côté gold reserves", [], ["gold"]), ["Cote"])
        self.assertEqual(found("Côté speaks at summit", [], ["gold"]), [])


class Pool(unittest.TestCase):
    def test_same_address_is_stored_once_and_keeps_both_facts(self):
        news = B.article("news", "n", "2026-12-19", "Mine halted", None, "https://x.org/a", "X", ["copper"], ["USA"])
        signal = B.article("news", "s", "2026-12-19", "Mine halted", None, "https://x.org/a", "X", ["copper"], ["CHL"], supply_effect="decrease", measure_ids=["m"])
        rows = B.merge([news, signal])
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["countries"], rows[0]["supply_effect"], rows[0]["measure_ids"]), (["USA", "CHL"], "decrease", ["m"]))

    def test_two_steps_recorded_on_one_page_stay_apart(self):
        steps = [B.article("measure", f"m{d}", d, f"step {d}", None, "https://x.org/a", "M", ["copper"], ["CHL"]) for d in ("2026-12-01", "2026-12-09")]
        self.assertEqual(len(B.merge(steps)), 2)

    def test_real_pool_has_no_repeat_and_no_export_notice(self):
        import json
        doc = B.build(answer=lambda items: {})
        reports = json.loads((B.DATA / "commodity_reports_v1.json").read_text(encoding="utf-8"))
        board = {i for ids in reports["boards"].values() for i in ids}
        self.assertTrue(doc["items"])
        self.assertFalse(board & {r["id"] for r in doc["items"]})
        urls = [r["url"] for r in doc["items"] if r["kind"] != "measure"]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertFalse(any("names" in r for r in doc["items"]))


class Sort(unittest.TestCase):
    def row(self, title, **more):
        return {"id": title, "kind": "news", "title": title, **more}

    def test_only_unclear_headlines_are_asked_and_answers_are_carried(self):
        asked = []

        def answer(items):
            asked.append([i["key"] for i in items])
            return {i["key"]: ("issue", "tighter") for i in items}
        rows = lambda: [self.row("Oil Outlook"), self.row("Mine strike"), self.row("Halt", supply_effect="decrease")]
        first = C.sort_articles(rows(), (), answer)
        self.assertEqual([(r["type"], r["type_by"]) for r in first], [("outlook", "rule"), ("issue", "gemini"), ("issue", "measure")])
        self.assertEqual(first[1]["impact"], "tighter")
        again = C.sort_articles(rows(), first, answer)
        self.assertEqual(again, first)
        self.assertEqual(asked, [["Mine strike"], []])

    def test_without_an_answer_the_guess_stands_and_says_so(self):
        row = C.sort_articles([self.row("Mine strike", source="x")], (), lambda items: {})[0]
        self.assertEqual((row["type"], row["type_by"]), ("issue", "guess"))
        self.assertNotIn("source", row)

    def test_a_failing_or_odd_reply_is_never_an_error(self):
        def broken(*_):
            raise OSError("down")
        quiet = lambda *_: None
        self.assertEqual(C.ask([{"key": "a", "title": "t"}], "k", broken, quiet), {})
        reply = lambda *_: {"candidates": [{"content": {"parts": [{"text": '[{"key":"a","type":"nonsense"},{"key":"zz","type":"issue"},{"key":"b","type":"price"}]'}]}}]}
        self.assertEqual(C.ask([{"key": "a", "title": "t"}, {"key": "b", "title": "t"}], "k", reply, quiet), {"b": ("price", "unclear")})


if __name__ == "__main__":
    unittest.main()
