from datetime import date
from pathlib import Path
import json
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import alberta  # noqa: E402
import canada  # noqa: E402
import msha  # noqa: E402
import search  # noqa: E402
import seeds  # noqa: E402
import store  # noqa: E402

TODAY = date(2026, 12, 30)
MINE = dict(id="x:1", name="Vale Brucutu Mine", facility_type="ore_mine", commodities=["iron_ore"], country_iso3="BRA", status="operating",
            location=dict(lat=-19.8, lon=-43.4), owners=[dict(name="Vale SA")], metrics=[dict(kind="production", value=20000, unit="ttpa", year=2020)])
PAGE = "Iron ore reserves as of December 31, 2025, SK-1300. Brucutu proven and probable 243.1 Mt at 49.6% Fe. Production 2025: Brucutu 18,540 kt of saleable ore."
ANSWER = dict(same_mine=True, reserves=[dict(kind="reserves", commodity="iron_ore", value=243.1, unit="Mt", quantity="ore", category="proven_probable", standard="SK-1300", as_of="2025-12", grade="49.6% Fe", scope="mine", attributable_only=False)],
              production=[dict(commodity="iron_ore", value=18540, unit="kt", year=2025, what="saleable ore", scope="mine", attributable_only=False, actual=True)], owners=[])
SRC = dict(url="https://vale.com/r.pdf", title="Report", publisher="Vale", date="2026-03")


class Fake:
    gemini, xai = "k", "k"

    def __init__(self, gemini=None, grok=None, read=ANSWER):
        self.answers, self.reader, self.calls = dict(gemini=gemini or {}, grok=grok or {}), read, dict(gemini_search=0, grok_search=0, read=0)

    def search(self, who, prompt):
        self.calls[f"{who}_search"] += 1
        return self.answers[who]

    def read(self, prompt):
        self.calls["read"] += 1
        return self.reader


def run(models, fetch=lambda u: (u, [PAGE]), docs=None, grok=5):
    return search.work(MINE, ["reserves", "production"], {} if docs is None else docs, {}, models, lambda: grok, TODAY, fetch)


class Search(unittest.TestCase):
    def test_confirmed_figures_are_kept_and_the_document_is_remembered(self):
        docs, m = {}, Fake(dict(sources=[SRC]))
        rec = run(m, docs=docs)
        self.assertEqual((rec["reserves"][0]["value"], rec["production"][0]["value"], rec["checked"]["reserves"]["state"]), (243.1, 18540, "found"))
        self.assertEqual((m.calls["grok_search"], docs["vale"][0]["url"]), (0, SRC["url"]))
        again = Fake()
        self.assertIn("reserves", run(again, docs=docs))
        self.assertEqual(again.calls["gemini_search"], 0)

    def test_grok_is_asked_only_when_gemini_did_not_help(self):
        m = Fake({}, dict(sources=[SRC]))
        self.assertIn("reserves", run(m))
        self.assertEqual((m.calls["gemini_search"], m.calls["grok_search"]), (1, 1))
        m = Fake({}, dict(sources=[SRC]))
        self.assertEqual((run(m, grok=0)["checked"]["reserves"]["state"], m.calls["grok_search"]), ("not_found", 0))

    def test_an_unopened_or_silent_page_gives_no_figure(self):
        def refuse(url):
            raise OSError
        for fetch in (refuse, lambda u: (u, ["Brucutu is a mine with reserves."]), lambda u: (u, ["Reserves 243.1 Mt, 18,540 kt in 2025"])):
            rec = run(Fake(dict(sources=[SRC])), fetch)
            self.assertNotIn("reserves", rec)
            self.assertEqual(rec["checked"]["reserves"]["state"], "unverified")
        self.assertEqual(run(Fake())["checked"]["reserves"]["state"], "not_found")

    def test_shares_groups_forecasts_and_undated_reserves_are_refused(self):
        def reader(kind, **k):
            a = json.loads(json.dumps(ANSWER))
            a[kind][0].update(k)
            return run(Fake(dict(sources=[SRC]), read=a))
        for k in (dict(attributable_only=True), dict(scope="group"), dict(standard=""), dict(as_of=None), dict(as_of="2027-12"), dict(value=99), dict(commodity="gold")):
            self.assertNotIn("reserves", reader("reserves", **k), k)
        for k in (dict(actual=False), dict(what="nameplate capacity"), dict(year=2031), dict(unit="Mt")):
            self.assertNotIn("production", reader("production", **k), k)

    def test_numbers_match_whole_and_in_any_style(self):
        for text in ("1,234.5 Mt", "1.234,5 Mt", "1 234,5", "1234.50"):
            self.assertTrue(search.prints(text, 1234.5), text)
        for text in ("11,234.5", "1,234.56", "234.5", "1,234"):
            self.assertFalse(search.prints(text, 1234.5), text)
        self.assertFalse(search.prints("243.1", 43.1))
        self.assertFalse(search.prints("12.5", 12))

    def test_paid_and_copied_sites_are_not_originals(self):
        for u in ("https://www.argusmedia.com/x", "https://news.metal.com/x", "https://en.wikipedia.org/x", "https://www.gem.wiki/x", "http://vale.com/x"):
            self.assertFalse(search.usable_url(u), u)
        self.assertTrue(search.usable_url("https://www.vale.com/x"))

    def test_queue_skips_recent_tries_and_closed_mines(self):
        q = lambda facts, **k: search.queue([{**MINE, **k}], {}, facts, {}, TODAY)
        self.assertEqual(q({})[0][1], ["reserves", "production"])
        self.assertEqual(q({}, status="closed"), [])
        tried = {"x:1": dict(checked={k: dict(state="not_found", date="2026-12-01") for k in ("reserves", "production")})}
        self.assertEqual(q(tried), [])


class Seeds(unittest.TestCase):
    SEED = dict(id="x:1", url="https://vale.com/r.pdf", title="R", publisher="Vale", date="2026-03", date_text="December 31, 2025", reserves=[{k: v for k, v in ANSWER["reserves"][0].items() if k != "quote"}])

    def test_only_what_the_page_prints_is_kept_whole(self):
        ok = lambda seed, page: seeds.confirm(MINE, seed, TODAY, lambda u: (u, [page]))
        self.assertEqual(ok(self.SEED, PAGE)[0]["reserves"][0]["value"], 243.1)
        self.assertEqual(ok(self.SEED, PAGE.replace("243.1", "243.7"))[0], {})
        self.assertEqual(ok(self.SEED, PAGE.replace("December 31, 2025", "2025"))[0], {})
        two = {**self.SEED, "reserves": [*self.SEED["reserves"], {**self.SEED["reserves"][0], "value": 999}]}
        self.assertEqual(ok(two, PAGE)[0], {})

    def test_every_entry_names_a_known_mine(self):
        known = {f["id"] for f in store.facilities()}
        for s in store.read(seeds.SEEDS, []):
            self.assertIn(s["id"], known)
            self.assertTrue(search.usable_url(s["url"]) and s["publisher"] and s["title"])

    def test_grok_takes_over_when_gemini_has_no_credit(self):
        class Broke(Fake):
            def search(self, who, prompt):
                if who == "gemini":
                    raise search.Down("HTTP 402")
                return super().search(who, prompt)
        m = Broke(grok=dict(sources=[SRC]))
        self.assertIn("reserves", run(m))
        self.assertEqual(m.gemini, "")


class Msha(unittest.TestCase):
    ROW = dict(MINE_ID="0100001", CURRENT_MINE_NAME="Absaloka", COAL_METAL_IND="C", LATITUDE="45.80", LONGITUDE="107.04", CURRENT_MINE_STATUS="Active", CURRENT_CONTROLLER_NAME="Westmoreland Mining", CURRENT_OPERATOR_NAME="Westmoreland Absaloka Mining LLC")
    SITE = dict(id="g:1", name="Absaloka Coal Mine", facility_type="coal_mine", location=dict(lat=45.804, lon=-107.045))

    def test_same_name_nearby_and_only_one(self):
        self.assertEqual(list(msha.match([self.SITE], [self.ROW])), ["g:1"])
        self.assertEqual(msha.match([self.SITE], [self.ROW, {**self.ROW, "MINE_ID": "2"}]), {})
        self.assertEqual(msha.match([self.SITE], [{**self.ROW, "LATITUDE": "46.5"}]), {})
        self.assertEqual(msha.match([self.SITE, {**self.SITE, "id": "g:2"}], [self.ROW]), {})
        self.assertEqual(msha.match([self.SITE], [{**self.ROW, "COAL_METAL_IND": "M"}]), {})
        self.assertNotEqual(msha.core("No. 2 Mine"), msha.core("No. 3 Mine"))

    def test_output_adds_the_parts_of_one_mine_and_leaves_the_open_year(self):
        rows = [dict(MINE_ID="0100001", CALENDAR_YR=y, ANNUAL_COAL_PROD=t) for y, t in (("2025", "100"), ("2025", "50"), ("2026", "9"), ("2024", "0"))]
        rec = msha.record(self.ROW, msha.output(rows, {"0100001"})["0100001"], TODAY)
        self.assertEqual([(m["year"], m["value"]) for m in rec["production"]], [(2025, 150)])
        self.assertEqual(rec["owners"], [["Westmoreland Mining", None]])
        self.assertIn("현재 소유주가 아닐", msha.record({**self.ROW, "CURRENT_MINE_STATUS": "Abandoned"}, {}, TODAY)["owners_note"])


class Canada(unittest.TestCase):
    def test_pages_join_without_a_gap_or_a_double(self):
        rows = [(p, o, "Active", 1) for p in ("A", "B's", "C", "D") for o in ("x", "y", "z")]

        def ask(**k):  # a service that cuts every answer at 5 rows and ignores page numbers
            m = canada.re.search(r">= '(.*)'$", k["where"])
            got = [r for r in rows if not m or r[0] >= m[1].replace("''", "'")]
            return dict(features=[dict(attributes=dict(POOL=p, OP=o, ST=s, WELLS=n)) for p, o, s, n in got[:5]], exceededTransferLimit=len(got) > 5)
        self.assertEqual(canada.counts("u", "POOL", "OP", "ST", ask), {(p, o, s): n for p, o, s, n in rows})
        with self.assertRaises(RuntimeError):
            canada.counts("u", "POOL", "OP", "ST", lambda **k: dict(features=[dict(attributes=dict(POOL="A", OP=str(i), ST="", WELLS=1)) for i in range(5)], exceededTransferLimit=True))

    def test_names_written_two_ways_meet(self):
        for ours, theirs in (("Abbey East Milk River Gas Pool (Saskatchewan, Canada)", "ABBEY EAST MILK RIVER GAS POOL 219514"), ("Alida West Frob-Alida Oil Pool (Saskatchewan, Canada)", "Alida West Frobisher-Alida Beds Pool 435044"),
                             ("Aberfeldy GP Oil Pool (Saskatchewan, Canada)", "Aberfeldy G.P. Sand 232501"), ("Aberfeldy South Sparky Oil Pool (Saskatchewan, Canada)", "Aberfeldy South Sparky Sand 232162")):
            self.assertEqual(canada.plain(ours), canada.plain(theirs))
        self.assertEqual([canada.company(n) for n in ("SATURN OIL & GAS INC. [12199]", "CNRL", "ORPHAN", "BENCH CREEK RES")], ["Saturn Oil & Gas Inc.", "Canadian Natural Resources", None, "BENCH CREEK RES"])
        self.assertNotEqual(canada.plain("Alida East"), canada.plain("Alida West"))
        self.assertTrue(canada.GONE.search("ABAN") and canada.GONE.search("Downhole Abandoned") and not canada.GONE.search("Active") and not canada.GONE.search("SUSP"))

    def test_alberta_counts_a_well_once_and_reads_the_field_code(self):
        import io
        import zipfile
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as z:
            z.writestr("a.csv", "Well_UWI,Field_Code,Well_Licence_Number,Licensee,Licence_Status\nu1,9,100,Whitecap,Issued\nu1b,9,100,Whitecap,Issued\nu2,9,101,Old Co,RecCertified\nu3,77,102,X,Issued\n")
        codes = alberta.field_names("0003\tABEE\n0009\tACHESON\n")
        self.assertEqual(codes, {3: "ABEE", 9: "ACHESON"})
        got = alberta.wells(raw.getvalue(), codes)
        self.assertEqual(got, {("ACHESON", "Whitecap", "Issued"): 1, ("ACHESON", "Old Co", "RecCertified"): 1})
        live, gone = canada.by_field(got)["acheson"]
        self.assertEqual((dict(live), dict(gone)), ({"Whitecap": 1}, {"Old Co": 1}))

    def test_operators_are_counted_from_wells_still_in_use(self):
        live, gone = canada.by_field({("DODSLAND VIKING OIL POOL", "Whitecap", "Active"): 9, ("Dodsland Viking", "Old Co", "Abandoned"): 40})[canada.plain("Dodsland Viking Oil Pool (Saskatchewan, Canada)")]
        self.assertEqual((live.most_common(), gone["Old Co"]), ([("Whitecap", 9)], 40))


class Published(unittest.TestCase):
    def test_every_published_row_has_a_source_and_a_known_mine(self):
        known = {f["id"] for f in store.facilities()}
        for i, r in store.found().items():
            self.assertIn(i, known)
            for m in [*(r.get("production") or []), *(r.get("reserves") or [])]:
                self.assertTrue(m["source"]["url"].startswith("https://") and m["value"] > 0 and m["unit"] and m["basis"], (i, m))
            if r.get("operators"):
                self.assertTrue(r["operators_source"]["licence"] and r["operators_total"] >= len(r["operators"]) and sum(n for _, n in r["operators"]) <= r["wells"], i)
            if r.get("owners"):
                self.assertTrue(r["owners_source"]["url"] and r["owners_as_of"], i)
            for c in (r.get("checked") or {}).values():
                self.assertIn(c["state"], store.RETRY)


if __name__ == "__main__":
    unittest.main()
