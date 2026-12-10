"""Build a short-term Korean heating/cooling indicator from NOAA GEFS."""

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean

import eccodes
import numpy as np
import requests

from build import write_atomic
from sources import get

BUCKET = "https://noaa-gefs-pds.s3.amazonaws.com"
GEFS = "https://registry.opendata.aws/noaa-gefs/"
KST = timezone(timedelta(hours=9))
HEAT_BASE = 18
COOL_BASE = 24
POINTS = [(37.57, 126.98), (36.35, 127.38), (35.87, 128.60), (35.16, 126.85), (35.18, 129.07)]


def gefs_file(run, lead):
    return f"{BUCKET}/gefs.{run:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f{lead:03}"


def temperature_field(run, lead):
    url = gefs_file(run, lead)
    index = get(url + ".idx").text.splitlines()
    for i, row in enumerate(index[:-1]):
        if re.search(r":TMP:2 m above ground:\d+ hour fcst:ens mean\b", row):
            offset = int(row.split(":")[1])
            end = int(index[i + 1].split(":")[1]) - 1
            break
    else:
        raise ValueError(f"GEFS 2m temperature not present at lead {lead}")
    # Read only the indexed GRIB message. Reject a response which ignores Range.
    # AWS answers 503 now and then; the shared helper retries it (a daily run died on one).
    response = get(url, headers={"Range": f"bytes={offset}-{end}"})
    if response.status_code != 206 or not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-{end}/"):
        raise ValueError("Unexpected GEFS range response")
    grib = response.content
    message = eccodes.codes_new_from_message(grib)
    try:
        if eccodes.codes_get(message, "shortName") != "2t" or eccodes.codes_get(message, "step") != lead:
            raise ValueError("Unexpected GEFS message")
        lats = eccodes.codes_get_array(message, "latitudes")
        lons = eccodes.codes_get_array(message, "longitudes")
        values = eccodes.codes_get_values(message)
        temps = np.array([values[np.argmin((lats - lat) ** 2 + (lons - lon) ** 2)] - 273.15
                          for lat, lon in POINTS])
        if not np.all(np.isfinite(temps) & (temps > -60) & (temps < 60)):
            raise ValueError("Invalid GEFS temperatures")
        return temps
    finally:
        eccodes.codes_release(message)


def weekly(run, samples):
    result = []
    for offset in (0, 7):
        days = [np.mean(samples[i:i + 2], axis=0) for i in range(offset * 2, (offset + 7) * 2, 2)]
        heating = sum(float(np.maximum(0, HEAT_BASE - temps).mean()) for temps in days)
        cooling = sum(float(np.maximum(0, temps - COOL_BASE).mean()) for temps in days)
        result.append({
            "from": str((run + timedelta(days=offset + 1)).astimezone(KST).date()),
            "through": str((run + timedelta(days=offset + 7)).astimezone(KST).date()),
            "mean_c": round(mean(float(temps.mean()) for temps in days), 1),
            "hdd": round(heating, 1),
            "cdd": round(cooling, 1),
        })
    return {"schema_version": "energy_demand_weekly_v1", "country": "KR", "run_at": run.isoformat(),
            "valid_through": str((run.astimezone(KST) + timedelta(days=2)).date()),
            "source": GEFS, "weeks": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "public/data/energy_demand_weekly_v1.json")
    args = parser.parse_args()
    run = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    for candidate in (run, run - timedelta(days=1)):
        try:
            get(gefs_file(candidate, 348) + ".idx")
        except requests.HTTPError as error:
            if error.response.status_code == 404:
                continue
            raise
        with ThreadPoolExecutor(max_workers=8) as pool:
            samples = list(pool.map(lambda lead: temperature_field(candidate, lead), range(24, 349, 12)))
        write_atomic(args.output, weekly(candidate, samples))
        print(f"Wrote {args.output} from GEFS {candidate.isoformat()}")
        return
    raise ValueError("No recent complete GEFS forecast")


if __name__ == "__main__":
    main()
