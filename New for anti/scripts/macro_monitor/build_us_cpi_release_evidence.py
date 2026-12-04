"""Build the US CPI post-release right-rail feed after a successful BLS refresh."""
import argparse
import json
from datetime import date, datetime
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from build_us_cpi_internal_watch import HISTORY, make_report, MAP, publish, read_json
from build_us_cpi_watch import EXTERNAL, PUBLIC
from macro_monitor.cpi import release_evidence
from refresh_us_cpi_watch import CALENDAR, CONFIG, energy_obs, get, rate_events, releases, weekly_points


def make(history, watch, food, *, today, month=None, fetch=get, previous=None):
    ref = make_report(history, read_json(MAP), month)["reference_period"]
    release = None
    schedule = {}
    if fetch:
        try:
            schedule = releases(fetch(CALENDAR))
        except (OSError, ValueError):
            print("BLS release schedule unavailable; using verified dates only", file=sys.stderr)
    saved = {**read_json(CONFIG / "cpi_release_fallback.json")["releases"],
             **read_json(CONFIG / "cpi_release_fallback_reviewed.json")["releases"]}   # the reviewed file is the one kept current
    candidate = schedule.get(ref) or saved.get(ref)
    if candidate:
        release = date.fromisoformat(candidate)
        if release > today:
            raise ValueError("target release is not yet due")

    orders = read_json(CONFIG / "cpi_reviewed_rate_orders.json")["orders"]
    urls = {row[0]: row[-1] for row in EXTERNAL}

    def eia(source):
        if fetch:
            try:
                url = urls[source]
                return {"source_url": url, "observation": energy_obs(weekly_points(fetch(url), source), ref, today)}
            except (OSError, ValueError):
                print(f"{source} unavailable; omitting retrospective evidence", file=sys.stderr)
                return {"observation": {"status": "source_unavailable"}}
        return {}

    return release_evidence.build(
        history, ref, release_date=release, watch=watch, food=food, eia=eia,
        rates=lambda source: rate_events(orders, source, ref, today)["events"], previous=previous,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", type=Path, default=HISTORY)
    parser.add_argument("--watch", type=Path, default=PUBLIC / "us_cpi_watch_v1.json",
                        help="pass the retained pre-release snapshot if the current watch has moved on")
    parser.add_argument("--food", type=Path, default=PUBLIC / "us_cpi_food_watch_v1.json")
    parser.add_argument("--cached-only", action="store_true")
    parser.add_argument("--month", help="inspect historical CPI using latest-vintage inputs; stdout only")
    parser.add_argument("--out", type=Path, help="atomically write the latest release comparison")
    args = parser.parse_args()
    if args.month and args.out:
        parser.error("--month is for inspection only")
    try:
        report = make(read_json(args.history), read_json(args.watch) if args.watch.exists() else {},
                      read_json(args.food) if args.food.exists() else {},
                      today=datetime.now(ZoneInfo("America/New_York")).date(), month=args.month,
                      fetch=None if args.cached_only else get,
                      previous=read_json(args.out) if args.out and args.out.exists() else None)
        if args.out:
            print(f"{report['reference_period']}: {'updated' if publish(report, args.out, schema=report['schema_version']) else 'unchanged'}")
        else:
            print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f"CPI release evidence failed: {exc}\n")


if __name__ == "__main__":
    main()
