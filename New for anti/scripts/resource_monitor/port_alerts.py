"""Shadow alert trial. Same port, scope and calendar lead. No waiting-time inference."""

from datetime import date, timedelta
from math import ceil
from statistics import median

# Trial costs, not estimates of commercial loss.
BUSY, SEVERE, FALSE = 3, 5, 1
VERSION = 1


def jump(series, day, cuts):
    """A material, unusual one-day increase into at least the watch band."""
    end = date.fromisoformat(day)
    prev = str(end - timedelta(days=1))
    if prev not in series or series[day] < cuts[1]:
        return None
    start = str(end - timedelta(days=90))
    changes = []
    for d, count in series.items():
        if start < d < day:
            old = str(date.fromisoformat(d) - timedelta(days=1))
            if old in series:
                changes.append(count - series[old])
    if len(changes) < 15:
        return None
    threshold = max(2, sorted(changes)[ceil(0.9 * len(changes)) - 1])
    delta = series[day] - series[prev]
    if delta >= threshold:
        return {"delta": delta, "threshold": threshold, "pairs": len(changes)}


def analogs(series, record, expected):
    """Match the latest count and optionally the contemporaneous arrival list.

    No target later than the observed report is eligible. Neighbor labels use
    the issue's fixed grade thresholds. A tie at the boundary includes all ties.
    """
    day = record["observed"]
    observed = date.fromisoformat(day)
    span = date.fromisoformat(record["target"]) - observed
    start = str(observed - timedelta(days=90))
    pairs = []
    for d, count in series.items():
        if not start <= d < day:
            continue
        end = str(date.fromisoformat(d) + span)
        if end <= day and end in series:
            pairs.append((d, count, series[end]))
    if len(pairs) < 12:
        return None

    def score(inputs):
        # Scale each feature by its historical median absolute deviation.
        for values, current in inputs:
            center = median(values)
            scale = max(1, median(abs(x - center) for x in values))
            yield [abs(x - current) / scale for x in values]

    def trial(rows, use_schedule):
        features = [([n for d, n, y in rows], record["base"])]
        if use_schedule:
            features.append(([expected[d] for d, n, y in rows], expected[day]))
        distances = [sum(x) for x in zip(*score(features))]
        radius = sorted(distances)[11]
        targets = [r[2] for r, dist in zip(rows, distances) if dist <= radius]
        busy, severe = record["cuts"][2:]
        b = sum(busy <= y < severe for y in targets)
        s = sum(y >= severe for y in targets)
        alarm = BUSY * b + SEVERE * s > FALSE * (len(targets) - b - s)
        return {"n": len(targets), "busy": b, "severe": s, "alarm": alarm}

    result = {"version": VERSION, "counts": trial(pairs, False)}
    paired = [r for r in pairs if r[0] in expected]
    if day in expected and len(paired) >= 12:
        result.update(scheduled=trial(paired, True), expected=expected[day])
    return result


def loss(grade):
    return SEVERE if grade == 5 else BUSY if grade == 4 else 0


def evaluate_alerts(rows):
    """Score each candidate on its own paired sample including false positives."""
    output = {}
    for key in ("counts", "scheduled"):
        pairs = []
        for r in rows:
            if key == "scheduled" and r.get("scheduleExcluded"):
                continue
            trial = r.get("trial") or {}
            if trial.get("version") != VERSION or key not in trial or not r.get("cuts"):
                continue
            busy, severe = r["cuts"][2:]
            actual = r["actual"]
            penalty = loss(5 if actual >= severe else 4 if actual >= busy else 0)
            pairs.append(
                (penalty, trial[key]["alarm"], r["estimate"] >= busy, r["base"] >= busy)
            )
        if not pairs:
            continue

        def cost(index, pairs=pairs):
            return sum(
                FALSE if p[index] and not p[0] else p[0] if not p[index] else 0
                for p in pairs
            )

        confirmed = sum(bool(p[0]) and p[1] for p in pairs)
        false = sum(not p[0] and p[1] for p in pairs)
        missed = sum(bool(p[0]) and not p[1] for p in pairs)
        severe = sum(p[0] == SEVERE and not p[1] for p in pairs)
        output[key] = {
            "n": len(pairs),
            "confirmed": confirmed,
            "false": false,
            "missed": missed,
            "severeMissed": severe,
            "cost": cost(1),
            "point": cost(2),
            "persistence": cost(3),
            "silent": sum(p[0] for p in pairs),
        }
    return output
