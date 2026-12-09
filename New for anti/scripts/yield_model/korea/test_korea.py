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


def test_counties_parse_and_top_five():
    from korea import counties
    rows = []
    for year in range(2020, 2027):
        for code, prod in [("35060", 900.0), ("36400", 1000.0), ("24010", 50.0), ("37080", 5000.0)]:
            rows += [{"C1": code, "C1_NM": code, "PRD_DE": str(year), "ITM_NM": "논벼:재배면적", "DT": "100"},
                     {"C1": code, "C1_NM": code, "PRD_DE": str(year), "ITM_NM": "논벼:생산량", "DT": f"{prod:,.0f}"}]
        rows.append({"C1": "35", "C1_NM": "전북", "PRD_DE": str(year), "ITM_NM": "논벼:생산량", "DT": "9"})
    df = counties.parse(rows)
    assert set(df.code) == {"35060", "36400", "24010", "37080"}   # province rows dropped
    top = counties.top_counties(df, ["35", "36"], n=2)
    assert [t["code"] for t in top] == ["36400", "35060"]           # 경북 상주 is another region
    assert top[0]["years"] == "2022-2026" and top[0]["share_pct"] == round(1000 / 1950 * 100, 1)
    assert list(counties.county_yield(df, "36400").yield_kg_ha.unique()) == [10000.0]


def test_current_top_counties_have_weather_points():
    from korea import counties
    df = counties.load()
    for cfg in ALL:
        top = counties.top_counties(df, cfg.selector)
        assert len(top) == counties.TOP_N
        missing = [t["name"] for t in top if t["code"] not in counties.POINTS]
        assert not missing, f"{cfg.key}: add weather points for {missing}"


def test_county_block_reads_own_trend(tmp_path, monkeypatch):
    import json as _json
    import numpy as np
    from korea import analysis
    (tmp_path / "counties").mkdir()
    rng = np.random.default_rng(0)
    years = np.arange(1996, 2027)
    rs = rng.normal(15, 1.5, len(years))
    yld = 5000 * (1 + 0.04 * (rs - 15) / 1.5) * (1 + rng.normal(0, 0.005, len(years)))
    pd.DataFrame({"year": years, "rs_aug_sep": rs, "yield_kg_ha": yld}).to_csv(
        tmp_path / "counties" / "36400.csv", index=False)
    (tmp_path / "counties" / "index.json").write_text(_json.dumps(
        {"honam_rice": [{"code": "36400", "name": "해남군", "share_pct": 7.2, "lat": 34.55, "lon": 126.55}]}))
    monkeypatch.setattr(analysis, "TRAINING", str(tmp_path))
    (b,) = analysis.county_blocks(ALL[0], {"seasons": [{"year": int(y), "gap_pct": 0.0 + i % 3} for i, y in enumerate(years)]})
    assert b["name"] == "해남군" and b["seasons_n"] == 31 and b["latest"]["year"] == 2026
    assert b["drivers"][0]["feature"] == "rs_aug_sep" and b["drivers"][0]["corr"] > 0.9
