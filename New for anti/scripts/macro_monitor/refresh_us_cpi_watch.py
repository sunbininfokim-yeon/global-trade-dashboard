"""Daily gate for the weekly US CPI monitor and D-3 release brief (Eastern time)."""
import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from html import unescape
from math import ceil
from pathlib import Path
from statistics import mean
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from build_us_cpi_watch import CONFIG, PUBLIC, SEASONAL_ENERGY, ZORI_DATA, build, parse_zori, read_json, shift
from macro_monitor.cpi.focus_ppi import (
    CSV_URL as PPI_CSV, SERIES as PPI_SERIES, observation as ppi_observation, parse_csv as parse_ppi_csv,
)
from macro_monitor.cpi.pre_release_archive import carry_forward

CALENDAR = "https://www.bls.gov/schedule/news_release/cpi.htm"
CALENDAR_ICS = "https://www.bls.gov/schedule/news_release/bls.ics"
NYFED_MONTH = "https://www.newyorkfed.org/research/calendars/i-{m}.html"
FRED_CPI = "https://fred.stlouisfed.org/releases/calendar?rid=10&y={y}"
EASTERN = ZoneInfo("America/New_York")
ENERGY = {
    "eia_heating_oil": ("W_EPD2F_PRS_NUS_DPG", "Weekly No. 2 Heating Oil Residential Price"),
    "eia_residential_propane": ("W_EPLLPA_PRS_NUS_DPG", "Weekly U.S. Propane Residential Price"),
    "eia_gasoline": ("EMM_EPM0_PTE_NUS_DPG", "Weekly U.S. All Grades All Formulations Retail Gasoline Prices"),
    "eia_jet": ("EER_EPJK_PF4_RGC_DPG", "Weekly U.S. Gulf Coast Kerosene-Type Jet Fuel Spot Price FOB"),
}
TARGETS = {
    "eia_gasoline": ("gasoline", "휘발유 CPI"),
    "eia_jet": ("airline_fares", "항공료 CPI"),
    "auto_insurance_rate_actions": ("motor_vehicle_insurance", "자동차보험 CPI"),
    "electricity_rate_actions": ("electricity", "전기료 CPI"),
    "utility_gas_rate_actions": ("utility_gas", "도시가스 CPI"),
}
PUBLISH_ZORI = False


def get(url):
    with urlopen(url, timeout=35) as res:
        return res.read().decode("utf-8-sig")


def releases(html):
    if "Schedule of Releases for the Consumer Price Index" not in html:
        raise ValueError("wrong BLS calendar")
    out = {}
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.I | re.S):
        cells = [" ".join(unescape(re.sub(r"<[^>]+>", " ", x)).split())
                 for x in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", tr, re.I | re.S)]
        if len(cells) < 2 or not re.fullmatch(r"[A-Za-z]+ \d{4}", cells[0]):
            continue
        ref = datetime.strptime(cells[0], "%B %Y").strftime("%Y-%m")
        month, rest = cells[1].split(" ", 1)
        day = datetime.strptime(month[:3] + " " + rest, "%b %d, %Y").date()
        if ref in out or day.isoformat()[:7] <= ref:
            raise ValueError("ambiguous CPI calendar")
        out[ref] = day.isoformat()
    if not out:
        raise ValueError("empty CPI calendar")
    return out


def plan(days, today, force=False):
    upcoming = sorted((date.fromisoformat(d), ref) for ref, d in days.items()
                      if date.fromisoformat(d) > today)
    if not upcoming:
        raise ValueError("no upcoming CPI release")
    day, ref = upcoming[0]
    delta = (day - today).days
    mode = "pre_release" if delta <= 3 else "weekly" if today.weekday() == 4 or force else None
    return mode, ref, day


def ical_releases(raw):
    # RFC 5545 folded lines. Only accept events that explicitly name the CPI
    # reference month. Never infer it from the scheduled release date.
    lines = re.sub(r"\r?\n[ \t]", "", raw.replace("\r\n", "\n"))
    out = {}
    for body in re.findall(r"(?ms)^BEGIN:VEVENT\s*$\n(.*?)^END:VEVENT\s*$", lines):
        summary = re.search(r"(?im)^SUMMARY(?:;[^:\n]+)?:Consumer Price Index(?: for)? ([A-Za-z]+ \d{4})\s*$", body)
        if not summary or re.search(r"(?im)^STATUS:CANCELLED\s*$", body):
            continue
        start = re.search(r"(?im)^DTSTART(?P<params>;[^:\n]+)?:(?P<stamp>\d{8}T\d{6}Z?)\s*$", body)
        if not start:
            continue
        ref = datetime.strptime(summary[1], "%B %Y").strftime("%Y-%m")
        stamp = start["stamp"]
        if stamp.endswith("Z"):
            local = datetime.strptime(stamp, "%Y%m%dT%H%M%SZ").replace(tzinfo=ZoneInfo("UTC")).astimezone(EASTERN)
        elif (start["params"] or "").strip(";").upper() in {"TZID=AMERICA/NEW_YORK", "TZID=US/EASTERN"}:
            local = datetime.strptime(stamp, "%Y%m%dT%H%M%S")
        else:
            continue
        day = local.date().isoformat()
        if day[:7] <= ref or (ref in out and out[ref] != day):
            raise ValueError("ambiguous BLS iCalendar release")
        out[ref] = day
    if not out:
        raise ValueError("no explicitly dated CPI release in BLS iCalendar")
    return out


def _plain(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.I | re.S))).split())


def nyfed_cpi_day(html, month):
    """The day the New York Fed's monthly calendar puts the CPI on; None while the month is not filled in yet."""
    text = _plain(html)
    head = text.find(f"{month:%B %Y} NEXT MONTH")
    if head < 0:
        raise ValueError("wrong New York Fed calendar")
    before, found, _ = text[head:].partition("Consumer Price Index")
    days = re.findall(r"(?<![\d:/])(\d{2})(?![\d:/])", re.sub(r"\(\d{2}:\d{2}\)", "", before.split("Friday", 1)[-1]))
    return month.replace(day=int(days[-1])) if found and days else None


def fred_cpi_day(html, month):
    """The CPI date in that month on FRED's release calendar; None while the year is not loaded yet."""
    text = _plain(html)
    if "Release Calendar" not in text:
        raise ValueError("wrong FRED calendar")
    hit = re.findall(rf"{month:%B} (\d{{1,2}}), {month:%Y} Updated [^A-Z]*Consumer Price Index", text)
    return month.replace(day=int(hit[0])) if len(hit) == 1 else None


def confirm(day, fetch):
    """Check a hand-reviewed release date against the New York Fed's and FRED's calendars, which answer when bls.gov
    does not. Returns the names that agree; one that names another day means the reviewed date is wrong."""
    month, agree = day.replace(day=1), []
    for name, url, read in (("nyfed", NYFED_MONTH.format(m=f"{day:%b%y}".lower()), nyfed_cpi_day),
                            ("fred", FRED_CPI.format(y=day.year), fred_cpi_day)):
        try:
            seen = read(fetch(url), month)
        except (ValueError, OSError):
            continue
        if seen and seen != day:
            raise ValueError(f"reviewed CPI date {day} but {name} says {seen}")
        if seen:
            agree.append(name)
    return agree


def next_release(today, force, fetch):
    for url, parse, status in ((CALENDAR, releases, "live"), (CALENDAR_ICS, ical_releases, "live_ical")):
        try:
            return (*plan(parse(fetch(url)), today, force), status, url)
        except (ValueError, OSError):
            continue
    saved = read_json(CONFIG / "cpi_release_fallback_reviewed.json")
    age = (today - date.fromisoformat(saved["checked_on"])).days
    mode, ref, day = plan(saved["releases"], today, force)
    agree = confirm(day, fetch)
    if agree:
        return mode, ref, day, "confirmed:" + "+".join(agree), saved["source_url"]
    # Those calendars fill in a month or so ahead. Until then a reviewed date stands for 45 days.
    if not 0 <= age <= 45:
        raise ValueError("BLS calendar/ICS unavailable and verified fallback expired")
    print(f"::warning::BLS calendar and iCalendar unavailable; fallback verified {age} days ago", file=sys.stderr)
    return mode, ref, day, "verified_fallback:" + saved["checked_on"], saved["source_url"]


def weekly_points(html, key):
    series, title = ENERGY[key]
    if series.lower() + "w.xls" not in html.lower() or title not in html or "Dollars per Gallon" not in html:
        raise ValueError("wrong EIA series")
    points = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", html, re.I | re.S):
        cells = [unescape(v).strip() for v in re.findall(r"<td class='B[635]'>(.*?)</td>", tr)]
        if not cells or not re.fullmatch(r"\d{4}-[A-Za-z]{3}", cells[0]):
            continue
        month = datetime.strptime(cells[0], "%Y-%b")
        for day, value in zip(cells[1::2], cells[2::2]):
            if not re.fullmatch(r"\d+\.\d+", value):
                continue
            when = datetime.strptime(f"{month.year}/{day}", "%Y/%m/%d").date()
            if when in points or when.month != month.month or float(value) <= 0:
                raise ValueError("invalid EIA date/price")
            points[when] = float(value)
    if not points:
        raise ValueError("EIA weekly prices missing")
    return points


def energy_obs(points, ref, today, *, screen=True):
    months = {}
    first = shift(ref, -37)
    for d, value in sorted(points.items()):
        if d <= today and first <= (m := d.isoformat()[:7]) <= ref:
            slot = (d.day - 1) // 7
            month = months.setdefault(m, {})
            if slot in month:
                raise ValueError("multiple EIA quotes in one calendar week")
            month[slot] = (d, value)
    rows, prev = months.get(ref, {}), months.get(shift(ref, -1), {})
    if not rows:
        return {"status": "awaiting_target_month", "reference_period": ref}
    last, value = rows[max(rows)]
    # Compare calendar week-of-month slots, never silently compress missing weeks.
    slots = sorted(rows.keys() & prev.keys())

    def change(a, b):
        return (mean(a[i][1] for i in slots) / mean(b[i][1] for i in slots) - 1) * 100

    pct = change(rows, prev) if slots else None
    prior = points.get(last - timedelta(days=7))
    limit = min(today, date.fromisoformat(shift(ref, 1) + "-01") - timedelta(days=1))
    # Compare the same within-month coverage for all historical pairs. A hole
    # can still be useful in a standard briefing, but not for promoting an alert.
    history = []
    eligible = (screen and len(slots) >= 3 and slots == list(range(len(slots)))
                and (limit - rows[slots[-1]][0]).days <= 10)
    if eligible:
        for i in range(-36, 0):
            a, b = (months.get(shift(ref, j), {}) for j in (i, i - 1))
            if all(w in a and w in b for w in slots):
                history.append(abs(change(a, b)))
    threshold = sorted(history)[ceil(.9 * len(history)) - 1] if len(history) >= 24 else None
    direction = None
    if threshold is not None and abs(pct) > threshold:
        direction = "up" if pct > 0 else "down"
    return {"status": "stale" if (limit-last).days > 10 else "observed", "reference_period": ref,
            "observed_on": last.isoformat(), "usd_per_gallon": value, "unit": "USD/gallon, NSA",
            "week_over_week_pct": round((value/prior-1)*100, 3) if prior else None,
            "matched_weeks": len(slots), "prior_month_matched_weeks_pct": round(pct, 3) if slots else None,
            "market_screen": {"baseline_months": len(history), "direction": direction,
                              "matched_through": rows[slots[-1]][0].isoformat() if slots else None,
                              "absolute_p90_pct": round(threshold, 3) if threshold is not None else None}}


def heating_season(month):
    return month <= 3 or month >= 10


def seasonal_energy_obs(points, ref, today):
    if not heating_season(int(ref[5:])):
        return {"status": "outside_weekly_season", "reference_period": ref}
    obs = energy_obs({d: v for d, v in points.items() if heating_season(d.month)}, ref, today, screen=False)
    # Seasonal sample: no calibrated alert or forecast. October must not use
    # September's single quote as a comparable prior reporting month.
    obs.pop("market_screen", None)
    obs["interpretation"] = "observation_only_not_cpi_forecast"
    return obs


def rate_events(events, key, ref, today):
    matched = []
    for event in events:
        if event["source_id"] != key:
            continue
        approved, effective = (date.fromisoformat(event[k]) for k in ("approved_on", "effective_on"))
        url = urlsplit(event["source_url"])
        if (url.scheme != "https" or not (url.hostname or "").endswith(".gov")
                or not all(event.get(k) for k in ("jurisdiction", "provider", "applies_to"))
                or approved > effective):
            raise ValueError("invalid reviewed rate order")
        if approved <= today and effective <= today and effective.isoformat()[:7] == ref:
            matched.append(event)
    return {"status": "observed" if matched else "no_verified_event", "reference_period": ref,
            "scope": "local_orders_not_national_price_index", "events": matched}


def promotion(rows, ref, until):
    """Add alert metadata and order the same rail rows; do not duplicate cards."""
    alerts, ordinary = [], []
    for row in rows:
        obs = row["observation"]
        if obs["status"] != "observed":
            continue
        key = row["id"]
        if key in SEASONAL_ENERGY or key in PPI_SERIES:
            # Seasonal sources have their own headline-only list. PPI is only
            # available from the selected item, not as release-briefing news.
            continue
        direction = obs.get("market_screen", {}).get("direction")
        if direction:
            kind = "unusual_market_move"
            label = "시장 가격 급등 관찰" if direction == "up" else "시장 가격 급락 관찰"
        elif key.endswith("_rate_actions") and obs.get("events"):
            kind, label = "local_rate_effective", "지역 요율 시행"
        else:
            ordinary.append(key)
            continue
        target, cpi_label = TARGETS[key]
        row["role_ko"] = f"{label} · {ref} {cpi_label} 확인"
        source_urls = sorted({e["source_url"] for e in obs.get("events", [])}) or [row["source_url"]]
        if kind == "local_rate_effective" and len(source_urls) == 1:
            row["source_url"] = source_urls[0]
        alerts.append({"id": f"pre_cpi:{key}:{ref}", "source_id": key, "kind": kind,
                       "target_item_id": target, "target_reference_period": ref,
                       "hide_on_or_after_eastern": until, "label_ko": row["role_ko"],
                       "direction": direction, "source_urls": source_urls,
                       "interpretation": "external_observation_not_cpi_forecast"})
    return alerts, [a["source_id"] for a in alerts] + ordinary


def refresh(today, force=False, fetch=get):
    mode, ref, day, calendar_status, calendar_source = next_release(today, force, fetch)
    if not mode:
        return None
    macro = read_json(PUBLIC / "macro_monitor_v1.json")
    levels = {}
    if PUBLISH_ZORI:
        try:
            levels = {m: v for m, v in parse_zori(fetch(ZORI_DATA).splitlines()).items()
                      if m <= min(ref, today.isoformat()[:7])}
        except (OSError, ValueError):
            print("ZORI unavailable; omitting its observation", file=sys.stderr)
    report = build(macro, read_json(CONFIG / "cpi_structure.map.json"),
                   read_json(PUBLIC / "us_cpi_api_history_v1.json"), levels, include_research=False)
    if ref <= report["reference_period"]:
        raise ValueError("target CPI already published; check calendar")
    events = read_json(CONFIG / "cpi_reviewed_rate_orders.json")["orders"]
    ppi = None
    if any(r["id"] in PPI_SERIES for r in report["external_prices"]):
        try:
            ppi = parse_ppi_csv(fetch(PPI_CSV))
        except (OSError, ValueError):
            print("FRED PPI context unavailable; preserving the other observations", file=sys.stderr)
    failed, attempted = set(), set()
    for row in report["external_prices"]:
        key = row["id"]
        if key in PPI_SERIES:
            row["observation"] = (ppi_observation(ppi[PPI_SERIES[key][1]], ref, today) if ppi is not None
                                  else {"status": "source_unavailable", "reference_period": None})
        if key in ENERGY:
            if key in SEASONAL_ENERGY and not heating_season(int(ref[5:])):
                row["observation"] = seasonal_energy_obs({}, ref, today)
                continue
            attempted.add(key)
            try:
                observe = seasonal_energy_obs if key in SEASONAL_ENERGY else energy_obs
                row["observation"] = observe(weekly_points(fetch(row["source_url"]), key), ref, today)
            except (OSError, ValueError):
                failed.add(key)
                row["observation"] = {"status": "source_unavailable", "reference_period": ref}
                print(f"{key} unavailable; omitting its observation", file=sys.stderr)
        if key.endswith("_rate_actions"):
            row["observation"] = rate_events(events, key, ref, today)
        if key == "zori" and levels and row["observation"]["reference_period"] < shift(ref, -2):
            row["observation"]["status"] = "stale"
    # Zillow's redistribution terms are not confirmed (#1149 README): the published file keeps the source link
    # and drops the values. Set PUBLISH_ZORI = True once the terms allow it.
    if not PUBLISH_ZORI:
        for row in report["external_prices"]:
            if row["id"] == "zori":
                row["observation"] = {"status": "source_link_only", "withheld": "redistribution_terms_unconfirmed"}
        if isinstance(report.get("zori_research"), dict):
            report["zori_research"]["diagnostic"] = None
    if failed and failed == attempted and not any(r["observation"]["status"] == "observed" for r in report["external_prices"]):
        raise ValueError("no external observations after active EIA sources failed")
    until = min(day, today + timedelta(days=8)).isoformat()
    alerts, news_ids = promotion(report["external_prices"], ref, until)
    headline_only_news_ids = [r["id"] for r in report["external_prices"]
                              if r["id"] in SEASONAL_ENERGY and r["observation"]["status"] == "observed"]
    report["briefing"] = {"mode": mode, "as_of_eastern": today.isoformat(), "release_date": day.isoformat(),
                          "target_reference_period": ref, "calendar_source": calendar_source,
                          "calendar_status": calendar_status,
                          "hide_on_or_after_eastern": until, "news_ids": news_ids,
                          "headline_only_news_ids": headline_only_news_ids, "alerts": alerts}
    return report


def save(report, out):
    old = {}
    if out.exists():
        old = read_json(out)
        if (old.get("schema_version") != report["schema_version"] or
                old["briefing"]["as_of_eastern"] > report["briefing"]["as_of_eastern"]):
            raise ValueError("refusing incompatible or older write")
    seed = read_json(CONFIG / "cpi_watch_archive_seed.json")
    report = {**report, "pre_release_archive": carry_forward(report, old, seed)}
    if old == report:
        return
    with NamedTemporaryFile("w", dir=out.parent, encoding="utf-8", delete=False) as tmp:
        path = Path(tmp.name)
        try:
            json.dump(report, tmp, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            tmp.close()
            path.replace(out)
        finally:
            path.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="refresh even outside scheduled windows")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = refresh(datetime.now(ZoneInfo("America/New_York")).date(), args.force)
        if report:
            save(report, args.out)
        print("refreshed" if report else "not due")
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(f"CPI monitor refresh failed: {exc}")
