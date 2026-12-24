"""Port depth and ship size limits (port_limits.py)."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from shipping_capacity import port_limits as L


def wpi(name, lon, lat, code=" ", country="Australia", number=1, alt=" ", **values):
    row = {L.WPI_NUMBER: f"{number}.0", "Main Port Name": name, "Alternate Port Name": alt, "UN/LOCODE": code, "Country Code": country,
           "Latitude": str(lat), "Longitude": str(lon), "Harbor Size": "Small", "Facilities - Solid Bulk": "Yes", "Facilities - Oil Terminal": "Unknown"}
    row.update({c: "0.0" for c in (*L.DEPTHS.values(), *L.VESSEL.values(), *L.OFFSHORE.values())})
    cols = {**L.DEPTHS, **L.VESSEL}
    row.update({cols[k]: str(v) for k, v in values.items()})
    return row


def port(pid, name, lon, lat, code=None):
    return {"portid": pid, "name": name, "locode": code, "coordinates": [lon, lat]}


def joined(ports, rows):
    return L.match([("AUS", p) for p in ports], L.prepare(rows))


def built(ports, rows, official=None, sources=None):
    cfg = {"sources": sources or {}, "vessel_classes": [], "ports": official or {}, "review": []}
    return L.build({"countries": [{"iso3": "AUS", "ports": ports}]}, rows, cfg, set(), {})


class Tests(unittest.TestCase):
    def test_zero_is_missing_not_a_depth(self):
        d = built([port("port1", "Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150, -20, "AU ALP", channel=14.0, cargo_pier=16.3)])
        e = d["ports"]["port1"]
        self.assertEqual(e["depth_m"], {"channel": 14.0, "cargo_pier": 16.3})
        self.assertNotIn("max_vessel", e)
        self.assertEqual(e["coded"], ["channel"])
        self.assertEqual(e["facilities"], ["solid_bulk"])

    def test_code_name_and_distance_agree(self):
        found, _ = joined([port("port1", "Port Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150.05, -20, "AUALP"), wpi("Beta", 150, -20, "AU BET")])
        self.assertEqual(found["port1"]["wpi"]["row"]["Main Port Name"], "Alpha")
        self.assertTrue(found["port1"]["locode"])

    def test_a_far_port_with_the_same_code_is_not_joined(self):
        found, review = joined([port("port1", "Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150.4, -20, "AU ALP")])
        self.assertEqual((found, review[0]["code"]), ({}, "too_far"))

    def test_distance_alone_never_joins(self):
        found, review = joined([port("port1", "Alpha", 150, -20)], [wpi("Omega", 150, -20)])
        self.assertEqual((found, review[0]["code"]), ({}, "no_shared_code_or_name"))

    def test_code_and_name_pointing_apart_goes_to_review(self):
        found, review = joined([port("port1", "Alpha", 150, -20, "AU BET")], [wpi("Alpha", 150, -20, "AU ALP"), wpi("Beta", 150, -20.01, "AU BET")])
        self.assertEqual((found, review[0]["code"]), ({}, "several_wpi_ports"))

    def test_one_wpi_port_serves_one_port(self):
        ports = [port("port1", "Alpha", 150, -20, "AU ALP"), port("port2", "Alpha Coal", 150.01, -20)]
        found, review = joined(ports, [wpi("Alpha", 150, -20, "AU ALP")])
        self.assertEqual(list(found), ["port1"])
        self.assertEqual((review[0]["portid"], review[0]["code"]), ("port2", "wpi_port_shared"))

    def test_generic_words_are_not_a_shared_name(self):
        self.assertEqual(L.same_name(L.aliases("Port Marine Terminal"), L.aliases("Oil Terminal Port")), 0)
        self.assertEqual(L.same_name(L.aliases("Basrah Oil Terminal"), L.aliases("Al-Basra Oil Terminal")), 1)

    def test_keying_errors_are_dropped_and_listed(self):
        d = built([port("port1", "Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150, -20, "AU ALP", lng_terminal=399, oil_terminal=138)])
        self.assertEqual(d["ports"]["port1"]["depth_m"], {"oil_terminal": 138})
        self.assertEqual([r["code"] for r in d["review"]], ["implausible_wpi_value"])

    def test_index_against_itself_and_the_port_document(self):
        row = {"terminal": "B1", "item": "max_draft", "value": 19.0, "unit": "m", "raw": "19.0 m", "as_of": "2026", "source_key": "s"}
        d = built([port("port1", "Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150, -20, "AU ALP", cargo_pier=17.1, draft_m=11.8)],
                  {"port1": [row]}, {"s": {"url": "https://example.org/a.pdf"}})
        e = d["ports"]["port1"]
        self.assertEqual((e["max_vessel"]["draft_m"], e["official"][0]["value"]), (11.8, 19.0))
        self.assertEqual(e["official"][0]["url"], "https://example.org/a.pdf")
        self.assertEqual({r["code"] for r in d["review"]}, {"wpi_contradiction", "wpi_vs_official"})

    def test_a_draft_deeper_than_every_berth_is_a_contradiction(self):
        flag = lambda **e: [r["reason"] for r in L.contradictions("port1", {"depth_m": {"cargo_pier": e["pier"]}, "max_vessel": {"draft_m": e["draft"]}})]  # noqa: E731
        self.assertTrue(flag(pier=11.0, draft=20.0))
        self.assertEqual(flag(pier=11.0, draft=14.0), [])
        self.assertEqual(flag(pier=23.2, draft=29.0), [])  # 23.2 or deeper

    def test_offshore_terminal_is_named_as_the_reason(self):
        e = {"depth_m": {"cargo_pier": 17.5, "oil_terminal": 32.0}, "max_vessel": {"draft_m": 17.3}, "max_vessel_offshore": {"draft_m": 25.0}}
        self.assertEqual([r["code"] for r in L.contradictions("port1", e)], ["wpi_offshore_limit"])

    def test_ship_sizes_with_a_lost_digit_are_dropped(self):
        d = built([port("port1", "Alpha", 150, -20, "AU ALP")], [wpi("Alpha", 150, -20, "AU ALP", length_m=33.3, beam_m=48.4, draft_m=14.7)])
        self.assertEqual(d["ports"]["port1"]["max_vessel"], {"draft_m": 14.7})
        self.assertEqual(d["review"][0]["code"], "implausible_wpi_value")

    def test_nearest_of_two_spellings(self):
        found, _ = joined([port("port1", "Fukui", 150, -20, "AU FKJ")], [wpi("Fukui", 150.15, -20, "AU FKJ"), wpi("Fukui Ko", 150.01, -20, "AU FKJ")])
        self.assertEqual(found["port1"]["wpi"]["row"]["Main Port Name"], "Fukui Ko")

    def test_a_nearer_port_that_fits_by_name_blocks_the_join(self):
        found, review = joined([port("port1", "Mumbai-Jawaharlal Nehru", 150, -20, "AU BOM")],
                               [wpi("Mumbai", 150.09, -20, "AU BOM"), wpi("Jawaharlal Nehru Port", 150.03, -20, "AU NSA")])
        self.assertEqual((found, review[0]["code"]), ({}, "several_wpi_ports"))

    def test_a_named_part_does_not_take_the_main_harbour(self):
        found, review = joined([port("port1", "Guangzhou (Nansha)", 150, -20, "AU CAN")], [wpi("Guangzhou", 150.2, -20, "AU CAN")])
        self.assertEqual((found, review[0]["code"]), ({}, "too_far"))
        found, _ = joined([port("port1", "Houston (US-TX)", 150, -20, "AU HOU")], [wpi("Houston", 150.12, -20, "AU HOU")])
        self.assertIn("port1", found)

    def linked(self, links, rows):
        ports = [("AUS", port("port1", "Lionport", 150, -20))]
        w, found, review = L.prepare(rows), *L.match(ports, L.prepare(rows))
        return found, review, L.apply_links(ports, w, links, found, review)

    def test_a_checked_link_joins_and_clears_the_review(self):
        found, review, parts = self.linked({"port1": {"wpi": [[7, "Omega"]]}}, [wpi("Omega", 150, -20.1, number=7)])
        self.assertEqual((found["port1"]["manual"], review, parts), (True, [], {}))

    def test_a_split_port_keeps_its_parts_apart(self):
        rows = [wpi("East", 150, -20.1, number=7), wpi("West", 150, -20.2, number=8)]
        found, _, parts = self.linked({"port1": {"wpi": [[7, "East"], [8, "West"]]}}, rows)
        self.assertEqual((found, len(parts["port1"])), ({}, 2))

    def test_a_link_to_a_renumbered_port_stops_the_run(self):
        with self.assertRaises(ValueError):
            self.linked({"port1": {"wpi": [[7, "Omega"]]}}, [wpi("Delta", 150, -20, number=7)])

    def test_an_unknown_country_name_stops_the_run(self):
        with self.assertRaises(ValueError):
            L.prepare([wpi("Alpha", 150, -20, country="Atlantis")])

    def test_local_file_needs_its_origin(self):
        with self.assertRaises(SystemExit), mock.patch("sys.stderr"):
            L.main(["--wpi-file", "x.csv"])

    def test_deepest_band_means_or_deeper(self):
        entry = {"depth_m": {"oil_terminal": 23.2}, "official": [{"item": "depth", "value": 27.0}]}
        self.assertEqual(L.differences("port1", entry), [])

    def test_official_rows_need_wording_and_date(self):
        row = {"terminal": "B1", "item": "max_draft", "value": 19.0, "unit": "m", "raw": "", "as_of": "2026", "source_key": "s"}
        with self.assertRaises(ValueError):
            L.check_official({"ports": {"port1": [row]}, "sources": {"s": {}}})

    def test_failed_download_keeps_the_old_file(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(L, "fetch_wpi", side_effect=RuntimeError("503")):
            out = Path(tmp) / "x.json"
            out.write_text("old")
            self.assertEqual(L.main(["--output", str(out)]), 1)
            self.assertEqual(out.read_text(), "old")

    def test_maintenance_page_is_not_a_csv(self):
        with self.assertRaises(ValueError):
            L.wpi_csv(b"<!DOCTYPE html><title>Maintenance</title>")

    def test_zip_gives_the_release_date(self):
        rows = [wpi("Alpha", 150, -20)] * 1000
        text = ",".join(f'"{h}"' for h in rows[0]) + "\n" + "\n".join(",".join(f'"{v}"' for v in r.values()) for r in rows)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr(zipfile.ZipInfo("a.csv", (2026, 11, 6, 0, 0, 0)), text)
        parsed, released = L.wpi_csv(buf.getvalue())
        self.assertEqual((len(parsed), released), (1000, "2026-11-06"))

    def test_committed_file(self):
        data = json.loads(L.OUTPUT.read_text(encoding="utf-8"))
        ids = {p["portid"] for c in json.loads(L.PORTS.read_text(encoding="utf-8"))["countries"] for p in c["ports"]}
        classes = {c["id"] for c in json.loads(L.CLASSES.read_text(encoding="utf-8"))["classes"]}
        self.assertLessEqual({c["id"] for c in data["vessel_classes"]}, classes)
        # The port list is refreshed weekly on its own, so a small port may have left it.
        self.assertGreater(len(set(data["ports"]) & ids), 0.9 * len(data["ports"]))
        for e in data["ports"].values():
            for v in (*e.get("depth_m", {}).values(), *e.get("max_vessel", {}).values(), *(r["value"] for r in e.get("official", []))):
                self.assertGreater(v, 0)
        for c in data["vessel_classes"]:
            self.assertIn(c["source_key"], data["sources"])


if __name__ == "__main__":
    unittest.main()
