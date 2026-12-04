"""
Big-drought alert for rainfed kharif rice -- a read-out, not a forecast.

Why not a regression: in east_rice (Chhattisgarh-Odisha) the July-August rain
total correlates +0.60 with the detrended yield, but nearly all of that comes
from three monsoon failures -- 1998, 2000 and 2002, rain 33-36% short, yield
16-56% under trend. Since 2003 no season has been 20% short, so a linear
weather term cannot beat the trend on recent folds (2026-12-04 review,
/mnt/project-files/crop-monitor/rice/). The effect is a threshold: a normal
or mildly dry monsoon leaves the yield on trend, a failed one takes a third
of it. So this module only says whether the season has crossed that line and
what the past seasons on the far side of it did.

The thresholds were set after looking at east_rice's own record (no
independent test exists with three cases), and the same rule did not hold in
Bihar-Jharkhand (2000 and 2002 were 28% short there with yields above trend),
so it is switched on for east_rice only. It never moves the published number.

Subash & Gangwar (2014, Int. J. Climatol.) name July rain as the main driver
of all-India kharif rice in El Nino years.
"""

import numpy as np
import pandas as pd

# key -> (feature, last month it covers, watch %, alert %)
RULES = {"east_rice": ("precip_jul_aug", 8, -15.0, -25.0)}


def _gaps(history):
    """Detrended yield (%, quadratic log trend over labelled seasons)."""
    lab = history.dropna(subset=["yield_kg_ha"])
    lab = lab[lab.yield_kg_ha > 0]
    coef = np.polyfit(lab.year, np.log(lab.yield_kg_ha), 2)
    return pd.Series((np.log(lab.yield_kg_ha.values) - np.polyval(coef, lab.year)) * 100,
                     index=lab.year.astype(int).values)


def alert(key, year, value, history, coverage):
    """The alert block for this season, or None where the rule is off."""
    if key not in RULES:
        return None
    feature, last_month, watch, cut = RULES[key]
    past = history[history.year < year][["year", feature]].dropna()
    if past.empty:
        return None
    normal = float(past[feature].mean())
    gaps = _gaps(history[history.year < year])
    anom = ((past.set_index("year")[feature] / normal) - 1) * 100
    rows = pd.DataFrame({"rain_pct": anom}).join(pd.Series(gaps, name="gap_pct"), how="inner")
    dry = rows[rows.rain_pct <= watch].sort_values("rain_pct")
    failed = rows[rows.rain_pct <= cut]
    window_end = pd.Timestamp(year=year, month=last_month, day=1) + pd.offsets.MonthEnd(0)
    done = coverage is not None and pd.Timestamp(coverage) >= window_end
    out = {
        "feature": feature,
        "window": f"{year}-07~{year}-{last_month:02d}",
        "normal_mm": round(normal, 1),
        "watch_pct": watch, "alert_pct": cut,
        "past_dry": [{"year": int(y), "rain_pct": round(float(r.rain_pct), 1),
                      "yield_gap_pct": round(float(r.gap_pct), 1)} for y, r in dry.iterrows()],
        "failed_mean_gap_pct": round(float(failed.gap_pct.mean()), 1) if len(failed) else None,
        "failed_years": [int(y) for y in failed.index],
        "other_mean_gap_pct": round(float(rows[rows.rain_pct > watch].gap_pct.mean()), 1),
    }
    if not done or value is None or pd.isna(value):
        out.update(status="pending", rain_pct=None)
        return out
    pct = (float(value) / normal - 1) * 100
    out.update(rain_mm=round(float(value), 1), rain_pct=round(pct, 1),
               status="alert" if pct <= cut else "watch" if pct <= watch else "none")
    return out
