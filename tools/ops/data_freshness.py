#!/usr/bin/env python3
"""Watch the dashboard's daily data and re-run what stopped.

Run by .github/workflows/daily_data_watchdog.yml a few times a day.

For every daily pipeline it checks when its output files last changed on
main (KST weekdays). If one is older than its limit:
  * the pipeline is dispatched once (never while a run is queued or running,
    and at most once per 12 hours) -- GitHub drops or delays scheduled runs;
  * it is listed in a single open issue labelled ``data-freshness``.
Source-side staleness that a re-run cannot fix (an expired token, a blocked
source) is reported in the same issue but never dispatched.
When everything is fresh again the issue is closed with a comment.

Every daily job it dispatches merges its history by date, so an extra run
does not duplicate rows.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
DATA = "New for anti/public/data/"
LABEL = "data-freshness"
TITLE = "데이터 수집 멈춤 감시"
MARK = "<!-- data-freshness:"

# Output files whose last commit tells whether the pipeline ran.
JOBS = [
    {"name": "시장 미시구조 (CTA·커버드콜·파생 보드)", "workflow": "market_microstructure_daily.yml",
     "files": ["krx_cta_v1.json", "covered_call_supply_v1.json", "derivatives_board_v1.json"], "max_age": 2},
    {"name": "가격대별 누적 수급", "workflow": "investor_price_levels_daily.yml",
     "files": ["investor_price_levels_v1.json"], "max_age": 2},
    {"name": "한국 → 미국 반도체 예측", "workflow": "kr_us_semiconductor_daily.yml",
     "files": ["kr_us_semiconductor_history_v1.json"], "max_age": 2},
    {"name": "미국 → 한국 예측 vs 실제", "workflow": "us_kr_direction_forward.yml",
     "files": ["us_kr_direction_history.json"], "max_age": 2},
    {"name": "반도체 교차시장 예측 (미국→삼성·하이닉스, 아시아→마이크론·샌디스크)", "workflow": "semis_xmarket_daily.yml",
     "files": ["us_semis_to_kr_v1.json", "asia_semis_to_us_memory_v1.json"], "max_age": 2},
    {"name": "가상자산", "workflow": "crypto_board_daily.yml",
     "files": ["crypto_board_v1.json"], "max_age": 2},
]


def _deriv_flow(d):
    return (d.get("last_dates") or {}).get("flow")


def _deposit(d):
    return d.get("as_of")


def _universe(d):
    cf = (d.get("universe_meta") or {}).get("carried_forward")
    return cf.get("since") if cf else None


# Dates inside files: stale here means the source, not the run (report only).
CONTENT = [
    {"name": "외국인 선물·옵션 수급 (KRX 15007)", "file": "krx_deriv_flow_v1.json", "get": _deriv_flow, "max_age": 3,
     "hint": "krx-month-paste 체크아웃 실패 — GitHub 시크릿 KRX_MONTH_PASTE_TOKEN / GH_DISPATCH_TOKEN 교체 필요"},
    {"name": "예탁금·신용 (KOFIA)", "file": "deposit_credit_v1.json", "get": _deposit, "max_age": 3,
     "hint": "공공데이터포털 KOFIA API·FreeSIS 모두 실패 — DATA_GO_KR_SERVICE_KEY 시크릿과 Deposit · credit overlay 단계 로그 확인"},
    {"name": "가격대별 종목 구성 (코스피 시총 목록)", "file": "investor_price_levels_v1.json", "get": _universe,
     "max_age": 0, "carried": True,
     "hint": "FinanceDataReader KOSPI 목록 실패 — 직전 종목 구성을 그대로 쓰는 중 (수급·가격은 매일 갱신)"},
    {"name": "러-우 전선 (VIINA)", "file": "ru_ua_map_v1.json", "get": lambda d: max(d["frames"]), "max_age": 6,
     "hint": "ru_ua_front_daily.yml 로그 확인 — 원자료가 멈췄거나, 면적이 5% 넘게 바뀌어 게시를 멈춤"},
    {"name": "러-우 전선 세 출처 비교 (VIINA)", "file": "ru_ua_compare_v1.json", "get": lambda d: d["day"], "max_age": 6,
     "hint": "ru_ua_front_daily.yml 로그 확인"},
]


# --- commodity news -----------------------------------------------------------

NEWS_FILE = "commodity_reports_v1.json"
NEWS_LATE_HOURS = 9
NEWS_RECENT_DAYS = 3
NEWS_SEARCH_MIN = 15  # a search that returned this many headlines should show at least one


def news_trouble(doc: dict, now: datetime) -> list[dict]:
    """Rows for the report: the collection is late, nothing recent, or a search whose every headline is lost."""
    out = []
    made = datetime.fromisoformat(doc["generated_at"])
    if now - made > timedelta(hours=NEWS_LATE_HOURS):
        out.append({"name": "원자재 기사 수집", "file": "news:late", "value": f"{made.astimezone(KST):%m-%d %H:%M} KST",
                    "hint": "commodity_reports.yml 이 늦거나 실패 — 최근 실행 기록 확인"})
    news = [i for i in doc["items"] if i.get("publisher_type") == "news"]
    newest = max((i.get("published_at") or "" for i in news), default="")
    if newest[:10] < (now - timedelta(days=NEWS_RECENT_DAYS)).date().isoformat():
        out.append({"name": "원자재 뉴스", "file": "news:none_recent", "value": newest[:10] or "없음", "hint": "최근 기사가 하나도 없음 — 구글 뉴스 차단이나 매체 목록 확인"})
    shown = {i["source_id"] for i in news}
    searches = [s for s in doc.get("feed_status", []) if s["source_id"].startswith("gn_")]
    asked = [s for s in searches if s.get("mode") != "waiting"]
    if len(asked) > 1 and not any(s.get("ok") for s in asked):
        out.append({"name": "구글 뉴스 검색", "file": "news:refused", "value": f"{len(asked)}개 모두 거절", "hint": "구글이 막음 — 수동 수집을 멈추고 다음 회차를 기다림"})
    for s in searches:
        # A search resting this build reports what it returned when last asked.
        count = s.get("asked_count", s.get("count", 0))
        if s.get("ok") and count >= NEWS_SEARCH_MIN and s["source_id"] not in shown:
            out.append({"name": f"뉴스 검색 {s['source_id']}", "file": f"news:{s['source_id']}", "value": f"{count}건 받아 0건 게시",
                        "hint": "옛 기사만 오거나 모두 걸러짐 — commodity_reports/logs/dropped_headlines.json 확인"})
    return out


# --- pure logic --------------------------------------------------------------

def weekdays_since(last: date, today: date) -> int:
    """Weekdays after `last` up to and including `today`."""
    n, d = 0, last
    while d < today:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def should_dispatch(runs: list[dict], now: datetime) -> bool:
    """No run queued/in progress, and no manual dispatch in the last 12 hours."""
    for r in runs:
        if r.get("status") in ("queued", "in_progress", "waiting", "requested", "pending"):
            return False
        created = datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        if r.get("event") == "workflow_dispatch" and now - created < timedelta(hours=12):
            return False
    return True


def render(stale_jobs: list[dict], stale_content: list[dict], now: datetime) -> str:
    keys = sorted([j["workflow"] for j in stale_jobs] + [c["file"] for c in stale_content])
    lines = [f"{MARK}{','.join(keys)} -->", f"마지막 점검: {now.astimezone(KST):%Y-%m-%d %H:%M} KST", ""]
    if stale_jobs:
        lines += ["### 갱신이 멈춘 작업", "", "| 작업 | 마지막 반영 (KST) | 경과 영업일 | 조치 |", "|---|---|---|---|"]
        for j in stale_jobs:
            lines.append(f"| {j['name']} (`{j['workflow']}`) | {j['last']} | {j['age']} | {j['action']} |")
        lines.append("")
    if stale_content:
        lines += ["### 출처 쪽 문제 (재실행으로는 안 풀림)", "", "| 데이터 | 파일 속 날짜 | 원인 추정 |", "|---|---|---|"]
        for c in stale_content:
            lines.append(f"| {c['name']} | {c['value']} | {c['hint']} |")
        lines.append("")
    lines.append("모든 항목이 정상으로 돌아오면 이 이슈는 자동으로 닫힙니다.")
    return "\n".join(lines)


def marker_keys(body: str) -> set[str]:
    if not body or MARK not in body:
        return set()
    inner = body.split(MARK, 1)[1].split("-->", 1)[0]
    return {k.strip() for k in inner.split(",") if k.strip()}


# --- GitHub ------------------------------------------------------------------

class GitHub:
    def __init__(self, repo: str, token: str, dry: bool = False):
        self.repo, self.token, self.dry = repo, token, dry

    def call(self, method: str, path: str, body=None, raw: bool = False):
        req = urllib.request.Request(
            f"https://api.github.com/repos/{self.repo}{path}", method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.token}", "X-GitHub-Api-Version": "2022-11-28",
                     "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = resp.read()
        return data if raw else (json.loads(data) if data else None)

    def write(self, method: str, path: str, body=None):
        if self.dry:
            print(f"DRY {method} {path} {json.dumps(body, ensure_ascii=False)[:200] if body else ''}")
            return None
        return self.call(method, path, body)

    def last_commit(self, path: str) -> datetime | None:
        q = urllib.parse.quote(DATA + path)
        rows = self.call("GET", f"/commits?sha=main&per_page=1&path={q}")
        if not rows:
            return None
        return datetime.fromisoformat(rows[0]["commit"]["committer"]["date"].replace("Z", "+00:00"))

    def file_json(self, path: str):
        q = urllib.parse.quote(DATA + path)
        return json.loads(self.call("GET", f"/contents/{q}?ref=main", raw=True))

    def runs(self, workflow: str) -> list[dict]:
        return self.call("GET", f"/actions/workflows/{workflow}/runs?branch=main&per_page=10").get("workflow_runs", [])


def main() -> int:


    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print writes instead of doing them")
    args = ap.parse_args()
    gh = GitHub(os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], args.dry_run)
    now = datetime.now(timezone.utc)
    today = now.astimezone(KST).date()

    stale_jobs = []
    for job in JOBS:
        stamps = [gh.last_commit(f) for f in job["files"]]
        stamps = [s for s in stamps if s]
        if not stamps:
            continue
        last = max(stamps).astimezone(KST)
        age = weekdays_since(last.date(), today)
        if age <= job["max_age"]:
            continue
        action = "실행 중이거나 12시간 안에 이미 재실행함"
        if should_dispatch(gh.runs(job["workflow"]), now):
            gh.write("POST", f"/actions/workflows/{job['workflow']}/dispatches", {"ref": "main"})
            action = "재실행함"
        stale_jobs.append({**job, "last": f"{last:%m-%d %H:%M}", "age": age, "action": action})

    stale_content = []
    for c in CONTENT:
        try:
            value = c["get"](gh.file_json(c["file"]))
        except (urllib.error.HTTPError, json.JSONDecodeError, KeyError):
            continue
        if c.get("carried"):
            if value:
                stale_content.append({**c, "value": f"{value}부터 유지"})
            continue
        if value and weekdays_since(date.fromisoformat(value[:10]), today) > c["max_age"]:
            stale_content.append({**c, "value": value})

    try:
        stale_content += news_trouble(gh.file_json(NEWS_FILE), now)
    except (urllib.error.HTTPError, json.JSONDecodeError, KeyError) as exc:
        print(f"news check skipped: {type(exc).__name__}", file=sys.stderr)

    body = render(stale_jobs, stale_content, now)
    keys = marker_keys(body)
    issues = gh.call("GET", f"/issues?state=open&labels={LABEL}&per_page=5") or []
    issue = issues[0] if issues else None
    if keys and not issue:
        gh.write("POST", "/issues", {"title": TITLE, "body": body, "labels": [LABEL]})
    elif keys and issue:
        new = keys - marker_keys(issue.get("body") or "")
        gh.write("PATCH", f"/issues/{issue['number']}", {"body": body})
        if new:  # a new problem notifies; a repeat only refreshes the table
            gh.write("POST", f"/issues/{issue['number']}/comments",
                     {"body": "새로 멈춘 항목: " + ", ".join(f"`{k}`" for k in sorted(new))})
    elif issue:
        gh.write("POST", f"/issues/{issue['number']}/comments", {"body": "모든 데이터가 정상으로 돌아왔습니다. 자동으로 닫습니다."})
        gh.write("PATCH", f"/issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
    print(body)
    return 0


if __name__ == "__main__":
    sys.exit(main())
