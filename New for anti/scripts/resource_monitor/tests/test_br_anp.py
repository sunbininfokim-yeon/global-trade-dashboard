import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import br_anp as B  # noqa: E402
import site_fixes  # noqa: E402

SITES = {f["id"]: f for f in json.loads(B.GEM.read_text(encoding="utf8"))}
DOC = json.loads(B.OUT.read_text(encoding="utf8"))
HEAD = ("[Ano],[Mês/Ano],[Estado],[Campo],[Poço],[Ambiente],[Instalação],[Produção de Óleo (m³)],[Produção de Condensado (m³)],"
        "[Produção de Gás Associado (Mm³)],[Produção de Gás Não Associado (Mm³)],[Injeção de Gás Carbônico (Mm³)]")


def read(*lines):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "wells.csv"
        p.write_text("\n".join([HEAD, *lines]), encoding="utf-8-sig")
        return B.one(p)


class Files(unittest.TestCase):
    def test_a_line_quoted_whole_is_still_read(self):
        got = read('"2019,01/2019,Alagoas,PARU,4-ALS-39-AL,Mar,X,0,""1.624,5"",0,2,"')[0]
        self.assertEqual(got["PARU"]["2019-01"], [0, 1624.5, 0, 2, None])

    def test_month_names_and_blanks(self):
        got = read('2025,nov/2025,Bahia,CEXIS,7-X-1-BA,Terra,X,5,,,,')[0]
        self.assertEqual(got["CEXIS"]["2025-11"], [5, None, None, None, None])

    def test_a_well_listed_in_two_states_counts_once(self):
        a = "2020,01/2020,Bahia,FAZENDA BELÉM,7-FZB-1-CE,Terra,X,9,0,0,0,"
        got, other, _ = read(a, a.replace("Bahia", "Ceará"))
        self.assertEqual((got["FAZENDA BELEM CE"]["2020-01"][0], other), (9, 1))

    def test_a_short_or_repeated_row_stops_the_run(self):
        row = "2020,01/2020,Bahia,CEXIS,7-X-1-BA,Terra,X,9,0,0,0,"
        for lines in ((row + "1,2",), (row, row)):
            with self.assertRaises(ValueError):
                read(*lines)

    def test_same_file_name_in_two_years_stays_apart(self):
        self.assertNotEqual(B.local("https://x/pt/2022/a.csv"), B.local("https://x/pt/2023/a.csv"))

    def test_merger_needs_later_output_elsewhere(self):
        self.assertEqual(B.moved({"w": {"A": ("2010-01", "2019-04"), "B": ("2019-05", "2026-01")}, "v": {"C": ("2010-01", "2019-04")}}), {"A": "B"})


class Records(unittest.TestCase):
    def test_a_producing_stage_needs_recent_output(self):
        for r in [*DOC["fields"].values(), *DOC["extra"].values()]:
            if r.get("stage") == "operating":
                self.assertGreaterEqual(r["last_output"], f"{int(DOC['output_through'][:4]) - 1}{DOC['output_through'][4:]}")
            if "merged" in r:
                self.assertNotIn(r.get("stage"), ("ended", "operating"))

    def test_national_total_is_the_published_scale(self):
        # Contracts named ECO are already inside their field.
        eco = {k for k, f in SITES.items() if B.key(f["name"]).endswith(" ECO")}
        rows = [r for k, r in DOC["fields"].items() if k not in eco] + [*DOC["extra"].values()]
        liquid = sum((y[2] or 0) + (y[3] or 0) for r in rows for y in r.get("annual", []) if y[0] == 2024)
        self.assertAlmostEqual(liquid * B.BARREL / 366 / 3.36e6, 1, delta=0.02)

    def test_the_moved_point_is_published(self):
        for uid, fix in site_fixes.BR.items():
            self.assertEqual((SITES[uid]["location"]["lon"], SITES[uid]["location"]["lat"]), fix["point"])


if __name__ == "__main__":
    unittest.main()
