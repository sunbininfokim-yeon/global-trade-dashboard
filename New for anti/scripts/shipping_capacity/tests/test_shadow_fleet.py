"""Shadow fleet figures: KSE tracker sentences, CREA rows, OpenSanctions vessels."""

from __future__ import annotations

import unittest
from datetime import date
from pathlib import Path

from shipping_capacity import shadow_fleet as s

SAMPLE = Path(__file__).resolve().parent / "fixtures" / "kse_shadow_tracker_jun26.txt"
TEXT = """Executive Summary
• In May 2026, Russian seaborne exports of crude oil and oil products decreased to 5.8 mb/d, which is -2.5% m-o-m but +1.5% y-o-y. Crude oil
exports increased by 0.1% m-o-m to almost 3.9 mb/d in May and increased by 14% y-o-y. Shadow tankers accounted for 70% of crude oil and 27% of oil products volumes.
• Pacific Ocean ports were the main origin of shadow fleet–transported crude oil, accounting for 43% of all shadow volumes with 1.2 mb/d.
Baltic Sea ports ranked second with 0.9 mb/d and representing a 33% share.
• 142 unique tankers were used for exports of crude oil, of which 71% belonged to the shadow fleet; 194 unique tankers were used for exports
of oil products (42% shadow fleet).
• China and India were the key destinations of shadow fleet-transported crude in May, with 30% and 21% of the total, respectively. However, shipments with an unknown destination accounted for 40% of crude oil
volumes and 37% of oil product volumes.
• The top three flags ... with the Russian flag share rising from 3% in May 2025 to 23% in May 2026.
"""


class KseTest(unittest.TestCase):
    def test_sentences_to_numbers(self):
        f = s.parse_kse(TEXT)
        self.assertEqual(f["data_month"], "2026-05")
        self.assertEqual((f["crude_share"], f["products_share"]), (70, 27))
        self.assertEqual(f["exports_total_mbd"], 5.8)
        self.assertEqual(f["exports_crude_mbd"], 3.9)
        self.assertEqual((f["crude_tankers"], f["crude_tankers_shadow_pct"], f["products_tankers"], f["products_tankers_shadow_pct"]), (142, 71, 194, 42))
        self.assertEqual((f["dest_china_pct"], f["dest_india_pct"]), (30, 21))
        self.assertEqual((f["dest_unknown_crude_pct"], f["dest_unknown_products_pct"]), (40, 37))
        self.assertEqual(f["russian_flag_pct"], 23)
        self.assertEqual((f["origin_pacific_pct"], f["origin_baltic_pct"]), (43, 33))
        self.assertIn("70% of crude oil", f["evidence"]["crude_share"])

    @unittest.skipUnless(SAMPLE.exists(), "probe sample not present")
    def test_real_pdf_text(self):
        f = s.parse_kse(SAMPLE.read_text())
        self.assertEqual(f["data_month"], "2026-05")
        self.assertEqual(f["crude_share"], 70)
        self.assertEqual(f["crude_tankers"], 142)

    def test_file_names(self):
        self.assertEqual(s.kse_month_from_url("https://x/KSE_Shadow_Fleet_Tracker_NOV26.pdf"), "2026-11")
        self.assertEqual(s.kse_month_from_url("https://x/KSE_Shadow_Fleet_Tracker_MAY2026.pdf"), "2026-05")
        self.assertEqual(s.kse_month_from_url("https://x/KSE_Russian_Shadow_Fleet_Tracker_Jul26.pdf"), "2026-07")
        self.assertEqual(s.kse_month_from_url("https://x/russian_shadow_fleet_tracker_november_2026_eng_december_2026.pdf"), "2026-11")
        picked = s.kse_pdfs([[{"date": "2026-12-01", "source_url": "https://x/KSE_Shadow_Fleet_Tracker_NOV26.pdf"},
                              {"date": "2026-12-02", "source_url": "https://x/1920x1080-ukr-tracker.png"}],
                             [{"date": "2026-12-02", "source_url": "https://y/russian_shadow_fleet_tracker_november_2026_eng_december_2026.pdf"}]])
        self.assertEqual(len(picked), 1)
        self.assertTrue(picked[0]["url"].startswith("https://y/"))   # newest upload of the same edition


NEW = """• In October 2026, Russian seaborne oil exports increased to 5.4 mb/d, which is +7.3% m-o-m but -6.2% y-o-y. Shadow fleet exports increased to 3.6 mb/d (+16.5% m-o-m), while exports by the EU-designated fleet increased by 13.8% m-o-m, accounting for 58% of total exports and 86% of shadow fleet volumes. • Russia used 285 unique tankers to export oil, including 184 (65%) shadow ones, of which 143 were EU-designated (50% of the total fleet). • China and India remained the main destinations for both the shadow and EU-designated fleets in October 2026, jointly accounting for 45% and 43% of exports, respectively. From Baltic Sea ports, India and China were also the leading destinations, accounting for 26% and 24% of exports, respectively, while 61% and 63% had unknown destinations."""
JUNE = "• In June 2026, Russian seaborne exports of crude oil and oil products stood at 6.0 mb/d, which is +4.7% m-o-m. Shadow fleet exports remained broadly stable (-0.2% m-o-m), while exports by the EU-designated fleet increased by 5% m-o-m, accounting for 48% of total exports and 89% of shadow fleet volumes. • Russia used 325 unique tankers to export oil, including 176 (54%) shadow fleet tankers, of which 129 were EU-designated (40% of the total fleet)."


class KseNewFormatTest(unittest.TestCase):
    def test_october_2026_layout(self):
        f = s.parse_kse(NEW)
        self.assertEqual(f["data_month"], "2026-10")
        self.assertEqual((f["exports_total_mbd"], f["shadow_exports_mbd"]), (5.4, 3.6))
        self.assertEqual(f["shadow_share_total"], 66.7)
        self.assertEqual((f["eu_designated_share_total"], f["eu_designated_share_of_shadow"]), (58, 86))
        self.assertEqual((f["tankers_total"], f["shadow_tankers"], f["shadow_tankers_pct"], f["eu_designated_tankers"]), (285, 184, 65, 143))
        self.assertEqual((f["dest_china_india_shadow_pct"], f["dest_china_india_eu_pct"]), (45, 43))
        self.assertEqual(f["baltic_unknown_shadow_pct"], 61)

    def test_june_2026_stood_at_and_no_shadow_volume(self):
        f = s.parse_kse(JUNE)
        self.assertEqual(f["exports_total_mbd"], 6.0)
        self.assertNotIn("shadow_exports_mbd", f)
        self.assertEqual(f["shadow_tankers_pct"], 54)

    def test_old_layout_total_share(self):
        f = s.parse_kse(TEXT)   # 3.9 crude at 70%, 1.9 products at 27%
        self.assertEqual(f["shadow_share_total"], round((3.9 * 70 + 1.9 * 27) / 5.8, 1))


class CreaTest(unittest.TestCase):
    def test_rows_by_commodity_and_destination(self):
        rows = [{"commodity": "crude_oil", "destination_iso2": "IN", "value_tonne": 1e6},
                {"commodity": "crude_oil", "destination_iso2": "IN", "value_tonne": 5e5},
                {"commodity_group": "coal", "destination_iso2": "CN", "value_tonne": 2e6},
                {"commodity": "crude_oil", "destination_iso2": "CN", "value_tonne": 0}]
        self.assertEqual(s.parse_crea(rows), {"crude_oil": {"IN": 1.5e6}, "coal": {"CN": 2e6}})

    def test_complete_months(self):
        r = s.month_ranges(3, date(2026, 3, 15))
        self.assertEqual(r, [("2025-12", "2025-12-01", "2025-12-31"), ("2026-01", "2026-01-01", "2026-01-31"), ("2026-02", "2026-02-01", "2026-02-28")])


class SanctionsTest(unittest.TestCase):
    def test_programmes_authorities_and_dates(self):
        rows = [
            {"schema": "Vessel", "program_ids": "AU-VESSELS;CA-SEMA;EU-MARE;EU-RUS;GB-RUS", "sanctions": "2025-05-21;Article 3s(2) ...",
             "dataset": "EU Council Official Journal Sanctioned Entities;UK FCDO Sanctions List;Australian Sanctions Consolidated List", "first_seen": "2025-05-09"},
            {"schema": "Vessel", "program_ids": "US-IRAN", "sanctions": "IRAN-EO13902 - Executive Order 13902 (Iran) - 2026-04-24",
             "dataset": "US OFAC Specially Designated Nationals (SDN) List;US Trade Consolidated Screening List (CSL)", "first_seen": "2026-04-25"},
            {"schema": "Vessel", "program_ids": "US-VEN", "sanctions": "VENEZUELA-EO13884 - 2025-12-10", "dataset": "US OFAC Specially Designated Nationals (SDN) List", "first_seen": ""},
            {"schema": "Person", "program_ids": "US-RUSHAR", "sanctions": "", "dataset": "", "first_seen": ""},
        ]
        out = s.summarize_vessels(rows)
        self.assertEqual(out["vessels"], 3)
        self.assertEqual(out["by_program"], {"russia": 1, "iran": 1, "venezuela": 1})
        self.assertEqual(out["by_authority"]["US"], {"iran": 1, "venezuela": 1})
        self.assertEqual(out["by_authority"]["EU"], {"russia": 1})
        self.assertEqual(out["cumulative"][-1], {"month": "2026-04", "iran": 1, "russia": 1, "venezuela": 1})


if __name__ == "__main__":
    unittest.main()
