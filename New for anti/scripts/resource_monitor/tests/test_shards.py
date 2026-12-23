"""Facility files split into a list file and detail parts."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build
from build import encode
import cis_draft
from fetch_gem import DATA
import gem_draft
import shards


class ShardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        names = [p for iso in shards.SPLIT for p in
                 [DATA / f"countries/{iso}.json", *(DATA / shards.FOLDER / iso).glob("*.json")]]
        cls.raw = {p.relative_to(DATA).as_posix(): p.read_bytes() for p in names}
        cls.files = {name: json.loads(raw) for name, raw in cls.raw.items()}
        cls.whole = shards.join(cls.files)

    def test_published_files_are_the_split_of_whole_records(self):
        again = {name: encode(name, obj) for name, obj in shards.split(self.whole).items()}
        self.assertEqual(again, self.raw)
        for rows in self.whole.values():
            self.assertTrue(all({"owners", "metrics", "source"} <= r.keys() for r in rows))

    def test_folder_holds_only_expected_parts(self):
        found = {p.relative_to(DATA).as_posix() for p in (DATA / shards.FOLDER).rglob("*") if p.is_file()}
        self.assertEqual(found, {n for n in self.raw if n.startswith(shards.FOLDER)})

    def test_other_countries_keep_whole_records(self):
        for path in (DATA / "countries").glob("*.json"):
            if path.stem not in shards.SPLIT:
                self.assertTrue(all("source" in r for r in json.loads(path.read_bytes())), path.stem)
                self.assertLess(path.stat().st_size, shards.LIST_LIMIT)

    def test_list_values(self):
        metric = lambda **k: dict(kind="production", value=1, unit="t", year=2020, basis="x") | k
        rows = [metric(commodity="gold"), metric(commodity="copper", year=2021), metric(commodity="gold", year=2022),
                metric(commodity="gold", year=2022, value=2), metric(kind="reserves", year=2023),
                metric(basis="Oil / actual", year=2019), metric(basis="gas / actual", year=2018)]
        self.assertEqual(shards.list_metrics({"metrics": rows}), [rows[1], rows[2], rows[5], rows[6]])

    def test_mismatched_files_stop(self):
        iso = "USA"
        name = f"countries/{iso}.json"
        uid = self.files[name][0]["id"]
        place = f"{shards.FOLDER}/{iso}/{shards.part(uid, shards.SPLIT[iso]):02}.json"
        for change, message in (
                (lambda f: f[place].pop(uid), "without detail"),
                (lambda f: f[name].pop(0), "without facility"),
                (lambda f: f.pop(place), "Missing facility detail"),
                (lambda f: f.update({f"{shards.FOLDER}/{iso}/99.json": {}}), "Unexpected"),
                (lambda f: f[name][0].update(metrics=[{"kind": "production"}]), "differs")):
            files = {k: deepcopy(v) if k in (name, place) else v for k, v in self.files.items()}
            change(files)
            with self.assertRaisesRegex(ValueError, message):
                shards.join(files)

    def test_stages_write_the_published_files(self):
        """Every stage hands over whole records and must write the committed bytes."""
        whole = shards.load(DATA)
        for module in (cis_draft, gem_draft):
            with TemporaryDirectory() as temp, patch.object(module, "stage", side_effect=lambda *a: (
                    whole if module is cis_draft else (whole, {}))), redirect_stdout(StringIO()) as text:
                with patch("sys.argv", ["stage"]):
                    module.main()
                self.assertIn("0 differences", text.getvalue())
                with patch("sys.argv", ["stage", "--write-draft"]), patch.object(module, "DATA", Path(temp)):
                    module.main()
                self.check_copy(Path(temp))
        with TemporaryDirectory() as temp, patch.object(build, "generate", return_value=whole), \
                patch("sys.argv", ["build", "--draft", "--output", temp]), redirect_stdout(StringIO()):
            build.main()
            self.check_copy(Path(temp))

    def check_copy(self, folder):
        names = {p.relative_to(DATA) for p in DATA.rglob("*.json")}
        self.assertEqual({p.relative_to(folder) for p in folder.rglob("*.json")}, names)
        for name in names:
            self.assertEqual((folder / name).read_bytes(), (DATA / name).read_bytes(), name)

    def test_page_uses_the_same_hash(self):
        self.assertEqual([shards.part(x, 2 ** 32) for x in ("", "a", "foobar")], [0x811C9DC5, 0xE40C292C, 0xBF9CF968])
        code = (DATA.parents[2] / "resource-monitor.js").read_text()
        body = re.search(r"const facilityPart = .*?\n    };", code, re.S).group(0)
        for token in ("0x811c9dc5", "0x01000193", "Math.imul", ">>> 0"):
            self.assertIn(token, body)


if __name__ == "__main__":
    unittest.main()
