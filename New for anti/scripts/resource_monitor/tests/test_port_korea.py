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
    def ports(self, rows, listed, wanted):
        """Run the collector on fixed answers: call rows and ships-in-port by port code."""
        def call_list(code, begin, end):
            if rows is None:
                raise ConnectionError(code)
            return rows

        with patch.object(k, "call_list", call_list), patch.object(
            k, "in_port", lambda code, today: listed.get(code, {})
        ), patch.object(k.time, "sleep"):
            return k.korea(NOW, wanted)

    def test_official_list_decides_who_is_in_port(self):
        rows = [
            call("A", "202612251200", "202701051200"),
            call("B", "202612281200", "202701051200", cargo="광,슬랙,회"),
            call("C", "202612071800", "202612161600", reqstSeNm="최초"),  # Plan passed, still listed.
            call("D", "202612250700", "202701022300"),  # Plan ahead, but no longer listed.
        ]
        out = self.ports(rows, {"030": {"A": False, "B": True, "C": False}}, {"port494"})["port494"]
        self.assertEqual((out["stock"], out["waiting"]), (3, 1))
        self.assertEqual(out["cargo"], {"fuel": 1, "ore": 1, "other": 1})
        self.assertFalse(out["reported"])
        self.assertNotIn("vsslInnb", json.dumps(out))

    def test_gwangyang_uses_reported_times_and_nearby_anchorages(self):
        rows = [
            call("A", "202612251200", "202701051200"),
            call("B", "202612281200", "202701051200"),
            call("C", "202612201200", "202612311200"),  # Left half an hour ago.
            call("D", "202612311700", "202701101200"),  # Not here yet.
            call("E", "202612281200", "202701051200", grtg=9999),
            call("F", "202601011200", None),  # Left open for a year.
        ]
        listed = {"620": {"B": True, "X": True}, "621": {"D": True, "A": False}}
        out = self.ports(rows, listed, {"port432"})["port432"]
        self.assertEqual((out["stock"], out["waiting"], out["reported"]), (2, 1, True))

    def test_stay_uses_past_departures_only(self):
        rows = [call(str(n), "202612201200", f"2026122{n}1200") for n in range(2, 7)]
        rows.append(call("9", "202612201200", "202701201200"))
        out = k.summarise(k.calls(rows), {}, NOW)
        self.assertEqual((out["stay"], out["stays"], out["stock"]), (4.0, 5, 0))

    def test_empty_list_with_ships_expected_is_a_failure(self):
        rows = [call("A", "202612251200", "202701051200")]
        self.assertEqual(self.ports(rows, {}, {"port608"}), {})
        self.assertEqual(self.ports([], {}, {"port608"})["port608"]["stock"], 0)
        self.assertEqual(self.ports(None, {}, {"port608"}), {})

    def test_lists_are_checked(self):
        def answer(rows):
            body = json.dumps({"dltVsslStatusList": rows, "dltInOutList": rows}).encode()
            return patch.object(k.subprocess, "run", return_value=type("R", (), dict(returncode=0, stdout=body))())

        ship = dict(
            vsslInnb="A", fcltyCd="WAD", vsslKndNm=k.BULK, ibobprtSe="외항입항", grtg=20000, totalCount=4,
        )
        rows = [
            ship, dict(ship, vsslInnb="B", grtg=9999), dict(ship, vsslInnb="C", ibobprtSe="내항입항"),
            dict(ship, vsslInnb="D", fcltyCd="MB1"),
        ]
        with answer(rows):
            self.assertEqual(k.in_port("031", date(2026, 12, 31)), {"A": True, "D": False})
        with answer(rows[:2]), self.assertRaises(ValueError):
            k.in_port("031", date(2026, 12, 31))
        with answer([call("A", "202612251200", None, vsslKindNm="모래운반선")]), self.assertRaises(ValueError):
            k.call_list("031", date(2026, 12, 1), date(2026, 12, 31))

    def test_second_job_reads_only_missing_ports(self):
        import tempfile

        asked = []

        def korea(now, wanted):
            asked.append(set(wanted))
            ports = sorted(wanted)[:3] if len(asked) == 1 else sorted(wanted)
            return {pid: dict(observed=now.isoformat(), stock=1) for pid in ports}

        with tempfile.TemporaryDirectory() as folder, patch.object(k, "korea", korea):
            k.save(folder, NOW)
            k.save(folder, NOW + timedelta(minutes=5))
            self.assertEqual((asked[0], len(asked[1])), (set(k.PORTS), 5))
            with patch.dict(k.os.environ, PORT_KOREA_DIR=folder):
                self.assertEqual(k.collected(NOW + timedelta(minutes=9), None).keys(), k.PORTS.keys())
                self.assertEqual(k.collected(NOW + timedelta(days=1), None), {})
        self.assertEqual(len(asked), 2)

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
