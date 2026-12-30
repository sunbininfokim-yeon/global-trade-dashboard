"""Grouped view: every own facility lands in exactly one place, and names tell regions apart."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ON = re.findall(r"'([A-Z]{3})'", re.search(r"const ON = new Set\(\[(.*?)\]\)", (ROOT / "resource-monitor-regions.js").read_text(encoding="utf-8")).group(1))
NAME = dict(re.findall(r"'([A-Z]{2}-[^']+)': '([^']+)'", (ROOT / "resource-monitor-provinces.js").read_text(encoding="utf-8")))


class RegionGroupTest(unittest.TestCase):
    def test_region_names_are_unique(self):
        for iso in ON:
            props = [f["properties"] for f in json.loads((ROOT / f"public/data/resource_provinces/{iso}.json").read_text(encoding="utf-8"))["features"]]
            names = [NAME.get(p.get("code")) or p.get("name_ko") or p["name"] for p in props]
            self.assertEqual(sorted({n for n in names if names.count(n) > 1}), [], iso)
            self.assertTrue(all(re.search("[가-힣]", n) for n in names), iso)
            codes = [p.get("code") or p["name"] for p in props]
            self.assertEqual(len(codes), len(set(codes)), iso)


if __name__ == "__main__":
    unittest.main()
