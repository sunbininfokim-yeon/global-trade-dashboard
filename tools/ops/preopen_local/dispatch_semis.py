#!/usr/bin/env python3
"""Start the semiconductor forecast workflows on time, from the owner's Mac.

These forecasts only count when issued inside a window (before the KRX or US
open), and GitHub's own schedule lands hours late: by 2026-12-26 the US -> KR
engine had never issued a live forecast and the Asia -> Micron / SanDisk engine
only twice. This job starts the existing workflows with `gh workflow run`; the
workflows collect, forecast and commit as before. A job is skipped when today's
forecast is already on main or a run is already active. Standard library only.
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone

SLUG = "sunbininfokim-yeon/global-trade-dashboard"
DATA = "New%20for%20anti/public/data/"
KST = timezone(timedelta(hours=9))
# name, workflow, inputs, output file, window (KST)
JOBS = [
    ("미국→한국 반도체", "semis_xmarket_daily.yml", ["-f", "engine=to_kr"], "us_semis_to_kr_v1.json", "06:10", "08:40"),
    ("한국→마이크론", "kr_us_semiconductor_daily.yml", [], "kr_us_semiconductor_history_v1.json", "15:45", "22:00"),
    ("아시아→마이크론·샌디스크", "semis_xmarket_daily.yml", ["-f", "engine=to_us"], "asia_semis_to_us_memory_v1.json", "17:10", "22:00"),
]


def due(now, start, end):
    return now.weekday() < 5 and start <= now.strftime("%H:%M") <= end


def issued(doc, day):
    return any(r.get("date") == day and r.get("kind") == "live" and r.get("p") for r in doc.get("rows") or [])


def gh(*args):
    done = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise RuntimeError(done.stderr.strip()[-300:])
    return done.stdout


def published(name):
    return json.loads(gh("api", "-H", "Accept: application/vnd.github.raw+json",
                         f"repos/{SLUG}/contents/{DATA}{name}?ref=main"))


def main():
    now = datetime.now(KST)
    failed = False
    for name, workflow, inputs, output, start, end in JOBS:
        if not due(now, start, end):
            continue
        try:
            if issued(published(output), now.date().isoformat()):
                state = "already issued"
            elif any(r["status"] != "completed" for r in json.loads(
                    gh("run", "list", "-R", SLUG, "--workflow", workflow, "-L", "5", "--json", "status"))):
                state = "a run is active"
            else:
                gh("workflow", "run", workflow, "-R", SLUG, "--ref", "main", *inputs)
                state = "started"
        except Exception as error:
            failed, state = True, f"FAILED {error}"
        print(f"{now:%Y-%m-%d %H:%M} {name}: {state}", flush=True)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
