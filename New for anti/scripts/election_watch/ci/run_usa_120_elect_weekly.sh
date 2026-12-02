#!/usr/bin/env bash
# Weekly re-validation of the 120th Congress members-elect file. Called from
# GitHub Actions after Claude copies ci/elections_120_elect_weekly.yml into
# .github/workflows/.
#
# This job does not pull new race calls: the seed
# (config/sources/usa_2026_results_seed.json) is hand-curated and Cursor updates
# it via `python -m election_watch.usa_2026_calls_import` plus certification
# research. Here we only re-check certification URLs, recompute the summary,
# flag stale seats / overdue certifications, and fail on validation errors.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m election_watch.extract_usa_congress_120_elect --check-certifications
python3 build_board.py --no-betting --print-stats
