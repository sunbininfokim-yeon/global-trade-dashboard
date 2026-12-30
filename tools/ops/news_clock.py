#!/usr/bin/env python3
"""Start the commodity news collection when it has not run for three hours.

GitHub starts scheduled workflows late: in the two weeks to 2026-12-29 the 4-hourly
commodity_reports.yml ran every 8.2 h (median), 12.1 h at worst. The site Worker's
cron is no better (5 of 63 slots fired in three weeks). But some collector ends about
a hundred times a day and wakes deploy.yml, which runs this check each time. Replayed
on those two weeks: median 3.3 h, worst 5.9 h.

  news_clock.py [--dry-run]     needs GITHUB_REPOSITORY and GITHUB_TOKEN (actions: write)
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timedelta, timezone

from data_freshness import GitHub

WORKFLOW = "commodity_reports.yml"
EVERY = timedelta(hours=3)
RETRY = timedelta(hours=1)  # after a failed run
ACTIVE = ("queued", "in_progress", "waiting", "requested", "pending")


def due(runs: list[dict], now: datetime) -> bool:
    for r in runs:
        if r.get("status") in ACTIVE:
            return False
        age = now - datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        if age < (EVERY if r.get("conclusion") == "success" else RETRY):
            return False
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print the start instead of making it")
    args = ap.parse_args()
    gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], args.dry_run)
    if not due(gh.runs(WORKFLOW), datetime.now(timezone.utc)):
        print(f"{WORKFLOW}: ran recently or is running")
        return 0
    gh.write("POST", f"/actions/workflows/{WORKFLOW}/dispatches", {"ref": "main"})
    print(f"{WORKFLOW}: started")
    if not args.dry_run:
        time.sleep(10)  # so the next check in line sees this run
    return 0


if __name__ == "__main__":
    sys.exit(main())
