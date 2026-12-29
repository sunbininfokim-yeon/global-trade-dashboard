"""Forecast anchored bulk counts, never queue lengths or wait times."""

import json
import math
import re
from datetime import timezone, date, datetime, timedelta
from math import ceil
from pathlib import Path
from statistics import mean, median


def forecast(series, today, inputs=None):
    inputs = inputs or {}
    days = sorted(d for d in series if d <= today)
    if len(days) < 20:
        return []
    lag = (today - days[-1]).days
    if lag > 3:
        return []

    def predict(i, lead):
        window = days[i - 9 : i + 1]
        if len(window) < 10 or (days[i] - window[0]).days > 56:
            return None
        counts = [series[x] for x in window]
        weight = 0.5 ** (lead / 3)
        return median(counts) * (1 - weight) + counts[-1] * weight

    result = []
    for horizon in (3, 5, 7):
        lead = horizon + lag
        estimate = predict(len(days) - 1, lead)
        if estimate is None:
            continue
        errors = []
        baseline = []
        records = []
        paired = []
        latest = inputs.get(days[-1])
        for j, target in enumerate(days):
            # One prediction per real outcome. Never use observations after the cutoff.
            i = j - 1
            while i >= 0 and (target - days[i]).days < lead:
                i -= 1
            if i < 9:
                continue
            gap = (target - days[i]).days
            if gap > lead + 2:
                continue
            pred = predict(i, gap)
            if pred is None:
                continue
            x = inputs.get(days[i])
            enhanced = adjust(pred, x, records, days[i])
            records.append((target, x, series[target] - pred))
            if (
                enhanced is not None
                and latest
                and (x[1] is None) == (latest[1] is None)
            ):
                paired.append(
                    (
                        abs(series[target] - enhanced),
                        abs(series[target] - pred),
                        abs(series[target] - series[days[i]]),
                    )
                )
            errors.append(abs(series[target] - pred))
            baseline.append(abs(series[target] - series[days[i]]))
        if len(errors) < 12:
            continue
        candidate = adjust(estimate, latest, records, days[-1])
        trial = None
        if candidate is not None and paired:
            new, old, persist = map(list, zip(*paired))
            half = len(new) // 2
            use = (
                len(new) >= 12
                and mean(new) < 0.95 * mean(old)
                and mean(new) < mean(persist)
                and mean(new[half:]) <= mean(old[half:])
            )
            trial = dict(
                n=len(new),
                model=round(mean(new), 2),
                original=round(mean(old), 2),
                due=latest[1] is not None,
                used=use,
            )
            if use:
                estimate, errors, baseline = candidate, new, persist
        mae = mean(errors)
        base = mean(baseline)
        if round(mae, 2) >= round(base, 2):
            continue
        width = sorted(errors)[ceil(0.8 * len(errors)) - 1]
        change = estimate - series[days[-1]]
        result.append(
            dict(
                comparison=trial,
                day=horizon,
                target=str(today + timedelta(days=horizon)),
                estimate=round(estimate),
                low=max(0, int(estimate - width)),
                high=ceil(estimate + width),
                trend="증가 예상"
                if change > mae
                else "감소 예상"
                if change < -mae
                else "방향 불확실",
                n=len(errors),
                mae=round(mae, 2),
                baseline=round(base, 2),
                observed=str(days[-1]),
            )
        )
    return result


def features(item, facility, pid):
    """Context at each issue. No future outcome, no tonne-to-ship conversion."""
    data = {}
    rows = sorted(item["rows"])
    for i, (stamp, _, tonnes, _) in enumerate(rows):
        if tonnes is None:
            continue
        day = date.fromisoformat(stamp)
        past = [r for r in rows[:i] if 0 < (day - date.fromisoformat(r[0])).days <= 56]
        volumes = [v for _, _, v, _ in past if v is not None][-10:]
        if len(volumes) < 8 or not median(volumes):
            continue
        # Physical benchmarks are not inferred for a broader port than the terminal.
        reference = 20 if pid == "port1266" else median(volumes)
        activity = max(-2, min(2, (tonnes - median(volumes)) / reference))
        planned = item.get("expected", {})
        demand = None
        if stamp in planned:
            prev = [planned[d] for d, *_ in past if d in planned][-10:]
            if len(prev) >= 8:
                scale = (
                    facility["berths"]
                    if pid in ("port1266", "port154")
                    else max(1, median(prev))
                )
                demand = max(-2, min(2, (planned[stamp] - median(prev)) / scale))
        data[day] = (activity, demand)
    return data


def adjust(base, x, records, cutoff):
    """Ridge fit to baseline residuals. Only use labels already known at issue."""
    if x is None:
        return None
    use_due = x[1] is not None
    history = [
        (z, r)
        for target, z, r in records
        if target < cutoff and z is not None and (not use_due or z[1] is not None)
    ][-60:]
    if len(history) < 10:
        return None
    aa = bb = 4.0
    ab = ar = br = 0.0
    for (a, b), r in history:
        b = b if use_due else 0
        aa += a * a
        ab += a * b
        bb += b * b
        ar += a * r
        br += b * r
    det = aa * bb - ab * ab
    return max(
        0, base + (x[0] * (bb * ar - ab * br) + (x[1] or 0) * (aa * br - ab * ar)) / det
    )


# Public numeric observations stay local. Export only the dated comparison and forecast.
CAPACITY = {"port154": 17, "port1266": 3}
PORTS = {"port154", "port1266", "port1072", "port1195"}


def replay(series, inputs):
    """Replay the daily morning issue. Use only reports dated strictly before the forecast date."""
    results = []
    dates = sorted(series)
    for h in (3, 5, 7):
        trials = []
        for target in dates[-90:]:
            issue = target - timedelta(days=h)
            known = {d: series[d] for d in dates if d < issue}
            if len(known) < 20:
                continue
            forecasts = forecast(
                known, issue, {d: inputs[d] for d in known if d in inputs}
            )
            for x in forecasts:
                if x["day"] != h:
                    continue
                actual = series[target]
                base = known[max(known)]
                trials.append(
                    (
                        target,
                        abs(x["estimate"] - actual),
                        abs(base - actual),
                        x["low"] <= actual <= x["high"],
                    )
                )
        if trials:
            targets, errors, baseline, hits = zip(*trials)
            results.append(
                dict(
                    day=h,
                    n=len(trials),
                    first=str(min(targets)),
                    through=str(max(targets)),
                    mae=round(mean(errors), 2),
                    baseline=round(mean(baseline), 2),
                    hits=sum(hits),
                )
            )
    return results


def build(pid, item, now):
    today = (now + timedelta(hours=8)).date()
    if pid not in PORTS:
        raise ValueError("scope")
    series = {}
    banned = set(item.get("excluded", {}))
    conflicts = dict(item.get("conflicts", {}))
    if item.get("comparison"):
        conflicts["2026-12-25"] = item["comparison"]
    for day, ref in conflicts.items():
        if not re.fullmatch(
            date.fromisoformat(day).strftime("%y%m%d") + r"\d{2}/[A-F0-9]{16}", ref
        ):
            raise ValueError("conflict URL")
    banned.update(conflicts)
    for d, n, vol, ref in item["rows"]:
        day = date.fromisoformat(d)
        if (
            day > today
            or d in series
            or type(n) != int
            or n < 0
            or not re.fullmatch(day.strftime("%y%m%d") + r"\d{2}/[A-F0-9]{16}", ref)
        ):
            raise ValueError("invalid China report")
        if vol is not None and (
            type(vol) not in (int, float) or not math.isfinite(vol) or vol < 0
        ):
            raise ValueError("volume")
        series[d] = (n, vol, ref)
    for d, n in item.get("expected", {}).items():
        if d not in series or type(n) != int or n < 0:
            raise ValueError("expected")
    last = max(series)
    n, vol, ref = series[last]
    previous = []
    for week in range(1, 5):
        d = str(date.fromisoformat(last) - timedelta(weeks=week))
        if d in series and d not in banned:
            previous.append([d, series[d][0], series[d][2]])
    comparison = conflicts.get(last)
    report = dict(
        scope=item["scope"],
        day=last,
        count=n,
        ref=ref,
        previous=previous,
        comparison=comparison,
    )
    if comparison:
        return report
    if last in banned:
        raise ValueError("unresolved report")
    clean = dict(item, rows=[r for r in item["rows"] if r[0] not in banned])
    data = {date.fromisoformat(d): r[0] for d, r in series.items() if d not in banned}
    inputs = features(clean, dict(berths=CAPACITY.get(pid)), pid)
    report["replay"] = replay(data, inputs)
    forecasts = []
    # Archive projections for the next daily collector runs; never treat them as new reports.
    for offset in range(4):
        issue = (now + timedelta(hours=9)).date() + timedelta(days=offset)
        for x in forecast(data, issue, inputs):
            forecasts.append(dict(x, as_of=str(issue)))
    flow = dict(volume=vol, due=item.get("expected", {}).get(last))
    for k, v in item.get("supply", {}).get(last, {}).items():
        if (
            k not in ("stock", "inbound")
            or type(v) not in (int, float)
            or not math.isfinite(v)
            or v < 0
        ):
            raise ValueError("supply")
        flow[k] = v
    # A large stock-flow discrepancy is a review flag, never a numerical correction.
    prev = str(date.fromisoformat(last) - timedelta(days=1))
    stock = item.get("supply", {}).get(prev, {}).get("stock")
    if (prev in series and prev not in banned and type(stock) in (int, float)
            and vol is not None and "stock" in flow and "inbound" in flow):
        gap = stock + flow["inbound"] - vol - flow["stock"]
        if abs(gap) > max(10, 0.1 * stock, vol):
            flow.pop("inbound")
            report["inboundReview"] = True
    report.update(flow=flow, forecast=forecasts)
    return report


def track(report, prior, now, item=None):
    """Score only forecasts actually generated on their issue day, once per horizon."""
    today = (now + timedelta(hours=9)).date()
    observed = report["day"]
    cutoff = str(today - timedelta(days=89))
    scope = report["scope"]
    records = {}
    if prior.get("scope") == scope:
        records = {
            (x["issued"], x["day"]): dict(x)
            for x in prior["records"]
            if cutoff <= x["issued"] <= str(today)
        }
    bad = set()
    facts = {}
    if item is not None:
        bad.update(item.get("excluded", {}))
        bad.update(item.get("conflicts", {}))
        if item.get("comparison"):
            bad.add("2026-12-25")
        facts = {d: n for d, n, _, _ in item["rows"] if d <= observed}
    if report.get("comparison"):
        bad.add(observed)
    else:
        facts[observed] = report["count"]
        for x in report.get("forecast", []):
            h = x["day"]
            if (
                x["as_of"] != str(today)
                or x["observed"] != observed
                or h not in (3, 5, 7)
                or x["target"] != str(today + timedelta(days=h))
                or not 0 <= (today - date.fromisoformat(observed)).days <= 3
                or x["n"] < 12
                or x["mae"] >= x["baseline"]
            ):
                continue
            records.setdefault(
                (str(today), h),
                dict(
                    issued=str(today),
                    day=h,
                    target=x["target"],
                    observed=observed,
                    base=report["count"],
                    estimate=x["estimate"],
                ),
            )
    for x in records.values():
        target = x["target"]
        if (
            x["observed"] in bad
            or target in bad
            or facts.get(x["observed"], x["base"]) != x["base"]
        ):
            x["excluded"] = True
            x.pop("actual", None)
        if target in facts and target <= str(today) and not x.get("excluded"):
            x["actual"] = facts[target]
    metrics = []
    for h in (3, 5, 7):
        matches = [x for x in records.values() if x["day"] == h and "actual" in x]
        if not matches:
            continue

        def mae(field):
            return round(mean(abs(x[field] - x["actual"]) for x in matches), 2)

        metrics.append(
            dict(
                day=h,
                n=len(matches),
                mae=mae("estimate"),
                baseline=mae("base"),
                through=max(x["target"] for x in matches),
            )
        )
    return dict(scope=scope, records=list(records.values()), metrics=metrics)


def export(source, target, now):
    data = json.loads(Path(source).read_text())
    if set(data) != PORTS:
        raise ValueError("missing ports")
    summaries = {pid: build(pid, item, now) for pid, item in data.items()}
    old = json.loads(target.read_text()) if target.exists() else {}
    if old:
        for pid, row in old.items():
            current = summaries[pid]
            if current["day"] < row["day"] or (
                current["day"] == row["day"] and current["count"] != row["count"]
            ):
                raise ValueError("older/conflicting report")
    for pid, current in summaries.items():
        current["verification"] = track(
            current, old.get(pid, {}).get("verification", {}), now, data[pid]
        )
    temp = target.with_suffix(".tmp")
    temp.write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    temp.replace(target)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    export(args.source, args.target, datetime.now(timezone.utc))
