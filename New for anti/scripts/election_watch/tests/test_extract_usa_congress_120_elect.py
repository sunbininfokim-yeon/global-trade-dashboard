import copy
import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from election_watch import extract_usa_congress_120_elect as ex
from election_watch.usa_2026_calls_import import race_to_call


def house_call(state, district, status="ap_call", winner=None, party=None, incumbent=False,
               flipped=False, on_ballot=(), leader=None):
    return {
        "chamber": "house", "state": state, "district": str(district), "special": False,
        "call_status": status, "winner_name": winner, "party": party,
        "winner_is_incumbent": incumbent, "called_by": "AP" if status == "ap_call" else None,
        "called_at": "2026-11-04T03:00:00Z" if status == "ap_call" else None,
        "call_source_url": "https://example.test/house" if status == "ap_call" else None,
        "source_flipped": flipped if status == "ap_call" else None,
        "runoff_candidates": None, "leader": leader,
        "incumbents_on_ballot": list(on_ballot), "top_candidates": [],
    }


def senate_call(state, winner, party, incumbent=False, flipped=False, on_ballot=(), special=False):
    row = house_call(state, None, "ap_call", winner, party, incumbent, flipped, on_ballot)
    row.update(chamber="senate", district=None, special=special, call_source_url="https://example.test/senate")
    return row


def roster():
    return {
        "as_of": "2026-08-20",
        "members": [
            {"bioguideId": "H1", "name": "Alpha, Ann", "abbr": "GOP", "state": "Alaska", "state_abbr": "AK", "district": 0, "chamber": "house", "is_delegate": False},
            {"bioguideId": "H2", "name": "Beta, Bob", "abbr": "GOP", "state": "Minnesota", "state_abbr": "MN", "district": 1, "chamber": "house", "is_delegate": False},
            {"bioguideId": "H3", "name": "Gamma, Gil", "abbr": "DEM", "state": "Minnesota", "state_abbr": "MN", "district": 2, "chamber": "house", "is_delegate": False},
            {"bioguideId": "S1", "name": "Delta, Dan", "abbr": "GOP", "state": "Alaska", "chamber": "senate", "up_in_2026": True, "senate_class": 2},
            {"bioguideId": "S2", "name": "Echo, Eve", "abbr": "GOP", "state": "Alaska", "chamber": "senate", "up_in_2026": False, "senate_class": 3},
            {"bioguideId": "S3", "name": "Fox, Fay", "abbr": "DEM", "state": "Minnesota", "chamber": "senate", "up_in_2026": False, "senate_class": 1},
            {"bioguideId": "S4", "name": "Gold, Gus", "abbr": "IND", "state": "Minnesota", "chamber": "senate", "up_in_2026": False, "senate_class": 1},
        ],
        "vacancies": [],
    }


def seed(**extra):
    base = {
        "as_of": "2026-12-02",
        "call_feed": {"collected_at": "2026-12-01T00:00:00+00:00"},
        "redistricting": {"states": ["MN"]},
        "certifications": {},
        "overrides": [],
        "house_calls": [
            house_call("AK", 1, winner="Ann Alpha", party="GOP", incumbent=True, on_ballot=["Ann Alpha"]),
            house_call("MN", 1, status="uncalled", on_ballot=["Bob Beta"], leader={"name": "Cara C", "party": "DEM", "votes": 10}),
            house_call("MN", 2, winner="Gil Gamma", party="DEM", incumbent=True, on_ballot=["Gil Gamma"]),
        ],
        "senate_calls": [
            senate_call("AK", "Mary Peltola", "DEM", flipped=True, on_ballot=["Dan Delta"]),
        ],
    }
    base.update(extra)
    return base


class Build120ElectTests(unittest.TestCase):
    def setUp(self):
        self.orig_seats = (ex.HOUSE_SEATS, ex.SENATE_SEATS)
        ex.HOUSE_SEATS, ex.SENATE_SEATS = 3, 4

    def tearDown(self):
        ex.HOUSE_SEATS, ex.SENATE_SEATS = self.orig_seats

    def build(self, s=None, r=None, today=date(2026, 12, 2)):
        return ex.build(s or seed(), r or roster(), today)

    def seat(self, doc, sid):
        return next(x for x in doc["seats"] if x["seat_id"] == sid)

    def test_valid_document_and_incumbent_matching(self):
        doc = self.build()
        self.assertTrue(doc["validation"]["ok"], doc["validation"]["errors"])
        ak = self.seat(doc, "house:AK:1")
        self.assertEqual(ak["incumbent_bioguide"], "H1")
        self.assertEqual(ak["prior_party"], "GOP")  # at-large is district 0 in the roster
        self.assertFalse(ak["incumbent_defeated"])
        self.assertTrue(ak["redistricted"] is False)
        self.assertTrue(self.seat(doc, "house:MN:2")["redistricted"])

    def test_senate_defeated_incumbent_and_composition(self):
        doc = self.build()
        ak = self.seat(doc, "senate:AK")
        self.assertEqual(ak["prior_party"], "GOP")
        self.assertTrue(ak["flipped"])
        self.assertEqual(ak["defeated_incumbents"], [{"name": "Dan Delta", "bioguide": "S1", "party": "GOP"}])
        sen = doc["summary"]["senate"]
        self.assertEqual(sen["continuing_not_up"], {"DEM": 1, "GOP": 1, "IND": 1})
        self.assertEqual(sen["composition_reported"], {"DEM": 2, "GOP": 1, "IND": 1})

    def test_uncalled_seat_has_no_winner_and_leader_is_counted_separately(self):
        doc = self.build()
        mn = self.seat(doc, "house:MN:1")
        self.assertEqual(mn["call_status"], "uncalled")
        self.assertIsNone(mn["winner_name"])
        self.assertIsNone(mn["flipped"])
        house = doc["summary"]["house"]
        self.assertEqual(house["by_party"]["leading_not_called"], {"DEM": 1})
        self.assertEqual(house["by_party"]["called_incl_certified"], {"GOP": 1, "DEM": 1})

    def test_certification_upgrades_called_seats_but_respects_exclusions(self):
        s = seed(certifications={"MN": {"certified_at": "2026-11-19", "certification_source_url": "https://sos.example/mn",
                                         "excluded_seats": ["house:MN:1"]}})
        doc = self.build(s)
        mn2 = self.seat(doc, "house:MN:2")
        self.assertEqual(mn2["call_status"], "certified")
        self.assertEqual(mn2["call_status_label_ko"], "주 인증")
        self.assertEqual(mn2["certification_source_url"], "https://sos.example/mn")
        self.assertEqual(self.seat(doc, "house:MN:1")["call_status"], "uncalled")
        self.assertEqual(doc["summary"]["house"]["status_counts"]["certified"], 1)

    def test_certified_without_url_fails_validation(self):
        doc = self.build()
        self.seat(doc, "house:MN:2").update(call_status="certified", certified_at="2026-11-19")
        result = ex.validate(doc, expected_senate_up=1)
        self.assertTrue(any("certification_source_url" in e for e in result["errors"]))

    def test_ap_call_without_source_fails_validation(self):
        s = seed()
        s["house_calls"][2]["call_source_url"] = None
        doc = self.build(s)
        self.assertTrue(any("ap_call without call_source_url" in e for e in doc["validation"]["errors"]))

    def test_duplicate_seat_fails_validation(self):
        s = seed()
        s["house_calls"].append(copy.deepcopy(s["house_calls"][0]))
        doc = self.build(s)
        self.assertTrue(any("duplicate seat house:AK:1" in e for e in doc["validation"]["errors"]))

    def test_stale_flag_when_expected_resolution_passed(self):
        s = seed(overrides=[{"chamber": "house", "state": "MN", "district": "1", "expected_resolution_date": "2026-12-08"}])
        self.assertFalse(self.seat(self.build(s), "house:MN:1")["stale"])
        doc = self.build(s, today=date(2026, 12, 9))
        self.assertTrue(self.seat(doc, "house:MN:1")["stale"])
        self.assertEqual(doc["summary"]["stale_seats"], ["house:MN:1"])

    def test_projected_majority_is_labelled_reported_unless_certified(self):
        proj = ex._projected({"DEM": 259, "GOP": 173}, {"DEM": 12}, 218)
        self.assertEqual(proj["basis_ko"], "보도 기준(AP 판정)")
        self.assertFalse(proj["certified"])
        proj = ex._projected({"DEM": 259}, {"DEM": 220}, 218)
        self.assertTrue(proj["certified"])

    def test_certification_overdue_lists_missing_states(self):
        s = seed(certification_schedule={"deadlines": {"AK": "2026-11-25", "MN": "2026-11-19", "CA": "2026-12-11"}},
                 certifications={"MN": {"certified_at": "2026-11-19", "certification_source_url": "u"}})
        self.assertEqual(ex.certification_overdue(s, date(2026, 12, 2)), [{"state": "AK", "deadline": "2026-11-25"}])

    def test_feed_stale_after_a_week(self):
        self.assertFalse(self.build()["summary"]["feed_stale"])
        self.assertTrue(self.build(today=date(2026, 12, 20))["summary"]["feed_stale"])

    def test_build_never_mutates_119th_roster(self):
        r = roster()
        before = json.dumps(r, sort_keys=True)
        self.build(r=r)
        self.assertEqual(json.dumps(r, sort_keys=True), before)


class BoardViewTests(unittest.TestCase):
    def test_board_view_drops_candidate_detail_and_keeps_labels(self):
        doc = {"schema": ex.SCHEMA, "as_of": "2026-12-02", "summary": {}, "delegates": [],
               "validation": {"ok": True}, "seats": [{"seat_id": "house:AK:1", "call_status": "ap_call",
                                                     "call_status_label_ko": "AP 판정", "top_candidates": [{"name": "x"}]}]}
        view = ex.board_view(doc)
        self.assertNotIn("top_candidates", view["seats"][0])
        self.assertEqual(view["seats"][0]["call_status_label_ko"], "AP 판정")
        self.assertTrue(view["validation_ok"])
        self.assertIsNone(ex.board_view({}))


class ImporterTests(unittest.TestCase):
    def race(self, **kw):
        base = {"stateCode": "LA", "districtNumber": 5, "raceType": "Nonpartisan Election", "called": 1,
                "isFlipped": False, "isRunoff": False, "winnerTime": "2026-11-04T05:46:26Z", "results": []}
        base.update(kw)
        return base

    def cand(self, first, last, code, votes, winner=False, inc=False):
        return {"candidate": {"firstName": first, "lastName": last}, "partyCode": code,
                "votes": {"count": votes}, "isWinner": winner, "isIncumbent": inc}

    def test_runoff_has_no_winner(self):
        row = race_to_call(self.race(isRunoff=True, results=[
            self.cand("Pat", "Moore", "D", 40, True), self.cand("Gabe", "Firment", "R", 39, True)]), "house", "u")
        self.assertEqual(row["call_status"], "runoff")
        self.assertIsNone(row["winner_name"])
        self.assertEqual([c["party"] for c in row["runoff_candidates"]], ["DEM", "GOP"])

    def test_uncalled_keeps_leader_only(self):
        row = race_to_call(self.race(stateCode="MN", districtNumber=1, called=0, results=[
            self.cand("Bob", "Beta", "R", 9, inc=True), self.cand("Cara", "C", "D", 10)]), "house", "u")
        self.assertEqual(row["call_status"], "uncalled")
        self.assertIsNone(row["winner_name"])
        self.assertEqual(row["leader"]["name"], "Cara C")
        self.assertEqual(row["incumbents_on_ballot"], ["Bob Beta"])

    def test_called_race(self):
        row = race_to_call(self.race(stateCode="TX", districtNumber=32, isFlipped=True, results=[
            self.cand("A", "B", "R", 10, True), self.cand("C", "D", "D", 9, inc=True)]), "house", "u")
        self.assertEqual((row["call_status"], row["winner_name"], row["party"], row["source_flipped"]),
                         ("ap_call", "A B", "GOP", True))


if __name__ == "__main__":
    unittest.main()
