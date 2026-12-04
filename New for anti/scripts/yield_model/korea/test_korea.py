from datetime import date

import pandas as pd

from korea import kosis_rice
from korea.collect import current_season
from korea.regions import ALL, _rice


def test_parse_and_region_yield(tmp_path):
    rows = []
    for year, code, area, prod in [(2025, "35", 100.0, 520.0), (2025, "36", 300.0, 1500.0),
                                   (2025, "24", 10.0, 50.0), (2026, "35", 100.0, 500.0)]:
        rows += [{"C1": code, "C1_NM": "x", "PRD_DE": str(year), "ITM_NM": "논벼:면적", "DT": str(area)},
                 {"C1": code, "C1_NM": "x", "PRD_DE": str(year), "ITM_NM": "논벼:생산량", "DT": f"{prod:,.0f}"},
                 # upland rice sits beside paddy in the same table and must not overwrite it
                 {"C1": code, "C1_NM": "x", "PRD_DE": str(year), "ITM_NM": "밭벼:면적", "DT": "1"},
                 {"C1": code, "C1_NM": "x", "PRD_DE": str(year), "ITM_NM": "밭벼:생산량", "DT": "2"}]
    df = kosis_rice.parse(rows)
    p = tmp_path / "k.csv"
    df.to_csv(p, index=False)
    out = kosis_rice.region_yield(["35", "36"], path=p)
    assert list(out.year) == [2025]               # 2026 lacks 전남
    # (520 + 1500 + 50 t) / (100 + 300 + 10 ha), Gwangju folded into 전남
    assert round(out.yield_kg_ha.iloc[0]) == round(2070 * 1000 / 410)


def test_season_rolls_after_november_release():
    assert current_season(None, date(2026, 12, 3)) == 2027
    assert current_season(None, date(2026, 8, 1)) == 2026
    for cfg in ALL:
        assert abs(sum(p["weight"] for p in cfg.points) - 1) < 1e-6


def test_rice_features_cool_cloudy_summer():
    d = pd.DataFrame({"date": pd.date_range("2026-01-01", "2026-12-31")})
    d["tmax"], d["tmin"], d["tmean"], d["precip"], d["rs"], d["wind"] = 25.0, 15.0, 19.0, 6.0, 12.0, 3.0
    f = _rice(d, 2026)
    assert f["cool_days_jul_aug"] == 62 and f["rain_days_aug_sep"] == 61
    assert f["rs_aug_sep"] == 12.0 and f["wind_max_aug_sep"] == 3.0
