import copy
import unittest
from collections import Counter

from build import BORDER_KM, DATA, add_metric, facility, owners, point, shared
from fetch_gem import verify
from geo import World
from validate import load_bundle, validate, validate_record


def square(iso, x):
    ring = [[x, 0], [x+1, 0], [x+1, 1], [x, 1], [x, 0]]
    return dict(id=iso, properties={"name": iso}, geometry=dict(type="Polygon", coordinates=[ring]))


class GeoTests(unittest.TestCase):
    def setUp(self):
        self.world = World(dict(features=[square("AAA", 0), square("BBB", 1), square("ATA", 3)]))

    def check(self, lon, lat, setting="unknown"):
        loc = dict(lon=lon, lat=lat, setting=setting)
        return self.world.check("AAA", loc, BORDER_KM)[0]

    def test_border_order_and_offshore(self):
        self.assertNotIn("ATA", self.world.countries)
        self.assertEqual(self.check(.2, .9), "ok")
        self.assertEqual(self.check(1.001, .9), "mismatch")
        self.assertEqual(self.check(-.08, .5), "near_border")
        self.assertEqual(self.check(-.2, .5), "mismatch")
        self.assertEqual(self.check(-.2, .5, "offshore"), "offshore_ok")
        self.assertEqual(self.check(2.2, .5, "offshore"), "mismatch")
        self.assertIsNone(self.check(None, None))

    def test_no_coord_repair(self):
        audit = {"invalid_coordinates": []}
        p = point({"Latitude": 144.16, "Longitude": -38.3}, audit, "A")
        self.assertIsNone(p["lon"])
        self.assertEqual(audit["invalid_coordinates"][0]["Latitude"], 144.16)
        p = point({"Coordinates": "12.123456, -17.665544"}, audit, "B")
        self.assertEqual((p["lon"], p["lat"]), (-17.66554, 12.12346))


class IngestTests(unittest.TestCase):
    def test_unknown_country_fails_without_fuzzy_match(self):
        with self.assertRaises(KeyError):
            facility("gcmt", "A", "Test", "Saudi arabia", {}, None, None, {},
                     {"Saudi Arabia": "SAU"})

    def test_joint_area(self):
        cross = {"Kuwait": "KWT", "Saudi Arabia": "SAU"}
        self.assertEqual(shared("Wafra Oil Field (Kuwait, Saudi Arabia)", "Kuwait", cross), ["SAU"])
        with self.assertRaises(KeyError):
            shared("Wafra Oil Field (Kuwait, Saudi Arabia)", "Kuwait", {"Kuwait": "KWT"})

    def test_no_implied_share(self):
        self.assertIsNone(owners("unknown"))
        self.assertEqual(owners("A [20%]; B"), [{"name": "A", "share_pct": 20},
                                               {"name": "B", "share_pct": None}])

    def test_metric_year_and_zero(self):
        audit = {"incomplete_metrics": Counter()}
        f = {"source": {"dataset": "test"}, "metrics": []}
        for value, year in [(0, 2020), (45, None), (3, "2017-2019"), ("unknown", 2024)]:
            add_metric(f, "production", value, "Mtpa", year, "Production (Mtpa)", audit)
        self.assertEqual([m["value"] for m in f["metrics"]], [0])

    def test_unknown_release_rejected(self):
        with self.assertRaises(ValueError):
            verify("giomt", b"unexpected release")


class SnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = load_bundle(DATA)

    def test_bundle(self):
        self.assertEqual(validate(self.files)["mismatch"], 202)
        self.assertEqual(len(self.files["country_crosswalk.json"]), 141)

    def test_saudi(self):
        facilities = self.files["countries/SAU.json"]
        fields = [f for f in facilities if f["facility_type"] == "oil_gas_field"]
        self.assertEqual(Counter(f["operator"] for f in fields), {"Saudi Arabian Oil": 29})
        self.assertEqual(len(facilities), 44)
        self.assertEqual(sum(len(f["commodities"]) == 2 for f in fields), 11)
        index = self.files["index.json"]["SAU"]
        self.assertIsNone(index["coal"]["count"])
        self.assertEqual((index["oil"]["field_count"], index["oil"]["both_count"]), (29, 11))
        self.assertEqual((index["oil"]["count"], index["gas"]["count"]), (23, 17))
        self.assertFalse(any(f["geo_check"] in (None, "mismatch") for f in facilities))
        abqaiq = next(f for f in fields if f["id"] == "gem-goget:L100000314119")
        self.assertEqual(abqaiq["location"]["lon"], 49.7841)
        self.assertEqual(abqaiq["metrics"][0], dict(kind="production", value=400000,
                                                    unit="bbl/d", year=2007, basis="oil / production"))
        self.assertEqual(abqaiq["metrics"][1]["basis"], "oil / EUR")
        self.assertEqual(sum("SAU" in f["shared_with"] for f in self.files["countries/KWT.json"]), 7)

    def test_unattributed_metric_rejected(self):
        f = next(r for r in self.files["countries/SAU.json"] if r["metrics"])
        for key in ("basis", "unit", "year"):
            bad = copy.deepcopy(f)
            bad["metrics"][0][key] = None
            with self.assertRaises(ValueError):
                validate_record(bad, "SAU")
        with self.assertRaises(ValueError):
            validate_record(dict(f, source={}), "SAU")
