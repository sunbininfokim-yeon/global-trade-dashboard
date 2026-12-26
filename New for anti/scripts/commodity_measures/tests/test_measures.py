import copy
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measures as M  # noqa: E402

CATALOGUE = M.load_catalogue()
KNOWN = {c for d in CATALOGUE.values() for m in d["measures"] for c in m["commodities"]}
TODAY = dt.date(2026, 12, 23)
NAMES = {"USA": {"name": "United States", "name_ko": "미국"}, "CHL": {"name": "Chile", "name_ko": "칠레"},
         "CHN": {"name": "China", "name_ko": "중국"}, "IDN": {"name": "Indonesia", "name_ko": "인도네시아"}}


def report(title, countries=("CHL",), id_="x", date="2026-12-19", commodity="copper"):
    return {"id": id_, "title": {"original": title, "ko": None}, "commodities": [commodity], "countries": list(countries),
            "source_id": "s", "agency_ko": "a", "url": "https://example.org/a", "published_at": date + "T00:00:00+00:00", "publisher_type": "news"}


def run(items, previous=(), board=()):
    return M.signals({"items": items, "country_names": NAMES, "boards": {"export_controls": list(board)}}, CATALOGUE, previous, TODAY)


class Catalogue(unittest.TestCase):
    def errors(self, iso="CHN", **change):
        doc = copy.deepcopy(CATALOGUE[iso])
        doc["measures"][0].update(change)
        return "\n".join(M.check(doc, iso, KNOWN))

    def test_catalogue_is_valid(self):
        for iso, doc in CATALOGUE.items():
            self.assertEqual(M.check(doc, iso, KNOWN), [], iso)

    def test_press_report_cannot_confirm_a_measure(self):
        reported = [{"label": "a", "url": "https://example.org", "basis": "reported"}]
        unread = [{"label": "a", "url": "https://example.org", "basis": "official_unread"}]
        read = [{"label": "a", "url": "https://example.org", "basis": "official"}]
        for sources in (reported, unread):
            self.assertIn("confirmed status", self.errors(status="in_force", last_verified="2026-12-23", sources=sources))
            self.assertIn("effect_basis", self.errors(effect_basis="document", sources=sources))
        self.assertEqual(self.errors(status="in_force", last_verified="2026-12-23", sources=read), "")

    def test_bad_rows_fail(self):
        self.assertIn("grounds", self.errors(grounds=["unstated"]))
        self.assertIn("issuer", self.errors(issuers=[]))
        self.assertIn("unknown commodity", self.errors(commodities=["unobtainium"]))
        self.assertIn("event date", self.errors(events=[{"date": "2026-02-30", "action": "issued", "title_ko": "t", "url": "https://example.org", "basis": "reported"}]))
        self.assertIn("fields differ", self.errors(guess=1))


class Classify(unittest.TestCase):
    def test_grounds_lever_and_direction(self):
        for title, lever, ground, effect in (
            ("Chile orders suspension of copper mine over environmental damage", "suspension", "environment", "decrease"),
            ("India coal mine disaster prompts safety audits", "inspection", "safety", "unclear"),
            ("Government revokes 40 mining licences for illegal mining", "permit", "compliance", "decrease"),
            ("Ministry lifts suspension on cobalt mines", "suspension", "unstated", "increase"),
            ("山西煤矿安全事故后停产整顿 国家矿山安全监察局", "suspension", "safety", "decrease"),
            ("Government seizes nickel mine in forest area", "seizure", "environment", "decrease"),
        ):
            with self.subTest(title):
                got = M.classify(title, country="Chile")
                self.assertEqual((got["lever"], got["grounds"][0], got["supply_effect"]), (lever, ground, effect))

    def test_port_handling_bans_and_their_postponement(self):
        for title, effect in (
            ("Russia bans coal handling in Vladivostok port over dust pollution", "decrease"),
            ("Russia delays coal transshipment ban to 2028 at Vladivostok, 2030 at Nakhodka", "deferred"),
            ("Russia postpones ban on coal handling at Vladivostok, Nakhodka ports", "deferred"),
            ("Запрет на перевалку угля в городах Приморья отложен до 2028–2030 годов", "deferred"),
            ("Власти Приморья запретили перевалку угля из-за угольной пыли", "decrease"),
        ):
            with self.subTest(title):
                got = M.classify(title, (), "Russia")
                self.assertEqual((got["lever"], got["supply_effect"]), ("port_handling", effect))
                linked = M.classify(title, CATALOGUE["RUS"]["measures"], "Russia")
                self.assertEqual(linked["measure_ids"], ["rus-primorye-port-coal-handling"])

    def test_port_news_that_is_not_a_limit(self):
        for title in ("Vladivostok port coal handling rises 5%", "Storm delays coal loading at Newcastle port", "Russia coal exports via Nakhodka fall",
                      "Miner delays mine expansion to 2028"):
            with self.subTest(title):
                self.assertIsNone(M.classify(title, CATALOGUE["RUS"]["measures"], "Russia"))

    def test_dam_breach_is_not_a_contract_breach(self):
        self.assertEqual(M.classify("Government orders suspension of mine after dam breach pollution")["grounds"], ["environment"])
        self.assertEqual(M.classify("Government revokes bauxite licence over breach of refinery commitments")["grounds"], ["contract"])

    def test_farming_limits(self):
        for title, country, ground in (("Sindh government announces ban on rice cultivation amid water shortage", "Pakistan", "water"),
                                       ("Government tightens crop burning restrictions to cut pollution", "Thailand", "environment")):
            with self.subTest(title):
                got = M.classify(title, (), country)
                self.assertEqual((got["lever"], got["grounds"][0], got["supply_effect"]), ("farming_limit", ground, "decrease"))
        self.assertIsNone(M.classify("Rain delays rice planting in Punjab", (), "India"))
        self.assertIsNone(M.classify("Farmers limit corn planting as prices fall", (), "United States"))

    def test_not_an_output_step(self):
        for title in ("Government suspends coal export permits", "Brazil weighs rare earth export curbs", "Trading halt lifts copper shares",
                      "Copper prices rise after strike", "Smelter halts output as costs climb", "Draft Environmental Impact Statement for uranium project",
                      "Tunggu RKAB 2027, Penambang Batu Bara Minta Transparansi Kuota", "EU revises steel tariff quota"):
            with self.subTest(title):
                self.assertIsNone(M.classify(title, CATALOGUE["IDN"]["measures"], "Chile"))


class Signals(unittest.TestCase):
    def test_company_name_is_not_a_country(self):
        rows = run([report("Chile orders suspension of Anglo American's Los Bronces copper mine", ("USA", "CHL"))])
        self.assertEqual([(r["iso3"], r["measure_ids"]) for r in rows], [("CHL", ["chl-los-bronces-suspension"])])
        self.assertEqual(run([report("Regulator orders suspension of copper mine", ("USA", "CHL"))]), [])

    def test_export_board_items_are_left_out(self):
        self.assertEqual(run([report("Chile orders suspension of copper mine")], board=["x"]), [])

    def test_earlier_headlines_are_kept_until_they_age_out(self):
        first = run([report("Chile orders suspension of copper mine")])
        self.assertEqual(run([], previous=first), first)
        self.assertEqual(run([], previous=[{**first[0], "date": "2026-06-01"}]), [])
        self.assertEqual(run([], previous=[{**first[0], "title": "Copper prices rise"}]), [])
        self.assertEqual(len(run([report("Chile orders suspension of copper mine")], previous=first)), 1)

    def test_same_story_from_two_feeds_is_one_signal(self):
        title = "Chile orders suspension of copper mine over wastewater discharge"
        rows = run([report(title), report(title, id_="y")])
        self.assertEqual([r["grounds"] for r in rows], [["environment"]])

    def test_chinese_production_curbs_in_a_price_report(self):
        title = "Aluminum Futures Stable, Central China Production Curbs Tighten"
        self.assertEqual(len(run([report(title, ("CHN",), commodity="aluminum")])), 1)
        self.assertEqual(run([report(title.replace("China", "Chile"), ("CHL",), commodity="aluminum")]), [])

    def test_measure_links_only_for_its_commodity(self):
        rows = run([report("Indonesia nickel quota cuts deepen", ("IDN",), commodity="nickel"), report("Indonesia gold quota cuts deepen", ("IDN",), "y", commodity="gold")])
        self.assertEqual({r["id"]: r["measure_ids"] for r in rows if r["id"] == "x"}, {"x": ["idn-rkab-quota"]})
        self.assertNotIn("idn-rkab-quota", [i for r in rows if r["id"] == "y" for i in r["measure_ids"]])


class RailAndMineWide(unittest.TestCase):
    def test_rail_tariffs_are_read_as_transport_not_customs(self):
        for title, effect in (("Russian Railways cuts coal rail tariff to China by 12.8%", "increase"),
                              ("РЖД введут скидку на экспорт угля в Китай", "increase"),
                              ("РЖД отменит скидку на перевозку угля", "decrease"),
                              ("РЖД объявили о скидках до 20% на перевозку грузов в Китай через Амур", "increase"),
                              ("Минэнерго предложило не повышать тарифы на железнодорожные грузоперевозки в 2027 году", "unclear"),
                              ("Russian Railways raises freight rates by 8.5%", "decrease")):
            with self.subTest(title):
                got = M.classify(title, [], "Russia")
                self.assertEqual((got["lever"], got["supply_effect"]), ("transport", effect))
        self.assertIsNone(M.classify("US raises tariffs on steel rail imports", [], "United States"))

    def test_rail_columns_are_not_steps(self):
        for title in ("Рынок ж/д операторов 2026–2027: ставки, дефицит исправного парка и тарифы РЖД", "Тарифы РЖД-2027: сколько вешать в граммах.",
                      "Скидки РЖД на 2027 год, Трансалтайская магистраль и картель ФАС — обзор недели", "Минэнерго и Минтранс поспорили о тарифах на перевозку угля"):
            self.assertIsNone(M.classify(title, [], "Russia"), title)

    def test_russian_rail_story_belongs_to_russia_not_to_the_border_it_names(self):
        for title, iso in (("Скидки на ж/д перевозку грузов через переход Нижнеленинское — Тунцзян (КНР) введут с 1 января 2027 года", ["RUS"]),
                           ("Казахстан повысит тариф на железнодорожные перевозки угля", ["KAZ"])):
            self.assertEqual(M.subject_countries({"title": {"original": title}, "countries": ["CHN"] if iso == ["RUS"] else ["KAZ"]}, {}), iso)

    def test_nationwide_mine_audit_is_one_signal(self):
        names = {"IND": {"name": "India", "name_ko": "인도"}}
        items = []
        for n, title in enumerate(("Centre to undertake safety audit of all mines across country: Union Minister Reddy", "India plans safety audit of all mines after Chinakuri blast",
                                   "Bengal CM orders statewide mine safety audit after Chinakuri disaster", "Chinakuri coal mine blast: PIL in SC seeks judicial probe, safety audit and worker compensation")):
            items.append({**report(title, id_=str(n)), "countries": ["IND"], "commodities": ["thermal_coal", "iron_ore"], "mine_wide": True})
        for i in items[:3]:
            self.assertEqual(M.classify(i["title"]["original"], [], "India")["lever"], "inspection")
        self.assertIsNone(M.classify(items[3]["title"]["original"], [], "India"))
        self.assertEqual(len(M.signals({"items": items, "country_names": names}, {}, (), TODAY)), 1)

    def test_named_body_places_the_headline(self):
        for title, iso in (("РЖД снизили тариф на перевозку угля в Китай", "RUS"), ("ESDM perketat pengawasan keselamatan tambang usai kecelakaan di China", "IDN")):
            self.assertEqual(M.subject_countries({"title": {"original": title}, "countries": ["CHN"]}, {}), [iso])

    def test_mine_wide_signal_reaches_every_mined_commodity(self):
        item = report("Indonesia tightens mine safety checks after China coal mine disaster", id_="w")
        item.update(countries=["IDN"], commodities=["thermal_coal", "nickel"], mine_wide=True)
        names = {"IDN": {"name": "Indonesia", "name_ko": "인도네시아"}}
        rows = M.signals({"items": [item], "country_names": names}, {}, (), TODAY)
        self.assertEqual([(r["mine_wide"], r["commodities"], r["lever"]) for r in rows], [(True, ["thermal_coal", "nickel"], "inspection")])
        self.assertEqual(M.signals({"items": [], "country_names": names}, {}, rows, TODAY), rows)


class GoldHeadlines(unittest.TestCase):
    """Real headlines, labelled by hand. Seen by whoever tuned the rules, so a floor, not a grade (README)."""

    def test_rules_do_not_slip_back(self):
        got = M.evaluate(json.loads(M.GOLD.read_text(encoding="utf-8")), M.load_catalogue())
        self.assertGreaterEqual(got["recall"], 0.9, got["missed"])
        self.assertGreaterEqual(got["precision"], 0.9, got["false"])

    def test_every_refusal_has_a_reason(self):
        for title, why in (("DRC to reinstate cobalt export ban as prices slump", "trade"), ("Smelter halts output for maintenance", "no_authority"),
                           ("RKAB Nikel Dipangkas, Prospek Saham NCKL", "commentary"), ("Copper price falls", "no_step")):
            self.assertEqual(M.judge(title, M.load_catalogue()["IDN"]["measures"]), (None, why), title)

    def test_review_lists_dropped_headlines_that_look_like_steps(self):
        dropped = [{"title": "Peru suspends mining permits in Pataz", "source_id": "x", "reason": "untrusted_outlet"},
                   {"title": "Gold price climbs", "source_id": "x", "reason": "no_commodity"}]
        rows = M.review({"items": []}, dropped, {})
        self.assertEqual([r[0] for r in rows], ["untrusted_outlet"])


class Agreements(unittest.TestCase):
    PACTS = json.loads(M.AGREEMENTS.read_text(encoding="utf-8"))

    def news(self, *titles, previous=()):
        items = [report(t, id_=str(i)) for i, t in enumerate(titles)]
        return M.pact_news({"items": items}, self.PACTS["agreements"], previous, TODAY)

    def test_agreements_are_valid_and_checked(self):
        known = {c for a in self.PACTS["agreements"] for c in a["commodities"]}
        self.assertEqual(M.check_agreements(self.PACTS, known), [])
        bad = copy.deepcopy(self.PACTS)
        bad["agreements"][0]["changes"][0].update(url="", type="maybe")
        text = "\n".join(M.check_agreements(bad, known))
        self.assertIn("url and basis", text)
        self.assertIn("known type", text)

    def test_exit_headlines_only(self):
        rows = self.news("Cargill quits Amazon soy moratorium", "RSPO publishes annual report", "Company leaves Paris office",
                         "Palm oil giant withdraws from RSPO")
        self.assertEqual({r["agreement_ids"][0] for r in rows}, {"amazon-soy-moratorium", "rspo"})
        self.assertEqual(self.news(previous=rows), rows)


class Build(unittest.TestCase):
    def test_output_has_no_patterns_and_marks_unread_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "o.json"
            self.assertEqual(M.main(["build", "--out", str(out)]), 0)
            self.assertEqual(M.main(["build", "--out", str(out)]), 0)
            doc = json.loads(out.read_text(encoding="utf-8"))
        self.assertTrue(doc["measures"])
        for m in doc["measures"]:
            self.assertNotIn("match", m)
            self.assertEqual(m["confirmed"], m["status"] != "needs_review")
        self.assertEqual(len({s["id"] for s in doc["signals"]}), len(doc["signals"]))


if __name__ == "__main__":
    unittest.main()
