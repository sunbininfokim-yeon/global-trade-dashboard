#!/usr/bin/env python3
"""Weekday pre-open KOSPI direction forecast, run by launchd on the owner's Mac.

No AI is involved. GitHub Actions cannot read the private krx-month-paste, so
its own run ends `unavailable`; this Mac's `gh` login can. Each slot:
  1. skip unless the next KRX target still needs a pre-open forecast,
  2. run the frozen v1 engine from origin/main,
  3. on success commit the card and records to claude/preopen-local-<date> and
     open a PR. It never merges, never pushes to main, never force-pushes.
Later slots exit early, except to clear a conflict caused by an Actions run
committing an `unavailable` card for the same target after the PR was opened.

Everything lives in ~/.chokepoint-preopen (launchd may not read ~/Documents).
Install: tools/ops/preopen_local/install.sh. Standard library only, Python 3.9.
"""
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

HOME = Path(os.environ.get("PREOPEN_HOME", Path.home() / ".chokepoint-preopen"))
LOCAL_KRX = Path(os.environ.get("PREOPEN_LOCAL_KRX", Path.home() / "임시?/data/raw/15007"))
SLUG = "sunbininfokim-yeon/global-trade-dashboard"
KRX_SLUG = "sunbininfokim-yeon/krx-month-paste"
MM = "New for anti/scripts/market_microstructure"
CARD = "New for anti/public/data/us_kr_direction_v1.json"
ARCHIVE = "data/forecasts/us_kr_direction"
KST = timezone(timedelta(hours=9))
KEEP_RUNS = 20
REPO, KRX, VENV = HOME / "repo", HOME / "krx", HOME / "venv"
LIVE = "research_preopen_forecast"


class Stop(Exception):
    """Expected end of a slot that the owner should hear about."""


def log(message):
    print(f"{datetime.now(KST):%Y-%m-%d %H:%M:%S} {message}", flush=True)


def sh(*args, cwd=None, check=True, timeout=300, env=None):
    done = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    if check and done.returncode:
        raise RuntimeError(f"{' '.join(map(str, args[:4]))} exited {done.returncode}: {(done.stderr or done.stdout)[-600:]}")
    return done


def git(*args, **kw):
    return sh("git", *args, cwd=REPO, **kw)


def notify(title, text):
    log(f"NOTIFY {title} | {text}")
    script = "on run a\ndisplay notification (item 2 of a) with title (item 1 of a)\nend run"
    sh("osascript", "-e", script, title, text, check=False, timeout=20)


def notify_once(key, title, text):
    """Five slots a day must not repeat the same failure five times."""
    path = HOME / "last_notice"
    if path.exists() and path.read_text() == key:
        return log(f"already notified: {text}")
    path.write_text(key)
    notify(title, text)


def prepare_repo():
    if not (REPO / ".git").exists():
        shutil.rmtree(REPO, ignore_errors=True)
        sh("gh", "repo", "clone", SLUG, REPO, "--", "--filter=blob:none", "--no-checkout", "--depth=50", "-q", timeout=600)
        git("config", "credential.https://github.com.helper", "!gh auth git-credential")
        git("config", "merge.renames", "false")
        git("sparse-checkout", "set", "--no-cone", f"/{MM}/", "/New for anti/public/data/*.json",
            f"/{ARCHIVE}/", "/tools/ops/")
    if (REPO / ".git/MERGE_HEAD").exists():
        git("merge", "--abort")
    git("fetch", "-q", "origin", "main", timeout=600)


def checkout(branch, start):
    # This clone belongs to the script alone, so leftovers of a failed slot go.
    git("checkout", "-q", "-f", "-B", branch, start, timeout=600)
    git("clean", "-fdq", "--", ARCHIVE, "New for anti/public/data")


def prepare_venv():
    wanted = (REPO / MM / "requirements-us-kr-preopen.txt").read_bytes()
    stamp, mark = VENV / "requirements.sha256", hashlib.sha256(wanted).hexdigest()
    if stamp.exists() and stamp.read_text() == mark:
        return
    shutil.rmtree(VENV, ignore_errors=True)
    sh("uv", "venv", "-q", "-p", "3.12", VENV, timeout=300)
    sh("uv", "pip", "install", "-q", "-r", REPO / MM / "requirements-us-kr-preopen.txt", "openpyxl",
       env={"VIRTUAL_ENV": str(VENV)}, timeout=600)
    stamp.write_text(mark)


def python(*args, check=True, env=None, timeout=300):
    return sh(VENV / "bin/python", "-W", "ignore", *args, cwd=REPO / MM, check=check, env=env, timeout=timeout)


def next_target():
    """Same gate as the Actions workflow: tools/ops/preopen_target.py."""
    out = HOME / "gate_output"
    out.write_text("")
    done = python(REPO / "tools/ops/preopen_target.py",
                  env={"PUBLIC_JSON": str(REPO / CARD), "GITHUB_OUTPUT": str(out), "REQUESTED_TARGET": ""})
    log(done.stdout.strip())
    values = dict(line.split("=", 1) for line in out.read_text().splitlines())
    return values["target"] if values.get("valid") == "true" else None


def find_pr(branch):
    rows = json.loads(sh("gh", "pr", "list", "-R", SLUG, "--head", branch, "--state", "all",
                         "--json", "number,state,url").stdout)
    return rows[0] if rows else None


def card_at(ref):
    return json.loads(git("show", f"{ref}:{CARD}").stdout)


def refresh_pr(branch, target, pr):
    """Take main into an open PR when only an `unavailable` card conflicts."""
    git("fetch", "-q", "origin", f"+refs/heads/{branch}:refs/remotes/origin/{branch}")
    ours, main = card_at(f"origin/{branch}"), card_at("origin/main")
    if git("merge-base", "--is-ancestor", "origin/main", f"origin/{branch}", check=False).returncode == 0:
        return log(f"PR #{pr['number']} is up to date")
    checkout(branch, f"origin/{branch}")
    if git("merge", "--no-commit", "--no-ff", "origin/main", check=False, timeout=600).returncode == 0:
        git("merge", "--abort", check=False)
        return log(f"PR #{pr['number']} has no conflict")
    conflicts = [p for p in git("diff", "--name-only", "-z", "--diff-filter=U").stdout.split("\0") if p]
    safe = (conflicts == [CARD] and ours["target_date"] == target and ours["status"] == LIVE
            and (main["target_date"] < target or (main["target_date"] == target and main["status"] == "unavailable")))
    if not safe:
        git("merge", "--abort")
        raise Stop(f"PR #{pr['number']} 충돌을 자동으로 풀 수 없습니다: {', '.join(conflicts) or '병합 실패'}")
    git("checkout", "--ours", "--", CARD)
    git("add", "--", CARD)
    git("commit", "-q", "-m", f"merge: main 반영, {target} 개장 전 예측 카드 유지")
    git("push", "-q", "origin", f"HEAD:refs/heads/{branch}")
    log(f"PR #{pr['number']} conflict cleared")


def fetch_krx():
    shutil.rmtree(KRX, ignore_errors=True)
    sh("gh", "repo", "clone", KRX_SLUG, KRX, "--", "--depth=1", "-q", timeout=600)


def forecast(target, run_dir):
    """Return (display payload, notes about unusual inputs)."""
    notes, root = [], KRX / "data/raw/krx_15007"
    source = python("-c", "import sys;from datetime import datetime,timezone;from run_us_kr_preopen import timing;"
                          "print(timing(sys.argv[1],datetime.now(timezone.utc))['source'])", target).stdout.split()[-1]
    if LOCAL_KRX.is_dir():
        done = python(HOME / "preopen_inputs.py", "krx", root, LOCAL_KRX, source, check=False)
        if done.returncode:
            notes.append("15007 결측 보충 실패: " + done.stderr.strip().splitlines()[-1])
        else:
            info = json.loads(done.stdout.splitlines()[-1])
            log(f"15007 {info}")
            if info["filled"]:
                notes.append(f"15007 {', '.join(info['filled'])}: krx-month-paste에 없어 이 Mac의 KRX 수집기 파일로 채움 "
                             f"(같은 변환이 {len(info['checked'])}일치와 일치). krx-month-paste에는 올리지 않음.")

    def run(where, *prices):
        done = python("run_us_kr_preopen.py", "--target", target,
                      "--model", "models/shadow/us_kr_preopen_20261022_v1.json", "--krx-root", root,
                      "--stock-flow-root", KRX / "data/normalized/krx_12009_stock_investor", *prices,
                      "--run-dir", where, "--archive-dir", REPO / ARCHIVE, "--public-output", REPO / CARD, check=False)
        if done.returncode not in (0, 2):
            raise RuntimeError("engine crashed: " + done.stderr[-600:])
        log(done.stdout.strip().splitlines()[-1])
        return json.loads((where / "display_payload.json").read_text()), json.loads((where / "run_report.json").read_text())

    card, report = run(run_dir / "live", "--refresh-prices")
    if card["status"] != LIVE and any(e.startswith("US prices") for e in report["errors"]):
        us, inputs = run_dir / "us.json", run_dir / "live/inputs"
        done = python(HOME / "preopen_inputs.py", "us", target, us, check=False)
        if done.returncode:
            notes.append("미국 종가 대체 실패: " + done.stderr.strip().splitlines()[-1])
        else:
            notes.append("미국 종가: Yahoo 일봉이 비어 Nasdaq 과거 시세(VIX는 Cboe)로 채움. 다른 날 종가가 Yahoo와 같고 배당·분할이 없음을 확인.")
            card, report = run(run_dir / "live-us", "--stocks", inputs / "stocks.json", "--kospi", inputs / "kospi.json", "--us", us)
    if card["status"] != LIVE:
        raw = report.get("KRX_raw", {})
        gaps = sorted({d for days in raw.get("missing_sessions", {}).values() for d in days})
        why = report["errors"] + ([f"15007 없음: {', '.join(gaps[-6:])}"] if gaps else []) + notes
        raise Stop("; ".join(why or card["refresh"]["reasons"]))
    return card, notes


def percent(card):
    return [(c["label_ko"], *(f"{100 * c['scores'][h]['probability']:.1f}%" for h in ("opening_up", "closing_up")))
            for c in card["cards"]]


def publish(target, branch, card, notes):
    when = datetime.fromisoformat(card["generated_at"]).astimezone(KST)
    git("add", "--", CARD, f"{ARCHIVE}/{target}")
    changed = [p for p in git("diff", "--cached", "--name-only", "-z").stdout.split("\0") if p]
    if CARD not in changed or any(p != CARD and not p.startswith(f"{ARCHIVE}/{target}/") for p in changed):
        raise RuntimeError(f"unexpected files to commit: {changed}")
    if git("diff", "--cached", "--name-only", "--diff-filter=MD", "--", ARCHIVE).stdout.strip():
        raise RuntimeError("an existing forecast record would change")
    title = f"data(preopen): {target} 통합 장 전 전망 ({when:%m/%d %H:%M} KST, Mac 예약)"
    git("commit", "-q", "-m", title)
    git("push", "-q", "origin", f"HEAD:refs/heads/{branch}")
    return open_pr(target, branch, card, notes, title, when)


def open_pr(target, branch, card, notes, title, when):
    table = "\n".join(f"| {n} | {o} | {c} |" for n, o, c in percent(card))
    body = (f"{target} 08:30 KST 전({when:%m/%d %H:%M})에 동결 v1 엔진으로 만든 실시간 예측입니다. 재생이 아닙니다.\n\n"
            f"| 종목 | 시가 상승 | 종가 상승 |\n|---|---|---|\n{table}\n\n"
            f"**입력이 평소와 다른 점:** {'없음' if not notes else ''}\n" + "".join(f"- {n}\n" for n in notes)
            + "\n이 Mac의 예약 스크립트(tools/ops/preopen_local)가 자동으로 만들었습니다. 병합해야 사이트에 표시됩니다.\n")
    return sh("gh", "pr", "create", "-R", SLUG, "--base", "main", "--head", branch, "--title", title,
              "--body", body).stdout.strip().splitlines()[-1]


def prune(runs):
    for old in sorted(p for p in runs.iterdir() if p.is_dir())[:-KEEP_RUNS]:
        shutil.rmtree(old)


def main():
    dry = "--dry-run" in sys.argv
    prepare_repo()
    checkout("work", "origin/main")
    prepare_venv()
    target = next_target()
    if not target:
        return
    branch = f"claude/preopen-local-{target.replace('-', '')}"
    pr = find_pr(branch)
    if pr:
        log(f"{target}: PR #{pr['number']} {pr['state']}")
        if pr["state"] == "OPEN" and not dry:
            refresh_pr(branch, target, pr)
        return
    if git("ls-remote", "--heads", "origin", branch).stdout.strip():
        raise Stop(f"{branch} 브랜치는 있는데 PR이 없습니다. 확인이 필요합니다.")
    for test in ("test_us_kr_direction_engine.py", "test_run_us_kr_preopen.py"):
        python("-m", "unittest", "discover", "-s", "tests", "-p", test)
    fetch_krx()
    checkout(branch, "origin/main")
    run_dir = HOME / "runs" / f"{target}-{datetime.now(KST):%m%dT%H%M%S}"
    run_dir.mkdir(parents=True)
    prune(run_dir.parent)
    card, notes = forecast(target, run_dir)
    summary = " · ".join(f"{n} {o}/{c}" for n, o, c in percent(card))
    if dry:
        return log(f"DRY RUN {target} {summary} notes={notes}")
    url = publish(target, branch, card, notes)
    log(url)
    notify_once(f"ok {target}", f"{target} 예측 준비됨 — PR #{url.rsplit('/', 1)[-1]}", f"시가/종가 상승: {summary}. 병합하면 사이트에 뜹니다.")


if __name__ == "__main__":
    HOME.mkdir(parents=True, exist_ok=True)
    with open(HOME / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("another run is active")
            sys.exit(0)
        awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        try:
            log("start")
            main()
            log("done")
        except Stop as reason:
            log(f"STOP {reason}")
            notify_once(f"{datetime.now(KST):%F} {reason}", "오늘 예측을 만들지 못했습니다", str(reason)[:200])
            sys.exit(2)
        except Exception as error:
            traceback.print_exc()
            notify_once(f"{datetime.now(KST):%F} {type(error).__name__}", "예측 스크립트 오류", str(error)[:200])
            sys.exit(1)
        finally:
            awake.terminate()
