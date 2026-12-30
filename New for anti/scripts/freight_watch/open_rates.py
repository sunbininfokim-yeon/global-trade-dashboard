"""Transport cost figures that are free to republish (rights.json, open_data)."""

from __future__ import annotations

import json
import re
import urllib.request

UA = "GlobalTradeDashboard-FreightWatch/1.0"
BARGE = "https://agtransport.usda.gov/resource/deqi-uken.json?$limit=4000&$order={date}%20DESC"
BARGE_COLUMNS = "https://agtransport.usda.gov/api/views/deqi-uken/columns.json"
BLS = "https://api.bls.gov/publicAPI/v1/timeseries/data/PCU48211148211141102"
KEEP = 60


def get(url: str) -> object:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40) as r:
        return json.load(r)


def _number(value) -> float | None:
    try:
        return float(str(value).replace(",", "").replace("$", ""))
    except ValueError:
        return None


def barge(fetch=get) -> dict:
    """Weekly St. Louis grain barge rate, dollars a ton."""
    columns = {c["fieldName"]: (c.get("name") or "").lower() for c in fetch(BARGE_COLUMNS)}
    date = next((f for f in columns if re.search(r"date|week", f)), None)
    place = next((f for f in columns if re.search(r"location|segment|origin", f)), None)
    rate = next((f for f in columns if "rate" in f), None)
    if not (date and place and rate):
        raise ValueError(f"columns changed: {columns}")
    points = {}
    for row in fetch(BARGE.format(date=date)):
        value = _number(row.get(rate))
        if value and re.search(r"st\.?\s*louis", str(row.get(place)), re.I):
            points.setdefault(str(row[date])[:10], value)
    return {"id": "usda_barge", "name_ko": "미국 곡물 바지선 운임 (세인트루이스 하행)", "unit_ko": _barge_unit(columns[rate]),
            "commodities": ["corn", "soybeans", "wheat"], "countries": ["USA"], "points": sorted(points.items())[-KEEP:]}


def _barge_unit(name: str) -> str:
    """The table has been published both ways; say which one this is or refuse."""
    if "ton" in name or "$" in name or "dollar" in name:
        return "달러/톤"
    if "tariff" in name or "percent" in name:
        return "기준요율 대비 %"
    raise ValueError(f"unit of the barge rate is not stated: {name!r}")


def coal_rail(fetch=get) -> dict:
    """BLS producer price index: carload rail transportation of coal."""
    doc = fetch(BLS)
    if doc.get("status") != "REQUEST_SUCCEEDED":
        raise ValueError(str(doc.get("message"))[:200])
    points = {f"{d['year']}-{d['period'][1:]}": _number(d["value"])
              for d in doc["Results"]["series"][0]["data"] if re.fullmatch(r"M(0\d|1[0-2])", d["period"])}
    return {"id": "bls_coal_rail", "name_ko": "미국 석탄 철도 운임 (생산자물가지수)", "unit_ko": "지수",
            "commodities": ["thermal_coal", "met_coal"], "countries": ["USA"],
            "points": sorted((k, v) for k, v in points.items() if v is not None)[-KEEP:]}


def collect(previous: list, today: str, fetch=get) -> list:
    """Each series fresh, or the last good copy marked as failed."""
    old = {s["id"]: s for s in previous}
    out = []
    for key, read in (("usda_barge", barge), ("bls_coal_rail", coal_rail)):
        try:
            series = read(fetch)
            if len(series["points"]) < 2:
                raise ValueError("fewer than two points")
            out.append({**series, "points": [list(p) for p in series["points"]], "status": "ok", "fetched_at": today})
        except Exception as error:  # noqa: BLE001 -- one publisher down must not stop the rest
            print(f"open rate {key}: {type(error).__name__}: {error}")
            if key in old:
                out.append({**old[key], "status": "failed"})
    return out
