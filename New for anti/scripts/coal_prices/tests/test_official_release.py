import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect


URL = "https://www.esdm.go.id/id/media-center/arsip-berita/hba-desember"
HTML = """
<meta content="berlaku pada 15-30 November 2026">
<p>Rincian HBA berlaku pada 1-14 Desember 2026:</p>
<p>HBA (6.322 kcal/kg GAR): USD 136,01 per ton</p>
<p>HBA I (5.300 kcal/kg GAR): USD 103,40 per ton</p>
<p>HBA II (4.100 kcal/kg GAR): USD 75,52 per ton</p>
<p>HBA III (3.400 kcal/kg GAR): USD 51,57 per ton</p>
"""


class OfficialReleaseTests(unittest.TestCase):
    def test_all_four_grades_and_exact_effective_window_are_required(self):
        row = collect.parse_esdm_release(HTML, URL)
        self.assertEqual((row["start"], row["end"]), ("2026-12-01", "2026-12-14"))
        self.assertEqual([v["usd_per_t"] for v in row["grades"]], [136.01, 103.4, 75.52, 51.57])
        with self.assertRaisesRegex(collect.SourceError, "release_period_invalid"):
            collect.parse_esdm_release(HTML.replace("1-14", "1-15"), URL)
        with self.assertRaisesRegex(collect.SourceError, "release_grades_missing"):
            collect.parse_esdm_release(HTML.replace("3.400", "3.410"), URL)

    def test_ministry_release_recovers_a_blocked_decree_catalogue(self):
        archive = f'<a href="{URL}">Harga Batu Bara Acuan Desember</a>'

        def get(url):
            if url.startswith(collect.ESDM_RELEASES):
                return archive.encode()
            if url == URL:
                return HTML.encode()
            raise collect.SourceError("http_403")

        out = collect.fetch_hba_with_releases({}, date(2026, 12, 3), get, 0)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["latest_end"], "2026-12-14")
        self.assertEqual(out["periods"][-1]["source_kind"], "official_release")

    def test_archive_does_not_discover_third_party_domains(self):
        anchors = f'<a href="https://example.org/id/media-center/arsip-berita/hba">HBA</a><a href="{URL}">HBA</a>'
        self.assertEqual(collect.esdm_release_links(anchors), [URL])
