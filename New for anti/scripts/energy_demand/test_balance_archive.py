import json
import tempfile
import unittest
from pathlib import Path

from balance_outlook import archive_issues
from sources import month_index, month_name


class ArchiveCompleteness(unittest.TestCase):
    def write(self, directory, first, last, skip=()):
        for index in range(month_index(first), month_index(last) + 1):
            if month_name(index) not in skip:
                (directory / f"{month_name(index)}.json").write_text(json.dumps({}))

    def test_partial_cache_is_refused(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, "2019-01", "2026-12", skip={"2021-07"})
            with self.assertRaisesRegex(RuntimeError, "2021-07"):
                archive_issues(directory, "2026-12-10")

    def test_complete_cache_loads(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, "2019-01", "2026-12")
            self.assertIn("2026-12", archive_issues(directory, "2026-12-10")["KOR"])

    def test_issue_not_yet_released(self):
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            self.write(directory, "2019-01", "2026-12")
            issues = archive_issues(directory, "2026-12-05")["KOR"]
            self.assertIn("2026-11", issues)
            self.assertNotIn("2026-12", issues)


if __name__ == "__main__":
    unittest.main()
