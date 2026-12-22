from copy import deepcopy
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

from fetch_gem import DATA, SOURCES, verify
import latin_materials as lm
from regional import LATAM


class MaterialsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((DATA / "latin_primary.json").read_bytes())
        cls.shards = {iso: json.loads(path.read_bytes()) for iso in LATAM
                      if (path := DATA / "countries" / (iso + ".json")).exists()}

    def test_lithium_units_missing_and_parallel_series(self):
        li = self.doc["lithium"]
        self.assertEqual(li["annual"]["unit"], "Tn LCE")
        projects = li["annual"]["projects"]
        self.assertIsNone(projects["FÉNIX"]["facility_id"])
        self.assertEqual(projects["CAUCHARÍ OLAROZ"]["years"]["2022"], {"value": None, "raw": "-"})
        self.assertEqual(projects["SALAR DE OLAROZ"]["years"]["2023"]["value"], 17758)
        self.assertEqual(li["quarterly"]["periods"]["2025-Q3"]["value"], 8300)
        actual = li["issuer_quarterly"]["periods"]
        self.assertEqual([actual[k]["value"] for k in sorted(actual)],
                         [7184, 8510, 8332, 9685, 9660, 9280, 9550])
        for item in actual.values():
            self.assertEqual(SOURCES[item["source_key"]]["review_mode"], "manual_edgar")
        bad = deepcopy(self.doc)
        bad["lithium"]["quarterly"]["periods"]["2025-Q3"]["value"] = 8332
        with self.assertRaisesRegex(ValueError, "lithium"):
            lm.validate(bad, self.shards)

    def test_treo_is_not_processing_capacity(self):
        ree = self.doc["rare_earths"]
        self.assertEqual(ree["years"], {"2024": 150, "2025": 40})
        self.assertEqual(ree["unit"], "t TREO")
        self.assertIsNone(ree["facility_id"])
        bad = deepcopy(self.doc)
        bad["rare_earths"]["facility_id"] = "BRA0288"
        with self.assertRaisesRegex(ValueError, "TREO"):
            lm.validate(bad, self.shards)

    def test_disclosures_and_corporate_events(self):
        data = self.doc["refinery_equity"]
        self.assertEqual(len(data["sites"]), 61)
        self.assertEqual(len(data["issuer_disclosures"]), 3)
        self.assertNotIn("ct:3143728", data["issuer_disclosures"])
        self.assertTrue(all(r["ownership"] == "wholly_owned" for r in data["issuer_disclosures"].values()))
        company = self.doc["corporate_history"]["ct:3143728"]
        self.assertEqual([s["share_pct"] for s in company["shareholders"]], [50, 50])
        self.assertEqual(company["subsequent_event"]["share_pct"], 100)
        self.assertIsNone(self.doc["corporate_history"]["ct:712279"]["share_pct"])
        bad = deepcopy(self.doc)
        bad["refinery_equity"]["sites"]["ct:3143728"]["direct_share_pct"] = 100
        with self.assertRaisesRegex(ValueError, "direct refinery"):
            lm.validate(bad, self.shards)

    def test_refinery_identity_and_last_ownership_edge(self):
        header = ("source_id,iso3_country,source_name,source_sector,source_subsector,"
                  "overall_share_percent,ownership_path\n")
        row = ("3143723,ARG,YPF la Plata Refinery,fossil-fuel-operations,oil-and-gas-refining,"
               ",A [100%] B [unknown %]\n")
        result = lm.equity((header + row).encode(), self.shards)
        self.assertIsNone(result["sites"]["ct:3143723"]["direct_share_pct"])
        for old, new in [("unknown %", "50%"), ("ARG", "BRA"), ("Plata", "Plato"), (",,A", ",80,A")]:
            with self.assertRaisesRegex(ValueError, "review|Review"):
                lm.equity((header + row.replace(old, new)).encode(), self.shards)

    def test_export_scope_and_digest(self):
        pin = dict(SOURCES["ct_refinery_equity"], bytes=3)

        def archive(region):
            out = BytesIO()
            with ZipFile(out, "w") as z:
                z.writestr(pin["member"], b"abc")
                z.writestr("README.txt", f"Dataset version: {pin['release']}\nkind: ownership\n"
                           f"sector_subsectors: {lm.SECTOR}/{lm.SUBSECTOR}\nregions: {region}\n"
                           f"Data file: {pin['member']}\n")
            return out.getvalue()

        self.assertEqual(lm.ownership_csv(archive("(none)"), pin), b"abc")
        with self.assertRaisesRegex(ValueError, "scope"):
            lm.ownership_csv(archive("ARG"), pin)
        with self.assertRaisesRegex(ValueError, "SHA256"):
            verify("ct_refinery_equity", b"abc")
