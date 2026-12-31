"""Relative queue pressure. Never translate an anchor count to waiting hours."""

import json
import port_service
from datetime import date, datetime, timedelta
from math import ceil
from pathlib import Path
from statistics import mean, median

import port_alerts
from port_coverage import recent, valid

SEED = Path(__file__).with_name("port_queue_seed.json")
HORIZONS = (3, 5, 7)
KST = timedelta(hours=9)
SCOPES = {
    "port883": "파라디프 · 작업 준비 완료 대기선(MV)",
    "port1048": "바이아블랑카 항만권 · 정박 명단 전체",
    "port1160": "산투스 · 확인된 건화물 정박선",
    "port885": "파라나과 · 확인된 건화물 외항선",
    "port458": "헤이포인트 · 벌크선 정박",
    "port398": "글래드스톤 · 벌크선 정박",
    "port0": "애벗포인트 · 벌크선 정박",
    "port432": "광양 · 재항 벌크선(1만 GT 이상)",
    "port915": "포항 · 재항 벌크선(1만 GT 이상)",
    "port1067": "평택·당진 · 재항 벌크선(1만 GT 이상)",
    "port494": "인천 · 재항 벌크선(1만 GT 이상)",
    "port1309": "동해 · 재항 벌크선(1만 GT 이상)",
    "port608": "군산 · 재항 벌크선(1만 GT 이상)",
    "port1338": "울산 · 재항 벌크선(1만 GT 이상)",
    "port391": "제럴턴 · 전 선종 정박선",
    "port190": "번버리 · 벌크선 정박",
    "port331": "에스페란스 · 벌크선 정박",
    "port1099": "리처즈베이 · 항만 정박 명단 전체",
    "port1133": "살다냐베이 · 내항 정박",
    "port948": "포트엘리자베스 · 항만 정박",
}


def write_seed(seed):
    """One observation per line, so that a rebuild reads well in review."""
    blocks = (
        f"  {json.dumps(pid)}: [\n"
        + ",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in series)
        + "\n  ]"
        for pid, series in seed.items()
    )
    SEED.write_text("{\n" + ",\n".join(blocks) + "\n}\n")


def shift(day, days):
    return str(date.fromisoformat(day) + timedelta(days=days))


def thresholds(counts):
    # Grade transitions are the first counts strictly above the empirical cutoffs.
    if len(counts) < 30 or len(set(counts)) < 3:
        return None
    ordered = sorted(counts)
    q = lambda p: ordered[ceil(len(ordered) * p) - 1]
    low = q(0.2)
    watch = max(low + 1, q(0.7) + 1, 2)
    busy = max(watch + 1, q(0.85) + 1)
    extreme = max(busy + 1, q(0.95) + 1)
    return [low, watch, busy, extreme]


def level(n, cuts):
    return 1 + sum(n >= x for x in cuts) if cuts else None


def prior(series, day):
    start = shift(day, -90)
    return [series[d] for d in sorted(series) if start <= d < day]


def make_record(issued, h, observed, base, history, estimate=None):
    # A short-window median dampens single-day spikes. Hold the grade scale fixed.
    if estimate is None:
        w = 0.5 ** (
            ((date.fromisoformat(issued) - date.fromisoformat(observed)).days + h) / 3
        )
        estimate = round(base * w + median((history + [base])[-10:]) * (1 - w))
    return dict(
        issued=issued,
        h=h,
        target=shift(issued, h),
        observed=observed,
        base=base,
        estimate=estimate,
        cuts=thresholds(history),
    )


def issue(series, expected, issued, h, obs, counts, estimate=None):
    record = make_record(issued, h, obs, series[obs], counts, estimate)
    trial = port_alerts.analogs(series, record, expected)
    if trial:
        record["trial"] = trial
    return record


def metrics(records, today=None):
    result = []
    for h in HORIZONS:
        rows = [
            r
            for r in records
            if r["h"] == h and "actual" in r and not r.get("excluded")
        ]
        if not rows:
            continue

        # Include overdue missing targets in the denominator. No imputation.
        missing = (
            sum(
                r["h"] == h
                and "actual" not in r
                and not r.get("excluded")
                and r["target"] < today
                for r in records
            )
            if today
            else 0
        )

        def error(field, rows=rows):
            return mean(abs(r["actual"] - r[field]) for r in rows)

        labels = [
            (level(r["estimate"], r["cuts"]), level(r["actual"], r["cuts"]))
            for r in rows
            if r["cuts"]
        ]

        def direction(x):
            return (x > 0) - (x < 0)

        mae, base = error("estimate"), error("base")
        misses = [b for a, b in labels if a < 4 <= b]
        false = sum(a >= 4 > b for a, b in labels)
        loss = port_alerts.loss
        keep = [
            (level(r["base"], r["cuts"]), level(r["actual"], r["cuts"]))
            for r in rows
            if r["cuts"]
        ]
        result.append(
            dict(
                h=h,
                trials=port_alerts.evaluate_alerts(rows),
                missing=missing,
                false=false,
                severeMissed=misses.count(5),
                cost=sum(map(loss, misses)) + port_alerts.FALSE * false,
                silent=sum(loss(b) for a, b in labels),
                persistence=sum(
                    loss(b) if a < 4 else port_alerts.FALSE * (b < 4) for a, b in keep
                ),
                n=len(rows),
                mae=round(mae, 2),
                baseline=round(base, 2),
                graded=len(labels),
                hits=sum(a == b for a, b in labels),
                alarms=sum(a >= 4 for a, b in labels),
                confirmed=sum(a >= 4 and b >= 4 for a, b in labels),
                missed=sum(a < 4 <= b for a, b in labels),
                direction=sum(
                    direction(r["estimate"] - r["base"])
                    == direction(r["actual"] - r["base"])
                    for r in rows
                ),
                through=max(r["target"] for r in rows),
            )
        )
    return result


def blockers(m):
    """Return every failed publication condition, including missing observations."""
    reasons = []
    if not m or m["graded"] < 30:
        reasons.append("sample")
    if not m:
        return reasons
    if m["n"] < 4 * m["missing"]:
        reasons.append("coverage")
    if m["mae"] >= m["baseline"]:
        reasons.append("error")
    if m["hits"] * 2 < m["graded"]:
        reasons.append("grade")
    if m["confirmed"] + m["missed"] < 5:
        reasons.append("events")
    if m["confirmed"] < m["missed"]:
        reasons.append("recall")
    if m["confirmed"] * 2 < m["alarms"]:
        reasons.append("precision")
    if m["cost"] >= min(m["silent"], m["persistence"]):
        reasons.append("cost")
    return reasons


def publishable(m):
    return not blockers(m)


def audit_windows(records, scores, today):
    """Expose the next verification date without exposing tentative grades."""
    result = []
    for h in HORIZONS:
        rows = [r for r in records if r["h"] == h]
        if not rows:
            continue
        score = next((m for m in scores if m["h"] == h), None)
        open_days = sorted(
            r["target"] for r in rows if not r.get("excluded") and "actual" not in r
        )
        result.append(
            dict(
                h=h,
                nextTarget=next((d for d in open_days if d >= today), None),
                awaiting=sum(d >= today for d in open_days),
                late=sum(d < today for d in open_days),
                excluded=sum(bool(r.get("excluded")) for r in rows),
                graded=score["graded"] if score else 0,
                blockers=blockers(score),
            )
        )
    return result


def replay_records(series, expected):
    # At the start of each simulated day only earlier reports are visible.
    records = []
    for target in sorted(series)[-90:]:
        for h in HORIZONS:
            issued = shift(target, -h)
            obs = max((x for x in series if x < issued), default=None)
            if not obs or obs < shift(issued, -2):
                continue
            counts = prior(series, obs)
            if len(counts) < 30 or not thresholds(counts):
                continue
            records.append(
                dict(
                    issue(series, expected, issued, h, obs, counts),
                    actual=series[target],
                )
            )
    return records


def replay(series, expected=None):
    return metrics(replay_records(series, expected or {}))


def facts(pid, site, now):
    # Return scope, latest source day, usability and a list of dated counts.
    if site.get("report"):
        r = site["report"]
        clean = not r.get("comparison")
        return (
            r["scope"],
            r["day"],
            clean and recent(now, r["day"], 96),
            ([[r["day"], r["count"]]] if clean else []),
        )
    if pid in SCOPES:
        key = (
            "bulletin"
            if pid in ("port883", "port1048")
            else "lineup"
            if pid in ("port885", "port1160")
            else "movements"
            if pid == "port1099"
            else "regional"
        )
        r = site.get(key) or {}
        # Korean ports count every bulk carrier in port, at berth or at anchor.
        count = "ready" if pid == "port883" else "stock" if "stock" in r else "anchor"
        if count not in r:
            return SCOPES[pid], None, False, []
        dated = r.get("day")
        stamp = datetime.fromisoformat(r["at"].replace("Z", "+00:00"))
        day = dated or str((stamp + KST).date())
        rows = [[d, n] for d, n, _ in r.get("catchup", [])]
        if not r.get("fallback"):
            rows.append([day, r[count]])
        return SCOPES[pid], day, valid(r, now), rows
    if site.get("aisSource"):
        source = site["aisSource"]
        x = site.get("radar") or {}
        good = (
            bool(x.get("bulk"))
            and not x.get("unclassifiedAnchor")
            and recent(now, x.get("at"), 30)
        )
        day = (
            str((datetime.fromisoformat(x["at"].replace("Z", "+00:00")) + KST).date())
            if good
            else None
        )
        return (
            source["code"] + " · AIS 목적지 일치 벌크선 정박 표본",
            day,
            good,
            ([[day, x["anchor"]]] if good else []),
        )
    return None


def follow_jumps(old, series, queue, today):
    """Track next-day conditions, separately from 3/5/7-day forecasts."""
    book = {
        row["day"]: dict(row)
        for row in old.get("jumps", [])
        if shift(today, -89) <= row["day"] <= today
    }
    day = queue["day"]
    if queue.get("jump"):
        book.setdefault(
            day,
            dict(
                day=day,
                seen=today,
                count=queue["count"],
                delta=queue["jump"]["delta"],
                busy=queue["cuts"][2],
                target=shift(day, 1),
            ),
        )
    for d, row in book.items():
        target = row["target"]
        if (
            series.get(d) != row["count"]
            or series.get(shift(d, -1)) != row["count"] - row["delta"]
            or ("actual" in row and series.get(target) != row["actual"])
        ):
            row["excluded"] = True
        if not row.get("excluded") and target in series and target <= today:
            row.setdefault("actual", series[target])
            row.setdefault("checked", today)
    return list(book.values())


def evaluate(
    site, previous, scope, day, usable, observations, seed, today, schedules=None
):
    old = previous.get("queue", {})
    if (
        old.get("scope") != scope
        or old.get("version") != 1
        or previous.get("point") != site.get("point")
    ):
        old = {}
    series = {d: n for d, n, _ in seed if d <= today}
    series.update(dict(old.get("samples", [])))
    if site.get("report"):
        for d, n, _ in site["report"].get("previous", []):
            if d <= today:
                series[d] = n
    for d, n in observations:
        if d <= today and type(n) == int and n >= 0:
            # One fixed snapshot per day, except explicit corrections to dated reports.
            if site.get("report") or site.get("bulletin"):
                series[d] = n
            else:
                series.setdefault(d, n)
    report = site.get("report", {})
    if report.get("comparison"):
        series.pop(report["day"], None)
    series = {
        d: n for d, n in sorted(series.items()) if shift(today, -189) <= d <= today
    }
    live = bool(
        usable and day in series and day == max(series) and day >= shift(today, -3)
    )
    history = prior(series, day) if day else []
    cuts = thresholds(history)
    q = dict(
        version=1,
        scope=scope,
        day=day,
        live=live,
        n=len(history),
        cuts=cuts,
        base=median(history) if history else None,
        count=series.get(day),
        grade=level(series[day], cuts) if live else None,
        samples=[[d, n] for d, n in series.items()],
    )
    if live and not site.get("report") and not site.get("bulletin"):
        stamp = next(
            (
                site[key].get("at")
                for key in ("lineup", "movements", "regional", "radar")
                if {"anchor", "stock"} & set(site.get(key) or {})
                and not site[key].get("fallback")
            ),
            None,
        )
        current = dict(observations).get(day)
        if stamp and current is not None:
            q["fixedAt"] = stamp
            if day in dict(old.get("samples", [])):
                q["fixedAt"] = old.get("fixedAt") if old.get("day") == day else None
            q["latest"] = {"at": stamp, "count": current}
    if live and cuts:
        q["jump"] = port_alerts.jump(series, day, cuts)
    q["jumps"] = follow_jumps(old, series, q, today)
    expected = dict(schedules or {})
    expected.update(old.get("arrivals", {}))
    b = site.get("bulletin") or {}
    if isinstance(b, dict) and b.get("kind") == "paradip" and not b.get("fallback"):
        expected.update(b.get("previousExpected", {}))
        if b.get("expected3") is not None:
            expected[b["day"]] = b["expected3"]
        else:
            expected.pop(b["day"], None)
    expected = {
        d: n for d, n in expected.items() if d in series and type(n) == int and n >= 0
    }
    if expected:
        q["arrivals"] = expected
    service = (
        port_service.inputs(b, old, series, today)
        if isinstance(b, dict) and b.get("kind") == "paradip"
        else {}
    )
    if service:
        q["dailyService"] = service
    # Never overwrite the first issue of a date/horizon, even when a refresh is retried.
    book = {}
    for orig in old.get("records", []):
        r = dict(orig)
        if not shift(today, -96) <= r["issued"] <= today:
            continue
        if series.get(r["observed"]) != r["base"] or (
            "actual" in r and series.get(r["target"]) != r["actual"]
        ):
            r["excluded"] = True
        trial = r.get("trial", {})
        if "expected" in trial and trial["expected"] != expected.get(r["observed"]):
            r["scheduleExcluded"] = True
        if not r.get("excluded") and r["target"] <= today and r["target"] in series:
            r.setdefault("actual", series[r["target"]])
            r.setdefault("checked", today)
        book[r["issued"], r["h"]] = r
    if live and cuts:
        for h in HORIZONS:
            estimate = None
            if report:
                # Preserve the actual China forecast, including any upstream flow adjustment.
                match = next(
                    (
                        x
                        for x in report.get("forecast", [])
                        if x["as_of"] == today
                        and x["observed"] == day
                        and x["day"] == h
                        and x["target"] == shift(today, h)
                        and x["n"] >= 12
                        and x["mae"] < x["baseline"]
                    ),
                    None,
                )
                if not match:
                    continue
                estimate = match["estimate"]
            book.setdefault(
                (today, h), issue(series, expected, today, h, day, history, estimate)
            )
    if service:
        port_service.freeze(
            book, series, expected, service, today, site.get("bulletin")
        )
    port_service.score_events(
        book.values(), series, thresholds, prior, port_alerts.jump
    )
    q["records"] = list(book.values())
    start = shift(today, -89)
    recent = [r for r in book.values() if r["target"] >= start]
    q["metrics"] = metrics(recent, today)
    q["verification"] = port_service.summary(
        [r for r in recent if not r.get("excluded")], today
    )
    if recent:
        q["auditWindows"] = audit_windows(recent, q["metrics"], today)
    # Grade forecasts remain in shadow until prospective skill is demonstrated.
    approved = {m["h"] for m in q["metrics"] if publishable(m)}
    q["outlook"] = [
        dict(
            h=r["h"],
            grade=level(r["estimate"], r["cuts"]),
            target=r["target"],
            issued=r["issued"],
        )
        for r in book.values()
        if live
        and r["issued"] == today
        and r["observed"] == day
        and r["h"] in approved
        and not r.get("excluded")
    ]
    if not report and len(series) > 30:
        q["replay"] = replay(series, expected)
    return q


def collect(ports, old, now):
    seed = json.loads(SEED.read_text())
    arrivals = json.loads(SEED.with_name("paradip_expected.json").read_text())
    today = str((now + KST).date())
    for pid, site in ports.items():
        site.pop("queue", None)
        feed = facts(pid, site, now)
        if feed:
            site["queue"] = evaluate(
                site,
                old.get(pid, {}),
                *feed,
                seed.get(pid, []),
                today,
                arrivals if pid == "port883" else None,
            )
    for pid, site in ports.items():
        q = site.get("queue", {})
        frozen = {
            (r["issued"], r["h"])
            for r in old.get(pid, {}).get("queue", {}).get("records", [])
        }
        for record in q.get("records", []):
            if record["issued"] == today and (today, record["h"]) not in frozen:
                record["issuedAt"] = now.isoformat()
                if "sourceAt" not in record:
                    record["sourceAt"] = q.get("fixedAt") or (
                        site.get("bulletin") or {}
                    ).get("at")
    print(
        "Queue scales",
        sum(bool(s.get("queue", {}).get("grade")) for s in ports.values()),
        "live issues",
        sum(
            r["issued"] == today
            for s in ports.values()
            for r in s.get("queue", {}).get("records", [])
        ),
    )
