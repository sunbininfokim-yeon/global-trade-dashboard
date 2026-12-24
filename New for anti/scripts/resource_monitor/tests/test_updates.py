import copy
import json
import unittest

from fetch_gem import DATA
import updates

SOURCE = dict(title="Annual report", publisher="Company", url="https://example.com/a.pdf")
SITE = dict(id="icmm:ICMM1", iso3="KAZ", status="operating", status_as_of="2025-12", source=SOURCE, production=[
    dict(commodity="copper", value=1.5, unit="kt", year=2025, reporting_period=None, basis="contained", scope="mine")],
    reserves=[dict(kind="reserves", commodity="copper", value=2, unit="Mt", quantity="ore", grade=None, category="proven",
                   standard="JORC", as_of="2025-12", basis="100%", scope="mine")])


def bundle(**site):
    return dict(schema_version="region_updates_v1", region="cis", facilities=[{**copy.deepcopy(SITE), **site}], power_plants=[],
                power_fuel=[], not_confirmed=[])


class UpdatesTests(unittest.TestCase):
    def run_check(self, data):
        updates.check("cis", data, {"icmm:ICMM1": "KAZ"}, {})

    def test_published_files_and_index(self):
        # index() checks every regional file against the published facilities and power plants.
        self.assertEqual(updates.index(), json.loads((DATA / updates.FOLDER / updates.INDEX).read_bytes()))

    def test_accepts_a_sound_record(self):
        self.run_check(bundle())

    def test_rejects_unknown_site_and_wrong_country(self):
        for change in (dict(id="icmm:ICMM2"), dict(iso3="UZB"), dict(iso3="USA"), dict(status="unknown"), dict(source={})):
            with self.assertRaises((ValueError, KeyError)):
                self.run_check(bundle(**change))

    def test_reserves_need_date_standard_and_kind(self):
        for change in (dict(as_of=None), dict(standard=""), dict(kind="reserve"), dict(quantity="metal"), dict(value=0)):
            with self.assertRaises(ValueError):
                self.run_check(bundle(reserves=[{**SITE["reserves"][0], **change}]))

    def test_capacity_and_guidance_are_not_output(self):
        for basis in ("설계 능력", "2026 guidance", "nameplate capacity"):
            with self.assertRaises(ValueError):
                self.run_check(bundle(production=[{**SITE["production"][0], "basis": basis}]))


if __name__ == "__main__":
    unittest.main()
