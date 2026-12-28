#!/usr/bin/env python3
"""한국 가스 주배관 → public/data/pipelines/korea_v1.json

GEM has no South Korean gas lines. korea_trace.json holds lines followed by hand
and by image tracing on KOGAS's published network map (pixels), with the
pixel-to-km fit. This only converts and labels them. Schematic: see README.
"""
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "public/data/pipelines/korea_v1.json"
SOURCE = {
    "publisher": "한국가스공사",
    "dataset": "전국 천연가스 공급설비 운영 및 건설 배관망도",
    "release": "2025-01-01 기준",
    "url": "https://www.data.go.kr/data/3047530/fileData.do",
    "license": "공공데이터포털 · 이용허락범위 제한 없음",
}
TOTALS = {"trunk_km": 5346, "stations": 436, "source": "한국가스공사 누리집", "url": "https://www.kogas.or.kr/site/koGas/1060103010000"}


def to_lonlat(x, y):
    """Inverse transverse Mercator: km from 36N 127.5E, GRS80, scale 1."""
    a, f = 6378.137, 1 / 298.257222101
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)

    def arc(p):
        return a * ((1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256) * p - (3 * e2 / 8 + 3 * e2**2 / 32 + 45 * e2**3 / 1024) * math.sin(2 * p)
                    + (15 * e2**2 / 256 + 45 * e2**3 / 1024) * math.sin(4 * p) - 35 * e2**3 / 3072 * math.sin(6 * p))
    target = arc(math.radians(36)) + y
    p = math.radians(36) + y / a
    for _ in range(6):
        p += (target - arc(p)) / (a * (1 - e2) / (1 - e2 * math.sin(p) ** 2) ** 1.5)
    s, c, t = math.sin(p), math.cos(p), math.tan(p)
    n, r = a / math.sqrt(1 - e2 * s * s), a * (1 - e2) / (1 - e2 * s * s) ** 1.5
    d, t2, cc = x / n, t * t, ep2 * c * c
    lat = p - n * t / r * (d**2 / 2 - (5 + 3 * t2 + 10 * cc - 4 * cc**2 - 9 * ep2) * d**4 / 24)
    lon = (d - (1 + 2 * t2 + cc) * d**3 / 6) / c
    return [round(127.5 + math.degrees(lon), 3), round(math.degrees(lat), 3)]


def convert(trace, px, jeju):
    if jeju:
        m = trace["jeju"]
        row = lambda x, y: (x, y, 1)  # noqa: E731
    else:
        m = trace["mainland"]

        def row(x, y):
            u, v = (x - 707) / 700, (y - 1000) / 900
            return 1, u, v, u * u, u * v, v * v
    out = []
    for x, y in px:
        r = row(x, y)
        q = to_lonlat(*(sum(a * m[i][k] for i, a in enumerate(r)) for k in (0, 1)))
        if not out or q != out[-1]:
            out.append(q)
    return out


def build():
    t = json.loads((HERE / "korea_trace.json").read_text(encoding="utf-8"))
    leg = lambda px, jeju=False, sea=False: {"sea": sea, "path": convert(t, px, jeju)}  # noqa: E731
    common = {"fuel": "gas", "countries": ["KOR"], "accuracy": "low", "owner": "한국가스공사", "national": True}
    o = t["operating"]
    routes = [{
        "key": "kr-gas-trunk", "name_ko": "한국 천연가스 주배관망", "status": "operating", "km": TOTALS["trunk_km"], **common, "has_sea": True,
        "legs": [leg(p) for p in o["mainland"]] + [leg(p, sea=True) for p in o["sea"]] + [leg(p, True) for p in o["jeju"]],
    }]
    for c in t["construction"]:
        routes.append({"key": c["key"], "name_ko": f"{c['name']} 배관", "status": "construction", "due": c["due"], **({"km": c["km"]} if c["km"] else {}),
                       **common, "has_sea": False, "legs": [leg(p, c["jeju"]) for p in c["px"]]})
    return {"schema_version": 1, "source": SOURCE, "totals": TOTALS, "routes": routes}


if __name__ == "__main__":
    OUT.write_text(json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(OUT, OUT.stat().st_size)
