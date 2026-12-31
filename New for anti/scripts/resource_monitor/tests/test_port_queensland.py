import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1]))
import port_queensland as p

NOW = datetime(2026, 12, 31, 0, 25, tzinfo=timezone.utc)


def stamp(day, hour=8):
    t = datetime(2026, 12, day, hour, tzinfo=p.AEST)
    return f"/Date({int(t.timestamp() * 1000)}+1000)/"


def move(voyage, vessel, day, origin, to, status="RELS", kind=p.BULK):
    return dict(
        VOYAGE_ID=voyage, ID=(voyage, day, to), VESSEL_ID=vessel, MSQ_SHIP_TYPE=kind,
        START_TIME=stamp(day), END_TIME=None, FROM_LOCATION_NAME=origin,
        TO_LOCATION_NAME=to, STATUS_TYPE_CODE=status,
    )


def ship(vessel, berth, port="Hay Point", arrived="Mon 21 Dec 2026 08:00"):
    return dict(ARR_DATE=arrived, BERTH=berth, PORT=port, VESSEL_ID=vessel)


class QueenslandTest(unittest.TestCase):
    def counts(self, moves, vessels=(), pid="port458", days=range(1, 31)):
        found = p.stays(moves, list(vessels))
        return {d for d in days if p.count(found, pid, datetime(2026, 12, d, 12, tzinfo=p.AEST))}

    def test_only_identified_bulk_carriers_at_anchor_count(self):
        ships = [ship(n, "Off Shore Anchorage 01") for n in range(20)]
        ships += [ship(30, "DBCT Berth 1"), ship(31, "Half Tide Tug Harbour")]
        types = {n: p.BULK for n in range(19)} | {19: "TANKER", 30: p.BULK, 31: "TUG"}
        out = p.summarise(ships, types, NOW)["port458"]
        self.assertEqual((out["anchor"], out["inside"], out["unknown"]), (19, 1, 0))
        self.assertEqual(out["elapsed"], 10.1)
        self.assertNotIn("VESSEL_ID", str(out))

    def test_port_is_dropped_when_ship_types_are_missing(self):
        ships = [ship(n, "Fairway Buoy Anchorage", "Gladstone") for n in range(10)]
        types = {n: p.BULK for n in range(9)}
        self.assertEqual(p.summarise(ships, types, NOW), {})

    def test_in_port_time_and_shape_are_checked(self):
        self.assertEqual(p.as_of("10:25 on Dec 31", NOW), NOW)
        late = datetime(2026, 12, 31, 14, 5, tzinfo=timezone.utc)
        self.assertEqual(p.as_of("00:01 on Jan 1", late).year, 2027)
        with self.assertRaises(ValueError):
            p.as_of("09:25 on Dec 31", NOW)
        table = {"MetaData": {"Columns": [{"Name": "PORT"}]}, "Data": [["Hay Point"]]}
        self.assertEqual(p.rows(table, {"PORT"}), [{"PORT": "Hay Point"}])
        with self.assertRaises(ValueError):
            p.rows(table, {"BERTH"})
        with self.assertRaises(ValueError):
            p.rows(dict(table, Data=table["Data"] * p.LIMIT), {"PORT"})

    def test_types_are_read_only_for_weeks_that_are_needed(self):
        asked = []

        class Site:
            def moves(self, start):
                asked.append(str(start))
                found = {"2026-12-31": 1, "2026-12-18": 2}.get(str(start))
                return [move(1, found, 20, "SEA", "DBCT Berth 1")] if found else []

        ships = [ship(1, "x"), ship(2, "x", arrived="Sun 20 Dec 2026 08:00")]
        self.assertEqual(p.ship_types(Site(), ships, NOW), {1: p.BULK, 2: p.BULK})
        self.assertEqual(asked, ["2026-12-31", "2026-12-18"])

    def test_stay_runs_from_anchoring_to_berth(self):
        moves = [
            move(1, 7, 3, "SEA", "Off Shore Anchorage 04", "CLOS"),
            move(1, 7, 9, "Off Shore Anchorage 04", "DBCT Berth 2", "INVC"),
            move(1, 7, 10, "DBCT Berth 2", "SEA", "CANC"),
        ]
        self.assertEqual(self.counts(moves), set(range(3, 9)))
        self.assertEqual(self.counts(moves, pid="port398"), set())
        tug = [dict(m, MSQ_SHIP_TYPE="TUG") for m in moves]
        self.assertEqual(self.counts(tug), set())

    def test_open_stay_takes_its_port_from_the_in_port_list(self):
        moves = [move(1, 7, 25, "SEA", "North Anchorage 14")]
        self.assertEqual(self.counts(moves), set())
        self.assertEqual(self.counts(moves, [ship(7, "x")]), set(range(25, 31)))

    def test_missing_anchoring_record_uses_port_entry_or_is_left_out(self):
        berth = move(2, 7, 9, "North Anchorage 12", "HPS Berth 1")
        entry = move(3, 7, 6, "Blossom", "Hay Point")
        self.assertEqual(self.counts([berth]), set())
        self.assertEqual(self.counts([berth, entry]), {6, 7, 8})

    def test_new_status_code_stops_the_rebuild(self):
        with self.assertRaises(ValueError):
            p.stays([move(1, 7, 3, "SEA", "DBCT Berth 1", "NEW")], [])

    def test_failed_port_keeps_the_previous_list_as_fallback(self):
        import port_regional

        old = {"port458": {"regional": {"kind": "qships", "anchor": 30}}}
        ports = {"port458": {}, "port0": {}}
        fresh = {"port0": {"kind": "qships", "anchor": 6, "observed": NOW.isoformat()}}
        with patch.object(p, "queensland", return_value=fresh):
            port_regional.collect(ports, old, NOW)
        self.assertTrue(ports["port458"]["regional"]["fallback"])
        self.assertEqual(ports["port0"]["regional"]["anchor"], 6)

    def test_rebuilt_history_grades_the_first_day(self):
        import json
        import port_queue as q

        seed = json.loads(q.SEED.read_text())
        for pid in p.PORTS:
            days = [r[0] for r in seed[pid]]
            self.assertEqual(len(days), 95)
            self.assertEqual(days[-1], "2026-12-30")
            # A status code left out of the rebuild empties the older half.
            values = [r[1] for r in seed[pid]]
            self.assertGreater(sum(values[:47]), sum(values[47:]) / 2)
            site = {"regional": dict(kind="qships", at=NOW.isoformat(), observed=NOW.isoformat(), anchor=values[-1])}
            x = q.evaluate(site, {}, *q.facts(pid, site, NOW), seed[pid], "2026-12-31")
            self.assertTrue(x["live"] and x["grade"])
            self.assertEqual((x["n"], x["count"]), (90, values[-1]))


if __name__ == "__main__":
    unittest.main()
