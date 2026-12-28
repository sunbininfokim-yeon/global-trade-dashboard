import json
import unittest

from shipping_capacity import korea_coal as k

DATA = json.loads(k.OUTPUT_PATH.read_text(encoding="utf-8"))
LANES = {l["key"]: l for l in DATA["lanes"]}


class KoreaCoalTest(unittest.TestCase):
    def test_every_loading_port_reaches_every_discharge_port(self):
        for o in DATA["origins"]:
            for p in o["ports"]:
                for d in DATA["discharge"]:
                    self.assertGreater(LANES[f"{p['id']}|{d['id']}"]["distance_nm"], 200)

    def test_all_named_origins_have_customs_tonnage(self):
        year = DATA["years"][0]
        for iso3 in ("AUS", "IDN", "RUS", "CHN", "ZAF", "MOZ", "COL"):
            self.assertGreater(next(o for o in DATA["origins"] if o["iso3"] == iso3)["import_t"][year], 0, iso3)
        self.assertAlmostEqual(DATA["total_t"][year], sum(o["import_t"][year] for o in DATA["origins"]) + DATA["other_t"][year], delta=20)

    def test_capesize_ways_avoid_the_canals(self):
        ways = [l for l in DATA["lanes"] if "#" in l["key"]]
        self.assertTrue(ways)
        for lane in ways:
            self.assertFalse({"panama", "suez"} & set(lane["corridors"]))
            self.assertGreater(lane["distance_nm"], LANES[lane["key"].split("#")[0]]["distance_nm"])

    def test_geography_makes_sense(self):
        d = lambda a, b: LANES[f"{a}|{b}"]["distance_nm"]
        self.assertLess(d("AU_HAY", "KR_GWY"), d("AU_NEW", "KR_GWY"))
        self.assertLess(d("RU_VOS", "KR_DHE"), d("RU_VOS", "KR_DJN"))
        self.assertLess(d("ID_SAM", "KR_GWY"), d("AU_ABB", "KR_GWY"))


if __name__ == "__main__":
    unittest.main()
