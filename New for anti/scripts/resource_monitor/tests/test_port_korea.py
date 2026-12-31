import json
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
import port_korea as k
import port_regional as r

NOW = datetime(2026, 12, 31, 3, 30, tzinfo=timezone.utc)  # 12:30 KST


def call(ship, entry, leave, place="MBH", grtg=40000, cargo="연료, 에너지", **change):
    row = dict(
        prtAgCd="622", vsslInnb=ship, etryptYear="2026", etryptCo="001", etryptDt=entry,
        tkoffDt=leave, grtg=grtg, laidupFcltyCd=place, ldadngFrghtClNm=cargo,
        vsslKindNm=k.BULK, ibobprtSe="1", totalCount=1, reqstSeNm="최종",
    )
    return dict(row, **change)


class KoreaTest(unittest.TestCase):
    def test_ships_in_port_and_at_anchor_now(self):
        rows = [
            call("A", "202612251200", "202701051200"),
            call("B", "202612281200", "202701051200", "WAD", cargo="광,슬랙,회"),
            call("C", "202612201200", "202612311200"),  # Left half an hour ago.
            call("D", "202612311700", "202701101200", "WAD"),  # Not here yet.
            call("E", "202612281200", "202701051200", grtg=9999),
            call("F", "202601011200", None),  # Left open for a year.
            call("G", "202612301200", None, cargo=None),
            call("H", "202612071800", "202612161600", reqstSeNm="최초"),  # Plan passed, still here.
        ]
        out = k.summarise(rows, NOW)
        self.assertEqual((out["stock"], out["waiting"]), (4, 1))
        self.assertEqual(out["cargo"], {"fuel": 2, "ore": 1, "other": 1})
        self.assertIsNone(out["stay"])
        self.assertNotIn("vsslInnb", json.dumps(out))

    def test_stay_uses_real_departures_only(self):
        rows = [call(str(n), "202612201200", f"2026122{n}1200") for n in range(2, 7)]
        out = k.summarise(rows, NOW)
        self.assertEqual((out["stay"], out["stays"]), (4.0, 5))

    def test_partial_or_mixed_lists_are_refused(self):
        with self.assertRaises(ValueError):
            k.check([call("A", "202612251200", None, totalCount=2)])
        with self.assertRaises(ValueError):
            k.check([call("A", "202612251200", None, vsslKindNm="모래운반선")])
        with self.assertRaises(ValueError):
            k.summarise([], NOW)

    def test_one_failed_port_does_not_stop_the_others(self):
        def ask(code, begin, end):
            if code == "622":
                raise ConnectionError(code)
            return [call("A", "202612251200", "202701051200")]

        with patch.object(k, "ask", ask), patch.object(k.time, "sleep"):
            out = k.korea(NOW, {"port432", "port608"})
        self.assertEqual(list(out), ["port608"])

    def test_rebuilt_history_grades_the_first_day(self):
        import port_queue as q

        seed = json.loads(q.SEED.read_text())
        self.assertEqual(k.PORTS.keys() - q.SCOPES.keys(), {"port2455"})
        for pid in k.PORTS.keys() & q.SCOPES.keys():
            values = [row[1] for row in seed[pid]]
            self.assertEqual((len(values), seed[pid][-1][0]), (95, "2026-12-30"))
            site = {"regional": dict(kind="portmis", at=NOW.isoformat(), stock=values[-1], waiting=0)}
            feed = q.facts(pid, site, NOW)
            self.assertEqual(feed[1:3], ("2026-12-31", True))
            x = q.evaluate(site, {}, *feed, seed[pid], "2026-12-31")
            self.assertEqual((x["n"], x["count"]), (90, values[-1]))
            # Small ports may have too few distinct counts for a scale.
            self.assertEqual(bool(x["grade"]), bool(x["cuts"]))


class CoalStayTest(unittest.TestCase):
    today = date(2026, 12, 31)

    def row(self, n, days, tons=60000, kind="1.1.1"):
        leave = datetime(2026, 12, 31) - timedelta(days=n)
        return dict(
            nomor_pkk=f"{n}-{days}-{tons}", tipe_kapal=kind, total_muat_ton=tons,
            ais_atd=str(leave), eta=str(leave - timedelta(days=days)),
        )

    def loads(self, rows):
        out = {}
        for x in rows:
            out.update(r.coal_load(x))
        return out

    def test_only_loaded_bulk_carriers_count(self):
        rows = [self.row(1, 5), self.row(1, 6, 19999), self.row(1, 7, kind="1.3.1"), self.row(1, -1)]
        self.assertEqual([d for _, d in self.loads(rows).values()], [5.0])

    def test_long_stay_is_flagged_and_history_is_reused(self):
        recent = self.loads([self.row(n, 9 + n / 10) for n in range(1, 7)])
        past = [
            [str(self.today - timedelta(days=7 * w + d)), 4.5 + d / 10]
            for w in range(1, 13) for d in range(1, 7)
        ]
        past = [p for p in past if p[0] < "2026-12-01"] + [
            [str(self.today - timedelta(days=0)), 99]  # The current month is always read again.
        ]
        december = self.loads([self.row(7 * w + d, 5) for w in range(1, 4) for d in range(1, 7) if 7 * w + d < 31])

        def never(url):
            raise AssertionError("closed months must not be read again")

        out = r.coal_stay("X", {**december, **recent}, ["2026/12"], self.today, never, {"loads": past})
        self.assertEqual((out["n"], out["label"]), (6, "평소보다 김"))
        self.assertAlmostEqual(out["days"], 9.35, delta=0.06)
        self.assertNotIn(99, [d for _, d in out["loads"]])

    def test_missing_month_gives_no_comparison_and_no_history(self):
        recent = self.loads([self.row(n, 6) for n in range(1, 7)])

        def fail(url):
            raise OSError

        out = r.coal_stay("X", recent, ["2026/12"], self.today, fail)
        self.assertEqual((out["days"], out["loads"]), (6.0, []))
        self.assertNotIn("label", out)


if __name__ == "__main__":
    unittest.main()
