"""Independent time-stamped port signals. No vessel identities are persisted."""

from datetime import datetime, date, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median
from math import ceil
import json, csv, tempfile, subprocess, re
from urllib.parse import urlsplit
import port_baltic
import port_context
import port_movements
import port_regional
import port_lineups
import port_coverage
import port_local_sources
import port_bulletins
import port_queue
import port_visits
import port_china
import os

HERE = Path(__file__).parent


def dt(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


FI = port_baltic.FI


def portnet(payload, now, codes, dwt=None):
    """One visit per portCallId. Count a departure only when all areas have an ATD."""
    issued = dt(payload["dataUpdatedTime"])
    if not timedelta(0) <= now - issued < timedelta(hours=36):
        raise ValueError("Portnet issue date")
    latest = {}
    for row in payload["portCalls"]:
        code = row.get("portToVisit")
        if code not in codes or row.get("vesselTypeCode") != 60:
            continue
        key = ("port" + codes[code], row["portCallId"])
        if key not in latest or dt(row["portCallTimestamp"]) > dt(
            latest[key]["portCallTimestamp"]
        ):
            latest[key] = row
    if not latest:
        raise ValueError("No matching Portnet visits")
    by = {}
    for (pid, _), row in latest.items():
        areas = row["portAreaDetails"]
        if not areas:
            continue
        ata = min((dt(x["ata"]) for x in areas if x.get("ata")), default=None)
        eta = min((dt(x["eta"]) for x in areas if x.get("eta")), default=None)
        atd = (
            max(dt(x["atd"]) for x in areas)
            if all(x.get("atd") for x in areas)
            else None
        )
        if atd and (atd > now or (ata and atd < ata)):
            continue
        if not ata and not eta and not atd:
            continue
        # Compare ETAs only to departures at the same berth within this port.
        a = areas[0]
        berth = None
        if (
            len(areas) == 1
            and a.get("berthCode")
            and a.get("portAreaCode")
            and a.get("berthName")
        ):
            berth = (a["portAreaCode"], a["berthCode"])
        etd = dt(a["etd"]) if len(areas) == 1 and a.get("etd") else None
        if berth and str(berth[1]).upper() in ("0", "00", "UNK", "UNKNOWN", "-", "?"):
            berth = None
        by.setdefault(pid, []).append(
            (None if ata or atd else eta, atd, berth, ata, etd, row.get("imoLloyds"))
        )
    result = {}
    for pid, visits in by.items():
        archive = [
            (t, b, start)
            for _, t, b, start, _, _ in visits
            if t and now - timedelta(days=168) < t <= now
        ]
        done = [(t, b) for t, b, _ in archive if now - timedelta(days=56) < t]
        overlaps = []
        for eta, _, b, _, planned, imo in visits:
            if not (b and imo and eta and now < eta <= now + timedelta(days=7)):
                continue
            if planned and planned < eta:
                continue
            for _, depart, other, start, etd, other_imo in visits:
                if (
                    other == b
                    and other_imo
                    and imo != other_imo
                    and start
                    and start <= now
                    and not depart
                    and etd
                    and eta < etd
                ):
                    overlaps.append(
                        dict(berth=str(b[1]), eta=eta.isoformat(), etd=etd.isoformat())
                    )
                    break
        pending = [
            (t, b) for t, _, b, *_ in visits if t and now < t <= now + timedelta(days=7)
        ]
        if not done and not pending:
            continue
        windows = []
        for h in (3, 5, 7):
            arrivals = [b for t, b in pending if t <= now + timedelta(days=h)]
            # Only compare locations with both planned and completed visits.
            matched = {
                b for b in arrivals if b and sum(k == b for _, k, _ in archive) >= 4
            }
            baseline = sum(k in matched for _, k, _ in archive) * h / 168
            same = sum(b in matched for b in arrivals)
            windows.append(
                dict(
                    days=h,
                    due=len(arrivals),
                    matched=same,
                    berths=len(matched),
                    typical=round(baseline, 2) if matched else None,
                )
            )
        result[pid] = dict(
            kind="portnet",
            turnover=port_movements.turnover(visits, now, dwt or {}),
            at=now.isoformat(),
            issued=issued.isoformat(),
            departures56=len(done),
            departures7=sum(now - timedelta(days=7) < t for t, _ in done),
            windows=windows,
            overlaps=overlaps,
            service=[
                dict(berth=str(b[1]), n=len(hours), medianHours=round(median(hours), 1))
                for b in sorted({b for _, b in pending if b})
                for hours in [
                    [
                        (t - start).total_seconds() / 3600
                        for t, k, start in archive
                        if k == b and start and t > start
                    ]
                ]
                if len(hours) >= 4
            ],
        )
    return result


def compare(series, span):
    """Never use a week from the target window to learn its limits."""

    def change(end):
        total = sum(series[end - span : end])
        prev = series[end - span - 8 : end - span]
        baseline = median(prev) if span == 1 else sum(prev) * span / 8
        return None if not baseline else 100 * (total / baseline - 1)

    delta = change(len(series))
    prior = [change(j) for j in range(8 + span, len(series) - span + 1)]
    valid = sorted(x for x in prior if x is not None)
    if len(valid) < 26 or delta is None:
        return None
    lo = min(-10, valid[ceil(0.1 * len(valid)) - 1])
    hi = max(10, valid[ceil(0.9 * len(valid)) - 1])
    return dict(
        n=len(valid),
        pct=round(delta, 1),
        low=round(lo, 1),
        high=round(hi, 1),
        direction=-1 if delta <= lo + 1e-9 else 1 if delta >= hi - 1e-9 else 0,
    )


def activity(w):
    if not w:
        return "미수신", None
    if len(w.get("weeks", [])) < 9:
        return "이력 부족", None
    rows = w.get("history", []) + w["weeks"]
    volume = [x[1] + x[2] for x in rows]
    calls = [x[0] for x in rows]
    span = 4 if not calls[-1] or median(calls[-9:-1]) < 5 else 1
    if not sum(calls[-span:]) or (span == 4 and sum(calls[-12:-4]) < 10):
        return "표본 부족", None
    a, b = [compare(col, span) for col in [calls, volume]]
    if not a or not b:
        return "이력 부족", None
    x, y = a["direction"], b["direction"]
    label = {
        (-1, -1): "동반 둔화",
        (1, 1): "동반 증가",
        (1, -1): "엇갈림",
        (-1, 1): "엇갈림",
        (0, 0): "평소 범위",
    }.get((x, y), "일부 감소" if min(x, y) < 0 else "일부 증가")
    return label, dict(
        calls=a, volume=b, span=span, count=sum(calls[-span:]), tons=sum(volume[-span:])
    )


def crowd(count, previous):
    """Use robust port-specific dispersion, requiring a nontrivial count change."""
    if len(previous) < 4 or median(previous) < 3:
        return None
    base = median(previous)
    spread = median(abs(v - base) for v in previous)
    margin = max(3, ceil(2 * spread), ceil(0.15 * base))
    return dict(
        base=base,
        margin=margin,
        n=len(previous),
        increaseAt=ceil(base + margin),
        label="정박 증가"
        if count >= base + margin
        else "정박 감소"
        if count <= base - margin
        else "평소 범위",
    )


INDEX = "https://data.humdata.org/api/3/action/package_search?q=portwatch&rows=200"


def stats(rows):
    end = max(rows)
    weeks = []
    for i in range(9):
        days = [rows[end - timedelta(days=i * 7 + j)] for j in range(7)]
        weeks.append([sum(x) for x in zip(*days)])
    history = []
    for i in range(9, 61):
        days = [rows.get(end - timedelta(days=i * 7 + j)) for j in range(7)]
        if None in days:
            break
        history.append([sum(x) for x in zip(*days)])
    base = [median(s) for s in zip(*weeks[1:])]
    pct = [round((a / b - 1) * 100, 1) if b else None for a, b in zip(weeks[0], base)]
    return dict(
        dailyBulk=port_local_sources.dry_bulk(rows, end),
        daily=[rows[end - timedelta(days=i)][0] for i in range(34, -1, -1)],
        end=str(end),
        start=str(end - timedelta(days=6)),
        history=history[::-1],
        weeks=weeks[::-1],
        base=base,
        pct=pct,
    )


def parse(path, iso, ids, now):
    data = {key: {} for key in ids}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            pid = r["portid"]
            if pid not in data:
                continue
            day = date.fromisoformat(r["date"][:10])
            if day < now.date() - timedelta(days=480):
                continue
            if day > now.date() or day in data[pid] or r["ISO3"] != iso:
                raise ValueError((pid, day))
            vals = [
                int(r[x])
                for x in ["portcalls_dry_bulk", "import_dry_bulk", "export_dry_bulk"]
            ]
            if min(vals) < 0:
                raise ValueError(pid)
            data[pid][day] = vals
    return {pid: stats(series) for pid, series in data.items()}


def verified_report(item, now):
    day = date.fromisoformat(item["day"])
    if day > (now + timedelta(hours=8)).date():
        raise ValueError("future report")

    def check(stamp, n, ref):
        if (
            type(n) != int
            or n < 0
            or not re.fullmatch(stamp.strftime("%y%m%d") + r"\d{2}/[A-F0-9]{16}", ref)
        ):
            raise ValueError("invalid dated coal report")

    check(day, item["count"], item["ref"])
    if item.get("comparison"):
        check(day, 0, item["comparison"])
    counts = {}
    for d, n, ref in item["previous"]:
        stamp = date.fromisoformat(d)
        check(stamp, n, ref)
        if (day - stamp).days not in (7, 14, 21, 28) or d in counts:
            raise ValueError("invalid weekday")
        counts[d] = n
    comp = (
        None if item.get("comparison") else crowd(item["count"], list(counts.values()))
    )
    return dict(item, stats=comp)


def download(url, path):
    if urlsplit(url).hostname != "data.humdata.org" or not url.startswith("https://"):
        raise ValueError("unexpected HDX host")
    subprocess.run(
        ["curl", "-fsSL", "--compressed", "--max-time", "65", "-o", str(path), url],
        check=True,
    )


def weekly(ports, previous, now):
    """Read only revised national files. A failure retains the original end date."""
    by = {}
    for pid, site in ports.items():
        site["activityCheck"] = "failed"
        by.setdefault(site["iso"], []).append(pid)
        old = previous.get(pid, {})
        if old.get("iso") == site["iso"] and old.get("activity"):
            site["activity"] = old["activity"]
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp) / "list"
        try:
            download(INDEX, index)
            listing = json.loads(index.read_text())["result"]["results"]
        except Exception as exc:
            print(f"::warning::HDX catalog {type(exc).__name__}")
            listing = []
        files = {}
        for row in listing:
            if (
                not row["name"].endswith(
                    "-daily-port-activity-data-and-shipment-estimates"
                )
                or not row["groups"]
            ):
                continue
            iso = row["groups"][0]["name"].upper()
            if iso in by and re.fullmatch("[a-z0-9-]+", row["name"]):
                resource = next(
                    (x for x in row["resources"] if x["url"].endswith(".csv")), None
                )
                if resource:
                    files[iso] = (resource, row["name"])

        def update(iso, direct=False):
            if direct:
                slug = (
                    port_coverage.COUNTRIES[iso]
                    + "-daily-port-activity-data-and-shipment-estimates"
                )
                meta = Path(tmp) / (iso + ".json")
                download(
                    "https://data.humdata.org/api/3/action/package_show?id=" + slug,
                    meta,
                )
                row = json.loads(meta.read_text())["result"]
                if row["name"] != slug or row["groups"][0]["name"].upper() != iso:
                    raise ValueError("wrong country")
                source = next(x for x in row["resources"] if x["url"].endswith(".csv"))
            else:
                source, slug = files[iso]
            ids = by[iso]
            revision = source["last_modified"]
            if revision and all(
                ports[k].get("activity", {}).get("revision") == revision
                and "flow" in ports[k].get("activity", {})
                and "daily" in ports[k]["activity"]
                and (iso not in ("RUS", "ZAF") or "dailyBulk" in ports[k]["activity"])
                for k in ids
            ):
                return
            path = Path(tmp) / iso
            download(source["url"], path)
            new = {}
            for pid, series in parse(path, iso, ids, now).items():
                if series["end"] < ports[pid].get("activity", {}).get("end", ""):
                    raise ValueError("date regression")
                label, comparison = activity(series)
                new[pid] = dict(
                    revision=revision,
                    slug=slug,
                    flow=port_movements.flow(series),
                    **(
                        dict(dailyBulk=series["dailyBulk"])
                        if iso in ("RUS", "ZAF")
                        else {}
                    ),
                    end=series["end"],
                    daily=series["daily"],
                    label=label,
                    last=series["weeks"][-1],
                    benchmark=comparison,
                )
            for pid, value in new.items():
                ports[pid]["activity"] = value

        with ThreadPoolExecutor(max_workers=5) as pool:
            jobs = {k: pool.submit(update, k) for k in by}
            for iso, job in jobs.items():
                path = "index"
                try:
                    job.result()
                except Exception as exc:
                    print(f"::warning::HDX {iso} {type(exc).__name__}")
                    if iso not in port_coverage.COUNTRIES:
                        continue
                    try:
                        update(iso, direct=True)
                        path = "direct"
                    except Exception as fallback:
                        print(
                            f"::warning::HDX recovery {iso} {type(fallback).__name__}"
                        )
                        continue
                for pid in by[iso]:
                    ports[pid]["activityCheck"] = path


def capture(site, old, now):
    """Keep the first available forecast per UTC date. Never recreate lost issues."""
    history = old.get("issues", []) if site.get("point") == old.get("point") else []
    cutoff = int(now.timestamp()) - 90 * 86400
    history = [r for r in history if cutoff <= r[0] <= int(now.timestamp())]
    if (
        site.get("fallback")
        or not site.get("hours")
        or (history and history[-1][0] // 86400 == int(now.timestamp()) // 86400)
    ):
        return history

    def window(day):
        rows = site["hours"][24 * day : 24 * (day + 1)]
        if len(rows) != 24 or any(r[5] is None for r in rows):
            return None
        return [max(r[5] for r in rows), sum(r[5] >= 2 for r in rows)]

    return (
        history
        + [
            [
                int(now.timestamp()),
                site["start"],
                *[window(day) for day in (0, 3, 5, 7)],
            ]
        ]
    )[-90:]


def enrich(result, previous, now):
    ports = result["ports"]
    old = previous.get("ports", {})
    reports = json.loads((HERE / "port_reports.json").read_text())
    source = os.getenv("PORT_CHINA_FILE")
    if source:
        for pid, item in json.loads(Path(source).read_text()).items():
            candidate = port_china.build(pid, item, now)
            current = reports[pid]
            if candidate["day"] < current["day"] or (
                candidate["day"] == current["day"]
                and candidate["count"] != current["count"]
            ):
                raise ValueError("older/conflicting local report")
            reports[pid] = candidate
    terminals = json.loads((HERE / "port_terminals.json").read_text())
    for pid, site in ports.items():
        site.pop("cyclone", None)
        if pid in terminals:
            site["terminal"] = terminals[pid]
        site["issues"] = capture(site, old.get(pid, {}), now)
        site.pop("winter", None)
        site.pop("radar", None)
        site.pop("report", None)
        site.pop("portnet", None)
        if pid in reports:
            report = verified_report(reports[pid], now)
            # Track the dashboard feed separately from optional local exports.
            prior = old.get(pid, {}).get("report", {}).get("verification", {})
            report["verification"] = port_china.track(report, prior, now)
            site["report"] = report
    try:
        weekly(ports, old, now)
    except Exception as exc:
        print(f"::warning::HDX index {type(exc).__name__}")
    for code in FI.values():
        pid = "port" + code
        if pid in ports:
            port_visits.retain_reference(ports[pid], old.get(pid, {}), now)
    payload = {}
    dwt = {}
    try:
        if now >= port_visits.CUTOVER:
            payload = port_visits.visits(port_baltic.fetch, now)
            dwt = {
                imo: row[0]
                for imo, row in json.loads(
                    (HERE / "port_bulk_dwt.json").read_text()
                ).items()
            }
        else:
            start = (now - timedelta(days=175)).strftime("%Y-%m-%dT00:00:00Z")
            payload = port_baltic.fetch(
                "port-call/v1/port-calls?from=" + start + "&vesselTypeCode=60"
            )
            try:
                since = (now - timedelta(days=365)).strftime("%Y-%m-%dT00:00:00.000Z")
                dwt = port_movements.sizes(
                    port_baltic.fetch("port-call/v1/vessel-details?from=" + since)
                )
            except Exception as exc:
                print(f"::warning::Portnet vessel sizes {type(exc).__name__}")
                dwt = {}
        for pid, summary in portnet(payload, now, FI, dwt).items():
            if payload.get("version") == 2:
                summary["version"] = 2
                summary["coverageDays"] = min(
                    168, (min(now, dt(summary["issued"])) - port_visits.CUTOVER).days
                )
                if summary["coverageDays"] < 168:
                    summary["turnover"] = []
                    summary["service"] = []
                    for window in summary["windows"]:
                        window.update(typical=None, matched=0, berths=0)
            if pid in ports:
                if summary.get("coverageDays") == 168:
                    ports[pid].pop("visitReference", None)
                ports[pid]["portnet"] = summary
    except Exception as exc:
        print(f"::warning::Portnet {type(exc).__name__}")
        for pid in ports:
            cached = old.get(pid, {}).get("portnet")
            if (
                cached
                and (now < port_visits.CUTOVER or cached.get("version") == 2)
                and timedelta(0) <= now - dt(cached["at"]) < timedelta(hours=30)
            ):
                ports[pid]["portnet"] = dict(cached, fallback=True)
    port_baltic.collect(ports, payload, FI, dwt)
    for pid, site in ports.items():
        if site.get("aisSource"):
            compare_anchors(site, old.get(pid, {}), now)
    port_context.collect_cyclones(ports, now)
    port_movements.collect(ports, old, now)
    port_regional.collect(ports, old, now)
    port_lineups.collect(ports, old, now, compare_samples)
    port_bulletins.collect(ports, old, now)
    port_local_sources.collect(ports, old, now)
    port_queue.collect(ports, old, now)
    port_coverage.observe(ports, now)
    result["coverage"] = port_coverage.coverage(ports, old, now)
    print("Country coverage", result["coverage"])
    for pid in port_regional.WEST.keys() & ports.keys():
        data = ports[pid].get("regional")
        if data and not data.get("fallback"):
            previous = old.get(pid, {}).get("regional", {})
            if previous.get("kind") != data["kind"]:
                previous = {}
            compare_samples(data, previous, data, now)


def compare_anchors(site, old, now):
    # Keep one complete KST sample per date. Compare only similar times of day.
    source = site["aisSource"]
    prior = old.get("aisSource", {})
    if prior.get("code") != source["code"] or old.get("point") != site["point"]:
        prior = {}
    current = site.get("radar")
    if current and (not current.get("bulk") or current["unclassifiedAnchor"]):
        current = None
    compare_samples(source, prior, current, now)


def compare_samples(source, prior, current, now):
    offset = timedelta(hours=9)
    rows = {}
    if prior:
        for stamp, n in prior.get("samples", []):
            t = dt(stamp)
            if timedelta(0) <= now - t <= timedelta(days=36):
                rows[(t + offset).date()] = [stamp, n]
    if current:
        t = dt(current["at"])
        day = (t + offset).date()
        comparable = []
        for date_key, (stamp, count) in rows.items():
            gap = (t - dt(stamp)).total_seconds() / 3600
            if (
                date_key < day
                and 20 <= gap <= 35 * 24 + 2
                and abs(gap - round(gap / 24) * 24) <= 2
            ):
                comparable.append(count)
        current["days"] = len(comparable)
        if len(comparable) >= 14:
            current["stats"] = crowd(current["anchor"], comparable)
        rows.setdefault(day, [current["at"], current["anchor"]])
    source["samples"] = list(rows.values())[-36:]


def audit(result, now):
    """Check the final publishable snapshot, keeping stale inputs out of live totals."""
    ports = result["ports"]
    hour = int(now.timestamp()) // 3600 * 3600
    scores = {}
    for day in (0, 3, 5, 7):
        count = 0
        for s in ports.values():
            i = (hour - s.get("start", hour)) // 3600 + day * 24
            if (
                not s.get("fallback")
                and 0 <= i < len(s["hours"])
                and s["hours"][i][5] is not None
            ):
                count += 1
        scores[str(day)] = count
    print(f"Forecast availability {scores} / {len(ports)}")

    feeds = {}
    for key, targets in [
        ("lineup", port_lineups.SOURCES.keys()),
        ("bulletin", port_bulletins.PORTS.keys()),
        ("movements", port_movements.NSW.keys() | {"port1099"}),
        (
            "regional",
            port_regional.WEST.keys()
            | port_regional.AFRICA.keys()
            | port_regional.INDO.keys()
            | port_regional.port_queensland.PORTS.keys()
            | port_regional.port_korea.PORTS.keys()
            | {"port1160", "port187", "port391"},
        ),
    ]:
        counts = dict(live=0, stale=0, failed=0)
        for pid in sorted(targets & ports.keys()):
            data = ports[pid].get(key)
            if not data or data.get("fallback"):
                counts["failed"] += 1
                continue
            if key == "lineup" and (
                data["over7"] > data["timed"]
                or data["timed"] > data["anchor"]
                or sum(data["sizes"].values()) > data["anchor"]
            ):
                raise ValueError("inconsistent offshore counts")
            valid = port_coverage.valid(data, now)
            counts["live" if valid else "stale"] += 1
        print(f"{key} {counts}")
        if counts["failed"]:
            print(f"::warning::{key} unavailable for {counts['failed']} ports")
        feeds[key] = counts
    result["audit"] = dict(berth=scores, feeds=feeds)
