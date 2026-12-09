import json
import tempfile
import unittest
from pathlib import Path

from balance_outlook import archive_issues


class ArchiveCompleteness(unittest.TestCase):
    def write(self, directory, years):
        for year in years:
            (directory / f"{year}-11.json").write_text(json.dumps({}))

    def test_partial_cache_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, [2019, 2020])
            with self.assertRaisesRegex(RuntimeError, "2021-11"):
                archive_issues(directory, "2026-12-05")

    def test_complete_cache_loads(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, range(2019, 2027))
            self.assertIn("2026-11", archive_issues(directory, "2026-12-05")["KOR"])

    def test_november_issue_not_yet_released(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, range(2019, 2026))
            self.assertNotIn("2026-11", archive_issues(directory, "2026-11-05")["KOR"])


if __name__ == "__main__":
    unittest.main()
