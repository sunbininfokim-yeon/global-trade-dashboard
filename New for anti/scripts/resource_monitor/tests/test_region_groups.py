"""Grouped view: every own facility lands in exactly one place, and names tell regions apart."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PROVINCES = ROOT / "public/data/resource_provinces"
ON = json.loads((PROVINCES / "index.json").read_text(encoding="utf-8"))
NAME = dict(re.findall(r"'([A-Z]{2}-[^']+)': '([^']+)'", (ROOT / "resource-monitor-provinces.js").read_text(encoding="utf-8")))


class RegionGroupTest(unittest.TestCase):
    def test_region_names_are_unique(self):
        """The label rule of resource-monitor-provinces.js: a shared Korean name gets the English one added."""
        for iso in ON:
            props = [f["properties"] for f in json.loads((PROVINCES / f"{iso}.json").read_text(encoding="utf-8"))["features"]]
            codes = {}
            for p in props:
                base = NAME.get(p.get("code")) or p.get("name_ko") or p["name"]
                codes.setdefault(base, {})[p.get("code") or p["name"]] = p["name"]
            self.assertTrue(all(re.search("[가-힣]", n) for n in codes), iso)
            for base, regions in codes.items():
                self.assertEqual(len(set(regions.values())) if len(regions) > 1 else 1, len(regions), (iso, base, regions))


if __name__ == "__main__":
    unittest.main()
