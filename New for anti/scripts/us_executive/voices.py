#!/usr/bin/env python3
"""미국 행정부 보드: 장관·부장관·차관·국장급의 X 게시물과 언론 인터뷰.

  python3 voices.py                 # collect and publish
  python3 voices.py --publish-only  # rebuild the pages from state/
  python3 voices.py --inspect       # also print samples (Actions log)

Runs apart from build.py: different sources, more often, and its own files.
"""
from __future__ import annotations

import argparse
import faulthandler
import hashlib
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from build import DATA, HERE, OUT, STATE, dump, load
from us_exec import korean, officials, text, voices

SINCE = date(2026, 1, 1)
POST_DAYS = 120  # older posts leave the page
RESOLVE = {"posts": (int(os.environ.get("RESOLVE_POSTS", "160")), 260), "interviews": (int(os.environ.get("RESOLVE_INTERVIEWS", "60")), 110)}  # how many, seconds
SEARCHES = int(os.environ.get("NEWS_SEARCHES", "150"))
SHOWN = {"posts": 120, "interviews": 150, "latest": 40}
QUARTERS = [("2026-01-01", "2026-04-01"), ("2026-04-01", "2026-07-01"), ("2026-07-01", "2026-10-01"), ("2026-10-01", "2027-01-01")]


def key_of(link: str) -> str:
    return hashlib.sha1(link.encode()).hexdigest()[:12]


def tasks(people: list, state: dict, today: date, grok: bool) -> list:
    """The searches of this run: recent ones first (longest unchecked ahead), then the year's backfill."""
    checked, recent, history = state["checked"], [], []

    def window(key: str, first: int) -> str:
        last = checked.get(key)
        days = (today - date.fromisoformat(last[:10])).days + 2 if last else first
        return f"when:{min(days, first)}d"

    if not grok:
        recent += [("post", h, f"site:x.com/{h} {window('x:' + h, 30)}", f"x:{h}") for h in sorted({p["x"] for p in people if p.get("x")})]
    recent += [("news", p["id"], voices.interview_query(p["name"], window("n:" + p["id"], 30)), f"n:{p['id']}") for p in people]
    for p in people:
        spans = QUARTERS if p["rank"] == "secretary" else [("2026-01-01", "2027-01-01")]
        for start, end in spans:
            mark = f"b:{p['id']}:{start}"
            if start <= today.isoformat() and mark not in checked:
                history.append(("news", p["id"], voices.interview_query(p["name"], f"after:{start} before:{min(end, (today + timedelta(1)).isoformat())}"), mark))
    recent.sort(key=lambda t: checked.get(t[3], ""))
    return recent + history


def collect(people: list, state: dict, now: datetime) -> dict:
    today, note = now.date(), {}
    by_id = {p["id"]: p for p in people}
    handles = sorted({p["x"] for p in people if p.get("x")})
    posts, talks, waiting = state["posts"], state["interviews"], state["waiting"]
    key = os.environ.get("XAI_API_KEY", "").strip()

    # 1. addresses of posts, from Grok when there is a key
    addresses: dict = {}
    if key:
        since = date.fromisoformat(state["grok_at"][:10]) - timedelta(1) if state.get("grok_at") else today - timedelta(7)
        try:
            for start in range(0, len(handles), voices.XAI_HANDLES):
                addresses.update(voices.ask_grok(handles[start:start + voices.XAI_HANDLES], since, today + timedelta(1), key,
                                                 model=os.environ.get("XAI_MODEL") or voices.XAI_MODEL))
            state["grok_at"] = now.isoformat()
            note["posts_from"] = "grok"
        except Exception as exc:  # noqa: BLE001 -- fall back to the news index and say so
            note["grok_error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
    grok = note.get("posts_from") == "grok"
    note.setdefault("posts_from", "google_news")

    # 2. news searches
    done = failed = 0
    queue = tasks(people, state, today, grok)
    for kind, who, query, mark in queue[:SEARCHES]:
        try:
            rows = voices.search(query)
        except voices.Refused as exc:
            note["search_error"] = str(exc)
            break
        except Exception as exc:  # noqa: BLE001 -- one search less
            failed += 1
            note["search_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
            continue
        done += 1
        state["checked"][mark] = now.isoformat()
        if kind == "post":
            for row in rows:
                found = key_of(row["link"])
                if found not in state["seen"]:
                    waiting[found] = {"handle": who, "link": row["link"], "date": row["date"]}
        else:
            for row in voices.interviews(rows, by_id[who]):
                if row["date"] >= SINCE.isoformat():
                    talks.setdefault(row["id"], row)
    note["searches"] = {"done": done, "failed": failed, "left": max(0, len(queue) - done - failed)}

    # 3. open Google's addresses: newest first, every account in turn
    turn: Counter = Counter()
    order = []
    for found, row in sorted(waiting.items(), key=lambda kv: kv[1]["date"], reverse=True):
        turn[row["handle"]] += 1
        order.append((turn[row["handle"]], found))
    chosen = [found for _, found in sorted(order, key=lambda t: t[0])][: RESOLVE["posts"][0]]
    opened = voices.resolve([waiting[f]["link"] for f in chosen], RESOLVE["posts"][1])
    for found in chosen:
        row = waiting[found]
        url = opened.get(row["link"])
        if not url:
            row["tries"] = row.get("tries", 0) + 1
            if row["tries"] >= 3:
                state["seen"][found] = row["date"]
                del waiting[found]
            continue
        addresses.update(voices.statuses(url, handles))
        state["seen"][found] = row["date"]
        del waiting[found]

    # 4. X's own copy of every new post
    new = {n: h for n, h in addresses.items() if f"x{n}" not in posts}

    def check(item):
        try:
            return item[0], voices.verify(*item), None
        except Exception as exc:  # noqa: BLE001
            return item[0], None, f"{type(exc).__name__}: {str(exc)[:80]}"

    with ThreadPoolExecutor(4) as pool:
        for number, row, error in pool.map(check, new.items()):
            if row:
                posts[row["id"]] = row
            elif error:
                note["oembed_error"] = error
    note["new_posts"] = sum(f"x{n}" in posts for n in new)

    # 5. publishers' addresses for interviews
    indirect = sorted((r for r in talks.values() if not r["direct"] and r.get("tries", 0) < 3), key=lambda r: r["date"], reverse=True)[: RESOLVE["interviews"][0]]
    opened = voices.resolve([r["url"] for r in indirect], RESOLVE["interviews"][1])
    for row in indirect:
        if row["url"] in opened and opened[row["url"]].startswith("https://"):
            row.update(url=opened[row["url"]].split("?utm_")[0], direct=True)
        else:
            row["tries"] = row.get("tries", 0) + 1

    cutoff = (today - timedelta(POST_DAYS)).isoformat()
    state["posts"] = {k: v for k, v in posts.items() if v["at"] >= cutoff}
    state["seen"] = {k: v for k, v in state["seen"].items() if v >= cutoff}
    state["waiting"] = {k: v for k, v in waiting.items() if v["date"] >= cutoff}
    state["interviews"] = talks
    note["waiting_posts"] = len(state["waiting"])
    return note


def translate(state: dict) -> dict:
    memory = load(STATE / "voices_ko.json", {})
    rows = [(p["at"], p["id"], p["text"]) for p in state["posts"].values()] + [(r["date"], r["id"], r["title"]) for r in state["interviews"].values()]
    queue = [{"key": k, "title": t, "body": ""} for _, k, t in sorted(rows, reverse=True) if k not in memory]
    result = korean.translate(queue, calls=int(os.environ.get("TRANSLATE_CALLS", "24")))
    memory.update({k: v["title"] for k, v in result["done"].items()})
    live = {k for _, k, _ in rows}
    memory = {k: v for k, v in sorted(memory.items()) if k in live}
    dump(STATE / "voices_ko.json", memory)
    print(f"translate: {len(result['done'])}/{len(queue)} error={result['error']}", flush=True)
    return memory


def publish(people: list, state: dict, ko: dict, note: dict, now: str) -> dict:
    def shown(row: dict, **extra) -> dict:
        return {**{k: v for k, v in row.items() if k != "tries"}, **({"ko": ko[row["id"]]} if row["id"] in ko else {}), **extra}

    by_handle = {p["x"].lower(): p for p in people if p.get("x")}
    by_id = {p["id"]: p for p in people}
    posts = sorted((shown(r, person=by_handle[r["handle"].lower()]["id"]) for r in state["posts"].values() if r["handle"].lower() in by_handle),
                   key=lambda r: r["at"], reverse=True)
    talks = sorted((shown(r) for r in state["interviews"].values() if r["person"] in by_id), key=lambda r: (r["date"], r["id"]), reverse=True)
    depts = []
    for dept in text.DEPARTMENTS:
        mine = [p for p in people if p["dept"] == dept["id"]]
        ids = {p["id"] for p in mine}
        said, told = [r for r in posts if r["person"] in ids], [r for r in talks if r["person"] in ids]
        roster = [{**p, "posts": sum(r["person"] == p["id"] for r in said), "interviews": sum(r["person"] == p["id"] for r in told)} for p in mine]
        counts = {"people": len(mine), "posts": len(said), "interviews": len(told)}
        dump(OUT / f"voices_{dept['id']}_v1.json", {"schema_version": "us-executive-voices-v1", "generated_at": now, "id": dept["id"], "counts": counts,
                                                    "people": roster, "posts": said[: SHOWN["posts"]], "interviews": told[: SHOWN["interviews"]]})
        depts.append({"id": dept["id"], "counts": counts})
    names = lambda r: {"name": by_id[r["person"]]["name"], "office": by_id[r["person"]]["office"], "dept": by_id[r["person"]]["dept"]}  # noqa: E731
    result = {"schema_version": "us-executive-voices-index-v1", "generated_at": now, "since": SINCE.isoformat(), "departments": depts, "status": note,
              "posts": [{**r, **names(r)} for r in posts[: SHOWN["latest"]]], "interviews": [{**r, **names(r)} for r in talks[: SHOWN["latest"]]]}
    dump(OUT / "voices_index_v1.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish-only", action="store_true")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    faulthandler.dump_traceback_later(1320, exit=True)
    now = datetime.now(timezone.utc).replace(microsecond=0)
    state = {"people": [], "posts": {}, "interviews": {}, "waiting": {}, "seen": {}, "checked": {}, "note": {}, **load(STATE / "voices.json", {})}
    failed = False
    if not args.publish_only:
        started, note = time.monotonic(), {}
        try:
            state["people"] = officials.collect(load(DATA / "usa_politics_news_v1.json", {}).get("office_rosters") or {})
        except Exception as exc:  # noqa: BLE001 -- the last roster stays
            note["roster_error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
        if state["people"]:
            note.update(collect(state["people"], state, now))
            state.update(note=note, collected_at=now.isoformat())
            dump(STATE / "voices.json", state)
        failed = not state["people"] or not (note.get("searches", {}).get("done") or note.get("posts_from") == "grok")
        print(f"collect took {time.monotonic() - started:.0f}s {note}", flush=True)
    ko = load(STATE / "voices_ko.json", {}) if args.publish_only else translate(state)
    index = publish(state["people"], state, ko, state["note"], state.get("collected_at") or now.isoformat())
    for d in index["departments"]:
        print(f"{d['id']:16} {d['counts']}")
    if args.inspect:
        for p in state["people"]:
            if not p["basis"] or p.get("changed"):
                print("CHECK", p["dept"], p["office"], p["name"], p.get("left"), p.get("changed"))
        per = Counter(r["handle"] for r in state["posts"].values())
        author = {r["handle"]: r["author"] for r in state["posts"].values()}
        for h in sorted({p["x"] for p in state["people"] if p.get("x")}):
            print("ACCOUNT", h, per[h], author.get(h))
        for r in index["posts"][:25]:
            print("POST", r["at"][:10], r["handle"], r["text"][:110].replace("\n", " "), "|", (r.get("ko") or "")[:60])
        for r in sorted(state["interviews"].values(), key=lambda r: r["date"], reverse=True):
            print("TALK", r["date"], r["kind"], r["person"], "|", r["title"][:150], "|", r["outlet"], "| direct" if r["direct"] else "|")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
