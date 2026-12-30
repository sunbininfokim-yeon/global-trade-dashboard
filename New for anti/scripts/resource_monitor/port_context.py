"""Additional model series. Optional feeds must never invalidate paired forecasts."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from math import ceil


def percentile(values):
    usable = sorted(v for v in values if v is not None)
    return (
        usable[ceil(0.95 * len(usable)) - 1] if len(usable) >= 0.9 * 28 * 24 else None
    )


def apply_context(pid, site):
    norm = site.get("norm", {})
    for i, row in enumerate(site["hours"]):
        for key, index, floor in (("wind", 0, 6), ("wave", 3, 1)):
            value, ref = row[index], norm.get(key)
            if (
                ref is not None
                and value is not None
                and value >= floor
                and value > ref
                and (index == 0 or row[4])
            ):
                row[7].append("high_" + key)
                if row[5] is not None:
                    row[5] = max(row[5], 1)
                if index == 0 and row[6] is not None:
                    row[6] = max(row[6], 1)
        if pid == "port1099":
            swell = site.get("extra", {}).get("values")
            height = swell[i] if swell else None
            row.append(height)
            if height is not None and height > 3.5:
                row[7].append("swell")
                if row[5] is not None:
                    row[5] = max(2, row[5])


def enrich(result, previous, now, request, grid, sea_points):
    ports = result["ports"]
    end = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    ids = []
    for pid, s in ports.items():
        if not s.get("hours") or s.get("fallback"):
            continue
        ids.append(pid)
        old = previous.get("ports", {}).get(pid, {})
        norm = old.get("norm")
        if (
            norm
            and {"wind","wave"} <= norm.keys()
            and old.get("point") == s["point"]
            and old.get("waveModel") == s.get("waveModel")
            and old.get("sea_grid") == s.get("sea_grid")
            and 1 <= (now.date() - date.fromisoformat(norm["end"])).days <= 7
        ):
            s["norm"] = norm

    def history(batch, marine, model):
        field, key, unit, cap = (
            ("wave_height", "wave", "m", 35)
            if marine
            else ("wind_speed_10m", "wind", "m/s", 130)
        )
        points = [
            (sea_points.get(k) if marine else None) or ports[k]["point"] for k in batch
        ]
        rows = request(points, marine, history=field, **({"model": model} if model else {}))
        for k, row in zip(batch, rows):
            cell, series = grid(row, ports[k]["point"], {field: (unit, cap)})
            if marine and cell != ports[k].get("sea_grid"):
                continue
            norm = ports[k].setdefault(
                "norm", dict(end=str(now.date() - timedelta(days=1)))
            )
            norm[key] = percentile(
                v[0] for t, v in series.items() if end - 28 * 86400 <= t < end
            )

    def extra(batch, field, marine, unit, cap):
        if not batch:
            return
        rows = request([ports[k]["point"] for k in batch], marine, extra=field)
        for k, row in zip(batch, rows):
            s = ports[k]
            cell, series = grid(row, s["point"], {field: (unit, cap)})
            values = [
                series.get(s["start"] + i * 3600, [None])[0]
                for i in range(len(s["hours"]))
            ]
            if any(v is not None for v in values):
                s["extra"] = dict(field=field, grid=cell, values=values)

    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = []
        for marine, key in [(True, "wave"), (False, "wind")]:
            missing = [k for k in ids if key not in ports[k].get("norm", {})]
            by_model = {}
            for k in missing:
                model = ports[k].get("waveModel") if marine else None
                by_model.setdefault(model, []).append(k)
            for model, group in by_model.items():
                for i in range(0, len(group), 20):
                    jobs.append(pool.submit(history, group[i : i + 20], marine, model))
        for group, field, marine, unit, cap in [
            (["port1099"], "swell_wave_height", True, "m", 35),
            (["port955"], "sea_level_height_msl", True, "m", 20),
            (
                ["port506", "port1328", "port2045", "port166"],
                "precipitation",
                False,
                "mm",
                500,
            ),
            (["port1374", "port187"], "temperature_2m", False, "°C", 90),
        ]:
            jobs.append(
                pool.submit(
                    extra, [k for k in group if k in ids], field, marine, unit, cap
                )
            )
        for job in jobs:
            try:
                job.result()
            except Exception as exc:
                print(f"::warning::optional weather series {type(exc).__name__}")
    for k in ids:
        apply_context(k, ports[k])


def cyclones(xml, ports, now):
    from email.utils import parsedate_to_datetime
    from xml.etree import ElementTree

    from port_baltic import distance

    channel = ElementTree.fromstring(xml).find("channel")
    published = parsedate_to_datetime(channel.findtext("pubDate"))
    if not timedelta(0) <= now - published < timedelta(hours=30):
        raise ValueError("old cyclone feed")
    gd = "{http://www.gdacs.org}"
    geo = ".//{http://www.w3.org/2003/01/geo/wgs84_pos#}"
    events = []
    for item in channel.findall("item"):
        if (
            item.findtext(gd + "eventtype") != "TC"
            or item.findtext(gd + "iscurrent") != "true"
        ):
            continue
        start, end, updated = [
            parsedate_to_datetime(item.findtext(gd + k))
            for k in ("fromdate", "todate", "datemodified")
        ]
        key = item.findtext(gd + "eventid", "")
        if not (
            key.isdigit()
            and start <= now < end
            and timedelta(0) <= now - updated < timedelta(hours=30)
        ):
            continue
        point = [float(item.findtext(geo + k)) for k in ("long", "lat")]
        if not (-180 <= point[0] <= 180 and -90 <= point[1] <= 90):
            continue
        events.append(
            (
                point,
                dict(
                    id=key,
                    at=updated.isoformat(),
                    end=end.isoformat(),
                    name=item.findtext(gd + "eventname") or key,
                ),
            )
        )
    for site in ports.values():
        near = [
            dict(event, km=round(distance(site["point"], *p)))
            for p, event in events
            if distance(site["point"], *p) <= 500
        ]
        if site.get("iso") == "AUS" or near:
            site["cyclone"] = dict(at=published.isoformat(), events=near)


def collect_cyclones(ports, now):
    import subprocess

    try:
        xml = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "18",
                "--max-filesize",
                "5000000",
                "https://www.gdacs.org/xml/rss.xml",
            ]
        )
        cyclones(xml, ports, now)
    except Exception as exc:
        print(f"::warning::GDACS {type(exc).__name__}")
