"""Monthly sea state on the bulk and container lanes -> extra sailing days by departure month.

Significant wave height from the WAVEWATCH III global model (ERDDAP, no key), sampled
every ~3 days over the last five years on a 2.5 degree grid. Wave height becomes a Beaufort
number, and each lane keeps, per calendar month, the lane average of BN and BN^6.5. Those
two numbers are all the speed-loss formula needs, so the browser can price any ship size.
The formula sets the shape (month, lane, ship size); one factor sets the level, so that the
yearly mean matches the allowance voyage estimates use. ``c`` is the share of the lane the
wave model covers (it has no Mediterranean, Red Sea or Persian Gulf):

    loss = c1 * mean(BN) + c2 * mean(BN^6.5)      days = distance / speed / (1 - loss)

The payload is a list of ``periods`` (12 months today); a weekly build can add its own.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT.parents[1] / "public" / "data"
CONFIG_PATH = ROOT / "config" / "sea_state.json"
OUTPUT_PATH = PUBLIC / "sea_state_monthly_v1.json"
LANE_FILES = {"bulk": PUBLIC / "bulk_lanes_v1.json", "box": PUBLIC / "global_lanes_v1.json"}
# Probable wave height (m) at Beaufort 0..11 in the open sea (WMO table).
BEAUFORT_M = [0, 0.1, 0.2, 0.6, 1.0, 2.0, 3.0, 4.0, 5.5, 7.0, 9.0, 11.5]
M2_SCALE = 1000


def beaufort(height_m: float, cap: float = 6) -> float:
    """Continuous Beaufort number for a wave height; ships route round worse than ``cap``."""

    if height_m <= 0:
        return 0.0
    for i in range(1, len(BEAUFORT_M)):
        if height_m <= BEAUFORT_M[i]:
            return min(cap, i - 1 + (height_m - BEAUFORT_M[i - 1]) / (BEAUFORT_M[i] - BEAUFORT_M[i - 1]))
    return float(cap)


def ship_coefficients(model: dict[str, Any]) -> dict[str, list[float]]:
    """class id -> [c1, c2]: loss fraction = c1 * mean(BN) + c2 * mean(BN^6.5) / M2_SCALE."""

    out = {}
    for cls, disp in model["displacement_m3"].items():
        m = model["container"] if cls.startswith("box") else model["full"]
        base = model["direction"] * m["cu"] / 100
        out[cls] = [round(base * m["a"], 6), round(base * M2_SCALE / (m["k"] * disp ** (2 / 3)), 6)]
    return out


def month_windows(today: date, years: int) -> list[tuple[int, int]]:
    """The last ``years`` * 12 complete months, oldest first."""

    index = today.year * 12 + today.month - 1
    return [divmod(i, 12)[0:1] + (i % 12 + 1,) for i in range(index - years * 12, index)]


def request_url(endpoint: dict[str, str], config: dict[str, Any], year: int, month: int) -> str:
    end = date(year + month // 12, month % 12 + 1, 1).toordinal() - 1
    t = f"[({year}-{month:02d}-01T00:00:00Z):{config['time_stride_h']}:({date.fromordinal(end).isoformat()}T23:00:00Z)]"
    s = config["grid_stride"]
    lat = f"[({config['lat'][0]}):{s}:({config['lat'][1]})]"
    query = f"{endpoint['variable']}{t}[(0.0)]{lat}[(0.0):{s}:(359.5)]"
    return f"{endpoint['base']}.nc?" + urllib.request.quote(query, safe="():,")


def read_grid(blob: bytes, variable: str) -> tuple[list[float], list[float], Any]:
    import numpy as np
    from scipy.io import netcdf_file

    nc = netcdf_file(io.BytesIO(blob), mmap=False)
    data = np.array(nc.variables[variable][:], dtype="float64")
    lats = [float(x) for x in nc.variables["latitude"][:]]
    lons = [float(x) for x in nc.variables["longitude"][:]]
    data = data.reshape((-1, len(lats), len(lons)))
    data[(data < 0) | (data > 40)] = np.nan
    return lats, lons, data


def download(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "sea-state-collector"})
    with urllib.request.urlopen(req, timeout=timeout) as res:  # noqa: S310 — fixed https hosts
        return res.read()


def fetch_months(config: dict[str, Any], months: Iterable[tuple[int, int]],
                 get: Callable[[str], bytes] = download, sleep: Callable[[float], None] = time.sleep) -> dict[tuple[int, int], Any]:
    """(year, month) -> (lats, lons, snapshots). A month no server can give is left out."""

    def one(key: tuple[int, int]) -> tuple[tuple[int, int], Any]:
        for endpoint in config["source"]["endpoints"]:
            try:
                return key, read_grid(get(request_url(endpoint, config, *key)), endpoint["variable"])
            except Exception as exc:  # noqa: BLE001 — next mirror
                print(f"{key[0]}-{key[1]:02d} {endpoint['base'].split('/')[2]}: {exc}", file=sys.stderr)
                sleep(2)
        return key, None

    out: dict[tuple[int, int], Any] = {}
    todo = list(months)
    for attempt in range(2):  # a second pass for months lost to a server hiccup
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            out.update({k: grid for k, grid in pool.map(one, todo) if grid is not None})
        todo = [k for k in todo if k not in out]
        if not todo:
            break
        sleep(20)
    return out


def lane_samples(path: list[list[float]], step_deg: float = 1.5) -> list[tuple[float, float, float]]:
    """(lon, lat, weight) points along a lane; weight is the length each one stands for."""

    out = []
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        length = math.hypot((x1 - x0) * math.cos(math.radians((y0 + y1) / 2)), y1 - y0)
        n = max(1, math.ceil(length / step_deg))
        out += [(x0 + (x1 - x0) * (i + 0.5) / n, y0 + (y1 - y0) * (i + 0.5) / n, length / n) for i in range(n)]
    return [p for p in out if p[2] > 0]


def cell_weights(path: list[list[float]], lats: list[float], lons: list[float], valid: Any) -> tuple[dict[tuple[int, int], float], float]:
    """Grid cells a lane sails through with their share, and the share of it with wave data.

    A point on a land cell takes the nearest sea cell next to it (coarse grid, narrow seas)."""

    dlat, dlon = lats[1] - lats[0], lons[1] - lons[0]
    cells: dict[tuple[int, int], float] = defaultdict(float)
    total = found = 0.0
    for lon, lat, w in lane_samples(path):
        total += w
        fi, fj = (lat - lats[0]) / dlat, ((lon - lons[0]) % 360) / dlon
        near = [(math.hypot(i - fi, j - fj), i, j % len(lons)) for i in range(round(fi) - 1, round(fi) + 2) for j in range(round(fj) - 1, round(fj) + 2)
                if 0 <= i < len(lats) and valid[i][j % len(lons)]]
        if near:
            _, i, j = min(near)
            cells[(i, j)] += w
            found += w
    return ({k: v / found for k, v in cells.items()} if found else {}), (found / total if total else 0.0)


def build(config: dict[str, Any], grids: dict[tuple[int, int], Any], lane_files: dict[str, dict[str, Any]], now: datetime) -> dict[str, Any]:
    import numpy as np

    if len(grids) < config["min_months"]:
        raise ValueError(f"only {len(grids)} months of wave data, need {config['min_months']}")
    if len({m for _, m in grids}) < 12:
        raise ValueError("a calendar month has no wave data")
    lats, lons, _ = next(iter(grids.values()))
    by_month: dict[int, list[Any]] = defaultdict(list)
    for (_, month), (la, lo, data) in grids.items():
        if len(la) == len(lats) and len(lo) == len(lons):
            by_month[month].append(data)
    heights = {m: np.concatenate(v) for m, v in by_month.items()}
    # A cell counts as sea when most snapshots of every month have a value there (winter ice drops out).
    valid = np.all([np.mean(np.isfinite(h), axis=0) > 0.5 for h in heights.values()], axis=0)
    to_bn = np.interp
    cap = config["max_beaufort"]
    scale = np.arange(len(BEAUFORT_M))
    bn = {m: np.minimum(cap, to_bn(np.nan_to_num(h), BEAUFORT_M, scale)) for m, h in heights.items()}
    ships = ship_coefficients(config["ship_model"])
    ref = ships["panamax"]
    out_lanes: dict[str, dict[str, Any]] = {}
    missing = 0
    for kind, lane_file in lane_files.items():
        rows = {}
        for lane in lane_file["lanes"]:
            if lane.get("overland") or len(lane.get("path") or []) < 2:
                continue
            cells, coverage = cell_weights(lane["path"], lats, lons, valid)
            if coverage < config["min_coverage"]:
                missing += 1
                continue
            ii, jj, ww = [k[0] for k in cells], [k[1] for k in cells], np.array(list(cells.values()))
            hs, typical, rough = [], [], []
            for month in range(1, 13):
                b = bn[month][:, ii, jj]
                m1, m2 = b @ ww, (b ** 6.5) @ ww / M2_SCALE
                hs.append(round(float(np.mean(np.nan_to_num(heights[month][:, ii, jj]) @ ww)), 1))
                typical.append([round(float(m1.mean()), 2), round(float(m2.mean()), 1)])
                # The rough end: the lane on its 90th-percentile day of that month.
                order = np.argsort(ref[0] * m1 + ref[1] * m2)
                k = order[min(len(order) - 1, int(len(order) * config["rough_percentile"] / 100))]
                rough.append([round(float(m1[k]), 2), round(float(m2[k]), 1)])
            rows[lane.get("key") or f"{lane['a']}|{lane['b']}"] = {"hs": hs, "t": typical, "r": rough, "c": round(coverage, 2)}
        out_lanes[kind] = rows
    # Level: scale every ship by one factor so the reference ship's mean over the bulk lanes and
    # months gives the configured extra days.
    model = config["ship_model"]
    cells = [c for lane in out_lanes.get("bulk", {}).values() for c in lane["t"]]
    raw = sum(loss(ships[model["calibration_ship"]], c) for c in cells) / len(cells)
    factor = model["annual_mean_extra"] / (1 + model["annual_mean_extra"]) / raw
    ships = {k: [round(x * factor, 6) for x in v] for k, v in ships.items()}
    keys = sorted(grids)
    return {
        "schema_version": "sea_state_v1",
        "generated_at": now.isoformat(timespec="seconds"),
        "resolution": "month",
        "periods": list(range(1, 13)),
        "source": {k: config["source"][k] for k in ("name", "url")},
        "window": {"from": f"{keys[0][0]}-{keys[0][1]:02d}", "to": f"{keys[-1][0]}-{keys[-1][1]:02d}", "months": len(keys),
                   "snapshots": int(sum(len(h) for h in heights.values()))},
        "ships": ships,
        "calibration": {"raw_mean_loss": round(raw, 4), "factor": round(factor, 3)},
        "model_note_ko": config["ship_model"]["note_ko"],
        "lanes_without_data": missing,
        "lanes": out_lanes,
    }


def loss(ship: list[float], cell: list[float]) -> float:
    return min(0.4, ship[0] * cell[0] + ship[1] * cell[1])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    grids = fetch_months(config, month_windows(now.date(), config["years"]))
    print(f"{len(grids)} months fetched", file=sys.stderr)
    payload = build(config, grids, {k: json.loads(p.read_text(encoding="utf-8")) for k, p in LANE_FILES.items()}, now)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for kind, key, ship in (("bulk", "AUS_PHE|CHN", "capesize"), ("bulk", "IDN_KAL|KOR", "supramax"), ("box", "KOR|USA_W", "box_long"), ("bulk", "NLD|USA_G", "mr")):
        lane = payload["lanes"][kind].get(key)
        if lane:
            print(key, ship, "loss % by month", [round(100 * loss(payload["ships"][ship], c), 1) for c in lane["t"]], "Hs", lane["hs"], file=sys.stderr)
    every = [loss(payload["ships"]["panamax"], c) for l in payload["lanes"]["bulk"].values() for c in l["t"]]
    print(f"bulk mean loss {100 * sum(every) / len(every):.1f}% · lanes without data {payload['lanes_without_data']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
