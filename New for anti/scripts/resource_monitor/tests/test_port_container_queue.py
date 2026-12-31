import csv
import json
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import port_container_queue as C
import port_queensland as Q

NOW = datetime(2026, 12, 31, 3, 45, tzinfo=timezone.utc)


def stamp(t):
    return f"/Date({int(t.timestamp() * 1000)}+1000)/"


def move(voyage, n, start, a, b, kind=C.BOX, status="COMP"):
    return dict(VOYAGE_ID=voyage, ID=n, VESSEL_ID=f"v{voyage}", MSQ_SHIP_TYPE=kind, STATUS_TYPE_CODE=status,
                START_TIME=stamp(start), END_TIME=stamp(start + timedelta(hours=1)), FROM_LOCATION_NAME=a, TO_LOCATION_NAME=b)


class Waiting(unittest.TestCase):
    def test_bts_is_graded_against_the_year_before(self):
        rows = [dict(indicator=C.BTS_NAME, measure1=m, value1=str(n % 4), date=f"{date(2026, 12, 15) - timedelta(weeks=n)}T00:00:00.000")
                for m in C.US for n in range(80)]
        out = C.american(rows)
        self.assertEqual(set(out), {"port664", "port1170"})
        q = out["port664"]
        self.assertEqual((q["day"], q["count"], q["n"], len(q["series"])), ("2026-12-15", 0, 52, 53))
        self.assertRaises(ValueError, C.american, rows[:80])
        rows[0]["value1"] = "2.5"
        self.assertRaises(ValueError, C.american, rows)

    def test_brisbane_counts_container_ships_waiting_and_ignores_laid_up_craft(self):
        class Site:
            def in_port(self):
                row = lambda i, berth, day: dict(VESSEL_ID=i, PORT="Brisbane", BERTH=berth, ARR_DATE=day)
                return "13:40 on Dec 31", [
                    row("a", "Point Cartwright Anchorage", "Thu 31 Dec 2026 08:00"), row("b", "Drift Point Cartwright", "Wed 30 Dec 2026 21:29"),
                    row("c", "Fisherman Island No 7", "Wed 30 Dec 2026 21:29"), row("d", "Point Cartwright Anchorage", "Mon 28 Dec 2026 16:59"),
                    row("barge", "Tangalooma Anchorage", "Fri 03 Oct 2025 19:00")]
        types = {"a": C.BOX, "b": C.BOX, "c": C.BOX, "d": "TANKER"}
        old = {"series": [["2026-12-30", 1], ["2026-12-31", 9], ["2026-01-01", 5]]}
        with mock.patch.object(Q, "ship_types", side_effect=lambda s, v, n: {x["VESSEL_ID"]: types[x["VESSEL_ID"]] for x in v if x["VESSEL_ID"] in types}):
            out = C.brisbane(NOW, old, Site())
            self.assertEqual((out["count"], out["day"], out["series"]), (2, "2026-12-31", [("2026-12-30", 1), ("2026-12-31", 2)]))
            self.assertIsNone(out["grade"], "too few days to grade")
            del types["d"]
            self.assertRaises(ValueError, C.brisbane, NOW, old, Site())

    def test_waits_end_when_the_ship_leaves_the_anchorage(self):
        t = datetime(2026, 12, 1, tzinfo=Q.AEST)
        found = C.waits([
            move(1, 1, t, "SEA", "Point Cartwright Anchorage"), move(1, 2, t + timedelta(days=2), "Point Cartwright Anchorage", "Fisherman Island No 7"),
            move(2, 1, t, "SEA", "Drift Point Cartwright"), move(2, 2, t + timedelta(days=1), "Drift Point Cartwright", "Fisherman Island No 7", status="PLAN"),
            move(3, 1, t, "SEA", "Fisherman Island No 7"), move(4, 1, t, "SEA", "Point Cartwright Anchorage", kind="TANKER")])
        self.assertEqual(found, [("v1", t + timedelta(hours=1), t + timedelta(days=2)), ("v2", t + timedelta(hours=1), None)])


class Arrivals(unittest.TestCase):
    def series(self, last, usual=(20, 21, 22)):
        end = date(2026, 12, 25)
        out = {}
        for week in range(60):
            n = last if week == 0 else usual[week % len(usual)]
            for j in range(7):
                out[end - timedelta(days=week * 7 + j)] = n if j == 0 else 0
        return out

    def test_labels_need_a_rare_week_and_a_clear_change(self):
        self.assertEqual(C.arrivals(self.series(21))["label"], "usual")
        self.assertEqual(C.arrivals(self.series(19))["label"], "usual", "rare but only 10% lower")
        self.assertEqual(C.arrivals(self.series(10))["label"], "less")
        self.assertEqual(C.arrivals(self.series(40))["label"], "more")
        few = C.arrivals(self.series(0, (1, 2, 3)))
        self.assertEqual((few["label"], few["pct"], few["last"]), (None, None, 0))

    def test_only_changed_files_are_read_and_a_failure_keeps_the_old_figure(self):
        listing = {"result": {"results": [dict(name=iso.lower() + C.FLOW, groups=[{"name": iso.lower()}],
                   resources=[dict(url=f"https://data.humdata.org/{iso}.csv", last_modified="new")]) for iso in ("KOR", "CHN", "JPN")]}}
        asked = []
        def get(url, path=None, seconds=0):
            if path is None:
                return json.dumps(listing).encode()
            asked.append(url[-7:])
            if "CHN" in url:
                raise RuntimeError("curl 28")
            with open(path, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["date", "portid", "ISO3", "portcalls_container"])
                w.writerows([f"{d} 00:00:00+00:00", "p1", "KOR", n] for d, n in self.series(21).items())
        old = {"arrivals": {"p2": {"end": "2026-12-18"}, "p3": {"end": "2026-12-25"}}, "revisions": {"JPN": "new", "CHN": "old"}}
        with mock.patch("builtins.print"):
            out, revisions, failed = C.flows({"KOR": ["p1"], "CHN": ["p2"], "JPN": ["p3"]}, old, NOW, get)
        self.assertEqual(sorted(asked), ["CHN.csv", "KOR.csv"])
        self.assertEqual((out["p1"]["last"], out["p2"], failed), (21, {"end": "2026-12-18"}, ["CHN"]))
        self.assertEqual(revisions, {"JPN": "new", "CHN": "old", "KOR": "new"})


if __name__ == "__main__":
    unittest.main()
