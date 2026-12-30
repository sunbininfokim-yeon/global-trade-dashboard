"""Shadow alert trial. Same port, scope and calendar lead. No waiting-time inference."""

from datetime import date, timedelta
from math import ceil
from statistics import median

# Trial costs, not estimates of commercial loss.
BUSY, SEVERE, FALSE = 3, 5, 1
VERSION = 1
PRIOR_WEIGHT = 12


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

    # Shrink a small group of neighbours toward the port's own 90-day
    # prevalence. Neither the current count nor future targets enter this prior.
    history = [n for d, n in series.items() if start <= d < day]
    busy, severe = record["cuts"][2:]
    prior_margin = sum(
        SEVERE if n >= severe else BUSY if n >= busy else -FALSE for n in history
    )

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
        b = sum(busy <= y < severe for y in targets)
        s = sum(y >= severe for y in targets)
        margin = BUSY * b + SEVERE * s - FALSE * (len(targets) - b - s)
        raw = {"n": len(targets), "busy": b, "severe": s, "alarm": margin > 0}
        if len(history) >= 30:
            raw["adjusted"] = margin * len(history) + PRIOR_WEIGHT * prior_margin > 0
        return raw

    result = {"version": VERSION, "counts": trial(pairs, False)}
    paired = [r for r in pairs if r[0] in expected]
    if day in expected and len(paired) >= 12:
        result.update(scheduled=trial(paired, True), expected=expected[day])
    if len(history) >= 30:
        result["prior"] = {
            "n": len(history),
            "margin": prior_margin,
            "weight": PRIOR_WEIGHT,
        }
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
                (
                    penalty,
                    trial[key]["alarm"],
                    r["estimate"] >= busy,
                    r["base"] >= busy,
                    trial[key].get("adjusted"),
                )
            )
        if not pairs:
            continue

        output[key] = scores(pairs, 1)
        # Older issues have no frozen adjusted decision. Compare only the
        # intersection, never treating an unavailable trial as a negative.
        common = [p for p in pairs if p[4] is not None]
        if common:
            adjusted = scores(common, 4)
            adjusted["original"] = scores(common, 1)
            output[key]["adjusted"] = adjusted
    return output


def scores(pairs, index):
    def cost(i):
        return sum(
            FALSE if p[i] and not p[0] else p[0] if not p[i] else 0 for p in pairs
        )

    return {
        "n": len(pairs),
        "confirmed": sum(bool(p[0]) and p[index] for p in pairs),
        "false": sum(not p[0] and p[index] for p in pairs),
        "missed": sum(bool(p[0]) and not p[index] for p in pairs),
        "severeMissed": sum(p[0] == SEVERE and not p[index] for p in pairs),
        "cost": cost(index),
        "point": cost(2),
        "persistence": cost(3),
        "silent": sum(p[0] for p in pairs),
    }
