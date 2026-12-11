"""Offline: rows as the October 2026 workbooks were read on an Actions runner (2026-12-11)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import build  # noqa: E402

JISF = {
    "Iron & Steel": [
        ["Iron & Steel Production\nthousand metric tons", "", "", "", "", "", "", "", ""],
        ["", "", "Oct-2026", "", "Sep-2026", "Year to date (CY)", "", "Year to date (FY)", ""],
        ["", "Volume", "Oct-2026/\nSep-2026\n(%)", "Oct-2026/2025\n(%)", "", "", "", "", ""],
        ["", "", "", "", "", "Jan-2026～", "", "Apr-2026～", ""],
        ["", "", "", "", "", "Volume", "2026/2025\n(%)", "Volume", "FY2026/2025\n(%)"],
        ["Pig Iron Production", 4787.8, 106.8, 98.7, 4483.1, 48628.1, 99.6, 34186.8, 100.6],
        ["Crude Steel Production", 6698.1, 106.5, 97.7, 6290.4, 66967.9, 99.5, 46918.7, 100.0],
        ["(Electric arc furnace)", 1842.2, 108.0, 102.8, 1705.8, 17460.8, 100.4, 12209.9, 100.9],
    ],
    "Steel Products": [
        ["Steel Production\nthousand metric tons", "", "", "", "", "", "", "", "", ""],
        ["", "", "", "Oct-2026", "", "Sep-2026", "Year to date (CY)", "", "Year to date (FY)", ""],
        ["Sections", "Wide flange beams", 245.5, 97.0, 108.7, 253.1, 2434.8, 106.0, 1694.2, 106.4],
        ["Bars", "Heavy", 26.5, 153.5, 160.4, 17.3, 207.0, 108.6, 144.2, 110.3],
        ["", "Light", 528.5, 106.6, 89.9, 495.8, 5046.2, 93.4, 3567.0, 94.1],
        ["Hot-rolled sheet & plate", "Heavy plate", 683.6, 106.0, 103.4, 645.0, 6728.0, 103.2, 4725.3, 103.7],
        ["Hot-rolled wide strip", "", 2602.3, 99.2, 89.3, 2622.3, 28326.4, 96.8, 19760.5, 96.7],
        ["Galvanized sheets", "", 674.0, 101.7, 101.9, 663.1, 6815.5, 101.2, 4758.0, 100.8],
        ["Ordinary hot steel pipes & tubes", "Welded pipes & tubes", 239.9, 103.0, 93.6, 233.0, 2328.8, 99.7, 1650.2, 101.5],
    ],
}

YEARS = ["Especificação\nSpecification", 2025.0] + [""] * 11 + [2026.0] + [""] * 9
MONTHS = [""] + ["Jan\nJan", "Fev\nFeb", "Mar\nMar", "Abr\nApr", "Mai\nMay", "Jun\nJun", "Jul\nJul", "Ago\nAug", "Set\nSep", "Out\nOct", "Nov\nNov", "Dez\nDez"] + \
    ["Jan\nJan", "Fev\nFeb", "Mar\nMar", "Abr\nApr", "Mai\nMay", "Jun\nJun", "Jul\nJul", "Ago\nAug", "Set\nSep", "Out\nOct"]
row = lambda label, base: [label] + [base + i for i in range(22)]
ACO = {"Perfomance Mensal-Monthly": [
    ["Siderurgia Brasileira / Brazilian Steel Industry"], ["Comparativo Performance Mensal"], [""],
    YEARS, MONTHS, [""], ["Produção / Production"],
    row("Aço Bruto / Crude Steel", 2700), row("Laminados / Rolled Products", 2000), row("Planos / Flat Products", 1200),
    row("Longos / Long Products", 800), row("Placas / Slabs", 400),
    row("Vendas Internas / Domestic Sales", 1900), row("Laminados / Rolled Products", 1850),
    ["Comércio Exterior / Foreign Trade"], ["Exportações / Exports"], row("Laminados / Rolled Products", 300),
    row("Placas / Slabs", 500), row("Total (Mil t / Thousand Tonnes)", 900), row("(US$ Milhões / US$ Millions)", 550),
    ["Importações / Imports"], row("Laminados / Rolled Products", 270), row("Planos / Flat Products", 140),
    row("Longos / Long Products", 130), row("Total (Mil t / Thousand Tonnes)", 280),
]}


class JisfTests(unittest.TestCase):
    def test_rows(self):
        jp = build.parse_jisf(JISF)
        self.assertEqual(jp["month"], "2026-10")
        r = jp["rows"]
        self.assertEqual(r["crude_steel"], {"label_ko": "조강", "kt": 6698.1, "mom_pct": 6.5, "yoy_pct": -2.3, "ytd_kt": 66967.9, "ytd_yoy_pct": -0.5})
        self.assertEqual(r["heavy_plate"]["kt"], 683.6)
        self.assertEqual(r["bars_light"]["kt"], 528.5)
        self.assertEqual(r["welded_pipe"]["yoy_pct"], -6.4)
        self.assertEqual(r["h_beams"]["yoy_pct"], 8.7)

    def test_layout_change_raises(self):
        with self.assertRaises(ValueError):
            build.parse_jisf({"x": [["nothing"]]})


class AcoTests(unittest.TestCase):
    def test_series(self):
        br = build.parse_aco(ACO)
        self.assertEqual(br["month"], "2026-10")
        s = br["series"]
        self.assertEqual(s["production.crude_steel"][-1], {"month": "2026-10", "value": 2721.0})
        self.assertEqual(len(s["production.crude_steel"]), 13)
        self.assertEqual(s["production.crude_steel"][0]["month"], "2025-10")
        self.assertEqual(s["exports.total_kt"][-1]["value"], 921.0)
        self.assertEqual(s["exports.total_usd_m"][-1]["value"], 571.0)
        self.assertEqual(s["imports.total_kt"][-1]["value"], 301.0)
        self.assertEqual(s["imports.flat"][-1]["value"], 161.0)
        self.assertEqual(s["domestic_sales.rolled"][-1]["value"], 1871.0)
        self.assertNotIn("exports.rolled", s)


if __name__ == "__main__":
    unittest.main()
