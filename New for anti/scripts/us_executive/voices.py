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
from us_exec import korean, officials, text, truth, voices

SINCE = date(2026, 1, 1)
POST_DAYS = 120  # older posts leave the page
TRUTH_DAYS = 45  # the president posts some 15-30 times a day
GROK_HOURS = 20  # Grok bills every post it returns, so it is asked once a day, not at each of the four runs
EACH = {"posts": 60, "interviews": 80, "latest": 2}  # rows one person may take, so that nobody crowds the others out
RESOLVE = {"posts": (int(os.environ.get("RESOLVE_POSTS", "450")), 420), "interviews": (int(os.environ.get("RESOLVE_INTERVIEWS", "120")), 150)}  # how many, seconds
SEARCHES = int(os.environ.get("NEWS_SEARCHES", "90"))
SHOWN = {"posts": 180, "interviews": 150, "latest": 40}
QUARTERS = [("2026-01-01", "2026-04-01"), ("2026-04-01", "2026-07-01"), ("2026-07-01", "2026-10-01"), ("2026-10-01", "2027-01-01")]


def key_of(link: str) -> str:
    return hashlib.sha1(link.encode()).hexdigest()[:12]


def chunks(rows: list, size: int) -> list:
    return [rows[i:i + size] for i in range(0, len(rows), size)]


def tasks(people: list, state: dict, today: date, grok: bool) -> list:
    """The searches of this run: recent ones (longest unchecked ahead) with the year's backfill in between.
    Secretaries are searched two at a time, one by one for the past; the rest four to a search. Each task: kind, who, query, marks."""
    checked, recent, history = state["checked"], [], []

    def window(marks: list, first: int = 30) -> str:
        last = [checked.get(m) for m in marks]
        days = max((today - date.fromisoformat(x[:10])).days + 2 if x else first for x in last)
        return f"when:{min(days, first)}d"

    def by_age(rows: list, mark) -> list:
        return sorted(rows, key=lambda r: checked.get(mark(r), ""))

    if not grok:
        # accounts read before together, new ones alone: one search returns at most 100 rows
        handles = by_age(sorted({p["x"] for p in people if p.get("x")}), lambda h: f"x:{h}")
        known = [h for h in handles if f"x:{h}" in checked]
        for group in [[h] for h in handles if h not in known] + chunks(known, 4):
            marks = [f"x:{h}" for h in group]
            recent.append(("post", group, f"({' OR '.join('site:x.com/' + h for h in group)}) {window(marks)}", marks))
    heads = [p for p in people if p["rank"] == "secretary"]
    rest = [p for p in people if p["rank"] in ("deputy", "bureau")]
    for p in (p for p in people if p["rank"] == "president"):
        for n, marks in ((0, [f"n:{p['id']}"]), (1, [f"i:{p['id']}"])):
            recent.append(("news", [p["id"]], voices.president_queries(window(marks))[n], marks))
    for group in chunks(by_age(heads, lambda p: f"n:{p['id']}"), 2) + chunks(by_age(rest, lambda p: f"n:{p['id']}"), 4):
        marks = [f"n:{p['id']}" for p in group]
        recent.append(("news", [p["id"] for p in group], voices.interview_query([p["name"] for p in group], window(marks)), marks))
    recent.sort(key=lambda t: min(checked.get(m, "") for m in t[3]))
    until = (today + timedelta(1)).isoformat()

    def past(group: list, start: str, end: str) -> None:
        marks = [f"b:{p['id']}:{start}" for p in group]
        history.append(("news", [p["id"] for p in group], voices.interview_query([p["name"] for p in group], f"after:{start} before:{min(end, until)}"), marks))

    for start, end in reversed(QUARTERS):
        if start <= today.isoformat():
            for p in (p for p in people if p["rank"] == "president"):
                for n, mark in enumerate((f"b:{p['id']}:{start}", f"bi:{p['id']}:{start}")):
                    if mark not in checked:
                        history.append(("news", [p["id"]], voices.president_queries(f"after:{start} before:{min(end, until)}")[n], [mark]))
            for p in heads:
                if f"b:{p['id']}:{start}" not in checked:
                    past([p], start, end)
    for group in chunks([p for p in rest if f"b:{p['id']}:2026-01-01" not in checked], 4):
        past(group, "2026-01-01", "2027-01-01")
    # Google allows some 25 searches a run: every third goes to the past, or the past never gets a turn
    queue = []
    while recent or history:
        queue += recent[:2] + history[:1]
        recent, history = recent[2:], history[1:]
    return queue


JUDGED = 2  # raise it when the question changes: every headline is asked again


def judge(talks: dict, people: list) -> str:
    by_id = {p["id"]: p for p in people}
    asked = [{"key": r["id"], "official": f"{by_id[r['person']]['name']}, {by_id[r['person']]['office_en']}", "headline": r["title"], "outlet": r["outlet"]}
             for r in talks.values() if ("ok" not in r or r.get("judged") != JUDGED) and r["person"] in by_id]
    answers = korean.judge(asked)
    for found, spoke in answers.items():
        talks[found].update(ok=spoke, judged=JUDGED)
    return f"{len(answers)}/{len(asked)}, {sum(answers.values())} kept"


def collect(people: list, state: dict, now: datetime) -> dict:
    today, note = now.date(), {}
    by_id = {p["id"]: p for p in people}
    handles = sorted({p["x"] for p in people if p.get("x")})
    posts, talks, waiting = state["posts"], state["interviews"], state["waiting"]
    key = os.environ.get("XAI_API_KEY", "").strip()

    # 1. addresses of posts, from Grok when there is a key
    addresses: dict = {}
    asked = datetime.fromisoformat(state["grok_at"]) if state.get("grok_at") else None
    if key and asked and now - asked < timedelta(hours=GROK_HOURS):
        note["posts_from"] = "grok"
    elif key:
        since = asked.date() if asked else today - timedelta(7)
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
    for kind, who, query, marks in queue[:SEARCHES]:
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
        state["checked"].update(dict.fromkeys(marks, now.isoformat()))
        if kind == "post":
            for row in rows:
                found = key_of(row["link"])
                if found not in state["seen"]:
                    waiting[found] = {"handle": who[0], "link": row["link"], "date": row["date"]}
        else:
            for person in who:
                for row in voices.interviews(rows, by_id[person]):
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

    # the president writes on Truth Social
    try:
        rows = truth.collect()
        posts.update({r["id"]: r for r in rows})
        note["truth"] = len(rows)
    except Exception as exc:  # noqa: BLE001
        note["truth_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"

    # 5. did the official themself speak? then the publishers' addresses
    note["judged"] = judge(talks, people)
    indirect = sorted((r for r in talks.values() if r.get("ok") and not r["direct"] and r.get("tries", 0) < 3), key=lambda r: r["date"], reverse=True)[: RESOLVE["interviews"][0]]
    opened = voices.resolve([r["url"] for r in indirect], RESOLVE["interviews"][1])
    for row in indirect:
        if row["url"] in opened and opened[row["url"]].startswith("https://"):
            row.update(url=opened[row["url"]].split("?utm_")[0], direct=True)
        else:
            row["tries"] = row.get("tries", 0) + 1

    cutoff = (today - timedelta(POST_DAYS)).isoformat()
    recent_truth = (today - timedelta(TRUTH_DAYS)).isoformat()
    state["posts"] = {k: v for k, v in posts.items() if v["at"] >= (recent_truth if v.get("platform") == "truth" else cutoff)}
    state["seen"] = {k: v for k, v in state["seen"].items() if v >= cutoff}
    state["waiting"] = {k: v for k, v in waiting.items() if v["date"] >= cutoff}
    state["interviews"] = talks
    note["waiting_posts"] = len(state["waiting"])
    return note


def translate(state: dict) -> dict:
    memory = load(STATE / "voices_ko.json", {})
    # a Korean text far shorter than the post lost sentences: ask again
    memory = {k: v for k, v in memory.items() if len(v) >= 0.3 * len((state["posts"].get(k) or {}).get("text", ""))}
    rows = [(p["at"], p["id"], p["text"]) for p in state["posts"].values()] + [(r["date"], r["id"], r["title"]) for r in state["interviews"].values() if r.get("ok")]
    queue = [{"key": k, "text": t} for _, k, t in sorted(rows, reverse=True) if k not in memory]
    result = korean.whole(queue, calls=int(os.environ.get("TRANSLATE_CALLS", "80")))
    memory.update(result["done"])
    live = {k for _, k, _ in rows}
    memory = {k: v for k, v in sorted(memory.items()) if k in live}
    dump(STATE / "voices_ko.json", memory)
    print(f"translate: {len(result['done'])}/{len(queue)} error={result['error']}", flush=True)
    return memory


def publish(people: list, state: dict, ko: dict, note: dict, now: str) -> dict:
    def shown(row: dict, **extra) -> dict:
        return {**{k: v for k, v in row.items() if k not in ("tries", "ok", "judged")}, **({"ko": ko[row["id"]]} if row["id"] in ko else {}), **extra}

    def limited(rows: list, each: int, total: int) -> list:
        taken: Counter = Counter()
        kept = []
        for r in rows:
            taken[r["person"]] += 1
            if taken[r["person"]] <= each:
                kept.append(r)
        return kept[:total]

    by_handle = {p[k].lower(): p for p in people for k in ("x", "truth") if p.get(k)}
    by_id = {p["id"]: p for p in people}
    posts = sorted((shown(r, person=by_handle[r["handle"].lower()]["id"]) for r in state["posts"].values() if r["handle"].lower() in by_handle),
                   key=lambda r: r["at"], reverse=True)
    talks = sorted((shown(r) for r in state["interviews"].values() if r["person"] in by_id and r.get("ok")), key=lambda r: (r["date"], r["id"]), reverse=True)
    heard = [r for r in talks if r["kind"] == "testimony"]
    talks = [r for r in talks if r["kind"] != "testimony"]
    depts = []
    for dept in text.DEPARTMENTS:
        mine = [p for p in people if p["dept"] == dept["id"]]
        ids = {p["id"] for p in mine}
        sworn = [r for r in heard if r["person"] in ids]
        said, told = [r for r in posts if r["person"] in ids], [r for r in talks if r["person"] in ids]
        roster = [{**p, "posts": sum(r["person"] == p["id"] for r in said), "interviews": sum(r["person"] == p["id"] for r in told)} for p in mine]
        counts = {"people": len(mine), "posts": len(said), "interviews": len(told), "testimony": len(sworn)}
        dump(OUT / f"voices_{dept['id']}_v1.json", {"schema_version": "us-executive-voices-v1", "generated_at": now, "id": dept["id"], "counts": counts,
                                                    "people": roster, "posts": limited(said, EACH["posts"], SHOWN["posts"]), "interviews": limited(told, EACH["interviews"], SHOWN["interviews"]), "testimony": sworn[: SHOWN["interviews"]]})
        depts.append({"id": dept["id"], "counts": counts})
    names = lambda r: {"name": by_id[r["person"]]["name"], "office": by_id[r["person"]]["office"], "dept": by_id[r["person"]]["dept"]}  # noqa: E731
    result = {"schema_version": "us-executive-voices-index-v1", "generated_at": now, "since": SINCE.isoformat(), "departments": depts, "status": note,
              "posts": [{**r, **names(r)} for r in limited(posts, EACH["latest"], SHOWN["latest"])], "interviews": [{**r, **names(r)} for r in limited(talks, EACH["latest"], SHOWN["latest"])], "testimony": [{**r, **names(r)} for r in heard[: SHOWN["latest"]]]}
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
    if state.get("asks") != 2:  # the news query changed (testimony): look back over the year again
        state["checked"] = {k: v for k, v in state["checked"].items() if k.startswith("x:")}
        state["asks"] = 2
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
        for r in sorted((r for r in state["posts"].values() if r.get("platform") == "truth"), key=lambda r: r["at"], reverse=True)[:12]:
            print("TRUTH", r["at"][:16], r["url"], len(r["text"]), r["text"][:160].replace("\n", " / "), "|", (ko.get(r["id"]) or "")[:80].replace("\n", " / "))
        for r in index["posts"][:25]:
            print("POST", r["at"][:10], r["handle"], r["text"][:110].replace("\n", " "), "|", (r.get("ko") or "")[:60])
        for r in sorted(state["interviews"].values(), key=lambda r: r["date"], reverse=True):
            print("TALK" if r.get("ok") else "DROP", r["date"], r["kind"], r["person"], "|", r["title"][:150], "|", r["outlet"], "| direct" if r["direct"] else "|")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
