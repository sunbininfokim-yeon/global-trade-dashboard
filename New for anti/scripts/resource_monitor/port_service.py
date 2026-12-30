"""Paradip shadow model. Only publish aggregate verification, never an alert."""

import hashlib
import json
from datetime import date, timedelta
from pathlib import Path
from statistics import mean


def shift(day, days):
    return str(date.fromisoformat(day) + timedelta(days=days))


def inputs(bulletin, previous, series, today):
    rows = json.loads(Path(__file__).with_name("paradip_service.json").read_text())
    rows.update(previous.get("dailyService", {}))
    if not bulletin.get("fallback"):
        rows.update(bulletin.get("previousService", {}))
        if bulletin.get("service"):
            rows[bulletin["day"]] = dict(bulletin["service"], url=bulletin["url"])
    return {d: v for d, v in sorted(rows.items()) if d in series and d <= today}


def indicators(counts, expected, rows):
    signals = {}
    for d in counts.keys() & expected.keys():
        start = shift(d, -13)
        daily = [
            v["mv"]
            for k, v in rows.items()
            if start <= k <= d
            and v.get("status") == "matched"
            and type(v.get("mv")) == int
        ]
        if len(daily) >= 10:
            signals[d] = (
                counts[d] + expected[d] - 3 * mean(daily),
                len(daily),
                sum(daily),
            )
    return signals


def trial(record, counts, signals):
    d = record["observed"]
    if d not in signals:
        return None
    span = date.fromisoformat(record["target"]) - date.fromisoformat(d)
    pairs = []
    for prior, (value, _, _) in signals.items():
        if not shift(d, -90) <= prior < d:
            continue
        target = str(date.fromisoformat(prior) + span)
        if target <= d and target in counts:
            pairs.append((round(abs(value - signals[d][0]), 9), counts[target]))
    if len(pairs) < 12:
        return None
    radius = sorted(pairs)[11][0]
    values = [n for dist, n in pairs if dist <= radius]
    busy, severe = record["cuts"][2:]
    alarm = sum(5 if v >= severe else 3 if v >= busy else -1 for v in values) > 0
    return alarm, len(values)


def fingerprint(day, series, expected, rows):
    # Earliest analog uses the preceding 13 days. Revisions invalidate this trial only.
    start = shift(day, -103)
    data = [
        [d, n, expected.get(d), rows.get(d, {}).get("digest")]
        for d, n in sorted(series.items())
        if start <= d <= day
    ]
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


def freeze(book, series, expected, rows, today, bulletin):
    signals = indicators(series, expected, rows)
    for record in book.values():
        d = record["observed"]
        if "serviceTrial" in record:
            if record["serviceTrial"]["input"] != fingerprint(
                d, series, expected, rows
            ):
                record["serviceExcluded"] = True
            continue
        if record["issued"] != today or "issuedAt" in record or record.get("excluded"):
            continue
        record["sourceAt"] = bulletin["at"]
        record["sourceUrl"] = bulletin["url"]
        record["sourceDigest"] = rows.get(d, {}).get("digest")
        record["modelVersion"] = "paradip-mv-1"
        if "scheduled" not in record.get("trial", {}):
            record["unscored"] = "schedule"
            continue
        if d not in signals:
            record["unscored"] = "history"
            continue
        candidate = trial(record, series, signals)
        if candidate is None:
            record["unscored"] = "analogs"
            continue
        value, days, total = signals[d]
        record["serviceTrial"] = dict(
            alarm=candidate[0],
            neighbors=candidate[1],
            value=round(value, 4),
            days=days,
            total=total,
            input=fingerprint(d, series, expected, rows),
        )


def score_events(records, series, thresholds, prior, jump):
    for r in records:
        if "actual" not in r or r.get("excluded") or not r.get("cuts"):
            continue
        day = r["target"]
        prev = series.get(shift(day, -1))
        if prev is None:
            if "events" in r:
                r["eventsExcluded"] = True
            continue
        cuts = thresholds(prior(series, day))
        events = dict(previous=prev, entered=prev < r["cuts"][2] <= r["actual"])
        if (
            cuts
            and sum(
                shift(day, -90) < k < day and shift(k, -1) in series for k in series
            )
            >= 15
        ):
            events["jumped"] = bool(jump(series, day, cuts))
        if (
            "events" in r
            and "jumped" not in r["events"]
            and "jumped" in events
            and r["events"]["previous"] == prev
        ):
            r["events"] = events
        if r.get("events", events) != events:
            r["eventsExcluded"] = True
        r.setdefault("events", events)


def summary(records, today):
    output = []
    for h in (3, 5, 7):
        group = [r for r in records if r["h"] == h and r.get("cuts")]
        if not group:
            continue
        completed = [r for r in group if "actual" in r]
        sample = [r for r in completed if not r.get("eventsExcluded")]

        def event(label, rows=sample):
            eligible = [r for r in rows if label in r.get("events", {})]
            return dict(
                n=len(eligible), cases=sum(r["events"][label] for r in eligible)
            )

        result = dict(
            h=h, graded=len(completed), entered=event("entered"), jumped=event("jumped")
        )
        trials = [r for r in group if r.get("modelVersion") == "paradip-mv-1"]
        if trials:
            paired = [
                r
                for r in trials
                if "actual" in r
                and "serviceTrial" in r
                and not r.get("serviceExcluded")
                and not r.get("scheduleExcluded")
            ]
            result["service"] = dict(
                issued=len(trials),
                paired=len(paired),
                unavailable=sum("unscored" in r for r in trials),
                corrected=sum(
                    bool(r.get("serviceExcluded") or r.get("scheduleExcluded"))
                    for r in trials
                ),
                overdue=sum(r["target"] < today and "actual" not in r for r in trials),
            )
            if paired:
                result["service"]["scores"] = compare(paired)
        output.append(result)
    return output


def compare(rows):
    plans = {
        "scheduled": lambda r: r["trial"]["scheduled"]["alarm"],
        "combined": lambda r: r["serviceTrial"]["alarm"],
        "counts": lambda r: r["trial"]["counts"]["alarm"],
        "keep": lambda r: r["base"] >= r["cuts"][2],
        "silent": lambda r: False,
    }

    def score(decision):
        busy = [r for r in rows if r["actual"] >= r["cuts"][2]]
        missed = [r for r in busy if not decision(r)]
        severe = sum(r["actual"] >= r["cuts"][3] for r in missed)
        false = sum(decision(r) and r["actual"] < r["cuts"][2] for r in rows)
        result = dict(
            confirmed=len(busy) - len(missed),
            missed=len(missed),
            false=false,
            severeMissed=severe,
            cost=false + 3 * len(missed) + 2 * severe,
        )
        for label in ("entered", "jumped"):
            candidates = [
                r
                for r in rows
                if label in r.get("events", {}) and not r.get("eventsExcluded")
            ]
            positives = [r for r in candidates if r["events"][label]]
            result[label] = dict(
                n=len(candidates),
                cases=len(positives),
                hits=sum(decision(r) for r in positives),
                dates=len({r["target"] for r in positives}),
            )
        return result

    return {k: score(fn) for k, fn in plans.items()}
