import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build as B  # noqa: E402


class OwnersTest(unittest.TestCase):
    def test_published_file_is_current(self):
        self.assertEqual(json.loads(B.OUT.read_text(encoding="utf-8")), json.loads(json.dumps(B.build())))

    def test_every_row_can_be_checked(self):
        for fid, x in B.build()["facilities"].items():
            self.assertTrue(x["source"]["url"].startswith("https://") and x["source"]["publisher"] and x["as_of"], fid)
            self.assertIn(x["basis"], ("report", "search"))


if __name__ == "__main__":
    unittest.main()
