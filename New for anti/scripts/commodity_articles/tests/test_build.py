import importlib.util
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import budget  # noqa: E402
import classify as C  # noqa: E402
import events as E  # noqa: E402

spec = importlib.util.spec_from_file_location("commodity_articles_build", Path(__file__).resolve().parents[1] / "build.py")
B = importlib.util.module_from_spec(spec)
spec.loader.exec_module(B)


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
        doc, _ = B.build(answer=lambda items: {}, detail=lambda prompt: None)
        reports = json.loads((B.DATA / "commodity_reports_v1.json").read_text(encoding="utf-8"))
        board = {i for ids in reports["boards"].values() for i in ids}
        self.assertTrue(doc["items"])
        self.assertFalse(board & {r["id"] for r in doc["items"]})
        urls = [r["url"] for r in doc["items"] if r["kind"] not in ("measure", "control")]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertFalse(any(k in r for r in doc["items"] for k in ("source", "action")))
        self.assertTrue(any(r.get("facilities") for r in doc["items"]))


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
        self.assertEqual(C.ask([{"key": "a", "title": "t"}], api_key="k", post=broken, report=quiet), {})
        reply = lambda *_: {"candidates": [{"content": {"parts": [{"text": '[{"n":0,"type":"nonsense"},{"n":9,"type":"issue"},{"n":1,"type":"price"}]'}]}}]}
        self.assertEqual(C.ask([{"key": "a", "title": "t"}, {"key": "b", "title": "t"}], api_key="k", post=reply, report=quiet), {"b": ("price", "unclear")})


class Events(unittest.TestCase):
    TODAY = "2026-12-24"

    def row(self, id_, title, goods=("lithium",), countries=("ZWE",), date="2026-12-20", **more):
        return {"id": id_, "kind": "news", "title": title, "date": date, "commodities": list(goods), "countries": list(countries), "type": "issue", "type_by": "gemini", **more}

    def group(self, rows, answers, same=(), previous=None):
        """answers: title -> fields that differ from the usual reply. same: names the second question puts together."""
        base = dict(flows=True, country="ZWE", cause="trade", move="export_curb", stage="considered", size="", name_ko="리튬 수출 금지")
        items = lambda prompt: json.loads(prompt[prompt.rindex("\n[") + 1:])

        def ask(prompt):
            return [{**base, "n": i["n"], **answers[i["title"]]} for i in items(prompt)]

        def merge(prompt):
            return [{"same": [i["n"] for i in items(prompt) if i["name"] in same], "name_ko": "합친 이름"}]
        return E.group(rows, [], previous, today=self.TODAY, ask=ask, merge=merge)

    def test_same_event_gathers_and_the_newest_stage_wins(self):
        rows = [self.row("a", "Ban on 5 firms", date="2026-12-10"), self.row("b", "Ban weighed", date="2026-12-22")]
        found = self.group(rows, {"Ban on 5 firms": dict(stage="announced", size="5 firms"), "Ban weighed": {}})
        self.assertEqual([(e["name_ko"], e["count"], e["stage"], e["size"]) for e in found], [("리튬 수출 금지", 2, "considered", "5 firms")])

    def test_the_second_question_merges_only_within_country_and_commodity(self):
        rows = [self.row("a", "x"), self.row("b", "y"), self.row("c", "z", countries=("CHL",))]
        found = self.group(rows, {"x": dict(name_ko="가"), "y": dict(name_ko="나"), "z": dict(name_ko="다", country="CHL")}, same=("가", "나", "다"))
        self.assertEqual({e["name_ko"]: e["count"] for e in found}, {"합친 이름": 2, "다": 1})
        self.assertEqual(rows[0]["event"], rows[1]["event"])

    def test_direction_follows_from_the_measure(self):
        self.assertEqual([(x["where"], x["dir"]) for x in E.effects_of("export_curb", "ZWE")], [("ZWE", "up"), ("WLD", "down")])
        self.assertEqual([(x["where"], x["dir"]) for x in E.effects_of("import_curb", "BRA")], [("BRA", "down")])
        self.assertEqual(E.effects_of("none", "BRA"), [])

    def test_unrelated_news_leaves_the_list_and_only_real_sizes_stay(self):
        rows = [self.row("a", "Rescue goes on"), self.row("b", "Mine cuts output")]
        found = self.group(rows, {"Rescue goes on": dict(flows=False), "Mine cuts output": dict(size="40%")})
        self.assertEqual((rows[0]["type"], "event" in rows[0]), ("other", False))
        self.assertNotIn("size", found[0])
        kept = lambda s: E.clean({"size": s}, f"x {s} y").get("size")
        self.assertEqual([kept(s) for s in ("250 Juta Ton", "70%", "45 producers", "2027", "January 1st", "33", "$1 billion")], ["250 Juta Ton", "70%", "45 producers", None, None, None, None])

    def test_answers_are_carried_not_asked_again(self):
        fresh = lambda: [self.row("a", "x"), self.row("b", "Rescue")]
        rows, again = fresh(), fresh()
        first = self.group(rows, {"x": {}, "Rescue": dict(flows=False)})
        second = self.group(again, {}, previous={"events": first, "items": rows})
        self.assertEqual((again[0]["event"], again[1]["type"], second), (rows[0]["event"], "other", first))

    def test_a_short_queue_can_wait(self):
        E.group([self.row("a", "x")], [], today=self.TODAY, ask=lambda prompt: self.fail("asked"), patient=True)

    def test_curated_measures_are_events_without_asking(self):
        m = {"id": "chl-x", "name_ko": "광산 정지", "commodities": ["copper"], "iso3": "CHL", "kind": "government_measure", "lever": "suspension", "scope": "site", "supply_effect": "decrease"}
        rows = [self.row("a", "t", goods=("copper",), countries=("CHL",), measure_ids=["chl-x"], action="issued", type_by="measure")]
        found = E.group(rows, [m], today=self.TODAY, ask=lambda prompt: self.fail("asked"))
        self.assertEqual((found[0]["id"], found[0]["cause"], found[0]["stage"], found[0]["effects"][0]["dir"]), ("m:chl-x", "disruption", "in_force", "down"))

    def test_an_export_control_is_an_event_and_news_joins_it(self):
        labels = {"lithium": "리튬"}
        base = dict(country_ko="짐바브웨", iso="ZWE", measure_type="ban", measure_ko="본문", url="https://x.org/c", source="정부", verified_at="2026-12-20", basis="official")
        controls = B.controls_in([{"controls": [dict(base, id="zwe-li", commodities=["lithium"], level="restricted", effective_from="2029-01-01"),
                                                dict(base, id="zwe-tea", commodities=["tea"], level="prohibited", effective_from="2020-01-01")]}], labels)
        self.assertEqual([(c["name_ko"], c["date"]) for c in controls], [("짐바브웨 리튬 수출 금지", "2026-12-20")])
        rows = B.collect({"items": []}, {"signals": [], "measures": []}, controls=controls) + [self.row("a", "Ban may slip")]
        C.sort_articles(rows, (), lambda items: {})
        ask = lambda prompt: [dict(n=0, flows=True, country="ZWE", cause="trade", move="export_curb", stage="considered", size="", name_ko="정광 금지 연기")]
        found = E.group(rows, [], today=self.TODAY, ask=ask, merge=lambda prompt: [{"same": [0, 1], "name_ko": "다른 이름"}], controls=controls)
        self.assertEqual([(e["id"], e["name_ko"], e["count"], e["stage"], e["effects"][1]["dir"]) for e in found], [("x:zwe-li", "짐바브웨 리튬 수출 금지", 2, "in_force", "down")])
        self.assertEqual(found[0]["told"], "considered")

    def test_a_sweep_compares_events_that_missed_each_other(self):
        rows = [self.row("a", "x"), self.row("b", "y")]
        first = E.group(rows, [], today=self.TODAY, merge=lambda prompt: [], ask=lambda prompt: [
            dict(n=n, flows=True, country="ZWE", cause="trade", move="export_curb", stage="in_force", size="", name_ko=f"금지 {n}") for n in (0, 1)])
        self.assertEqual(len(first), 2)
        carried = dict(previous={"events": first, "items": rows}, today=self.TODAY, ask=lambda prompt: self.fail("asked"))
        again = lambda: [self.row("a", "x"), self.row("b", "y")]
        E.group(again(), [], merge=lambda prompt: self.fail("asked"), **carried)
        swept = E.group(again(), [], merge=lambda prompt: [{"same": [0, 1], "name_ko": "금지"}], sweep=True, **carried)
        self.assertEqual([e["count"] for e in swept], [2])

    def test_an_issue_the_trade_watches_ranks_its_event_higher(self):
        rows = [self.row("a", "x"), self.row("b", "y", topic="zwe-lithium")]
        found = E.group(rows, [], today=self.TODAY, merge=lambda prompt: [], ask=lambda prompt: [
            dict(n=n, flows=True, country="ZWE", cause="trade", move="export_curb", stage="in_force", size="", name_ko=f"금지 {n}") for n in (0, 1)])
        self.assertEqual([(e.get("topic"), e["score"] - found[1]["score"]) for e in found], [("zwe-lithium", 1), (None, 0)])

    def test_every_curated_control_has_a_home(self):
        config = Path(B.__file__).parents[1] / "commodity_reports" / "config" / "commodities.json"
        labels = {k: v["label_ko"] for k, v in json.loads(config.read_text(encoding="utf-8"))["commodities"].items()}
        modules = [json.loads((B.DATA / "export_controls" / f"{n}.json").read_text(encoding="utf-8")) for n in ("agri", "energy", "minerals")]
        self.assertEqual({c["id"] for m in modules for c in m["controls"]} - {c["id"] for c in B.controls_in(modules, labels)}, set())

    def test_a_russian_surcharge_is_a_supply_issue(self):
        for title in ("ФАС установила надбавку 4% к грузовым железнодорожным тарифам", "ФАС призвала нарастить биржевые продажи удобрений в 2027 году",
                      'Минюст зарегистрировал приказ ФАС об индексации тарифов "Транснефти" на 5,1%'):
            self.assertEqual(C.by_rule(title)[0], "issue", title)
        self.assertEqual(C.by_rule("ФАС оштрафовала банк за рекламу")[0], "other")

    def test_the_monthly_limit_stops_the_calls(self):
        purse = budget.Budget({"2026-12": {"in": 0, "out": 10 ** 6, "calls": 9}}, "2026-12")
        self.assertFalse(purse.open)
        post = lambda *_: self.fail("called over the limit")
        self.assertEqual(C.ask([{"key": "a", "title": "t"}], purse, api_key="k", post=post, report=lambda *_: None), {})
        self.assertTrue(budget.Budget(purse.ledger, "2027-01").open)


if __name__ == "__main__":
    unittest.main()
