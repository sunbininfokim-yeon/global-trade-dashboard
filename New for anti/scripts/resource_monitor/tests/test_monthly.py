import json
import math
import sys
import unittest
from collections import Counter

from fetch_gem import DATA, HERE, SOURCES, verify
from regional import MENA, SEA, LATAM, AFRICA, RUSSIA, OCEANIA, CIS, UKRAINE, MONGOLIA, NORTHEAST_ASIA
sys.path.insert(0,str(HERE.parent/"wells"))
import volumes
from expand import dms

ROOT = DATA.parent


def read(path):
    return json.loads((ROOT/path).read_bytes())


class Monthly(unittest.TestCase):
    def test_country_series(self):
        m = read("energy_production/monthly_v1.json")
        self.assertEqual(m["url"],SOURCES["monthly_eiao"]["download"])
        self.assertEqual(m["unit"], "thousand barrels per day")
        data = m["countries"]
        self.assertEqual([len(set(a)&data.keys()) for a in (MENA+("SAU",),SEA,LATAM,AFRICA,RUSSIA,OCEANIA,CIS,UKRAINE,MONGOLIA,NORTHEAST_ASIA)], [19,11,42,52,1,16,10,1,1,5])
        seen = set()
        for iso, series in data.items():
            self.assertEqual(max(series), {"PNG": "2019-12", "UZB": "2016-12"}.get(iso, "2026-08"))
            for month,(value,raw,n) in series.items():
                self.assertRegex(month,r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
                self.assertTrue(math.isfinite(value) and value>=0 and value==float(raw))
                self.assertNotIn(n,seen)
                seen.add(n)
        self.assertEqual(len(seen),38475 + 2690 + 640 + 912 + 1504 + 1940 + 11144)
        self.assertEqual(data["SAU"]["2026-08"][1],"6510.0000000000")

    def test_anp_sources_and_distinct_units(self):
        info = read("wells/BRA/index.json")
        self.assertEqual(len(info["volume_columns"]),5)
        seen = set()
        hist = Counter()
        for k,n in info["shards"].items():
            self.assertLess((ROOT/"wells/BRA"/k).stat().st_size, 3000000)
            for r in read("wells/BRA/"+k):
                area = {"offshore":"M","onshore":"T"}[r["location"]["setting"]]
                self.assertFalse(r["volumes"].keys() & r["monthly"].keys())
                for month,(row,*values) in r["volumes"].items():
                    file = info["volume_sources"][area][month]
                    self.assertEqual(info["inputs"][file]["url"], volumes.PREFIX+volumes.INPUTS[file])
                    self.assertNotIn((file,row),seen)
                    seen.add((file,row))
                    self.assertTrue(len(values)==4 and any(x is not None for x in values))
                    self.assertTrue(all(x is None or math.isfinite(x) and x>=0 for x in values))
                    hist[area,month] += 1
                if r["name"]=="1-BRSA-313D-AL":
                    self.assertEqual(r["volumes"]["2026-01"],[2,362.8,0,14.724,0])
        self.assertEqual(len(seen),239822)
        self.assertEqual((hist["M","2026-10"],hist["T","2026-09"]),(340,6036))
        self.assertNotIn(("T","2026-10"),hist)
        by_state = read("energy_production/BRA_states_v1.json")["series"]
        for src in by_state.values():
            self.assertEqual(len(src["states"]),11)
            for state in src["states"].values():
                for seq in state.values():
                    self.assertEqual(set(seq),set(info["volume_sources"]["M"]))
                    self.assertNotIn("2026-11",seq)

    def test_colombian_inventory(self):
        index = read("wells/SGC/index.json")
        seen = set()
        for file,n in index["shards"].items():
            rows = read("wells/SGC/"+file)
            self.assertEqual(len(rows),n)
            for r in rows:
                self.assertTrue(file.startswith(r["country_iso3"]+"/"))
                self.assertIn(r["geo_check"],("ok","near_border"))
                self.assertTrue(-180<=r["location"]["lon"]<=180 and -90<=r["location"]["lat"]<=90)
                self.assertIsNone(r["owners"])
                self.assertIn("monthly_co"+str(r["source_page"]),SOURCES)
                self.assertNotIn(r["id"],seen)
                seen.add(r["id"])
        self.assertEqual(len(seen),24834)
        extra = index["excluded"]
        excluded = extra["geometry_attribute_conflict"]+[r["fid"] for r in extra["mismatch"]]
        self.assertFalse(seen.intersection("sgc:"+str(x) for x in excluded))
        self.assertEqual(len(set(excluded))+len(seen),index["records"])

    def test_thailand_datum_gate(self):
        t = read("wells/THA/index.json")
        self.assertFalse(t["map_ready"])
        self.assertEqual(sum(t["shards"].values()),13098)
        seen = set()
        for file,n in t["shards"].items():
            for block,name,lat,lon,area,refs in read("wells/THA/"+file):
                self.assertTrue(dms(lat,90) and dms(lon,180) and refs)
                self.assertNotIn((block,name),seen)
                seen.add((block,name))
        self.assertFalse(dms("09 60 60",90))

    def test_catalogue_detection(self):
        links = "".join(f'<a href="{volumes.PREFIX}{s}">' for s in volumes.INPUTS.values())
        verify("monthly_brindex",links.encode())
        with self.assertRaises(ValueError):
            verify("monthly_brindex",(links+f'<a href="{volumes.PREFIX}pt/2027/1.csv">').encode())
